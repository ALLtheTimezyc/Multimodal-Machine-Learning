"""HTTP contract tests against a real temporary catalog. No external service required."""

from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend.api import create_app
from backend.documents import digest
from backend.library import Library
from test_library import FixtureEncoder, paper


@pytest.fixture
def app(tmp_path, monkeypatch):
    docs = tmp_path / "allowed"
    docs.mkdir()
    monkeypatch.setenv("LUMEN_IMPORT_ROOTS", str(docs))
    enc = FixtureEncoder()
    enc.device = "cpu"
    lib = Library(root=tmp_path / "catalog", encoder=enc)
    with TestClient(create_app(lib)) as client:
        yield client, lib, docs


def png(color):
    out = BytesIO()
    Image.new("RGB", (60, 32), color).save(out, "PNG")
    return out.getvalue()


def events(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return [
        json.loads(s[5:]) for s in response.text.splitlines() if s.startswith("data:")
    ]


def test_upload_search_patch_and_reopen_files(app):
    client, lib, docs = app
    source = paper(
        docs / "sample.pdf", "Background material", "Visual recognition results"
    )
    raw = source.read_bytes()
    response = client.post(
        "/api/upload",
        files=[
            ("files", ("../report.pdf", raw, "application/pdf")),
            ("files", ("same-bytes.pdf", raw, "application/pdf")),
            ("files", (r"C:\Users\me\red.png", png("red"), "image/png")),
            ("files", ("blue.png", png("blue"), "image/png")),
        ],
    )
    assert response.status_code == 200
    assert response.json()["indexed"] == 3 and response.json()["errors"] == []
    assert response.json()["skipped"] == 1
    assert not (lib.root / "papers" / "same-bytes.pdf").exists()
    pdf = lib.get(digest(source))
    assert Path(pdf["path"]) == lib.root / "papers" / "report.pdf"
    assert (lib.root / "images" / "red.png").read_bytes() == png("red")
    again = client.post("/api/upload", files={"files": ("copy.pdf", raw)}).json()
    assert again["indexed"] == 0 and again["skipped"] == 1
    assert not (lib.root / "papers" / "copy.pdf").exists()

    # A different PDF with an identical filename must not overwrite the first one.
    another = paper(docs / "other.pdf", "Language translation results")
    add = client.post(
        "/api/upload", files={"files": ("report.pdf", another.read_bytes())}
    )
    assert add.json()["indexed"] == 1
    assert Path(lib.get(digest(another))["path"]) != Path(pdf["path"])
    response = client.get(f"/api/file/{pdf['id']}")
    assert (
        response.content == raw
        and response.headers["content-type"] == "application/pdf"
    )
    assert response.headers["content-disposition"].startswith("inline")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/api/file/not-in-index").status_code == 404

    hits = client.post(
        "/api/search", json={"kind": "paper", "query": "图像", "limit": 1}
    ).json()["results"]
    assert len(hits) == 1 and hits[0]["id"] == pdf["id"] and hits[0]["page"] == 2
    red = client.post("/api/search", json={"kind": "image", "query": "红色"}).json()[
        "results"
    ][0]
    assert red["name"] == "red.png"
    for key in (pdf["id"], red["id"]):
        thumb = client.get(f"/api/thumb/{key}")
        assert thumb.headers["content-type"] == "image/jpeg"
        with Image.open(BytesIO(thumb.content)) as img:
            img.verify()
    edit = {
        "favorite": True,
        "collections": ["期末阅读"],
        "notes": "重点",
        "tags": ["Review"],
    }
    saved = client.patch(
        f"/api/items/{pdf['id']}", json={**edit, "path": "untrusted"}
    ).json()
    assert all(saved[k] == v for k, v in edit.items())
    assert saved["path"] == pdf["path"]
    state = client.get("/api/state").json()
    assert state["collections"] == ["期末阅读"] and len(state["items"]) == 4
    assert state["profile"] == "lite" and state["llm"] is False
    graph = client.get("/api/graph").json()
    assert len(graph["nodes"]) == 2 and len(graph["links"]) == 1


def test_invalid_upload_is_isolated_and_similar_validates_content(app):
    client, lib, docs = app
    pdf = paper(docs / "bad.png.pdf", "This is a paper, not an image").read_bytes()
    result = client.post(
        "/api/upload",
        files=[
            ("files", ("bad.pdf", b"not PDF")),
            ("files", ("wrong.png", pdf)),
            ("files", ("drag.txt", b"ignored")),
            ("files", ("ok.png", png("red"))),
        ],
    ).json()
    assert len(result["errors"]) == 3 and result["indexed"] == 1
    assert [p.name for p in (lib.root / "images").iterdir()] == ["ok.png"]
    assert not (lib.root / "papers" / "bad.pdf").exists()
    for payload in (pdf, b"", b"not an image"):
        result = client.post(
            "/api/similar", files={"file": ("bad.jpg", payload, "image/jpeg")}
        )
        assert result.status_code == 400 and result.json()["detail"]
    result = client.post(
        "/api/similar", files={"file": ("good.png", png("red"), "image/png")}
    )
    assert result.json()["results"][0]["name"] == "ok.png"
    assert len(lib.items()) == 1


def test_import_scope_and_atomic_rollback(app, tmp_path):
    client, lib, docs = app
    allowed = paper(docs / "first.pdf", "Visual features for recognition")
    outside = paper(tmp_path / "outside.pdf", "Language translation benchmarks")
    assert client.post("/api/import", json={"path": str(outside)}).status_code == 403
    assert (
        client.post("/api/import", json={"path": "../outside.pdf"}).status_code == 403
    )
    assert client.post("/api/import", json={"path": "missing.pdf"}).status_code == 404
    assert client.post("/api/import", json={"path": str(docs)}).json()["indexed"] == 1
    assert lib.classify([], ["CV"]) == []
    # A file indexed by a separate CLI process may not be moved through the Web UI.
    lib.index(outside)
    rows = [
        {"id": digest(allowed), "topic": "CV"},
        {"id": digest(outside), "topic": "NLP"},
    ]
    move = client.post("/api/organize/apply", json={"rows": rows})
    assert move.status_code in (400, 403)
    assert digest(allowed) == rows[0]["id"] and digest(outside) == rows[1]["id"]
    assert not (docs / "CV" / allowed.name).exists()
    assert lib.get(rows[0]["id"])["path"] == str(allowed)
    assert not lib.can_undo


def test_import_disallows_out_of_scope_symlink(app, tmp_path):
    client, _, docs = app
    target = paper(tmp_path / "unlisted.pdf", "A paper outside the allowed directory")
    alias = docs / "alias.pdf"
    try:
        alias.symlink_to(target)
    except OSError:
        pytest.skip("file links unavailable")
    assert client.post("/api/import", json={"path": str(alias)}).status_code == 403
    assert client.post("/api/import", json={"path": str(docs)}).json()["indexed"] == 0


def test_preview_selection_apply_and_safe_undo(app):
    client, lib, docs = app
    a = paper(docs / "a.pdf", "Abstract: Vision tasks")
    b = paper(docs / "b.pdf", "Abstract: Language tasks")
    a_id, b_id = digest(a), digest(b)
    lib.index(docs)
    body = {"topics": ["CV", "NLP"]}
    rows = client.post("/api/organize/preview", json=body).json()["rows"]
    assert {row["id"]: row["topic"] for row in rows} == {a_id: "CV", b_id: "NLP"}
    chosen = client.post("/api/organize/preview", json={**body, "ids": [a_id]}).json()[
        "rows"
    ]
    assert [row["id"] for row in chosen] == [a_id]
    assert a.exists() and b.exists() and not lib.can_undo
    for invalid in (chosen + chosen, [{"id": a_id, "topic": "../escape"}]):
        assert (
            client.post("/api/organize/apply", json={"rows": invalid}).status_code
            == 400
        )
    # Override a suggested topic, just as the editable preview does.
    chosen[0]["topic"] = "Review"
    assert client.post("/api/organize/apply", json={"rows": chosen}).json() == {
        "moved": 1
    }
    moved = docs / "Review" / "a.pdf"
    assert digest(moved) == a_id and b.exists()
    assert client.get("/api/state").json()["undo"]
    a.write_bytes(b"new occupant")
    assert client.post("/api/organize/undo").status_code == 400
    assert a.read_bytes() == b"new occupant" and digest(moved) == a_id
    a.rename(docs / "keep")
    assert client.post("/api/organize/undo").json() == {"moved": 1}
    assert digest(a) == a_id and not lib.can_undo


def test_streamed_citations_summary_bib_and_vision_gate(app):
    client, lib, docs = app
    a = paper(docs / "1706.03762.pdf", "Abstract: Visual features in images")
    b = paper(docs / "other.pdf", "Abstract: Language translation tasks")
    pic = docs / "picture.png"
    pic.write_bytes(png("red"))
    lib.index(docs)
    ids = [digest(a), digest(b)]
    data = {"query": "比较两个研究的主题", "ids": ids}
    chunks = events(client.post("/api/chat", json=data))
    assert {s["id"] for s in chunks[0]["sources"]} == set(ids)
    assert chunks[-1] == {"done": True}
    text = "".join(c.get("delta", "") for c in chunks)
    assert "Visual features" in text and "Language translation" in text
    assert "Visual features" in client.post(f"/api/summary/{ids[0]}").json()["summary"]
    bib = client.get(f"/api/bib/{ids[0]}")
    assert (
        bib.status_code == 200 and "1706.03762" in bib.text and "A. Example" in bib.text
    )
    vision = events(
        client.post("/api/chat", json={"query": "描述图片", "ids": [digest(pic)]})
    )
    assert "error" in vision[0]
    assert client.post(f"/api/summary/{digest(pic)}").status_code == 400

    # A token boundary may split a citation. Unknown source numbers are discarded.
    lib.gen = SimpleNamespace(
        available=True,
        vision=False,
        stream=lambda *a, **kw: iter(["见[", "1", "]和[9", "9]"]),
    )
    generated = events(client.post("/api/chat", json=data))
    assert "".join(c.get("delta", "") for c in generated) == "见[1]和"


def test_input_and_browser_boundaries(app):
    client, _, _ = app
    assert (
        client.get("/api/state", headers={"host": "foreign.example"}).status_code == 400
    )
    assert (
        client.post(
            "/api/organize/undo", headers={"origin": "https://foreign.example"}
        ).status_code
        == 403
    )
    assert (
        client.get("/api/state", headers={"origin": "http://testserver"}).status_code
        == 200
    )
    for body in (
        {"query": ""},
        {"query": "x", "limit": 0},
        {"query": "x", "kind": "other"},
    ):
        assert client.post("/api/search", json=body).status_code == 422
    assert client.post("/api/search", json={"query": "   "}).status_code == 400
    assert client.post("/api/organize/preview", json={"topics": []}).status_code == 422
