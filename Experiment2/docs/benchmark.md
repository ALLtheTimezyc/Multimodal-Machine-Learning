# 课程样本与复现实验

## 从空目录开始

从课程仓库根目录执行一次 `cd Experiment2`。以下所有终端均从 `Experiment2/` 开始，先按 [Lite 安装说明](../README.md#快速开始)准备环境与模型。示例使用独立的 `data/course` 目录，以免个人资料改变 BM25 的词频统计。首次在 CPU 上为 178 份资料建索引可能需要数十分钟。

```bash
python scripts/download_data.py --root data/course
python scripts/build_sample.py --root data/course --profile lite
python main.py stats --root data/course
python scripts/benchmark.py --root data/course --profile lite --strategy all --out data/course/lite.json
```

确认数量为 50 篇论文、128 张图片，`indexed.lite` 为 178。想在网页中查看这批样本，运行 `python main.py serve --profile lite --root data/course`。若样本已经导入默认的 `data`，且库内没有其他资料，可以直接运行最后一条评测命令，去掉 `--root data/course` 并将输出路径改成 `data/lite.json`。

运行 Pro 前需要准备对应模型，并用同一批原件构建 Pro 索引。下方命令可先复现不含语言模型复核的结果。完整双模型运行方式见后文。

```bash
python scripts/build_sample.py --root data/course --profile pro
LUMEN_AI_CLASSIFY=0 python scripts/benchmark.py --root data/course --profile pro --strategy all --out data/course/pro-retrieval.json
```

只评测某项功能时，加上 `--only papers`、`--only images` 或 `--only classify`。需要单独比较向量与术语分类时，在启动评测前设置 `LUMEN_AI_CLASSIFY=0`。使用不同的 `--out` 保存不同配置，避免覆盖旧结果。

## 样本来源与完整性

- [论文清单](../scripts/papers.json)按课程附件记录 50 个标题和 arXiv 编号。下载器默认从 `https://arxiv.org/pdf/<编号>` 获取 PDF，文件名保留编号以便评分时识别。可用 `LUMEN_ARXIV_BASE` 指定可信镜像的 PDF 前缀。
- [COCO128 压缩包](https://github.com/ultralytics/assets/releases/download/v0.0.0/coco128.zip)可通过 `LUMEN_COCO_URL` 指定完整镜像地址。只有原包 `images/train2017` 中的 128 张 JPEG 会写入图片目录。导入与搜索全程只使用图片。下载器在数据根目录的 `.downloads` 下保留原始压缩包，方便可选的离线评分。
- 下载时检查 PDF 文件头和结尾标记，导入时再解析正文。下载器跳过验证通过的已有文件。遇到异常文件将报告错误并保留原件。网络恢复后重跑同一命令即可续传尚未完成的文件。可加 `--only papers` 或 `--only images` 分开下载。
- 评测不会移动原件或覆盖分类。程序只选取当前模式已经建立向量索引且能识别的课程样本。报告记录缺失的编号、图片名和未计分的问题。若数据缺失，各方法应使用完全相同的子集，且明确标注覆盖范围。

## 评分依据

[固定题目与人工参考分类](../scripts/evaluation.json)在检索前确定。这些题目也用于开发和诊断，属于开发集，不代表独立盲测。评测器只把问题、检索范围和候选主题传给应用，得到预测后再与参考结果比对。

| 任务 | 参考答案 | 读数时需要注意 |
| --- | --- | --- |
| 论文检索 | 20 道中英文题目，每题对应一个或多个参考编号 | 参考编号来自题目所指的方法或代表作，其他论文也可能提及相同技术 |
| 以文搜图 | 20 个中英文对象描述，映射到 COCO 的从零计数类别 | 压缩包内的 YOLO 标注仅供评分使用。只要目标出现就计入正例，不评价动作、关系和构图 |
| 六类论文归档 | 依据课程列表与论文主题人工指定单标签，覆盖 CV、NLP、Multimodal、Generative、RL、Embodied | 多领域论文可有其他合理分类。这份约定用于复现，教师未提供标准答案 |

如果图片已经自行导入，给 `scripts/benchmark.py` 评测命令添加 `--archive /path/to/coco128.zip` 即可使用另存的原始标注。题目在当前语料中没有任何正例时列入 `skipped`，不计入均值。检查结果时先看各任务实际样本数和跳过的题目。不要将子集结果当作完整课程数据的表现。

## 如何对照检索策略

`--strategy all` 在同一次运行中按顺序比较四种论文检索策略。图片始终使用图文向量，分类单独执行。

| 参数 | 计算方法 |
| --- | --- |
| `bm25` | 只根据词项匹配排序。中文问题在英文论文上可能没有匹配项 |
| `dense` | 按模型生成的归一化向量内积排序 |
| `rrf` | 经过中英术语扩展后融合关键词和向量排序，并按片段位置和参考文献特征调整，不调用重排序器 |
| `hybrid` | 使用应用默认检索流程。在 Pro 启用重排序时，对融合后的候选片段精排 |

Lite 的 `rrf` 和 `hybrid` 在相同数据与运行条件下预期给出同样的排名。比较精排效果要看 Pro 的这两项，并确认未设置 `LUMEN_RERANK=0`。

## 指标与逐题复核

- **Hit@5** 统计前五条中至少命中一个参考结果的问题比例。
- **Recall@5** 逐题计算前五条覆盖了多少比例的参考结果，再对题目取平均。若一类图片有 20 个正例，最多返回 5 张，单题上限为 25%。
- **MRR@5** 逐题取首个相关结果排名的倒数，五条内未命中则记零，再取平均。
- **Accuracy** 计算预测标签与参考主题一致的论文比例。**Macro F1** 对本次出现过真实标签或预测标签的每个类别等权平均。
- **first_ms** 记录每种策略的第一题耗时。**warm_median_ms** 是同策略其余题目的检索耗时中位数。测试进程可能复用模型和索引缓存，首题耗时不能直接视作冷启动耗时。

JSON 中 `records` 保存每道题的参考答案、前五名、首次命中名次及耗时，分类部分则记录逐篇预测。建议挑选未命中、跨领域分类和正例很多的图片题目分析局限。以上评测仅衡量检索与归档，生成回答的事实依据、页码和引用还需要逐条核对。

## 复现单卡双模型

按 [Pro 安装与启动](../README.md#pro-单卡部署)在服务器准备模型和两个 Python 环境。下面仍使用独立的 `data/course`。模型权重默认集中放在 `data/models`，不随课程目录移动。先用应用环境构建索引，再用终端 A 保持 vLLM 运行。

```bash
python scripts/build_sample.py --root data/course --profile pro
python scripts/prepare_qwen.py --verify
bash scripts/h100.sh llm
```

在终端 B 执行以下命令。前两次运行会另载编码器，在网页服务启动前执行可以减少同时驻留的模型。

```bash
bash scripts/h100.sh benchmark --root data/course --strategy all --out data/course/pro.json
LUMEN_AI_CLASSIFY=0 bash scripts/h100.sh benchmark --root data/course --only classify --out data/course/pro-vector.json
bash scripts/h100.sh web --root data/course
```

在应用中分别打开论文和照片提问一次，等待模型完成加载。在同一服务器的终端 C 重放十个事实问题、一个双篇比较和四十个物体判断问题。默认数据目录为 `data` 的用户可以去掉以上所有 `--root data/course` 和下方的 `--archive`，并相应替换输出目录。

```bash
python scripts/benchmark_qa.py --port 18765 --archive data/course/.downloads/coco128.zip --out data/course/qa-dual.json
```

[问答脚本](../scripts/benchmark_qa.py)核查服务模式、返回的来源集合和流式响应是否完整。检查结果中的 `models.llm` 和 `models.vlm`。旧版记录产生于替换服务前，使用 Qwen2.5-VL-3B-Instruct 同时处理文字和图片。新版用 Qwen3-32B-AWQ 处理文献与归档，用 Qwen2.5-VL-7B-Instruct 处理照片。两次运行均通过同一个应用接口，模型、量化和推理框架同时变化，无法单独归因于参数规模。

## 实测结果与复核路径

### 论文及图片检索

[Lite CPU](metrics/lite.json)、[旧 Pro](metrics/pro-3b.json) 和 [新 Pro](metrics/pro.json) 都有完整的 50 篇论文和 128 张图片。每类检索的 20 题均有正例，未跳过题目。默认检索在两类题目上均命中 20/20。

| 检索方式 | Recall@5 | MRR@5 | 预热后中位数 |
| --- | ---: | ---: | ---: |
| Lite 文献混合 | 97.5% | 1.0000 | 25.73 ms |
| Pro 文献融合 | 95.0% | 1.0000 | 41.38 ms |
| Pro 文献融合后精排 | 95.0% | 0.9125 | 105.13 ms |
| Lite 图片 | 75.0% | 0.8600 | 13.35 ms |
| Pro 图片 | 80.8% | 0.9417 | 10.23 ms |

增加精排后有三题首个正确名次下降，其余不变。用 `papers.rrf.records` 与 `papers.hybrid.records` 中相同的 `query` 比较，目标检测题的 DETR 从第一名降到第四名，YOLO 跌出前五。另一道联合预训练题则多找回 BLIP-2。两道题的覆盖率变化在均值中抵消。两版 Pro 的检索器相同，复跑得到相同的汇总质量指标。

### 单标签归档

| 配置 | 正确数 | 宏平均 F1 | 分类阶段耗时 |
| --- | ---: | ---: | ---: |
| [Lite 语义与术语](metrics/lite.json) | 45/50 | 0.899 | 2.09 s |
| [Pro 关闭复核](metrics/pro-vector.json) | 43/50 | 0.866 | 19.90 s |
| [旧 Pro 3B](metrics/pro-3b.json) | 41/50 | 0.819 | 97.86 s |
| [新 Pro 32B](metrics/pro.json) | 45/50 | 0.886 | 95.37 s |

初选分数为标题与摘要开头 1,200 个字符的文本向量和主题向量的内积，另加摘要中不同线索词计数乘以 0.023（最多 3 个）与标题中命中次数乘以 0.037（最多 2 次）。前两名分差小于 0.012 时标为低置信度，达到 0.05 时标为高。该分差没有做概率校准。

复核时输入前四项、标题和摘要前 1,250 个字符。返回可解析的候选主题才标记为 `reviewed`，否则保留初选。模型改选主题时降低置信等级。新版 50 次均返回有效主题，旧版归档结果没有记录该字段。关闭复核的对照以单独新进程启动，计时含初始化。其他配置可复用已加载的编码器。

新版相对旧版纠正了五篇，又将 GPT-4 技术报告从多模态改为生成模型。其余四个分歧为 World Models、V-JEPA 2.1、Llama 3 和 DeepSeek-R1。后两者的研究对象与使用的方法可能对应不同标签。两种模式分类正确数相同，只有 V-JEPA 2.1 与 DeepSeek-R1 在两种模式中均与参考标签不符。

### 已选论文的事实与引用

| 核对项 | [旧版 3B](metrics/qa-3b.json) | [新版 32B](metrics/qa-dual.json) |
| --- | ---: | ---: |
| 核心要点匹配 | 9/10 | 10/10 |
| 正文含有效编号 | 10/10 | 10/10 |
| 核心要点可由所引页验证 | 8/10 | 10/10 |
| 首段文本 / 完整流中位数 | 197.1 / 633.8 ms | 722.8 / 1,588.2 ms |

每道题固定选一篇，按正则表达式检查所有必需的数字或概念组。评分前删除引用编号。核对证据时从回答中的编号定位到 `evidence_files` 和 `evidence_pages`，回到从 1 起计的原始 PDF 页。核心要点正确且实际引用页明确支持该要点才通过。详见[原文逐页复核](metrics/citation-review.json)。旧模型在 CLIP 一题把 4 亿写成 400 亿，另在 BERT 一题给出了正确比例但引用首页。该复核只覆盖选出的要点，未进行独立盲评。重跑得到新回答时，须重新检查页码和事实。

[双篇比较](screenshots/pro-comparison.png)单列。DDPM 的前向过程从数据逐步加噪，见[原文第 2 页](https://arxiv.org/pdf/2006.11239#page=2)。新版正确说明了这个方向，但用“非马尔可夫”笼统概括 DDIM 的采样。应区分[非马尔可夫前向过程](https://arxiv.org/pdf/2010.02502#page=4)与[反向更新式](https://arxiv.org/pdf/2010.02502#page=5)，[η 取 0 时为确定性的 DDIM](https://arxiv.org/pdf/2010.02502#page=6)。

### 照片中有无指定物体

在 20 个类别中分别选取文件编号最小的带标注图片，并从已选照片中循环取下一张无该类标注的图片。40 道题使用 20 张不同图片，正负各半。模型只看到图片与问题，答案去掉首尾空白和句末标点后须匹配“是”或“否”。3B 正例 19/20、负例 20/20。7B 两组均为 20/20。唯一区别是 000000000133.jpg 中的玩具熊。图片复用与漏标都可能影响结果，[长颈鹿场景描述](screenshots/pro-vision.png)仅作演示。

### 时间和显存

[记录文件](metrics/deployment.json)汇总 H100 环境、启动日志、预热和显存快照。服务的第一次图片问答为 54.36 秒，含视觉模型初始化。预热后，图片判断的完整响应中位数从 3B 的 221.1 ms 变为 7B 的 214.6 ms。用服务器本机 HTTP 计至首个非空文本或最终完成事件，未计浏览器、隧道和公网延迟。不同模型输出长度不同，耗时不代表每秒生成的 token 数。共享 GPU 上的单轮串行采样无法估计并发吞吐或峰值显存。

### 重新生成报告

脚本读取 `docs/metrics` 中的记录和 `docs/screenshots` 中的截图。安装 Chrome 或设置 `CHROME_PATH`，从 `Experiment2/` 执行下列命令，即可生成报告。不需要启动模型服务。

```bash
cd frontend
npm ci
cd ..
node docs/report.mjs
```

输出为 `docs/report.html` 和 `docs/report.pdf`。固定案例、部署快照、版本信息与证据复核属于本次运行的分析，更换数据后应逐项核实。
