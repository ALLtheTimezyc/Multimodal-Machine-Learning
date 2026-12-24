"""Optional bilingual technical vocabulary. No file names, answer ids or benchmark labels."""

import re

TERMS = {
    "架构": "architecture",
    "注意力": "attention",
    "自注意力": "self attention",
    "机器翻译": "machine translation",
    "残差": "residual",
    "深度网络": "deep neural networks",
    "目标检测": "object detection",
    "识别": "recognition",
    "图像分类": "image classification",
    "分割": "segmentation",
    "提示": "prompt",
    "图像": "image",
    "图片": "image",
    "图像块": "image patches",
    "小块": "patches",
    "训练": "training",
    "卷积": "convolutional",
    "语言模型": "language models",
    "语言": "language",
    "视觉": "vision",
    "多模态": "multimodal",
    "双向": "bidirectional",
    "上下文": "context",
    "表示": "representations",
    "掩码": "masked",
    "检索": "retrieval",
    "问答": "question answering",
    "大模型": "large language models",
    "零样本": "zero shot",
    "描述": "caption",
    "预训练": "pretraining",
    "微调": "fine tuning",
    "对抗": "adversarial",
    "生成器": "generator",
    "判别器": "discriminator",
    "生成": "generation",
    "扩散": "diffusion",
    "去噪": "denoising",
    "采样": "sampling",
    "潜空间": "latent space",
    "高分辨率": "high resolution",
    "合成": "synthesis",
    "流匹配": "flow matching",
    "噪声": "noise",
    "推理": "reasoning",
    "对齐": "alignment",
    "策略": "policy",
    "强化学习": "reinforcement learning",
    "智能体": "agent",
    "游戏": "game",
    "雅达利": "Atari",
    "像素": "pixels",
    "离策略": "off policy",
    "最大熵": "maximum entropy",
    "随机": "stochastic",
    "奖励": "reward",
    "控制": "control",
    "视频": "video",
    "动作": "action",
    "具身": "embodied",
    "机器人": "robotics robot",
    "抓取": "robotic manipulation",
    "自监督": "self supervised",
    "预测": "prediction",
    "规划": "planning",
    "稠密": "dense",
    "稀疏": "sparse",
    "特征": "features",
    "优化": "optimization",
    "算法": "algorithm",
    "网络": "network",
    "物体": "object",
    "循环神经网络": "recurrent neural networks",
    "智能驾驶": "autonomous driving",
    "医疗": "medical",
    "物理": "physics",
    "数学": "mathematics",
    "数据集": "datasets",
    "分类": "classification",
    "生成模型": "generative models",
    "语义": "semantic",
    "自然语言": "natural language",
    "语音": "speech",
    "信号": "signal",
    "图神经网络": "graph neural networks",
}
PATTERN = re.compile(
    "|".join(sorted(TERMS, key=len, reverse=True)) + r"|[a-zA-Z][a-zA-Z\d.-]*"
)


def expand(query):
    if not re.search(r"[\u3400-\u9fff]", query):
        return ""
    words = PATTERN.findall(query)
    return (
        " ".join(dict.fromkeys(TERMS.get(w, w) for w in words))
        if any(w in TERMS for w in words)
        else ""
    )


# Phrase evidence supplements embeddings. Unknown labels remain valid user classes.
CLUES = {
    "cv": r"image (?:recognition|classification|segmentation)|object detection|visual features|image encoder|visual representation|image-level|computer vision|图像分类|目标检测",
    "nlp": r"language model|machine translation|text retrieval|sentence embedding|sequence transduction|question answering|text generation|language understanding|nlp\b|语言模型|机器翻译",
    "multimodal": r"multi-?modal|vision.and.language|vision.language|image.text|image.caption|visual question|visual instruction|natural language supervision|图文匹配|多模态",
    "generative": r"generative|diffusion|denoising|adversarial networks|image synthesis|flow matching|rectified flow|video generation|生成模型|扩散模型",
    "rl": r"reinforcement learning|policy optimization|actor.critic|reward signal|q-learning|value function|强化学习",
    "embodied": r"robot|manipulation|embodied|vision.language.action|motor control|robotic control|机器人|具身",
}
