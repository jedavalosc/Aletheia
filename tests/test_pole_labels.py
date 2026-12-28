"""Pole labels appear in every coverage chart, so they must pass the country's own loaded-term list (D75)."""
import json

import pytest

from app.countries import PROFILES
from app.rules.loaded_terms import Term, violations
from app.seed.country import HERE, config_module


@pytest.mark.parametrize("country", sorted(PROFILES))
def test_active_pole_labels_have_no_loaded_terms(country):
    C = config_module(country)
    rows = json.loads((HERE / C.LOADED_TERMS_FILE).read_text(encoding="utf-8"))
    terms = [Term(r["termino"], r["patron"], r["idioma"], r.get("permitido_si", "atribuido_o_cita")) for r in rows]
    bad = []
    for _, _, _, activo, _, _, poles in C.AXES:
        for _, label in poles if activo else []:
            for lang in ("es", "pt", "en"):
                text = C.TRANSLATED_AXES.get(lang, {}).get(label, label)
                bad += [(lang, text, h.termino) for h in violations(text, terms, lang)]
    assert bad == []
