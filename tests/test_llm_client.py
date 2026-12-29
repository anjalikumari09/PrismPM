"""Tests for parsing structured LLM output."""

from agents import llm_client


def test_generate_json_accepts_raw_newlines_inside_strings(monkeypatch):
    monkeypatch.setattr(llm_client, "generate_text", lambda *a, **k: '```json\n{"goals": ["sync status\nboth ways"]}\n```')
    assert llm_client.generate_json("prompt") == {"goals": ["sync status\nboth ways"]}


def test_generate_json_returns_none_for_unusable_text(monkeypatch):
    monkeypatch.setattr(llm_client, "generate_text", lambda *a, **k: "Sorry, I cannot do that.")
    assert llm_client.generate_json("prompt") is None
