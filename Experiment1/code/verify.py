"""检查 CSV 格式。提供课程 JSON 时，另核对原标签和候选词表。"""
import argparse
import csv
import json
from pathlib import Path


def verify(annotation, result, k):
    with result.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["filename", "wrong_label", "true_label"]:
            raise ValueError("请依次使用 filename、wrong_label 和 true_label 三列")
        rows = list(reader)
    for i, row in enumerate(rows, start=2):
        if None in row or any(not (v or "").strip() for v in row.values()):
            raise ValueError(f"第 {i} 行需要三个非空字段")
        if row["wrong_label"].strip() == row["true_label"].strip():
            raise ValueError(f"第 {i} 行的原标签与建议标签相同")
    if k <= 0 or len(rows) != k or len({r["filename"].strip() for r in rows}) != k:
        raise ValueError(f"需要 {k} 条互不重复的记录")
    if annotation is None:
        print(f"格式检查通过。共 {k} 个不同文件，三列非空且原标签与建议标签不同。未核对课程标注。")
        return

    data = json.loads(annotation.read_text(encoding="utf-8"))
    original = {item["filename"]: item["annotation_cls"] for item in data}
    vocabulary = set(original.values())
    if len(original) != len(data):
        raise ValueError("标注中有重复文件名")
    for row in rows:
        name, label = row["filename"], row["true_label"]
        if name not in original or label not in vocabulary or original[name] == label:
            raise ValueError(f"无效的记录 {row}")
        if row["wrong_label"] != original[name]:
            raise ValueError(f"{name} 的 wrong_label 与原始 annotation_cls 不一致")
    print(f"检查通过。共 {len(rows)} 个不同文件，错误标签与原标注一致，纠正标签均在词表内且与原标注不同。")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv-only", action="store_true", help="仅检查 CSV 结构和记录，不读取课程标注")
    p.add_argument("annotation", type=Path, nargs="?", help="课程原始 JSON")
    p.add_argument("result", type=Path, help="待检查的 CSV")
    p.add_argument("--k", type=int, default=50)
    args = p.parse_args()
    if args.csv_only and args.annotation is not None:
        p.error("使用 --csv-only 时只传入 CSV 文件")
    if not args.csv_only and args.annotation is None:
        p.error("请在 CSV 前提供课程标注 JSON，或使用 --csv-only 仅检查格式")
    verify(args.annotation, args.result, args.k)
