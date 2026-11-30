"""Optional LLM narrative review.

Disabled by default. It only runs when PR_SCOUT_LLM=1 and an API key is
present in the environment (OPENAI_API_KEY). The key is never logged, never
written to disk, and never sent anywhere except the configured chat
completions endpoint. Without a key, pr-scout still reviews fully offline
using its heuristic checks — the LLM layer only adds prose on top.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
_TIMEOUT_SECONDS = 30

_SYSTEM_PROMPT = (
    "You are a senior code reviewer. Given a diff summary and the findings "
    "of an automated review, write a short, concrete review: the two or three "
    "most important things to fix, in order, and one thing the change does "
    "well. Keep it under 150 words. Do not invent code that is not in the diff."
)


def llm_enabled() -> bool:
    return os.environ.get("PR_SCOUT_LLM") == "1"


def narrative_review(summary: str, findings_text: str) -> str | None:
    """Return an LLM-written review, or None when the layer is disabled.

    Raises RuntimeError with a plain message (no key material) when the
    layer is enabled but misconfigured or the API call fails.
    """
    if not llm_enabled():
        return None
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "PR_SCOUT_LLM=1 but OPENAI_API_KEY is not set; "
            "set it in the environment or unset PR_SCOUT_LLM"
        )
    model = os.environ.get("PR_SCOUT_MODEL", DEFAULT_MODEL)
    base_url = os.environ.get("PR_SCOUT_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Diff summary:\n{summary}\n\nFindings:\n{findings_text}"},
        ],
        "temperature": 0.2,
    }).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"LLM request failed with HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM request failed: {exc.reason}") from exc
    try:
        return body["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError) as exc:
        raise RuntimeError("LLM response was missing the expected content") from exc
