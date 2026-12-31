"""Runtime configuration. Everything comes from environment variables so the
same image runs locally (docker compose), in CI and on Fly.io."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _database_url() -> str:
    """DATABASE_URL, or the content of DATABASE_URL_FILE (Fly --file-secret for
    scheduled Machines). Normalised to the psycopg 3 driver for SQLAlchemy."""
    url = os.environ.get("DATABASE_URL")
    path = os.environ.get("DATABASE_URL_FILE")
    if not url and path and Path(path).exists():
        url = Path(path).read_text().strip()
    url = url or "postgresql+psycopg://aletheia@localhost:5432/aletheia"
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    return url


def _default_verifier_model() -> str:
    agent = os.environ.get("AGENT_MODEL") or os.environ.get("CHAT_MODEL", "claude-sonnet-5-5")
    alternatives = {"kimi-k3": "kimi-k2.6", "kimi-k2.6": "kimi-k3"}
    return alternatives.get(agent, agent)


OPENAI_BASE_URL = "https://api.openai.com/v1"
OPENAI_MODEL = "gpt-6.1-terra"
# List prices in US cents per million tokens (input, output), checked 2026-12-23. Used only for the spending caps
# and the run log; models not listed here use AGENT_PRICE_*.
MODEL_PRICES = {"kimi-k3": (300, 1500), "kimi-k2.6": (95, 400), "gpt-6.1-terra": (100, 500)}


def _second_provider(role: str) -> bool:
    """With OPENAI_API_KEY set, checking and translation go to OpenAI (D69), unless that role
    (VERIFIER or TRANSLATOR) has its own provider, model, address or key in the environment."""
    return bool(os.environ.get("OPENAI_API_KEY")) and not any(
        os.environ.get(f"{role}_{k}") for k in ("PROVIDER", "MODEL", "BASE_URL", "API_KEY"))


def _thinking(env: str, provider: str, model: str) -> str | None:
    """Reasoning mode for agent, verifier and translator calls: 'disabled', 'enabled', or None (send nothing).
    On OpenAI, app/llm.py sends 'disabled' as reasoning_effort "none", and accepts "low", "medium" or "high".
    Defaults to 'disabled' for Kimi models: with reasoning on, kimi-k3 spends ~10k tokens and ~5 minutes
    per extraction; with it off, ~2k tokens and ~45 s, and the claims still pass the code gates (D40)."""
    v = os.environ.get(env)
    if v is not None:
        return v.strip().lower() or None
    return "disabled" if provider == "openai_compatible" and model.startswith(("kimi-", "gpt-6")) else None


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    # Anthropic. The key is read only on the server and never sent to the client.
    anthropic_api_key: str | None = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY") or None)
    # Provider: "anthropic" (default) or "openai_compatible" (e.g. Kimi/Moonshot at https://api.moonshot.ai/v1).
    chat_provider: str = field(default_factory=lambda: os.environ.get("CHAT_PROVIDER", "anthropic"))
    chat_base_url: str = field(default_factory=lambda: os.environ.get("CHAT_BASE_URL", "https://api.moonshot.ai/v1"))
    chat_api_key: str | None = field(default_factory=lambda: os.environ.get("CHAT_API_KEY") or None)
    chat_model: str = field(default_factory=lambda: os.environ.get("CHAT_MODEL", "claude-sonnet-5-5"))
    # Reasoning models on OpenAI-compatible APIs (Kimi) spend tokens thinking before answering.
    chat_max_tokens: int = field(default_factory=lambda: _int(
        "CHAT_MAX_TOKENS", 4000 if os.environ.get("CHAT_PROVIDER", "anthropic") == "openai_compatible" else 1200))

    # How often the web process looks for an edition published elsewhere (D82).
    site_sync_seconds: int = field(default_factory=lambda: max(60, _int("SITE_SYNC_SECONDS", 3600)))

    @property
    def chat_key(self) -> str | None:
        return self.anthropic_api_key if self.chat_provider == "anthropic" else self.chat_api_key
    # Abuse and cost controls.
    chat_rate_per_ip_per_hour: int = field(default_factory=lambda: _int("CHAT_RATE_PER_IP_PER_HOUR", 30))
    chat_daily_budget_usd_cents: int = field(default_factory=lambda: _int("CHAT_DAILY_BUDGET_CENTS", 2000))
    # Approximate prices used only for the daily budget guard (cents per million tokens).
    chat_price_in_cents_per_mtok: int = field(default_factory=lambda: _int("CHAT_PRICE_IN_CENTS_PER_MTOK", 300))
    chat_price_out_cents_per_mtok: int = field(default_factory=lambda: _int("CHAT_PRICE_OUT_CENTS_PER_MTOK", 1500))
    # LGPD: conversations are kept only for quality audit, then purged.
    chat_retention_days: int = field(default_factory=lambda: _int("CHAT_RETENTION_DAYS", 30))
    # Editorial panel (HTTP Basic over TLS in production).
    admin_user: str = field(default_factory=lambda: os.environ.get("ADMIN_USER", "editor"))
    admin_password: str | None = field(default_factory=lambda: os.environ.get("ADMIN_PASSWORD") or None)
    # Where the generated static site lives.
    site_dir: Path = field(default_factory=lambda: Path(os.environ.get("SITE_DIR", str(ROOT / "build" / "site"))))
    # Render sets RENDER_EXTERNAL_URL automatically; PUBLIC_BASE_URL overrides it (custom domain).
    public_base_url: str = field(default_factory=lambda: os.environ.get("PUBLIC_BASE_URL")
                                 or os.environ.get("RENDER_EXTERNAL_URL") or "http://localhost:8080")
    # Country the pipeline and CLI act on (one per run). The site, chat and panel serve every configured country.
    country_code: str = field(default_factory=lambda: os.environ.get("COUNTRY", "BR").upper())
    # Countries shown on the public site, in this order (only those configured in the database appear).
    site_countries: tuple = field(default_factory=lambda: tuple(
        c.strip().upper() for c in os.environ.get("SITE_COUNTRIES", "BR,PE,BO,AR").split(",") if c.strip()))
    # Show the fictional demo edition on the public site. Off by default: a country whose only published
    # edition is the demo shows the coming-soon page. Local development and tests turn it on.
    site_show_demo: bool = field(default_factory=lambda: os.environ.get("SITE_SHOW_DEMO", "0").lower() in ("1", "true", "yes"))
    # Umami Cloud analytics (cookieless) on the public pages. Empty turns it off (local development, tests).
    umami_website_id: str = field(default_factory=lambda: os.environ.get(
        "UMAMI_WEBSITE_ID", "8c661cdc-bdf7-4312-9e36-e877253a3f57").strip())
    # YouTube channel whose videos the site shows (D86). Empty turns it off (tests).
    youtube_channel_id: str = field(default_factory=lambda: os.environ.get(
        "YOUTUBE_CHANNEL_ID", "UCAYdm3kXDq7K0cOUo2Tb7xg").strip())
    # Weekly edition by email (D90). Without both, the form and the sends stay off. The key needs full access
    # (it manages the list). CONTACT_EMAIL is public: privacy page, and where replies to the emails go.
    resend_api_key: str | None = field(default_factory=lambda: os.environ.get("RESEND_API_KEY", "").strip() or None)
    contact_email: str | None = field(default_factory=lambda: os.environ.get("CONTACT_EMAIL", "").strip() or None)
    newsletter_from: str = field(default_factory=lambda: os.environ.get(
        "NEWSLETTER_FROM", "Aletheia News <semana@aletheia-news.org>"))
    # Header with the visitor's ISO country code set by a CDN in front of the site (Cloudflare: CF-IPCountry).
    # Read only to pick the edition on "/"; never stored or logged (D63).
    geo_header: str = field(default_factory=lambda: os.environ.get("GEO_COUNTRY_HEADER", "cf-ipcountry").lower())
    # Agents (docs/agentes.md). Default to the chat provider unless overridden.
    agent_provider: str = field(default_factory=lambda: os.environ.get("AGENT_PROVIDER")
                                or os.environ.get("CHAT_PROVIDER", "anthropic"))
    agent_model: str = field(default_factory=lambda: os.environ.get("AGENT_MODEL")
                             or os.environ.get("CHAT_MODEL", "claude-sonnet-5-5"))
    agent_base_url: str = field(default_factory=lambda: os.environ.get("AGENT_BASE_URL")
                                or os.environ.get("CHAT_BASE_URL", "https://api.moonshot.ai/v1"))
    agent_api_key: str | None = field(default_factory=lambda: os.environ.get("AGENT_API_KEY")
                                      or os.environ.get("CHAT_API_KEY") or os.environ.get("ANTHROPIC_API_KEY") or None)
    agent_max_tokens: int = field(default_factory=lambda: _int("AGENT_MAX_TOKENS", 4000))
    agent_budget_cents_per_run: int = field(default_factory=lambda: _int("AGENT_BUDGET_CENTS_PER_RUN", 100))
    # Drafting makes ~5 calls per event (draft, faithfulness check, repairs, two translations).
    agent_budget_cents_draft: int = field(default_factory=lambda: _int("AGENT_BUDGET_CENTS_DRAFT", 300))
    # Positions: ~80 annotation calls the first time; later runs only code new texts (D56).
    agent_budget_cents_positions: int = field(default_factory=lambda: _int("AGENT_BUDGET_CENTS_POSITIONS", 300))
    agent_price_in_cents_per_mtok: int = field(default_factory=lambda: _int("AGENT_PRICE_IN_CENTS_PER_MTOK",
                                                                            _int("CHAT_PRICE_IN_CENTS_PER_MTOK", 300)))
    agent_price_out_cents_per_mtok: int = field(default_factory=lambda: _int("AGENT_PRICE_OUT_CENTS_PER_MTOK",
                                                                             _int("CHAT_PRICE_OUT_CENTS_PER_MTOK", 1500)))
    # Independent checker for agent output (step 3). Ideally a different provider; defaults to a
    # different model on the same provider when only one key is available (docs/decisiones.md D36).
    verifier_provider: str = field(default_factory=lambda: "openai_compatible" if _second_provider("VERIFIER")
                                   else os.environ.get("VERIFIER_PROVIDER")
                                   or os.environ.get("AGENT_PROVIDER") or os.environ.get("CHAT_PROVIDER", "anthropic"))
    verifier_model: str = field(default_factory=lambda: OPENAI_MODEL if _second_provider("VERIFIER")
                                else os.environ.get("VERIFIER_MODEL") or _default_verifier_model())
    verifier_base_url: str = field(default_factory=lambda: OPENAI_BASE_URL if _second_provider("VERIFIER")
                                   else os.environ.get("VERIFIER_BASE_URL")
                                   or os.environ.get("AGENT_BASE_URL") or os.environ.get("CHAT_BASE_URL", "https://api.moonshot.ai/v1"))
    verifier_api_key: str | None = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY")
                                         if _second_provider("VERIFIER") else os.environ.get("VERIFIER_API_KEY")
                                         or os.environ.get("AGENT_API_KEY") or os.environ.get("CHAT_API_KEY")
                                         or os.environ.get("ANTHROPIC_API_KEY") or None)
    # Translator (step 4). Without OPENAI_API_KEY or TRANSLATOR_*, the same model as the agents.
    translator_provider: str = field(default_factory=lambda: "openai_compatible" if _second_provider("TRANSLATOR")
                                     else os.environ.get("TRANSLATOR_PROVIDER") or os.environ.get("AGENT_PROVIDER")
                                     or os.environ.get("CHAT_PROVIDER", "anthropic"))
    translator_model: str = field(default_factory=lambda: OPENAI_MODEL if _second_provider("TRANSLATOR")
                                  else os.environ.get("TRANSLATOR_MODEL") or os.environ.get("AGENT_MODEL")
                                  or os.environ.get("CHAT_MODEL", "claude-sonnet-5-5"))
    translator_base_url: str = field(default_factory=lambda: OPENAI_BASE_URL if _second_provider("TRANSLATOR")
                                     else os.environ.get("TRANSLATOR_BASE_URL") or os.environ.get("AGENT_BASE_URL")
                                     or os.environ.get("CHAT_BASE_URL", "https://api.moonshot.ai/v1"))
    translator_api_key: str | None = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY")
                                           if _second_provider("TRANSLATOR") else os.environ.get("TRANSLATOR_API_KEY")
                                           or os.environ.get("AGENT_API_KEY") or os.environ.get("CHAT_API_KEY")
                                           or os.environ.get("ANTHROPIC_API_KEY") or None)

    def model_for(self, role: str) -> str:
        return {"verifier": self.verifier_model, "translator": self.translator_model}.get(role, self.agent_model)

    def price_for(self, role: str) -> tuple[int, int]:
        """(input, output) in cents per million tokens for the model that plays this role."""
        return MODEL_PRICES.get(self.model_for(role),
                                (self.agent_price_in_cents_per_mtok, self.agent_price_out_cents_per_mtok))

    @property
    def agent_thinking(self) -> str | None:
        return _thinking("AGENT_THINKING", self.agent_provider, self.agent_model)

    @property
    def verifier_thinking(self) -> str | None:
        return _thinking("VERIFIER_THINKING", self.verifier_provider, self.verifier_model)

    @property
    def translator_thinking(self) -> str | None:
        return _thinking("TRANSLATOR_THINKING" if "TRANSLATOR_THINKING" in os.environ else "AGENT_THINKING",
                         self.translator_provider, self.translator_model)

    collector_user_agent: str = field(default_factory=lambda: os.environ.get(
        "COLLECTOR_USER_AGENT", "AletheiaNewsBot/0.1 (+https://aletheia-news.org/pt/metodologia.html)"))


from .countries import LANGS  # noqa: E402  (pt, es, en: every edition is published in all three)

DEFAULT_LANG = "pt"


def get_settings() -> Settings:
    return Settings()
