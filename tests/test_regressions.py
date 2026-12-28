"""Regression tests covering Bugs 1-23 (no external API keys required)."""

import json
import os
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_regressions.db"

from agents import llm_client  # noqa: E402
from agents.feature_agent import group_feature_requests  # noqa: E402
from agents.prd_agent import generate_prd  # noqa: E402
from agents.sentiment_agent import analyze_sentiment  # noqa: E402
from agents.theme_agent import classify_theme, extract_themes  # noqa: E402
from backend.main import app  # noqa: E402
from database import crud, models  # noqa: E402
from database.connection import Base, SessionLocal, engine  # noqa: E402
from frontend.app import clear_user_session  # noqa: E402
from frontend.pages_output import get_workspace_chat_history  # noqa: E402
from preprocessing.pii_redaction import redact_pii  # noqa: E402
from rag import embeddings, vector_store  # noqa: E402


def setup_module():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def teardown_module():
    engine.dispose()
    db_path = Path("test_regressions.db")
    if db_path.exists():
        db_path.unlink()


def test_bug_1_and_2_session_clear_and_workspace_chat_isolation():
    state = {
        "token": "tok_123",
        "user": {"email": "a@b.com"},
        "chat_history": {},
        "selected_problem_theme": "SSO",
        "last_analysis_ts": "2026-12-28 10:00",
        "token_usage_log": [{"Total Tokens": 100}],
        "cfg_impact": 0.6,
        "nav_page": "AI Assistant",
    }
    h1 = get_workspace_chat_history(state, "ws_1")
    h1.append({"q": "ws1 question", "a": {"answer": "ws1 answer"}})
    h2 = get_workspace_chat_history(state, "ws_2")
    assert len(h2) == 0  # Bug 2: ws_2 does not see ws_1 chat

    clear_user_session(state)
    assert state["token"] is None
    assert state["user"] is None
    assert state["nav_page"] == "Home / Dashboard"
    assert "chat_history" not in state
    assert "selected_problem_theme" not in state
    assert "last_analysis_ts" not in state
    assert "token_usage_log" not in state
    assert "cfg_impact" not in state


def test_bug_3_and_4_indian_phone_name_address_and_product_allowlist():
    text = (
        "My name is Raj Kumar and my address is 12 MG Road Cuttack. "
        "Call +91 98765 43210 or 09876543210. "
        "Slack, Trello, and Zoom work fine; price is $19.99, rating 4.5, date 2026-11-01, id rev_9876543210."
    )
    redacted, changed = redact_pii(text)
    assert changed is True
    assert "Raj Kumar" not in redacted
    assert "12 MG Road Cuttack" not in redacted
    assert "+91 98765 43210" not in redacted
    assert "09876543210" not in redacted
    assert "[NAME_REDACTED]" in redacted
    assert "[ADDRESS_REDACTED]" in redacted
    assert "[PHONE_REDACTED]" in redacted
    # Product names, prices, ratings, dates, review IDs preserved
    assert "Slack" in redacted
    assert "Trello" in redacted
    assert "Zoom" in redacted
    assert "$19.99" in redacted
    assert "4.5" in redacted
    assert "2026-11-01" in redacted
    assert "rev_9876543210" in redacted


def test_bug_8_generate_json_strict_false_and_retry():
    raw_with_control_char = '{"title": "PRD: Login",\n"problem_statement": "Line 1\nLine 2"}'
    with patch.object(llm_client, "has_llm_key", return_value=True), patch.object(
        llm_client, "generate_text", side_effect=["not json", raw_with_control_char]
    ) as mock_gen:
        parsed = llm_client.generate_json("make prd")
        assert parsed is not None
        assert parsed["title"] == "PRD: Login"
        assert "Line 1\nLine 2" in parsed["problem_statement"]
        assert mock_gen.call_count == 2


