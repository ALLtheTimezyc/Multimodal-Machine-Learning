"""Offline application tests. Only model inference is replaced, never the files or DB."""

from __future__ import annotations

import errno
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pymupdf
import pytest
from PIL import Image

from backend.documents import digest
from backend.library import Library


class FixtureEncoder:
    """Unit vectors make retrieval order explicit, independently of model versions."""

    def __init__(self, dimensions=3):
        self.axes = np.eye(dimensions, dtype=np.float32)
        self.passages = self.frames = self.reranks = 0

    def text(self, texts, query=False):
        if not query:
            self.passages += len(texts)

        def axis(s):
            s = s.lower()
            if any(word in s for word in ("vision", "visual", "image", "图像")):
                return 0
            if any(word in s for word in ("language", "translation", "翻译")):
                return 1
            return 2

        return self.axes[[axis(s) for s in texts]]

    def image_text(self, texts):
        return self.axes[[0 if "红" in s else 1 for s in texts]]

    def images(self, paths):
        self.frames += len(paths)
        indexes = []
        for path in paths:
            with Image.open(path) as img:
                r, _, b = img.convert("RGB").getpixel((0, 0))
                indexes.append(0 if r > b else 1)
        return self.axes[indexes]

    def rerank(self, query, texts):
        self.reranks += 1
        return [float("translation" in s.lower()) for s in texts]


@pytest.fixture
def lib(tmp_path):
    return Library(root=tmp_path / "catalog", encoder=FixtureEncoder())


