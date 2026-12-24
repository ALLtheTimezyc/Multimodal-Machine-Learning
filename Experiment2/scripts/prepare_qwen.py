"""Download or verify the exact inference files used by the single-GPU profile."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from filelock import FileLock

PROJECT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(PROJECT))

from backend.enc_weights import _fetch

MANIFEST = json.loads(Path(__file__).with_name("qwen_files.json").read_text("utf-8"))


def validate(path, spec):
    if not path.is_file() or path.stat().st_size != spec[0]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == spec[1]


def prepare(folder, repo, name, spec, verify):
    path = folder / repo / name
    if path.exists() or verify:
        if not validate(path, spec):
            raise ValueError(f"文件缺失或校验失败，请检查 {path}。不会覆盖原文件。")
    else:
        if os.getenv("HF_HUB_OFFLINE", "0").lower() in {"1", "true", "on", "yes"}:
            raise ValueError("离线模式缺少文件 " + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(path) + ".lock"):
            if path.exists():
                if not validate(path, spec):
                    raise ValueError(f"文件校验失败 {path}")
                return
            sources = (
                os.getenv("LUMEN_HF_ENDPOINTS")
                or "https://www.modelscope.cn,https://hf-mirror.com,https://huggingface.co"
            )
            for base in sources.split(","):
                base = base.strip().rstrip("/")
                suffix = (
                    f"models/Qwen/{repo}/resolve/master"
                    if base in {"https://www.modelscope.cn", "https://modelscope.cn"}
                    else f"Qwen/{repo}/resolve/main"
                )
                try:
                    _fetch(f"{base}/{suffix}/{name}", path, tuple(spec))
                    break
                except (OSError, ValueError):
                    continue
            else:
                raise RuntimeError(f"{repo}/{name} 下载失败。请检查网络后重试。")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify", action="store_true", help="只做离线校验")
    p.add_argument(
        "--dir",
        type=Path,
        default=Path(os.getenv("LUMEN_MODELS", PROJECT / "data/models")) / "Qwen",
    )
    p.add_argument("--model", choices=list(MANIFEST))
    args = p.parse_args()
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [
            (repo, name, pool.submit(prepare, args.dir, repo, name, spec, args.verify))
            for repo, files in MANIFEST.items()
            if not args.model or args.model == repo
            for name, spec in files.items()
        ]
        for repo, name, future in tasks:
            future.result()
            print(f"SHA-256 OK  {repo}/{name}", flush=True)


if __name__ == "__main__":
    main()
