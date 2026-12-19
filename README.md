# AgilePulse – Delivery Intelligence Dashboard

AgilePulse is a locally runnable Streamlit application with two clearly separated workspaces:

- **Delivery Dashboard** analyses an uploaded Agile delivery CSV for predictability, flow, quality, work allocation, and delivery-risk signals.
- **Ask AgilePulse** is a RAG-powered delivery assistant. It searches an independently indexed, synthetic knowledge base covering Phoenix, Titan, and Nova across six sprints. It does **not** analyse the uploaded CSV, dashboard filters, or conversation history.

![Original AgilePulse dashboard wireframe](docs/agilepulse-wireframe.png)

> The repository currently contains this original wireframe, not a current application screenshot. See the publication checklist below for the outstanding screenshot capture.

## Run locally

Install dependencies in a working Python environment:

```powershell
python -m pip install -r requirements.txt
```

Start the application:

```powershell
python -m streamlit run app.py
```

Open the local address Streamlit prints, usually `http://localhost:8501`.

The **Delivery Dashboard** begins with an empty upload state. `agile_delivery_data.csv` is a synthetic example for testing and is not auto-loaded.

## Using Ask AgilePulse

Open the **Ask AgilePulse** tab at any time; it is available with no CSV, and remains separate from uploaded data.

Each submission is an independent Hybrid RAG request. Conversation history is retained only in the local Streamlit session for display; it is not backend conversational memory. The application sends this request shape to the configured n8n webhook:

```json
{"question": "User question", "retrieval_mode": "hybrid"}
```

Configuration is optional for development because the client defaults to a local endpoint:

```powershell
$env:AGILEPULSE_RAG_URL = "http://localhost:5678/webhook/agilepulse-rag"
$env:AGILEPULSE_RAG_TIMEOUT = "60"
```

No API credentials are stored or displayed by the application.

### Response presentation

Each response provides:

- Response status, retrieval strategy, and end-to-end application latency.
- A grounded **AI Delivery Insight**, evidence limitations, and structured resolved-source cards (title, team, sprint, section, document ID, and chunk ID when supplied).
- A collapsed **RAG Insights** panel with per-response retrieval counts, a retrieval-flow visualisation, final evidence rankings, AI guardrail indicators, and available Pinecone usage statistics.
- A collapsed developer-diagnostics control containing the raw response for troubleshooting.

The insights panel uses only fields returned by that response. Missing values are shown as `N/A`; the app does not invent counts or scores. Structural citation validation is an identifier/format check only—it is not factual citation accuracy or faithfulness. Pinecone usage values are retrieval-response statistics, not total OpenAI token usage or total cost.

## Delivery dashboard data and metric conventions

All 24 columns defined in [docs/requirements.md](docs/requirements.md) are required. The application rejects missing fields, duplicate `issue_id + sprint` keys, unreadable required dates, invalid Yes/No flags, negative points/durations, and invalid sprint chronology. Blank start and completion dates are accepted for unfinished work.

- Sprint metrics use participation rows for each team and sprint.
- Throughput, cycle time, lead time, and defect ratio use one latest selected completion per issue.
- WIP and status use one latest selected snapshot per team and issue.
- Status filtering applies only to detail and snapshot views, so it cannot inflate predictability by removing unfinished commitments.
- Velocity remains team-specific. When more than one team is selected, the dashboard shows a team breakdown instead of a combined velocity KPI.

## Diagnostics versus evaluation metrics

RAG Insights are **per-response operational diagnostics**. Dense/BM25 candidates, final evidence, approved evidence, source citations, rankings, guardrails, and usage describe one request only.

They are not aggregate system-quality metrics. Offline V2 evaluation and qualitative assessment artifacts live under [`evaluation/results/v2/`](evaluation/results/v2/), including retrieval coverage, latency summaries, response outcomes, and the AI-assisted qualitative review. Those artifacts should not be interpreted as live dashboard measurements. In particular, structural citation validation does not establish factual citation accuracy.

## Tests

Run the complete suite:

```powershell
python -m unittest discover -s tests -v
```

The tests cover delivery metrics and CSV validation, the RAG client, V2 diagnostic normalisation, retrieval/evaluation utilities, and RAG Insights transformations.

## Documentation and publication checklist

See [docs/BUILD_GUIDE.md](docs/BUILD_GUIDE.md) for architecture, assistant UX, diagnostics, and release guidance.

Before GitHub publication:

- Capture current screenshots for both top-level tabs and save them under `docs/images/`.
- Confirm `.venv/`, `.venv_backup/`, local caches, and secrets remain excluded from Git.
- Confirm the n8n workflow export contains no embedded credentials; credential references are acceptable only if they do not reveal secret values.
- Run the complete test suite and manually verify dashboard upload/error states plus ANSWERED, REFUSED, and validation-error assistant responses.
