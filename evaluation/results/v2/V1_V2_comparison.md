# AgilePulse V1–V2 Evaluation Comparison

V1 Hybrid rankings were reconstructed offline from returned dense/BM25 lists using RRF k=60. V2 uses server-returned `final_rankings` as the authoritative ordering; V2 Hybrid rankings are not reconstructed by this harness.

## Metric comparison

| Scope | Metric | V1 | V2 | Absolute change | Unit |
|---|---|---:|---:|---:|---|
| baseline_dense | recall_at_5 | 0.625 | 0.625 | 0.0 | percentage_points |
| baseline_dense | hit_rate_at_5 | 0.75 | 0.75 | 0.0 | percentage_points |
| baseline_dense | mrr_at_5 | 0.75 | 0.75 | 0.0 | percentage_points |
| baseline_dense | answerable_question_response_rate | 0.75 | 0.75 | 0.0 | percentage_points |
| baseline_dense | unexpected_refusals | 1 | 1 | 0 | count |
| baseline_dense | assessment_errors | 0 | 0 | 0 | count |
| baseline_dense | citation_validation_errors | 0 | 0 | 0 | count |
| baseline_dense | structural_citation_validation_pass_rate | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_dense | refusal_accuracy | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_dense | technical_success_rate | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_dense | mean_latency_seconds | 7.1022434 | 7.8787378 | 0.7764943999999998 | seconds |
| baseline_dense | median_latency_seconds | 7.534263 | 8.67062 | 1.1363569999999994 | seconds |
| baseline_dense | p95_latency_seconds | 8.725299 | 9.998602 | 1.2733030000000003 | seconds |
| baseline_bm25 | recall_at_5 | 0.4375 | 0.4375 | 0.0 | percentage_points |
| baseline_bm25 | hit_rate_at_5 | 0.75 | 0.75 | 0.0 | percentage_points |
| baseline_bm25 | mrr_at_5 | 0.4375 | 0.4375 | 0.0 | percentage_points |
| baseline_bm25 | answerable_question_response_rate | 0.25 | 0.25 | 0.0 | percentage_points |
| baseline_bm25 | unexpected_refusals | 0 | 2 | 2 | count |
| baseline_bm25 | assessment_errors | 2 | 0 | -2 | count |
| baseline_bm25 | citation_validation_errors | 1 | 1 | 0 | count |
| baseline_bm25 | structural_citation_validation_pass_rate | 0.5 | 0.5 | 0.0 | percentage_points |
| baseline_bm25 | refusal_accuracy | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_bm25 | technical_success_rate | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_bm25 | mean_latency_seconds | 5.85556 | 6.3615886 | 0.5060286000000005 | seconds |
| baseline_bm25 | median_latency_seconds | 5.06056 | 5.915839 | 0.8552790000000003 | seconds |
| baseline_bm25 | p95_latency_seconds | 8.43681 | 8.342325 | -0.09448499999999882 | seconds |
| baseline_hybrid | recall_at_5 | 0.4375 | 0.5625 | 12.5 | percentage_points |
| baseline_hybrid | hit_rate_at_5 | 0.75 | 0.75 | 0.0 | percentage_points |
| baseline_hybrid | mrr_at_5 | 0.5 | 0.5 | 0.0 | percentage_points |
| baseline_hybrid | answerable_question_response_rate | 0.5 | 0.5 | 0.0 | percentage_points |
| baseline_hybrid | unexpected_refusals | 1 | 1 | 0 | count |
| baseline_hybrid | assessment_errors | 1 | 0 | -1 | count |
| baseline_hybrid | citation_validation_errors | 0 | 1 | 1 | count |
| baseline_hybrid | structural_citation_validation_pass_rate | 1.0 | 0.6666666666666666 | -33.333333333333336 | percentage_points |
| baseline_hybrid | refusal_accuracy | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_hybrid | technical_success_rate | 1.0 | 1.0 | 0.0 | percentage_points |
| baseline_hybrid | mean_latency_seconds | 6.324925 | 6.7968992 | 0.4719742 | seconds |
| baseline_hybrid | median_latency_seconds | 5.272571 | 7.588084 | 2.315513 | seconds |
| baseline_hybrid | p95_latency_seconds | 8.663241 | 8.350517 | -0.31272399999999934 | seconds |
| comprehensive_hybrid | recall_at_5 | 0.49083333333333334 | 0.5716666666666667 | 8.083333333333332 | percentage_points |
| comprehensive_hybrid | hit_rate_at_5 | 0.8 | 0.8 | 0.0 | percentage_points |
| comprehensive_hybrid | mrr_at_5 | 0.5283333333333333 | 0.5725 | 4.416666666666669 | percentage_points |
| comprehensive_hybrid | answerable_question_response_rate | 0.45 | 0.5 | 4.999999999999999 | percentage_points |
| comprehensive_hybrid | unexpected_refusals | 5 | 5 | 0 | count |
| comprehensive_hybrid | assessment_errors | 3 | 0 | -3 | count |
| comprehensive_hybrid | citation_validation_errors | 3 | 5 | 2 | count |
| comprehensive_hybrid | structural_citation_validation_pass_rate | 0.75 | 0.6666666666666666 | -8.333333333333337 | percentage_points |
| comprehensive_hybrid | refusal_accuracy | 1.0 | 1.0 | 0.0 | percentage_points |
| comprehensive_hybrid | technical_success_rate | 1.0 | 1.0 | 0.0 | percentage_points |
| comprehensive_hybrid | mean_latency_seconds | 6.45433276 | 6.4747182 | 0.020385440000000088 | seconds |
| comprehensive_hybrid | median_latency_seconds | 5.654783 | 6.679852 | 1.0250690000000002 | seconds |
| comprehensive_hybrid | p95_latency_seconds | 8.663241 | 8.808465 | 0.14522400000000069 | seconds |

