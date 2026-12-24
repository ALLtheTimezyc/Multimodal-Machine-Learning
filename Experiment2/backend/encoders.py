"""Local, lazily loaded text, image and cross-encoder models for Lumen.

The index stores L2-normalized float32 vectors, so dot product equals cosine
similarity. Text, vision and ranking share a device, but never a vector space.
"""

from __future__ import annotations

import os
from threading import RLock

import numpy as np

from .enc_weights import (
    BGE,
    CLIP,
    E5,
    MCLIP,
    PROFILES,
    RERANK,
    SIGLIP,
    ensure_models,
    model_dir,
)


def _chunks(items, size):
    for offset in range(0, len(items), size):
        yield items[offset : offset + size]


def _vectors(tensor):
    from torch.nn.functional import normalize

    return normalize(tensor.float(), p=2, dim=1).cpu().numpy()


def _mean(hidden, attention_mask):
    # Ignore padding tokens. Accumulate in float32 even with half precision weights.
    mask = attention_mask.unsqueeze(-1)
    return (hidden.float() * mask).sum(1) / mask.sum(1).clamp_min(1)


class Encoders:
    def __init__(self, profile: str = "lite"):
        if profile not in PROFILES:
            raise ValueError(f"未知运行模式 {profile!r}，请使用 lite 或 pro。")
        self.profile = profile
        self.pro = profile == "pro"
        self._loaded = {}
        self._lock = RLock()  # shared instance for the HTTP service
        self._device = None

    def setup(self, groups: list[str] | None = None) -> None:
        """Prepare weights for offline use without importing torch."""
        ensure_models(self.profile, groups)

    @property
    def device(self) -> str:
        if self._device is None:
            import torch

            device = os.getenv("LUMEN_DEVICE", "auto").strip().lower()
            if device == "auto":
                if torch.cuda.is_available():
                    device = "cuda"
                elif torch.backends.mps.is_available():
                    device = "mps"
                else:
                    device = "cpu"
            if device == "cpu" and "OMP_NUM_THREADS" not in os.environ:
                torch.set_num_threads(min(torch.get_num_threads(), 8))
            self._device = device
        return self._device

    @property
    def batch_size(self) -> int:
        default = 32 if self.device.startswith("cuda") else 8
        return max(1, int(os.getenv("LUMEN_BATCH_SIZE", default)))

    def _get(self, repo: str):
        if repo in self._loaded:
            return self._loaded[repo]

        import torch
        from transformers import (
            AutoImageProcessor,
            AutoModel,
            AutoModelForSequenceClassification,
            AutoTokenizer,
        )

        group = (
            "text" if repo in (E5, BGE) else "reranker" if repo == RERANK else "image"
        )
        self.setup([group])
        folder = model_dir(repo)
        dtype = torch.float32
        if self.device.startswith("cuda"):
            dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16

        cls = AutoModelForSequenceClassification if repo == RERANK else AutoModel
        model = cls.from_pretrained(
            folder, local_files_only=True, dtype=dtype, weights_only=True
        )
        model = model.eval().to(self.device)

        tokenizer = processor = projection = None
        if repo != CLIP:
            tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
        if repo in (CLIP, SIGLIP):
            processor = AutoImageProcessor.from_pretrained(
                folder, use_fast=False, local_files_only=True
            )
        if repo == MCLIP:
            # DistilBERT mean pooling and a bias-free projection learned against
            # OpenAI CLIP image embeddings. Plain DistilBERT is not aligned.
            from safetensors.torch import load_file

            weight_path = folder / "2_Dense" / "model.safetensors"
            if weight_path.is_file():
                dense = load_file(weight_path)
            else:
                dense = torch.load(
                    weight_path.with_name("pytorch_model.bin"),
                    map_location="cpu",
                    weights_only=True,
                )
            projection = dense["linear.weight"].float().to(self.device)
        self._loaded[repo] = model, tokenizer, processor, projection
        return self._loaded[repo]

    def text(self, texts: list[str], query: bool = False) -> np.ndarray:
        if not texts:
            return np.empty((0, 1024 if self.pro else 384), dtype=np.float32)
        import torch

        batches = []
        with self._lock, torch.inference_mode():
            model, tokenizer, _, _ = self._get(BGE if self.pro else E5)
            # E5 distinguishes passages and queries. BGE-M3 needs no prefix.
            prefix = "" if self.pro else "query: " if query else "passage: "
            for batch in _chunks(texts, self.batch_size):
                inputs = tokenizer(
                    [prefix + s for s in batch],
                    padding=True,
                    truncation=True,
                    max_length=512,
                    return_tensors="pt",
                ).to(self.device)
                hidden = model(**inputs).last_hidden_state
                pooled = (
                    hidden[:, 0] if self.pro else _mean(hidden, inputs.attention_mask)
                )
                batches.append(_vectors(pooled))
        return np.concatenate(batches)

    def image_text(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 768 if self.pro else 512), dtype=np.float32)
        import torch

        batches = []
        with self._lock, torch.inference_mode():
            model, tokenizer, _, projection = self._get(SIGLIP if self.pro else MCLIP)
            for batch in _chunks(texts, self.batch_size):
                if self.pro:
                    inputs = tokenizer(
                        [s.lower() for s in batch],
                        padding="max_length",
                        max_length=64,
                        truncation=True,
                        return_tensors="pt",
                    ).to(self.device)
                    # Fixed-resolution SigLIP was trained with unmasked padding.
                    features = model.get_text_features(input_ids=inputs.input_ids)
                else:
                    inputs = tokenizer(
                        batch,
                        padding=True,
                        max_length=128,
                        truncation=True,
                        return_token_type_ids=False,
                        return_tensors="pt",
                    ).to(self.device)
                    hidden = model(**inputs).last_hidden_state
                    features = torch.nn.functional.linear(
                        _mean(hidden, inputs.attention_mask), projection
                    )
                batches.append(_vectors(features))
        return np.concatenate(batches)

    def images(self, paths: list[str]) -> np.ndarray:
        if not paths:
            return np.empty((0, 768 if self.pro else 512), dtype=np.float32)
        import torch
        from PIL import Image, ImageOps

        batches = []
        with self._lock, torch.inference_mode():
            model, _, processor, _ = self._get(SIGLIP if self.pro else CLIP)
            for batch in _chunks(paths, self.batch_size):
                rgb = []
                for path in batch:
                    with Image.open(path) as src:
                        rgb.append(ImageOps.exif_transpose(src).convert("RGB"))
                pixels = processor(images=rgb, return_tensors="pt").pixel_values
                features = model.get_image_features(
                    pixel_values=pixels.to(self.device, dtype=model.dtype)
                )
                batches.append(_vectors(features))
        return np.concatenate(batches)

    def rerank(self, query: str, texts: list[str]) -> list[float]:
        """Cross-encoder relevance logits in input order. Higher is more relevant."""
        if not texts:
            return []
        if not self.pro:
            raise RuntimeError("交叉编码器重排需要 pro 模式。")
        import torch

        scores = []
        with self._lock, torch.inference_mode():
            model, tokenizer, _, _ = self._get(RERANK)
            for batch in _chunks(texts, self.batch_size):
                pairs = tokenizer(
                    [query] * len(batch),
                    batch,
                    padding=True,
                    truncation=True,
                    max_length=512,
                    return_tensors="pt",
                ).to(self.device)
                scores.extend(model(**pairs).logits.float().flatten().cpu().tolist())
        return scores
