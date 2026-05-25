#!/usr/bin/env python3
"""Check whether the distribution folder is ready for a Stage 0 run."""
from __future__ import annotations

import json
import os
import py_compile
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


REQUIRED_TOOLS = [
    "idea_factory.py",
    "validate_idea_run.py",
    "literature_survey.py",
    "paper_structure.py",
    "idea_combiner.py",
    "ensure_utf8_bom.py",
]


def ok(message: str) -> None:
    print(f"[OK] {message}")


def warn(message: str) -> None:
    print(f"[WARN] {message}")


def fail(message: str) -> None:
    print(f"[FAIL] {message}")


def main() -> int:
    failures = 0

    if sys.version_info >= (3, 10):
        ok(f"Python {sys.version.split()[0]}")
    else:
        fail(f"Python 3.10+ recommended, found {sys.version.split()[0]}")
        failures += 1

    for name in REQUIRED_TOOLS:
        path = ROOT / "tools" / name
        if path.exists():
            ok(f"tool present: tools/{name}")
            try:
                py_compile.compile(str(path), doraise=True)
            except py_compile.PyCompileError as exc:
                fail(f"syntax error in tools/{name}: {exc.msg}")
                failures += 1
        else:
            fail(f"missing tool: tools/{name}")
            failures += 1

    for folder in ["templates", "prompts", "schemas", "data"]:
        if (ROOT / folder).is_dir():
            ok(f"folder present: {folder}/")
        else:
            fail(f"missing folder: {folder}/")
            failures += 1

    for pattern in ["templates/*.json", "schemas/*.json"]:
        for path in ROOT.glob(pattern):
            try:
                json.loads(path.read_text(encoding="utf-8-sig"))
                ok(f"valid JSON: {path.relative_to(ROOT)}")
            except json.JSONDecodeError as exc:
                fail(f"invalid JSON: {path.relative_to(ROOT)}: {exc}")
                failures += 1

    if os.environ.get("SEMANTIC_SCHOLAR_API_KEY"):
        ok("SEMANTIC_SCHOLAR_API_KEY is set")
    else:
        warn("SEMANTIC_SCHOLAR_API_KEY is not set")

    if os.environ.get("CONTACT_EMAIL"):
        ok("CONTACT_EMAIL is set")
    else:
        warn("CONTACT_EMAIL is not set")

    scimago = ROOT / "data" / "scimago.csv"
    if scimago.exists():
        ok("SCImago CSV present: data/scimago.csv")
    else:
        warn("SCImago CSV not found: put it at data/scimago.csv")

    context_candidates = sorted(ROOT.glob("*context*.md")) + sorted(ROOT.glob("*research*.md"))
    context_candidates = [p for p in context_candidates if p.is_file()]
    if context_candidates:
        ok("context-like Markdown found: " + ", ".join(p.name for p in context_candidates[:5]))
    else:
        warn("no context Markdown found; copy templates/current_research_context.template.md first")

    if failures:
        print(f"\nSetup check finished with {failures} failure(s).")
        return 1
    print("\nSetup check finished. Warnings may still need attention before a literature survey.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