## V1 failure follow-up

| Run | V1 outcome | V2 outcome |
|---|---|---|
| SEM-01::bm25 | assessment_error | unexpected_refusal |
| KW-01::bm25 | citation_validation_error | citation_validation_error |
| MUL-01::bm25 | assessment_error | unexpected_refusal |
| SEM-05::hybrid | citation_validation_error | successful_answer |
| KW-04::hybrid | citation_validation_error | citation_validation_error |
| MUL-01::hybrid | assessment_error | unexpected_refusal |
| MUL-04::hybrid | assessment_error | unexpected_refusal |
| HIS-02::hybrid | assessment_error | successful_answer |
| HIS-04::hybrid | citation_validation_error | citation_validation_error |

## Individual outcome changes

| Run | V1 outcome | V2 outcome |
|---|---|---|
| SEM-01::bm25 | assessment_error | unexpected_refusal |
| MUL-01::bm25 | assessment_error | unexpected_refusal |
| SEM-01::hybrid | unexpected_refusal | successful_answer |
| SEM-04::hybrid | unexpected_refusal | citation_validation_error |
| SEM-05::hybrid | citation_validation_error | successful_answer |
| KW-01::hybrid | successful_answer | citation_validation_error |
| MUL-01::hybrid | assessment_error | unexpected_refusal |
| MUL-02::hybrid | unexpected_refusal | successful_answer |
| MUL-04::hybrid | assessment_error | unexpected_refusal |
| MUL-05::hybrid | successful_answer | unexpected_refusal |
| HIS-02::hybrid | assessment_error | successful_answer |
| HIS-03::hybrid | successful_answer | citation_validation_error |

## Hybrid outcomes by category

| Category | V1 answers | V2 answers | V1 unexpected refusals | V2 unexpected refusals | V1 assessment errors | V2 assessment errors | V2 citation validation errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| exact_keyword_or_work_item_retrieval | 4 | 3 | 0 | 0 | 0 | 0 | 2 |
| historical_lessons_and_recommendations | 3 | 3 | 0 | 0 | 1 | 0 | 2 |
| multi_document_analysis | 1 | 1 | 2 | 4 | 2 | 0 | 0 |
| semantic_retrieval | 1 | 3 | 3 | 1 | 0 | 0 | 1 |
| unsupported_refusal | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Hybrid individual test cases

