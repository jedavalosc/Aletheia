"""Provider-agnostic model calls for agents: Anthropic or any OpenAI-compatible API."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass

import httpx


class ProviderUnavailable(RuntimeError):
    """The provider refuses the account or the model (no credit, suspended, bad key, retired model), not this request.
    Every later call will fail the same way, so the pipeline must stop instead of retrying."""


_ACCOUNT_MARKERS = ("quota", "balance", "suspended", "billing", "recharge", "insufficient", "credit")


def is_account_error(status: int, body: str) -> bool:
    if status in (401, 402, 403):
        return True
    if status == 404 and "model" in body.lower():  # retired, misspelled, or not open to this account (D69)
        return True
    return status == 429 and any(k in body.lower() for k in _ACCOUNT_MARKERS)


@dataclass
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    model: str


def complete(settings, system: str, user: str, json_mode: bool = True, max_tokens: int | None = None,
             role: str = "agent") -> Completion:
    """role 'agent' uses AGENT_*; role 'verifier' uses VERIFIER_* (the independent checker);
    role 'translator' uses TRANSLATOR_*. With OPENAI_API_KEY set, the last two default to OpenAI (D69)."""
    if role == "verifier":
        provider, model, base_url, key = (settings.verifier_provider, settings.verifier_model,
                                          settings.verifier_base_url, settings.verifier_api_key)
        thinking = settings.verifier_thinking
    elif role == "translator":
        provider, model, base_url, key = (settings.translator_provider, settings.translator_model,
                                          settings.translator_base_url, settings.translator_api_key)
        thinking = settings.translator_thinking
    else:
        provider, model, base_url, key = (settings.agent_provider, settings.agent_model,
                                          settings.agent_base_url, settings.agent_api_key)
        thinking = settings.agent_thinking
    if not key:
        raise RuntimeError(f"No API key configured for role {role}")
    mt = max_tokens or settings.agent_max_tokens
    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        r = client.messages.create(model=model, max_tokens=mt, system=system,
                                   messages=[{"role": "user", "content": user}])
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        return Completion(text, r.usage.input_tokens, r.usage.output_tokens, model)
    openai = "api.openai.com" in base_url
    payload = {"model": model, "max_completion_tokens" if openai else "max_tokens": mt,
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    if thinking and openai:
        if thinking != "enabled":  # "enabled" leaves the model's own default effort
            payload["reasoning_effort"] = "none" if thinking == "disabled" else thinking
    elif thinking:
        payload["thinking"] = {"type": thinking}
    last = None
    for attempt in range(4):
        try:
            r = httpx.post(base_url.rstrip("/") + "/chat/completions", json=payload, timeout=280,
                           headers={"Authorization": f"Bearer {key}"})
        except httpx.TransportError as e:  # dropped connection or timeout: retry like a 5xx
            last = f"{type(e).__name__}: {e}"
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code == 200:
            d = r.json()
            u = d.get("usage") or {}
            choice = d["choices"][0]
            text = choice["message"].get("content") or ""
            if not text and choice.get("finish_reason") == "length":
                raise RuntimeError(f"{model}: max_tokens={mt} exhausted before any answer (reasoning budget)")
            return Completion(text, u.get("prompt_tokens", 0), u.get("completion_tokens", 0), d.get("model", model))
        if is_account_error(r.status_code, r.text):
            raise ProviderUnavailable(f"Provider refused the account ({r.status_code}): {r.text[:300]}")
        if 400 <= r.status_code < 500 and r.status_code != 429:
            raise RuntimeError(f"Provider error {r.status_code}: {r.text[:300]}")
        last = f"{r.status_code}: {r.text[:300]}"
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Provider error: {last}")


def balance(settings, role: str = "agent") -> float | None:
    """Available balance on Moonshot (GET /users/me/balance), or None where the provider has no such endpoint
    or the call fails. Best effort: never raises."""
    base_url, key = {"verifier": (settings.verifier_base_url, settings.verifier_api_key),
                     "translator": (settings.translator_base_url, settings.translator_api_key),
                     }.get(role, (settings.agent_base_url, settings.agent_api_key))
    if not key or "moonshot" not in (base_url or ""):
        return None
    try:
        r = httpx.get(base_url.rstrip("/") + "/users/me/balance", timeout=20, headers={"Authorization": f"Bearer {key}"})
        if r.status_code != 200:
            return None
        return float(r.json()["data"]["available_balance"])
    except Exception:  # noqa: BLE001
        return None


def parse_json(text: str) -> dict:
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    a, b = t.find("{"), t.rfind("}")
    return json.loads(t[a:b + 1])
