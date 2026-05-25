#!/usr/bin/env python3
"""Generate Stage 0 idea candidates from supplied research context."""
from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


PROTOCOL_VERSION = "stage0-idea-v0.1"
ROOT = Path(__file__).resolve().parent
REQUIRED_ARTIFACTS = [
    "run_manifest.json",
    "trace.jsonl",
    "research_context_digest.md",
    "idea_axes.jsonl",
    "gap_map.md",
    "idea_candidates.jsonl",
    "hypothesis_candidates.md",
]
GUARDRAILS = [
    "outputs_under_research_idea_automation",
    "read_only_supplied_context",
    "no_main_pipeline_writes",
    "no_formal_novelty_verdict",
    "candidate_language_only",
]


@dataclass
class ContextFact:
    kind: str
    text: str
    source: str


@dataclass
class IdeaAxis:
    axis_id: str
    axis_type: str
    evidence_from_context: str
    why_it_matters: str
    candidate_queries: list[str] = field(default_factory=list)


@dataclass
class IdeaCandidate:
    candidate_id: str
    idea_type: str
    source_context: str
    draft_claim: str
    required_controls: list[str]
    required_baseline: str
    expected_failure_mode: str
    survey_queries: list[str]
    next_formal_step: str = "Register under hypotheses/proposed and run fresh G1 novelty before design or execution."


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def resolve_output_dir(config: dict[str, Any]) -> Path:
    out_dir = Path(config.get("output_dir", "research_idea_automation/runs/default"))
    resolved = out_dir.resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise SystemExit(f"output_dir must stay under research_idea_automation/: {out_dir}") from exc
    return out_dir


def trace(trace_path: Path, stage: str, status: str, **details: Any) -> None:
    event = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "stage": stage,
        "status": status,
        **details,
    }
    with trace_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def load_context(config: dict[str, Any]) -> list[tuple[Path, str]]:
    loaded: list[tuple[Path, str]] = []
    for raw in config.get("context_files", []):
        path = Path(raw)
        if not path.exists():
            raise SystemExit(f"context file not found: {path}")
        loaded.append((path, path.read_text(encoding="utf-8", errors="replace")))
    return loaded


def classify_line(line: str) -> str:
    lower = line.lower()
    if re.search(r"\bconfirmed\b|확정|confirmed:", lower):
        return "confirmed"
    if re.search(r"\btesting\b|candidate|후보|testing:", lower):
        return "testing"
    if re.search(r"\brejected\b|pivot|failed|실패|rejected", lower):
        return "negative_or_pivot"
    if re.search(r"limitation|caveat|confound|unresolved|부족|한계", lower):
        return "limitation"
    if re.search(r"baseline|ctmc|classical|incoherent|dephased|lindblad", lower):
        return "baseline"
    if re.search(r"control|bulk|trivial|disorder|detuning|loss|ldos|local-density", lower):
        return "control"
    if re.search(r"p_max|ergotropy|capacity|charging", lower):
        return "metric"
    return "context"


def extract_facts(loaded: list[tuple[Path, str]]) -> list[ContextFact]:
    facts: list[ContextFact] = []
    for path, text in loaded:
        for raw_line in text.splitlines():
            line = clean(raw_line.strip("-# "))
            if len(line) < 8:
                continue
            if re.search(r"H_\d{3}|baseline|control|limitation|confound|rejected|confirmed|testing|P_max|ergotropy|disorder|detuning|loss|topolog|edge|bulk|trivial", line, re.I):
                facts.append(ContextFact(classify_line(line), line, str(path)))
    return facts


def facts_of(facts: list[ContextFact], *kinds: str) -> list[ContextFact]:
    wanted = set(kinds)
    return [fact for fact in facts if fact.kind in wanted]


def first_text(facts: list[ContextFact], fallback: str) -> str:
    return facts[0].text if facts else fallback


