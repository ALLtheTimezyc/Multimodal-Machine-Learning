"""Lumen CLI. Run python main.py --help for the assessment commands."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")


def cli():
    parser = argparse.ArgumentParser(description="Lumen · 文献与图像研究空间")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, subcommand=False):
        p.add_argument(
            "--root",
            type=Path,
            default=argparse.SUPPRESS
            if subcommand
            else Path(os.environ.get("LUMEN_DATA", BASE / "data")),
            help="工作区数据目录",
        )
        p.add_argument(
            "--profile",
            choices=["lite", "pro"],
            default=argparse.SUPPRESS
            if subcommand
            else os.getenv("LUMEN_PROFILE", "lite"),
        )
        p.add_argument(
            "--json",
            action="store_true",
            default=argparse.SUPPRESS if subcommand else False,
            help="JSON 输出",
        )

    common(parser)

    def add(name, desc):
        c = sub.add_parser(name, help=desc, description=desc)
        common(c, True)
        return c

    for name, desc in (
        ("index_papers", "导入 PDF 文件夹"),
        ("index_images", "导入图片文件夹"),
    ):
        p = add(name, desc)
        p.add_argument("path", type=Path)
        p.add_argument("--rebuild", action="store_true", help="重新计算特征")
    for name, desc in (
        ("add_paper", "导入单篇论文并移动到主题文件夹"),
        ("organize_papers", "递归扫描 PDF 并移动到主题文件夹"),
    ):
        p = add(name, desc)
        p.add_argument("path", type=Path)
        p.add_argument("--topics", required=True, help="逗号分隔的自定义主题")
        p.add_argument(
            "--dry-run", action="store_true", help="进行索引和预览，不移动文件"
        )
        p.add_argument("--dest", type=Path, help="自定义归档根目录，默认在原处分类")
    for name, desc in (
        ("search_paper", "按内容搜索论文与页码"),
        ("search_image", "以文搜图"),
        ("similar", "以图搜图"),
    ):
        p = add(name, desc)
        p.add_argument("query")
        p.add_argument("-k", "--top-k", "--limit", dest="limit", type=int, default=5)
        p.add_argument("--files-only", action="store_true", help="仅输出文件路径")
        if name == "search_paper":
            p.add_argument(
                "--strategy",
                choices=["hybrid", "rrf", "dense", "bm25"],
                default="hybrid",
            )
    add("undo", "撤销最近一次文件整理")
    add("stats", "查看资源和索引数量")
    add("doctor", "检查环境、硬件和模型缓存")
    p = add("setup", "预下载离线检索所需模型")
    p.add_argument("--only", choices=["text", "image", "reranker"])
    p = add("serve", "启动浏览器界面")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--host", choices=["127.0.0.1", "0.0.0.0"], default="127.0.0.1")
    p = add("ask", "基于论文回答问题或提取原文")
    p.add_argument("query")
    p.add_argument("--ids", nargs="*")
    p = add("download_data", "下载参考数据")
    p.add_argument("--only", choices=["images", "papers", "all"], default="all")
    p.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    p = add("benchmark", "评估检索与分类效果")
    p.add_argument(
        "--only", choices=["images", "papers", "classify", "all"], default="all"
    )
    p.add_argument(
        "--strategy", default="all", choices=["all", "bm25", "dense", "hybrid", "rrf"]
    )
    p.add_argument("--out", type=Path)
    return parser


def run(args):
    op = args.command
    if op == "download_data":
        from scripts.download_data import main

        return main(
            [
                "--root",
                str(args.root),
                "--workers",
                str(args.workers),
                "--only",
                args.only,
            ]
        )
    if op == "benchmark":
        from scripts.benchmark import main

        return main(
            [
                "--profile",
                args.profile,
                "--root",
                str(args.root),
                "--only",
                args.only,
                "--strategy",
                args.strategy,
            ]
            + (["--out", str(args.out)] if args.out else [])
        )
    from backend.library import Library
    from backend.documents import validate_topic

    lib = Library(args.profile, args.root)

    def emit(data):
        print(json.dumps(data, ensure_ascii=False, indent=2))

    if op == "doctor":
        from backend.enc_weights import PROFILES, _FILES, _cached, model_dir
        import platform, torch, transformers

        repos = [r for group in PROFILES[args.profile].values() for r in group]
        emit(
            dict(
                python=platform.python_version(),
                torch=torch.__version__,
                transformers=transformers.__version__,
                profile=lib.profile,
                device=lib.enc.device,
                root=str(lib.root),
                generator=lib.gen.name,
                frontend=(BASE / "frontend/dist/index.html").exists(),
                models={
                    repo: dict(
                        path=str(model_dir(repo)),
                        missing=[f for f in _FILES[repo] if not _cached(repo, f)],
                    )
                    for repo in repos
                },
            )
        )
    elif op == "stats":
        with lib.connection() as db:
            indexed = dict(
                db.execute(
                    "SELECT profile,count(distinct id) FROM vectors GROUP BY profile"
                )
            )
            counts = dict(db.execute("SELECT kind,count(*) FROM docs GROUP BY kind"))
        emit({"resources": counts, "indexed": indexed, "can_undo": lib.can_undo})
    elif op == "setup":
        lib.enc.setup([args.only] if args.only else None)
        emit({"profile": lib.profile, "status": "检索模型已就绪"})
    elif op == "serve":
        import uvicorn
        from backend.api import create_app

        if not (BASE / "frontend/dist/index.html").exists():
            raise RuntimeError(
                "缺少前端构建产物，请在 frontend 运行 npm ci 和 npm run build"
            )
        uvicorn.run(create_app(lib), host=args.host, port=args.port)
    elif op in ("index_papers", "index_images", "add_paper", "organize_papers"):
        organize = op in ("add_paper", "organize_papers")
        if organize:
            labels = [
                validate_topic(t.strip())
                for t in args.topics.replace("，", ",").split(",")
                if t.strip()
            ]
            if not labels:
                raise ValueError("请提供至少一个主题")
            if op == "add_paper" and (
                not args.path.is_file() or args.path.suffix.lower() != ".pdf"
            ):
                raise ValueError("add_paper 需要指定现有 PDF 文件")
            if op == "organize_papers" and not args.path.is_dir():
                raise ValueError("organize_papers 需要指定目录")
        report = lib.index(
            args.path,
            "image" if op == "index_images" else "paper",
            rebuild=getattr(args, "rebuild", False),
            progress=None
            if args.json
            else lambda n, m, s: print(f"[{n}/{m}] {s}", file=sys.stderr),
        )
        ids = report.pop("ids")
        if organize:
            rows = lib.classify(ids, labels) if ids else []
            report["preview"] = [
                {
                    "file": lib.get(r["id"])["name"],
                    **{k: v for k, v in r.items() if k != "id"},
                }
                for r in rows
            ]
            base = args.dest or (
                args.path.resolve().parent if op == "add_paper" else args.path.resolve()
            )
            report["moved"] = 0 if args.dry_run else lib.move(rows, directory=base)
        emit(report)
        return 1 if report["errors"] else 0
    elif op == "undo":
        emit({"restored": lib.move(undo=True)})
    elif op == "ask":
        from backend.research import answer

        sources = []
        output = []
        for event in answer(lib, args.query, args.ids):
            sources = event.get("sources", sources)
            text = event.get("delta", "")
            output.append(text)
            if not args.json:
                print(text, end="", flush=True)
        if args.json:
            emit(dict(answer="".join(output), sources=sources))
        else:
            print()
            for i, s in enumerate(sources, 1):
                print(f"[{i}] {s['path']} · p.{s['page']}")
    else:
        if args.limit < 1:
            raise ValueError("返回数量应大于 0")
        hits = lib.search(
            args.query,
            "paper" if op == "search_paper" else "image",
            args.limit,
            strategy=getattr(args, "strategy", "hybrid"),
            image=args.query if op == "similar" else None,
        )
        if args.json:
            emit([s["path"] for s in hits] if args.files_only else hits)
        elif args.files_only:
            for row in hits:
                print(row["path"])
        else:
            if not hits:
                print("没有匹配的文件，请确认已建立索引。")
            for i, r in enumerate(hits, 1):
                print(
                    f"{i}. {r['title']}"
                    + (f" · 第 {r['page']} 页" if r["page"] else "")
                )
                print("   " + r["path"])
                if r["snippet"]:
                    print("   " + r["snippet"][:420])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run(cli().parse_args()))
    except (ValueError, RuntimeError, OSError, KeyError, ImportError) as exc:
        print(f"Lumen · {exc}", file=sys.stderr)
        sys.exit(1)
