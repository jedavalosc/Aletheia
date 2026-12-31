"""Pages of the international section (D76): one shared edition, shown inside every country.

/pe/es/internacional/index.html, .../eventos/<slug>.html, .../metodologia.html, .../contestar.html, .../claims.json.
Built only when the section has a published edition. The country page stays the entry; a tab leads here."""
from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..countries import INTERNATIONAL, Profile, profile
from ..purpose_text import PURPOSE
from ..i18n import place, t
from ..methodology_text import METHOD_INTL
from ..rules.origins import STATE_AGENCIES
from .build import (LANGS, Ctx, _claims_json, _htmllang, _tr_note, _write, approved_brief, disputed_tables, edition_meta,
                    paragraphs_view, published_editions)
from .cases import cases_of

SUB = "internacional/"


class IntlCtx(Ctx):
    sub = SUB
    why = "_intl"

    def country_of(self, o: m.Outlet, lang: str) -> str:
        return place(o.region if o.country_id == INTERNATIONAL else o.country_id, lang)

    def origin_note(self, a: m.Article, lang: str) -> str:
        o = self.outlets[a.outlet_id]
        if o.es_fuente_oficial:
            return t("official_source" if o.tipo == "institucion" else "state_media", lang)
        return t("own_report" if a.origen_nota == "propio" else "origin_unknown", lang)

    def source_tag(self, a: m.Article, lang: str) -> str:
        """'EFE, publicada por elDiario.es (España)' or 'The Guardian (Reino Unido), nota propia'."""
        o = self.outlets[a.outlet_id]
        where = self.country_of(o, lang)
        name = f"{o.nombre} ({where})" if where else o.nombre
        if a.agencia:
            state = f", {t('state_media', lang)}" if a.agencia in STATE_AGENCIES else ""
            return f"{a.agencia}{state}, {t('published_in', lang, o=name)}"
        return f"{name}, {self.origin_note(a, lang)}"


def sources_of(ctx: IntlCtx, ev: m.Event, claims: list[m.Claim], lang: str) -> list[dict]:
    """Who reported the event: the articles behind its claims, one row per outlet or agency, known origins first."""
    arts = {sp.article.id: sp.article for c in claims if c.estado == "aceptada" for sp in c.supports}
    rows: dict[str, dict] = {}
    for a in sorted(arts.values(), key=lambda a: (a.origen_nota is None, a.fecha_pub, a.id)):
        o = ctx.outlets[a.outlet_id]
        if a.agencia:
            row = rows.setdefault(f"a:{a.agencia}", {
                "name": a.agencia, "what": t("state_media" if a.agencia in STATE_AGENCIES else "agency", lang), "via": []})
            if o.nombre not in row["via"]:
                row["via"].append(o.nombre)
        elif o.es_fuente_oficial:
            rows.setdefault(f"o:{o.id}", {"name": o.nombre, "what": ctx.origin_note(a, lang), "note": ""})
        else:
            rows.setdefault(f"o:{o.id}", {"name": o.nombre, "what": ctx.country_of(o, lang), "note": ctx.origin_note(a, lang)})
    for r in rows.values():
        if r.get("via"):
            r["note"] = t("published_in", lang, o=", ".join(r["via"]))
    return list(rows.values())


def intl_event_view(ctx: IntlCtx, ee: m.EditionEvent, lang: str) -> dict:
    ev, tr = ee.event, ctx.tr
    brief = approved_brief(ctx.s, ev, ctx.ed)
    claims = {c.codigo: c for c in ctx.s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id))}
    return {"slug": ev.slug, "url": f"{ctx.root}/{lang}/{SUB}eventos/{ev.slug}.html",
            "titulo": tr.get("neutral_brief", brief.id, "titulo", lang, brief.titulo),
            "seccion": ev.seccion, "seccion_label": t(f"section_{ev.seccion}", lang), "impacto": ev.impacto,
            "version": ee.version_evento, "paras": paragraphs_view(ctx, ev, brief, claims, lang),
            "tables": disputed_tables(ctx, claims, lang), "sources": sources_of(ctx, ev, list(claims.values()), lang),
            "excepcional": tr.get("event", ev.id, "razon_inclusion", lang, ev.razon_inclusion) if ev.tema_excepcional else None,
            "tr_note": _tr_note(tr, "neutral_brief", brief.id, "titulo", lang, ctx.prof.source_lang)}


def method_view(ctx: IntlCtx, lang: str) -> dict:
    s = ctx.s
    outlets = s.scalars(select(m.Outlet).where(m.Outlet.country_id == INTERNATIONAL).order_by(m.Outlet.nombre)).all()
    terms = s.scalars(select(m.LoadedTerm).where(m.LoadedTerm.country_id == INTERNATIONAL, m.LoadedTerm.idioma == lang)).all()
    return {"outlets": [{"name": o.nombre, "url": o.url, "where": ctx.country_of(o, lang) if not o.es_fuente_oficial
                         else t("official_source", lang)} for o in outlets],
            "terms": [{"t": x.termino, "alt": x.alternativa, "only_quote": x.permitido_si == "cita"} for x in terms],
            "gaps": [g[lang] for g in ctx.country.data_gaps], "autonomy": ctx.country.autonomy_level}


def canonical_roots(profiles: list[Profile]) -> dict[str, str]:
    """The edition is identical in every country, so search engines get one address per language: the first country
    that writes in it, or the first country."""
    return {lang: f"/{next((p for p in profiles if p.source_lang == lang), profiles[0]).slug}" for lang in LANGS}


def build_international(s: Session, env: Environment, tmp: Path, profiles: list[Profile], base: dict, nav: list[dict]) -> None:
    eds = published_editions(s, INTERNATIONAL)
    if not eds:
        return
    ed, xw = eds[0], profile(INTERNATIONAL)
    ctx = IntlCtx(s, ed)
    canon = canonical_roots(profiles)
    for p in profiles:
        ctx.root = f"/{p.slug}"
        for lang in LANGS:
            out = tmp / p.slug / lang / "internacional"
            common = {**base, "root": ctx.root, "sub": SUB, "canon": canon, "chat_country": INTERNATIONAL, "country_id": p.id,
                      "country_name": p.name(lang), "site_name": p.site_name(lang), "source_lang": p.source_lang,
                      "htmllang": _htmllang(p), "countries": nav, "privacy_law": p.privacy_law.get(lang, ""),
                      "lang": lang, "casos_tab": bool(cases_of(base["casos"], p.id)),
                      "con_edicion": p.id in base["con_edicion"], "P": PURPOSE[lang], "ed": edition_meta(ed, xw, lang)}
            evs = sorted((intl_event_view(ctx, ee, lang) for ee in ed.events), key=lambda e: -e["impacto"])
            _write(out / "index.html", env.get_template("intl_cover.html").render(
                path=SUB + "index.html", events=evs, archive=[e.numero for e in eds], **common))
            for e in evs:
                _write(out / "eventos" / f"{e['slug']}.html", env.get_template("intl_event.html").render(
                    path=f"{SUB}eventos/{e['slug']}.html", ev=e, **common))
            _write(out / "metodologia.html", env.get_template("intl_methodology.html").render(
                path=SUB + "metodologia.html", mv=method_view(ctx, lang), L=METHOD_INTL[lang], **common))
            _write(out / "contestar.html", env.get_template("dispute.html").render(path=SUB + "contestar.html", **common))
            (out / "claims.json").write_text(json.dumps(_claims_json(ctx, ed, lang), ensure_ascii=False), encoding="utf-8")