def write_digest(path: Path, config: dict[str, Any], loaded: list[tuple[Path, str]], facts: list[ContextFact]) -> None:
    by_kind: dict[str, list[ContextFact]] = {}
    for fact in facts:
        by_kind.setdefault(fact.kind, []).append(fact)
    lines = [
        "# Research Context Digest",
        "",
        f"topic_hint: {config.get('topic_hint', '')}",
        "",
        "## Sources",
        "",
    ]
    for source, text in loaded:
        lines.append(f"- `{source}` ({len(text)} chars)")
    for kind in sorted(by_kind):
        lines.extend(["", f"## {kind}", ""])
        for fact in by_kind[kind][:20]:
            lines.append(f"- {fact.text} (`{fact.source}`)")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def generate_axes(facts: list[ContextFact], config: dict[str, Any]) -> list[IdeaAxis]:
    axes: list[IdeaAxis] = []
    baselines = facts_of(facts, "baseline")
    controls = facts_of(facts, "control", "limitation")
    negatives = facts_of(facts, "negative_or_pivot")
    testing = facts_of(facts, "testing")
    confirmed = facts_of(facts, "confirmed")
    metrics = facts_of(facts, "metric")

    if baselines or confirmed:
        axes.append(
            IdeaAxis(
                "A001",
                "stronger baseline",
                first_text(baselines or confirmed, "A named baseline exists in the supplied context."),
                "A confirmed narrow comparison is often strengthened by testing a harder or more physical comparator.",
                ["dephased quantum battery baseline", "Lindblad incoherent baseline quantum battery", "classical CTMC quantum walk comparator"],
            )
        )
    if controls:
        axes.append(
            IdeaAxis(
                "A002",
                "control confounds",
                first_text(controls, "The context lists unresolved control or confound issues."),
                "Control gaps can become precise follow-up hypotheses if the comparison axis is preregistered.",
                ["trivial insulator matched control topological bath", "local density of states edge bulk control", "boundary corner confound Hofstadter"],
            )
        )
    if any(re.search(r"disorder|detuning|loss|dephasing", f.text, re.I) for f in facts):
        axes.append(
            IdeaAxis(
                "A003",
                "robustness envelope",
                "The context mentions disorder, detuning, loss, or dephasing.",
                "A robustness envelope can convert a point result into a bounded stability claim.",
                ["quantum battery disorder robustness", "topological photonic bath detuning loss robustness", "dephasing robustness coherent transport"],
            )
        )
    if negatives:
        axes.append(
            IdeaAxis(
                "A004",
                "negative-result pivot",
                first_text(negatives, "A rejected or failed direction exists in the supplied context."),
                "A failed claim can reveal a sharper question about where the mechanism breaks.",
                ["negative result topological quantum battery", "edge trivial separation failure detuning", "finite size topological battery control failure"],
            )
        )
    if testing:
        axes.append(
            IdeaAxis(
                "A005",
                "geometry or boundary extension",
                first_text(testing, "A testing-stage geometry or placement candidate exists."),
                "Testing-stage geometry claims often need boundary, corner, and local-density isolation.",
                ["open boundary Hofstadter edge state local density", "corner edge quantum emitter Hofstadter", "finite open topological photonic lattice control"],
            )
        )
    if metrics:
        axes.append(
            IdeaAxis(
                "A006",
                "metric extension",
                first_text(metrics, "The context mentions battery metrics."),
                "A metric extension is a new scientific axis and must become a separate preregistered hypothesis.",
                ["quantum battery ergotropy charging power comparison", "P_max vs ergotropy quantum battery baseline", "charging capacity topological quantum battery"],
            )
        )

    focus = " ".join(config.get("focus_axes", [])).lower()
    if "mechanism" in focus or any("topolog" in f.text.lower() for f in facts):
        axes.append(
            IdeaAxis(
                "A007",
                "mechanism isolation",
                "The context includes topology, edge, or mechanism-sensitive language.",
                "Mechanism-isolation tests prevent over-attributing a result to topology when LDOS or boundary effects may suffice.",
                ["topology versus local density control", "edge state mechanism isolation quantum transport", "Hofstadter LDOS edge bulk trivial comparison"],
            )
        )
    return axes


