# 作业一 · 基于 CLIP 的噪声标签检测与纠正

[实验报告（6 页）](clip-report.pdf) · [50 条纠正结果](results.csv) · [源码与环境说明](code/README.md)

课程提供 441 张图像和 97 个类别，已知其中 50 张图像的标注有误。实验用 CLIP ViT-L/14@336px 对图像与类别进行匹配，比较单提示、多提示、多视图和视觉近邻融合四种设置。对每张图，取最强替代类别与原标注类别的得分差，按差值从高到低排序，选出前 50 条。

## 查看结果

[results.csv](results.csv) 的三列依次是文件名、给定的原标签、模型给出的纠正标签。类别别名可能包含逗号，请用 CSV 读取器打开。报告第 2 页介绍方法，第 3–4 页展示对照实验与边界样本，第 5–6 页按 CSV 顺序展示全部 50 张图。

例如，`n02490219_6536.JPEG` 的原标签是 `ground beetle, carabid beetle`，模型建议改为 `marmoset`。四组设置选出了相同的 50 张图。该一致性反映选样稳定性，无法单独证明纠正准确率。

## 检查结果和准备数据

从课程仓库根目录执行一次 `cd Experiment1`，在能看到 `results.csv` 和 `code/` 的位置运行本页命令。以下两种检查只需要 Python 3，系统若只有 `python3` 可用它替换 `python`。

**仅有仓库**　检查三列表头、非空字段、50 个不同文件名，以及每条建议与原标签是否不同。

```bash
python code/verify.py --csv-only results.csv
```

**有课程标注**　在这里新建 `data/` 目录，放入课程原始文件 `experiment_1_infos.json`。下方命令还会比对文件名与原标签，并确认建议标签属于课程词表。

```bash
python code/verify.py data/experiment_1_infos.json results.csv
```

**完整推理**　课程标注和图片包均需自行准备。将 `Experiment1_Image.zip` 与 JSON 放在同一目录。也可以解压为 `data/Experiment1_Image/`。按[复现实验说明](code/README.md#复现实验)在独立的 Python 3.10 环境中执行推理。输出写至 `output/results.csv`，提交版保持不变。

首次运行需要下载 CLIP 权重。在一台 Apple M2、16 GB 内存的电脑上，使用 Transformers 4.57.6 和 CPU 从下载到生成结果约用 49 分钟，生成的 CSV 与提交版逐字节一致。若只核对提交内容，前两个检查均无需权重或 GPU。

[返回课程首页](../README.md)
