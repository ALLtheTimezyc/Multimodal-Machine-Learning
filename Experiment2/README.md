# Lumen · 多模态研究空间

Lumen 提供 **Lite** 和 **Pro** 两种运行模式，均支持网页和命令行。**在普通电脑上完成全部六项课程任务，选择 Lite 即可。**

| 运行模式 | 运行环境 | 主要功能 |
| --- | --- | --- |
| **[Lite 轻量模式](#快速开始)** | 普通电脑，用 CPU 即可 | 导入论文、导入图片、单篇归档、批量整理、文献检索和以文搜图。可查看命中段落及原文页码，无需 GPU 或 API 密钥。 |
| **[Pro 高性能模式](#pro-单卡部署)** | GPU 服务器，实测为单张 H100 80 GB | 包含全部六项功能。Qwen3-32B-AWQ 支持带引用的文献问答、摘要和多篇对比，Qwen2.5-VL-7B-Instruct 支持图片描述和视觉问答。 |

**[22 页实验报告 PDF](docs/report.pdf) · [运行截图](docs/screenshots/) · [评测与复现](docs/benchmark.md) · [逐题结果](docs/metrics/)**

![Lumen 首页，显示知识库概况、最近阅读和图片](docs/screenshots/home.png)

## 快速开始

**本页及报告里的命令都从 `Experiment2/` 运行。** 如果终端位于课程仓库根目录，先执行一次下方命令。看到 `requirements-lite.txt`、`scripts/` 和 `docs/` 后即可继续。若一直使用[课程首页](../README.md#启动-lumen-lite)，请按首页的路径运行。

```bash
cd Experiment2
```

Lite 使用 Python 3.11 或 3.12。Apple 芯片 Mac 已在 M2、16 GB 内存、CPU 环境实测。Windows 和 Linux 的 x86-64 依赖解析通过。Intel Mac 缺少匹配当前版本的 PyTorch 安装包。Mac 可用 `uname -m` 确认终端架构为 `arm64`。

仓库提供已构建的 [Web 界面](frontend/dist/)，使用时无需 Node.js。首次需联网下载模型。可先用仓库自带文件检索，完整课程数据按需下载。

### 1. 创建独立环境

**macOS（Apple 芯片）/ Linux**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
export LUMEN_DEVICE=cpu
```

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
$env:LUMEN_DEVICE = "cpu"
```

如果已安装 Python 3.12，可把上面的版本号换为 3.12。PowerShell 不允许激活脚本时，后续命令中的 `python` 可直接换成 `.\.venv\Scripts\python.exe`。

### 2. 安装 Lite 并启动网页

Linux 或 Windows 只使用 CPU 时，可以先安装 CPU 版 PyTorch，减少不必要的 GPU 依赖。Apple 芯片的 Mac 跳过这条命令。

```bash
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
```

接下来各平台执行相同的命令。Lite 的检索模型约占 1.7 GB，另需为 Python 依赖、文献及索引预留空间。

```bash
python -m pip install -r requirements-lite.txt
python main.py setup --profile lite
python main.py doctor --profile lite
python main.py serve --profile lite
```

打开 **[http://127.0.0.1:8765](http://127.0.0.1:8765)**，使用导入功能添加可提取文字的 PDF 或图片。启动服务的终端需要保持运行，按 Ctrl+C 停止。若只想检索文献，`setup` 可增加 `--only text`。其他模型会在首次使用时按需加载。

如果 8765 已被占用，改用 `python main.py serve --profile lite --port 8766`，打开 [127.0.0.1:8766](http://127.0.0.1:8766)。Apple 芯片 Mac 完成首次安装后也可双击 [start-lite.command](start-lite.command)。缺少执行权限时，在 `Experiment2/` 中运行一次 `chmod +x start-lite.command`。脚本使用这里的 `.venv`，默认选择 CPU。如果 8765 端口已有 Lumen 服务，会直接打开现有页面。

<details>
<summary>国内镜像、离线运行与缓存位置</summary>

安装 Python 依赖时可选择清华镜像。模型下载默认依次尝试 ModelScope、HF Mirror 和 Hugging Face。设置了 `HF_ENDPOINT` 时可以用 `LUMEN_HF_ENDPOINTS` 显式指定顺序。

```bash
python -m pip install -r requirements-lite.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
export LUMEN_HF_ENDPOINTS=https://www.modelscope.cn,https://hf-mirror.com,https://huggingface.co
python main.py setup --profile lite
```

下载器支持断点续传，发布新权重文件前校验 SHA-256。默认缓存目录是项目内的 `data/models/`。用 `LUMEN_MODELS` 可以更改缓存根目录，模型子目录保留组织名和模型名。

模型和所需资料全部就绪后，可设置 `HF_HUB_OFFLINE=1` 禁止检索模型联网下载。课程样本下载、手动配置的外部模型服务仍各自需要网络。Windows PowerShell 设置环境变量可用 `$env:HF_HUB_OFFLINE = "1"`。

</details>

### 3. 先用仓库自带的文件试搜

选择“导入资源 → 上传文件”，先导入[作业一报告](../Experiment1/clip-report.pdf)和[本实验报告](docs/report.pdf)，再导入 [graph.png](docs/screenshots/graph.png)、[gallery.png](docs/screenshots/gallery.png)、[dark.png](docs/screenshots/dark.png)。从空库开始应看到 2 篇文献、3 张图片。

在“智能搜索”里，选“文献”搜索“论文检索的 Recall@5”，点首条结果应打开本报告第 10 页。选“图片”搜索“彩色圆点和连线”，首图应为 `graph.png`。更多例子见[课程首页的试搜表](../README.md#用自带文件试搜)。

### 4. 用课程样本复现界面

以下步骤可选。按 `Ctrl+C` 停止网页服务，在同一个已激活环境中执行。下载脚本获取 [50 篇论文](scripts/papers.json) 和 COCO128 的 128 张图片。首次 CPU 建索引可能需要数十分钟，M2 两次实测约 20 和 24 分钟，下载另计。

若已导入上一步的示例文件，建议直接使用[独立的课程库](docs/benchmark.md#从空目录开始)复现实验。以下命令使用默认库，适合从空库开始。

```bash
python main.py download_data
python scripts/build_sample.py --profile lite --tag
python main.py stats
python main.py serve --profile lite
```

成功导入后，`stats` 的 `resources` 应包含 50 篇论文和 128 张图片，`indexed.lite` 应为 178。刷新网页即可查看。若已有其他资料，总数会相应变化。`--tag` 只为主题为空的论文填写建议分类，原文件留在原处。

## 六个课程命令

命令行直接读写同一个知识库，无需启动 Web 服务。下列示例使用课程下载器生成的真实文件名，也可以换成自己的目录和 PDF。

```bash
# 1. 递归索引论文
python main.py index_papers ./data/papers

# 2. 递归索引图像
python main.py index_images ./data/images

# 3. 添加单篇论文，预览自定义分类
python main.py add_paper "./data/papers/Attention Is All You Need [1706.03762].pdf" --topics "CV,NLP,RL" --dry-run

# 4. 批量分析目录，预览六类归档结果
python main.py organize_papers ./data/papers --topics "CV,NLP,Multimodal,Generative,RL,Embodied" --dry-run

# 5. 搜索论文，返回文件路径、匹配片段和页码
python main.py search_paper "Transformer 的核心架构是什么？"

# 6. 按自然语言描述查找图片
python main.py search_image "一群人在打棒球"
```

**归档会移动文件。** 上面的两个分类示例都加了 `--dry-run`，会建立索引并输出预览。确认目标目录和分类后，去掉该参数即可执行。单篇归档默认在文件所在目录新建主题文件夹，批量归档默认在所选目录下创建主题文件夹。可以用 `--dest` 指定其他位置。

```bash
python main.py organize_papers ./data/papers --topics "CV,NLP,Multimodal,Generative,RL,Embodied" --dest ./data/sorted
python main.py undo
```

同名文件会自动编号。系统会记录移动前后的路径，更新搜索结果，并在批次失败时尝试回滚。若原位置已被占用或文件内容已经改变，撤销会停止以保护现有文件。对重要资料操作前请保留备份。

### 其他常用命令

```bash
# 只打印前五个文件路径，便于其他脚本读取
python main.py search_paper "如何训练更深的残差网络？" --files-only -k 5
python main.py search_image "停在路边的汽车" --files-only --json

# 用已有图片寻找相似内容
python main.py similar ./data/images/000000000009.jpg -k 4

# Lite 输出相关原文，配置生成模型的 Pro 输出带引用的回答
python main.py ask "DDPM 和 DDIM 在采样过程上有何区别？"

# 对照 BM25、稠密向量、融合排序和默认检索
python main.py search_paper "diffusion models" --strategy rrf
python main.py search_paper --help
```

可通过 `--root` 或 `LUMEN_DATA` 指定独立的数据目录。导入、查询、评测和启动 Web 服务时需选择相同目录。只切换数据目录不会改变模型缓存位置。`--json` 可用于结构化输出，`index_papers` 和 `index_images` 支持 `--rebuild` 强制重算特征。

## 浏览与核对资料

| [论文搜索](docs/screenshots/search.png) | [PDF 阅读与引用](docs/screenshots/reader.png) |
| --- | --- |
| ![中英文论文检索结果](docs/screenshots/search.png) | ![论文阅读器与研究助手](docs/screenshots/reader.png) |
| [以文搜图](docs/screenshots/image-search.png) | [分类预览](docs/screenshots/organize.png) |
| ![图片语义检索结果](docs/screenshots/image-search.png) | ![逐篇检查主题和分类依据](docs/screenshots/organize.png) |

- **查找**　按 ⌘K 或 Ctrl+K 打开搜索。点开论文查看命中页，图片可放大或作为相似搜索的输入。
- **阅读**　在文献库选择一篇或多篇论文，最多同时选择 12 篇。点击回答中的引用编号跳转到原文。Lite 展示[原文摘录](docs/screenshots/answer.png)，可跳到 [PDF 高亮证据](docs/screenshots/evidence.png)。Pro 可在此基础上生成回答。
- **整理**　可逐篇修改建议主题后再确认移动，也可以只编辑标签、笔记、收藏和集合。
- **探索**　[关联图谱](docs/screenshots/graph.png)用内容向量的相似程度连接论文。连线表达语义接近程度，无法证明论文间存在引用关系。

双模型实测截图见[对比 DDPM 与 DDIM](docs/screenshots/pro-comparison.png)和[长颈鹿照片问答](docs/screenshots/pro-vision.png)。更多界面见[图片库](docs/screenshots/gallery.png)、[深色主题](docs/screenshots/dark.png)和[移动布局](docs/screenshots/mobile.png)。

## 技术实现

FastAPI 向 React、TypeScript、Tailwind CSS 和 PDF.js 构建的页面提供本地接口。命令行与 HTTP 接口都调用 [Library](backend/library.py)，使用同一套解析、索引、检索和文件管理逻辑。

| 环节 | Lite | Pro |
| --- | --- | --- |
| 文本编码 | [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small)，384 维 | [BGE-M3](https://huggingface.co/BAAI/bge-m3)，1024 维 |
| 图文编码 | [多语言 CLIP 文本模型](https://huggingface.co/sentence-transformers/clip-ViT-B-32-multilingual-v1)与 [CLIP ViT-B/32](https://huggingface.co/openai/clip-vit-base-patch32)，512 维 | [SigLIP 2 Base](https://huggingface.co/google/siglip2-base-patch16-224)，768 维 |
| 检索排序 | BM25 与向量排序融合 | 可再用 [BGE Reranker v2 M3](https://huggingface.co/BAAI/bge-reranker-v2-m3) 精排 |
| 分类 | 标题和摘要向量、主题描述、术语匹配 | Qwen3 从最多四个候选主题中复核，支持关闭 |
| 研究助手 | 返回原文片段与出处 | [Qwen3-32B-AWQ](https://huggingface.co/Qwen/Qwen3-32B-AWQ) 负责文献问答与摘要，[Qwen2.5-VL-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct) 负责图像描述和问答 |

1. **解析与去重**　PyMuPDF 逐页提取文字，按重叠片段保留从 1 开始的 PDF 页码。Pillow 解析图片并处理旋转方向。文件内容摘要用于去重，重复扫描时先检查大小和修改时间。
2. **存储与检索**　SQLite 在 `library.sqlite3` 内保存元数据、页码、文本、向量和归档记录。NumPy 按运行模式载入归一化向量矩阵，计算内积进行精确余弦检索，无需独立数据库服务。Lite 与 Pro 共享原件和笔记，分别建立不同维度的索引。
3. **论文排序**　默认检索会扩展常用中英术语，通过倒数排名融合（RRF）合并语义和关键词结果，再按论文去重。Pro 可对候选片段精排。图片检索直接比较同一图文空间内的向量。
4. **回答与引用**　系统给候选片段编号，将证据与问题交给模型，并以 SSE 流式返回结果。程序过滤超出候选范围的编号。引用编号有效不保证结论正确，仍需核对原文。

## Pro 单卡部署

Pro 把文献问答、摘要和主题复核交给 [Qwen3-32B-AWQ](https://huggingface.co/Qwen/Qwen3-32B-AWQ)，图像描述和图片问答使用 [Qwen2.5-VL-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct)。两个进程在同一张 H100 上运行。检索时仍由 BGE-M3、BGE 重排序器和 SigLIP 2 编码、排序，换问答模型无需重建检索索引。

**1. 安装应用和专用推理环境。** 实测平台为 Linux x86-64、Python 3.11、单张 H100 80 GB。可用已激活的独立 Python 3.11 环境替代下面前两行。应用和 vLLM 使用不同版本的 Transformers，本次服务器使用 Conda 环境，推理环境复用其中的 PyTorch 和 CUDA 库。请勿将两份依赖清单装在同一环境中。

```bash
python3.11 -m venv .venv-pro
source .venv-pro/bin/activate
python -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r requirements-pro.txt
```

若基础环境是 Conda，可用 `python -m venv --system-site-packages data/runtime/vllm-env` 复用其 Torch。若基础环境本身是 venv，请先在推理环境中单独安装相同的 Torch 和 torchvision。以下是通用安装方式。锁定文件适用于 Linux x86-64 和 Python 3.11，已经单独安装的 Torch、torchvision 及其 CUDA 依赖不在其中。

```bash
python -m venv data/runtime/vllm-env
VLLM_PY="$PWD/data/runtime/vllm-env/bin/python"
"$VLLM_PY" -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
"$VLLM_PY" -m pip install --no-deps -r requirements-vllm.txt
"$VLLM_PY" -m pip check
```

**2. 准备模型和数据。** 独立的 Pro 检索权重约 6.1 GB，两套生成模型文件合计约 35.94 GB，另需为依赖、安装缓存、资料和索引预留空间。下载器按 ModelScope、HF Mirror、Hugging Face 的顺序尝试。已有同版快照时，将目录放在 `data/models/Qwen/` 下，用 `--verify` 检查 [25 个文件](scripts/qwen_files.json)。校验失败会报错并保留原文件。

```bash
python main.py setup --profile pro
python scripts/prepare_qwen.py
python scripts/prepare_qwen.py --verify
python main.py doctor --profile pro
python main.py download_data
python scripts/build_sample.py --profile pro
```

**3. 启动两个进程。** 两个终端均进入仓库并激活 Pro 应用环境。调度器若已指定单张 GPU，脚本沿用该分配。若有多张可见设备，请在两个终端内设置相同的 `LUMEN_GPU`，例如 `export LUMEN_GPU=0`。先在终端 A 启动 vLLM，等待模型就绪。

```bash
bash scripts/h100.sh llm
```

在终端 B 检查模型标识后启动 Web 服务。脚本会检查文本服务的模型名，连接失败时直接报错。视觉和检索模型按需加载。启动后，在偏好设置里核对各模型名称。

```bash
curl -fsS http://127.0.0.1:18766/v1/models
bash scripts/h100.sh web
```

在个人电脑另开终端，使用你自己的 SSH 主机别名转发 Web 端口。不要开放模型端口。打开 [Pro 工作台](http://127.0.0.1:18765)，在研究助手里选中文献提问，或在图片库中打开照片并选择“问答”。

```bash
ssh -N -L 18765:127.0.0.1:18765 research-server
```

**4. 命令行与评测。** 评测会额外加载一组检索模型。显存不足时，先停止终端 B 的 Web 进程，保留终端 A。问答评测通过 HTTP 访问 Web 服务，运行前需重新启动终端 B。所有评测只读取已导入的原件。

```bash
bash scripts/h100.sh ask "用一句中文概括 Transformer 的结构，并给出依据。"
bash scripts/h100.sh benchmark --strategy all --out data/pro.json
LUMEN_AI_CLASSIFY=0 bash scripts/h100.sh benchmark --only classify --out data/pro-vector.json
python scripts/benchmark_qa.py --port 18765 --out data/qa-dual.json
```

Web 服务限单用户本机访问。网页上传会把副本发送到服务所在机器。通过路径导入时，系统索引原文件，归档也会移动该机器上的原件。私有资料、模型缓存和服务器凭据不应进入版本库。

<details>
<summary>运行参数与替换模型</summary>

| 环境变量 | 用途 |
| --- | --- |
| `LUMEN_DEVICE` | 可选 `auto`、`cpu`、`mps` 或 `cuda`。编码器自动模式优先选择可用的 CUDA 或 MPS |
| `LUMEN_VLLM_FRACTION` | vLLM 进程的显存预算比例，默认 0.37。其余显存供视觉、检索和其他任务使用 |
| `LUMEN_GPU`、`LUMEN_WEB_PORT`、`LUMEN_TEXT_PORT` | 单卡脚本的设备号、应用端口与 vLLM 端口。请在两个终端保持一致 |
| `LUMEN_BATCH_SIZE` | 批量编码数量。显存或内存不足时可先设为 4 |
| `LUMEN_IMPORT_ROOTS` | 允许网页导入和移动的额外目录。默认范围为当前数据目录。多个路径使用系统路径分隔符 |
| `LUMEN_RERANK=0` | 关闭 Pro 的交叉编码器精排 |
| `LUMEN_AI_CLASSIFY=0` | 关闭生成模型复判，仍可使用文献问答 |
| `LUMEN_LLM_DIR` | 可选独立文本模型目录，例如本地 Qwen3 |
| `LUMEN_LLM_URL`、`LUMEN_LLM_MODEL` | 可选兼容 OpenAI 聊天接口的 vLLM 地址及模型名。配置后问题和论文片段会发送给指定服务 |

文本生成优先使用配置的服务，其次使用独立文本模型，最后使用本地视觉语言模型。图像问答仅使用本地视觉语言模型。只为可信的单用户环境开放服务，已通过 CLI 建立索引的资源也可在 Web 端查看。

模型来源、固定版本和校验信息见 [enc_weights.py](backend/enc_weights.py)。复用本地快照可指定 `LUMEN_E5_DIR`、`LUMEN_MCLIP_DIR`、`LUMEN_CLIP_DIR`、`LUMEN_BGE_DIR`、`LUMEN_RERANK_DIR` 和 `LUMEN_SIGLIP_DIR`。更换同一模式的编码模型后需对对应资料重新建立索引。

</details>

<details>
<summary>可选 Docker Compose 部署</summary>

[Compose 配置](compose.yaml)和 [Dockerfile](Dockerfile) 提供 Lite 与 Pro 两套构建方式。当前验证环境未提供 Docker，以下容器流程尚未实测。Pro 另需配置 NVIDIA 容器运行时和主机上的 Qwen 快照。

```bash
docker compose --profile lite up --build lite
# 或者使用单卡 Pro
GPU_ID=0 docker compose --profile pro up --build pro
```

两种模式分别映射到本机的 8765 和 18765 端口，均使用 `./data` 挂载到 `/app/data`。SQLite 记录绝对文件路径，建议为容器准备独立工作目录，在容器中重新导入资料，避免与宿主机混用同一索引。

</details>

## 实验结果与局限

### 检索和归档

在相同的 50 篇论文和 128 张图片上，分别运行 20 道论文检索题、20 道图片检索题和 50 篇论文单标签分类。题目参与过开发调试，结果只描述这批样本的表现。两种模式的默认检索均在全部题目的前五条内找到至少一个参考结果。

| 运行配置 | 论文 Recall@5 | 论文 MRR@5 | 图片 Recall@5 | 图片 MRR@5 | 分类正确数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Lite · Mac CPU](docs/metrics/lite.json) | 97.5% | 1.000 | 75.0% | 0.860 | 45/50 · **90%** |
| [Pro · BGE 与术语](docs/metrics/pro-vector.json) | — | — | — | — | 43/50 · 86% |
| [旧 Pro · 3B 复核](docs/metrics/pro-3b.json) | 95.0% | 0.913 | 80.8% | 0.942 | 41/50 · 82% |
| [新 Pro · 32B 复核](docs/metrics/pro.json) | 95.0% | 0.913 | 80.8% | 0.942 | 45/50 · **90%** |

新版 Pro 的 50 次复核都返回了有效的候选主题。相对旧版改对五篇、新错一篇，净增四篇。Lite 和新版 Pro 的准确率相同，宏平均 F1 分别为 0.899 和 0.886。跨领域分类建议先预览，再确认移动。

两版 Pro 共用检索编码器和重排序器，换生成模型后重新运行，汇总检索指标相同。对于论文，Pro 的融合排序 MRR@5 为 1.000，增加精排后为 0.9125，检索耗时中位数由 41.38 ms 变为 105.13 ms。可通过 `LUMEN_RERANK=0` 比较自己的资料。图像检索上，Pro 的首个相关结果平均更靠前。

### 单卡问答实测

| 相同问题与来源 | [旧版 · 3B](docs/metrics/qa-3b.json) | [新版 · 32B + 7B](docs/metrics/qa-dual.json) |
| --- | ---: | ---: |
| 单篇论文核心要点命中 | 9/10 | 10/10 |
| [引用页支持核心要点](docs/metrics/citation-review.json) | 8/10 | 10/10 |
| 论文短答完成耗时中位数 | 0.634 s | 1.588 s |
| 物体有无判断 | 39/40 | 40/40 |
| 图片判断完成耗时中位数 | 0.221 s | 0.215 s |

预热后在服务器本机串行访问 Web 接口，未计 SSH 和浏览器开销。首次图片问答含 7B 按需加载，用时约 54 秒。一次预热后[显存采样](docs/metrics/deployment.json)中，vLLM 与应用进程合计 47.38 GiB。设备上还有其他工作负载，该读数不能代表峰值。

[核对 DDPM 与 DDIM 的实测界面](docs/screenshots/pro-comparison.png)展示了一个需要修正的回答。32B 能引用两篇论文，但对 DDIM 的表述混淆了前向过程与反向采样。详细分析见[报告第 17 页](docs/report.pdf#page=17)。这道比较题与开放式图片描述单列展示。

复现实验的完整命令见 [Pro 单卡部署](#pro-单卡部署)和[评测说明](docs/benchmark.md)。Lite 只需在已有课程索引的环境中执行下面的命令。

```bash
python main.py benchmark --profile lite --strategy all --out data/lite.json
```

### 使用边界

- 目前需要可提取的 PDF 文本。纯扫描件需要先做 OCR。多栏排版、公式及特殊字形可能影响原文高亮。
- 图片评分仅判断目标类别是否出现，不评估动作或空间关系。跨领域论文可能有多个合理分类，实验采用[人工指定的单一主标签](scripts/evaluation.json)。
- 向量按模式读入内存，适合个人或课程规模的数据。大量长论文会增加内存和首次载入时间。外部移动文件后需重新导入。

## 开发与测试

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

本机与服务器各通过 44 项自动化测试。测试使用临时 PDF、图片和 SQLite 数据库，以离线替身验证检索流程、HTTP 和 CLI 行为、路径限制、重名保护及撤销。真实模型的质量另由上面的基准实验评估。

修改前端需要 Node.js 22.12 或更新版本。先在 `Experiment2/` 启动 `python main.py serve --profile lite`，再从另一个终端的 `Experiment2/` 目录执行以下命令。

```bash
cd frontend
npm ci --registry=https://registry.npmmirror.com/
npm run check
npm run build
npm run smoke
```

浏览器检查需要本地 Chrome 或 Chromium。热更新开发、截图和自定义检查方式见[前端说明](frontend/README.md)。若当前在 `frontend/`，执行 `cd ..` 返回 `Experiment2/`，再运行 `node docs/report.mjs`，即可使用现有评测数据与运行截图重新生成报告。

## 数据与模型来源

- 论文来自[课程列出的 arXiv 编号](scripts/papers.json)，各论文的使用与再分发条件请查阅对应 arXiv 摘要页及其许可说明。
- 图片来自 [Ultralytics COCO128](https://docs.ultralytics.com/datasets/detect/coco128/)。检索只读取图片，压缩包中的标注只用于可选评测。图片使用条件请参考 [COCO 数据集条款](https://cocodataset.org/#termsofuse)和原始图片许可。
- 各预训练模型的来源及许可见上方技术表中的模型卡。仓库提供代码、下载脚本、测试、演示截图和评测记录。原始论文、完整图片集、模型权重和个人索引保存在本地数据目录。
