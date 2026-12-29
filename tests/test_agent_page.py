"""The AI Agent page runs to an approval and shows the buttons."""

from pathlib import Path

import httpx
import pytest

testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
RUN = {"run_id": "r1", "workspace_id": "ws1", "goal": "Write a PRD", "status": "running", "steps": [], "pending": None, "answer": None, "warnings": [], "created_at": "2026-12-28T10:00:00"}
STEP = {"n": 1, "tool": "list_priorities", "args": {}, "why": "See <b>ranks</b>", "by": "llm", "result": "1. Login", "ok": True, "ms": 5, "in_chars": 400, "out_chars": 40}


def test_page_shows_steps_and_asks_for_approval(monkeypatch):
    calls = []

    def fake_request(self, method, url, **kwargs):
        path = str(url).split(":8000", 1)[-1]
        calls.append((method, path, kwargs.get("json")))
        if path == "/workspaces":
            body = [{"workspace_id": "ws1", "workspace_name": "One"}]
        elif path.endswith("/step") and not any(c[1].endswith("/decision") for c in calls):
            body = {**RUN, "steps": [STEP], "status": "awaiting_approval", "pending": {"tool": "write_prd", "args": {"feature": "Login"}, "why": "", "preview": "Writes a PRD"}}
        elif path.endswith("/decision"):
            body = {**RUN, "steps": [STEP, {**STEP, "n": 2, "tool": "write_prd"}]}
        elif method == "GET" and path.endswith("/runs/r1") and any(c[1].endswith("/decision") for c in calls):
            body = {**RUN, "steps": [STEP], "status": "done", "answer": "All **done**"}
        elif method == "GET" and path.endswith("/runs"):
            body = []
        else:
            body = RUN
        return httpx.Response(200, json=body, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.Client, "request", fake_request)
    at = testing.AppTest.from_file(APP, default_timeout=60)
    at.session_state["token"], at.session_state["user"], at.session_state["nav_page"] = "t", {"name": "Asha", "email": "a@example.com"}, "AI Agent"
    at.run()
    at.button(key="agent_Find the top problem and write a PRD for it").click().run()
    assert not at.exception
    assert any("Approve this step" in m.value for m in at.markdown) and any("&lt;b&gt;ranks" in m.value for m in at.markdown)
    assert any("Writes a PRD" in m.value and "pre-wrap" in m.value for m in at.markdown), "long approval text must wrap"
    assert at.session_state["token_usage_log"][0]["Input Tokens"] == 100
    at.button(key="agent_Approve").click().run()
    assert not at.exception and ("POST", "/workspaces/ws1/agent/runs/r1/decision", {"approved": True, "note": None}) in calls
    assert any("All **done**" in m.value for m in at.markdown)
