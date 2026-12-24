"""Replay fixed paper and COCO probes via the same SSE endpoint as the browser.

Run against a local Lumen Pro server containing only the indexed course data.
Model inputs contain the question and selected resources, never the scoring rules.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from scripts.benchmark import CASES, coco_cases

# Each group must match. Numeric token boundaries keep 8 from matching 128.
FACTS = [
    (
        "1706.03762",
        "原始 Transformer 的基础模型使用多少个并行注意力头（attention heads）？",
        [r"(?<!\d)8(?!\d)|八个?"],
    ),
    (
        "1810.04805",
        "BERT 的掩码语言模型随机选择每个序列中百分之多少的 WordPiece 进行预测？",
        [r"15\s*[%％]|百分之十五"],
    ),
    (
        "1512.03385",
        "作者在 ImageNet 上评估的最深残差网络有多少层？",
        [r"(?<!\d)152(?!\d)|一百五十二"],
    ),
    (
        "2103.00020",
        "CLIP 预训练数据集包含多少对图像和文本？",
        [r"4\s*亿|四亿|400\s*(?:m|百万)|400,?000,?000"],
    ),
    (
        "1506.02640",
        "基础 YOLO 网络实时处理图片的帧率是多少？请排除 Fast YOLO。",
        [r"(?<!\d)45(?!\d)|四十五"],
    ),
    (
        "1406.2661",
        "GAN 中参与极小极大博弈的两个网络分别是什么？",
        [r"生成器|生成模型|generator", r"判别器|判别模型|discriminator"],
    ),
    (
        "2304.02643",
        "SA-1B 数据集包含多少张图片？请按图片数量回答。",
        [r"1,?100\s*万|一千一百万|11\s*(?:m|百万)|11,?000,?000"],
    ),
    (
        "1801.01290",
        "Soft Actor-Critic 的目标在期望回报以外，还最大化策略的哪个量？",
        [r"熵|entropy"],
    ),
    (
        "2010.11929",
        "ViT 将图像拆成什么基本单位作为 Transformer 输入？",
        [r"图像块|图像补丁|图块|小块|patch"],
    ),
    (
        "1707.06347",
        "PPO 的 clipped surrogate objective 对哪个比值做截断？",
        [r"概率|似然|probabilit|likelihood", r"比|ratio"],
    ),
]
OBJECTS = {
    1: "自行车",
    2: "汽车",
    3: "摩托车",
    4: "飞机",
    5: "公交车或大巴车",
    6: "火车",
    8: "船",
    9: "交通信号灯",
    14: "鸟",
    15: "猫",
    16: "狗",
    17: "马",
    20: "大象",
    22: "斑马",
    23: "长颈鹿",
    25: "伞",
    38: "网球拍",
    46: "香蕉",
    53: "披萨",
    77: "玩具熊",
}


def visual_cases(archive):
    _, labels = coco_cases(archive)
    pool = {n: labels[q] for q, n in CASES["image_queries"].items()}
    # Reuse the same pool of images for negatives. Skip any co-occurring class.
    ordered = [min(pool[k]) for k in OBJECTS]
    for i, (k, word) in enumerate(OBJECTS.items()):
        negative = next(n for n in ordered[i + 1 :] + ordered[:i] if n not in pool[k])
        question = f"这张图片中能看到{word}吗？只回答“是”或“否”。"
        for image in sorted([ordered[i], negative]):
            yield image, question, "是" if image in pool[k] else "否"


def chat(client, url, ids, question):
    start = time.monotonic()
    answer, sources, done, first = "", [], False, None
    with client.post(
        url + "/chat",
        json={"ids": ids, "query": question},
        stream=True,
        timeout=(5, 240),
    ) as rsp:
        rsp.raise_for_status()
        for line in rsp.iter_lines(chunk_size=1):
            if not line.startswith(b"data: "):
                continue
            item = json.loads(line[6:])
            if "error" in item:
                raise RuntimeError(item["error"])
            if "sources" in item:
                sources = item["sources"]
            if item.get("delta"):
                first = first or time.monotonic()
                answer += item["delta"]
            if item.get("done"):
                done = True
    if not (done and answer.strip() and first and sources):
        raise RuntimeError("问答未完整返回")
    if {s["id"] for s in sources} != set(ids):
        raise RuntimeError("实际引用来源与指定文件不一致")
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer)})
    return dict(
        question=question,
        answer=answer.strip(),
        first_ms=round(1000 * (first - start), 1),
        total_ms=round(1000 * (time.monotonic() - start), 1),
        evidence_files=[ids.index(s["id"]) + 1 for s in sources],
        evidence_pages=[s["page"] for s in sources],
        cited_pages=[sources[n - 1]["page"] for n in cited if 1 <= n <= len(sources)],
    )


def fact_hit(answer, patterns):
    text = re.sub(r"\[\d+\]", "", answer)
    return all(re.search(p, text, re.I) for p in patterns)


def summarize(rows):
    return dict(
        count=len(rows),
        matches=sum(int(x["match"]) for x in rows),
        median_ms=round(statistics.median(x["total_ms"] for x in rows), 1),
        first_median_ms=round(statistics.median(x["first_ms"] for x in rows), 1),
        records=rows,
    )


def run(port, archive, out):
    url = f"http://127.0.0.1:{port}/api"
    client = requests.Session()
    client.trust_env = False
    data = client.get(url + "/state", timeout=12).json()
    if data["profile"] != "pro" or not (data["vision"] and data["llm"]):
        raise ValueError("请启动带有文字与视觉模型的 Pro 服务")
    catalog = {v["name"]: v["id"] for v in data["items"]}
    result = dict(
        version=1,
        date=datetime.now(timezone.utc).isoformat(),
        models=data["models"],
        device=data["device"],
    )
    papers = []
    for num, query, patterns in FACTS:
        (key,) = [v for name, v in catalog.items() if num in name]
        row = chat(client, url, [key], query + " 用一句中文回答，并引用证据编号。")
        row.update(paper=num, match=fact_hit(row["answer"], patterns))
        print(num, row["answer"][:110], flush=True)
        papers.append(row)
    result["papers"] = summarize(papers)
    result["papers"]["with_citation"] = sum(bool(x["cited_pages"]) for x in papers)
    pair = ["2006.11239", "2010.02502"]
    keys = [next(v for name, v in catalog.items() if num in name) for num in pair]
    result["comparison"] = dict(
        papers=pair,
        **chat(
            client,
            url,
            keys,
            "DDPM 和 DDIM 的前向过程、采样方式有什么区别？每篇各用一句中文概括，并分别引用依据。",
        ),
    )
    visual = []
    for image, query, expected in visual_cases(archive):
        row = chat(client, url, [catalog[image]], query)
        response = row["answer"].strip("。.!！ \n\t")
        row.update(image=image, expected=expected, match=response == expected)
        visual.append(row)
        print(image, expected, row["answer"][:40], flush=True)
    result["vision"] = summarize(visual)
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for k in ("papers", "vision"):
        print(k, {a: b for a, b in result[k].items() if a != "records"})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=18765)
    p.add_argument("--archive", type=Path, default=ROOT / "data/.downloads/coco128.zip")
    p.add_argument("--out", type=Path, default=ROOT / "data/qa.json")
    args = p.parse_args()
    run(args.port, args.archive, args.out)
