#!/usr/bin/env python3
"""Combine current research gaps with structured literature fragments."""
from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
PROTOCOL_VERSION = "stage0-idea-combination-v0.1"
NEXT_FORMAL_STEP = "Register only after human selection and run fresh G1 novelty before design or execution."
FORBIDDEN_TERMS = [
    r"\bclaim-ready\b",
    r"\bconfirmed\b",
    r"\bproven\b",
    r"\bsignificant\b",
]


@dataclass
class ContextSignal:
    signal_type: str
    text: str
    source: str


@dataclass
class LiteratureFragment:
    fragment_id: str
    paper_id: str
    doi: str
    title: str
    fragment_type: str
    fragment_text: str
    transfer_operator: str
    source_sentence: str


@dataclass
class CombinationCandidate:
    candidate_id: str
    generation_operator: str
    source_current_context: str
    source_papers: list[str]
    source_fragments: list[str]
    draft_hypothesis: str
    rationale: str
    required_baseline: str
    required_controls: list[str]
    expected_failure_mode: str
    novelty_risk: str
    feasibility_risk: str
    screening_queries: list[str]
    next_formal_step: str = NEXT_FORMAL_STEP


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def resolve_path(raw: str | Path) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def resolve_output_dir(config: dict[str, Any]) -> Path:
    out_dir = resolve_path(config.get("output_dir", "idea_combination_automation/runs/default"))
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


def classify_context(text: str) -> str:
    lower = text.lower()
    if re.search(r"\brejected\b|\bfailed\b|\bpivot\b|did not|failure", lower):
        return "negative_or_pivot"
    if re.search(r"baseline|ctmc|classical|incoherent|dephased|lindblad|comparator", lower):
        return "baseline_gap"
    if re.search(r"control|confound|bulk|trivial|ldos|local-density|boundary|corner", lower):
        return "control_gap"
    if re.search(r"robust|disorder|detuning|loss|dephasing|envelope|noise", lower):
        return "robustness_gap"
    if re.search(r"p_max|ergotropy|capacity|charging|metric|power", lower):
        return "metric_gap"
    if re.search(r"topolog|edge|mechanism|causal|resource", lower):
        return "mechanism_gap"
    if re.search(r"limitation|unresolved|not established|no broad|no ", lower):
        return "limitation"
    return "context"


def load_context_signals(config: dict[str, Any]) -> list[ContextSignal]:
    signals: list[ContextSignal] = []
    for raw in config.get("context_files", []):
        path = resolve_path(raw)
        if not path.exists():
            raise SystemExit(f"context file not found: {path}")
        for line in context_blocks(path.read_text(encoding="utf-8", errors="replace")):
            if len(line) < 8:
                continue
            if re.search(
                r"H_\d{3}|baseline|control|limitation|confound|rejected|confirmed|testing|P_max|ergotropy|disorder|detuning|loss|topolog|edge|bulk|trivial|mechanism|causal",
                line,
                re.I,
            ):
                signals.append(ContextSignal(classify_context(line), line, str(path)))
    if not signals:
        signals.append(
            ContextSignal(
                "context",
                "No specific current-research context was supplied; candidate must be re-anchored to a user-provided context before use.",
                "",
            )
        )
    return signals


def context_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    current = ""
    section = ""

    def flush() -> None:
        nonlocal current
        block = clean(current)
        if block:
            blocks.append(block)
        current = ""

    for raw_line in text.splitlines():
        if not raw_line.strip():
            flush()
            continue
        stripped = raw_line.strip()
        if re.match(r"^#{1,6}\s+", stripped):
            flush()
            section = neutral_section(clean(re.sub(r"^#{1,6}\s+", "", stripped)))
            continue
        if stripped.endswith(":") and not stripped.startswith("-"):
            flush()
            section = neutral_section(stripped.rstrip(":"))
            continue
        if stripped.startswith("- "):
            flush()
            current = f"{section}: {stripped[2:]}" if section else stripped[2:]
            continue
        if raw_line[:1].isspace() and current:
            current = f"{current} {stripped}"
            continue
        flush()
        current = f"{section}: {stripped}" if section else stripped
    flush()
    return blocks


