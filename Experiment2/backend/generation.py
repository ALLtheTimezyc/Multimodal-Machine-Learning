"""Opt-in Pro inference. Importing this module never opens a network connection."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path
from threading import Event, Lock, Thread


def _snapshot(setting: str) -> Path | None:
    name = os.getenv(setting, "").strip()
    if name and (Path(name).expanduser() / "config.json").is_file():
        return Path(name).expanduser().resolve()
    return None


def _api_endpoint(value: str) -> str:
    value = value.strip().rstrip("/")
    if value.endswith("/chat/completions"):
        return value
    if not value.endswith("/v1"):
        value += "/v1"
    return value + "/chat/completions"


class Generator:
    """Route text and image requests independently, with an optional shared VLM.

    LUMEN_LLM_URL (vLLM) takes priority for text, followed by LUMEN_LLM_DIR,
    then LUMEN_VLM_DIR. Images are always processed in-process by the VLM.
    """

    def __init__(self, profile: str = "lite"):
        if profile not in ("lite", "pro"):
            raise ValueError("未知运行模式，请使用 lite 或 pro。")
        self.profile = profile
        self._vlm = _snapshot("LUMEN_VLM_DIR") if profile == "pro" else None
        self._llm = _snapshot("LUMEN_LLM_DIR") if profile == "pro" else None
        url = os.getenv("LUMEN_LLM_URL", "").strip()
        self._url = _api_endpoint(url) if profile == "pro" and url else ""
        self._remote_model = os.getenv("LUMEN_LLM_MODEL", "").strip()
        self._lock = Lock()
        self._models = {}

    @property
    def available(self) -> bool:
        return bool(self._url or self._llm or self._vlm)

    @property
    def vision(self) -> bool:
        return self._vlm is not None

    @property
    def vision_name(self) -> str:
        return self._vlm.name if self._vlm else "未配置"

    @property
    def backend(self) -> str:
        if self._url:
            return "OpenAI 兼容接口"
        return "Transformers" if self.available else "未配置"

    @property
    def name(self) -> str:
        if self._url:
            return self._remote_model or "vLLM"
        folder = self._llm or self._vlm
        return folder.name if folder else "未配置"

    def complete(self, prompt: str, max_tokens: int = 512) -> str:
        return "".join(self.stream(prompt, max_tokens=max_tokens)).strip()

    def stream(
        self, prompt: str, images: list[str] | None = None, max_tokens: int = 512
    ) -> Iterator[str]:
        if images and not self.vision:
            raise RuntimeError("图片问答需要在 Pro 模式下设置 LUMEN_VLM_DIR。")
        if not self.available:
            raise RuntimeError(
                "请使用 Pro 模式，并设置 LUMEN_LLM_DIR、LUMEN_VLM_DIR 或 LUMEN_LLM_URL。"
            )
        if not 1 <= max_tokens <= 8192:
            raise ValueError("max_tokens 需在 1 至 8192 之间。")
        # Prevent a copied excerpt from inserting chat-format or image control tokens.
        prompt = prompt.replace("<|", "< |")
        with self._lock:
            if self._url and not images:
                yield from self._api_stream(prompt, max_tokens)
            else:
                yield from self._local_stream(prompt, images or [], max_tokens)

    def _api_stream(self, prompt: str, max_tokens: int) -> Iterator[str]:
        import requests

        with requests.Session() as client:
            # Never let model-download proxies see the user's paper excerpts.
            client.trust_env = False
            key = os.getenv("LUMEN_LLM_API_KEY", "")
            if key:
                client.headers["Authorization"] = f"Bearer {key}"
            if not self._remote_model:
                models_url = self._url.removesuffix("/chat/completions") + "/models"
                response = client.get(
                    models_url, timeout=(5, 20), allow_redirects=False
                )
                response.raise_for_status()
                records = response.json().get("data", [])
                if not records:
                    raise RuntimeError(
                        "模型服务未返回可用模型，请配置 LUMEN_LLM_MODEL。"
                    )
                self._remote_model = records[0]["id"]
            body = {
                "model": self._remote_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "max_tokens": max_tokens,
                "stream": True,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            with client.post(
                self._url,
                json=body,
                stream=True,
                timeout=(8, 180),
                allow_redirects=False,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines(chunk_size=1):
                    if not line.startswith(b"data:"):
                        continue
                    event = line[5:].strip()
                    if event == b"[DONE]":
                        return
                    data = json.loads(event)
                    if data.get("error"):
                        raise RuntimeError("模型服务未能完成生成，请查看服务日志。")
                    choices = data.get("choices", [])
                    if choices:
                        delta = choices[0].get("delta", {}).get("content")
                        if delta:
                            yield delta

    def _load(self, folder: Path):
        if folder in self._models:
            return self._models[folder]
        import torch
        from transformers import (
            AutoModelForCausalLM,
            AutoModelForImageTextToText,
            AutoProcessor,
            AutoTokenizer,
        )

        device = os.getenv("LUMEN_DEVICE", "auto").strip().lower()
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float32
        if device.startswith("cuda"):
            dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16

        if folder == self._vlm:
            processor = AutoProcessor.from_pretrained(
                folder, local_files_only=True, use_fast=False
            )
            cls = AutoModelForImageTextToText
        else:
            processor = AutoTokenizer.from_pretrained(folder, local_files_only=True)
            cls = AutoModelForCausalLM
        model = cls.from_pretrained(
            folder, local_files_only=True, weights_only=True, dtype=dtype
        )
        self._models[folder] = model.eval().to(device), processor
        return self._models[folder]

    @staticmethod
    def _prepare_images(processor, prompt: str, images: list[str]):
        from PIL import Image, ImageOps

        frames = []
        for path in images:
            with Image.open(path) as source:
                frame = ImageOps.exif_transpose(source).convert("RGB")
                frame.thumbnail((1024, 1024))
                frames.append(frame)
        content = [{"type": "image"} for _ in frames] + [
            {"type": "text", "text": prompt}
        ]
        messages = [{"role": "user", "content": content}]
        # Qwen2.5-VL snapshots store the template in the processor or tokenizer.
        formatter = (
            processor
            if getattr(processor, "chat_template", None)
            else processor.tokenizer
        )
        text = formatter.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        return processor(text=[text], images=frames or None, return_tensors="pt")

    def _local_stream(
        self, prompt: str, images: list[str], max_tokens: int
    ) -> Iterator[str]:
        import torch
        from transformers import StoppingCriteria, TextIteratorStreamer

        folder = self._vlm if images else self._llm or self._vlm
        model, processor = self._load(folder)
        if folder == self._vlm:
            tokenizer = processor.tokenizer
            inputs = self._prepare_images(processor, prompt, images)
        else:
            tokenizer = processor
            text = tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            inputs = tokenizer(text, add_special_tokens=False, return_tensors="pt")
        inputs = inputs.to(model.device)
        config = getattr(model.config, "text_config", model.config)
        limit = getattr(config, "max_position_embeddings", None)
        if limit and inputs["input_ids"].shape[1] + max_tokens > limit:
            raise ValueError("输入超出模型上下文长度，请缩短问题或减少选择的参考资料。")

        streamer = TextIteratorStreamer(
            tokenizer, skip_prompt=True, skip_special_tokens=True
        )
        cancelled = Event()
        errors = []

        class Cancelled(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return cancelled.is_set()

        def run():
            try:
                with torch.inference_mode():
                    model.generate(
                        **inputs,
                        max_new_tokens=max_tokens,
                        do_sample=False,
                        streamer=streamer,
                        stopping_criteria=[Cancelled()],
                    )
            except Exception as exc:
                errors.append(exc)
                # Ensure the response iterator unblocks even on a model exception.
                streamer.on_finalized_text("", stream_end=True)

        worker = Thread(target=run, daemon=True, name="lumen-generation")
        worker.start()
        try:
            for delta in streamer:
                if delta:
                    yield delta
        finally:
            cancelled.set()
            worker.join()
        if errors:
            raise errors[0]
