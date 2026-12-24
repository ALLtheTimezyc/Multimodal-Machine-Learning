"""No models, servers or external sample data are needed for the course-data tests."""

import io
import zipfile
from types import SimpleNamespace

import numpy as np
import pymupdf
import pytest
from PIL import Image

from backend.library import Library
from scripts import benchmark as bench
from scripts import download_data as dl


def pdf_bytes():
    with pymupdf.open() as doc:
        doc.new_page().insert_text(
            (70, 70), "Abstract. Visual features for image recognition."
        )
        return doc.tobytes()


def make_archive(root):
    path = root / ".downloads/coco128.zip"
    path.parent.mkdir()
    with zipfile.ZipFile(path, "w") as z:
        for i in range(128):
            stream = io.BytesIO()
            Image.new("RGB", (10, 10), color=(i, 100, 23)).save(stream, format="JPEG")
            z.writestr(f"coco128/images/train2017/{i:012}.jpg", stream.getvalue())
        z.writestr(
            "coco128/labels/train2017/000000000000.txt",
            "15 .1 .1 .2 .3\n15 .2 .3 .4 .5\n",
        )
        z.writestr("coco128/images/train2017/../../leak.jpg", "invalid")
        z.writestr("../escaped", "invalid")
    return path


def test_course_manifest_and_cases():
    ids = [paper["id"] for paper in dl.PAPERS]
    assert len(ids) == len(set(ids)) == 50
    assert len([aid for group in bench.TOPICS.values() for aid in group]) == len(ids)
    assert set(ids) == set(bench.GOLD)
    assert len(bench.CASES["paper_queries"]) == 20
    for relevant in bench.CASES["paper_queries"].values():
        assert relevant and set(relevant) <= set(ids)
    for paper in dl.PAPERS:
        name = dl.paper_filename(paper)
        assert len(name.encode()) < 256 and name.endswith(f"[{paper['id']}].pdf")
        assert not any(c in name for c in "/:\\*?<>|")


def test_publish_only_valid_files_and_preserve_existing(tmp_path, monkeypatch):
    path = tmp_path / "papers" / "sample.pdf"
    with pytest.raises(ValueError):
        dl.install(path, lambda f: f.write(b"<html>invalid</html>"), dl.is_pdf)
    assert not path.exists() and not list(path.parent.glob("*.part"))

    def unsupported(*args):
        raise OSError("volume does not support hard links")

    monkeypatch.setattr(dl.os, "link", unsupported)
    payload = pdf_bytes()
    assert dl.install(path, lambda f: f.write(payload), dl.is_pdf) == "完成"
    assert dl.install(path, lambda f: pytest.fail(), dl.is_pdf) == "已有"
    assert path.read_bytes() == payload
    path.write_bytes(b"user-owned")
    with pytest.raises(ValueError):
        dl.install(path, lambda f: f.write(payload), dl.is_pdf)
    assert path.read_bytes() == b"user-owned"


def test_extract_only_whitelisted_images_and_score_labels_separately(
    tmp_path, monkeypatch
):
    archive = make_archive(tmp_path)
    monkeypatch.setattr(
        dl.requests, "get", lambda *a, **k: pytest.fail("No download expected")
    )
    assert dl.main(["--root", str(tmp_path), "--only", "images"]) == 0
    dl.download_images(tmp_path)
    assert len(list((tmp_path / "images").glob("*.jpg"))) == 128
    assert not (tmp_path / "escaped").exists() and not (tmp_path / "labels").exists()
    assert not (tmp_path / "leak.jpg").exists()
    names, cases = bench.coco_cases(archive)
    assert len(names) == 128 and cases["一只猫"] == {"000000000000.jpg"}


def test_metrics_match_hand_calculation():
    class Ranked:
        def search(self, question, *args, **kwargs):
            return [{"id": key} for key in ("a", "b")]

    output = bench.retrieval(
        Ranked(),
        "paper",
        {"a": "A", "b": "B", "c": "C"},
        {"one": ["B", "C"], "two": ["C"], "missing": ["D"]},
        "hybrid",
    )
    assert output["skipped"] == ["missing"]
    assert output["hit_at_5"] == 0.5
    assert output["recall_at_5"] == 0.25
    assert output["mrr_at_5"] == 0.25
    lib = SimpleNamespace(
        classify=lambda ids, labels: [{"id": i, "topic": "CV"} for i in ids]
    )
    output = bench.classification(lib, {"a": "1512.03385", "b": "1706.03762"})
    assert output["accuracy"] == 0.5
    assert output["macro_f1"] == pytest.approx(1 / 3)


def test_evaluation_scopes_to_profile_and_does_not_move_files(tmp_path):
    class Encoder:
        def text(self, texts, query=False):
            return np.ones((len(texts), 2), dtype=np.float32) / np.sqrt(2)

    folder = tmp_path / "papers"
    folder.mkdir()
    paper = folder / dl.paper_filename(dl.PAPERS[0])
    paper.write_bytes(pdf_bytes())
    lib = Library(root=tmp_path, encoder=Encoder())
    assert lib.index(folder)["indexed"] == 1
    report = bench.evaluate(lib, "papers", "all")
    assert report["available_papers"] == 1
    assert set(report["papers"]) == {"dense", "bm25", "rrf", "hybrid"}
    assert report["papers"]["dense"]["hit_at_5"] == 1
    assert report["papers"]["bm25"]["hit_at_5"] == 0
    bench.evaluate(lib, "classify")
    assert paper.is_file() and not lib.can_undo
    pro = Library(profile="pro", root=tmp_path, encoder=Encoder())
    with pytest.raises(ValueError):
        bench.evaluate(pro, "papers")
