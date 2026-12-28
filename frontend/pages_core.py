"""Core PRISM PM pages: Home Dashboard, Upload, Analysis, Problems, Features, Prioritization."""

from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from frontend.components import (
    render_kpi_card,
    render_page_header,
    render_priority_matrix,
    render_sentiment_chart,
    render_sentiment_stacked_bar,
    render_themes_chart,
    render_workflow_card,
)
from frontend.styles import escape_html, lucide_icon
from frontend.token_tracker import record_token_usage


def _fetch_workspace_snapshot(api_call, workspace_id: str):
    feedback = api_call("GET", f"/workspaces/{workspace_id}/feedback") or []
    themes = api_call("GET", f"/workspaces/{workspace_id}/themes") or []
    features = api_call("GET", f"/workspaces/{workspace_id}/features") or []
    priorities = api_call("GET", f"/workspaces/{workspace_id}/priorities") or []
    prds = api_call("GET", f"/workspaces/{workspace_id}/prds") or []
    conflicts = api_call("GET", f"/workspaces/{workspace_id}/conflicts") or []
    return {
        "feedback": feedback,
        "themes": themes,
        "features": features,
        "priorities": priorities,
        "prds": prds,
        "conflicts": conflicts,
    }


def page_home_dashboard(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    col_head, col_ref = st.columns([9, 1])
    with col_ref:
        st.write("")
        if st.button("Refresh"):
            st.experimental_rerun()

    data = _fetch_workspace_snapshot(api_call, ws_id)
    fb = data["feedback"]
    themes = data["themes"]
    features = data["features"]
    priorities = data["priorities"]
    prds = data["prds"]
    conflicts = data["conflicts"]

    with col_head:
        render_page_header(
            title="Welcome to PRISM PM",
            subtitle="Your AI-powered workspace for understanding customers and building better products.",
            workspace_name=workspace["workspace_name"],
            user=user,
            last_analysis_ts=st.session_state.get("last_analysis_ts"),
            conflict_count=len(conflicts),
        )

    # --- WORKFLOW PROGRESS CARDS ---
    approved_count = sum(1 for p in priorities if p.get("pm_approved") == "approved")
    wf1, wf2, wf3, wf4 = st.columns(4)
    with wf1:
        render_workflow_card(
            1,
            "Upload Feedback",
            "Ingest reviews, tickets & analytics.",
            f"{len(fb)} records ingested",
            100 if fb else 0,
            "upload",
        )
    with wf2:
        render_workflow_card(
            2,
            "Discover Problems",
            "Extract themes & pain points.",
            f"{len(themes)} themes discovered",
            100 if themes else (25 if fb else 0),
            "alert-circle",
        )
    with wf3:
        render_workflow_card(
            3,
            "Prioritize Features",
            "Score impact vs. effort with HITL.",
            f"{approved_count}/{len(priorities)} approved",
            100 if approved_count > 0 else (60 if priorities else 0),
            "sliders",
        )
    with wf4:
        render_workflow_card(
            4,
            "Generate PRD",
            "Draft evidence-grounded specs.",
            f"{len(prds)} PRDs generated",
            100 if prds else 0,
            "file-text",
        )

    # --- KPI STATISTICS CARDS ---
    unique_customers = len({f.get("customer_id") or f["feedback_id"] for f in fb})
    pos_cnt = sum(1 for f in fb if f.get("sentiment") == "positive")
    neg_cnt = sum(1 for f in fb if f.get("sentiment") == "negative")
    pos_pct = f"{int((pos_cnt / len(fb)) * 100)}% of total" if fb else "No data yet"
    neg_pct = f"{int((neg_cnt / len(fb)) * 100)}% of total" if fb else "No data yet"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Total Feedback", str(len(fb)), "Cleaned & deduplicated", "message-square", "#4F46E5", "#EEF2FF")
    with k2:
        render_kpi_card("Total Customers", str(unique_customers), "Distinct customer voices", "users", "#2563EB", "#EFF6FF")
    with k3:
        render_kpi_card("Positive Sentiment", str(pos_cnt), pos_pct, "thumbs-up", "#10B981", "#ECFDF5")
    with k4:
        render_kpi_card("Negative Sentiment", str(neg_cnt), neg_pct, "thumbs-down", "#EF4444", "#FEF2F2")

    st.markdown("<hr class='prism-divider'>", unsafe_allow_html=True)

    # --- MAIN 2-COLUMN DASHBOARD CONTENT ---
    left_col, right_col = st.columns([1.05, 1.15])

    with left_col:
        st.markdown("#### Biggest Customer Problems")
        problem_themes = [t for t in themes if t["theme_name"] != "Positive Experience & Support"]
        if not problem_themes:
            st.info("No customer problems analyzed yet. Upload feedback and run analysis to surface top pain points.")
        else:
            for idx, t in enumerate(problem_themes[:5]):
                neg_pct_t = int(t.get("negative_ratio", 0) * 100)
                sev_badge = (
                    '<span class="prism-badge prism-badge-red">High Severity</span>'
                    if neg_pct_t >= 70
                    else ('<span class="prism-badge prism-badge-amber">Medium</span>' if neg_pct_t >= 40 else '<span class="prism-badge prism-badge-slate">Low</span>')
                )
                st.markdown(
                    f"""
                    <div class="prism-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                            <span style="font-weight:700;font-size:0.98rem;color:#0F172A;">{escape_html(t['theme_name'])}</span>
                            {sev_badge}
                        </div>
                        <div style="font-size:0.83rem;color:#64748B;margin-bottom:8px;">{escape_html(t.get('description') or '')}</div>
                        <div style="display:flex;gap:14px;font-size:0.8rem;font-weight:600;color:#334155;">
                            <span>{t['mention_count']} feedback records</span>
                            <span>•</span>
                            <span>{t['unique_customer_count']} unique customers</span>
                            <span>•</span>
                            <span>{neg_pct_t}% negative</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(f"View Details: {t['theme_name']}", key=f"home_prob_{idx}"):
                    st.session_state["selected_problem_theme"] = t["theme_name"]
                    st.session_state["nav_page"] = "Customer Problems"
                    st.experimental_rerun()

    with right_col:
        st.markdown("#### Customer Sentiment Trends")
        date_filter = st.selectbox("Date Range", ["All Time", "Last 30 Days", "Last 14 Days"], key="home_date_filter")
        filtered_fb = fb
        if date_filter != "All Time" and fb:
            days = 30 if date_filter == "Last 30 Days" else 14
            dts = [pd.to_datetime(f.get("created_at"), errors="coerce") for f in fb]
            valid_dts = [d for d in dts if pd.notna(d)]
            if valid_dts:
                cutoff = max(valid_dts) - timedelta(days=days)
                filtered_fb = [f for f, d in zip(fb, dts) if pd.notna(d) and d >= cutoff]

        render_sentiment_stacked_bar(filtered_fb)

        st.markdown("#### Features Customers Want")
        if not features:
            st.info("Run analysis to aggregate top requested features.")
        else:
            top_feats = features[:4]
            max_req = max((f["unique_customer_count"] for f in top_feats), default=1) or 1
            for feat in top_feats:
                pct = int((feat["unique_customer_count"] / max_req) * 100)
                st.markdown(
                    f"""
                    <div class="prism-card" style="padding:0.85rem 1.05rem;">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <span style="font-weight:600;font-size:0.9rem;color:#0F172A;">{escape_html(feat['title'])}</span>
                            <span class="prism-badge">{feat['unique_customer_count']} customers ({feat['request_count']} asks)</span>
                        </div>
                        <div class="prism-progress-track">
                            <div class="prism-progress-fill" style="width:{pct}%;"></div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # --- FULL-WIDTH ADDITIONAL PRODUCT INSIGHTS ---
    st.markdown("<hr class='prism-divider'>", unsafe_allow_html=True)
    st.markdown("#### Additional Product Insights & Analytics Signals")
    if conflicts:
        c_cols = st.columns(min(2, len(conflicts)))
        for idx, alert in enumerate(conflicts[:4]):
            sev = alert["severity"].upper()
            badge = "prism-badge-red" if sev == "HIGH" else ("prism-badge-amber" if sev == "MEDIUM" else "prism-badge")
            with c_cols[idx % len(c_cols)]:
                st.markdown(
                    f"""
                    <div class="prism-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                            <span style="font-weight:700;color:#0F172A;">{escape_html(alert['topic'])}</span>
                            <span class="prism-badge {badge}">{sev} SIGNAL</span>
                        </div>
                        <div style="font-size:0.83rem;color:#334155;"><b>Feedback:</b> {escape_html(alert['feedback_signal'])}</div>
                        <div style="font-size:0.83rem;color:#334155;"><b>Analytics:</b> {escape_html(alert['analytics_signal'])}</div>
                        <div style="font-size:0.82rem;color:#4F46E5;margin-top:6px;font-weight:500;">{escape_html(alert['recommendation'])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
    else:
        st.info("Upload product analytics metrics alongside customer feedback to surface behavior-vs-feedback insights.")


def page_upload_feedback(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Upload Feedback & Analytics",
        "Ingest customer reviews, support tickets, transcripts, and product telemetry.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Customer Feedback Source")
        fb_file = st.file_uploader(
            "Drag & drop CSV, Excel, PDF, DOCX, JSON, or TXT",
            type=["csv", "xlsx", "pdf", "docx", "json", "txt"],
            key="up_fb_file",
        )
        if fb_file:
            st.markdown(
                f"""
                <div class="prism-card">
                    <div style="font-weight:700;color:#0F172A;">{escape_html(fb_file.name)}</div>
                    <div style="font-size:0.82rem;color:#64748B;">Size: {round(len(fb_file.getvalue()) / 1024, 2)} KB • Ready for PII redaction & validation</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if fb_file.name.lower().endswith(".csv"):
                try:
                    preview_df = pd.read_csv(fb_file).head(5)
                    fb_file.seek(0)
                    with st.expander("Preview Uploaded Data (First 5 Rows)"):
                        st.dataframe(preview_df)
                except Exception:
                    fb_file.seek(0)

            if st.button("Ingest & Clean Feedback"):
                with st.spinner("Validating, redacting PII, deduplicating & indexing..."):
                    res = api_call("POST", f"/workspaces/{ws_id}/upload", files={"file": (fb_file.name, fb_file.getvalue())})
                if res:
                    record_token_usage("Feedback Ingestion", fb_file.getvalue().decode("utf-8", errors="ignore"), str(res))
                    st.success(
                        f"Ingested {res['ingested_count']} new records "
                        f"(Duplicates skipped: {res['duplicate_count']}, Invalid: {res['invalid_count']}, PII redacted: {res['pii_redacted_count']})."
                    )
                    if res.get("warnings"):
                        with st.expander("Validation Warnings"):
                            for w in res["warnings"]:
                                st.write(f"- {w}")

    with col2:
        st.markdown("#### Product Analytics Telemetry")
        an_file = st.file_uploader(
            "Drag & drop Analytics CSV, XLSX, or JSON",
            type=["csv", "xlsx", "json"],
            key="up_an_file",
        )
        if an_file:
            st.markdown(
                f"""
                <div class="prism-card">
                    <div style="font-weight:700;color:#0F172A;">{escape_html(an_file.name)}</div>
                    <div style="font-size:0.82rem;color:#64748B;">Size: {round(len(an_file.getvalue()) / 1024, 2)} KB • Links metrics to feedback themes</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Ingest Analytics Metrics"):
                with st.spinner("Uploading analytics telemetry..."):
                    res = api_call("POST", f"/workspaces/{ws_id}/analytics/upload", files={"file": (an_file.name, an_file.getvalue())})
                if res is not None:
                    st.success(f"Uploaded {len(res)} analytics metrics.")

    st.markdown("<hr class='prism-divider'>", unsafe_allow_html=True)
    st.markdown("#### Run LangGraph AI Analysis Pipeline")
    st.caption("Configure scoring weights before running Sentiment, Theme Extraction, Feature Aggregation, and Prioritization.")
    c1, c2, c3, c4 = st.columns(4)
    w_impact = c1.slider("Impact Weight", 0.0, 1.0, st.session_state.get("cfg_impact", 0.45), 0.05)
    w_value = c2.slider("Business Value Weight", 0.0, 1.0, st.session_state.get("cfg_value", 0.35), 0.05)
    w_effort = c3.slider("Effort Penalty Weight", 0.0, 1.0, st.session_state.get("cfg_effort", 0.20), 0.05)
    cap_vocal = c4.checkbox("Cap Vocal Customer Bias", value=st.session_state.get("cfg_cap", True))

    if st.button("Run PRISM PM Analysis & Prioritization"):
        with st.spinner("Running LangGraph multi-agent pipeline..."):
            res = api_call(
                "POST",
                f"/workspaces/{ws_id}/analyze",
                json={
                    "framework": "RICE_WEIGHTED",
                    "impact_weight": w_impact,
                    "business_value_weight": w_value,
                    "effort_penalty_weight": w_effort,
                    "vocal_customer_cap": cap_vocal,
                },
            )
        if res:
            fb_snapshot = api_call("GET", f"/workspaces/{ws_id}/feedback") or []
            in_txt = " ".join(f.get("feedback_text", "") for f in fb_snapshot)
            record_token_usage("LangGraph Analysis", in_txt, str(res))
            st.session_state["last_analysis_ts"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            st.success(
                f"Analysis complete: {res['themes_count']} themes and {res['features_count']} feature opportunities discovered."
            )


def page_feedback_analysis(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Feedback Analysis",
        "Explore sentiment breakdown, extracted themes, and filterable customer records.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    feedback_list = api_call("GET", f"/workspaces/{ws_id}/feedback") or []
    themes = api_call("GET", f"/workspaces/{ws_id}/themes") or []

    sent_counts = {
        "negative": sum(1 for f in feedback_list if f.get("sentiment") == "negative"),
        "neutral": sum(1 for f in feedback_list if f.get("sentiment") == "neutral"),
        "positive": sum(1 for f in feedback_list if f.get("sentiment") == "positive"),
    }

    c1, c2 = st.columns(2)
    with c1:
        render_sentiment_chart(sent_counts)
    with c2:
        render_themes_chart(themes)

    st.markdown("#### Filter & Inspect Customer Feedback")
    f1, f2, f3 = st.columns([1, 1, 2])
    sent_filter = f1.selectbox("Sentiment", ["All", "negative", "neutral", "positive"])
    sources = ["All"] + sorted({f.get("source", "unknown") for f in feedback_list})
    src_filter = f2.selectbox("Source", sources)
    search_q = f3.text_input("Search Feedback Text", placeholder="e.g. SSO, export, billing...")

    rows = feedback_list
    if sent_filter != "All":
        rows = [r for r in rows if r.get("sentiment") == sent_filter]
    if src_filter != "All":
        rows = [r for r in rows if r.get("source") == src_filter]
    if search_q.strip():
        q = search_q.strip().lower()
        rows = [r for r in rows if q in (r.get("feedback_text") or "").lower()]

    if rows:
        df = pd.DataFrame(rows)[["feedback_id", "customer_id", "source", "sentiment", "rating", "feedback_text", "created_at"]]
        st.dataframe(df)
    else:
        st.info("No feedback records match the current filters.")


def page_customer_problems(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Customer Problems",
        "Inspect recurring pain points, severity levels, and direct customer evidence.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    themes = api_call("GET", f"/workspaces/{ws_id}/themes") or []
    feedback_list = api_call("GET", f"/workspaces/{ws_id}/feedback") or []

    if not themes:
        st.info("No customer problems extracted yet. Go to Upload Feedback and run analysis.")
        return

    render_themes_chart(themes)

    default_theme = st.session_state.get("selected_problem_theme")
    theme_names = [t["theme_name"] for t in themes]
    default_idx = theme_names.index(default_theme) if default_theme in theme_names else 0
    chosen_name = st.selectbox("Inspect Problem Theme", theme_names, index=default_idx)

    for t in themes:
        neg_pct = int(t.get("negative_ratio", 0) * 100)
        sev_cls = "prism-badge-red" if neg_pct >= 70 else ("prism-badge-amber" if neg_pct >= 40 else "prism-badge-slate")
        sev_lbl = "HIGH SEVERITY" if neg_pct >= 70 else ("MEDIUM" if neg_pct >= 40 else "LOW")
        is_selected = t["theme_name"] == chosen_name

        st.markdown(
            f"""
            <div class="prism-card" style="{'border-color:#4F46E5;' if is_selected else ''}">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <span style="font-size:1.05rem;font-weight:700;color:#0F172A;">{escape_html(t['theme_name'])}</span>
                    <span class="prism-badge {sev_cls}">{sev_lbl} ({neg_pct}% negative)</span>
                </div>
                <p style="font-size:0.86rem;color:#475569;margin:0 0 8px 0;">{escape_html(t.get('description') or '')}</p>
                <div style="font-size:0.82rem;font-weight:600;color:#334155;">
                    Unique Customers: {t['unique_customer_count']} &nbsp;|&nbsp; Total Mentions: {t['mention_count']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if is_selected:
            ev_ids = set(t.get("supporting_feedback_ids") or [])
            ev_rows = [f for f in feedback_list if f["feedback_id"] in ev_ids]
            with st.expander(f"Supporting Customer Evidence ({len(ev_rows)} records)", expanded=True):
                if ev_rows:
                    st.dataframe(pd.DataFrame(ev_rows)[["feedback_id", "customer_id", "source", "sentiment", "rating", "feedback_text"]])
                else:
                    st.info("No supporting records found.")


def page_feature_requests(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Feature Requests",
        "Aggregated customer asks ranked by unique customer demand.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    features = api_call("GET", f"/workspaces/{ws_id}/features") or []
    if not features:
        st.info("No feature requests aggregated yet. Run analysis in Upload Feedback.")
        return

    c1, c2 = st.columns([2, 1])
    search = c1.text_input("Search Feature Requests", placeholder="Filter by keyword...")
    status_f = c2.selectbox("Status Filter", ["All", "proposed", "approved", "rejected"])

    filtered = features
    if search.strip():
        q = search.strip().lower()
        filtered = [f for f in filtered if q in f["title"].lower() or q in f["description"].lower()]
    if status_f != "All":
        filtered = [f for f in filtered if f.get("status") == status_f]

    if not filtered:
        st.info("No feature requests match the current search or status filter.")
        return

    max_cust = max((f["unique_customer_count"] for f in features), default=1) or 1
    for feat in filtered:
        pct = int((feat["unique_customer_count"] / max_cust) * 100)
        st.markdown(
            f"""
            <div class="prism-card">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                    <span style="font-size:1.02rem;font-weight:700;color:#0F172A;">{escape_html(feat['title'])}</span>
                    <div style="display:flex;gap:8px;">
                        <span class="prism-badge">{feat['unique_customer_count']} Unique Customers</span>
                        <span class="prism-badge prism-badge-slate">{feat['request_count']} Total Mentions</span>
                        <span class="prism-badge prism-badge-green">{escape_html(feat.get('status', 'proposed').upper())}</span>
                    </div>
                </div>
                <p style="font-size:0.86rem;color:#475569;margin:6px 0 8px 0;">{escape_html(feat['description'])}</p>
                <div class="prism-progress-track">
                    <div class="prism-progress-fill" style="width:{pct}%;"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def page_prioritization(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    render_page_header(
        "Prioritization & Human-in-the-Loop",
        "Inspect AI scoring rationale, visualize Impact vs. Effort, and approve or override rankings.",
        workspace["workspace_name"],
        user,
        st.session_state.get("last_analysis_ts"),
    )

    priorities = api_call("GET", f"/workspaces/{ws_id}/priorities") or []
    if not priorities:
        st.info("No prioritized features yet. Run analysis in Upload Feedback.")
        return

    render_priority_matrix(priorities)

    st.markdown("#### Priority Ranking Table")
    df_p = pd.DataFrame(priorities)[
        [
            "feature_name",
            "unique_customer_count",
            "request_count",
            "customer_impact",
            "business_value",
            "implementation_effort",
            "priority_score",
            "pm_override_score",
            "pm_approved",
            "reasoning",
        ]
    ]
    st.dataframe(df_p)

    st.markdown("#### Bulk Review & Approve All")
    all_names = [p["feature_name"] for p in priorities]
    select_all = st.checkbox("Select All Features", value=True, key="bulk_select_all")
    selected_names = st.multiselect(
        "Choose Features to Update",
        all_names,
        default=all_names if select_all else [],
        key="bulk_feat_select",
    )
    b1, b2 = st.columns([1, 2])
    bulk_status = b1.selectbox("Bulk Decision", ["approved", "rejected", "pending"], key="bulk_status")
    bulk_note = b2.text_input("Bulk PM Note (optional)", placeholder="e.g. Approved for Q1/Q2 planning", key="bulk_note")
    if st.button("Apply Decision to Selected Features"):
        if not selected_names:
            st.warning("Please select at least one feature.")
        else:
            updated_count = 0
            with st.spinner(f"Updating {len(selected_names)} features..."):
                for p in priorities:
                    if p["feature_name"] in selected_names:
                        payload = {"pm_approved": bulk_status}
                        if bulk_note.strip():
                            payload["pm_notes"] = bulk_note.strip()
                        res_u = api_call("PATCH", f"/workspaces/{ws_id}/priorities/{p['feature_id']}", json=payload)
                        if res_u:
                            updated_count += 1
            st.success(f"Updated {updated_count} feature(s) to '{bulk_status.upper()}'.")
            st.experimental_rerun()

    st.markdown("<hr class='prism-divider'>", unsafe_allow_html=True)
    st.markdown("#### Single-Feature Score Override")
    chosen_name = st.selectbox("Select Feature to Review", [p["feature_name"] for p in priorities])
    chosen = next(p for p in priorities if p["feature_name"] == chosen_name)
    st.markdown(
        f"""
        <div class="prism-card">
            <div style="font-weight:700;color:#0F172A;margin-bottom:4px;">AI Reasoning for {escape_html(chosen_name)}</div>
            <div style="font-size:0.86rem;color:#475569;">{escape_html(chosen['reasoning'])}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("hitl_override_form"):
        col_a, col_b, col_c = st.columns(3)
        new_score = col_a.number_input(
            "PM Override Score (0–100)",
            min_value=0.0,
            max_value=100.0,
            value=float(chosen["pm_override_score"] if chosen.get("pm_override_score") is not None else chosen["priority_score"]),
        )
        approval = col_b.selectbox(
            "PM Decision",
            ["pending", "approved", "rejected"],
            index=["pending", "approved", "rejected"].index(chosen.get("pm_approved", "pending")),
        )
        notes = col_c.text_input("PM Rationale / Notes", value=chosen.get("pm_notes") or "")
        if st.form_submit_button("Save PM Decision"):
            updated = api_call(
                "PATCH",
                f"/workspaces/{ws_id}/priorities/{chosen['feature_id']}",
                json={"pm_override_score": new_score, "pm_approved": approval, "pm_notes": notes},
            )
            if updated:
                st.success(f"Saved decision for '{chosen_name}' ({approval.upper()}, Score: {new_score}).")
