"""With OPENAI_API_KEY, checking and translation go to OpenAI; without it everything stays on Kimi (D69)."""
import httpx
import pytest

from app import llm
from app.config import Settings

ENV = ("CHAT", "AGENT", "VERIFIER", "TRANSLATOR")


@pytest.fixture
def kimi(monkeypatch):
    for role in ENV:
        for k in ("PROVIDER", "MODEL", "BASE_URL", "API_KEY", "THINKING"):
            monkeypatch.delenv(f"{role}_{k}", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("CHAT_PROVIDER", "openai_compatible")
    monkeypatch.setenv("CHAT_BASE_URL", "https://api.moonshot.ai/v1")
    monkeypatch.setenv("CHAT_MODEL", "kimi-k3")
    monkeypatch.setenv("CHAT_API_KEY", "kimi-key")
    return monkeypatch


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def post(url, json, headers, **k):
        calls.append({"url": url, "json": json, "auth": headers["Authorization"]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}], "model": json["model"],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
    monkeypatch.setattr(llm.httpx, "post", post)
    return calls


@pytest.mark.parametrize("value", [None, ""])  # GitHub passes a missing secret as an empty string
def test_without_the_key_everything_stays_on_kimi(kimi, sent, value):
    if value is not None:
        kimi.setenv("OPENAI_API_KEY", value)
    for role in ("agent", "verifier", "translator"):
        llm.complete(Settings(), "s", "u", role=role)
    assert [c["json"]["model"] for c in sent] == ["kimi-k3", "kimi-k2.6", "kimi-k3"]
    assert all(c["url"].startswith("https://api.moonshot.ai") and c["auth"] == "Bearer kimi-key" for c in sent)
    assert all(c["json"]["thinking"] == {"type": "disabled"} and "max_tokens" in c["json"] for c in sent)


def test_with_the_key_only_checking_and_translation_move(kimi, sent):
    kimi.setenv("OPENAI_API_KEY", "oa-key")
    kimi.setenv("AGENT_THINKING", "disabled")
    kimi.setenv("VERIFIER_THINKING", "disabled")
    for role in ("agent", "verifier", "translator"):
        llm.complete(Settings(), "s", "u", role=role)
    assert sent[0]["auth"] == "Bearer kimi-key" and sent[0]["json"]["model"] == "kimi-k3"
    for c in sent[1:]:
        assert c["url"] == "https://api.openai.com/v1/chat/completions" and c["auth"] == "Bearer oa-key"
        assert c["json"]["model"] == "gpt-6.1-terra" and c["json"]["reasoning_effort"] == "none"
        assert "max_completion_tokens" in c["json"] and "max_tokens" not in c["json"] and "thinking" not in c["json"]


def test_one_role_can_be_overridden(kimi):
    kimi.setenv("OPENAI_API_KEY", "oa-key")
    kimi.setenv("TRANSLATOR_MODEL", "kimi-k3")
    s = Settings()
    assert (s.translator_model, s.translator_api_key) == ("kimi-k3", "kimi-key")
    assert (s.verifier_model, s.verifier_api_key) == ("gpt-6.1-terra", "oa-key")


def test_each_model_is_billed_at_its_own_price(kimi):
    s = Settings()
    assert s.price_for("agent") == (300, 1500) and s.price_for("verifier") == (95, 400)
    kimi.setenv("OPENAI_API_KEY", "oa-key")
    assert Settings().price_for("translator") == (100, 500)
    kimi.setenv("AGENT_MODEL", "other")
    assert Settings().price_for("agent") == (300, 1500)  # unknown model: AGENT_PRICE_* defaults


def test_preflight_stops_when_only_the_checker_model_is_retired(kimi, monkeypatch):
    from app.pipeline import weekly

    def post(url, json, **k):
        if json["model"] == "kimi-k2.6":
            return httpx.Response(404, text='{"error":{"message":"Not found the model kimi-k2.6"}}')
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    monkeypatch.setattr(llm.httpx, "post", post)
    monkeypatch.setattr(weekly, "balance", lambda cfg, role="agent": None)
    with pytest.raises(llm.ProviderUnavailable):
        weekly.preflight()


def test_check_models_reports_each_role_and_a_refused_translation(kimi, monkeypatch):
    from app.agents.modelcheck import check_models

    def post(url, json, **k):
        if "Trump" in json["messages"][1]["content"]:
            return httpx.Response(400, text='{"error":{"type":"content_filter"}}')
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})
    monkeypatch.setattr(llm.httpx, "post", post)
    rows = check_models()
    assert [r["ok"] for r in rows] == [True, True, True, False, False]
    assert "content_filter" in rows[3]["erro"]
