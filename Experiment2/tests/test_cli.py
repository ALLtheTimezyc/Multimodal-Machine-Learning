"""Exercise main.py as a command line, with no model downloads or persistent data."""

import json
from pathlib import Path
import runpy
import sys

from PIL import Image
import pytest

import backend.library
from backend.documents import digest
from test_library import FixtureEncoder, paper


ENTRY = Path(__file__).resolve().parents[1] / "main.py"


@pytest.fixture
def invoke(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LUMEN_DATA", str(tmp_path / "catalog"))
    monkeypatch.setenv("LUMEN_PROFILE", "lite")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(backend.library, "Encoders", lambda profile: FixtureEncoder())

    def command(*args, code=0, as_json=True):
        argv = [str(ENTRY), *(str(arg) for arg in args)]
        if as_json:
            argv.append("--json")
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit) as exit_info:
            runpy.run_path(str(ENTRY), run_name="__main__")
        output = capsys.readouterr()
        assert exit_info.value.code == code, (output.err, output.out)
        if as_json:
            return json.loads(output.out)
        return output

    return command


def test_index_search_lists_ask_and_persistence(invoke, tmp_path):
    folder = tmp_path / "reading notes"
    a = paper(folder / "a.pdf", "Background material", "Visual object detection")
    b = paper(folder / "b.pdf", "Language translation tasks")
    first = invoke("index_papers", folder)
    assert first["indexed"] == 2 and not first["errors"]
    assert invoke("index_papers", folder)["skipped"] == 2
    assert invoke("index_papers", folder, "--rebuild")["indexed"] == 2
    search = invoke("search_paper", "图像", "-k", "1")
    assert len(search) == 1 and search[0]["path"] == str(a) and search[0]["page"] == 2
    assert "Visual object" in search[0]["snippet"]
    assert invoke("search_paper", "翻译", "--limit", 1, "--files-only") == [str(b)]
    output = invoke("search_paper", "图像", "--top-k", 1, "--files-only", as_json=False)
    assert output.out.strip() == str(a) and output.err == ""
    reply = invoke("ask", "图像", "--ids", digest(a))
    assert "Visual object" in reply["answer"]
    assert {s["path"] for s in reply["sources"]} == {str(a)}
    stats = invoke("stats")
    assert stats["resources"] == {"paper": 2} and stats["indexed"]["lite"] == 2
    # Global options work before and after the command. Alternate roots stay isolated.
    alternate = tmp_path / "empty"
    assert invoke("--root", alternate, "stats")["resources"] == {}
    assert invoke("stats", "--root", alternate)["resources"] == {}


def test_image_cli_and_unreadable_query(invoke, tmp_path):
    folder = tmp_path / "images"
    folder.mkdir()
    red, blue = folder / "red.png", folder / "blue.jpeg"
    Image.new("RGB", (45, 31), "red").save(red)
    Image.new("RGB", (45, 31), "blue").save(blue)
    paper(folder / "ignored.pdf", "Language translation")
    assert invoke("index_images", folder)["indexed"] == 2
    assert invoke("search_image", "红色", "--files-only", "-k", 1) == [str(red)]
    assert invoke("similar", blue, "--files-only", "-k", 1) == [str(blue)]
    invalid = folder / "bad.png"
    invalid.write_bytes(b"invalid input")
    result = invoke("similar", invalid, code=1, as_json=False)
    assert result.err and "Traceback" not in result.err


def test_single_add_organize_and_undo(invoke, tmp_path):
    folder = tmp_path / "mixed"
    a = paper(folder / "a.pdf", "Abstract: Visual recognition")
    b = paper(folder / "nested" / "b.pdf", "Abstract: Language translation")
    old_a, old_b = digest(a), digest(b)
    dest = tmp_path / "archive"
    preview = invoke("add_paper", a, "--topics", "CV,NLP", "--dry-run")
    assert preview["moved"] == 0 and preview["preview"][0]["topic"] == "CV"
    assert a.exists() and not invoke("stats")["can_undo"]
    single = invoke("add_paper", a, "--topics", "CV,NLP")
    assert single["moved"] == 1 and digest(folder / "CV" / a.name) == old_a
    assert invoke("undo")["restored"] == 1 and digest(a) == old_a
    batch = invoke("organize_papers", folder, "--topics", "CV，NLP", "--dest", dest)
    assert batch["moved"] == 2
    assert digest(dest / "CV" / a.name) == old_a
    assert digest(dest / "NLP" / b.name) == old_b
    assert invoke("stats")["can_undo"]
    assert invoke("search_paper", "翻译", "--files-only", "-k", 1) == [
        str(dest / "NLP" / b.name)
    ]
    assert invoke("undo")["restored"] == 2
    assert digest(a) == old_a and digest(b) == old_b


@pytest.mark.parametrize("contents", ["empty", "invalid", "duplicate"])
def test_no_eligible_papers_never_reorganizes_existing_library(
    invoke, tmp_path, contents
):
    prior = paper(tmp_path / "prior" / "a.pdf", "Computer vision results")
    original = digest(prior)
    invoke("index_papers", prior.parent)
    folder = tmp_path / "new"
    folder.mkdir()
    if contents == "invalid":
        (folder / "bad.pdf").write_bytes(b"not a paper")
    if contents == "duplicate":
        (folder / "copy.pdf").write_bytes(prior.read_bytes())
    report = invoke(
        "organize_papers", folder, "--topics", "CV,NLP", code=int(contents == "invalid")
    )
    assert report["preview"] == [] and report["moved"] == 0
    assert bool(report["errors"]) == (contents == "invalid")
    assert digest(prior) == original and not invoke("stats")["can_undo"]


def test_validation_errors_use_nonzero_exit_and_do_not_modify_files(invoke, tmp_path):
    source = paper(tmp_path / "source.pdf", "Visual features for image search")
    original = digest(source)
    for args in [
        ("organize_papers", source, "--topics", "CV"),
        ("add_paper", source.parent, "--topics", "CV"),
        ("add_paper", source, "--topics", ", ,"),
        ("add_paper", source, "--topics", "../unsafe"),
        ("index_papers", tmp_path / "absent"),
        ("search_paper", "x", "--top-k", 0),
        ("undo",),
    ]:
        result = invoke(*args, code=1, as_json=False)
        assert result.err and "Traceback" not in result.err
    assert invoke("stats")["resources"] == {} and digest(source) == original
    assert invoke("add_paper", source, code=2, as_json=False).err
