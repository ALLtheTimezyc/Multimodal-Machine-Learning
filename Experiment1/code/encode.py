"""从课程数据中提取 CLIP 特征。输入可以是原压缩包或已解压的图像目录。"""
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile
import json

import numpy as np
from PIL import Image, ImageOps


MODEL = "openai/clip-vit-large-patch14-336"
REVISION = "ce19dc912ca5cd21c8a653c79e251e808ccabcd1"
# 这里只对类名做词义消歧。最终结果保留 JSON 的完整原文。
GLOSS = {
    "amphibian": "amphibious vehicle on land or water",
    "Angora": "Angora rabbit",
    "apiary": "apiary with beehives",
    "Blenheim spaniel": "Blenheim spaniel dog",
    "bull mastiff": "bullmastiff dog",
    "chiton": "chiton, a marine mollusk on a rock",
    "chow": "chow chow dog",
    "clumber": "Clumber spaniel dog",
    "collie": "collie dog",
    "consomme": "bowl of clear consomme soup",
    "diaper": "baby diaper",
    "dock": "dock for boats",
    "English springer": "English springer spaniel dog",
    "harvestman": "harvestman arachnid with long thin legs",
    "head cabbage": "head of cabbage",
    "hoopskirt": "hoop skirt",
    "jacamar": "jacamar bird",
    "ladle": "soup ladle",
    "Madagascar cat": "ring-tailed lemur",
    "Newfoundland": "Newfoundland dog",
    "notebook": "laptop computer",
    "organ": "pipe organ with a keyboard",
    "patas": "patas monkey",
    "pickup": "pickup truck",
    "ptarmigan": "ptarmigan bird",
    "scale": "weighing scale",
    "shoji": "Japanese shoji sliding paper screen",
    "siamang": "siamang gibbon",
    "slug": "garden slug",
    "studio couch": "convertible sofa bed",
    "swing": "playground swing",
    "switch": "electric light switch",
    "television": "television set",
    "tub": "large tub or vat",
    "vestment": "ceremonial vestment worn by clergy",
}


def prompts(label):
    """第一个模板也用作单提示基线。"""
    short = label.split(",")[0].strip()
    name = GLOSS.get(short, short)
    return [
        f"a photo of a {short}.",
        f"a photo of a {label}.",
        f"a photo of the {name}.",
        f"a close-up photo of a {name}.",
        f"a cropped photo of the {name}.",
        f"a picture of a {name}.",
    ]


def load_records(data_dir):
    records = json.loads((data_dir / "experiment_1_infos.json").read_text("utf-8"))
    names = [r["filename"] for r in records]
    if not names or len(set(names)) != len(names):
        raise ValueError("标注为空，或文件名重复")
    if any(Path(n).name != n or not n for n in names):
        raise ValueError("filename 必须为文件名")
    classes = sorted(set(r["annotation_cls"] for r in records))
    mapping = {c: i for i, c in enumerate(classes)}
    y = np.array([mapping[r["annotation_cls"]] for r in records])
    return np.array(names), np.array(classes), y


@contextmanager
def image_source(data_dir, names):
    """仅通过文件名定位图像，类别信息只来自 annotation_cls。"""
    directory = data_dir / "Experiment1_Image"
    if directory.is_dir():
        available = {p.name for p in directory.iterdir() if p.suffix.lower() in {".jpeg", ".jpg"}}
        if available != set(names):
            raise ValueError("图像目录与标注文件不匹配")
        yield lambda name: (directory / name).open("rb")
    else:
        with ZipFile(data_dir / "Experiment1_Image.zip") as archive:
            prefix = "Experiment1_Image/"
            available = [p[len(prefix):] for p in archive.namelist()
                         if p.startswith(prefix) and p.lower().endswith((".jpeg", ".jpg"))]
            if sorted(available) != sorted(names):
                raise ValueError("压缩包与标注文件不匹配")
            yield lambda name: archive.open(prefix + name)


def encode(data_dir, model_path, device, batch):
    """一次前向提取每张图的四种视图，以及每个类的六条文本特征。"""
    import torch
    import torch.nn.functional as F
    from transformers import CLIPImageProcessor, CLIPModel, CLIPTokenizerFast

    names, classes, y = load_records(data_dir)
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    local = Path(model_path).is_dir()
    options = {"local_files_only": True} if local else {"revision": REVISION}
    model = CLIPModel.from_pretrained(model_path, **options).eval().to(device)
    proc = CLIPImageProcessor.from_pretrained(model_path, **options)
    tokenizer = CLIPTokenizerFast.from_pretrained(model_path, **options)
    size = model.config.vision_config.image_size
    fill = tuple(round(255 * x) for x in proc.image_mean)
    print(f"{len(names)} 张图片 / {len(classes)} 类 / {device} / 边长 {size}", flush=True)

    with torch.inference_mode():
        texts = [p for c in classes for p in prompts(c)]
        text_vecs = []
        for start in range(0, len(texts), 64):
            inputs = tokenizer(texts[start:start + 64], padding=True, return_tensors="pt")
            z = model.get_text_features(**inputs.to(device))
            text_vecs.append(F.normalize(z.float(), dim=-1).cpu())
        text = torch.cat(text_vecs).reshape(len(classes), len(prompts(classes[0])), -1)
        visual = []
        with image_source(data_dir, names) as open_image:
            for start in range(0, len(names), batch):
                imgs = []
                for name in names[start:start + batch]:
                    with open_image(name) as f, Image.open(f) as im:
                        rgb = ImageOps.exif_transpose(im).convert("RGB")
                        # 标准中心裁剪与等比例全图补边互补，镜像在张量上完成。
                        whole = ImageOps.pad(rgb, (size, size), Image.Resampling.BICUBIC, color=fill)
                        imgs.extend([rgb, whole])
                x = proc(images=imgs, return_tensors="pt").pixel_values.to(device)
                views = torch.stack([x, x.flip(-1)], dim=1).flatten(0, 1)
                z = model.get_image_features(pixel_values=views)
                visual.append(F.normalize(z.float(), dim=-1).reshape(-1, 4, z.shape[-1]).cpu())
                if start % (batch * 5) == 0 or start + batch >= len(names):
                    print(f"已编码 {min(start + batch, len(names))}/{len(names)}", flush=True)
        print("图像特征", torch.cat(visual).shape, "文本特征", text.shape, flush=True)
        return dict(names=names, classes=classes, y=y, text=text.numpy(),
                    visual=torch.cat(visual).numpy(), scale=model.logit_scale.exp().item())
