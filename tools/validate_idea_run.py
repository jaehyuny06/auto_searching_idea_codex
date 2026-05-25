#!/usr/bin/env python3
"""Validate a Stage 0 research idea run."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REQUIRED = [
    "run_manifest.json",
    "trace.jsonl",
    "research_context_digest.md",
    "idea_axes.jsonl",
    "gap_map.md",
    "idea_candidates.jsonl",
    "hypothesis_candidates.md",
]
FORBIDDEN_CANDIDATE_TERMS = [
    r"\bclaim-ready\b",
    r"\bconfirmed\b",
    r"\bproven\b",
    r"\bsignificant\b",
]


def validate_jsonl(path: Path, required_keys: list[str]) -> list[str]:
    errors: list[str] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name} line {idx} invalid JSON: {exc}")
            continue
        for key in required_keys:
            if key not in obj:
                errors.append(f"{path.name} line {idx} missing key {key}")
    return errors


def validate(run_dir: Path) -> tuple[bool, list[str]]:
    errors: list[str] = []
    run_dir = run_dir.resolve()
    try:
        run_dir.relative_to(ROOT)
    except ValueError:
        errors.append(f"run_dir outside research_idea_automation: {run_dir}")
    for artifact in REQUIRED:
        path = run_dir / artifact
        if not path.exists():
            errors.append(f"missing required artifact: {artifact}")
        elif path.stat().st_size == 0:
            errors.append(f"empty required artifact: {artifact}")
    if (run_dir / "idea_axes.jsonl").exists():
        errors.extend(validate_jsonl(run_dir / "idea_axes.jsonl", ["axis_id", "axis_type", "evidence_from_context"]))
    if (run_dir / "idea_candidates.jsonl").exists():
        errors.extend(validate_jsonl(run_dir / "idea_candidates.jsonl", ["candidate_id", "idea_type", "draft_claim", "next_formal_step"]))
    manifest_path = run_dir / "run_manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("formal_novelty_verdict") not in (False, None):
                errors.append("manifest must not contain a formal novelty verdict")
            if manifest.get("main_pipeline_writes_allowed") not in (False, None):
                errors.append("main pipeline writes must not be allowed")
        except json.JSONDecodeError as exc:
            errors.append(f"invalid run_manifest.json: {exc}")
    candidate_text_path = run_dir / "hypothesis_candidates.md"
    if candidate_text_path.exists():
        text = candidate_text_path.read_text(encoding="utf-8").lower()
        for pattern in FORBIDDEN_CANDIDATE_TERMS:
            if re.search(pattern, text):
                errors.append(f"hypothesis_candidates.md contains forbidden term matching {pattern}")
    survey_dir = run_dir / "survey_config_suggestions"
    if not survey_dir.exists():
        errors.append("missing survey_config_suggestions directory")
    elif not list(survey_dir.glob("*.json")):
        errors.append("survey_config_suggestions contains no JSON configs")
    return not errors, errors


def write_report(run_dir: Path, ok: bool, errors: list[str]) -> None:
    lines = ["# Idea Run Validation Report", "", f"pass: {str(ok).lower()}", ""]
    if errors:
        lines.extend(["## Errors", ""])
        lines.extend(f"- {error}" for error in errors)
    else:
        lines.extend(
            [
                "## Checks",
                "",
                "- required artifacts present",
                "- run path isolated under research_idea_automation",
                "- JSONL artifacts parse",
                "- candidates avoid forbidden claim-ready language",
                "- survey config suggestions exist",
            ]
        )
    (run_dir / "validation_report.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    ok, errors = validate(args.run_dir)
    write_report(args.run_dir, ok, errors)
    if ok:
        print(f"validation passed: {args.run_dir}")
        return 0
    print(f"validation failed: {args.run_dir}")
    for error in errors:
        print(f"- {error}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

