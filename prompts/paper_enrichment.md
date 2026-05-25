# Paper Enrichment Prompt

You are enriching one surveyed paper for Stage 0 research idea generation.
Use only the provided title, abstract, metadata, and optional notes. Do not infer
claims that are not supported by the supplied text.

## Task

Extract reusable research-idea material from the paper:

- core contribution
- research question
- system or model
- mechanism
- baseline or comparator
- controls or confounds
- metrics or outcomes
- parameter regime
- assumptions
- limitations or future work
- reusable idea fragments
- transfer hooks to the user's current research context
- novelty and feasibility risks

## Guardrails

- Do not describe any idea as novel, proven, confirmed, significant, or
  claim-ready.
- Do not claim the paper supports the user's candidate unless that connection is
  explicitly supplied.
- Use cautious language: candidate, possible, may test, transfer cue, requires
  formal G1 novelty.
- Preserve traceability by quoting or paraphrasing the specific source sentence
  used for each extracted field.

## Input

```json
{
  "paper_id": "",
  "doi": "",
  "title": "",
  "year": 0,
  "journal": "",
  "q1_status": "",
  "abstract": "",
  "current_research_digest": "",
  "heuristic_structure": {}
}
```

## Output

Return exactly one JSON object matching `schemas/paper_enrichment.schema.json`.
Do not include markdown outside the JSON.

Important fields:

- `reusable_mechanisms`: transferable mechanisms, not claims.
- `combination_hooks`: specific ways this paper could combine with current
  research gaps.
- `assumption_challenges`: assumptions that could be tested or problematized.
- `candidate_controls`: controls or confound checks suggested by the paper.
- `novelty_risks`: why the transfer may already be covered or too close to the
  paper.
- `feasibility_risks`: why the transfer may be hard to test.
- `evidence`: short source-backed snippets for auditability.
