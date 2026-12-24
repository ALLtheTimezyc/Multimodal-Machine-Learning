# 多模态机器学习 · 课程作业

作业一用 CLIP 检测并纠正图片标签。作业二的文献与图像管理助手 Lumen 提供两种运行模式，分别是 **Lite（普通电脑）** 和 **Pro（GPU 服务器）**。两份报告和实验结果都可以在线查看。

| 作业 | 实验报告 | 可直接查看的结果 | 运行指南 |
| --- | --- | --- | --- |
| **[一 · 基于 CLIP 的噪声标签检测与纠正](Experiment1/)** | [PDF · 6 页](Experiment1/clip-report.pdf) | [50 条纠正记录](Experiment1/results.csv) · [样例图](Experiment1/examples.png) | [核验 CSV](#核验纠错结果) · [重新推理](#重新运行-clip) |
| **[二 · Lumen 文献与图像管理助手](Experiment2/)** | [PDF · 22 页](Experiment2/docs/report.pdf) | [界面截图](Experiment2/docs/screenshots/) · [逐题评测](Experiment2/docs/metrics/) | [启动 Lite](#启动-lumen-lite) · [部署 Pro](#单卡-pro) |

[下载整个仓库](https://github.com/ALLtheTimezyc/Multimodal-Machine-Learning/archive/refs/heads/main.zip) · [用自带文件试搜](#用自带文件试搜) · [复现课程样本](#复现课程样本) · [六个命令](#六个课程命令) · [常见问题](#常见问题)

## 下载与准备

**快速查看**　两份报告可以直接在线阅读。下载仓库后，只用 Python 3 就能[检查作业一的 50 条记录](#核验纠错结果)。体验作业二时，先[启动 Lite](#启动-lumen-lite)，再用随附的两份 PDF 和三张图片试搜，完整课程数据可以稍后再下载。

**获取代码**　下载 ZIP 后解压，进入同时包含 `Experiment1`、`Experiment2` 和 `main.py` 的文件夹。macOS 可直接双击解压。若命令行解压出错，使用 `ditto -x -k Multimodal-Machine-Learning-main.zip .`，文件名按实际下载名称替换。也可以用 Git 获取仓库。

```bash
git clone https://github.com/ALLtheTimezyc/Multimodal-Machine-Learning.git
cd Multimodal-Machine-Learning
```

**本页命令都从课程仓库根目录运行。** [作业一指南](Experiment1/README.md)从 `Experiment1/` 开始，[作业二指南](Experiment2/README.md)和作业二报告从 `Experiment2/` 开始。请选择一套说明连续执行。根目录的 [main.py](main.py) 调用[作业二入口](Experiment2/main.py)，相对路径以终端当前目录为准。

| 目标 | 需要准备什么 |
| --- | --- |
| 检查作业一 CSV | 只检查格式需要 Python 3。核对原标签另需课程提供的 `experiment_1_infos.json` |
| 重新计算作业一的排名 | Python 3.10、标注 JSON、`Experiment1_Image.zip` 和 CLIP 权重，可用 CPU 或 CUDA。课程标注和图片包需自行准备 |
| 在普通电脑运行作业二 | Python 3.11 或 3.12，首次联网安装依赖并下载约 1.7 GB 的检索模型。前端已构建，无需 Node.js、GPU 或 API 密钥 |
| 复现作业二的生成式问答 | 参考实测配置 Linux、Python 3.11、单张 H100 80 GB，另备 Pro 检索模型和两套 Qwen 权重 |

**电脑兼容性**　两份作业的模型推理均在 Apple M2、16 GB 内存、CPU 模式下验证。Windows 和 Linux 的 x86-64 环境通过了依赖解析，未在本次复测中实机运行。Intel 芯片的 Mac 缺少当前 PyTorch 版本的原生安装包，仍可查看报告和核验 CSV。Mac 可用 `uname -m` 检查终端架构，Apple 芯片请使用 `arm64` 的终端和 Python。

两份作业使用不同的 Python 环境。根目录的 [requirements.txt](requirements.txt) 只安装 Lumen Lite 依赖。作业一的 CLIP 推理请使用 [Experiment1/code/requirements.txt](Experiment1/code/requirements.txt)。

## 作业一 · 找出错标图片

课程给出 441 张图片、97 个类别和 50 条错标的总数。对于每张图，CLIP ViT-L/14@336px 对比原标签和得分最高的其他类别。替代类别领先越多，这张图越值得优先复查。最终按分差从高到低选出 50 张。

[![作业一纠正图录节选，点击查看完整报告](Experiment1/examples.png)](Experiment1/clip-report.pdf)

[报告](Experiment1/clip-report.pdf)第 2 页介绍方法，第 3–4 页比较四组设置与边界样本，第 5–6 页按 [CSV](Experiment1/results.csv) 顺序展示全部图片。单提示、多提示、多视图和视觉近邻融合选中了同一批 50 张图，其中 49 张的建议标签一致。课程未提供逐图真值，这个数字只能说明不同设置之间的一致性。

### 核验纠错结果

在 CSV 的第二条记录中，模型建议将这张图片的标签从步甲改为狨猴。英文类别名里可能有逗号，请用电子表格或 Python 的 `csv` 模块读取，保留完整别名。

| `filename` 文件名 | `wrong_label` 原始标注 | `true_label` 模型建议 |
| --- | --- | --- |
| `n02490219_6536.JPEG` | ground beetle, carabid beetle | marmoset |

**只有仓库时**，用 Python 标准库检查表头、50 个不同文件名、非空字段和标签是否有变化。macOS 或 Linux 若只有 `python3`，请用它替换 `python`。

```bash
python Experiment1/code/verify.py --csv-only Experiment1/results.csv
```

**有课程标注时**，再运行完整核验。仓库不附带原始标注和图片，请在 `Experiment1/` 下新建 `data/`，按下列结构放置课程文件。仅核验时可以省略图片包。

```text
Experiment1/
├── results.csv
└── data/
    ├── experiment_1_infos.json
    └── Experiment1_Image.zip
```

```bash
python Experiment1/code/verify.py Experiment1/data/experiment_1_infos.json Experiment1/results.csv
```

看到“检查通过。共 50 个不同文件”时，说明表头、条数、文件名唯一性、原标签和候选类别均已通过检查。[核验脚本](Experiment1/code/verify.py)不评估模型预测的准确率。

### 重新运行 CLIP

<details>
<summary>展开查看课程图片放置位置、环境命令和输出文件</summary>

程序可以直接读取上方的 ZIP。也可以将图片解压到 `Experiment1/data/Experiment1_Image/`，两者都存在时优先读取解压目录。首次需要联网下载 CLIP，建议预留约 5 GB 空间。在 M2 上用 CPU 完整复算两次，含权重下载分别约用 59 和 49 分钟。两次生成的 CSV 均与提交版逐字节相同。

在新的终端中为作业一创建独立环境。按操作系统选择一组命令。

**macOS（Apple 芯片）/ Linux**

```bash
python3.10 -m venv Experiment1/.venv
source Experiment1/.venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.10 -m venv Experiment1/.venv
.\Experiment1\.venv\Scripts\Activate.ps1
```

激活后运行以下命令。依赖清单使用 Transformers 4.57.6。程序自动选择 CUDA 或 CPU，内存不足时可把 `--batch 8` 改为 `--batch 1`。Windows 和 Linux 只用 CPU 时，可先按[作业一安装说明](Experiment1/code/README.md#复现实验)安装 CPU 版 PyTorch。

```bash
python -m pip install -r Experiment1/code/requirements.txt
python Experiment1/code/detect.py --data Experiment1/data --out Experiment1/output --batch 8 --save-features
python Experiment1/code/verify.py Experiment1/data/experiment_1_infos.json Experiment1/output/results.csv
```

新名单写到 `Experiment1/output/results.csv`，提交版 `Experiment1/results.csv` 保持原样。想看第 50 和第 51 名相差多少，打开 `Experiment1/output/diagnostics/ranking.csv` 比较 `margin` 列。四组预测保存在 `comparison.csv`，统计结果保存在 `summary.json`。复用特征、调整近邻权重和指定本地模型的方法见[作业一代码说明](Experiment1/code/README.md)。

</details>

## 作业二 · Lumen 文献与图像管理助手

Lumen 提供 **Lite** 和 **Pro** 两种运行模式，均支持网页和命令行。**在普通电脑上完成全部六项课程任务，选择 Lite 即可。**

| 运行模式 | 运行环境 | 主要功能 |
| --- | --- | --- |
| **[Lite 轻量模式](#启动-lumen-lite)** | 普通电脑，用 CPU 即可 | 导入论文、导入图片、单篇归档、批量整理、文献检索和以文搜图。可查看命中段落及原文页码，无需 GPU 或 API 密钥。 |
| **[Pro 高性能模式](#单卡-pro)** | GPU 服务器，实测为单张 H100 80 GB | 包含全部六项功能，另支持带引用的论文问答、多篇论文对比、摘要生成、图片描述和视觉问答。 |

第一次使用时，按下方步骤启动 Lite，再[用仓库自带的两份报告和三张截图试搜](#用自带文件试搜)。Lite 以 multilingual-e5-small 检索论文，以多语言 CLIP 和 ViT-B/32 匹配文字与图片。SQLite 保存文件信息、段落、页码和向量，NumPy 计算余弦相似度，无需另装数据库服务。

[![Lumen 工作台，展示导入课程样本后的资料库](Experiment2/docs/screenshots/home.png)](Experiment2/docs/screenshots/)

### 启动 Lumen Lite

**第一步，创建环境。** 在仓库根目录打开新终端，按操作系统选择一组命令。安装了 Python 3.12 的用户可把下面的 `3.11` 换成 `3.12`。

**macOS（Apple 芯片）/ Linux**

```bash
python3.11 -m venv Experiment2/.venv
source Experiment2/.venv/bin/activate
export LUMEN_DEVICE=cpu
```

**Windows PowerShell**

```powershell
py -3.11 -m venv Experiment2/.venv
.\Experiment2\.venv\Scripts\Activate.ps1
$env:LUMEN_DEVICE = "cpu"
```

**第二步，安装依赖并准备模型。** Linux 和 Windows 只用 CPU 时，可以先按 [Lite 安装说明](Experiment2/README.md#2-安装-lite-并启动网页)安装 CPU 版 PyTorch，减少下载量。随后各平台都执行以下命令。

```bash
python -m pip install -r requirements.txt
python main.py setup --profile lite
python main.py doctor --profile lite
```

检查 `doctor` 输出中的 `profile` 为 `lite`、`frontend` 为 `true`，各模型的 `missing` 都是空列表 `[]`。Lite 显示 `generator` 为“未配置”是正常的。如果只想先试文献检索，可将第二行换成 `python main.py setup --profile lite --only text`。此时 `doctor` 会列出尚未下载的图片模型，首次导入或检索图片时需联网。

**第三步，启动并打开网页。**

```bash
python main.py serve --profile lite
```

打开 **[http://127.0.0.1:8765](http://127.0.0.1:8765)**，保持终端运行。按 `Ctrl+C` 停止服务。下次启动只需要重新激活环境、设置设备并运行 `python main.py serve --profile lite`。Apple 芯片 Mac 也可在本机双击 [Experiment2/start-lite.command](Experiment2/start-lite.command)，脚本会使用上面创建的 `Experiment2/.venv`。

### 用自带文件试搜

**第一次打开时资料库为空。** 这组示例只用仓库自带的文件。完成上面的模型下载后，不用再下载课程图片或论文。

1. 点击右上角 **导入资源 → 上传文件**，把 [作业一报告](Experiment1/clip-report.pdf) 和 [作业二报告](Experiment2/docs/report.pdf) 依次拖入同一窗口，点击“导入 2 个文件”。等到出现“导入完成”，点击“完成”。
2. 从 [Experiment2/docs/screenshots/](Experiment2/docs/screenshots/) 选中 `graph.png`、`gallery.png`、`dark.png`，点击“导入 3 个文件”。如果从空库开始，现在应该能看到 **2 篇文献和 3 张图片**。
3. 打开 **智能搜索**，选择“文献”或“图片”，试试下面的查询。点击文献结果即可跳到命中页，点击图片可放大查看。

| 搜索范围 | 直接输入 | Lite 在这 5 个文件上的首条结果 |
| --- | --- | --- |
| 文献 | 怎样从 441 张图片中找出错标？ | 作业一报告第 1 页，任务与数据 |
| 文献 | 论文检索的 Recall@5 | 作业二报告第 10 页，检索指标对比 |
| 图片 | 彩色圆点和连线 | [关联网络](Experiment2/docs/screenshots/graph.png) |
| 图片 | 黑色背景的网页 | [深色工作台](Experiment2/docs/screenshots/dark.png) |

还可以点搜索框里的相机图标，用 `graph.png` 试一次以图搜图。想体验归档时，打开 **智能整理 → 分析并预览**，检查每篇文献的主题，必要时手动修改。

> [!IMPORTANT]
> **点击“确认整理”会移动文件。** 网页“上传文件”在服务所在电脑保存副本。“导入目录”和命令行按路径索引原件，整理时移动的就是原件。首次体验建议上传副本，或只看预览。已执行的最近一次整理可在“智能整理”中选择“撤销上次整理”。

| [检索论文与定位原文](Experiment2/docs/screenshots/reader.png) | [用中文搜索图片](Experiment2/docs/screenshots/image-search.png) |
| --- | --- |
| [![阅读论文并核对页码](Experiment2/docs/screenshots/reader.png)](Experiment2/docs/screenshots/reader.png) | [![按自然语言描述查找图片](Experiment2/docs/screenshots/image-search.png)](Experiment2/docs/screenshots/image-search.png) |

### 复现课程样本

若想看到与工作台截图相同规模的资料库，请先在运行服务的终端按 `Ctrl+C`，保持 Lite 环境已激活。下面的命令使用独立目录 `Experiment2/data/course`，可以把课程样本与刚才试搜的文件分开。

```bash
python main.py download_data --root Experiment2/data/course
python Experiment2/scripts/build_sample.py --root Experiment2/data/course --profile lite --tag
python main.py stats --root Experiment2/data/course
```

第一行下载 [50 篇 arXiv 论文](Experiment2/scripts/papers.json) 和 COCO128 图片。第二行逐篇解析 PDF 并建立索引。**首次用 CPU 建完整索引请预留数十分钟**。在 M2、16 GB 内存且同时运行作业一的条件下，两次实测分别约 20 和 24 分钟，下载另计。`--tag` 只给还没有主题的论文填写分类建议，原件留在原处。

第三行检查数量。完整导入后，`resources` 应有 `paper = 50` 和 `image = 128`，`indexed.lite` 应为 `178`。若只想体验检索，可以跳过这一步及完整样本下载，直接[用自带文件试搜](#用自带文件试搜)。

用下面的命令查看课程库。回到默认资料库时，停止当前服务，去掉 `--root Experiment2/data/course` 再启动。macOS 的双击启动脚本会优先打开 8765 端口上已运行的 Lumen，新启动服务时使用默认资料库。

```bash
python main.py serve --profile lite --root Experiment2/data/course
```

### 六个课程命令

命令行直接读写资料库，关闭网页服务也可以使用。下方示例使用上一步的课程库。换成自己的文件时，替换输入路径并去掉 `--root Experiment2/data/course`，就能在默认网页中看到结果。

<details>
<summary>展开查看论文与图片导入、单篇与批量归档、两类检索的完整命令</summary>

**1–2 · 递归导入 PDF 和图片。** 如果已执行 `build_sample.py`，重复导入时程序会跳过未变化的文件。

```bash
python main.py index_papers Experiment2/data/course/papers --root Experiment2/data/course
python main.py index_images Experiment2/data/course/images --root Experiment2/data/course
```

**3–4 · 预览单篇论文和整个目录的分类。** `--topics` 接受逗号分隔的主题。保留 `--dry-run` 会建立索引并返回分类预览，输出中的 `moved` 应为 `0`。

```bash
python main.py add_paper "Experiment2/data/course/papers/Attention Is All You Need [1706.03762].pdf" --topics "CV,NLP,RL" --dry-run --root Experiment2/data/course
python main.py organize_papers Experiment2/data/course/papers --topics "CV,NLP,Multimodal,Generative,RL,Embodied" --dry-run --root Experiment2/data/course
```

确认分类后才去掉 `--dry-run`。可用 `--dest` 指定归档目录。要撤销课程库最近一次移动，运行 `python main.py undo --root Experiment2/data/course`。若原位置已被占用或文件内容改变，程序会停止撤销以保护文件。

**5–6 · 搜论文和图片。** 第一条在课程库中可找到 ResNet 论文，返回路径、页码和原文片段。第二条只显示排名最靠前的 3 个图片路径。

```bash
python main.py search_paper "怎样利用残差连接训练更深的图像分类网络？" --root Experiment2/data/course -k 1
python main.py search_image "一列火车" --root Experiment2/data/course -k 3 --files-only
```

运行 `python main.py --help` 查看所有命令，或用 `python main.py search_paper --help` 查看单个命令的参数。更多示例见 [Lumen 命令行指南](Experiment2/README.md#六个课程命令)。

</details>

### 单卡 Pro

| 功能 | Lite · 普通电脑 | Pro · 单张 H100 80 GB 实测 |
| --- | --- | --- |
| 文献检索 | multilingual-e5-small 与关键词融合 | BGE-M3 与关键词融合，可用 BGE 重排序器精排 |
| 图片搜索 | 多语言 CLIP 与 CLIP ViT-B/32 | SigLIP 2 Base |
| 论文阅读与分类 | 原文片段、页码、主题建议 | Qwen3-32B-AWQ 生成带引用的回答、摘要并复核分类 |
| 图片理解 | 以文搜图、以图搜图 | Qwen2.5-VL-7B-Instruct 增加图片描述和视觉问答 |

[单卡部署指南](Experiment2/README.md#pro-单卡部署)中的命令在 `Experiment2/` 目录内执行。先准备应用和 vLLM 两个独立环境、Pro 检索权重和 Qwen 权重。Lite 与 Pro 可以共享原件和笔记，切换模式后需为新模式建立索引。

准备好环境后，先启动文本模型，再启动网页服务。默认网页端口为 `18765`，远程访问时只需转发这个端口。演示结束后，在两个终端中依次按 `Ctrl+C` 停止网页和文本模型进程。只关闭浏览器标签页，服务仍会占用显存。

无需 GPU 也能查看 [DDPM 与 DDIM 对比问答](Experiment2/docs/screenshots/pro-comparison.png)、[长颈鹿照片问答](Experiment2/docs/screenshots/pro-vision.png) 和 [原文引用复核](Experiment2/docs/metrics/citation-review.json)。

### 评测与测试

在 50 篇论文和 128 张图片上，分别评测 20 道论文检索题、20 道图片检索题和 50 篇论文的单标签分类。Recall@5 表示每道题的前五条结果覆盖了多少参考答案，再对所有题目取平均。题目参与过开发调试，以下结果只描述这批样本。

| 运行记录 | 论文 Recall@5 | 图片 Recall@5 | 分类正确数 |
| --- | ---: | ---: | ---: |
| [Lite · CPU](Experiment2/docs/metrics/lite.json) | 97.5% | 75.0% | 45/50 |
| [Pro · H100](Experiment2/docs/metrics/pro.json) | 95.0% | 80.8% | 45/50 |

在这组题目上，Lite 找回的参考论文比例更高，Pro 找回的参考图片比例更高。核对生成回答时，建议点击引用回到原文。例如，[作业二报告](Experiment2/docs/report.pdf)第 17 页分析了双篇对比中对 DDIM 采样过程的表述偏差。

<details>
<summary>展开查看 Lite 评测和 44 项离线测试的运行方法</summary>

已建立完整课程索引后，运行下方命令，生成本机的 `Experiment2/data/course/lite.json`。对照仓库中的记录时，先检查缺失样本和跳过的题目，再比较各项指标。详见[评测方法](Experiment2/docs/benchmark.md)和[题目与参考标签](Experiment2/scripts/evaluation.json)。

```bash
python main.py benchmark --profile lite --root Experiment2/data/course --strategy all --out Experiment2/data/course/lite.json
```

只检查程序功能时，在 Lite 环境中运行以下两行即可。测试使用临时文件和模型替身，不依赖课程数据、真实权重或 GPU。

```bash
python -m pip install -r Experiment2/requirements-dev.txt
python -m pytest -q
```

</details>

## 常见问题

| 遇到的情况 | 处理方法 |
| --- | --- |
| 找不到 `main.py` 或依赖文件 | 按本页操作时在课程根目录使用 `requirements.txt`。按作业二报告第 9 页操作时先 `cd Experiment2`，使用 `requirements-lite.txt`。 |
| 作业一找不到标注或图片 | 先用 `--csv-only` 检查格式。需要核对标签或重新推理时，请按[数据目录示例](#核验纠错结果)放置课程文件，确认图片目录没有重复嵌套。 |
| pip 找不到 torch 的安装包 | 执行 `python -c "import platform,sys; print(sys.version,platform.machine())"`。作业一推理使用 Python 3.10，Lite 使用 3.11 或 3.12。Apple 芯片 Mac 应显示 `arm64`，Intel Mac 请换用支持的机器运行模型。 |
| PowerShell 无法激活环境 | 可以直接把激活步骤之后的 `python` 换成 `.\Experiment2\.venv\Scripts\python.exe`，作业一则换用 `Experiment1` 下的对应路径。 |
| 下载慢或中断 | 安装依赖时可在 `pip install` 命令末尾加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。Lite 模型默认先尝试 ModelScope，网络恢复后重新执行 `setup`。课程样本下载中断时重跑同一条 `download_data` 命令。 |
| 端口 8765 已被占用 | 运行 `python main.py serve --profile lite --port 8766`，改为打开 [127.0.0.1:8766](http://127.0.0.1:8766)。使用课程库时记得加上相同的 `--root`。 |
| 导入后搜不到内容 | 用 `python main.py stats` 检查数量，确保导入、查询和网页使用同一个 `--root` 和模式。课程库用 `python main.py stats --root Experiment2/data/course`。切换资料库后刷新网页。 |
| PDF 提示没有可提取的文本 | 纯扫描件需要先用 OCR 识别文字，导出能选中文字的 PDF 后再导入。 |
| 建库时出现 `cmsOpenProfileFromMem failed` | 个别 PDF 的颜色配置可能触发此提示。先查看索引结束时的 `errors` 和 `stats`。本次课程库出现过该提示，50 篇论文和 128 张图片均已入库。若有失败记录，请按输出的文件名排查。 |
| 网页提示目录不允许访问 | “导入目录”读取运行服务那台电脑上的路径，默认限于当前数据目录。要从个人电脑添加文件，请选“上传文件”。 |

默认资料库位于 `Experiment2/data/`，其中 `library.sqlite3` 保存索引、笔记和整理记录，`models/` 保存模型。换用 `--root` 会切换资料库，模型缓存仍可复用。备份时请同时保留数据库和原始文件，外部移动过的文件需要重新导入。

[返回顶部](#多模态机器学习--课程作业) · [作业一源码说明](Experiment1/code/README.md) · [Lumen 完整手册](Experiment2/README.md) · [前端开发说明](Experiment2/frontend/README.md)
