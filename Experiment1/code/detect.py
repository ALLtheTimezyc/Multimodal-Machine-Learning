"""利用图文匹配和留一视觉近邻，按指定的噪声数量输出纠错名单。"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from encode import MODEL, encode


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def visual_support(v, text_scores, y):
    """只允许图文首选与原标签相符的其他图片充当该类参照。"""
    sim = v @ v.T
    np.fill_diagonal(sim, -np.inf)
    # 每张图单独确定背景相似度。去掉自身，避免设阈值时混入自己。
    background = np.quantile(sim[np.isfinite(sim)].reshape(len(y), -1), .95, axis=1)
    anchor = text_scores.argmax(axis=1) == y
    bonus = np.zeros_like(text_scores)
    for c in range(text_scores.shape[1]):
        mask = anchor & (y == c)
        if mask.any():
            best = sim[:, mask].max(axis=1)
            bonus[:, c] = np.maximum(0, best - background)
    return bonus


def score_variants(visual, text, y, weight):
    """先归一化视图和提示的均值，再做余弦相似度计算。"""
    v = unit(visual.mean(axis=1))
    t = unit(text.mean(axis=1))
    base = visual[:, 0] @ text[:, 0].T
    center = visual[:, 0] @ t.T
    multi = v @ t.T
    support = visual_support(v, multi, y)
    scores = {"single": base, "prompts": center, "views": multi,
              "fusion": multi + weight * support}
    return scores, support


def rank_noise(scores, y):
    """比较最强的其他类别与标注类别。排序稳定，同分按输入顺序。"""
    rows = np.arange(len(y))
    alt = scores.copy()
    alt[rows, y] = -np.inf
    proposed = alt.argmax(axis=1)
    margin = alt[rows, proposed] - scores[rows, y]
    order = np.argsort(-margin, kind="stable")
    return order, proposed, margin


def export(out, features, k, weight):
    names, labels, y = (features[key] for key in ("names", "classes", "y"))
    if not 0 < k < len(y):
        raise ValueError("k 必须介于 1 与样本数减 1 之间")
    variants, support = score_variants(features["visual"], features["text"], y, weight)
    ranks = {key: rank_noise(matrix, y) for key, matrix in variants.items()}
    order, proposed, margin = ranks["fusion"]
    top = order[:k]
    out.mkdir(parents=True, exist_ok=True)
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["filename", "wrong_label", "true_label"])
        w.writerows((names[i], labels[y[i]], labels[proposed[i]]) for i in top)

    details = out / "diagnostics"
    details.mkdir(exist_ok=True)
    with (details / "ranking.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "filename", "annotation_cls", "best_other_class", "selected",
                    "original_score", "other_score", "margin", "views_margin"])
        s = variants["fusion"]
        for rank, i in enumerate(order, 1):
            w.writerow([rank, names[i], labels[y[i]], labels[proposed[i]], int(rank <= k),
                        f"{s[i, y[i]]:.7f}", f"{s[i, proposed[i]]:.7f}",
                        f"{margin[i]:.7f}", f"{ranks['views'][2][i]:.7f}"])

    # 各种设置对同一图片的原始得分和首选类别，供复查细粒度类别的分歧。
    with (details / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "filename", "setting", "top1", "top1_score", "top2",
                    "top2_score", "annotation_cls", "original_score"])
        for rank, i in enumerate(order, 1):
            for key, matrix in variants.items():
                a, b = np.argsort(-matrix[i], kind="stable")[:2]
                w.writerow([rank, names[i], key, labels[a], f"{matrix[i,a]:.7f}",
                            labels[b], f"{matrix[i,b]:.7f}", labels[y[i]], f"{matrix[i,y[i]]:.7f}"])

    drops = -np.diff(margin[order])
    summary = {"images": len(y), "classes": len(labels), "top_k": k, "weight": weight,
               "selected_original_classes": len(set(y[top])),
               "selected_new_classes": len(set(proposed[top])),
               "largest_drop_after_rank": int(drops.argmax()) + 1,
               "largest_drop": float(drops.max()), "drop_at_k": float(drops[k-1]),
               "variants": {}, "sensitivity": {}}
    for name, (idx, pred, gap) in ranks.items():
        common = np.intersect1d(idx[:k], top)
        summary["variants"][name] = {
            "disagreements": int((gap > 0).sum()),
            "overlap_with_fusion": len(common),
            "same_corrections": int((pred[common] == proposed[common]).sum()),
            "last_selected": float(gap[idx[k - 1]]),
            "first_excluded": float(gap[idx[k]]),
        }
    for value in (0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.50):
        idx, pred, gap = rank_noise(variants["views"] + value * support, y)
        common = np.intersect1d(idx[:k], top)
        summary["sensitivity"][str(value)] = {
            "disagreements": int((gap > 0).sum()),
            "overlap_with_fusion": len(common),
            "same_corrections": int((pred[common] == proposed[common]).sum()),
            "drop_at_k": float(gap[idx[k - 1]] - gap[idx[k]]),
        }
    result = json.dumps(summary, ensure_ascii=False, indent=2)
    (details / "summary.json").write_text(result + "\n", encoding="utf-8")
    print(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"), help="原始 JSON 和图片所在目录")
    parser.add_argument("--model", default=MODEL, help="CLIP 模型目录，未指定时下载指定版本")
    parser.add_argument("--out", type=Path, default=Path("output"))
    parser.add_argument("--k", type=int, default=50)
    parser.add_argument("--weight", type=float, default=0.15, help="近邻支持权重")
    parser.add_argument("--batch", type=int, default=8, help="每批原图数，每张产生四个视图")
    parser.add_argument("--device", default="auto", help="auto / cpu / cuda / cuda:0")
    parser.add_argument("--features", type=Path, help="复用已有特征文件，跳过模型推理")
    parser.add_argument("--save-features", action="store_true", help="保存特征以便重复统计")
    args = parser.parse_args()
    if args.batch <= 0 or args.weight < 0:
        parser.error("batch 应为正数，weight 应为非负数")
    if args.features:
        with np.load(args.features, allow_pickle=False) as z:
            features = dict(z)
    else:
        features = encode(args.data, args.model, args.device, args.batch)
    export(args.out, features, args.k, args.weight)
    if args.save_features:
        np.savez_compressed(args.out / "diagnostics" / "embeddings.npz", **features)


if __name__ == "__main__":
    main()
