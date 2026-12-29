"""AI Agent page: give a goal, watch each step, approve anything that changes the workspace."""

import streamlit as st

from frontend.components import render_page_header
from frontend.styles import escape_html
from frontend.token_tracker import record_token_counts

NAMES = {
    "workspace_overview": "Looked at the workspace", "list_priorities": "Checked the priorities", "search_feedback": "Searched customer feedback",
    "check_conflicts": "Compared feedback with usage", "run_analysis": "Run the analysis", "write_prd": "Write a PRD", "build_roadmap": "Build the roadmap", "finish": "Tried to answer",
}
EXAMPLES = ["What is our biggest customer problem?", "Find the top problem and write a PRD for it", "Plan the roadmap and explain the first item"]
STATUS = {"running": ("Working", ""), "working": ("Working", ""), "awaiting_approval": ("Needs your approval", "prism-badge-amber"), "done": ("Finished", "prism-badge-green"), "stopped": ("Stopped", "prism-badge-slate")}


def _plain(text: str) -> None:
    """Show text exactly as it is, but let long lines wrap. st.text cuts them off."""
    st.markdown(f'<div style="white-space:pre-wrap;font-size:0.9rem;margin-bottom:0.6rem;">{escape_html(text)}</div>', unsafe_allow_html=True)


def _name(tool: str) -> str:
    return NAMES.get(tool, tool.replace("_", " ").capitalize())


def _show_steps(run: dict) -> None:
    label, badge = STATUS.get(run["status"], (run["status"], ""))
    st.markdown(
        f'<div class="prism-card"><span class="prism-badge {badge}">{label}</span><div style="font-weight:700;margin-top:8px;">{escape_html(run["goal"])}</div></div>',
        unsafe_allow_html=True,
    )
    for s in run["steps"]:
        mark, badge = ("Done", "prism-badge-green") if s["ok"] else (("Declined", "prism-badge-slate") if s["by"] == "pm" else ("Didn't work", "prism-badge-amber"))
        detail = ", ".join(str(v) for v in s["args"].values())
        st.markdown(
            f"""<div class="prism-card">
                <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;">
                    <b>{s['n']}. {escape_html(_name(s['tool']))}{': ' + escape_html(detail) if detail else ''}</b>
                    <span class="prism-badge {badge}">{mark}</span>
                </div>
                <div style="font-size:0.86rem;color:#475569;">{escape_html(s['why'])}</div>
            </div>""",
            unsafe_allow_html=True,
        )
        with st.expander("See the result", expanded=False):
            _plain(s["result"])


def _record_tokens(step: dict) -> None:
    if step.get("in_chars"):
        record_token_counts("AI Agent", round(step["in_chars"] / 4), round(step["out_chars"] / 4))


def page_ai_agent(api_call, workspace: dict, user: dict):
    ws_id = workspace["workspace_id"]
    base, key = f"/workspaces/{ws_id}/agent/runs", f"agent_run_{ws_id}"
    render_page_header(
        "AI Agent",
        "Give it a goal. It chooses the steps, and asks you before it changes anything.",
        workspace["workspace_name"], user, st.session_state.get("last_analysis_ts"),
    )

    with st.form("agent_goal_form"):
        goal = st.text_input("What should the agent do?", placeholder=EXAMPLES[1], max_chars=500)
        start = st.form_submit_button("Start")
    for col, text in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        if col.button(text, key=f"agent_{text}"):
            goal, start = text, True
    if start and goal.strip():
        run = api_call("POST", base, json={"goal": goal.strip()})
        if run:
            st.session_state[key] = run["run_id"]

    run = api_call("GET", f"{base}/{st.session_state[key]}") if st.session_state.get(key) else None
    if run:
        stop = st.empty()
        if run["status"] in ("running", "working", "awaiting_approval") and stop.button("Stop", key="agent_stop"):
            run = api_call("POST", f"{base}/{run['run_id']}/stop") or run
            stop.empty()

        # One request per step, so each one appears as soon as it is done.
        area, busy = st.empty(), st.empty()
        while run["status"] == "running":
            with area.container():
                _show_steps(run)
            busy.info("Choosing the next step...")
            done = len(run["steps"])
            latest = api_call("POST", f"{base}/{run['run_id']}/step", timeout=120.0)
            busy.empty()
            if not latest:
                st.button("Try again", key="agent_retry")
                return
            run = latest
            for step in run["steps"][done:]:
                _record_tokens(step)
        with area.container():
            _show_steps(run)
        if run["status"] in ("done", "stopped"):
            stop.empty()

        if run["status"] == "working":
            st.info("The agent is still working on this step.")
            st.button("Refresh", key="agent_refresh")
        if run["status"] == "awaiting_approval":
            _ask(api_call, base, run)
        if run["status"] == "done":
            st.markdown("#### Answer")
            st.markdown(run["answer"])
            for note in run["warnings"]:
                st.warning(note)
            if any(s["by"] == "rules" for s in run["steps"]):
                st.caption("Some steps used the fixed order, because no LLM answered. Add an API key in .env to let the agent choose.")

    past = [r for r in api_call("GET", base) or [] if not run or r["run_id"] != run["run_id"]]
    if past:
        st.markdown("#### Earlier runs")
        for r in past[:8]:
            left, right = st.columns([5, 1])
            left.write(f"{r['created_at'][:10]}: {r['goal']} ({STATUS.get(r['status'], (r['status'],))[0]})")
            if right.button("Open", key=f"agent_open_{r['run_id']}"):
                st.session_state[key] = r["run_id"]
                st.experimental_rerun()


def _ask(api_call, base: str, run: dict) -> None:
    ask = run["pending"]
    st.markdown(f"#### Approve this step? {_name(ask['tool'])}")
    if ask["why"]:
        _plain(f"Why: {ask['why']}")
    _plain(ask["preview"])
    note = st.text_input("Reason, if you decline (optional)", key=f"agent_note_{run['run_id']}_{len(run['steps'])}", max_chars=300)
    yes, no, _ = st.columns([1, 1, 4])
    for col, label, approved in ((yes, "Approve", True), (no, "Decline", False)):
        if col.button(label, key=f"agent_{label}"):
            with st.spinner("Working on it..."):
                res = api_call("POST", f"{base}/{run['run_id']}/decision", json={"approved": approved, "note": note or None}, timeout=180.0)
            if res:
                _record_tokens(res["steps"][-1])
                st.experimental_rerun()