def paper(path: Path, *pages: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as doc:
        doc.set_metadata({"title": "Research notes", "author": "A. Example"})
        for text in pages:
            doc.new_page().insert_text((70, 70), text)
        path.write_bytes(doc.tobytes())
    return path


def test_incremental_index_deduplication_and_persistent_page_search(lib, tmp_path):
    folder = tmp_path / "papers"
    source = paper(
        folder / "a.pdf", "Introductory material", "Visual features and vision tasks"
    )
    other = paper(folder / "b.PDF", "Language translation experiments")
    (folder / "copy.pdf").write_bytes(source.read_bytes())
    first = lib.index(folder, "paper")
    assert (first["indexed"], first["skipped"], first["errors"]) == (2, 1, [])
    assert lib.enc.passages == 3
    again = lib.index(folder, "paper")
    assert (again["indexed"], again["skipped"]) == (0, 3)
    assert lib.enc.passages == 3

    reopened = Library(root=lib.root, encoder=FixtureEncoder())
    matches = reopened.search("图像", "paper")
    assert len(matches) == 2
    top = matches[0]
    assert top["id"] == digest(source)
    assert top["authors"] == "A. Example"
    assert top["page"] == 2 and "Visual features" in top["snippet"]
    assert reopened.enc.passages == 0
    restricted = reopened.search("图像", "paper", ids=[digest(other)])
    assert [r["id"] for r in restricted] == [digest(other)]
    assert len(reopened.search("图像", "paper", per_file=2)) == 3

    # An update from another process must invalidate the reader's in-memory matrix.
    old_id = digest(other)
    paper(other, "New language translation benchmarks with extra experiments")
    assert lib.index(folder, "paper")["indexed"] == 1
    assert lib.enc.passages == 4
    assert reopened.search("翻译", "paper", limit=1)[0]["id"] == digest(other)
    with pytest.raises(KeyError):
        reopened.get(old_id)


def test_profile_specific_embeddings_and_rerank(lib, tmp_path, monkeypatch):
    folder = tmp_path / "pairs"
    visual = paper(folder / "one.pdf", "Visual features for computer vision")
    language = paper(folder / "two.pdf", "Language translation in practice")
    lib.index(folder)
    pro = Library("pro", lib.root, FixtureEncoder(5), SimpleNamespace(available=False))
    with pytest.raises(ValueError):
        pro.search("图像", "paper")
    assert pro.index(folder)["indexed"] == 2
    monkeypatch.setenv("LUMEN_RERANK", "1")
    assert pro.search("图像", "paper")[0]["id"] == digest(language)
    assert pro.enc.reranks == 1
    assert lib.search("图像", "paper")[0]["id"] == digest(visual)
    monkeypatch.setenv("LUMEN_RERANK", "0")
    assert pro.search("图像", "paper")[0]["id"] == digest(visual)
    assert pro.enc.reranks == 1


def test_image_search_and_mixed_index(lib, tmp_path):
    folder = tmp_path / "mixed"
    paper(folder / "paper.pdf", "Study of visual features")
    for color in ("red", "blue"):
        Image.new("RGB", (40, 30), color).save(folder / f"{color}.png")
    assert lib.index(folder, "image")["indexed"] == 2
    assert lib.index(folder)["indexed"] == 1
    assert lib.enc.frames == 2
    hit = lib.search("红色", "image")[0]
    assert (hit["name"], hit["width"], hit["height"]) == ("red.png", 40, 30)
    result = lib.search("", "image", image=folder / "blue.png", limit=1)
    assert result[0]["name"] == "blue.png"
    assert {hit["kind"] for hit in lib.search("图像")} == {"paper", "image"}


def test_classification_is_a_preview_and_preserves_metadata(lib, tmp_path):
    folder = tmp_path / "to_sort"
    visual = paper(folder / "a.pdf", "Abstract: Visual features for object detection")
    language = paper(
        folder / "b.pdf", "Abstract: Language translation from parallel text"
    )
    ids = lib.index(folder)["ids"]
    visual_id, language_id = digest(visual), digest(language)
    lib.update(
        visual_id, {"favorite": True, "notes": "Review this", "path": "/invalid"}
    )
    rows = lib.classify(ids, ["NLP", "CV", "CV"])
    assert {r["id"]: r["topic"] for r in rows} == {visual_id: "CV", language_id: "NLP"}
    assert not lib.can_undo and visual.exists() and language.exists()
    assert lib.move(rows) == 2 and lib.can_undo
    assert not visual.exists() and not language.exists()
    hit = lib.search("图像", "paper", limit=1)[0]
    assert hit["path"] == str(folder / "CV" / visual.name)
    assert hit["topic"] == "CV" and hit["favorite"] and hit["notes"] == "Review this"
    assert lib.move(rows) == 0
    assert lib.move(undo=True) == 2
    assert (
        not lib.can_undo
        and digest(visual) == visual_id
        and digest(language) == language_id
    )
    assert lib.get(visual_id)["topic"] == ""
    with pytest.raises(ValueError):
        lib.move(undo=True)


def test_collision_undo_does_not_replace_an_existing_file(lib, tmp_path):
    source = paper(tmp_path / "a.pdf", "Vision for robots")
    original = source.read_bytes()
    ref = lib.index(source)["ids"][0]
    existing = paper(tmp_path / "CV" / "a.pdf", "An unrelated paper")
    keep = existing.read_bytes()
    lib.move([{"id": ref, "topic": "CV"}])
    moved = Path(lib.get(ref)["path"])
    assert moved != existing and moved.parent == existing.parent
    assert existing.read_bytes() == keep and moved.read_bytes() == original
    source.write_bytes(b"someone else's file")
    with pytest.raises((FileExistsError, ValueError)):
        lib.move(undo=True)
    assert source.read_bytes() == b"someone else's file"
    assert moved.read_bytes() == original
    assert lib.can_undo and Path(lib.get(ref)["path"]) == moved
    source.rename(source.with_suffix(".saved"))
    assert lib.move(undo=True) == 1
    assert not moved.exists() and source.read_bytes() == original
    assert existing.read_bytes() == keep


def test_move_rolls_back_files_and_database_when_later_source_changes(lib, tmp_path):
    first = paper(tmp_path / "a.pdf", "Computer vision")
    second = paper(tmp_path / "b.pdf", "Language research")
    lib.index([first, second])
    rows = [{"id": digest(p), "topic": "Articles"} for p in (first, second)]
    second.write_bytes(b"edited after preview")
    with pytest.raises(ValueError):
        lib.move(rows)
    assert (
        digest(first) == rows[0]["id"]
        and second.read_bytes() == b"edited after preview"
    )
    assert not (tmp_path / "Articles" / first.name).exists()
    assert lib.get(rows[0]["id"])["path"] == str(first)
    assert not lib.can_undo


def test_move_between_filesystems(lib, tmp_path, monkeypatch):
    source = paper(tmp_path / "paper.pdf", "Vision and robotics")
    ref = lib.index(source)["ids"][0]

    def no_link(*args, **kwargs):
        raise OSError(errno.EXDEV, "cross-device link")

    monkeypatch.setattr(os, "link", no_link)
    assert lib.move([{"id": ref, "topic": "CV"}]) == 1
    assert not source.exists() and digest(Path(lib.get(ref)["path"])) == ref
    assert lib.move(undo=True) == 1 and digest(source) == ref


def test_disallowed_root_or_link_cannot_move_a_file(lib, tmp_path):
    folder = tmp_path / "allowed"
    source = paper(folder / "paper.pdf", "Study of image recognition")
    ref = lib.index(source)["ids"][0]
    rows = [{"id": ref, "topic": "CV"}]
    outside = tmp_path / "other"
    outside.mkdir()
    with pytest.raises(ValueError):
        lib.move(rows, directory=outside, allowed_roots=[folder])
    try:
        (folder / "CV").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory links unavailable")
    with pytest.raises(ValueError):
        lib.move(rows)
    assert source.exists() and not list(outside.iterdir())
    assert not lib.can_undo


@pytest.mark.parametrize(
    "topic", ["", ".", "..", "/root", "a/b", r"a\b", "a\nb", "COM1.txt"]
)
def test_invalid_topic_is_rejected_before_any_move(lib, tmp_path, topic):
    source = paper(tmp_path / "paper.pdf", "Study of image recognition")
    ref = lib.index(source)["ids"][0]
    with pytest.raises(ValueError):
        lib.move([{"id": ref, "topic": topic}])
    assert source.exists() and not lib.can_undo


def test_corrupt_and_unreadable_inputs_do_not_hide_valid_files(lib, tmp_path):
    folder = tmp_path / "mixed"
    good = paper(folder / "good.pdf", "Valid research paper")
    paper(folder / "blank.pdf", "")
    (folder / "bad.pdf").write_bytes(b"not PDF")
    (folder / "bad.png").write_bytes(b"not an image")
    (folder / "ignore.txt").write_text("unrelated", encoding="utf-8")
    result = lib.index(folder)
    assert result["ids"] == [digest(good)]
    assert len(result["errors"]) == 3
    assert len(lib.items()) == 1
    with pytest.raises(FileNotFoundError):
        lib.index(folder / "missing")
    with pytest.raises(ValueError):
        lib.index(folder, "unknown")
    with pytest.raises(ValueError):
        lib.search("  ")
    with pytest.raises(ValueError):
        lib.search("test", "unknown")
    with pytest.raises(ValueError):
        lib.classify(result["ids"], [])
    with pytest.raises(ValueError):
        lib.classify(["absent"], ["CV"])