def neutral_section(section: str) -> str:
    normalized = section.strip().lower()
    if normalized == "confirmed":
        return "Current result"
    if normalized == "testing":
        return "Testing-stage result"
    if "rejected" in normalized or "pivot" in normalized:
        return "Rejected-or-pivot result"
    if normalized == "limitations":
        return "Limitation"
    return section


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def load_fragments(config: dict[str, Any]) -> list[LiteratureFragment]:
    inputs: list[str] = list(config.get("fragments_jsonl", []))
    if not inputs and config.get("paper_structure_run_dir"):
        inputs.append(str(resolve_path(config["paper_structure_run_dir"]) / "paper_idea_fragments.jsonl"))
    fragments: list[LiteratureFragment] = []
    fragments.extend(load_enriched_fragments(config))
    for raw in inputs:
        path = resolve_path(raw)
        if not path.exists():
            raise SystemExit(f"fragments JSONL not found: {path}")
        for obj in load_jsonl(path):
            fragments.append(
                LiteratureFragment(
                    fragment_id=clean(obj.get("fragment_id")),
                    paper_id=clean(obj.get("paper_id")),
                    doi=clean(obj.get("doi")),
                    title=clean(obj.get("title")),
                    fragment_type=clean(obj.get("fragment_type")),
                    fragment_text=clean(obj.get("fragment_text")),
                    transfer_operator=clean(obj.get("transfer_operator")),
                    source_sentence=clean(obj.get("source_sentence")),
                )
            )
    return dedupe_fragments([f for f in fragments if f.fragment_text])


def load_enriched_fragments(config: dict[str, Any]) -> list[LiteratureFragment]:
    fragments: list[LiteratureFragment] = []
    next_idx = 1
    for raw in config.get("enriched_papers_jsonl", []):
        path = resolve_path(raw)
        if not path.exists():
            raise SystemExit(f"enriched papers JSONL not found: {path}")
        for obj in load_jsonl(path):
            paper_id = clean(obj.get("paper_id"))
            doi = clean(obj.get("doi"))
            title = clean(obj.get("title"))
            field_map = [
                ("baseline_or_comparator", "baseline_comparator", "baseline upgrade"),
                ("reusable_mechanisms", "mechanism", "mechanism transfer"),
                ("candidate_controls", "controls_confounds", "control isolation"),
                ("metrics", "metrics_outcomes", "metric transfer"),
                ("parameter_regime", "parameter_regime", "robustness envelope"),
                ("limitations", "limitations_future_work", "negative-result pivot"),
                ("assumption_challenges", "assumptions", "assumption challenge"),
                ("combination_hooks", "combination_hooks", "cross-paper synthesis"),
            ]
            for field, fragment_type, operator in field_map:
                raw_items = obj.get(field, []) or []
                if isinstance(raw_items, str):
                    raw_items = [raw_items]
                for item in raw_items:
                    text = clean(item)
                    if not text:
                        continue
                    fragments.append(
                        LiteratureFragment(
                            fragment_id=f"E{next_idx:04d}",
                            paper_id=paper_id,
                            doi=doi,
                            title=title,
                            fragment_type=fragment_type,
                            fragment_text=text,
                            transfer_operator=operator,
                            source_sentence=text,
                        )
                    )
                    next_idx += 1
    return fragments


def dedupe_fragments(fragments: list[LiteratureFragment]) -> list[LiteratureFragment]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[LiteratureFragment] = []
    for fragment in fragments:
        key = (fragment.paper_id or fragment.doi, fragment.transfer_operator, fragment.fragment_text[:120])
        if key in seen:
            continue
        seen.add(key)
        unique.append(fragment)
    return unique


def first_signal(signals: list[ContextSignal], *types: str) -> ContextSignal:
    wanted = set(types)
    for signal in signals:
        if signal.signal_type in wanted:
            return signal
    return signals[0]


def fragments_by_operator(fragments: list[LiteratureFragment], operator: str) -> list[LiteratureFragment]:
    return [fragment for fragment in fragments if fragment.transfer_operator == operator]


def pick_distinct(fragments: list[LiteratureFragment], count: int) -> list[LiteratureFragment]:
    picked: list[LiteratureFragment] = []
    seen_papers: set[str] = set()
    for fragment in fragments:
        paper_key = fragment.paper_id or fragment.doi or fragment.title
        if paper_key in seen_papers:
            continue
        picked.append(fragment)
        seen_papers.add(paper_key)
        if len(picked) >= count:
            break
    return picked


def paper_labels(fragments: list[LiteratureFragment]) -> list[str]:
    labels: list[str] = []
    for fragment in fragments:
        label = fragment.doi or fragment.title or fragment.paper_id
        if label and label not in labels:
            labels.append(label)
    return labels


def fragment_ids(fragments: list[LiteratureFragment]) -> list[str]:
    return [fragment.fragment_id for fragment in fragments if fragment.fragment_id]


