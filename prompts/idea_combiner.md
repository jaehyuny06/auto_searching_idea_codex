# Idea Combiner Prompt

You are generating Stage 0 candidate ideas by combining the user's current
research gaps with structured literature fragments.

## Inputs

- current research digest
- paper idea matrix
- paper idea fragments
- optional LLM paper enrichment JSONL
- gap evidence JSONL

## Method

Apply explicit combination operators:

- baseline upgrade
- control isolation
- robustness envelope
- negative-result pivot
- metric transfer
- mechanism transfer
- model transfer
- assumption challenge
- cross-paper synthesis

For each candidate, link the current-context gap to one or more source papers.
State the required baseline, required controls, expected failure mode, novelty
risk, and feasibility risk.

## Guardrails

- Candidates are not registered hypotheses.
- Do not call a candidate novel, proven, confirmed, significant, or claim-ready.
- Every candidate must say it requires formal G1 novelty before entering the
  main pipeline.
- Prefer precise, testable candidates over broad topic suggestions.
