# AgilePulse implementation guide

## Source of truth

[requirements.md](requirements.md) is the governing product, data, metric, validation, and acceptance specification. This guide records how the application implements that specification.

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[Streamlit two-tab UI]
    UI -->|Delivery Dashboard| V[metrics.py validation]
    V -->|rejected| E[Actionable upload error]
    V -->|prepared participation rows| F[Shared filters]
    F --> SM[Sprint metrics]
    F --> PM[Period and snapshot metrics]
    SM --> C[Plotly delivery charts]
    PM --> C
    PM --> I[Rule-based insights]
    F --> D[Detail table and CSV download]
    UI -->|Ask AgilePulse| RC[rag_client.py]
    RC -->|Independent Hybrid request| RAG[n8n RAG webhook]
    RAG --> PR[Pinecone retrieval and backend generation]
    RAG -->|V2 response diagnostics| RI[rag_insights.py]
    RI --> UI
    T[tests/test_metrics.py] --> V
    T --> SM
    T --> PM
```

## Implementation decisions

- `metrics.py` is independent of Streamlit. It loads the CSV, enforces the 24-column contract, normalises whitespace and Yes/No flags, validates numeric/date consistency, and provides calculation functions.
- `app.py` only renders the interactive experience: upload, resettable filters, charts, KPIs, warnings, tables, and download.
- The application uses two top-level tabs. **Delivery Dashboard** is the CSV-only workspace; **Ask AgilePulse** is an independent RAG workspace and is available even with no upload or an invalid upload.
- `rag_client.py` posts independent Hybrid requests to the n8n webhook and retains V2 response fields without changing retrieval behaviour. `rag_insights.py` converts optional diagnostics into presentation-ready values while preserving missing data as unavailable.
- Assistant history is local Streamlit session display state only. Each question remains a separate backend request; the backend is not given conversational memory.
- Team, sprint, sprint-end-date, work type, priority, and epic filters scope all metric sections. Status deliberately scopes only snapshot and detail presentations.
- Date filtering uses sprint end-date inclusion, as required.
- Completion requires both `completed_in_sprint = Yes` and a completion date within that participation row's sprint. Rows that violate this are clearly warned about and excluded from delivered measures.
- Unique-item metrics use the latest selected completion (period flow) or latest selected snapshot per team and issue (WIP/status/category allocation). Historical trends keep their sprint snapshots separate.

## Delivery dashboard coverage

The dashboard includes all Must metrics (M01, M02, M03, M05, M06, M07, M10, M16) and the requested Should metrics: scope change, WIP and aging, defect severity, blocked items/duration, dependencies, work type, and concise rule-based insights.

## Ask AgilePulse and RAG Insights

The assistant uses the independently indexed synthetic Agile knowledge corpus, not newly uploaded dashboard data. Its response view displays a response status, Hybrid strategy, application latency, grounded answer, limitations, and resolved source cards.

The collapsed **RAG Insights** panel renders the actual optional V2 response fields when present:

- Retrieval overview metrics: Dense candidates, BM25 candidates, unique candidates, final evidence, unique documents after selection, approved evidence, and cited sources.
- A compact Plotly retrieval-flow chart that separates parallel Dense/BM25 retrieval from candidate fusion, evidence selection, approval, and answer grounding.
- A final-evidence table: final/original rank, document/chunk ID, team, sprint, Dense/BM25 rank, RRF score, plus approved/cited indicators.
- Guardrails: evidence sufficiency, assessment validity, structural citation validation, document diversity, and assessment/generation citation-normalisation counts.
- Available Pinecone usage: API requests, read units, embedding tokens, and egress KB.
- A collapsed developer diagnostics control containing the raw response.

Null or missing optional fields appear as `N/A`; no statistic is inferred. Structural citation validation checks response citation structure only and is not factual accuracy, faithfulness, or citation entailment. Pinecone usage is not total model usage or a cost estimate.

### Diagnostics are not evaluation scores

RAG Insights describe one request. Aggregate evaluation metrics are produced offline from the fixed evaluation dataset and saved under `evaluation/results/v2/`. These include retrieval metrics, latency, response outcomes, and a separate AI-assisted qualitative assessment. Do not represent an in-app citation-validation indicator as a quality score or as evidence that an answer is factually correct.

## Verification

Run:

```powershell
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

The tests validate supplied M02 benchmark values, unique composite keys, snapshot WIP semantics, invalid-flag handling, RAG client normalisation, evaluation helpers, and RAG Insights transformations. The dashboard must be manually checked with the included synthetic CSV as well as a malformed CSV before release. The assistant must also be checked for ANSWERED, REFUSED, and validation-error response states.

## Known limitations and deferred scope

The dashboard does not infer removed scope, active-versus-waiting time, deployments, incidents, individual productivity, capacity, or production financial performance. The application has no persistent storage, authentication, or Jira/Azure DevOps integration. The assistant depends on a separately operated n8n RAG webhook; this repository does not alter its retrieval logic, prompts, workflow, or corpus. These omissions and boundaries are intentional.
