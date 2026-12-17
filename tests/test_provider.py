"""When the model account is refused (no credit, suspended, bad key) the pipeline stops and says so (D61)."""
import httpx
import pytest

from app import llm

QUOTA = ('{"error":{"message":"Your account org-x <ak-y> is suspended due to insufficient balance, please recharge '
         'your account or check your plan and billing details","type":"exceeded_current_quota_error"}}')
LOW = '{"error":{"message":"Your credit balance is running low for account <org-x>, please recharge immediately"}}'


def test_account_errors_are_told_apart_from_rate_limits():
    assert llm.is_account_error(429, QUOTA) and llm.is_account_error(429, LOW)
    assert llm.is_account_error(401, "invalid key") and llm.is_account_error(402, "")
    assert not llm.is_account_error(429, '{"error":{"message":"rate limit reached, slow down"}}')
    assert not llm.is_account_error(500, QUOTA)


class _Cfg:
    agent_provider, agent_model, agent_base_url, agent_api_key = "openai_compatible", "kimi-k3", "https://api.moonshot.ai/v1", "k"
    agent_max_tokens, agent_thinking = 100, "disabled"


def test_quota_error_is_not_retried(monkeypatch):
    calls = []

    def post(url, **k):
        calls.append(url)
        return httpx.Response(429, text=QUOTA)
    monkeypatch.setattr(llm.httpx, "post", post)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    with pytest.raises(llm.ProviderUnavailable):
        llm.complete(_Cfg(), "s", "u")
    assert len(calls) == 1


def test_plain_rate_limit_is_still_retried(monkeypatch):
    calls = []

    def post(url, **k):
        calls.append(url)
        return httpx.Response(429, text='{"error":{"message":"rate limit"}}')
    monkeypatch.setattr(llm.httpx, "post", post)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError) as e:
        llm.complete(_Cfg(), "s", "u")
    assert not isinstance(e.value, llm.ProviderUnavailable) and len(calls) == 4


def _pipeline_env(monkeypatch):
    monkeypatch.setenv("AGENT_API_KEY", "k")
    monkeypatch.setenv("VERIFIER_API_KEY", "k")


def test_pipeline_stops_before_collection_when_account_refused(demo_db, monkeypatch):
    from sqlalchemy import select
    from app import models as m
    from app.db import session
    from app.pipeline import weekly
    from app.seed.brasil import seed_brasil
    with session() as s:
        seed_brasil(s)
    _pipeline_env(monkeypatch)
    monkeypatch.setattr(weekly, "balance", lambda cfg, role="agent": None)

    def refuse(*a, **k):
        raise llm.ProviderUnavailable("429 insufficient balance")
    monkeypatch.setattr(weekly, "complete", refuse)
    monkeypatch.setattr(weekly, "ingest", lambda w: pytest.fail("collection must not start"))
    assert weekly.run(force=True) == 2
    with session() as s:
        items = s.scalars(select(m.ReviewItem).where(m.ReviewItem.tipo == "provedor_sem_credito")).all()
        assert len(items) == 1 and items[0].prioridad == 1
        ed = s.get(m.Edition, int(items[0].target_id))
        assert ed.estado == "borrador"
    assert weekly.run(force=True) == 2  # a second refusal updates the same pending item
    with session() as s:
        assert len(s.scalars(select(m.ReviewItem).where(m.ReviewItem.tipo == "provedor_sem_credito",
                                                        m.ReviewItem.estado == "pendiente")).all()) == 1


def test_zero_balance_stops_the_run(monkeypatch):
    from app.pipeline import weekly
    _pipeline_env(monkeypatch)
    monkeypatch.setattr(weekly, "balance", lambda cfg, role="agent": 0.0)
    monkeypatch.setattr(weekly, "complete", lambda *a, **k: pytest.fail("no call needed"))
    with pytest.raises(llm.ProviderUnavailable):
        weekly.preflight()


def test_refusal_mid_run_stops_the_agent_run(demo_db, monkeypatch):
    from app import models as m
    from app.agents.base import agent_run
    from app.db import session
    from app.seed.brasil import seed_brasil
    monkeypatch.setattr("app.agents.base.complete", lambda *a, **k: (_ for _ in ()).throw(llm.ProviderUnavailable("x")))
    with session() as s:
        seed_brasil(s)
        with pytest.raises(llm.ProviderUnavailable):
            with agent_run(s, "prueba", "BR") as run:
                rid = run.id
                for _ in range(5):
                    with run.step("agente", "t") as st:
                        run.llm(st, "s", "u", "v1")
                    pytest.fail("the second step must not start")
        row = s.get(m.AgentRun, rid)
        assert row.estado == "sin_credito"