def generate_candidates(axes: list[IdeaAxis], config: dict[str, Any]) -> list[IdeaCandidate]:
    candidates: list[IdeaCandidate] = []
    axis_by_type = {axis.axis_type: axis for axis in axes}
    if "stronger baseline" in axis_by_type:
        axis = axis_by_type["stronger baseline"]
        candidates.append(
            IdeaCandidate(
                "C001",
                axis.axis_type,
                axis.evidence_from_context,
                "A current narrow coherent-dynamics advantage candidate remains positive against a preregistered dephased-quantum or Lindblad population-dephasing baseline without fitting the baseline timescale to the observed outcome.",
                ["same graph", "paired seeds", "bulk arm", "trivial control", "time convergence"],
                "dephased quantum master-equation baseline",
                "A better calibrated incoherent baseline removes or reverses the P_max separation.",
                axis.candidate_queries,
            )
        )
    if "robustness envelope" in axis_by_type:
        axis = axis_by_type["robustness envelope"]
        candidates.append(
            IdeaCandidate(
                "C002",
                axis.axis_type,
                axis.evidence_from_context,
                "A current positive comparison remains positive across a preregistered disorder, detuning, loss, or dephasing envelope.",
                ["fixed endpoint", "no post-hoc envelope selection", "paired seeds", "bulk and trivial controls"],
                "the same named baseline as the parent result plus one stronger sensitivity baseline",
                "The effect is localized to one detuning or low-noise point.",
                axis.candidate_queries,
            )
        )
    if "control confounds" in axis_by_type:
        axis = axis_by_type["control confounds"]
        candidates.append(
            IdeaCandidate(
                "C003",
                axis.axis_type,
                axis.evidence_from_context,
                "A candidate edge or topology-associated advantage survives controls that separately match spectral window, local density, and boundary placement.",
                ["bulk", "zero-flux trivial", "LDOS-matched site", "corner/side-edge separation", "multiple fluxes"],
                "named coherent-vs-incoherent comparator from the parent claim",
                "The effect follows LDOS or boundary placement rather than topology-sensitive structure.",
                axis.candidate_queries,
            )
        )
    if "negative-result pivot" in axis_by_type:
        axis = axis_by_type["negative-result pivot"]
        candidates.append(
            IdeaCandidate(
                "C004",
                axis.axis_type,
                axis.evidence_from_context,
                "A failed edge-vs-trivial separation identifies a parameter regime where topology-associated placement is not sufficient for charging advantage.",
                ["same failed parameter family", "matched trivial", "bulk", "predefined failure criterion"],
                "same baseline as the failed run, with no retuning after outcome inspection",
                "The failure is numerical or control-quality artifact rather than physical.",
                axis.candidate_queries,
            )
        )
    if "geometry or boundary extension" in axis_by_type:
        axis = axis_by_type["geometry or boundary extension"]
        candidates.append(
            IdeaCandidate(
                "C005",
                axis.axis_type,
                axis.evidence_from_context,
                "In a fully open geometry, any edge/corner charging difference is explained by a preregistered boundary-local-density control rather than by edge placement alone.",
                ["corner", "side edge", "bulk", "LDOS-matched control", "trivial control"],
                "same-graph incoherent baseline or dephased baseline",
                "Open-boundary effects cannot be separated from topology-sensitive transport.",
                axis.candidate_queries,
            )
        )
    if "mechanism isolation" in axis_by_type:
        axis = axis_by_type["mechanism isolation"]
        candidates.append(
            IdeaCandidate(
                "C006",
                axis.axis_type,
                axis.evidence_from_context,
                "The observed charging separation tracks a finite-lattice mechanism diagnostic such as LDOS or mediated coupling more strongly than a topology label.",
                ["edge", "bulk", "trivial", "LDOS", "mediated coupling diagnostic", "multiple fluxes"],
                "parent named baseline",
                "Diagnostics are collinear and cannot identify a mechanism.",
                axis.candidate_queries,
            )
        )
    if "metric extension" in axis_by_type:
        axis = axis_by_type["metric extension"]
        candidates.append(
            IdeaCandidate(
                "C007",
                axis.axis_type,
                axis.evidence_from_context,
                "A result that is positive for P_max may not remain positive for ergotropy or capacity when the metric is preregistered as primary.",
                ["same graph", "same controls", "metric-specific preregistration"],
                "same named baseline as parent result",
                "The candidate only changes language around an already measured descriptive metric.",
                axis.candidate_queries,
            )
        )

    count = int(config.get("candidate_count", len(candidates)))
    return candidates[:count]


