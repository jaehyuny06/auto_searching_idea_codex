#!/usr/bin/env python3
"""Structure surveyed papers into idea-generation fields.

This is a Stage 0 screening tool. It extracts weak, auditable signals from
titles and abstracts so a human can build a better literature matrix. It does
not certify novelty or make claims about a paper.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
PROTOCOL_VERSION = "stage0-paper-structure-v0.1"


@dataclass
class PaperStructure:
    paper_id: str
    doi: str
    title: str
    year: int | None
    journal: str
    q1_status: str
    sjr: str
    citation_count: int | None
    source_query: str
    core_question: str
    system_model: str
    mechanism: str
    baseline_comparator: str
    controls_confounds: str
    metrics_outcomes: str
    parameter_regime: str
    assumptions: str
    limitations_future_work: str
    reusable_fragments: str
    relevance_score: float
    screening_decision: str
    exclusion_reason: str
    evidence_sentences: str
    url: str
    open_access_pdf: str


@dataclass
class IdeaFragment:
    fragment_id: str
    paper_id: str
    doi: str
    title: str
    fragment_type: str
    fragment_text: str
    transfer_operator: str
    source_sentence: str
    novelty_caution: str = "This fragment is only a Stage 0 transfer cue and requires formal G1 novelty before use."


@dataclass
class GapEvidence:
    evidence_id: str
    paper_id: str
    doi: str
    title: str
    gap_type: str
    reason: str
    evidence_sentence: str
    candidate_operator: str


PATTERNS = {
    "core_question": [
        r"\bwe (investigate|study|explore|consider|analyze|address|examine)\b",
        r"\bthis (paper|work|study|analysis) (investigates|studies|explores|considers|examines)\b",
        r"\bwe propose\b",
    ],
    "system_model": [
        r"\bmodel\b",
        r"\bsystem\b",
        r"\bchain\b",
        r"\blattice\b",
        r"\bqubit\b",
        r"\bspin\b",
        r"\breservoir\b",
        r"\bbath\b",
        r"\bHofstadter\b",
        r"\bquantum battery\b",
        r"\bHamiltonian\b",
        r"\bmaster equation\b",
        r"\bLindblad\b",
    ],
    "mechanism": [
        r"\bmechanism\b",
        r"\bmediated\b",
        r"\bcoupling\b",
        r"\bcoherent\b",
        r"\bdecoherence\b",
        r"\bphase transition\b",
        r"\btopolog",
        r"\bedge\b",
        r"\bscrambling\b",
        r"\bhyperfine\b",
        r"\bquantum resource\b",
        r"\binteraction\b",
    ],
    "baseline_comparator": [
        r"\bbaseline\b",
        r"\bcomparison\b",
        r"\bcompare",
        r"\bcompared\b",
        r"\bclassical\b",
        r"\bincoherent\b",
        r"\bpassive state\b",
        r"\bground state\b",
        r"\breference\b",
    ],
    "controls_confounds": [
        r"\bcontrol\b",
        r"\bconfound\b",
        r"\btemperature\b",
        r"\bnoise\b",
        r"\bdisorder\b",
        r"\bdephasing\b",
        r"\bloss\b",
        r"\bdetuning\b",
        r"\bdistance\b",
        r"\bsize\b",
        r"\bparameter\b",
        r"\bfinite\b",
    ],
    "metrics_outcomes": [
        r"\bergotropy\b",
        r"\bpower\b",
        r"\benergy\b",
        r"\bcharging time\b",
        r"\befficiency\b",
        r"\bstored energy\b",
        r"\bextractable work\b",
        r"\bcapacity\b",
        r"\bperformance\b",
        r"\bPmax\b",
        r"\bP_max\b",
    ],
    "parameter_regime": [
        r"\bregime\b",
        r"\bweak\b",
        r"\bstrong\b",
        r"\bfinite\b",
        r"\bthermodynamic limit\b",
        r"\bshort-time\b",
        r"\blong-time\b",
        r"\btemperature\b",
        r"\bcoupling strength\b",
        r"\bduration\b",
    ],
    "assumptions": [
        r"\bassume\b",
        r"\bprovided\b",
        r"\bunder\b",
        r"\bwhen\b",
        r"\bif\b",
        r"\brelying on\b",
        r"\bbased on\b",
    ],
    "limitations_future_work": [
        r"\blimit",
        r"\bhowever\b",
        r"\bin contrast\b",
        r"\bchallenge\b",
        r"\bhinder\b",
        r"\bseverely\b",
        r"\bfuture\b",
        r"\bexpected to\b",
        r"\baim to extend\b",
    ],
}


FRAGMENT_OPERATORS = {
    "mechanism": "mechanism transfer",
    "baseline_comparator": "baseline upgrade",
    "controls_confounds": "control isolation",
    "metrics_outcomes": "metric transfer",
    "parameter_regime": "robustness envelope",
    "limitations_future_work": "negative-result pivot",
    "assumptions": "assumption challenge",
}


GAP_REASONS = {
    "baseline_comparator": "wrong or missing comparator",
    "controls_confounds": "possible control or confound gap",
    "metrics_outcomes": "metric or outcome gap",
    "parameter_regime": "limited setting or parameter regime",
    "limitations_future_work": "insufficient information or acknowledged limitation",
    "mechanism": "untested or ambiguous mechanism",
    "assumptions": "assumption may need direct testing",
}


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def resolve_path(raw: str | Path) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def resolve_output_dir(config: dict[str, Any]) -> Path:
    out_dir = resolve_path(config.get("output_dir", "paper_structure_automation/runs/default"))
    resolved = out_dir.resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise SystemExit(f"output_dir must stay under research_idea_tool/: {out_dir}") from exc
    return resolved


def trace(trace_path: Path, stage: str, status: str, **details: Any) -> None:
    event = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "stage": stage,
        "status": status,
        **details,
    }
    with trace_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def split_sentences(text: str) -> list[str]:
    normalized = clean(text)
    if not normalized:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", normalized)
    return [clean(part) for part in parts if len(clean(part)) > 20]


def sentence_matches(sentence: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, sentence, re.I) for pattern in patterns)


def matched_sentences(sentences: list[str], field: str, limit: int) -> list[str]:
    matches = [s for s in sentences if sentence_matches(s, PATTERNS[field])]
    return matches[:limit]


def compact_join(sentences: list[str], max_chars: int = 600) -> str:
    text = " | ".join(clean(s) for s in sentences if clean(s))
    return text[:max_chars].rstrip()


def load_papers(config: dict[str, Any]) -> list[dict[str, Any]]:
    inputs = config.get("input_papers_jsonl", [])
    if not inputs and config.get("survey_run_dir"):
        inputs = [str(resolve_path(config["survey_run_dir"]) / "survey_papers.jsonl")]
    if not inputs:
        raise SystemExit("Set input_papers_jsonl or survey_run_dir in config.")

    papers: list[dict[str, Any]] = []
    for raw in inputs:
        path = resolve_path(raw)
        if not path.exists():
            raise SystemExit(f"input papers JSONL not found: {path}")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            papers.append(json.loads(line))
    return papers


def first_core_question(title: str, sentences: list[str]) -> str:
    matches = matched_sentences(sentences, "core_question", 1)
    if matches:
        return matches[0]
    return f"Screen whether the paper's question around `{title}` has reusable mechanisms, controls, or metrics."


def infer_relevance(paper: dict[str, Any], fields: dict[str, str], config: dict[str, Any]) -> float:
    topic_terms = [t.lower() for t in config.get("topic_terms", []) if clean(t)]
    required_terms = [t.lower() for t in config.get("required_keywords", []) if clean(t)]
    haystack = " ".join(
        [
            paper.get("title", ""),
            paper.get("abstract", ""),
            fields.get("system_model", ""),
            fields.get("mechanism", ""),
            fields.get("metrics_outcomes", ""),
        ]
    ).lower()
    score = 0.0
    for term in topic_terms:
        if term in haystack:
            score += 2.0
    for term in required_terms:
        if term in haystack:
            score += 1.0
    if str(paper.get("q1_status", "")).upper() == "Q1":
        score += 1.0
    if paper.get("abstract"):
        score += 1.0
    citations = paper.get("citation_count")
    if isinstance(citations, int) and citations > 0:
        score += min(2.0, math.log10(citations + 1))
    if fields.get("baseline_comparator"):
        score += 0.75
    if fields.get("controls_confounds"):
        score += 0.75
    if fields.get("metrics_outcomes"):
        score += 0.75
    if fields.get("limitations_future_work"):
        score += 0.75
    return round(score, 2)


def screening_decision(score: float, config: dict[str, Any], paper: dict[str, Any]) -> tuple[str, str]:
    threshold = float(config.get("include_score_threshold", 5.0))
    if config.get("require_q1", False) and str(paper.get("q1_status", "")).upper() != "Q1":
        return "exclude", "Q1 required but not matched"
    if score >= threshold:
        return "include", ""
    return "review", "low automated relevance score"


def structure_paper(paper: dict[str, Any], config: dict[str, Any]) -> PaperStructure:
    abstract_sentences = split_sentences(paper.get("abstract", ""))
    title_sentences = split_sentences(paper.get("title", ""))
    sentences = abstract_sentences or title_sentences
    per_field_limit = int(config.get("sentences_per_field", 2))
    fields = {
        field: compact_join(matched_sentences(sentences, field, per_field_limit))
        for field in PATTERNS
        if field != "core_question"
    }
    fields["core_question"] = first_core_question(paper.get("title", ""), sentences)
    evidence_sentences = compact_join(
        matched_sentences(sentences, "mechanism", 1)
        + matched_sentences(sentences, "controls_confounds", 1)
        + matched_sentences(sentences, "metrics_outcomes", 1)
        + matched_sentences(sentences, "limitations_future_work", 1),
        max_chars=900,
    )
    reusable_parts = []
    for field in ["mechanism", "baseline_comparator", "controls_confounds", "metrics_outcomes", "parameter_regime"]:
        if fields.get(field):
            reusable_parts.append(f"{FRAGMENT_OPERATORS[field]}: {fields[field]}")
    relevance_score = infer_relevance(paper, fields, config)
    decision, reason = screening_decision(relevance_score, config, paper)
    return PaperStructure(
        paper_id=clean(paper.get("paper_id")),
        doi=clean(paper.get("doi")),
        title=clean(paper.get("title")),
        year=paper.get("year"),
        journal=clean(paper.get("journal") or paper.get("venue")),
        q1_status=clean(paper.get("q1_status")),
        sjr=clean(paper.get("sjr")),
        citation_count=paper.get("citation_count"),
        source_query=clean(paper.get("source_query")),
        core_question=fields["core_question"],
        system_model=fields["system_model"],
        mechanism=fields["mechanism"],
        baseline_comparator=fields["baseline_comparator"],
        controls_confounds=fields["controls_confounds"],
        metrics_outcomes=fields["metrics_outcomes"],
        parameter_regime=fields["parameter_regime"],
        assumptions=fields["assumptions"],
        limitations_future_work=fields["limitations_future_work"],
        reusable_fragments=compact_join(reusable_parts, max_chars=1000),
        relevance_score=relevance_score,
        screening_decision=decision,
        exclusion_reason=reason,
        evidence_sentences=evidence_sentences,
        url=clean(paper.get("url")),
        open_access_pdf=clean(paper.get("open_access_pdf")),
    )


def make_fragments(rows: list[PaperStructure]) -> list[IdeaFragment]:
    fragments: list[IdeaFragment] = []
    fragment_id = 1
    for row in rows:
        source_by_type = {
            "mechanism": row.mechanism,
            "baseline_comparator": row.baseline_comparator,
            "controls_confounds": row.controls_confounds,
            "metrics_outcomes": row.metrics_outcomes,
            "parameter_regime": row.parameter_regime,
            "limitations_future_work": row.limitations_future_work,
            "assumptions": row.assumptions,
        }
        for field, text in source_by_type.items():
            if not text:
                continue
            fragments.append(
                IdeaFragment(
                    fragment_id=f"F{fragment_id:04d}",
                    paper_id=row.paper_id,
                    doi=row.doi,
                    title=row.title,
                    fragment_type=field,
                    fragment_text=text,
                    transfer_operator=FRAGMENT_OPERATORS[field],
                    source_sentence=text,
                )
            )
            fragment_id += 1
    return fragments


def make_gap_evidence(rows: list[PaperStructure]) -> list[GapEvidence]:
    evidence: list[GapEvidence] = []
    evidence_id = 1
    fields = {
        "baseline_comparator": "baseline",
        "controls_confounds": "control",
        "metrics_outcomes": "metric",
        "parameter_regime": "robustness",
        "limitations_future_work": "limitation",
        "mechanism": "mechanism",
        "assumptions": "assumption",
    }
    for row in rows:
        for source_field, gap_type in fields.items():
            sentence = getattr(row, source_field)
            if not sentence:
                continue
            evidence.append(
                GapEvidence(
                    evidence_id=f"G{evidence_id:04d}",
                    paper_id=row.paper_id,
                    doi=row.doi,
                    title=row.title,
                    gap_type=gap_type,
                    reason=GAP_REASONS[source_field],
                    evidence_sentence=sentence,
                    candidate_operator=FRAGMENT_OPERATORS[source_field],
                )
            )
            evidence_id += 1
    return evidence


def write_jsonl(path: Path, rows: list[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(asdict(row), ensure_ascii=False, sort_keys=True) + "\n")


def write_matrix_csv(path: Path, rows: list[PaperStructure]) -> None:
    fields = list(PaperStructure.__dataclass_fields__.keys())
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def write_summary(path: Path, config: dict[str, Any], rows: list[PaperStructure], fragments: list[IdeaFragment], gaps: list[GapEvidence]) -> None:
    included = sum(1 for row in rows if row.screening_decision == "include")
    review = sum(1 for row in rows if row.screening_decision == "review")
    excluded = sum(1 for row in rows if row.screening_decision == "exclude")
    top_rows = sorted(rows, key=lambda row: row.relevance_score, reverse=True)[:10]
    lines = [
        "# Paper Structure Summary",
        "",
        "This is a Stage 0 literature-structuring artifact, not a novelty verdict.",
        "",
        f"- structure_id: {config.get('structure_id', '')}",
        f"- papers_structured: {len(rows)}",
        f"- included: {included}",
        f"- review: {review}",
        f"- excluded: {excluded}",
        f"- idea_fragments: {len(fragments)}",
        f"- gap_evidence_items: {len(gaps)}",
        "",
        "## Method Basis",
        "",
        "- Snowballing and keyword survey outputs are converted into a paper-level idea matrix.",
        "- Gap fields follow the repository's physics-adapted research-gap taxonomy.",
        "- Assumption and limitation extraction supports later problematization.",
        "",
        "## Top Automated Relevance Scores",
        "",
    ]
    for row in top_rows:
        lines.append(f"- {row.relevance_score}: {row.title} ({row.year or 'n.d.'}) [{row.screening_decision}]")
    lines.extend(
        [
            "",
            "## Guardrail",
            "",
            "All fragments are transfer cues only. Any candidate built from them still requires formal G1 novelty.",
        ]
    )
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_manifest(path: Path, config: dict[str, Any], rows: list[PaperStructure]) -> None:
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "structure_id": config.get("structure_id", ""),
        "output_dir": str(path.parent).replace("\\", "/"),
        "input_papers_jsonl": config.get("input_papers_jsonl", []),
        "survey_run_dir": config.get("survey_run_dir", ""),
        "papers_structured": len(rows),
        "formal_novelty_verdict": False,
        "main_pipeline_writes_allowed": False,
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(config: dict[str, Any]) -> Path:
    out_dir = resolve_output_dir(config)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    trace_path.write_text("", encoding="utf-8")
    trace(trace_path, "run", "start", structure_id=config.get("structure_id", ""))
    papers = load_papers(config)
    trace(trace_path, "paper_structure", "papers_loaded", count=len(papers))
    rows = [structure_paper(paper, config) for paper in papers]
    fragments = make_fragments(rows)
    gaps = make_gap_evidence(rows)
    write_matrix_csv(out_dir / "paper_idea_matrix.csv", rows)
    write_jsonl(out_dir / "paper_idea_matrix.jsonl", rows)
    write_jsonl(out_dir / "paper_idea_fragments.jsonl", fragments)
    write_jsonl(out_dir / "gap_evidence.jsonl", gaps)
    write_summary(out_dir / "paper_structure_summary.md", config, rows, fragments, gaps)
    write_manifest(out_dir / "run_manifest.json", config, rows)
    trace(trace_path, "run", "done", papers=len(rows), fragments=len(fragments), gaps=len(gaps))
    return out_dir


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    out_dir = run(load_config(args.config))
    print(f"wrote paper structure artifacts to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
