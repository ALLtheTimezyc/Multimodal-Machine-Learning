"""Download the course samples into data/papers and data/images. Safe to rerun."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parents[1]
PAPERS = json.loads(Path(__file__).with_name("papers.json").read_text("utf-8"))
COCO = "https://github.com/ultralytics/assets/releases/download/v0.0.0/coco128.zip"
JPEG = re.compile(r"coco128/images/train2017/(\d{12}\.jpg)")
MB = 1024 * 1024


def paper_filename(row):
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " -", row["title"]).strip()
    return f"{title} [{row['id']}].pdf"


def is_pdf(file):
    with file.open("rb") as f:
        if f.read(5) != b"%PDF-":
            return False
        f.seek(max(0, file.stat().st_size - 4096))
        # Full PDF parsing is done by the indexer, never on parallel download workers.
        return b"%%EOF" in f.read()


def coco_members(archive):
    entries = {}
    for info in archive.infolist():
        match = JPEG.fullmatch(info.filename)
        if not match:
            continue
        if match[1] in entries or not 0 < info.file_size <= 16 * MB:
            raise ValueError("COCO128 图片条目异常")
        entries[match[1]] = info
    if len(entries) != 128:
        raise ValueError(f"应有 128 张 COCO 图片，实际 {len(entries)} 张")
    return entries


def is_coco(file):
    with zipfile.ZipFile(file) as archive:
        return bool(coco_members(archive))


def install(dest, write, validate):
    """Write, check, then publish as a new name only, even on concurrent reruns."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink():
        raise ValueError(f"不写入符号链接 {dest.name}")
    if dest.exists():
        if validate(dest):
            return "已有"
        raise ValueError(f"已有文件未通过验证，保留原件，请检查 {dest.name}")
    temp = tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".part")
    tmp = Path(temp.name)
    try:
        with temp as f:
            write(f)
        if not validate(tmp):
            raise ValueError("文件格式或完整性错误")
        try:
            os.link(tmp, dest)
        except FileExistsError:
            raise
        except OSError:
            # The shared volume or an external disk may not support hard links.
            with tmp.open("rb") as src, dest.open("xb") as dst:
                try:
                    shutil.copyfileobj(src, dst)
                    dst.flush()
                except BaseException:
                    dst.close()
                    dest.unlink(missing_ok=True)
                    raise
    finally:
        tmp.unlink(missing_ok=True)
    return "完成"


def fetch(url, dest, validate, limit_mb):
    def write(file):
        with requests.get(
            url,
            stream=True,
            timeout=(15, 80),
            headers={"User-Agent": "Lumen-course-samples/1.0"},
        ) as res:
            res.raise_for_status()
            if "text/html" in res.headers.get("Content-Type", "").lower():
                raise ValueError("返回了 HTML 页面")
            for block in res.iter_content(256 * 1024):
                if file.tell() + len(block) > limit_mb * MB:
                    raise ValueError("超过下载大小限制")
                file.write(block)

    for attempt in range(4):
        try:
            return install(dest, write, validate)
        except (requests.RequestException, ValueError, zipfile.BadZipFile) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if attempt == 3 or dest.exists() or status in {401, 403, 404, 410}:
                # Do not echo a proxy URL, access token, or signed redirect.
                raise RuntimeError(
                    f"HTTP {status}" if status else type(exc).__name__
                ) from None
            time.sleep((10 if status == 429 else 2) * 2**attempt)


def download_paper(root, row):
    base = os.getenv("LUMEN_ARXIV_BASE", "https://arxiv.org/pdf").rstrip("/")
    return fetch(
        f"{base}/{row['id']}", root / "papers" / paper_filename(row), is_pdf, 512
    )


def download_images(root):
    # Keep the official archive as a cache for optional evaluation. Do not unpack labels.
    path = root / ".downloads/coco128.zip"
    fetch(os.getenv("LUMEN_COCO_URL", COCO), path, is_coco, 64)
    with zipfile.ZipFile(path) as archive:
        entries = coco_members(archive)
        for name, member in entries.items():
            content = archive.read(member)
            if not content.startswith(b"\xff\xd8") or not content.endswith(b"\xff\xd9"):
                raise ValueError(f"损坏的图像 {name}")
            install(
                root / "images" / name,
                lambda f: f.write(content),
                lambda p: (
                    p.stat().st_size == len(content) and p.read_bytes() == content
                ),
            )
    return "128 张图片已验证"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="下载作业的 50 篇论文与 COCO128。重跑会跳过有效文件。"
    )
    parser.add_argument("--root", type=Path, default=PROJECT / "data")
    parser.add_argument("--only", choices=("papers", "images", "all"), default="all")
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    args = parser.parse_args(argv)
    tasks, failed = {}, []
    root = args.root.expanduser().resolve()
    if any(
        (root / directory).is_symlink()
        for directory in (".downloads", "images", "papers")
    ):
        parser.error("数据目录内的下载子目录不能是符号链接")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        if args.only != "papers":
            tasks[pool.submit(download_images, root)] = "COCO128"
        if args.only != "images":
            for row in PAPERS:
                tasks[pool.submit(download_paper, root, row)] = row["id"]
        for i, job in enumerate(as_completed(tasks), 1):
            label = tasks[job]
            try:
                result = job.result()
            except Exception as exc:
                result = f"失败 {exc}"
                failed.append(label)
            print(f"[{i:02d}/{len(tasks)}] {label}  {result}", flush=True)
    if failed:
        print("未完成，可重试", ", ".join(failed))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
