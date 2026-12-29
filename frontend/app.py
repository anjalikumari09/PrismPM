"""Streamlit entrypoint for PRISM PM — AI-Powered Product Management Copilot."""

import os
import httpx
import streamlit as st

from frontend.pages_core import (
    page_customer_problems,
    page_feature_requests,
    page_feedback_analysis,
    page_home_dashboard,
    page_prioritization,
    page_upload_feedback,
)
from frontend.pages_output import (
    page_ai_assistant,
    page_prd_generator,
    page_product_roadmap,
    page_reports_analytics,
    page_settings,
    page_user_stories,
)
from frontend.styles import PRISM_LOGO_SVG, escape_html, inject_global_styles, lucide_icon, render_html

API_URL = os.getenv("PRISMPM_API_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="PRISM PM — AI Product Manager Copilot",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_ITEMS = [
    ("Home / Dashboard", "home"),
    ("Upload Feedback", "upload"),
    ("Feedback Analysis", "bar-chart"),
    ("Customer Problems", "alert-circle"),
    ("Feature Requests", "sparkles"),
    ("Prioritization", "sliders"),
    ("PRD Generator", "file-text"),
    ("User Stories", "check-square"),
    ("Product Roadmap", "calendar"),
    ("AI Assistant", "message-square"),
    ("Reports & Analytics", "pie-chart"),
    ("Settings", "settings"),
]


def clear_user_session(state=None) -> None:
    """Clear all user-specific and workspace-specific keys from session state."""
    target = state if state is not None else st.session_state
    prefixes = ("cfg_", "bulk_", "prd_edit_", "dl_prd_", "home_", "chip_")
    explicit_keys = {
        "token",
        "user",
        "nav_page",
        "chat_history",
        "selected_problem_theme",
        "last_analysis_ts",
        "token_usage_log",
        "active_ws_select",
    }
    for k in list(target.keys()):
        if k in explicit_keys or any(k.startswith(p) for p in prefixes):
            del target[k]
    target["token"] = None
    target["user"] = None
    target["nav_page"] = "Home / Dashboard"
def api_call(method: str, path: str, **kwargs):
    headers = kwargs.pop("headers", {})
    token = st.session_state.get("token")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.request(method, f"{API_URL}{path}", headers=headers, **kwargs)
        if resp.status_code >= 400:
            detail = resp.json().get("detail", resp.text) if "application/json" in resp.headers.get("content-type", "") else resp.text
            st.error(f"API Error ({resp.status_code}): {detail}")
            return None
        return resp.json()
    except Exception as exc:
        st.error(f"Cannot reach PRISM PM backend at {API_URL}: {exc}")
        return None


def clear_session():
    """Drop all per-user state (token, chat, token log, preferences) so the next user starts clean."""
    clear_user_session()


def render_auth_screen():
    _, mid, _ = st.columns([1, 1.35, 1])
    with mid:
        render_html(
            f"""
            <div class="prism-card" style="text-align:center;padding:1.8rem 1.5rem 1.35rem 1.5rem;margin-top:1.5rem;">
                <div style="display:flex;justify-content:center;align-items:center;gap:12px;margin-bottom:8px;">
                    {PRISM_LOGO_SVG}
                    <span style="font-size:1.65rem;font-weight:800;letter-spacing:-0.03em;color:#0F172A;">PRISM PM</span>
                </div>
                <div style="font-size:0.9rem;color:#64748B;">Transform Customer Feedback Into Smarter Product Decisions.</div>
            </div>
            """
        )
        tab_login, tab_reg = st.tabs(["Sign In", "Create Account"])
        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="pm@company.com")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("Sign In to PRISM PM"):
                    res = api_call("POST", "/auth/login", json={"email": email, "password": password})
                    if res:
                        st.session_state["token"] = res["access_token"]
                        st.session_state["user"] = res["user"]
                        st.experimental_rerun()
        with tab_reg:
            with st.form("register_form"):
                name = st.text_input("Full Name", placeholder="Alex Rivera")
                email = st.text_input("Email", placeholder="alex@company.com")
                password = st.text_input("Password (min 6 chars)", type="password")
                if st.form_submit_button("Create PRISM PM Account"):
                    res = api_call("POST", "/auth/register", json={"name": name, "email": email, "password": password})
                    if res:
                        st.session_state["token"] = res["access_token"]
                        st.session_state["user"] = res["user"]
                        st.experimental_rerun()