def test_bug_9_and_10_no_invented_features_and_no_praise_as_problem():
    feedback = [
        {"feedback_id": "fb_11111111", "customer_id": "c1", "feedback_text": "Team coordination is smooth, the app is easy", "sentiment": "positive", "rating": 5, "is_duplicate": False},
        {"feedback_id": "fb_22222222", "customer_id": "c2", "feedback_text": "Streaming video buffers every 10 seconds on Wi-Fi", "sentiment": "negative", "rating": 1, "is_duplicate": False},
        {"feedback_id": "fb_33333333", "customer_id": "c3", "feedback_text": "Please fix buffering and subtitle lag on Android", "sentiment": "negative", "rating": 2, "is_duplicate": False},
    ]
    themes = [{"theme_name": "Streaming Playback", "description": "Playback issues", "mention_count": 3, "unique_customer_count": 3, "negative_ratio": 0.67, "positive_ratio": 0.33, "supporting_feedback_ids": ["fb_11111111", "fb_22222222", "fb_33333333"]}]
    features = group_feature_requests(feedback, themes)
    assert len(features) == 1
    desc_lower = features[0]["description"].lower()
    assert "csv" not in desc_lower and "okta" not in desc_lower and "tax" not in desc_lower

    prd = generate_prd(features[0], feedback)
    assert prd["generation_source"] == "template"
    reqs_joined = " ".join(prd["requirements"])
    assert "smooth" not in reqs_joined.lower()
    assert "fb_22222" in reqs_joined or "fb_33333" in reqs_joined


def test_bug_11_and_12_word_boundaries_and_dynamic_themes():
    t1, _ = classify_theme("This app is excellent and super quick to open.")
    assert t1 != "Reporting & Export"  # 'excellent' must not match 'excel'
    assert t1 != "UI & Dark Mode"      # 'quick' must not match 'ui'

    # Non-B2B streaming dataset should dynamically cluster rather than dump all into General Product Feedback
    streaming_reviews = [
        {"feedback_id": f"s{i}", "customer_id": f"u{i}", "feedback_text": txt, "sentiment": "negative", "is_duplicate": False}
        for i, txt in enumerate([
            "Video buffering constantly during live sports stream",
            "Live stream keeps buffering at 1080p resolution",
            "4K streaming playback buffers every few minutes",
            "Audio and subtitles are out of sync on smart TV",
            "Subtitles disappear when casting to Chromecast",
            "Caption font size and subtitle sync need fixing",
            "Download for offline viewing fails on iPad",
            "Offline downloads expire after 24 hours unexpectedly",
        ])
    ]
    themes = extract_themes(streaming_reviews)
    theme_names = [t["theme_name"] for t in themes]
    assert "General Product Feedback" not in theme_names
    assert len(themes) >= 2


def test_bug_14_rating_overrides_misleading_words():
    s1 = analyze_sentiment("Good concept, nice design", rating=1)
    assert s1["sentiment"] == "negative"
    s5 = analyze_sentiment("No crash, fixed my error", rating=5)
    assert s5["sentiment"] == "positive"


def test_bug_15_gemini_defaults_and_collection_per_model():
    import importlib
    import backend.config as cfg
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("GEMINI_MODEL", None)
        os.environ.pop("GEMINI_EMBEDDING_MODEL", None)
        with patch("dotenv.load_dotenv"):
            importlib.reload(cfg)
            assert cfg.GEMINI_MODEL == "gemini-3.5-flash-lite"
            assert cfg.GEMINI_EMBEDDING_MODEL == "gemini-embedding-001"
    importlib.reload(cfg)
    c_local = vector_store._collection_name("ws-abc", "local_256")
    c_gem = vector_store._collection_name("ws-abc", "gemini_gemini-embedding-001_3072")
    assert c_local != c_gem


