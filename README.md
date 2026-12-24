# 多模态机器学习 · 课程作业

| 作业 | 实验报告 | 结果与演示 | 代码与复现 |
| --- | --- | --- | --- |
| **一 · 噪声标签检测与纠正** | [PDF · 6 页](Experiment1/实验报告.pdf) | [50 条纠正结果](Experiment1/results.csv) | [CLIP 推理与核验](Experiment1/) |
| **二 · Lumen 文献与图像管理助手** | [PDF · 22 页](Experiment2/docs/report.pdf) | [界面截图](Experiment2/docs/screenshots/) · [逐题评测](Experiment2/docs/metrics/) | [Lite 与 Pro 运行说明](Experiment2/) |

两份作业分别放在 `Experiment1/` 和 `Experiment2/`。报告、结果表和截图可直接在 GitHub 查看。复现实验时请为两份作业分别创建 Python 环境，避免依赖版本冲突。

## 作业一　从 441 张图像中找出 50 条错标

[实验一](Experiment1/)使用 CLIP ViT-L/14@336px 比较图像与 97 个类别的匹配程度，以最强替代标签相对原标注的得分差排序。四组实验选出了相同的 50 张图，其中 49 张的纠正标签在四组中完全一致。报告第 5–6 页的纠正图录与 [CSV](Experiment1/results.csv) 顺序一致。

[![作业一报告中的纠正示例，包括菠萝蜜、管风琴和盘式制动器](Experiment1/examples.png)](Experiment1/实验报告.pdf)

**核验提交结果**只需 Python 标准库和课程提供的原始标注。将 `experiment_1_infos.json` 放到 `Experiment1/data/` 后，在仓库根目录运行以下命令。

```bash
python Experiment1/code/verify.py Experiment1/data/experiment_1_infos.json Experiment1/results.csv
```

如需重新提取图文特征和计算排名，请另备课程图片压缩包，按[作业一复现步骤](Experiment1/code/README.md#复现实验)执行。实验使用 Python 3.10，支持 CPU 或 CUDA。

## 作业二　用中文检索文献和图片

[Lumen](Experiment2/) 支持导入论文、导入图片、单篇归档、批量整理、文献检索和以文搜图。普通电脑用 Lite 就能完成六项核心操作。Pro 在单张 H100 上使用 Qwen3-32B-AWQ 和 Qwen2.5-VL-7B-Instruct，增加带引用的论文问答和图片理解。

[![Lumen 工作台，展示文献、图片与研究方向](Experiment2/docs/screenshots/home.png)](Experiment2/docs/screenshots/)

### 在仓库根目录启动 Lite

使用独立的 Python 3.11 或 3.12 环境。仓库内含已构建的前端，首次安装和下载检索模型需要联网。也可以只运行 `python main.py --help` 查看命令。

```bash
python -m pip install -r requirements.txt
python main.py setup --profile lite
python main.py serve --profile lite
```

打开 [http://127.0.0.1:8765](http://127.0.0.1:8765) 后可以导入自己的论文或图片。根目录的 `main.py` 和 [Experiment2/main.py](Experiment2/main.py) 共用同一个入口，默认数据目录为 `Experiment2/data/`。要复现 50 篇论文与 128 张图片的演示，请在 [Experiment2](Experiment2/) 目录内按[课程样本说明](Experiment2/README.md#3-用课程样本复现界面)运行。

- [六项命令和参数示例](Experiment2/README.md#六个课程命令)包含带 `--dry-run` 的分类预览。去掉该参数会移动原件。
- [单卡 Pro 部署](Experiment2/README.md#pro-单卡部署)介绍模型准备、启动与问答评测。查看已有报告和使用 Lite 无需 GPU。
- [评测方法与局限](Experiment2/docs/benchmark.md)解释检索、分类和问答的计分方式。两种模式在这批课程样本上的论文分类均为 45/50。

### 复现与测试

在作业二的 Python 环境中运行 `python -m pip install -r Experiment2/requirements-dev.txt`，然后从仓库根目录执行 `python -m pytest -q`。44 项离线测试使用临时资料库和模型替身。真实模型的评测结果另见[实验记录](Experiment2/docs/metrics/)。

仓库保留两份作业的源码、依赖清单、报告及实验结果。课程原始数据和模型权重需按各自的说明另行准备，索引由程序在本机生成。
