"""Unified LLM client supporting Gemini, OpenAI, and offline deterministic fallback."""

import json
import logging
from typing import Optional
from backend.config import GEMINI_API_KEY, GEMINI_MODEL, OPENAI_API_KEY, OPENAI_MODEL

logger = logging.getLogger(__name__)


def has_llm_key() -> bool:
    return bool(GEMINI_API_KEY or OPENAI_API_KEY)


def generate_text(
    prompt: str,
    system_prompt: str = "You are PrismPM, an evidence-grounded AI Product Manager Copilot.",
    response_mime_type: Optional[str] = None,
) -> Optional[str]:
    """Call configured LLM (Gemini or OpenAI). Returns None if no API key is configured or call fails."""
    if GEMINI_API_KEY:
        try:
            import google.generativeai as genai
            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel(GEMINI_MODEL, system_instruction=system_prompt)
            kwargs = {}
            if response_mime_type:
                kwargs["generation_config"] = genai.types.GenerationConfig(
                    response_mime_type=response_mime_type
                )
            resp = model.generate_content(prompt, **kwargs)
            if resp and resp.text:
                return resp.text.strip()
        except Exception as exc:
            logger.warning("Gemini API call failed, falling back: %s", exc)

    if OPENAI_API_KEY:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY)
            kwargs = {}
            if response_mime_type == "application/json":
                kwargs["response_format"] = {"type": "json_object"}
            resp = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                **kwargs,
            )
            content = resp.choices[0].message.content
            if content:
                return content.strip()
        except Exception as exc:
            logger.warning("OpenAI API call failed, falling back: %s", exc)

    return None


def _extract_json_text(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
    return cleaned.strip()


def generate_json(prompt: str, system_prompt: str = "Return valid JSON only.") -> Optional[dict]:
    """Attempt to generate structured JSON from the configured LLM, retrying once on parse failure."""
    if not has_llm_key():
        return None

    for attempt in range(2):
        raw = generate_text(
            prompt,
            system_prompt=system_prompt,
            response_mime_type="application/json",
        )
        if not raw:
            return None
        cleaned = _extract_json_text(raw)
        try:
            parsed = json.loads(cleaned, strict=False)
            if isinstance(parsed, dict):
                return parsed
            logger.warning("LLM JSON output was not a dict on attempt %d", attempt + 1)
        except json.JSONDecodeError as exc:
            logger.warning("LLM JSON parse failed on attempt %d: %s", attempt + 1, exc)
    return None
