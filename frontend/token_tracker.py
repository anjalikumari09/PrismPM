"""Token estimation and per-process usage tracker for PRISM PM."""

from datetime import datetime
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from frontend.components import _to_plain_plotly, render_kpi_card


def estimate_tokens(text: str) -> int:
    """Estimate LLM tokens (~4 characters per token, standard BPE approximation)."""
    if not text:
        return 0
    return max(1, round(len(str(text)) / 4))


def record_token_usage(process_name: str, input_text: str, output_text: str) -> dict:
    """Record input/output token counts for a PRISM PM process in session state."""
    return record_token_counts(process_name, estimate_tokens(input_text), estimate_tokens(output_text))


def record_token_counts(process_name: str, in_tok: int, out_tok: int) -> dict:
    """Record counts that were already estimated elsewhere, such as by the agent."""
    entry = {
        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Process": process_name,
        "Input Tokens": in_tok,
        "Output Tokens": out_tok,
        "Total Tokens": in_tok + out_tok,
    }
    history = st.session_state.setdefault("token_usage_log", [])
    history.append(entry)
    return entry


def get_token_totals() -> dict:
    history = st.session_state.get("token_usage_log", [])
    in_total = sum(h["Input Tokens"] for h in history)
    out_total = sum(h["Output Tokens"] for h in history)
    return {
        "input_tokens": in_total,
        "output_tokens": out_total,
        "total_tokens": in_total + out_total,
        "runs": len(history),
    }


def render_token_tracker_section():
    """Render the Token Usage & Process Tracker dashboard section."""
    st.markdown("#### Token Usage & Process Tracker")
    has_cloud_key = bool(os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("OPENAI_API_KEY", "").strip())
    engine_label = "Cloud LLM API" if has_cloud_key else "Local Offline Engine ($0.00)"
    st.caption(f"Tracks estimated input/output tokens across Ingestion, Analysis, PRDs, Roadmap, and AI Chat. Active Engine: **{engine_label}**")

    totals = get_token_totals()
    t1, t2, t3, t4 = st.columns(4)
    with t1:
        render_kpi_card("Total Tokens", f"{totals['total_tokens']:,}", f"{totals['runs']} tracked runs", "sparkles", "#4F46E5", "#EEF2FF")
    with t2:
        render_kpi_card("Input Tokens", f"{totals['input_tokens']:,}", "Prompts & feedback text", "upload", "#2563EB", "#EFF6FF")
    with t3:
        render_kpi_card("Output Tokens", f"{totals['output_tokens']:,}", "Generated insights & PRDs", "file-text", "#10B981", "#ECFDF5")
    with t4:
        est_cost = (totals["total_tokens"] / 1_000_000) * 0.15 if has_cloud_key else 0.0
        render_kpi_card("Est. API Cost", f"${est_cost:.4f}", engine_label, "pie-chart", "#F59E0B", "#FFFBEB")

    history = st.session_state.get("token_usage_log", [])
    if not history:
        st.info("No processes run in this session yet. Upload feedback, run analysis, generate a PRD, or ask AI Assistant to see live token tracking.")
        return

    df = pd.DataFrame(history)
    grouped = df.groupby("Process")[["Input Tokens", "Output Tokens"]].sum().reset_index()
    melted = grouped.melt(id_vars="Process", value_vars=["Input Tokens", "Output Tokens"], var_name="Type", value_name="Tokens")
    fig = px.bar(
        melted,
        x="Process",
        y="Tokens",
        color="Type",
        barmode="stack",
        color_discrete_map={"Input Tokens": "#4F46E5", "Output Tokens": "#10B981"},
        title="Token Consumption by Process",
    )
    fig.update_layout(plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF", margin=dict(t=42, b=16, l=12, r=12), height=300)
    st.plotly_chart(_to_plain_plotly(fig), use_container_width=True)

    with st.expander("Detailed Token Usage Log", expanded=False):
        st.dataframe(df.iloc[::-1])
        if st.button("Reset Token Log"):
            st.session_state["token_usage_log"] = []
            st.experimental_rerun()