def screening_terms(context: str, fragments: list[LiteratureFragment], operator: str) -> list[str]:
    terms = []
    for fragment in fragments:
        words = re.findall(r"[A-Za-z][A-Za-z0-9_-]{4,}", fragment.fragment_text)
        terms.extend(words[:4])
    base = {
        "baseline upgrade": ["strong baseline", "comparator", "quantum battery"],
        "control isolation": ["control", "confound", "quantum battery"],
        "robustness envelope": ["robustness", "parameter regime", "quantum battery"],
        "negative-result pivot": ["negative result", "boundary condition", "quantum battery"],
        "metric transfer": ["ergotropy", "charging power", "metric"],
        "mechanism transfer": ["mechanism", "quantum battery", "transfer"],
        "assumption challenge": ["assumption", "test", "quantum battery"],
        "cross-paper synthesis": ["mechanism control metric", "quantum battery"],
    }.get(operator, ["quantum battery"])
    return list(dict.fromkeys(base + terms[:5] + re.findall(r"H_\d{3}", context)))


def make_candidate(
    idx: int,
    operator: str,
    context_signal: ContextSignal,
    fragments: list[LiteratureFragment],
    draft_hypothesis: str,
    rationale: str,
    baseline: str,
    controls: list[str],
    failure: str,
    novelty_risk: str,
    feasibility_risk: str,
) -> CombinationCandidate:
    return CombinationCandidate(
        candidate_id=f"IC{idx:03d}",
        generation_operator=operator,
        source_current_context=context_signal.text,
        source_papers=paper_labels(fragments),
        source_fragments=fragment_ids(fragments),
        draft_hypothesis=draft_hypothesis,
        rationale=rationale,
        required_baseline=baseline,
        required_controls=controls,
        expected_failure_mode=failure,
        novelty_risk=novelty_risk,
        feasibility_risk=feasibility_risk,
        screening_queries=screening_terms(context_signal.text, fragments, operator),
    )


