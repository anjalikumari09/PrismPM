"""Chat and per-user state must not carry over between users or workspaces."""

from pathlib import Path

import httpx
import pytest

testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
WORKSPACES = [{"workspace_id": "ws1", "workspace_name": "One"}, {"workspace_id": "ws2", "workspace_name": "Two"}]


@pytest.fixture
def app(monkeypatch):
    def fake_request(self, method, url, **kwargs):
        return httpx.Response(200, json=WORKSPACES if str(url).endswith("/workspaces") else [], request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.Client, "request", fake_request)
    at = testing.AppTest.from_file(APP, default_timeout=60)
    at.session_state["token"] = "t"
    at.session_state["user"] = {"name": "Asha", "email": "asha@example.com"}
    at.session_state["nav_page"] = "AI Assistant"
    at.session_state["chat_history_ws1"] = [{"q": "private question", "a": {"answer": "private answer", "citations": []}}]
    return at.run()


def page_text(at):
    return " ".join(m.value for m in at.markdown)


def test_chat_is_kept_per_workspace(app):
    assert not app.exception
    assert "private question" in page_text(app)
    app.selectbox(key="active_ws_select").select("Two").run()
    assert "private question" not in page_text(app)


def test_sign_out_clears_all_user_state(app):
    app.button(key="sidebar_signout").click().run()
    assert not app.exception
    assert app.session_state["token"] is None
    assert "chat_history_ws1" not in app.session_state
