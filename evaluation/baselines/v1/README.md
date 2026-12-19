# AgilePulse 2.0 RAG Evaluation Baseline — V1

## Purpose

This directory is an immutable copy of the completed V1 evaluation output. It preserves the original artifacts before RAG optimisation work begins. The files copied from `evaluation/results/` must not be edited in place; subsequent experiments should write to a new baseline or run directory.

## Preserved artifacts

| Artifact | Purpose | V1 verification |
| --- | --- | --- |
| `evaluation_results.csv` | One normalized result row for every planned evaluation request. | 35 runs |
| `raw_responses.jsonl` | Raw webhook response or error payload for every run. | 35 records |
| `metrics_summary.json` | Aggregate baseline and comprehensive-Hybrid metrics. | V1 summary |
| `baseline_comparison.csv` | Dense, BM25, and Hybrid comparison for the five common baseline questions. | 15 rows |

The copied files were SHA-256 verified as byte-identical to the V1 source artifacts on 2026-12-19.

## V1 configuration

- Corpus: 60 synthetic, CSV-grounded Agile delivery documents for Phoenix, Titan, and Nova across six sprints.
- Evaluation input: 25 questions, five per category: semantic retrieval, exact keyword/work-item retrieval, multi-document analysis, historical lessons/recommendations, and unsupported/refusal.
- Planned requests: 35, executed sequentially: Dense for five baseline questions, BM25 for the same five, and Hybrid for all 25.
- Namespace: `agilepulse-v2`.
- Retrieval depth: five chunks.
- Hybrid rank constant: 60.
- Retrieval metrics: Recall@5 and Hit Rate@5 use only the first five chunks and de-duplicate canonical document IDs; MRR@5 uses the original rank of the first relevant chunk.
- Unsupported questions are excluded from retrieval-quality denominators.

The webhook returned Dense and BM25 component ranking lists, not a final fused list. The evaluation harness reconstructed a labelled RRF order from the reported component rankings using rank constant 60. Hybrid retrieval metrics are therefore auditable derived metrics, not a server-returned final ranking.

## Automated results

All 35 requests completed with technically valid webhook responses and no transport failures.

| Measure | Dense baseline | BM25 baseline | Hybrid baseline | Hybrid all 25 |
| --- | ---: | ---: | ---: | ---: |
| Recall@5 | 0.625 | 0.438 | 0.438 | 0.491 |
| Hit Rate@5 | 0.750 | 0.750 | 0.750 | 0.800 |
| MRR@5 | 0.750 | 0.438 | 0.500 | 0.528 |
| Answerable response rate | 75% | 25% | 50% | 45% |
| Refusal accuracy | 100% | 100% | 100% | 100% |
| Structural citation-validation pass rate | 3/3 | 1/2 | 2/2 | 9/12 |
| Mean latency | 7.102 s | 5.856 s | 6.325 s | 6.454 s |

The p95 latency calculation uses the nearest-rank method: the sorted value at `ceil(0.95 × n)`. Baseline p95 values are indicative because each baseline mode has only five requests.

## Known V1 failures

- Five assessment errors were caused by the validator rejecting retrieved chunk identifiers such as `RET-TTN-06-01` as invalid citations.
- Four answer-validation failures reported `Inline and declared citations do not match`.
- Six answerable questions received refusals; some had partial evidence in the top five chunks.
- Duplicate chunks from the same document reduced document diversity in several top-five result sets.
- The workflow response did not expose the final fused retrieval ordering or canonical document identifiers in `rankings`.

A structural citation-validation pass does not demonstrate that a citation factually supports an answer.

## Pending qualitative assessment

The V1 automated run does not assess:

- Faithfulness to retrieved evidence.
- Semantic answer relevance.
- Factual correctness of generated answers.
- Factual citation accuracy, entailment, or completeness.

These require a separate evidence-based review using the preserved generated answers, citations, rankings, expected facts, and source corpus.