def generate_candidates(signals: list[ContextSignal], fragments: list[LiteratureFragment], config: dict[str, Any]) -> list[CombinationCandidate]:
    candidates: list[CombinationCandidate] = []

    def add(
        operator: str,
        signal_types: tuple[str, ...],
        fragment_operator: str,
        draft_template: str,
        rationale_template: str,
        baseline: str,
        controls: list[str],
        failure: str,
        novelty_risk: str,
        feasibility_risk: str,
    ) -> None:
        source_fragments = pick_distinct(fragments_by_operator(fragments, fragment_operator), 1)
        if not source_fragments:
            return
        context_signal = first_signal(signals, *signal_types)
        fragment = source_fragments[0]
        idx = len(candidates) + 1
        candidates.append(
            make_candidate(
                idx,
                operator,
                context_signal,
                source_fragments,
                draft_template.format(context=context_signal.text, fragment=fragment.fragment_text, title=fragment.title),
                rationale_template.format(context=context_signal.text, fragment=fragment.fragment_text, title=fragment.title),
                baseline,
                controls,
                failure,
                novelty_risk,
                feasibility_risk,
            )
        )

    add(
        "baseline upgrade",
        ("baseline_gap", "limitation"),
        "baseline upgrade",
        "A current comparison candidate is retested against a comparator inspired by `{title}`: {fragment}",
        "The current context has a baseline gap: {context}. The literature fragment supplies a possible stronger comparator cue.",
        "parent named baseline plus a preregistered stronger physical or dephased comparator",
        ["same graph/system", "paired seeds or matched initial states", "no post-hoc tuning", "time convergence"],
        "The upgraded comparator removes the apparent separation.",
        "The comparator may already be standard in adjacent work or too close to an existing comparison.",
        "The stronger comparator may require additional calibration or simulation cost.",
    )
    add(
        "control isolation",
        ("control_gap", "limitation"),
        "control isolation",
        "A current effect is tested after adding a control arm suggested by `{title}`: {fragment}",
        "The current context has a control/confound gap: {context}. The literature fragment suggests a concrete isolation axis.",
        "same parent baseline with the added control arm held preregistered",
        ["bulk/trivial match", "resource or spectrum match", "fixed endpoint", "control-specific ablation"],
        "The effect follows the control variable rather than the intended mechanism.",
        "The control may be a known robustness check rather than a new candidate direction.",
        "A clean control may be hard to construct without changing multiple variables at once.",
    )
    add(
        "robustness envelope",
        ("robustness_gap", "limitation"),
        "robustness envelope",
        "A current point result is converted into a bounded robustness-envelope candidate using the regime cue from `{title}`: {fragment}",
        "The current context has a robustness gap: {context}. The literature fragment indicates a regime variable that can be preregistered.",
        "parent baseline across the same full envelope",
        ["predefined parameter grid", "no envelope selection after outcomes", "paired seeds", "failure threshold"],
        "The positive result is localized to one point or narrow regime.",
        "The envelope may be descriptive unless tied to a specific hypothesis.",
        "Broad sweeps may be computationally expensive or underpowered.",
    )
    add(
        "negative-result pivot",
        ("negative_or_pivot", "limitation"),
        "negative-result pivot",
        "A failed or weak current direction is reframed as a boundary-condition candidate using `{title}`: {fragment}",
        "The current context contains a pivot: {context}. The literature fragment suggests a condition under which failure may become informative.",
        "same baseline as the failed run, with no retuning after inspecting outcomes",
        ["same failed parameter family", "matched trivial/control arm", "predefined failure criterion"],
        "The failure is caused by numerical setup or control mismatch rather than a meaningful boundary.",
        "The pivot may be too close to simply reporting a negative result.",
        "It may require enough failed and successful regimes to identify a boundary.",
    )
    add(
        "metric transfer",
        ("metric_gap", "limitation"),
        "metric transfer",
        "A current result is retested with a transferred metric cue from `{title}`: {fragment}",
        "The current context has a metric-sensitive axis: {context}. The literature fragment suggests an outcome that may change the interpretation.",
        "same named baseline as the parent result",
        ["metric preregistration", "same controls as parent result", "primary/secondary metric split"],
        "The transferred metric does not preserve the apparent effect.",
        "The metric may already be routine for this topic and not a strong differentiator.",
        "Metric computation may require additional state reconstruction or assumptions.",
    )
    add(
        "mechanism transfer",
        ("mechanism_gap", "control_gap", "limitation"),
        "mechanism transfer",
        "A current mechanism ambiguity is tested by transferring the mechanism cue from `{title}`: {fragment}",
        "The current context leaves a mechanism unresolved: {context}. The literature fragment provides a mechanism candidate to isolate.",
        "parent baseline plus a mechanism-null comparator",
        ["mechanism diagnostic", "matched non-mechanism control", "multiple parameter points"],
        "The measured separation tracks a simpler confound instead of the transferred mechanism.",
        "The mechanism may not be transportable across systems.",
        "A direct mechanism diagnostic may not be available in the current model.",
    )
    add(
        "assumption challenge",
        ("mechanism_gap", "limitation", "negative_or_pivot"),
        "assumption challenge",
        "A repeated assumption is stress-tested in the current setting using the assumption cue from `{title}`: {fragment}",
        "The current context has unresolved assumptions: {context}. The literature fragment gives a candidate assumption to vary or remove.",
        "parent baseline under both assumption-present and assumption-removed settings",
        ["assumption ablation", "matched initial state", "same metric", "predefined interpretation rule"],
        "The assumption is incidental and changing it does not affect the result.",
        "The challenged assumption may already have been tested in a nearby setting.",
        "Removing the assumption may make the model unrealistic or unstable.",
    )

    mechanism = pick_distinct(fragments_by_operator(fragments, "mechanism transfer"), 1)
    control = pick_distinct(fragments_by_operator(fragments, "control isolation"), 1)
    metric = pick_distinct(fragments_by_operator(fragments, "metric transfer"), 1)
    if mechanism and control and metric:
        selected = mechanism + control + metric
        context_signal = first_signal(signals, "mechanism_gap", "control_gap", "metric_gap", "limitation")
        candidates.append(
            make_candidate(
                len(candidates) + 1,
                "cross-paper synthesis",
                context_signal,
                selected,
                "A current gap is tested with a cross-paper design: mechanism cue, control cue, and metric cue are preregistered together rather than added one at a time.",
                "This combines distinct literature fragments with the current context so that mechanism, confound isolation, and outcome choice are tested in one bounded candidate.",
                "parent named baseline plus a mechanism-null or dephased comparator",
                ["control arm from source fragment", "metric preregistration", "mechanism diagnostic", "paired seeds"],
                "One component explains the apparent effect while the combined candidate adds no stable separation.",
                "The combination may be an obvious aggregation of known pieces unless the current context supplies a specific unresolved gap.",
                "Combining several transferred pieces can create an overcomplicated design.",
            )
        )

    max_candidates = int(config.get("candidate_count", len(candidates)))
    return candidates[:max_candidates]


