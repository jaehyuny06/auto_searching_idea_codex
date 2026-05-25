#!/usr/bin/env python3
"""Rewrite text files as UTF-8 with BOM for Windows-friendly Korean Markdown."""
from __future__ import annotations

import argparse
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent if SCRIPT_DIR.name == "tools" else SCRIPT_DIR


def resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", help="Text files to rewrite as UTF-8 with BOM.")
    args = parser.parse_args()
    for raw in args.files:
        path = resolve_path(raw)
        if not path.exists():
            raise SystemExit(f"file not found: {path}")
        resolved = path.resolve()
        try:
            resolved.relative_to(ROOT)
        except ValueError as exc:
            raise SystemExit(f"refusing to rewrite outside research_idea_tool: {path}") from exc
        text = path.read_text(encoding="utf-8-sig")
        path.write_text(text, encoding="utf-8-sig", newline="\n")
        print(f"rewrote UTF-8 BOM: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
