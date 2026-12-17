"""Country profiles: Brazil's prompts are unchanged; every country renders complete prompts."""
import json
import re
from pathlib import Path

import pytest

from app.countries import PROFILES, by_slug, profile

SNAP = json.loads((Path(__file__).parent / "prompts_br_snapshot.json").read_text(encoding="utf-8"))


def _templates():
    from app.agents import cluster, draft, extract, positions
    from app.chat import prompt
    return {"cluster.SYSTEM": cluster.SYSTEM, "extract.EXTRACT_SYSTEM": extract.EXTRACT_SYSTEM,
            "extract.VERIFY_SYSTEM": extract.VERIFY_SYSTEM, "draft.DRAFT_SYSTEM": draft.DRAFT_SYSTEM,
            "draft.FAITHFUL_SYSTEM": draft.FAITHFUL_SYSTEM, "draft.TRANSLATE_SYSTEM": draft.TRANSLATE_SYSTEM,
            "draft.REPAIR_INTRO": draft.REPAIR_INTRO, "positions.SYSTEM": positions.SYSTEM, "chat.SYSTEM": prompt.SYSTEM}


def test_brazil_prompts_unchanged():
    from app.agents import draft
    br = profile("BR")
    for key, tpl in _templates().items():
        assert br.render(tpl) == SNAP[key], key
    for lang, cfg in draft.translation_targets("BR").items():
        assert br.render(draft.TRANSLATE_SYSTEM).format(**cfg) == SNAP[f"draft.TRANSLATE.{lang}"]


@pytest.mark.parametrize("cid", ["PE", "BO", "AR"])
def test_spanish_countries_render_completely(cid):
    from app.agents import draft
    p = profile(cid)
    for key, tpl in _templates().items():
        out = p.render(tpl)
        assert not re.search(r"\{\{[A-Z_]+\}\}", out), key
        assert "Brazil" not in out and "Portuguese" not in out and "petralha" not in out, key
    for lang, cfg in draft.translation_targets(cid).items():
        out = p.render(draft.TRANSLATE_SYSTEM).format(**cfg)
        assert "from Spanish as written in" in out and lang in ("pt", "en")
    assert set(draft.translation_targets(cid)) == {"pt", "en"}
    assert p.langs[0] == "es"


def test_profiles_and_slugs():
    assert set(PROFILES) == {"BR", "PE", "BO", "AR"}
    assert by_slug("pe").id == "PE" and by_slug("xx") is None
    assert profile("BR").territorial_score("NE") == 1.0 and profile("BR").territorial_score("SE") == -1.0
    assert profile("PE").territorial_score("CUS") == 1.0 and profile("PE").territorial_score("LIM") == -1.0
    assert profile("PE").territorial_score("LOR") is None
    assert profile("AR").territorial_score("CABA") == -1.0 and profile("AR").territorial_score("CBA") == 1.0
    assert profile("BO").territorial_score("SC") == 1.0 and profile("BO").territorial_score("CB") is None


def test_spanish_scope_filter():
    from types import SimpleNamespace as A
    from app.agents.cluster import in_scope_prefilter, section_by_rules
    assert not in_scope_prefilter(A(url="https://ex.pe/deportes/futbol/x", titular="Alianza gana"), "PE")
    assert not in_scope_prefilter(A(url="https://ex.ar/espectaculos/x", titular="Famosa anuncia romance"), "AR")
    assert not in_scope_prefilter(A(url="https://ex.bo/opinion/columnas/x", titular="Columna"), "BO")
    assert in_scope_prefilter(A(url="https://ex.pe/politica/x", titular="Congreso aprueba ley de presupuesto"), "PE")
    assert section_by_rules(["BCRP mantiene la tasa de interés"], "PE") == "economia"


def test_week_bounds_local_time():
    from datetime import date
    from app.agents.cluster import week_bounds
    s_br, _ = week_bounds(date(2026, 12, 14), "BR")
    s_pe, _ = week_bounds(date(2026, 12, 14), "PE")
    assert s_br.utcoffset().total_seconds() == -3 * 3600 and s_pe.utcoffset().total_seconds() == -5 * 3600