def validate_candidates(candidates: list[CombinationCandidate]) -> list[str]:
    errors: list[str] = []
    text = "\n".join(json.dumps(asdict(candidate), ensure_ascii=False).lower() for candidate in candidates)
    for pattern in FORBIDDEN_TERMS:
        if re.search(pattern, text):
            errors.append(f"candidate output contains forbidden term matching {pattern}")
    for candidate in candidates:
        if "g1 novelty" not in candidate.next_formal_step.lower():
            errors.append(f"{candidate.candidate_id} missing G1 novelty handoff")
    return errors


def write_jsonl(path: Path, rows: list[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(asdict(row), ensure_ascii=False, sort_keys=True) + "\n")


def write_markdown(path: Path, candidates: list[CombinationCandidate], errors: list[str]) -> None:
    lines = [
        "# Literature-Informed Idea Combination Candidates",
        "",
        "These are Stage 0 candidates only. They are not registered hypotheses and not novelty verdicts.",
        "",
    ]
    for candidate in candidates:
        lines.extend(
            [
                f"## {candidate.candidate_id} - {candidate.generation_operator}",
                "",
                f"Current-context anchor: {candidate.source_current_context}",
                "",
                f"Draft hypothesis: {candidate.draft_hypothesis}",
                "",
                f"Rationale: {candidate.rationale}",
                "",
                f"Required baseline: {candidate.required_baseline}",
                "",
                "Required controls:",
            ]
        )
        lines.extend(f"- {control}" for control in candidate.required_controls)
        lines.extend(
            [
                "",
                f"Expected failure mode: {candidate.expected_failure_mode}",
                "",
                f"Novelty risk: {candidate.novelty_risk}",
                "",
                f"Feasibility risk: {candidate.feasibility_risk}",
                "",
                "Source papers:",
            ]
        )
        lines.extend(f"- {paper}" for paper in candidate.source_papers)
        lines.extend(["", "Screening queries:"])
        lines.extend(f"- {query}" for query in candidate.screening_queries)
        lines.extend(["", f"Next formal step: {candidate.next_formal_step}", ""])
    if errors:
        lines.extend(["## Validation Warnings", ""])
        lines.extend(f"- {error}" for error in errors)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_summary(path: Path, config: dict[str, Any], signals: list[ContextSignal], fragments: list[LiteratureFragment], candidates: list[CombinationCandidate], errors: list[str]) -> None:
    lines = [
        "# Idea Combination Summary",
        "",
        f"- combiner_id: {config.get('combiner_id', '')}",
        f"- context_signals: {len(signals)}",
        f"- literature_fragments: {len(fragments)}",
        f"- candidates_generated: {len(candidates)}",
        f"- validation_errors: {len(errors)}",
        "",
        "## Operators",
        "",
    ]
    for operator in sorted({candidate.generation_operator for candidate in candidates}):
        count = sum(1 for candidate in candidates if candidate.generation_operator == operator)
        lines.append(f"- {operator}: {count}")
    lines.extend(
        [
            "",
            "## Guardrail",
            "",
            "Candidates still require human selection and formal G1 novelty before any main-pipeline handoff.",
        ]
    )
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_manifest(path: Path, config: dict[str, Any], candidates: list[CombinationCandidate]) -> None:
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "combiner_id": config.get("combiner_id", ""),
        "output_dir": str(path.parent).replace("\\", "/"),
        "context_files": config.get("context_files", []),
        "paper_structure_run_dir": config.get("paper_structure_run_dir", ""),
        "candidate_count": len(candidates),
        "formal_novelty_verdict": False,
        "main_pipeline_writes_allowed": False,
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(config: dict[str, Any]) -> Path:
    out_dir = resolve_output_dir(config)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    trace_path.write_text("", encoding="utf-8")
    trace(trace_path, "run", "start", combiner_id=config.get("combiner_id", ""))
    signals = load_context_signals(config)
    trace(trace_path, "context", "loaded", signals=len(signals))
    fragments = load_fragments(config)
    trace(trace_path, "literature", "loaded", fragments=len(fragments))
    candidates = generate_candidates(signals, fragments, config)
    errors = validate_candidates(candidates)
    write_jsonl(out_dir / "combination_candidates.jsonl", candidates)
    write_markdown(out_dir / "combination_candidates.md", candidates, errors)
    write_summary(out_dir / "combination_summary.md", config, signals, fragments, candidates, errors)
    write_manifest(out_dir / "run_manifest.json", config, candidates)
    trace(trace_path, "run", "done", candidates=len(candidates), validation_errors=len(errors))
    return out_dir


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    out_dir = run(load_config(args.config))
    print(f"wrote combination candidates to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
