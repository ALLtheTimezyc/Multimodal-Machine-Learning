"""Parsing, document spans and safe filesystem operations."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import unicodedata
from pathlib import Path

from PIL import Image, ImageOps
import pymupdf as fitz

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff", ".tif", ".gif"}
PAPER_EXT = {".pdf"}
TOPICS = ["CV", "NLP", "Multimodal", "Generative", "RL", "Embodied"]
DOMAINS = {
    "cv": "Computer vision 计算机视觉 image recognition, object detection, segmentation, vision transformer, visual feature learning",
    "nlp": "Natural language processing 自然语言处理 language models, text retrieval, NLP, machine translation and language reasoning",
    "multimodal": "Multimodal learning 多模态学习 vision-language models, joint image text training, visual instruction tuning, image captioning",
    "generative": "Generative models 生成模型 image and video generation, diffusion, flow matching, autoencoders, generative adversarial networks",
    "rl": "Reinforcement learning 强化学习 policy optimization, control, reward learning, environment agents, Q-learning",
    "embodied": "Embodied intelligence 具身智能 robotics, robotic manipulation, vision-language-action models, world models, prediction and planning",
}
ALIASES = {
    "computer vision": "cv",
    "计算机视觉": "cv",
    "natural language processing": "nlp",
    "自然语言处理": "nlp",
    "多模态学习": "multimodal",
    "多模态": "multimodal",
    "generative models": "generative",
    "生成模型": "generative",
    "reinforcement learning": "rl",
    "强化学习": "rl",
    "embodied ai": "embodied",
    "具身智能": "embodied",
}


def topic_description(label):
    key = ALIASES.get(label.lower(), label.lower())
    return DOMAINS.get(key, label + " research papers · 研究主题与方法")


def validate_topic(name: str) -> str:
    if (
        not isinstance(name, str)
        or not name
        or name.strip(" .") != name
        or len(name) > 80
        or re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
        or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", name)
    ):
        raise ValueError(f"不可用的分类名称 {name!r}")
    return name


def digest(path: Path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def move_unique(src: Path, dest: Path):
    """No clobber, including across filesystems. Unlink only after a complete copy."""
    if src == dest:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dest)
    except FileExistsError:
        raise
    except OSError:
        with src.open("rb") as a, dest.open("xb") as b:
            try:
                shutil.copyfileobj(a, b)
                b.flush()
                os.fsync(b.fileno())
            except BaseException:
                dest.unlink(missing_ok=True)
                raise
    try:
        src.unlink()
    except OSError:
        dest.unlink(missing_ok=True)
        raise


def cleaned(text):
    text = unicodedata.normalize("NFKC", text).replace("\x00", "")
    return re.sub(r"\s+", " ", re.sub(r"(?<=[a-z])-\s*\n(?=[a-z])", "", text)).strip()


def segments(text, width=175, overlap=24):
    # Split CJK text even without spaces. Never lose the page boundary.
    tokens = re.findall(r"[\u3400-\u9fff]|[^\s\u3400-\u9fff]{1,32}\s*", text)
    for start in range(0, len(tokens), width - overlap):
        yield "".join(tokens[start : start + width]).strip()
        if start + width >= len(tokens):
            break


def read_document(path):
    """Return metadata and (1-based page, chunk) tuples. Empty/scanned PDFs are reported."""
    if path.suffix.lower() in IMAGE_EXT:
        with Image.open(path) as img:
            if img.width * img.height > 50_000_000:
                raise ValueError("图片像素数超过限制")
            img.load()
            width, height = ImageOps.exif_transpose(img).size
        return dict(kind="image", title=path.stem, width=width, height=height), [
            (0, "")
        ]
    with fitz.open(path) as pdf:
        if not pdf.is_pdf or pdf.needs_pass:
            raise ValueError("PDF 格式无效或已加密")
        meta = pdf.metadata or {}
        # Respect the PDF stream order. Sorting entire lines by y interleaves columns.
        pages = []
        for page in pdf:
            blocks = [b[4] for b in page.get_text("blocks", sort=False) if b[6] == 0]
            pages.append(cleaned("\n".join(blocks)))
        spans = [
            (i, s)
            for i, page in enumerate(pages, 1)
            for s in segments(page)
            if len(s) >= 8
        ]
        if not spans:
            raise ValueError("没有可提取的文本，请先做 OCR")
        first = " ".join(pages[:2])
        title = cleaned(meta.get("title", ""))
        if not 6 <= len(title) <= 250 or title.lower().startswith(
            ("untitled", "microsoft word", "arxiv:", "template")
        ):
            title = re.sub(r"\s*\[\d{4}\.\d{4,5}\]$", "", path.stem.replace("_", " "))
            if len(title) < 10 or re.fullmatch(r"[\d.v -]+", title):
                blocks = pdf[0].get_text("dict", flags=0)["blocks"]
                lines = [
                    (
                        max(s["size"] for s in line["spans"]),
                        cleaned("".join(s["text"] for s in line["spans"])),
                    )
                    for b in blocks
                    for line in b.get("lines", [])
                    if line["spans"]
                ]
                title = max(
                    (
                        pair
                        for pair in lines
                        if len(pair[1]) > 5 and "arXiv:" not in pair[1]
                    ),
                    default=(0, title),
                )[1][:250]
        match = re.search(r"(?i)\babstract\b[\s.:—-]*|摘\s*要[\s：:]*", first)
        abstract = first[match.end() :] if match else first
        abstract = re.split(
            r"(?i)\b(?:1\.?\s+)?introduction\b|关键词|1\s*引言|\bkeywords\b", abstract
        )[0].strip()
        arxiv = re.search(r"arXiv:\s*(\d{2})\d{2}\.\d+", first, re.I)
        year = re.search(
            r"(?:19|20)\d\d", (meta.get("creationDate") or "") + " " + first[:1400]
        )
        return dict(
            kind="paper",
            title=title,
            pages=len(pages),
            authors=cleaned(meta.get("author", ""))[:500],
            year=("20" + arxiv[1]) if arxiv else year[0] if year else "",
            abstract=(abstract or first)[:1800],
        ), spans


def thumbnail(item, dest):
    if dest.exists():
        return dest
    if item["kind"] == "paper":
        with fitz.open(item["path"]) as pdf:
            pix = pdf[0].get_pixmap(dpi=80, colorspace=fitz.csRGB)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            image.thumbnail((400, 530))
    else:
        with Image.open(item["path"]) as im:
            image = ImageOps.exif_transpose(im).convert("RGB")
            image.thumbnail((680, 600))
    dest.parent.mkdir(exist_ok=True, parents=True)
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
        image.save(temp, "JPEG", quality=84, optimize=True)
    os.replace(temp.name, dest)
    return dest