def render_sidebar(user: dict, workspaces: list):
    with st.sidebar:
        render_html(
            f"""
            <div style="display:flex;align-items:center;gap:10px;padding:0.25rem 0.2rem 0.85rem 0.2rem;border-bottom:1px solid #E2E8F0;margin-bottom:0.85rem;">
                {PRISM_LOGO_SVG}
                <div>
                    <div style="font-size:1.12rem;font-weight:800;color:#0F172A;line-height:1.1;letter-spacing:-0.02em;">PRISM PM</div>
                    <div style="font-size:0.72rem;color:#64748B;font-weight:500;">AI Product Copilot</div>
                </div>
            </div>
            """
        )

        selected_ws = None
        if workspaces:
            ws_names = [w["workspace_name"] for w in workspaces]
            chosen_name = st.selectbox("Workspace", ws_names, key="active_ws_select")
            selected_ws = next(w for w in workspaces if w["workspace_name"] == chosen_name)

        with st.expander("+ New Workspace"):
            with st.form("new_ws_form"):
                ws_name = st.text_input("Workspace Name")
                ws_desc = st.text_input("Description (optional)")
                if st.form_submit_button("Create") and ws_name.strip():
                    created = api_call("POST", "/workspaces", json={"workspace_name": ws_name.strip(), "description": ws_desc})
                    if created:
                        st.success(f"Created {created['workspace_name']}")
                        st.experimental_rerun()

        st.markdown("<div style='font-size:0.72rem;font-weight:700;color:#94A3B8;text-transform:uppercase;letter-spacing:0.06em;margin:0.7rem 0 0.35rem 0.3rem;'>Navigation</div>", unsafe_allow_html=True)

        active_page = st.session_state.get("nav_page", "Home / Dashboard")
        for label, icon_name in NAV_ITEMS:
            if label == active_page:
                st.markdown(
                    f'<div class="prism-sidebar-active">{lucide_icon(icon_name, "#4F46E5", 16)}<span>{escape_html(label)}</span></div>',
                    unsafe_allow_html=True,
                )
            else:
                if st.button(label, key=f"nav_{label}"):
                    st.session_state["nav_page"] = label
                    st.experimental_rerun()

        initials = "".join(p[0].upper() for p in (user.get("name") or "PM").split()[:2]) or "PM"
        render_html(
            f"""
            <div class="prism-user-card">
                <div class="prism-avatar">{escape_html(initials)}</div>
                <div style="overflow:hidden;">
                    <div style="font-size:0.84rem;font-weight:700;color:#0F172A;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{escape_html(user.get('name', ''))}</div>
                    <div style="font-size:0.74rem;color:#64748B;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{escape_html(user.get('email', ''))}</div>
                </div>
            </div>
            """
        )
        if st.button("Sign Out", key="sidebar_signout"):
            clear_session()
            st.experimental_rerun()

    return selected_ws


def main():
    inject_global_styles()

    if "token" not in st.session_state:
        st.session_state["token"] = None
        st.session_state["user"] = None
    if "nav_page" not in st.session_state:
        st.session_state["nav_page"] = "Home / Dashboard"

    if not st.session_state["token"]:
        render_auth_screen()
        return

    user = st.session_state["user"]
    workspaces = api_call("GET", "/workspaces") or []
    selected_ws = render_sidebar(user, workspaces)

    if not selected_ws:
        st.warning("No workspaces found. Create one in the sidebar to begin.")
        return

    page_map = {
        "Home / Dashboard": page_home_dashboard,
        "Upload Feedback": page_upload_feedback,
        "Feedback Analysis": page_feedback_analysis,
        "Customer Problems": page_customer_problems,
        "Feature Requests": page_feature_requests,
        "Prioritization": page_prioritization,
        "PRD Generator": page_prd_generator,
        "User Stories": page_user_stories,
        "Product Roadmap": page_product_roadmap,
        "AI Assistant": page_ai_assistant,
        "Reports & Analytics": page_reports_analytics,
        "Settings": page_settings,
    }
    handler = page_map.get(st.session_state["nav_page"], page_home_dashboard)
    handler(api_call, selected_ws, user)


if __name__ == "__main__":
    main()
