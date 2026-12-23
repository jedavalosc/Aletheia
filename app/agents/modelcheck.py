"""Tries every configured model without touching the database: one small call per role, and a real translation
of the kind of headline Kimi's content filter refused (Trump and Xi at the G20, D69)."""
from __future__ import annotations

import json

from ..config import get_settings
from ..countries import profile
from ..llm import complete, parse_json
from .draft import TRANSLATE_SYSTEM, translation_targets

SAMPLE = {"titulo": "Trump e Xi Jinping se reúnem no G20 e discutem comércio e inteligência artificial",
          "oracoes": {"0": "Trump e Xi Jinping se reuniram durante o G20, segundo veículos.",
                      "1": "Os dois discutiram comércio e inteligência artificial."}}


def check_models() -> list[dict]:
    cfg = get_settings()
    jobs = [(role, "ping", 'Return the JSON object {"ok": true}.', "ping") for role in ("agent", "verifier", "translator")]
    jobs += [("translator", lang, profile("BR").render(TRANSLATE_SYSTEM).format(**t), json.dumps(SAMPLE, ensure_ascii=False))
             for lang, t in translation_targets("BR").items()]
    out = []
    for role, name, system, user in jobs:
        row = {"papel": role, "modelo": cfg.model_for(role), "prova": name, "ok": False}
        try:
            c = complete(cfg, system, user, max_tokens=2000, role=role)
            answer = parse_json(c.text)
            row |= {"ok": True if name == "ping" else set(answer.get("oracoes") or {}) == {"0", "1"},
                    "tokens": [c.tokens_in, c.tokens_out], "resposta": answer}
        except Exception as e:  # noqa: BLE001 - every role is reported, even after a failure
            row["erro"] = f"{type(e).__name__}: {e}"[:400]
        out.append(row)
    return out