| Test case | Category | V1 outcome | V2 outcome | V2 Recall@5 | V2 Hit Rate@5 | V2 MRR@5 |
|---|---|---|---|---:|---:|---:|
| HIS-01 | historical_lessons_and_recommendations | successful_answer | successful_answer | 0.5 | 1.0 | 1.0 |
| HIS-02 | historical_lessons_and_recommendations | assessment_error | successful_answer | 0.6 | 1.0 | 1.0 |
| HIS-03 | historical_lessons_and_recommendations | successful_answer | citation_validation_error | 0.0 | 0.0 | 0.0 |
| HIS-04 | historical_lessons_and_recommendations | citation_validation_error | citation_validation_error | 1.0 | 1.0 | 1.0 |
| HIS-05 | historical_lessons_and_recommendations | successful_answer | successful_answer | 1.0 | 1.0 | 1.0 |
| KW-01 | exact_keyword_or_work_item_retrieval | successful_answer | citation_validation_error | 1.0 | 1.0 | 0.5 |
| KW-02 | exact_keyword_or_work_item_retrieval | successful_answer | successful_answer | 1.0 | 1.0 | 1.0 |
| KW-03 | exact_keyword_or_work_item_retrieval | successful_answer | successful_answer | 1.0 | 1.0 | 0.5 |
| KW-04 | exact_keyword_or_work_item_retrieval | citation_validation_error | citation_validation_error | 1.0 | 1.0 | 0.5 |
| KW-05 | exact_keyword_or_work_item_retrieval | successful_answer | successful_answer | 0.5 | 1.0 | 0.5 |
| MUL-01 | multi_document_analysis | assessment_error | unexpected_refusal | 0.75 | 1.0 | 0.5 |
| MUL-02 | multi_document_analysis | unexpected_refusal | successful_answer | 0.5 | 1.0 | 1.0 |
| MUL-03 | multi_document_analysis | unexpected_refusal | unexpected_refusal | 0.25 | 1.0 | 0.25 |
| MUL-04 | multi_document_analysis | assessment_error | unexpected_refusal | 0.5 | 1.0 | 1.0 |
| MUL-05 | multi_document_analysis | successful_answer | unexpected_refusal | 0.3333333333333333 | 1.0 | 1.0 |
| REF-01 | unsupported_refusal | valid_refusal | valid_refusal |  |  |  |
| REF-02 | unsupported_refusal | valid_refusal | valid_refusal |  |  |  |
| REF-03 | unsupported_refusal | valid_refusal | valid_refusal |  |  |  |
| REF-04 | unsupported_refusal | valid_refusal | valid_refusal |  |  |  |
| REF-05 | unsupported_refusal | valid_refusal | valid_refusal |  |  |  |
| SEM-01 | semantic_retrieval | unexpected_refusal | successful_answer | 0.0 | 0.0 | 0.0 |
| SEM-02 | semantic_retrieval | unexpected_refusal | unexpected_refusal | 0.5 | 1.0 | 0.2 |
| SEM-03 | semantic_retrieval | successful_answer | successful_answer | 0.0 | 0.0 | 0.0 |
| SEM-04 | semantic_retrieval | unexpected_refusal | citation_validation_error | 0.0 | 0.0 | 0.0 |
| SEM-05 | semantic_retrieval | citation_validation_error | successful_answer | 1.0 | 1.0 | 0.5 |

## V2 diversity and citation normalization observations

- Final-evidence unique document count (25 Hybrid runs): min 5, mean 5.00, max 5.
- Unique documents before diversity selection: min 11, mean 17.68, max 27; after selection: min 5, mean 5.00, max 5; skipped chunks: min 0, mean 1.16, max 6.
- Generation citation normalizations: total 0, affected runs 0/25.
- Assessment citation normalizations: total 0, affected runs 0/25.
- All V2 responses supplied the requested diagnostic fields; absence was not imputed.

## Pending qualitative assessment

Faithfulness, semantic relevance, factual answer correctness, factual citation accuracy, and citation entailment/completeness remain unassessed. Structural citation validation is not evidence of factual citation accuracy.
