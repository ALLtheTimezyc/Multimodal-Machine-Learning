# 作业一 · 基于 CLIP 的噪声标签检测与纠正

[实验报告（6 页）](实验报告.pdf) · [50 条纠正结果](results.csv) · [源码与环境说明](code/README.md)

课程提供 441 张图像和 97 个类别，已知其中 50 张图像的标注有误。实验用 CLIP ViT-L/14@336px 对图像与类别进行匹配，比较单提示、多提示、多视图和视觉近邻融合四种设置。对每张图，取最强替代类别与原标注类别的得分差，按差值从高到低排序，选出前 50 条。

## 查看结果

[results.csv](results.csv) 的三列依次是文件名、给定的原标签、模型给出的纠正标签。类别别名可能包含逗号，请用 CSV 读取器打开。报告第 2 页介绍方法，第 3–4 页展示对照实验与边界样本，第 5–6 页按 CSV 顺序展示全部 50 张图。

例如，`n02490219_6536.JPEG` 的原标签是 `ground beetle, carabid beetle`，模型建议改为 `marmoset`。四组设置选出了相同的 50 张图。该一致性反映选样稳定性，无法单独证明纠正准确率。

## 用课程文件核验 CSV

以下命令在本目录 `Experiment1/` 内执行。将课程提供的 `experiment_1_infos.json` 放入 `data/`。这一步只依赖 Python 标准库，无需 GPU 或模型权重。

```bash
python code/verify.py data/experiment_1_infos.json results.csv
```

脚本检查表头、条数、文件名是否唯一、原标签是否一致，以及纠正标签是否合法。重新推理时还需要 `Experiment1_Image.zip` 或同名图像目录。请按[复现实验说明](code/README.md#复现实验)使用独立环境安装依赖。新结果默认写入 `output/results.csv`，保留提交版供比对。

[返回课程首页](../README.md)
