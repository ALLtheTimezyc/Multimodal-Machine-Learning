"""The split serving path must not send photos or secrets to the text endpoint."""

import hashlib
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.generation import Generator
from backend.library import Library
from scripts.benchmark_qa import FACTS, fact_hit
from scripts.prepare_qwen import prepare, validate
from test_library import FixtureEncoder, paper


@pytest.fixture
def split(tmp_path, monkeypatch):
    folder = tmp_path / "Qwen2.5-VL-7B-Instruct"
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    monkeypatch.setenv("LUMEN_VLM_DIR", str(folder))
    monkeypatch.setenv("LUMEN_LLM_URL", "http://127.0.0.1:18766/v1")
    monkeypatch.setenv("LUMEN_LLM_MODEL", "Qwen3-32B-AWQ")
    monkeypatch.setenv("LUMEN_AI_CLASSIFY", "1")
    monkeypatch.setenv("LUMEN_RERANK", "1")
    return Generator("pro")


def test_routes_text_and_vision_separately(split, monkeypatch):
    monkeypatch.setattr(split, "_api_stream", lambda prompt, limit: iter(["text"]))
    monkeypatch.setattr(
        split, "_local_stream", lambda prompt, paths, limit: iter(paths)
    )
    assert split.complete("test") == "text"
    assert list(split.stream("see", images=["sample.jpg"])) == ["sample.jpg"]
    assert split.vision_name == "Qwen2.5-VL-7B-Instruct"
    assert split.name == "Qwen3-32B-AWQ"


def test_lite_ignores_pro_environment(split):
    lite = Generator("lite")
    assert not lite.vision and not lite.available
    with pytest.raises(RuntimeError):
        lite.complete("test")


def test_web_distinguishes_backends(split, tmp_path):
    enc = FixtureEncoder()
    enc.device = "cuda"
    client = TestClient(create_app(Library("pro", tmp_path, enc, split)))
    s = client.get("/api/state").json()
    assert s["ai_classify"] and s["models"]["reranker"] == "BAAI/bge-reranker-v2-m3"
    assert s["models"]["llm"] == split.name and s["models"]["vlm"] == split.vision_name
    assert "18766" not in str(s)


@pytest.mark.parametrize(
    "reply,reviewed",
    [
        ('{"topic":"NLP","reason":"text"}', True),
        ('{"topic":"other"}', False),
        ("invalid", False),
    ],
)
def test_review_only_counts_valid_selections(tmp_path, monkeypatch, reply, reviewed):
    gen = SimpleNamespace(available=True, complete=lambda *args, **kwargs: reply)
    lib = Library("pro", tmp_path / "db", FixtureEncoder(), gen)
    monkeypatch.setenv("LUMEN_AI_CLASSIFY", "1")
    lib.index(paper(tmp_path / "example.pdf", "Visual object detection for vision"))
    v = lib.classify(None, ["CV", "NLP"])[0]
    assert v["reviewed"] is reviewed
    assert v["topic"] == ("NLP" if reviewed else "CV")


def test_protect_local_model_files(tmp_path):
    d = tmp_path / "sample"
    d.mkdir()
    f = d / "config.json"
    f.write_bytes(b"abcd")
    spec = (4, hashlib.sha256(b"abcd").hexdigest())
    assert validate(f, spec)
    f.write_bytes(b"abce")
    with pytest.raises(ValueError):
        prepare(tmp_path, "sample", "config.json", spec, True)
    assert f.read_bytes() == b"abce"


def test_probes_do_not_count_citation_numbers():
    assert not fact_hit("共 128 个头 [8]", FACTS[0][-1])
    assert fact_hit("共 8 个头 [1]", FACTS[0][-1])
    assert not fact_hit("400 亿对", FACTS[3][-1])
    assert fact_hit("4 亿对", FACTS[3][-1])
