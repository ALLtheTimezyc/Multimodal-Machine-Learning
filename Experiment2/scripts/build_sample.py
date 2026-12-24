"""Reproducible sample import. Metadata classification does not move any PDF."""

from pathlib import Path
import argparse
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.library import DEFAULT_ROOT, Library, TOPICS


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--profile", choices=["lite", "pro"], default="lite")
    cli.add_argument(
        "--tag",
        action="store_true",
        help="Fill empty topic metadata with encoder predictions",
    )
    cli.add_argument("--only", choices=["paper", "image", "all"], default="all")
    args = cli.parse_args()
    lib = Library(args.profile, args.root)
    for kind in ["paper", "image"]:
        if args.only not in (kind, "all"):
            continue
        t = perf_counter()
        result = lib.index(
            lib.root / (kind + "s"),
            kind,
            progress=lambda n, m, s: print(f"{n:3}/{m} {s}", flush=True),
        )
        keys = result.pop("ids")
        print(kind, result, round(perf_counter() - t, 2), "s", flush=True)
        if kind == "paper" and args.tag and keys:
            empty = {i["id"] for i in lib.items() if i["id"] in keys and not i["topic"]}
            if empty:
                for row in lib.classify(list(empty), TOPICS):
                    lib.update(row["id"], {"topic": row["topic"]})
        if result["errors"]:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
