"""Reproducible retrieval and classification checks. No files are moved."""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(PROJECT))

from scripts.download_data import coco_members

CASES = json.loads(Path(__file__).with_name("evaluation.json").read_text("utf-8"))
TOPICS = CASES["topics"]
GOLD = {key: label for label, members in TOPICS.items() for key in members}


def coco_cases(archive_path):
    """Read YOLO category IDs only here, after indexing, from the original archive."""
    positives = defaultdict(set)
    with zipfile.ZipFile(archive_path) as archive:
        names = set(coco_members(archive))
        for name in names:
            label = f"coco128/labels/train2017/{Path(name).stem}.txt"
            if label not in archive.namelist():
                continue
            if archive.getinfo(label).file_size > 1024 * 1024:
                raise ValueError("COCO 标注文件过大")
            for line in archive.read(label).decode().splitlines():
                if line.strip():
                    positives[int(line.split()[0])].add(name)
    if not positives:
        raise ValueError("图片评测需要原始 COCO128 压缩包中的标签")
    return names, {q: positives[n] for q, n in CASES["image_queries"].items()}


def retrieval(lib, kind, keys, cases, strategy):
    records, skipped = [], []
    for question, relevant in cases.items():
        target = set(relevant).intersection(keys.values())
        if not target:
            skipped.append(question)
            continue
        start = time.perf_counter()
        hits = lib.search(question, kind, 5, ids=list(keys), strategy=strategy)
        elapsed = 1000 * (time.perf_counter() - start)
        retrieved = [keys[r["id"]] for r in hits]
        rank = next((i for i, key in enumerate(retrieved, 1) if key in target), None)
        records.append(
            dict(
                query=question,
                expected=sorted(target),
                top5=retrieved,
                rank=rank,
                recall=len(target.intersection(retrieved)) / len(target),
                milliseconds=round(elapsed, 2),
            )
        )
    if not records:
        raise ValueError("本次语料没有匹配的评测样本，请先下载并导入作业数据")
    latencies = [r["milliseconds"] for r in records]
    return {
        "queries": len(records),
        "skipped": skipped,
        "hit_at_5": statistics.mean(int(r["rank"] is not None) for r in records),
        "mrr_at_5": statistics.mean(1 / r["rank"] if r["rank"] else 0 for r in records),
        "recall_at_5": statistics.mean(r["recall"] for r in records),
        "first_ms": latencies[0],
        "warm_median_ms": statistics.median(latencies[1:])
        if len(latencies) > 1
        else None,
        "records": records,
    }


def classification(lib, papers):
    start = time.perf_counter()
    predictions = lib.classify(list(papers), list(TOPICS))
    elapsed = time.perf_counter() - start
    predicted = {p["id"]: p["topic"] for p in predictions}
    reviewed = {p["id"] for p in predictions if p.get("reviewed")}
    records = [
        dict(paper=k, expected=GOLD[k], predicted=predicted[i], reviewed=i in reviewed)
        for i, k in papers.items()
    ]
    f1 = {}
    for label in TOPICS:
        correct = sum(r["expected"] == r["predicted"] == label for r in records)
        support = sum(r["expected"] == label for r in records)
        count = sum(r["predicted"] == label for r in records)
        if count + support > 0:
            f1[label] = 2 * correct / (support + count)
    return dict(
        papers=len(records),
        reviewed=len(reviewed),
        accuracy=statistics.mean(int(r["predicted"] == r["expected"]) for r in records),
        macro_f1=statistics.mean(f1.values()),
        f1_by_topic=f1,
        seconds=round(elapsed, 2),
        records=records,
    )


def evaluate(lib, only="all", strategy="hybrid", archive=None):
    with lib.connection() as db:
        ready = {
            row[0]
            for row in db.execute(
                "SELECT DISTINCT id FROM vectors WHERE profile=?", (lib.profile,)
            )
        }
    files = [item for item in lib.items() if item["id"] in ready]
    papers = {}
    for item in files:
        match = re.search(r"\b(\d{4}\.\d{4,5})(?:v\d+)?\b", item["name"])
        if item["kind"] == "paper" and match and match[1] in GOLD:
            papers[item["id"]] = match[1]
    report = dict(
        version=CASES["version"],
        date=datetime.now(timezone.utc).isoformat(),
        profile=lib.profile,
        device=os.environ.get("LUMEN_DEVICE", "auto"),
        available_papers=len(set(papers.values())),
        missing_papers=sorted(GOLD.keys() - set(papers.values())),
    )
    if only in {"all", "papers", "classify"} and not papers:
        raise ValueError("未发现带 arXiv 编号且已索引的作业论文")
    if only in {"all", "papers"}:
        methods = (
            ["bm25", "dense", "rrf", "hybrid"] if strategy == "all" else [strategy]
        )
        report["papers"] = {}
        for method in methods:
            print(f"文献搜索 · {method}", flush=True)
            report["papers"][method] = retrieval(
                lib, "paper", papers, CASES["paper_queries"], method
            )
    if only in {"all", "images"}:
        names, cases = coco_cases(archive or lib.root / ".downloads/coco128.zip")
        images = {
            i["id"]: i["name"]
            for i in files
            if i["kind"] == "image" and i["name"] in names
        }
        report["available_images"] = len(set(images.values()))
        report["missing_images"] = sorted(names - set(images.values()))
        print("图文检索 · COCO128", flush=True)
        report["images"] = retrieval(lib, "image", images, cases, "dense")
    if only in {"all", "classify"}:
        print("六方向论文分类", flush=True)
        ai = lib.gen.available and os.environ.get("LUMEN_AI_CLASSIFY", "1") == "1"
        report["classification"] = dict(
            generator=lib.gen.name if ai else None, **classification(lib, papers)
        )
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="在已索引的课程样本上评测当前模式，无需复制或移动原文件。"
    )
    parser.add_argument("--root", type=Path, default=PROJECT / "data")
    parser.add_argument("--profile", choices=["lite", "pro"], default="lite")
    parser.add_argument(
        "--only", choices=["all", "papers", "images", "classify"], default="all"
    )
    parser.add_argument(
        "--strategy",
        choices=["bm25", "dense", "rrf", "hybrid", "all"],
        default="hybrid",
    )
    parser.add_argument("--archive", type=Path, help="完整的 coco128.zip 路径")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    from backend.library import Library

    try:
        lib = Library(profile=args.profile, root=args.root)
        report = evaluate(lib, args.only, args.strategy, args.archive)
        dest = args.out or lib.root / f"benchmark-{args.profile}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))

    def summary(obj):
        if isinstance(obj, dict):
            return {k: summary(v) for k, v in obj.items() if k != "records"}
        return round(obj, 4) if isinstance(obj, float) else obj

    print(json.dumps(summary(report), indent=2, ensure_ascii=False))
    print(f"已保存逐题结果 {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
