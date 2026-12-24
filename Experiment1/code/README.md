# 基于 CLIP 的噪声标签检测与纠正

多模态机器学习大作业一　张亦弛　26115077

提交目录中的 `results.csv` 按错标分数从高到低列出 50 张图像，每行对应一张图片。

| 第一列 `filename` | 第二列 `wrong_label` | 第三列 `true_label` |
| --- | --- | --- |
| 原图文件名 | 原始标注中该图的 `annotation_cls` | 模型给出的纠正标签 |

两列标签都保留完整的类别名、别名及大小写。部分标签内含逗号，请使用 CSV 解析器读取。

## 复现实验

**运行位置为 `Experiment1/`**。从课程仓库根目录执行一次 `cd Experiment1`，确认当前目录下有 `code/` 和 `results.csv`。若只想[检查提交表格](../README.md#检查结果和准备数据)，无需安装模型依赖。

1. 新建 `data/`，将课程文件 `experiment_1_infos.json` 和 `Experiment1_Image.zip` 放入其中。也可用 `data/Experiment1_Image/` 下的原图代替压缩包。若两者都存在，优先读目录。仓库不含上述原件或模型权重。
2. 新建并激活 Python 3.10 环境。Apple 芯片 Mac 和 Linux 使用 `python3.10 -m venv .venv` 后运行 `source .venv/bin/activate`。Windows PowerShell 使用 `py -3.10 -m venv .venv` 后运行 `.\.venv\Scripts\Activate.ps1`。Intel Mac 缺少适用的 PyTorch 安装包，可直接执行前面的 CSV 检查。
3. 本次复现使用 PyTorch 2.6.0 和 Transformers 4.57.6。仅在 Windows 或 Linux 且只用 CPU 时，可先安装下面的 CPU 版 PyTorch，减少下载量。Apple 芯片 Mac 跳过此步。使用 NVIDIA GPU 时可按本机 CUDA 版本预装对应的 PyTorch 和 torchvision。

```bash
python -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cpu
```

随后安装其余依赖，执行推理和核验。程序自动选择 CUDA 或 CPU，也可指定 `--device cpu`。内存不足时把 `--batch 8` 改为 `--batch 1`。

```bash
python -m pip install -r code/requirements.txt
python code/detect.py --data data --out output --batch 8 --save-features
python code/verify.py data/experiment_1_infos.json output/results.csv
```

网络较慢时，安装依赖可在 `pip install` 命令末尾添加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。模型下载可在启动 Python 前设置 `export HF_ENDPOINT=https://hf-mirror.com`，PowerShell 使用 `$env:HF_ENDPOINT = "https://hf-mirror.com"`。

默认模型为 [OpenAI CLIP ViT-L/14@336px](https://huggingface.co/openai/clip-vit-large-patch14-336)，版本 `ce19dc912ca5cd21c8a653c79e251e808ccabcd1`。如已有该模型的完整本地副本，可通过 `--model` 指定包含配置、分词器和权重的目录，离线执行同一实验。

```bash
python code/detect.py --data data --model models --out output --save-features
```

## 程序与输出

- `encode.py` 检查标注和图像能否逐一对应。图像使用中心裁剪、等比例补边及各自的水平翻转，类别采用 6 条英文提示。文件名仅用于定位图像和写入结果。
- `detect.py` 计算图文余弦相似度，并用其他图像的视觉相似度辅助排序。默认近邻权重为 0.15，按实验给出的噪声数选取前 50 张。相同分数按输入顺序排序。
- `verify.py` 仅依赖 Python 标准库。`--csv-only` 仅检查表格内部一致性。提供 JSON 后，脚本还会逐行核对 `wrong_label` 与原标注，并确认 `true_label` 在词表中。两种检查均无法判定建议标签的真实准确率。

程序将纠正名单写入 `output/results.csv`。在 Apple M2 上使用 Python 3.10.22、PyTorch 2.6.0 与 Transformers 4.57.6 复算后，50 条记录的顺序和标签均与原始 H100 实验一致。要检查两个文件的字节是否相同，运行下方命令。遇到差异时，可先检查文件换行符，再对照排名与类别。

```bash
python -c "import filecmp; print(filecmp.cmp('results.csv', 'output/results.csv', shallow=False))"
```

统计文件集中在 `output/diagnostics/`。

| 文件 | 用途 |
| --- | --- |
| `ranking.csv` | 441 张图的排名、原标签、最强替代标签、分数与入选标记。未入选的行也显示替代标签，以便核对边界。 |
| `comparison.csv` | 每张图在四种设置下的前两名及原标签得分。 |
| `summary.json` | 四组对照、分数断点、近邻权重敏感性。重合数以当前融合结果为参照。 |
| `embeddings.npz` | 仅在使用 `--save-features` 时生成。包含图文特征、原标签索引、文件名和类别词表。 |

按以下方式可复用缓存，将近邻权重设为 0，单独复现多提示、多视图的对照组。缓存应和本次数据及模型版本一致。

```bash
python code/detect.py --features output/diagnostics/embeddings.npz --weight 0 --out without_neighbors
```

报告中的实验设置依次对应 `single`、`prompts`、`views`、`fusion`。不同计算设备和库版本可能引入少量浮点误差。课程材料未提供逐图真值，设置之间的一致率不能用于估计准确率。
