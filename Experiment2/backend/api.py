"""Local HTTP interface for the same Library used by the CLI."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .documents import IMAGE_EXT, PAPER_EXT, TOPICS, digest, read_document, thumbnail
from .enc_weights import PROFILES
from .library import BASE, Library
from .research import answer, bibtex, summarize

Kind = Literal["all", "paper", "image"]


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=1600)
    kind: Kind = "all"
    limit: int = Field(default=12, ge=1, le=200)


class Import(BaseModel):
    path: str = Field(min_length=1)
    kind: Kind = "all"


class Changes(BaseModel):
    topic: str | None = None
    favorite: bool | None = None
    notes: str | None = Field(None, max_length=100000)
    collections: list[str] | None = None
    tags: list[str] | None = None


class Topics(BaseModel):
    ids: list[str] = []
    topics: list[str] = Field(min_length=1, max_length=60)


class Move(BaseModel):
    id: str
    topic: str


class Moves(BaseModel):
    rows: list[Move]


class Turn(BaseModel):
    query: str
    answer: str


class Chat(BaseModel):
    query: str = Field(min_length=1, max_length=5000)
    ids: list[str] = []
    history: list[Turn] = []


def safe_message(exc):
    if isinstance(
        exc, (ValueError, FileNotFoundError, FileExistsError, KeyError, RuntimeError)
    ):
        return re.sub(r"(?i)(https?://)[^\s/@]+@", r"\1***@", str(exc))[:500]
    return "处理失败，请检查文件格式、运行环境和服务日志。"


def save_upload(upload, dest, mb):
    with dest.open("xb") as fp:
        while data := upload.file.read(1024 * 1024):
            if fp.tell() + len(data) > mb * 1024 * 1024:
                raise ValueError(f"文件超过 {mb} MiB")
            fp.write(data)


def create_app(lib: Library):
    app = FastAPI(title="Lumen", docs_url=None, redoc_url=None)
    roots = [lib.root] + [
        Path(p).expanduser().resolve()
        for p in os.getenv("LUMEN_IMPORT_ROOTS", "").split(os.pathsep)
        if p
    ]
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def same_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "仅接受本地同源请求"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    async def known_error(request, exc):
        return JSONResponse(
            {"detail": safe_message(exc)},
            status_code=404 if isinstance(exc, (KeyError, FileNotFoundError)) else 400,
        )

    for error in (
        KeyError,
        ValueError,
        FileNotFoundError,
        FileExistsError,
        RuntimeError,
        OSError,
    ):
        app.add_exception_handler(error, known_error)

    def permit(path):
        path = Path(path).expanduser().resolve()
        if not any(path.is_relative_to(p) for p in roots):
            raise HTTPException(
                403, "路径超出 Web 工作区，可使用上传或设置 LUMEN_IMPORT_ROOTS"
            )
        return path

    def file_item(key):
        item = lib.get(key)
        p = Path(item["path"])
        if p.is_symlink() or not p.is_file():
            raise FileNotFoundError("文件已移动或缺失，请重新导入")
        return item

    @app.get("/api/state")
    def state():
        items = lib.items()
        models = PROFILES[lib.profile]
        return dict(
            items=items,
            root=str(lib.root),
            profile=lib.profile,
            device=lib.enc.device,
            topics=TOPICS,
            collections=sorted({c for i in items for c in i["collections"]}),
            undo=lib.can_undo,
            llm=lib.gen.available,
            vision=lib.gen.vision,
            ai_classify=lib.gen.available
            and os.getenv("LUMEN_AI_CLASSIFY", "1") == "1",
            models={
                "text": models["text"][0],
                "image": " + ".join(models["image"]),
                "llm": lib.gen.name,
                "text_backend": lib.gen.backend,
                "vlm": lib.gen.vision_name,
                "reranker": models["reranker"][0]
                if models["reranker"] and os.getenv("LUMEN_RERANK", "1") != "0"
                else None,
            },
        )

    @app.get("/api/file/{key}")
    def file(key: str):
        item = file_item(key)
        return FileResponse(
            item["path"], filename=item["name"], content_disposition_type="inline"
        )

    @app.get("/api/thumb/{key}")
    def thumb(key: str):
        return FileResponse(
            thumbnail(file_item(key), lib.root / "thumbnails" / (key + ".jpg")),
            media_type="image/jpeg",
        )

    @app.post("/api/search")
    def search(s: Search):
        return {"results": lib.search(s.query, s.kind, s.limit)}

    @app.post("/api/similar")
    def similar(file: UploadFile):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "query.jpg"
            save_upload(file, path, 40)
            read_document(path)
            return {"results": lib.search("", "image", 24, image=path)}

    @app.post("/api/import")
    def import_files(src: Import):
        path = Path(src.path).expanduser()
        return lib.index(
            permit(path if path.is_absolute() else lib.root / path), src.kind
        )

    @app.post("/api/upload")
    def upload(files: list[UploadFile]):
        errors, paths = [], []
        incoming = set()
        duplicates = 0
        with tempfile.TemporaryDirectory(dir=lib.root) as folder:
            for n, f in enumerate(files):
                name = Path((f.filename or "upload").replace("\\", "/")).name
                ext = Path(name).suffix.lower()
                if ext not in PAPER_EXT | IMAGE_EXT:
                    errors.append(name + " · 格式不支持")
                    continue
                path = Path(folder) / (str(n) + ext)
                try:
                    save_upload(f, path, 512 if ext == ".pdf" else 40)
                    read_document(path)
                    key = digest(path)
                    if key in incoming:
                        duplicates += 1
                        continue
                    incoming.add(key)
                    try:
                        old = lib.get(key)
                    except KeyError:
                        old = None
                    if old and Path(old["path"]).is_file():
                        paths.append(Path(old["path"]))
                        continue
                    destdir = permit(
                        lib.root / ("papers" if ext == ".pdf" else "images")
                    )
                    destdir.mkdir(exist_ok=True)
                    dest = destdir / name
                    with lib.writer:
                        counter = 1
                        while dest.exists() or dest.is_symlink():
                            counter += 1
                            dest = destdir / (Path(name).stem + f" ({counter})" + ext)
                        os.link(path, dest)
                    paths.append(dest)
                except Exception as exc:
                    errors.append(name + " · " + safe_message(exc))
        report = lib.index(paths)
        report["skipped"] += duplicates
        report["errors"].extend(errors)
        return report

    @app.patch("/api/items/{key}")
    def patch(key: str, changes: Changes):
        return lib.update(key, changes.model_dump(exclude_none=True))

    @app.post("/api/organize/preview")
    def preview(settings: Topics):
        return dict(rows=lib.classify(settings.ids or None, settings.topics))

    @app.post("/api/organize/apply")
    def move(data: Moves):
        return dict(
            moved=lib.move([r.model_dump() for r in data.rows], allowed_roots=roots)
        )

    @app.post("/api/organize/undo")
    def undo():
        return dict(moved=lib.move(undo=True, allowed_roots=roots))

    @app.post("/api/summary/{key}")
    def summary(key: str):
        return summarize(lib, key)

    @app.get("/api/bib/{key}")
    def bib(key: str):
        return Response(
            bibtex(lib.get(key)),
            media_type="application/x-bibtex",
            headers={
                "Content-Disposition": f'attachment; filename="lumen-{key[:10]}.bib"'
            },
        )

    @app.post("/api/chat")
    def chat(data: Chat):
        def stream():
            try:
                for event in answer(
                    lib, data.query, data.ids, [h.model_dump() for h in data.history]
                ):
                    yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
                yield 'data: {"done":true}\n\n'
            except Exception as exc:
                yield (
                    "data: "
                    + json.dumps({"error": safe_message(exc)}, ensure_ascii=False)
                    + "\n\n"
                )

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
        )

    @app.get("/api/graph")
    def graph():
        return lib.graph()

    dist = BASE / "frontend" / "dist"
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app
