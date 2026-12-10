import json
import logging
from typing import Optional
import httpx

from app.ai.provider import AIExplanation

logger = logging.getLogger("medimesh.ai")


def call_gemini_json(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float = 15.0,
) -> Optional[AIExplanation]:
    if not api_key.strip():
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        return AIExplanation(
            summary=str(parsed.get("summary", "")),
            why=[str(x) for x in parsed.get("why", [])],
            affected_facilities=[str(x) for x in parsed.get("affected_facilities", [])],
            recommended_actions=[str(x) for x in parsed.get("recommended_actions", [])],
            caveats=[str(x) for x in parsed.get("caveats", [])],
            cited_fact_ids=[str(x) for x in parsed.get("cited_fact_ids", [])],
            mode="llm",
            validation_passed=True,
        )
    except Exception as exc:
        logger.warning("Gemini call failed, falling back to deterministic template: %s", exc)
        return None
