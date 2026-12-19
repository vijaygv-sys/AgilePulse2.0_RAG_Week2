# AgilePulse V2 Hybrid Qualitative Assessment

## Scope and method

Reviewer: **AI-assisted qualitative reviewer, not an independent human assessor**.

This review inspected the 25 V2 Hybrid cases without making webhook or LLM calls. It assessed the 10 cases with `ANSWERED` status. For every cited item, the chunk was reconstructed from the original Markdown document using the citation's `document_id`, `chunk_id`, and `section`. The V2 workflow does not perform source chunking: it places the retrieved Pinecone `chunk_text` into the evidence context. Here, each cited section uniquely matched the source document section, so all 10 answer assessments are available. Whole documents were not substituted for cited chunks.

Faithfulness is supported assessable claims / assessable material claims. Citation accuracy is supported claim-citation associations / assessable associations. Citation completeness is material claims with an appropriate citation / material claims. These are evidence-based checks, not structural citation validation.

## A. Conditional answer quality

| Measure | Denominator | Result |
|---|---:|---:|
| Faithfulness | 39 material claims | 34/39 (87.18%) |
| Answer relevance | 10 answers | 0.65 mean |
| Factual citation accuracy | 60 claim-citation associations | 51/60 (85.00%) |
| Citation completeness | 39 material claims | 35/39 (89.74%) |
| Expected key-fact coverage | 50 expected facts | 23/50 (46.00%) |
| Appropriate uncertainty handling | 10 answers | 3 appropriate; 6 need minor qualification; 1 inadequate |

No assessable claim was classified as contradicted by its cited chunk. Five were unsupported: most commonly an ungrounded comparative conclusion, a claim of consistent improvement, or a broad quality implication. Unverifiable claims were excluded from the faithfulness denominator.

## Per-question results

| Case | Faithfulness | Relevance | Citation accuracy | Completeness | Key-fact coverage | Main finding |
|---|---:|---:|---:|---:|---:|---|
| SEM-01 | 75% | 0.5 | 100% | 100% | 20% | Correctly limits the two cited risk narratives, but does not answer the requested scale or retrieve the expected Sprint 06 evidence. |
| SEM-03 | 75% | 0.5 | 75% | 75% | 20% | Actions are supported; the claim that Sprint 01 was slowest is not established by one sprint's chunk. |
| SEM-05 | 100% | 0.5 | 100% | 100% | 20% | Strong hypothesis qualification; omits quantitative exposure. |
| KW-02 | 75% | 0.5 | 75% | 75% | 80% | Work-item context is grounded; misses defect-severity context and leaves synthetic interpretation unmarked. |
| KW-03 | 100% | 1.0 | 100% | 100% | 100% | Direct, well-supported control advice. |
| KW-05 | 100% | 0.5 | 100% | 100% | 50% | Correct controls, but the requested risk context lacks its numeric exposure. |
| MUL-02 | 75% | 1.0 | 75% | 75% | 71% | Strong causal caution; cited chunks do not support the stated spillover counts. |
| HIS-01 | 100% | 1.0 | 100% | 100% | 50% | Strong playbook/control answer; omits part of the requested diagnostic sequence. |
| HIS-02 | 66.67% | 0.5 | 66.67% | 66.67% | 0% | Repeated wording supports a theme, not proven consistent flow improvement or the expected readiness lesson. |
| HIS-05 | 100% | 1.0 | 100% | 100% | 40% | Appropriate no-blame experiment; omits the expected quality/spillover figures. |

Representative success: **KW-03** ties PAY-1157's readiness, refinement, escalation, and ownership advice directly to `DEL-TTN-06-04` and `RISK-TTN-06-03`.

Representative evidence limitation: **MUL-02** correctly preserves causal uncertainty, but its citations `DEL-PHX-03-04` and `DEL-PHX-05-04` are Follow-through chunks, not the Delivery interpretation chunks containing spillover figures.

## B. End-to-end task effectiveness

The end-to-end denominator is all 20 answerable Hybrid questions, rather than only delivered answers.

| Outcome | Count | Rate |
|---|---:|---:|
| Successful ANSWERED response | 10 | 50% |
| Unexpected refusal | 5 | 25% |
| Citation validation error | 5 | 25% |
| Assessment error | 0 | 0% |

All 10 successful answers were assessable. The other 10 answerable questions did not provide a usable answer, so they receive no fabricated faithfulness or relevance score. Consequently, the conditional quality figures above must not be interpreted as quality over all answerable tasks.

## Quality-target comparison and limitations

No numeric quality targets were found in the inspected repository. Against the workflow's stated requirements, the review found that responses generally use approved evidence and citations, but relevance and expected-key-fact coverage are limited by omitted metrics and retrieval selection. Synthetic hypotheses/recommendations are not consistently labeled as synthetic. Structural citation validation is not treated as factual citation accuracy.

The claim-level records, exact cited-section mappings, and per-question limitations are available in `qualitative_assessment.csv`. This AI-assisted assessment is subject to judgment in claim segmentation and materiality; it does not establish human preference, external factual correctness, or causal validity beyond the supplied corpus evidence.