def test_api_bugs_5_6_7_13_16_17_18_19_21_22():
    with TestClient(app) as client:
        # Bug 21: invalid email rejected on register
        bad_reg = client.post("/auth/register", json={"name": "Bad User", "email": "not-an-email", "password": "password123"})
        assert bad_reg.status_code == 422

        # Valid registration
        reg = client.post("/auth/register", json={"name": "PM Tester", "email": "pm.tester@prismpm.dev", "password": "password123"})
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        ws_id = client.get("/workspaces", headers=headers).json()[0]["workspace_id"]

        # Bug 16 & 17: corrupt PDF and DOCX return 400 (not 500)
        bad_pdf = client.post(f"/workspaces/{ws_id}/upload", headers=headers, files={"file": ("broken.pdf", b"not-a-pdf", "application/pdf")})
        assert bad_pdf.status_code == 400
        bad_docx = client.post(
            f"/workspaces/{ws_id}/upload",
            headers=headers,
            files={"file": ("broken.docx", b"not-a-docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_docx.status_code == 400

        # Upload sample feedback & analyze
        sample_fb = Path(__file__).resolve().parent.parent / "data" / "sample_feedback.csv"
        assert client.post(f"/workspaces/{ws_id}/upload", headers=headers, files={"file": ("sample_feedback.csv", sample_fb.read_bytes(), "text/csv")}).status_code == 200
        assert client.post(f"/workspaces/{ws_id}/analyze", headers=headers).status_code == 200

        # Bug 22: invalid pm_approved rejected with 422
        priorities = client.get(f"/workspaces/{ws_id}/priorities", headers=headers).json()
        fid_0 = priorities[0]["feature_id"]
        fid_1 = priorities[1]["feature_id"]
        bad_status = client.patch(f"/workspaces/{ws_id}/priorities/{fid_0}", headers=headers, json={"pm_approved": "maybe"})
        assert bad_status.status_code == 422

        # Bug 19: override score 0.0 is valid and sorts to bottom; high override sorts to top
        assert client.patch(f"/workspaces/{ws_id}/priorities/{fid_0}", headers=headers, json={"pm_override_score": 0.0, "pm_approved": "rejected", "pm_notes": "Out of scope"}).status_code == 200
        assert client.patch(f"/workspaces/{ws_id}/priorities/{fid_1}", headers=headers, json={"pm_override_score": 99.0, "pm_approved": "approved", "pm_notes": "Keep this!"}).status_code == 200
        reordered = client.get(f"/workspaces/{ws_id}/priorities", headers=headers).json()
        assert reordered[0]["feature_id"] == fid_1
        assert reordered[-1]["feature_id"] == fid_0

        # Bug 18: generate PRD and save edited markdown
        prd = client.post(f"/workspaces/{ws_id}/generate-prd", headers=headers, json={"feature_id": fid_1, "include_user_stories": True}).json()
        prd_id = prd["prd_id"]
        saved_prd = client.patch(f"/workspaces/{ws_id}/prds/{prd_id}", headers=headers, json={"markdown_content": "# Custom Edited PRD"}).json()
        assert saved_prd["markdown_content"] == "# Custom Edited PRD"

        # Bug 5 & 6: re-running analysis preserves PM decisions, override scores, notes, and PRDs
        assert client.post(f"/workspaces/{ws_id}/analyze", headers=headers).status_code == 200
        after_prds = client.get(f"/workspaces/{ws_id}/prds", headers=headers).json()
        assert len(after_prds) == 1
        assert after_prds[0]["markdown_content"] == "# Custom Edited PRD"
        after_prios = {p["feature_id"]: p for p in client.get(f"/workspaces/{ws_id}/priorities", headers=headers).json()}
        assert after_prios[fid_1]["pm_approved"] == "approved"
        assert after_prios[fid_1]["pm_override_score"] == 99.0
        assert after_prios[fid_1]["pm_notes"] == "Keep this!"

        # Bug 7: delete_prd deletes associated user stories too
        db = SessionLocal()
        try:
            assert len(crud.get_user_stories_for_prd(db, ws_id, prd_id)) >= 1
            assert crud.delete_prd(db, ws_id, prd_id) is True
            assert len(crud.get_user_stories_for_prd(db, ws_id, prd_id)) == 0
        finally:
            db.close()

        # Bug 13: pagination works cleanly when limit/offset passed, and returns all when omitted
        all_fb = client.get(f"/workspaces/{ws_id}/feedback", headers=headers).json()
        page_fb = client.get(f"/workspaces/{ws_id}/feedback?limit=5&offset=0", headers=headers).json()
        assert len(page_fb) == 5
        assert len(all_fb) > 5
