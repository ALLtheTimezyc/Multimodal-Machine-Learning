"""只检查结果格式、数量及标签合法性，不读取答案，也不评估准确率。"""
import argparse
import csv
import json
from pathlib import Path


def verify(annotation, result, k):
    data = json.loads(annotation.read_text(encoding="utf-8"))
    original = {item["filename"]: item["annotation_cls"] for item in data}
    vocabulary = set(original.values())
    if len(original) != len(data):
        raise ValueError("标注中有重复文件名")
    with result.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["filename", "wrong_label", "true_label"]:
            raise ValueError("请依次使用 filename、wrong_label 和 true_label 三列")
        rows = list(reader)
    if len(rows) != k or len({r["filename"] for r in rows}) != k:
        raise ValueError(f"需要 {k} 条互不重复的记录")
    for row in rows:
        name, label = row["filename"], row["true_label"]
        if None in row or name not in original or label not in vocabulary or original[name] == label:
            raise ValueError(f"无效的记录 {row}")
        if row["wrong_label"] != original[name]:
            raise ValueError(f"{name} 的 wrong_label 与原始 annotation_cls 不一致")
    print(f"检查通过。共 {len(rows)} 个不同文件，错误标签与原标注一致，纠正标签均在词表内且与原标注不同。")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("annotation", type=Path)
    p.add_argument("result", type=Path)
    p.add_argument("--k", type=int, default=50)
    args = p.parse_args()
    verify(args.annotation, args.result, args.k)
