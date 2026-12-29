"""Optional LLM classifier. Off unless the user enables it and supplies a key."""

from __future__ import annotations

import json
from typing import Any

from free_piano_hunter.classify import Classification, listing_text
from free_piano_hunter.config import AppConfig, llm_api_key
from free_piano_hunter.errors import HunterError
from free_piano_hunter.http import HTTP

SYSTEM = """You classify used-piano classified ads.
Target: FREE electric, digital, or electronic 88-key / full-size keyboards with weighted keys,
hammer action, graded hammer, GHA, or progressive hammer action.
Reject acoustic uprights and grands unless they say electric/digital.
Reject short or unweighted keyboards and accessories (bench, stand, cover, pedals).
Return JSON only: {"status":"match|possible|rejected|near_miss","reason":"...","keys":88 or null,"action":"..."}
"""


def _openai_chat(http: HTTP, base_url: str, api_key: str, model: str, user: str) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    response = http.post_json("llm", url, payload, headers=headers)
    body = json.loads(response["body"])
    return body["choices"][0]["message"]["content"]


def _gemini(http: HTTP, api_key: str, model: str, user: str) -> str:
    model = model or "gemini-2.0-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": SYSTEM + "\n\n" + user}]}],
        "generationConfig": {"temperature": 0},
    }
    response = http.post_json("llm", url, payload)
    body = json.loads(response["body"])
    return body["candidates"][0]["content"]["parts"][0]["text"]


def _parse_json_blob(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        raise HunterError("LLM did not return JSON")
    return json.loads(text[start : end + 1])


def classify_with_llm(http: HTTP, cfg: AppConfig, item: dict[str, Any], baseline: Classification) -> Classification:
    section = cfg.section("classify")
    if not section.get("llm_enabled"):
        return baseline
    provider = str(section.get("llm_provider") or "openai").lower()
    model = str(section.get("llm_model") or "")
    base = str(section.get("llm_base_url") or "")
    key = llm_api_key(provider)
    user = json.dumps(
        {
            "title": item.get("title"),
            "price": item.get("price"),
            "description": (item.get("description") or "")[:4000],
            "url": item.get("url"),
            "builtin": baseline.as_dict(),
            "text": listing_text(item)[:4000],
        },
        ensure_ascii=False,
    )
    try:
        if provider == "gemini":
            if not key:
                raise HunterError("GEMINI_API_KEY is not set")
            raw = _gemini(http, key, model, user)
        elif provider == "ollama":
            raw = _openai_chat(http, base or "http://127.0.0.1:11434/v1", key, model or "llama3.1", user)
        elif provider == "xai":
            if not key:
                raise HunterError("XAI_API_KEY is not set")
            raw = _openai_chat(http, base or "https://api.x.ai/v1", key, model or "grok-2-latest", user)
        else:
            if provider != "ollama" and not key:
                raise HunterError("OPENAI_API_KEY or FPH_LLM_API_KEY is not set")
            raw = _openai_chat(http, base or "https://api.openai.com/v1", key, model or "gpt-4o-mini", user)
        parsed = _parse_json_blob(raw)
        status = str(parsed.get("status") or baseline.status)
        if status not in {"match", "possible", "rejected", "near_miss"}:
            status = baseline.status
        reasons = list(baseline.reasons) + [f"LLM ({provider}): {parsed.get('reason') or status}"]
        return Classification(
            status=status,
            score=baseline.score,
            reasons=reasons,
            model=baseline.model,
            keys=parsed.get("keys") if parsed.get("keys") is not None else baseline.keys,
            action=parsed.get("action") or baseline.action,
            free_confirmed=baseline.free_confirmed,
            llm_used=True,
        )
    except Exception as exc:
        baseline.reasons.append(f"LLM classifier skipped: {exc}")
        return baseline
