# 基于 CLIP 的噪声标签检测与纠正

多模态机器学习大作业一　张亦弛　26115077

提交目录中的 `results.csv` 按错标分数从高到低列出 50 张图像，每行对应一张图片。

| 第一列 `filename` | 第二列 `wrong_label` | 第三列 `true_label` |
| --- | --- | --- |
| 原图文件名 | 原始标注中该图的 `annotation_cls` | 模型给出的纠正标签 |

两列标签都保留完整的类别名、别名及大小写。部分标签内含逗号，请使用 CSV 解析器读取。

## 复现实验

在解压后的作业根目录运行下列命令。使用 Python 3.10，实测环境为 Python 3.10.19、PyTorch 2.6.0+cu124、Transformers 4.57.0、NVIDIA H100。仅做推理，不需要训练。

1. 新建 `data/`，将原始标注 `experiment_1_infos.json` 和 `Experiment1_Image.zip` 放入其中。也可用 `data/Experiment1_Image/` 下的原图代替压缩包。若两者都存在，优先读目录。数据和模型权重不随作业提交。
2. 安装依赖并运行推理。已有兼容环境可以跳过安装。显存较小时，可将 `--batch 8` 改为 `--batch 1`。无 GPU 时可用 `--device cpu`。

```bash
python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r code/requirements.txt
HF_ENDPOINT=https://hf-mirror.com python code/detect.py --data data --out output --batch 8 --save-features
python code/verify.py data/experiment_1_infos.json output/results.csv
```

默认模型为 [OpenAI CLIP ViT-L/14@336px](https://huggingface.co/openai/clip-vit-large-patch14-336)，版本 `ce19dc912ca5cd21c8a653c79e251e808ccabcd1`。如已有该模型的完整本地副本，可通过 `--model` 指定包含配置、分词器和权重的目录，离线执行同一实验。

```bash
python code/detect.py --data data --model models --out output --save-features
```

## 程序与输出

- `encode.py` 检查标注和图像能否逐一对应。图像使用中心裁剪、等比例补边及各自的水平翻转，类别采用 6 条英文提示。文件名仅用于定位图像和写入结果。
- `detect.py` 计算图文余弦相似度，并用其他图像的视觉相似度辅助排序。默认近邻权重为 0.15，按实验给出的噪声数选取前 50 张。相同分数按输入顺序排序。
- `verify.py` 仅依赖 Python 标准库。它检查列名、行数和文件名唯一性，逐行核对 `wrong_label` 是否与原标注一致，并确认 `true_label` 在词表中且不同于原标注。它不判断预测是否正确。

程序将纠正名单写入 `output/results.csv`。统计文件集中在 `output/diagnostics/`。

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