def write_jsonl(path: Path, rows: list[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(asdict(row), ensure_ascii=False, sort_keys=True) + "\n")


def write_gap_map(path: Path, axes: list[IdeaAxis]) -> None:
    lines = ["# Gap Map", "", "These are idea axes, not novelty verdicts.", ""]
    for axis in axes:
        lines.extend(
            [
                f"## {axis.axis_id} - {axis.axis_type}",
                "",
                f"Context evidence: {axis.evidence_from_context}",
                "",
                f"Why it matters: {axis.why_it_matters}",
                "",
                "Survey queries:",
            ]
        )
        lines.extend(f"- {query}" for query in axis.candidate_queries)
        lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_hypothesis_candidates(path: Path, candidates: list[IdeaCandidate]) -> None:
    lines = [
        "# Hypothesis Candidate Drafts",
        "",
        "These candidates are not registered hypotheses and are not novelty verdicts.",
        "",
    ]
    for c in candidates:
        lines.extend(
            [
                f"## {c.candidate_id} - {c.idea_type}",
                "",
                f"Source context: {c.source_context}",
                "",
                f"Draft claim: {c.draft_claim}",
                "",
                f"Required baseline: {c.required_baseline}",
                "",
                "Required controls:",
            ]
        )
        lines.extend(f"- {item}" for item in c.required_controls)
        lines.extend(["", f"Expected failure mode: {c.expected_failure_mode}", "", "Survey queries:"])
        lines.extend(f"- {query}" for query in c.survey_queries)
        lines.extend(["", f"Next formal step: {c.next_formal_step}", ""])
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_survey_suggestions(out_dir: Path, candidates: list[IdeaCandidate]) -> None:
    suggestion_dir = out_dir / "survey_config_suggestions"
    suggestion_dir.mkdir(parents=True, exist_ok=True)
    for c in candidates:
        config = {
            "survey_id": f"{c.candidate_id.lower()}_{c.idea_type.replace(' ', '_')}",
            "topic": c.draft_claim,
            "year_from": 2013,
            "target_count": 50,
            "per_query_limit": 20,
            "output_dir": f"literature_survey_automation/runs/{c.candidate_id.lower()}_{c.idea_type.replace(' ', '_')}",
            "seed_queries": c.survey_queries,
            "required_keywords": ["quantum", "battery", "baseline", "control"],
            "facet_terms": {
                "systems": ["quantum battery", "TLS", "qubit", "Hofstadter", "photonic lattice"],
                "models": ["Hamiltonian", "master equation", "CTMC", "dephasing", "Lindblad"],
                "metrics": ["P_max", "charging power", "ergotropy", "capacity"],
                "baselines": ["classical", "incoherent", "Markov", "dephased", "rate equation"],
                "controls": ["bulk", "trivial", "disorder", "detuning", "loss", "LDOS"],
                "topology": ["edge state", "chiral", "Chern", "Hofstadter"],
            },
        }
        path = suggestion_dir / f"{c.candidate_id.lower()}_survey_config.json"
        path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_manifest(path: Path, config: dict[str, Any], facts: list[ContextFact], axes: list[IdeaAxis], candidates: list[IdeaCandidate]) -> None:
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "run_id": config.get("run_id", ""),
        "topic_hint": config.get("topic_hint", ""),
        "output_dir": str(path.parent).replace("\\", "/"),
        "context_files": config.get("context_files", []),
        "required_artifacts": REQUIRED_ARTIFACTS,
        "guardrails": GUARDRAILS,
        "facts_extracted": len(facts),
        "axes_generated": len(axes),
        "candidates_generated": len(candidates),
        "formal_novelty_verdict": False,
        "main_pipeline_writes_allowed": False,
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(config: dict[str, Any]) -> Path:
    out_dir = resolve_output_dir(config)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    trace_path.write_text("", encoding="utf-8")
    trace(trace_path, "run", "start", run_id=config.get("run_id", ""))
    loaded = load_context(config)
    trace(trace_path, "context_reader", "loaded", count=len(loaded))
    facts = extract_facts(loaded)
    write_digest(out_dir / "research_context_digest.md", config, loaded, facts)
    trace(trace_path, "context_reader", "digest_written", facts=len(facts))
    axes = generate_axes(facts, config)
    write_jsonl(out_dir / "idea_axes.jsonl", axes)
    write_gap_map(out_dir / "gap_map.md", axes)
    trace(trace_path, "gap_mapper", "done", axes=len(axes))
    candidates = generate_candidates(axes, config)
    write_jsonl(out_dir / "idea_candidates.jsonl", candidates)
    write_hypothesis_candidates(out_dir / "hypothesis_candidates.md", candidates)
    write_survey_suggestions(out_dir, candidates)
    trace(trace_path, "idea_synthesizer", "done", candidates=len(candidates))
    write_manifest(out_dir / "run_manifest.json", config, facts, axes, candidates)
    trace(trace_path, "run", "done")
    return out_dir


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    out_dir = run(load_config(args.config))
    print(f"wrote idea artifacts to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

