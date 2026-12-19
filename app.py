"""AgilePulse Streamlit user interface."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import pandas as pd
import plotly.express as px
import streamlit as st

from metrics import DataValidationError, apply_metric_filters, distribution, duration_trends, load_delivery_data, period_kpis, risk_insights, snapshot_metrics, sprint_metrics
from rag_client import MAX_QUESTION_LENGTH, RagClient, RagClientError, RagResponse
from rag_insights import display_value, guardrail_values, ranking_rows, response_status_label, retrieval_overview, usage_values

st.set_page_config(page_title="AgilePulse – Delivery Intelligence Dashboard", page_icon="◈", layout="wide")
ROOT = Path(__file__).parent
TEAM_COLORS = {"Phoenix": "#177E89", "Titan": "#534B62", "Nova": "#F28F3B"}


def styles() -> None:
    st.markdown("""<style>
    .stApp { background: #F6F8FB; color: #132238; }
    [data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E2E8F0; }
    .block-container { padding-top: 1.8rem; padding-bottom: 2.5rem; max-width: 1500px; }
    [data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 1rem; }
    [data-testid="stMetricValue"] { font-size: clamp(.92rem, 1.25vw, 1.35rem); line-height: 1.25; white-space: normal; overflow: visible; text-overflow: clip; }
    [data-testid="stMetricLabel"] { white-space: normal; }
    .dataset-note { color: #5D6B7E; font-size: .9rem; }.empty-state { background: #FFFFFF; border: 1px dashed #AAB8C7; border-radius: 16px; padding: 3.8rem 2rem; text-align: center; margin-top: 1.5rem; }
    .section-note { color: #607083; margin-top: -.5rem; margin-bottom: .7rem; }</style>""", unsafe_allow_html=True)


SUGGESTED_QUESTIONS = [
    "Which sprint showed the strongest signs of delivery friction, and what evidence supports that?",
    "What recurring dependencies should Nova address before the next sprint?",
    "What lessons should Titan apply after its payment-delivery risks?",
    "Which Phoenix work items were affected by cross-team handoffs?",
]


def _citation_identifier(citation: Any, position: int) -> str:
    if isinstance(citation, Mapping):
        for field in ("document_id", "id", "citation_id", "source_id"):
            value = citation.get(field)
            if value not in (None, ""):
                return str(value)
    if isinstance(citation, str) and citation.strip():
        return citation.strip()
    return f"Source {position}"


def _render_legacy_rag_response(response: RagResponse) -> None:
    st.caption(f"Hybrid retrieval · End-to-end API latency: {response.latency_ms:,.0f} ms")
    if response.status == "REFUSED":
        st.info("The assistant could not provide a grounded answer from the available knowledge base.")
    elif response.status in {"ASSESSMENT_ERROR", "VALIDATION_ERROR"}:
        st.warning("The assistant could not provide a verified grounded answer for this question.")
    else:
        st.success("Grounded answer")

    if response.answer:
        # unsafe_allow_html remains disabled so model-generated content is rendered safely.
        st.markdown(response.answer, unsafe_allow_html=False)
    elif response.status == "ANSWERED":
        st.warning("The assistant reported an answer but returned no answer text.")

    if response.limitations:
        st.warning("Evidence limitations: " + " ".join(response.limitations))
    if response.citation_validation_passed is False:
        validation_message = response.validation_error or "Citation validation did not pass."
        st.warning(f"Citation validation: {validation_message}")
    elif response.validation_error:
        st.caption(f"Citation validation note: {response.validation_error}")

    if response.citations:
        labels = ", ".join(_citation_identifier(citation, index) for index, citation in enumerate(response.citations, start=1))
        st.caption(f"Citations returned: {labels}")
        with st.expander(f"Sources ({len(response.citations)})", expanded=False):
            for index, citation in enumerate(response.citations, start=1):
                st.code(_citation_identifier(citation, index), language=None)
                if isinstance(citation, Mapping):
                    st.json(dict(citation))
                else:
                    st.write(str(citation))
    else:
        st.caption("No source citations were returned for this response.")

    with st.expander("Retrieval diagnostics", expanded=False):
        diagnostics = {
            "retrieval_strategy": response.retrieval_mode,
            "status": response.status,
            "evidence_count": response.evidence_count,
            "citation_validation_passed": response.citation_validation_passed,
            "usage": response.usage,
            "rankings": response.rankings,
            "latency_ms": round(response.latency_ms, 1),
        }
        st.json(diagnostics)


def _render_metric_cards(metrics: list[dict[str, Any]], columns: int) -> None:
    cards = st.columns(columns)
    for index, metric in enumerate(metrics):
        with cards[index % columns]:
            suffix = metric.get("suffix", "")
            st.metric(metric["label"], f"{display_value(metric.get('value'), metric.get('digits', 0))}{suffix}")


def _render_sources(response: RagResponse) -> None:
    if not response.citations:
        st.caption("No source citations were returned for this response.")
        return
    with st.expander(f"Resolved sources ({len(response.citations)})", expanded=False):
        for index, citation in enumerate(response.citations, start=1):
            if not isinstance(citation, Mapping):
                st.info(f"Source {index}: structured source metadata was not returned.")
                continue
            with st.container(border=True):
                source_id = citation.get("citation_id") or citation.get("document_id") or f"Source {index}"
                st.markdown(f"**{source_id} · {citation.get('title') or 'Untitled source'}**")
                st.caption(" · ".join([
                    f"Team: {citation.get('team') or 'N/A'}", f"Sprint: {citation.get('sprint') or 'N/A'}",
                    f"Section: {citation.get('section') or 'N/A'}", f"Document ID: {citation.get('document_id') or 'N/A'}",
                    f"Chunk ID: {citation.get('chunk_id') or 'N/A'}",
                ]))


def _render_rag_insights(response: RagResponse) -> None:
    with st.expander("RAG Insights", expanded=False):
        st.subheader("Retrieval overview")
        overview = retrieval_overview(response)
        _render_metric_cards(overview[:4], 4)
        _render_metric_cards(overview[4:], 3)

        chart_rows = [item for item in overview if item["value"] is not None]
        if chart_rows:
            chart_data = pd.DataFrame(chart_rows)
            fig = px.bar(chart_data, x="value", y="label", color="stage", orientation="h", text="value", title="Retrieval flow: parallel branches to selected evidence", color_discrete_map={"Parallel retrieval": "#177E89", "Candidate fusion": "#534B62", "Evidence selection": "#11A6A1", "Evidence approval": "#75869A", "Answer grounding": "#F28F3B"})
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(height=300, yaxis={"categoryorder": "array", "categoryarray": list(reversed(chart_data["label"].tolist()))})
            st.plotly_chart(chart_layout(fig), width="stretch")
        else:
            st.info("Retrieval count diagnostics were not returned for this response.")

        st.subheader("Evidence ranking")
        rows = ranking_rows(response)
        if rows:
            table = pd.DataFrame(rows)
            for column in ("Final rank", "Original rank", "Dense rank", "BM25 rank"):
                table[column] = table[column].map(lambda value: "—" if pd.isna(value) else value)
            table["RRF score"] = table["RRF score"].map(lambda value: "—" if pd.isna(value) else f"{value:.6f}")
            st.dataframe(
                table,
                width="stretch",
                hide_index=True,
                column_config={
                    "Document ID": st.column_config.TextColumn("Document ID", width="medium"),
                    "Chunk ID": st.column_config.TextColumn("Chunk ID", width="medium"),
                    "Sprint": st.column_config.TextColumn("Sprint", width="small"),
                    "RRF score": st.column_config.TextColumn("RRF score", width="small"),
                },
            )
        else:
            st.info("Final evidence rankings were not returned for this response.")

        st.subheader("AI guardrails")
        _render_metric_cards(guardrail_values(response), 3)
        st.caption("Structural citation validation checks identifiers and format only; it is not factual citation accuracy or faithfulness.")

        st.subheader("Resource consumption")
        _render_metric_cards(usage_values(response), 4)
        st.caption("Usage reflects available Pinecone retrieval response statistics only. It is not total OpenAI token usage or total monetary cost.")

        # Streamlit does not permit nested expanders; this control remains collapsed by default within RAG Insights.
        if st.toggle("Developer diagnostics", value=False, key=f"rag_diagnostics_{id(response)}"):
            st.json(dict(response.raw_payload))


def _render_rag_response(response: RagResponse) -> None:
    status_label, presentation = response_status_label(response.status)
    status, strategy, latency = st.columns(3)
    status.metric("Response status", status_label)
    strategy.metric("Retrieval strategy", response.retrieval_mode.upper() or "N/A")
    latency.metric("End-to-end latency", f"{response.latency_ms:,.0f} ms")
    if presentation == "success":
        st.success("Grounded response returned")
    elif presentation == "info":
        st.info("The assistant could not provide a grounded answer from the available knowledge base.")
    else:
        st.warning("The assistant could not provide a verified grounded answer for this question.")

    st.subheader("AI Delivery Insight")
    if response.answer:
        # Model-generated content is always rendered without unsafe HTML.
        st.markdown(response.answer, unsafe_allow_html=False)
    elif response.status == "ANSWERED":
        st.warning("The assistant reported an answer but returned no answer text.")
    if response.limitations:
        st.warning("**Evidence limitations**\n\n" + "\n".join(f"- {item}" for item in response.limitations))
    if response.citation_validation_passed is False:
        st.warning(f"Citation validation: {response.validation_error or 'Citation validation did not pass.'}")
    elif response.validation_error:
        st.info(f"Citation validation note: {response.validation_error}")
    _render_sources(response)
    _render_rag_insights(response)


def assistant_section() -> None:
    """Render the independent, corpus-backed RAG assistant and session history."""
    st.header("Ask AgilePulse – AI Delivery Assistant")
    st.caption("Ask delivery questions using Hybrid retrieval. This assistant searches an independently indexed, synthetic Agile delivery knowledge base for the Phoenix, Titan, and Nova squads across six sprints. It does not analyse a newly uploaded CSV or use dashboard filters.")
    st.caption("Each submission is an independent RAG request. Conversation history is stored only in this browser session and is not conversational memory for the backend.")
    st.caption("Synthetic hypotheses and evidence limitations are shown with each response when supplied by the RAG service.")

    st.session_state.setdefault("rag_history", [])
    controls, clear_control = st.columns([5, 1])
    with controls:
        st.markdown("**Suggested questions**")
        suggestion_columns = st.columns(2)
        for index, suggestion in enumerate(SUGGESTED_QUESTIONS):
            with suggestion_columns[index % 2]:
                if st.button(suggestion, key=f"rag_suggestion_{index}", width="stretch"):
                    st.session_state["rag_question"] = suggestion
                    st.rerun()
    with clear_control:
        st.caption(" ")
        if st.button("Clear Conversation", key="clear_rag_conversation", width="stretch"):
            st.session_state["rag_history"] = []
            st.session_state["rag_question"] = ""
            st.rerun()

    with st.form("rag_question_form", clear_on_submit=False):
        question = st.text_area(
            "Ask a delivery question",
            key="rag_question",
            max_chars=MAX_QUESTION_LENGTH,
            placeholder="For example: What dependency pattern affected Titan's delivery flow?",
            help=f"Questions are sent independently to the RAG service. Maximum {MAX_QUESTION_LENGTH:,} characters.",
        )
        submitted = st.form_submit_button("Ask AI Delivery Assistant", width="stretch")

    if submitted:
        if not question or not question.strip():
            st.warning("Enter a question before asking the AI Delivery Assistant.")
        elif len(question.strip()) > MAX_QUESTION_LENGTH:
            st.warning(f"Questions must be {MAX_QUESTION_LENGTH:,} characters or fewer.")
        else:
            with st.spinner("Retrieving grounded delivery evidence..."):
                try:
                    response = RagClient().ask(question)
                except ValueError as error:
                    st.warning(str(error))
                except RagClientError as error:
                    st.error(str(error))
                else:
                    st.session_state["rag_history"].append(response)

    history: list[RagResponse] = st.session_state["rag_history"]
    if history:
        st.subheader("Conversation history")
        st.caption("These entries are a local session history. They are displayed together, but every question was sent as a separate, stateless backend request.")
        for index, response in enumerate(reversed(history), start=1):
            st.markdown(f"#### Question {len(history) - index + 1}")
            st.code(response.question, language=None)
            _render_rag_response(response)
            if index < len(history):
                st.divider()


def fmt(value: float | int | None, suffix: str = "", digits: int = 1) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{value:,.{digits}f}{suffix}" if isinstance(value, float) else f"{value:,}{suffix}"


def chart_layout(fig):
    fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", margin=dict(l=12, r=12, t=52, b=12), legend_title_text="", hoverlabel=dict(bgcolor="#FFFFFF"))
    fig.update_xaxes(gridcolor="#E8EDF3"); fig.update_yaxes(gridcolor="#E8EDF3")
    return fig


def empty_state() -> None:
    st.title("AgilePulse – Delivery Intelligence Dashboard")
    st.caption("Reliable, interactive delivery insight for startup teams.")
    st.markdown("""<div class="empty-state"><h2>Upload delivery data to begin</h2><p>This local dashboard validates your CSV before calculating predictability, flow, quality, and delivery risks.</p></div>""", unsafe_allow_html=True)
    st.info("Upload a CSV matching the AgilePulse data contract. The bundled synthetic dataset is available below for regression testing.")
    sample = ROOT / "agile_delivery_data.csv"
    if sample.exists():
        st.download_button("Download example CSV", sample.read_bytes(), "agile_delivery_data.csv", "text/csv")


def sidebar_filters(data: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    st.sidebar.header("Data and filters")
    if st.sidebar.button("Reset filters", width="stretch"):
        for key in ["team", "sprint", "issue_type", "priority", "epic", "status", "date_range"]: st.session_state.pop(key, None)
        st.rerun()
    options = {"team": sorted(data.team.unique()), "sprint": data.sort_values("sprint_start_date").sprint.drop_duplicates().tolist(), "issue_type": sorted(data.issue_type.unique()), "priority": sorted(data.priority.unique()), "epic": sorted(data.epic.unique()), "status": sorted(data.status.unique())}
    selected = {
        "team": st.sidebar.multiselect("Team", options["team"], default=options["team"], key="team"),
        "sprint": st.sidebar.multiselect("Sprint", options["sprint"], default=options["sprint"], key="sprint"),
        "issue_type": st.sidebar.multiselect("Work item type", options["issue_type"], default=options["issue_type"], key="issue_type"),
        "priority": st.sidebar.multiselect("Priority", options["priority"], default=options["priority"], key="priority"),
        "epic": st.sidebar.multiselect("Epic", options["epic"], default=options["epic"], key="epic"),
    }
    selected["date_range"] = st.sidebar.date_input("Sprint end-date range", value=(data.sprint_end_date.min().date(), data.sprint_end_date.max().date()), min_value=data.sprint_end_date.min().date(), max_value=data.sprint_end_date.max().date(), key="date_range", help="Includes rows whose sprint end date is within this range.")
    statuses = st.sidebar.multiselect("Status (detail and snapshot only)", options["status"], default=options["status"], key="status")
    if not isinstance(selected["date_range"], tuple) or len(selected["date_range"]) != 2: selected["date_range"] = (data.sprint_end_date.min().date(), data.sprint_end_date.max().date())
    return apply_metric_filters(data, selected), statuses


def kpi_overview(data: pd.DataFrame, teams: list[str]) -> None:
    kpis = period_kpis(data); completed_points = data.loc[data.is_delivered, "story_points"].sum(); one_team = len(teams) == 1
    cards = st.columns(6)
    cards[0].metric("Predictability", fmt(kpis["predictability"], "%"), help="Completed committed story points ÷ committed story points. Weighted across the selection.")
    cards[1].metric("Velocity", fmt(completed_points, " pts", 0) if one_team else "By team", help="Completed story points. Points are team-specific estimates and not a cross-team performance KPI.")
    cards[2].metric("Throughput", fmt(kpis["throughput"], " items", 0), help="Distinct issues delivered once in the selected period.")
    cards[3].metric("Avg. cycle time", fmt(kpis["average_cycle_time"], " days"), help=f"Unique completed issues; {kpis['cycle_sample']} valid duration record(s).")
    cards[4].metric("Avg. lead time", fmt(kpis["average_lead_time"], " days"), help=f"Unique completed issues; {kpis['lead_sample']} valid duration record(s).")
    cards[5].metric("Snapshot WIP", fmt(kpis["wip"], " items", 0), help="Distinct started, unfinished In Progress or In Review issues at the latest selected snapshot per team.")
    if not one_team: st.caption("Velocity is shown by team below; story points are not used to rank teams.")


def predictability_section(data: pd.DataFrame) -> pd.DataFrame:
    st.header("Delivery predictability"); st.markdown("<div class='section-note'>Sprint participation metrics. Completion requires a valid completion date inside the sprint.</div>", unsafe_allow_html=True)
    summary = sprint_metrics(data); left, right = st.columns(2)
    with left:
        fig = px.bar(summary, x="sprint", y="velocity", color="team", barmode="group", color_discrete_map=TEAM_COLORS, labels={"velocity": "Completed story points", "sprint": "Sprint"}, title="Sprint velocity by team")
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        fig = px.line(summary, x="sprint", y="predictability", color="team", markers=True, color_discrete_map=TEAM_COLORS, labels={"predictability": "Predictability (%)", "sprint": "Sprint"}, title="Commitment predictability")
        fig.add_hline(y=100, line_dash="dot", line_color="#75869A", annotation_text="100%"); st.plotly_chart(chart_layout(fig), width="stretch")
    left, right = st.columns(2)
    with left:
        fig = px.bar(summary, x="sprint", y="spillover_rate", color="team", barmode="group", color_discrete_map=TEAM_COLORS, labels={"spillover_rate": "Unfinished committed work (%)", "sprint": "Sprint"}, title="Unfinished committed work")
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        scope = summary.melt(id_vars=["team", "sprint"], value_vars=["scope_added", "noncommitted_work"], var_name="measure", value_name="items")
        scope["measure"] = scope["measure"].map({"scope_added": "Added after sprint start", "noncommitted_work": "Noncommitted work"})
        fig = px.bar(scope, x="sprint", y="items", color="measure", facet_col="team", barmode="stack", labels={"items": "Participation rows", "sprint": "Sprint"}, title="Scope change and noncommitted work")
        st.plotly_chart(chart_layout(fig), width="stretch")
    return summary


def flow_section(data: pd.DataFrame, statuses: list[str]) -> None:
    st.header("Flow"); st.markdown("<div class='section-note'>Throughput and durations use each completed issue once. Snapshot WIP uses the latest selected snapshot per team.</div>", unsafe_allow_html=True)
    summary = sprint_metrics(data); durations = duration_trends(data); left, right = st.columns(2)
    with left:
        fig = px.line(summary, x="sprint", y="throughput", color="team", markers=True, color_discrete_map=TEAM_COLORS, labels={"throughput": "Distinct delivered issues", "sprint": "Sprint"}, title="Throughput")
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        values = durations.melt(id_vars=["team", "sprint"], value_vars=["average_cycle_time", "average_lead_time"], var_name="measure", value_name="days")
        values["measure"] = values["measure"].map({"average_cycle_time": "Average cycle time", "average_lead_time": "Average lead time"})
        fig = px.line(values, x="sprint", y="days", color="measure", facet_col="team", markers=True, labels={"days": "Calendar days", "sprint": "Sprint"}, title="Completed-item durations")
        st.plotly_chart(chart_layout(fig), width="stretch")
    _, aging = snapshot_metrics(data, statuses); st.subheader("Work-item aging")
    if aging.empty: st.info("No started, unfinished In Progress or In Review items match the snapshot status filter.")
    else:
        st.caption("Calendar days from start to the latest selected team snapshot. Values over 14 days are investigation signals, not a universal threshold.")
        columns = ["issue_id", "summary", "team", "sprint", "status", "started_date", "snapshot_date", "aging_days", "dependency", "blocked"]
        st.dataframe(aging[columns], width="stretch", hide_index=True, column_config={"aging_days": st.column_config.NumberColumn("Aging (days)", format="%.1f")})


def quality_section(data: pd.DataFrame, statuses: list[str]) -> None:
    st.header("Quality and work allocation"); kpis = period_kpis(data)
    st.metric("Defect ratio", fmt(kpis["defect_ratio"], "%"), help="Distinct completed Bug issues ÷ distinct completed issues. This is not escaped-defect rate or defect density.")
    snapshot, _ = snapshot_metrics(data, statuses); severity = distribution(data[data.issue_type.eq("Bug")], "defect_severity"); work_types = distribution(data, "issue_type"); status = snapshot.groupby("status")["issue_id"].nunique().reset_index(name="issues")
    left, middle, right = st.columns(3)
    with left: st.plotly_chart(chart_layout(px.bar(severity, x="defect_severity", y="issues", title="All selected bug issues by severity", labels={"issues": "Distinct issues", "defect_severity": "Severity"}, color_discrete_sequence=["#CC4B37"])), width="stretch")
    with middle: st.plotly_chart(chart_layout(px.pie(work_types, names="issue_type", values="issues", title="Work types at latest snapshot", hole=.45)), width="stretch")
    with right: st.plotly_chart(chart_layout(px.pie(status, names="status", values="issues", title="Status at latest selected snapshot", hole=.45)), width="stretch")
    st.caption("Work type and status use one latest selected record per issue; the status filter intentionally applies here and to detail views, not sprint-health calculations.")


def risks_section(data: pd.DataFrame, summary: pd.DataFrame) -> None:
    st.header("Delivery risks and signals"); kpis = period_kpis(data); a, b, c = st.columns(3)
    a.metric("Blocked items", fmt(kpis["blocked_items"], " distinct", 0), help="Distinct issues flagged blocked in any selected sprint participation row.")
    b.metric("Blocked duration", fmt(kpis["blocked_days"], " days"), help="Total blocked_days across participation rows; assumes incremental, not cumulative, source duration.")
    average = None if not kpis["blocked_participations"] else kpis["blocked_days"] / kpis["blocked_participations"]
    c.metric("Avg. blocked duration", fmt(average, " days"), help="Blocked duration ÷ blocked participation rows.")
    left, right = st.columns(2)
    with left:
        block = data[data.is_blocked].groupby(["team", "sprint", "sprint_start_date"], as_index=False).agg(blocked_days=("blocked_days", "sum")).sort_values("sprint_start_date")
        fig = px.bar(block, x="sprint", y="blocked_days", color="team", barmode="group", color_discrete_map=TEAM_COLORS, title="Blocked duration by sprint", labels={"blocked_days": "Blocked days", "sprint": "Sprint"})
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        deps = distribution(data, "dependency"); fig = px.bar(deps, x="dependency", y="issues", title="Dependencies at latest snapshot", labels={"issues": "Distinct issues", "dependency": "Dependency"}, color_discrete_sequence=["#534B62"])
        st.plotly_chart(chart_layout(fig), width="stretch")
    st.subheader("Rule-based investigation signals")
    insights = risk_insights(data, summary)
    if insights:
        for insight in insights: st.warning(insight)
    else: st.info("No configured trend signals are present in this selection. This does not prove delivery risk is absent.")


def detail_section(data: pd.DataFrame, statuses: list[str]) -> None:
    st.header("Work-item detail"); detail = data[data.status.isin(statuses)].copy(); search = st.text_input("Search issue ID or summary")
    if search:
        term = search.casefold(); detail = detail[detail.issue_id.str.casefold().str.contains(term, na=False) | detail.summary.str.casefold().str.contains(term, na=False)]
    st.caption(f"{len(detail):,} sprint participation row(s) shown. Status filtering applies here only and does not alter sprint metric denominators.")
    columns = ["issue_id", "summary", "team", "epic", "issue_type", "priority", "sprint", "story_points", "status", "committed_at_start", "completed_in_sprint", "blocked", "blocked_days", "spillover", "dependency", "started_date", "completed_date"]
    detail = detail.sort_values(["sprint_start_date", "team", "issue_id"])
    st.dataframe(detail[columns], width="stretch", hide_index=True)
    st.download_button("Download current detail view", detail.to_csv(index=False).encode("utf-8"), "agilepulse_filtered_detail.csv", "text/csv")


def dashboard(data: pd.DataFrame, source_name: str, warnings: list[str]) -> None:
    selected, statuses = sidebar_filters(data)
    if selected.empty:
        st.title("AgilePulse – Delivery Intelligence Dashboard"); st.warning("No participation rows match the selected filters. Reset or broaden the filters."); return
    st.title("AgilePulse – Delivery Intelligence Dashboard")
    snapshots = selected.snapshot_date.dt.strftime("%d %b %Y").unique()
    st.markdown(f"<div class='dataset-note'>Source: <b>{source_name}</b> · Selected sprint end dates: <b>{selected.sprint_end_date.min():%d %b %Y}–{selected.sprint_end_date.max():%d %b %Y}</b> · Snapshot date(s): <b>{', '.join(snapshots)}</b></div>", unsafe_allow_html=True)
    for warning in warnings: st.warning(warning)
    kpi_overview(selected, sorted(selected.team.unique())); summary = predictability_section(selected); flow_section(selected, statuses); quality_section(selected, statuses); risks_section(selected, summary); detail_section(selected, statuses)


def _legacy_main() -> None:
    styles(); uploaded = st.sidebar.file_uploader("Upload Agile delivery CSV", type="csv", help="Data remains in this local Streamlit session.")
    if uploaded is None:
        empty_state()
        assistant_section()
        return
    try: data, warnings = load_delivery_data(uploaded.getvalue())
    except DataValidationError as error:
        st.title("AgilePulse – Delivery Intelligence Dashboard"); st.error(f"Upload rejected: {error}"); st.info("Correct the file and upload it again. AgilePulse does not invent or silently repair invalid source values."); return
    dashboard(data, uploaded.name, warnings)


def main() -> None:
    """Render dashboard and assistant as separate workspaces."""
    styles()
    uploaded = st.sidebar.file_uploader("Upload Agile delivery CSV", type="csv", help="Data remains in this local Streamlit session.")
    dashboard_tab, assistant_tab = st.tabs(["Delivery Dashboard", "Ask AgilePulse"])
    with dashboard_tab:
        if uploaded is None:
            empty_state()
        else:
            try:
                data, warnings = load_delivery_data(uploaded.getvalue())
            except DataValidationError as error:
                st.title("AgilePulse – Delivery Intelligence Dashboard")
                st.error(f"Upload rejected: {error}")
                st.info("Correct the file and upload it again. AgilePulse does not invent or silently repair invalid source values.")
            else:
                dashboard(data, uploaded.name, warnings)
    with assistant_tab:
        assistant_section()


if __name__ == "__main__": main()
