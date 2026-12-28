"""Output & Intelligence pages: PRD Generator, User Stories, Roadmap, AI Assistant, Reports, Settings."""

import pandas as pd
import streamlit as st
from frontend.components import (
    render_kpi_card,
    render_page_header,
    render_priority_matrix,
    render_sentiment_chart,
    render_themes_chart,
)
from frontend.styles import escape_html
from frontend.token_tracker import record_token_usage, render_token_tracker_section


def _prd_to_markdown(prd: dict) -> str:
    lines = [
        f"# {prd['title']}",
        f"**Status:** {prd.get('status', 'draft')} | **Created:** {prd['created_at'][:10]}",
        "\n## Problem Statement",
        prd["problem_statement"],
        "\n## Goals",
        *[f"- {g}" for g in prd.get("goals", [])],
        "\n## Requirements (with Evidence)",
        *[f"- {r}" for r in prd.get("requirements", [])],
        "\n## Success Metrics",
        *[f"- {m}" for m in prd.get("success_metrics", [])],
        "\n## Customer Evidence Citations",
        *[f"- `{c}`" for c in prd.get("evidence_citations", [])],
    ]
    return "\n".join(lines)


def page_prd_generator(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "PRD Generator",
        "Generate, review, edit, and export evidence-grounded Product Requirements Documents.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    features = api_call("GET", f"/workspaces/{ws_id}/features") or []
    if features:
        with st.container():
            col_f, col_aud = st.columns([2, 1])
            feat_title = col_f.selectbox("Select Feature Opportunity", [f["title"] for f in features])
            audience = col_aud.text_input("Target Audience", value="Enterprise & Self-Serve Users")
            chosen_feat = next(f for f in features if f["title"] == feat_title)
            if st.button("Generate Grounded PRD & User Stories"):
                with st.spinner("Synthesizing evidence-grounded PRD..."):
                    prd = api_call(
                        "POST",
                        f"/workspaces/{ws_id}/generate-prd",
                        json={"feature_id": chosen_feat["feature_id"], "target_audience": audience, "include_user_stories": True},
                    )
                if prd:
                    record_token_usage("PRD Generation", f"{chosen_feat['title']} {chosen_feat['description']} {audience}", _prd_to_markdown(prd))
                    st.success(f"Generated {prd['title']}")

    prds = api_call("GET", f"/workspaces/{ws_id}/prds") or []
    if not prds:
        st.info("No PRDs generated yet. Select a feature above and click Generate.")
        return

    for idx, prd in enumerate(prds):
        gen_src = prd.get("generation_source", "template")
        src_badge = (
            '<span class="prism-badge prism-badge-green">LLM Generated</span>'
            if gen_src == "llm"
            else '<span class="prism-badge prism-badge-amber">Template Fallback</span>'
        )
        with st.expander(f"{prd['title']} • {prd['created_at'][:10]} ({'LLM' if gen_src == 'llm' else 'Template'})", expanded=(idx == 0)):
            st.markdown(
                f"""
                <div class="prism-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;flex-wrap:wrap;gap:8px;">
                        <span style="font-size:1.1rem;font-weight:700;color:#0F172A;">{escape_html(prd['title'])}</span>
                        <div style="display:flex;gap:6px;">
                            {src_badge}
                            <span class="prism-badge">{escape_html(prd.get('status', 'draft').upper())}</span>
                        </div>
                    </div>
                    <div style="font-size:0.88rem;color:#334155;line-height:1.55;">
                        <b>Problem Statement:</b> {escape_html(prd['problem_statement'])}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Goals**")
                for g in prd.get("goals", []):
                    st.write(f"- {g}")
                st.markdown("**Success Metrics**")
                for m in prd.get("success_metrics", []):
                    st.write(f"- {m}")
            with c2:
                st.markdown("**Requirements (Evidence-Linked)**")
                for r in prd.get("requirements", []):
                    st.write(f"- {r}")

            st.markdown("**Customer Evidence Citations**")
            for c in prd.get("evidence_citations", []):
                st.code(c)

            initial_md = prd.get("markdown_content") or _prd_to_markdown(prd)
            md_text = st.text_area("Editable PRD Document (Markdown)", value=initial_md, height=240, key=f"prd_edit_{prd['prd_id']}")
            b_save, b_dl = st.columns([1, 1])
            with b_save:
                if st.button("Save PRD Edits", key=f"save_prd_{prd['prd_id']}"):
                    saved = api_call(
                        "PATCH",
                        f"/workspaces/{ws_id}/prds/{prd['prd_id']}",
                        json={"markdown_content": md_text},
                    )
                    if saved:
                        st.success("PRD edits saved.")
            with b_dl:
                st.download_button(
                    "Download PRD (.md)",
                    data=md_text,
                    file_name=f"prd_{prd['prd_id'][:8]}.md",
                    mime="text/markdown",
                    key=f"dl_prd_{prd['prd_id']}",
                )


def page_user_stories(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "User Stories & Acceptance Criteria",
        "Inspect actionable agile stories and testable acceptance criteria derived from PRDs.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    prds = api_call("GET", f"/workspaces/{ws_id}/prds") or []
    all_stories = []
    for prd in prds:
        for us in prd.get("user_stories", []):
            all_stories.append({**us, "prd_title": prd["title"]})

    if not all_stories:
        st.info("No user stories yet. Generate a PRD in the PRD Generator page to create user stories.")
        return

    for idx, us in enumerate(all_stories):
        prio = us.get("priority", "medium").upper()
        badge = "prism-badge-red" if prio == "HIGH" else ("prism-badge-amber" if prio == "MEDIUM" else "prism-badge-slate")
        st.markdown(
            f"""
            <div class="prism-card">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
                    <span class="prism-badge">{escape_html(us['persona'])}</span>
                    <div style="display:flex;gap:8px;">
                        <span class="prism-badge prism-badge-slate">{escape_html(us['prd_title'])}</span>
                        <span class="prism-badge {badge}">{prio}</span>
                    </div>
                </div>
                <div style="font-size:0.95rem;font-weight:600;color:#0F172A;">{escape_html(us['user_story'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander(f"Acceptance Criteria ({len(us.get('acceptance_criteria', []))})", expanded=(idx < 2)):
            for ac in us.get("acceptance_criteria", []):
                st.write(f"- {ac}")


def page_product_roadmap(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Product Roadmap",
        "Sequence approved opportunities across Q1, Q2, and Q3 based on priority and effort.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    if st.button("Generate / Refresh Proposed Roadmap"):
        with st.spinner("Sequencing prioritized features..."):
            res = api_call("POST", f"/workspaces/{ws_id}/roadmap/generate")
        if res is not None:
            record_token_usage("Roadmap Generation", f"Roadmap for {len(res)} features", str(res))
            st.success(f"Generated roadmap with {len(res)} items.")

    roadmap = api_call("GET", f"/workspaces/{ws_id}/roadmap") or []
    if not roadmap:
        st.info("No roadmap items yet. Run Prioritization and click 'Generate / Refresh Proposed Roadmap'.")
        return

    quarters = ["Q1 (Now)", "Q2 (Next)", "Q3 (Later)"]
    q_cols = st.columns(3)
    for idx, q_name in enumerate(quarters):
        with q_cols[idx]:
            st.markdown(f"#### {q_name}")
            q_items = [r for r in roadmap if r["quarter"] == q_name]
            if not q_items:
                st.caption("No items scheduled in this horizon.")
            for item in q_items:
                st_badge = "prism-badge-green" if item["status"] in ("approved", "shipped") else "prism-badge"
                st.markdown(
                    f"""
                    <div class="prism-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px;">
                            <span style="font-weight:700;font-size:0.93rem;color:#0F172A;">{escape_html(item['feature_title'])}</span>
                            <span class="prism-badge {st_badge}">{escape_html(item['status'].upper())}</span>
                        </div>
                        <div style="font-size:0.8rem;color:#475569;margin-bottom:6px;">
                            Score: <b>{item['priority_score']}</b> &nbsp;|&nbsp; Effort: <b>{item['effort_estimate']}/10</b>
                        </div>
                        <div style="font-size:0.78rem;color:#64748B;">{escape_html(item['rationale'][:130])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown("<hr class='prism-divider'>", unsafe_allow_html=True)
    st.markdown("#### Adjust Roadmap Item")
    rm_title = st.selectbox("Select Roadmap Item", [r["feature_title"] for r in roadmap])
    rm_item = next(r for r in roadmap if r["feature_title"] == rm_title)
    c1, c2 = st.columns(2)
    statuses = ["planned", "approved", "in_progress", "shipped"]
    saved_status = rm_item.get("status", "planned")
    new_q = c1.selectbox("Move to Quarter", quarters, index=quarters.index(rm_item["quarter"]) if rm_item["quarter"] in quarters else 0)
    new_st = c2.selectbox("Status", statuses, index=statuses.index(saved_status) if saved_status in statuses else 0)
    if st.button("Update Roadmap Item"):
        updated = api_call("PATCH", f"/workspaces/{ws_id}/roadmap/{rm_item['roadmap_id']}", json={"quarter": new_q, "status": new_st})
        if updated:
            st.success("Roadmap item updated.")
            st.experimental_rerun()


def get_workspace_chat_history(state, workspace_id: str) -> list:
    """Return mutable chat history list scoped strictly to workspace_id."""
    chat_map = state.get("chat_history")
    if not isinstance(chat_map, dict):
        chat_map = {}
        state["chat_history"] = chat_map
    return chat_map.setdefault(workspace_id, [])


def page_ai_assistant(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "AI Product Intelligence Assistant",
        "Ask natural-language questions grounded in structured workspace stats and RAG citations.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    ws_history = get_workspace_chat_history(st.session_state, ws_id)

    st.markdown("**Suggested Questions**")
    chips = [
        "What are users complaining about most?",
        "What are the biggest SSO or login issues?",
        "Which feature has the highest unique customer demand?",
        "Are there any conflicts between feedback and analytics?",
    ]
    chip_cols = st.columns(len(chips))
    selected_chip = None
    for idx, ch in enumerate(chips):
        if chip_cols[idx].button(ch, key=f"chip_{idx}"):
            selected_chip = ch

    with st.form("chat_ask_form"):
        c_in, c_btn = st.columns([5, 1])
        user_q = c_in.text_input("Ask PRISM PM...", placeholder="Ask about customer pain points, themes, or priorities...")
        submitted = c_btn.form_submit_button("Send")

    final_q = selected_chip or (user_q.strip() if submitted and user_q.strip() else None)
    if final_q:
        with st.spinner("Searching workspace evidence and computing structured stats..."):
            ans = api_call("POST", f"/workspaces/{ws_id}/chat", json={"question": final_q, "top_k": 6})
        if ans:
            ev_txt = " ".join(c.get("excerpt", "") for c in ans.get("citations", []))
            record_token_usage("AI Assistant Chat", f"{final_q} {ev_txt}", ans.get("answer", ""))
            ws_history.append({"q": final_q, "a": ans})

    if not ws_history:
        st.info("Click a suggested question above or ask your own question to start chatting with PRISM PM.")
    else:
        for idx, turn in enumerate(reversed(ws_history)):
            st.markdown(f'<div class="prism-chat-user"><b>You:</b> {escape_html(turn["q"])}</div>', unsafe_allow_html=True)
            ans = turn["a"]
            st.markdown(f'<div class="prism-chat-ai">{ans["answer"]}</div>', unsafe_allow_html=True)
            if ans.get("citations"):
                with st.expander(f"Evidence Citations ({len(ans['citations'])})", expanded=(idx == 0)):
                    for c in ans["citations"]:
                        st.write(f"- `[{c['feedback_id'][:8]}]` (score={c['relevance_score']}, source={c['source']}, customer={c['customer_id']}): {c['excerpt']}")


def page_reports_analytics(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Reports & Analytics",
        "Executive-ready insights, telemetry metrics, and downloadable summary reports.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    summary = api_call("GET", f"/workspaces/{ws_id}/executive-summary")
    metrics = api_call("GET", f"/workspaces/{ws_id}/analytics") or []
    themes = api_call("GET", f"/workspaces/{ws_id}/themes") or []
    priorities = api_call("GET", f"/workspaces/{ws_id}/priorities") or []

    if summary:
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card("Total Feedback", str(summary["total_feedback"]), "Analyzed records", "message-square", "#4F46E5", "#EEF2FF")
        with m2:
            render_kpi_card("Unique Customers", str(summary["unique_customers"]), "Distinct voices", "users", "#2563EB", "#EFF6FF")
        with m3:
            render_kpi_card("Positive", str(summary["sentiment_breakdown"].get("positive", 0)), "Satisfied feedback", "thumbs-up", "#10B981", "#ECFDF5")
        with m4:
            render_kpi_card("Negative", str(summary["sentiment_breakdown"].get("negative", 0)), "Pain points", "thumbs-down", "#EF4444", "#FEF2F2")

        c1, c2 = st.columns(2)
        with c1:
            render_sentiment_chart(summary["sentiment_breakdown"])
        with c2:
            render_themes_chart(themes)

        if priorities:
            render_priority_matrix(priorities)

        st.markdown("#### Executive Summary Report")
        st.markdown(summary["summary_markdown"])
        st.download_button(
            "Download Executive Summary (.md)",
            data=summary["summary_markdown"],
            file_name="prismpm_executive_summary.md",
            mime="text/markdown",
        )

    if metrics:
        st.markdown("#### Uploaded Product Analytics Telemetry")
        st.dataframe(pd.DataFrame(metrics)[["metric_name", "metric_value", "unit", "segment", "period", "related_theme"]])

    st.markdown("<hr class='prism-divider'>", unsafe_allow_html=True)
    render_token_tracker_section()


def page_settings(api_call, workspace: dict, user: dict):
    render_page_header(
        "Workspace Settings",
        "Manage workspace details, default prioritization weights, and account profile.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            f"""
            <div class="prism-card">
                <h4 style="margin-top:0;">Active Workspace</h4>
                <p><b>Name:</b> {escape_html(workspace['workspace_name'])}</p>
                <p><b>ID:</b> <code>{escape_html(workspace['workspace_id'])}</code></p>
                <p><b>Description:</b> {escape_html(workspace.get('description') or 'No description')}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="prism-card">
                <h4 style="margin-top:0;">User Profile</h4>
                <p><b>Name:</b> {escape_html(user.get('name', ''))}</p>
                <p><b>Email:</b> {escape_html(user.get('email', ''))}</p>
                <p><b>User ID:</b> <code>{escape_html(user.get('user_id', ''))}</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("#### Default Scoring Framework Preferences")
    with st.form("settings_weights_form"):
        s1, s2, s3, s4 = st.columns(4)
        imp = s1.slider("Default Impact Weight", 0.0, 1.0, st.session_state.get("cfg_impact", 0.45), 0.05)
        val = s2.slider("Default Value Weight", 0.0, 1.0, st.session_state.get("cfg_value", 0.35), 0.05)
        eff = s3.slider("Default Effort Penalty", 0.0, 1.0, st.session_state.get("cfg_effort", 0.20), 0.05)
        cap = s4.checkbox("Cap Vocal Customer Bias", value=st.session_state.get("cfg_cap", True))
        if st.form_submit_button("Save Preferences"):
            st.session_state["cfg_impact"] = imp
            st.session_state["cfg_value"] = val
            st.session_state["cfg_effort"] = eff
            st.session_state["cfg_cap"] = cap
            st.success("Default prioritization preferences saved for this session.")
