"""Pinned, minimal model downloads. Can run with just requests + filelock installed."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

E5 = "intfloat/multilingual-e5-small"
MCLIP = "sentence-transformers/clip-ViT-B-32-multilingual-v1"
CLIP = "openai/clip-vit-base-patch32"
BGE = "BAAI/bge-m3"
RERANK = "BAAI/bge-reranker-v2-m3"
SIGLIP = "google/siglip2-base-patch16-224"

PROFILES = {
    "lite": {"text": (E5,), "image": (MCLIP, CLIP), "reranker": ()},
    "pro": {"text": (BGE,), "image": (SIGLIP,), "reranker": (RERANK,)},
}

# Override individual model directories for shared, already-downloaded snapshots.
OVERRIDES = {
    E5: "LUMEN_E5_DIR",
    MCLIP: "LUMEN_MCLIP_DIR",
    CLIP: "LUMEN_CLIP_DIR",
    BGE: "LUMEN_BGE_DIR",
    RERANK: "LUMEN_RERANK_DIR",
    SIGLIP: "LUMEN_SIGLIP_DIR",
}

_TOKENIZER = (
    "config.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
)
_FILES = {
    E5: _TOKENIZER + ("sentencepiece.bpe.model", "model.safetensors"),
    MCLIP: _TOKENIZER
    + (
        "vocab.txt",
        "2_Dense/config.json",
        "2_Dense/model.safetensors",
        "model.safetensors",
    ),
    CLIP: ("config.json", "preprocessor_config.json", "pytorch_model.bin"),
    BGE: _TOKENIZER + ("sentencepiece.bpe.model", "pytorch_model.bin"),
    RERANK: _TOKENIZER + ("sentencepiece.bpe.model", "model.safetensors"),
    SIGLIP: _TOKENIZER
    + ("tokenizer.model", "preprocessor_config.json", "model.safetensors"),
}
_REVISIONS = {
    E5: "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    MCLIP: "58edf8cada9e398793dca955574a48cbb7f18be2",
    CLIP: "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268",
    BGE: "5617a9f61b028005a4858fdac845db406aefb181",
    RERANK: "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e",
    SIGLIP: "75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2",
}
# Hugging Face LFS metadata, checked before a new weight file becomes visible.
_WEIGHTS = {
    (E5, "model.safetensors"): (
        470641600,
        "1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477",
    ),
    (MCLIP, "model.safetensors"): (
        538947416,
        "7b968c09938603158413ea2c91af82e82158ebb6db901a6cf97c28ce7d7ebc6d",
    ),
    (MCLIP, "2_Dense/model.safetensors"): (
        1572984,
        "d12568dc7300970a4d3dbb49068ad16cd89b99840b74b026f8e48071e9414f74",
    ),
    (CLIP, "pytorch_model.bin"): (
        605247071,
        "a63082132ba4f97a80bea76823f544493bffa8082296d62d71581a4feff1576f",
    ),
    (BGE, "pytorch_model.bin"): (
        2271145830,
        "b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38",
    ),
    (RERANK, "model.safetensors"): (
        2271071852,
        "d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286",
    ),
    (SIGLIP, "model.safetensors"): (
        1500800904,
        "612923381c76ec5a9bed335d1c48827e3f2e506ac31b044b63b2031fadee6a0b",
    ),
}


def model_dir(repo: str) -> Path:
    override = os.getenv(OVERRIDES[repo])
    if override:
        return Path(override).expanduser()
    root = Path(__file__).resolve().parents[1] / "data" / "models"
    return Path(os.getenv("LUMEN_MODELS", root)).expanduser() / repo


def _cached(repo: str, filename: str) -> bool:
    path = model_dir(repo) / filename
    if not path.is_file():
        return False
    expected = _WEIGHTS.get((repo, filename))
    return path.stat().st_size == expected[0] if expected else path.stat().st_size > 0


def _fetch(url: str, path: Path, expected: tuple[int, str] | None) -> None:
    import requests

    part = path.with_name(path.name + ".part")
    start = part.stat().st_size if part.exists() else 0
    if start and expected and start >= expected[0]:
        start = 0
    headers = {"Accept-Encoding": "identity"}
    if start:
        headers["Range"] = f"bytes={start}-"
    with requests.get(url, stream=True, timeout=(12, 90), headers=headers) as resp:
        resp.raise_for_status()
        if resp.status_code == 206 and not resp.headers.get(
            "Content-Range", ""
        ).startswith(f"bytes {start}-"):
            raise ValueError("下载偏移不一致")
        mode = "ab" if resp.status_code == 206 else "wb"
        with part.open(mode) as dst:
            for block in resp.iter_content(1024 * 1024):
                dst.write(block)
    if expected:
        if part.stat().st_size != expected[0]:
            raise ValueError("文件未完整下载")
        with part.open("rb") as src:
            hasher = hashlib.sha256()
            for buf in iter(lambda: src.read(2**20), b""):
                hasher.update(buf)
        if hasher.hexdigest() != expected[1]:
            part.unlink()
            raise ValueError("权重 SHA-256 不匹配")
    elif path.suffix == ".json":
        try:
            json.loads(part.read_bytes())
        except ValueError:
            part.unlink()
            raise
    part.replace(path)


def _ensure(spec: tuple[str, str]) -> None:
    repo, filename = spec
    if _cached(repo, filename):
        return
    if os.getenv("HF_HUB_OFFLINE", "").lower() in {"1", "true", "yes", "on"}:
        raise FileNotFoundError(f"离线模式缺少 {repo}/{filename}，请先联网运行 setup。")

    from filelock import FileLock

    path = model_dir(repo) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock"):
        if _cached(repo, filename):
            return
        default = (
            "https://www.modelscope.cn,https://hf-mirror.com,https://huggingface.co"
        )
        sources = os.getenv("LUMEN_HF_ENDPOINTS") or os.getenv("HF_ENDPOINT") or default
        errors = []
        print(f"Downloading {repo}/{filename}", file=sys.stderr, flush=True)
        for attempt in range(2):
            if attempt:
                sleep(1)
            for base in sources.split(","):
                base = base.strip().rstrip("/")
                if base in {"https://www.modelscope.cn", "https://modelscope.cn"}:
                    url = f"{base}/models/{repo}/resolve/master/{filename}"
                else:
                    url = f"{base}/{repo}/resolve/{_REVISIONS[repo]}/{filename}"
                try:
                    _fetch(url, path, _WEIGHTS.get(spec))
                    return
                except (OSError, ValueError) as exc:
                    # Do not report proxy credentials, signed URLs, or query strings.
                    status = getattr(
                        getattr(exc, "response", None), "status_code", None
                    )
                    if status == 416:
                        path.with_name(path.name + ".part").unlink(missing_ok=True)
                    errors.append(f"HTTP {status}" if status else type(exc).__name__)
        raise RuntimeError(
            f"无法下载 {repo}/{filename} ({', '.join(errors)})，请检查网络、LUMEN_HF_ENDPOINTS 或设置 {OVERRIDES[repo]}。"
        )


def ensure_models(profile: str, groups: list[str] | None = None) -> None:
    specs = []
    for group in groups or PROFILES[profile]:
        for repo in PROFILES[profile][group]:
            if os.getenv(OVERRIDES[repo]):
                if not (model_dir(repo) / "config.json").is_file():
                    raise FileNotFoundError(
                        f"请检查 {OVERRIDES[repo]} 目录下的 config.json"
                    )
                continue
            specs.extend(
                (repo, name) for name in _FILES[repo] if not _cached(repo, name)
            )
    if specs:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(_ensure, specs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("groups", nargs="*")
    args = parser.parse_args()
    ensure_models(args.profile, args.groups)
