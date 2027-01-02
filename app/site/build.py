"""Static site generator. One section per country, each in three languages:
/br/pt, /br/es, /br/en, /pe/es, ... built from PUBLISHED editions only (state
'publicada', i.e. approved by a named editor). The root page lists the countries;
the old Brazil-only paths (/pt/..., /es/..., /en/...) redirect to /br/.
Regenerated on approval and at app start (the host filesystem is ephemeral)."""
from __future__ import annotations

import functools
import hashlib
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics.visuals import figure_source, render, texts_for, variants
from ..config import DEFAULT_LANG, LANGS, get_settings
from ..countries import INTERNATIONAL, PROFILES, Profile, profile
from ..editorial import load_terms, moved_abroad
from ..methodology_text import METHOD
from ..purpose_text import PURPOSE
from ..i18n import Tr, fmt_date, fmt_datetime_local, fmt_num, fmt_pct, t
from ..rules.loaded_terms import highlight
from ..rules.positions import TERRITORIAL_METHOD
from . import youtube
from ..newsletter import enabled as newsletter_enabled
from .cases import build_cases, card, cases_of, load_cases

HERE = Path(__file__).parent
PAGE_BUDGET = 300 * 1024


@functools.lru_cache(maxsize=None)
def _asset_digest(rel: str, mtime_ns: int) -> str:
    return hashlib.sha1((HERE / "static" / rel).read_bytes()).hexdigest()[:10]


def asset_url(rel: str) -> str:
    """/static/<rel>?v=<content hash>: a replaced file gets a new URL, so Cloudflare and browsers
    never keep serving the old copy (they cache static files by URL)."""
    f = HERE / "static" / rel
    return f"/static/{rel}?v={_asset_digest(rel, f.stat().st_mtime_ns)}"


def nav_lang(lang: str, target_source: str) -> str:
    """Language the country menu opens another country in: the reader's, except that Portuguese does not
    follow them out of Brazil (D84). The language switcher still offers it."""
    return target_source if lang == "pt" else lang


_TWO_MODELS = re.compile(r"Dois modelos \((?P<models>.+)\), correlação por veículo (?P<r>[\d.]+);")


def method_label(metodo: str, lang: str) -> str:
    """outlet_position.metodo is stored in Portuguese, the panel's language; readers get it in theirs."""
    if metodo == TERRITORIAL_METHOD:
        return t("method_territorial", lang)
    if mt := _TWO_MODELS.match(metodo):
        return t("method_two_models", lang, m=mt["models"], r=mt["r"])
    return metodo


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.globals.update(t=t, fmt_date=fmt_date, fmt_pct=fmt_pct, fmt_num=fmt_num, LANGS=LANGS)
    env.globals["asset"] = asset_url
    env.globals["nav_lang"] = nav_lang
    env.globals["video_date"] = youtube.date_label
    return env


def published_editions(s: Session, country: str) -> list[m.Edition]:
    q = select(m.Edition).where(m.Edition.country_id == country, m.Edition.estado == "publicada")
    if not get_settings().site_show_demo:
        q = q.where(m.Edition.es_demo.is_(False))
    return s.scalars(q.order_by(m.Edition.numero.desc())).all()


def _tr_note(tr: Tr, tipo: str, sid: int, campo: str, lang: str, source_lang: str = "pt") -> str | None:
    if lang == source_lang:
        return None
    row = tr.row(tipo, sid, campo, lang)
    if row is None or row.metodo == "maquina_sin_revisar":
        return t("machine_tr", lang)
    if row.metodo == "maquina_revisada":
        return t("machine_tr_reviewed", lang, r=row.revisor)
    return t("human_tr", lang)


class Ctx:
    """Per-build lookups."""

    def __init__(self, s: Session, ed: m.Edition):
        self.s, self.ed, self.tr = s, ed, Tr(s)
        self.outlets = {o.id: o for o in s.scalars(select(m.Outlet))}
        self.axes = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == ed.country_id)
                              .order_by(m.Cleavage.orden)).all()
        self.active_axes = [a for a in self.axes if a.activo]
        self.principal = next((a for a in self.active_axes if a.tipo == "principal"), None)  # none in the international section
        from ..analytics.core import pole_members
        self.pole_of: dict[int, dict[int, m.Pole]] = {}
        for a in self.active_axes:
            self.pole_of[a.id] = {oid: pm.pole for pm in pole_members(s, a, ed.corte_ingesta) for oid in pm.outlet_ids}
        self.terms = {lang: load_terms(s, ed.country_id, lang) for lang in LANGS}
        self.country = s.get(m.Country, ed.country_id)
        self.prof = profile(ed.country_id)
        self.root = f"/{self.prof.slug}"

    sub = ""      # path of the section inside a country: "" or "internacional/"
    why = ""      # suffix of the texts that explain a claim's mode

    def source_tag(self, a: m.Article, lang: str) -> str:
        return self.outlet_tag(a.outlet_id, lang)

    def pole_label(self, pole: m.Pole, lang: str) -> str:
        return self.tr.get("pole", pole.id, "etiqueta", lang, pole.etiqueta)

    def axis_label(self, axis: m.Cleavage, lang: str) -> str:
        return self.tr.get("cleavage", axis.id, "nombre", lang, axis.nombre)

    def outlet_tag(self, outlet_id: int, lang: str, axis_id: int | None = None) -> str:
        o = self.outlets[outlet_id]
        axis_id = axis_id or self.principal.id
        if o.es_fuente_oficial:
            tag = t("official_source", lang)
        else:
            p = self.pole_of[axis_id].get(outlet_id)
            tag = self.pole_label(p, lang) if p else t("no_pole", lang)
        fict = f" ({t('fictional', lang)})" if o.es_ficticio else ""
        return f"{o.nombre}{fict} · {tag}"


def _headline_html(text: str, ctx: Ctx) -> Markup:
    src = ctx.prof.source_lang
    parts = highlight(text, ctx.terms[src], src)
    return Markup("".join(f"<mark>{escape(c)}</mark>" if hot else str(escape(c)) for c, hot in parts))


def approved_brief(s: Session, ev: m.Event, ed: m.Edition) -> m.NeutralBrief | None:
    return s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ev.id, m.NeutralBrief.edition_id == ed.id,
                                                  m.NeutralBrief.estado == "aprobada")
                      .order_by(m.NeutralBrief.version.desc())).first()


def paragraphs_view(ctx: Ctx, ev: m.Event, brief: m.NeutralBrief, claims: dict[str, m.Claim], lang: str) -> list[dict]:
    """The chronicle's paragraphs, each with its sentences and the claims behind them."""
    tr = ctx.tr

    def claim_view(c: m.Claim) -> dict:
        sups = []
        for sp in c.supports:
            sups.append({"outlet": ctx.source_tag(sp.article, lang), "lang": sp.article.idioma, "fragment": sp.fragmento_fuente,
                         "stance": t(f"stance_{sp.postura}", lang), "url": sp.article.url, "headline": sp.article.titular})
        return {"codigo": c.codigo, "backers": {sp.article.outlet_id for sp in c.supports if sp.postura != "contradice"},
                "texto": tr.get("claim", c.id, "texto", lang, c.texto_normalizado),
                "modo": c.modo, "modo_label": t(f"mode_{c.modo}", lang), "modo_why": t(f"mode_{c.modo}_why{ctx.why}", lang),
                "primaria": (c.fuente_primaria or {}).get("nombre"), "supports": sups}

    paragraphs = defaultdict(list)
    for st in brief.sentences:
        txt = tr.get("brief_sentence", st.id, "texto", lang, st.texto)
        paragraphs[st.parrafo].append({"texto": txt, "claim_ids": st.claim_ids})
    paras = []
    for pi in sorted(paragraphs):
        sents = paragraphs[pi]
        cids = []
        for sn in sents:
            for c in sn["claim_ids"]:
                if c not in cids:
                    cids.append(c)
        views = {c: claim_view(claims[c]) for c in cids}
        for sn in sents:  # the number after each sentence: outlets that back it, each counted once
            sn["outlets"] = len(set().union(*(views[c]["backers"] for c in sn["claim_ids"])))
        paras.append({"id": f"src-{ev.slug}-{pi}", "sentences": sents, "claims": list(views.values())})
    return paras


def disputed_tables(ctx: Ctx, claims: dict[str, m.Claim], lang: str) -> list[dict]:
    """Any measure with two or more different values, one row per source."""
    disputed = defaultdict(list)
    for c in claims.values():
        if c.medida and c.valor is not None:
            disputed[c.medida].append(c)
    return [{"medida": ctx.tr.get("claim", group[0].id, "medida", lang, medida),
             "rows": [{"fonte": figure_source(ctx.s, c), "valor": fmt_num(c.valor, lang), "unidad": c.unidad, "codigo": c.codigo}
                      for c in group]}
            for medida, group in disputed.items() if len({c.valor for c in group}) >= 2]


def event_view(ctx: Ctx, ee: m.EditionEvent, lang: str, index: int) -> dict:
    s, tr, ed = ctx.s, ctx.tr, ctx.ed
    ev = ee.event
    brief = approved_brief(s, ev, ed)
    claims = {c.codigo: c for c in s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id))}
    paras = paragraphs_view(ctx, ev, brief, claims, lang)

    # Triptych columns per active axis. Pole order alternates between events (logged in methodology).
    flip = (ed.numero + index) % 2 == 1
    snaps = {sn.pole_id: sn for sn in s.scalars(select(m.CoverageSnapshot).where(
        m.CoverageSnapshot.event_id == ev.id, m.CoverageSnapshot.edition_id == ed.id,
        m.CoverageSnapshot.subject == "evento", m.CoverageSnapshot.medios_activos_del_polo > 0))}
    axes_views = []
    for a in ctx.active_axes:
        cols = []
        for fs in s.scalars(select(m.FramingSummary).where(m.FramingSummary.event_id == ev.id)
                            .join(m.Pole, m.Pole.id == m.FramingSummary.pole_id).where(m.Pole.cleavage_id == a.id)
                            .order_by(m.Pole.orden)):
            pole = s.get(m.Pole, fs.pole_id)
            heads = []
            for aid in fs.article_ids:
                art = s.get(m.Article, aid)
                heads.append({"html": _headline_html(art.titular, ctx), "outlet": ctx.outlet_tag(art.outlet_id, lang, a.id),
                              "url": art.url})
            omitted = []
            for key in fs.no_menciona:
                if key.startswith("medida:"):
                    any_c = next(c for c in claims.values() if c.medida == key[7:])
                    omitted.append(t("not_mention_measure", lang, m=tr.get("claim", any_c.id, "medida", lang, any_c.medida)))
                else:
                    c = claims[key]
                    omitted.append(tr.get("claim", c.id, "texto", lang, c.texto_normalizado))
            cols.append({"pole": ctx.pole_label(pole, lang), "slot": "a" if pole.orden == 0 else "b",
                         "heads": heads, "omitted": omitted, "classified": pole.id in snaps, "cov": _coverage_row(snaps.get(pole.id), lang)})
        if flip:
            cols.reverse()
        axes_views.append({"id": a.slug, "label": ctx.axis_label(a, lang), "cols": cols,
                           "principal": a.id == ctx.principal.id})
    # The page opens on the principal axis, or on the first one with classified outlets while that one has none (D85).
    first = next((a for a in sorted(axes_views, key=lambda a: not a["principal"]) if any(c["classified"] for c in a["cols"])),
                 next((a for a in axes_views if a["principal"]), None))
    for a in axes_views:
        a["shown"] = a is first
    axes_views.sort(key=lambda a: not a["shown"])
    shown = first["id"] if first else ctx.principal.slug

    # Visuals
    figures = []
    for v in s.scalars(select(m.Visual).where(m.Visual.event_id == ev.id, m.Visual.edition_id == ed.id,
                                              m.Visual.estado.in_(["verificada", "aprobada"])).order_by(m.Visual.id)):
        tx = texts_for(s, tr, v, lang)
        vs = []
        active_ids = {a.id for a in ctx.active_axes}
        for var in variants(s, v):
            if var and var.get("axis_id") not in active_ids:
                continue  # drawn before its axis was retired or hidden (D81)
            axis = s.get(m.Cleavage, var.get("axis_id", v.spec.get("axis_id"))) if "axis_id" in (var or v.spec) else None
            vs.append({"svg": Markup(render(s, tr, v, lang, var or None)),
                       "axis": axis.slug if axis else "", "measure": var.get("measure", "medios") if var else "medios",
                       "default": (not var) or ((axis.slug if axis else shown) == shown and var.get("measure") == "medios")})
        flag = None
        if v.tipo == "puntociego":
            low = s.get(m.Pole, v.spec["low_pole_id"])
            flag = t("blindspot", lang, p=ctx.pole_label(low, lang))
        figures.append({"tipo": v.tipo, "nivel": v.nivel, "variants": vs, "alt": tx["alt"], "flag": flag,
                        "multi": len(vs) > 1})

    tables = disputed_tables(ctx, claims, lang)

    return {
        "slug": ev.slug, "url": f"{ctx.root}/{lang}/eventos/{ev.slug}.html",
        "titulo": tr.get("neutral_brief", brief.id, "titulo", lang, brief.titulo),
        "seccion": ev.seccion, "seccion_label": t(f"section_{ev.seccion}", lang),
        "impacto": ev.impacto, "version": ee.version_evento, "brief_version": brief.version,
        "excepcional": tr.get("event", ev.id, "razon_inclusion", lang, ev.razon_inclusion) if ev.tema_excepcional else None,
        "paras": paras, "axes": axes_views, "figures": figures, "tables": tables,
        "tr_note": _tr_note(tr, "neutral_brief", brief.id, "titulo", lang, ctx.prof.source_lang),
        "flip": flip, "academic": academic_view(ctx, ev, lang),
        "cover_bars": _cover_bars(ctx, ev, lang),
    }


def _coverage_row(sn: m.CoverageSnapshot | None, lang: str) -> dict:
    """How many of a pole's active outlets covered the event. No outlets: a sentence, never 0% (D77)."""
    if sn is None or not sn.medios_activos_del_polo:
        return {"n": 0, "total": 0, "pct": 0.0, "text": t("pole_unclassified", lang)}
    n, total = sn.medios_que_cubren, sn.medios_activos_del_polo
    return {"n": n, "total": total, "pct": sn.pct, "text": f"{t('of_outlets', lang, a=n, b=total)} · {fmt_pct(sn.pct, lang)}"}


def _cover_bars(ctx: Ctx, ev: m.Event, lang: str) -> list[dict]:
    rows = []
    for sn in ctx.s.scalars(select(m.CoverageSnapshot).where(
            m.CoverageSnapshot.event_id == ev.id, m.CoverageSnapshot.edition_id == ctx.ed.id,
            m.CoverageSnapshot.subject == "evento")
            .join(m.Pole, m.Pole.id == m.CoverageSnapshot.pole_id).where(m.Pole.cleavage_id == ctx.principal.id)
            .order_by(m.Pole.orden)):
        pole = ctx.s.get(m.Pole, sn.pole_id)
        rows.append({"label": ctx.pole_label(pole, lang), "slot": "a" if pole.orden == 0 else "b", **_coverage_row(sn, lang)})
    # No outlet classified in any pole: nothing to compare on the cover (D77).
    return rows if any(r["total"] for r in rows) else []


def academic_view(ctx: Ctx, ev: m.Event, lang: str) -> dict | None:
    s, tr = ctx.s, ctx.tr
    com = s.scalars(select(m.Commentary).where(m.Commentary.event_id == ev.id, m.Commentary.edition_id == ctx.ed.id,
                                               m.Commentary.estado == "aprobado_pares")).first()
    if com is None:
        return None
    sch = s.get(m.Scholar, com.scholar_id)
    pr = s.scalars(select(m.PeerReview).where(m.PeerReview.commentary_id == com.id)).first()
    reviewer = s.get(m.Scholar, pr.revisor_id) if pr else None
    refs = {r.id: r for r in s.scalars(select(m.Reference))}
    by_disc = defaultdict(list)
    scales = defaultdict(list)
    for st in com.statements:
        item = {"texto": tr.get("commentary_statement", st.id, "texto", lang, st.texto),
                "plano": t(f"plane_{st.plano}", lang), "estatus": st.estatus_epistemico,
                "estatus_label": t(f"status_{st.estatus_epistemico}", lang),
                "escala": t(f"scale_{st.escala_temporal}", lang), "claims": st.claim_ids,
                "refs": [{"cita": refs[r].cita, "rol": refs[r].rol, "ficticia": refs[r].es_ficticia} for r in st.reference_ids],
                "demo": st.autoria != "humano"}
        by_disc[st.disciplina].append(item)
        if st.escala_temporal in ("acontecimiento", "coyuntura", "larga_duracion"):
            scales[st.escala_temporal].append(st.disciplina)
    disclosures = s.scalars(select(m.ScholarDisclosure).where(m.ScholarDisclosure.scholar_id == sch.id)).all()
    return {
        "scholar": sch.nombre, "affiliation": sch.afiliacion, "discipline": sch.disciplina,
        "tradition": tr.get("commentary", com.id, "tradicion", lang, com.tradicion_declarada),
        "reviewer": f"{reviewer.nombre}, {reviewer.afiliacion}" if reviewer else None,
        "disclosures": [d.entidad for d in disclosures],
        "by_discipline": [{"name": k, "items": v} for k, v in by_disc.items()],
        "scales": [{"label": t(f"scale_{k}", lang), "items": scales.get(k, [])}
                   for k in ("acontecimiento", "coyuntura", "larga_duracion")],
        "discipline_map": [{"name": d.disciplina, "q": tr.get("discipline_map", d.id, "pregunta", lang, d.pregunta)}
                           for d in s.scalars(select(m.DisciplineMap).where(m.DisciplineMap.event_id == ev.id))],
        "gaps": [{"name": g.disciplina, "why": tr.get("disciplinary_gap", g.id, "motivo", lang, g.motivo)}
                 for g in s.scalars(select(m.DisciplinaryGap).where(m.DisciplinaryGap.event_id == ev.id))],
        "dont_know": [{"q": tr.get("open_question", q.id, "pregunta", lang, q.pregunta),
                       "why": tr.get("open_question", q.id, "por", lang, ""),
                       "reason": t(f"reason_{q.razon}", lang)} for q in com.open_questions],
        "demo_statements": any(st.autoria != "humano" for st in com.statements),
        "has_explanatory": any(st.plano in ("explicativo", "normativo") for st in com.statements),
    }


def methodology_view(ctx: Ctx, lang: str) -> dict:
    s = ctx.s
    rows = []
    for o in s.scalars(select(m.Outlet).where(m.Outlet.country_id == ctx.ed.country_id).order_by(m.Outlet.es_ficticio.desc(), m.Outlet.nombre)):
        pos = []
        for a in ctx.active_axes:
            p = s.scalars(select(m.OutletPosition).where(m.OutletPosition.outlet_id == o.id, m.OutletPosition.cleavage_id == a.id)
                          .order_by(m.OutletPosition.vigente_desde.desc())).first()
            pos.append(None if p is None else {"score": f"{p.score:+.2f}", "ic": f"[{p.ic_inferior:+.2f}; {p.ic_superior:+.2f}]",
                                                "pole": ctx.pole_label(ctx.pole_of[a.id][o.id], lang) if o.id in ctx.pole_of[a.id] else t("no_pole", lang),
                                                "method": method_label(p.metodo, lang), "provisional": p.provisional})
        rows.append({"name": o.nombre, "fict": o.es_ficticio, "official": o.es_fuente_oficial, "tipo": o.tipo,
                     "region": o.region, "pos": pos})
    axes = []
    for a in ctx.axes:
        if a.vigente_hasta is not None:
            continue  # retired axis: its history stays in the database (D81)
        axes.append({"label": ctx.axis_label(a, lang), "tipo": a.tipo, "activo": a.activo, "hipotesis": a.es_hipotesis,
                     "desde": fmt_date(a.vigente_desde, lang), "desc": a.descripcion,
                     "poles": [ctx.pole_label(p, lang) for p in a.poles]})
    terms = s.scalars(select(m.LoadedTerm).where(m.LoadedTerm.country_id == ctx.ed.country_id, m.LoadedTerm.idioma == lang)).all()
    excl = s.scalars(select(m.ExclusionList).where(m.ExclusionList.country_id == ctx.ed.country_id)).all()
    return {"outlets": rows, "axes": axes, "active_axes": [ctx.axis_label(a, lang) for a in ctx.active_axes],
            "terms": [{"t": x.termino, "alt": x.alternativa, "only_quote": x.permitido_si == "cita", "nota": x.nota} for x in terms],
            "exclusions": [{"e": x.elemento, "motivo": x.motivo, "confirmado": x.confirmado} for x in excl],
            "gaps": [g[lang] for g in ctx.country.data_gaps], "context": ctx.country.contexto,
            "autonomy": ctx.country.autonomy_level}


def _claims_json(ctx: Ctx, ed: m.Edition, lang: str) -> dict:
    out = {}
    for ee in ed.events:
        ev = ee.event
        brief = ctx.s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ev.id)).first()
        title = ctx.tr.get("neutral_brief", brief.id, "titulo", lang, brief.titulo)
        for c in ctx.s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id)):
            out[c.codigo] = {"texto": ctx.tr.get("claim", c.id, "texto", lang, c.texto_normalizado),
                             "modo": t(f"mode_{c.modo}", lang), "evento": title, "url": f"{ctx.root}/{lang}/{ctx.sub}eventos/{ev.slug}.html"}
    return out


def site_countries(s: Session) -> list[Profile]:
    """Countries on the site: SITE_COUNTRIES order, only those configured in the database (at least COUNTRY)."""
    settings = get_settings()
    configured = set(s.scalars(select(m.Country.id)))
    out = [profile(c) for c in settings.site_countries if c in PROFILES and c in configured]
    if not out:
        out = [profile(settings.country_code)]
    return out


def _method_for(p: Profile) -> dict:
    """Methodology texts with the country's name and official sources."""
    out = {}
    for lang, d in METHOD.items():
        out[lang] = {k: (v.replace("Aletheia News Brasil", p.site_name(lang))
                          .replace("Agência Brasil/EBC", p.official_note.get(lang, "")) if isinstance(v, str) else v)
                     for k, v in d.items()}
    return out


def _htmllang(p: Profile) -> dict:
    region = p.id
    return {lang: (f"{lang}-{region}" if lang == p.source_lang else lang) for lang in LANGS}


def edition_meta(ed: m.Edition, p: Profile, lang: str) -> dict:
    """The edition's facts shown in the header and footer, in the profile's local time."""
    zone = p.zone
    return {
        "numero": ed.numero, "demo": ed.es_demo, "corte": fmt_datetime_local(ed.corte_ingesta, lang, p.id),
        "corte_dia": fmt_date(ed.corte_ingesta.astimezone(zone), lang),
        "semana": f"{fmt_date(ed.semana_inicio.astimezone(zone), lang)} – {fmt_date(ed.semana_fin.astimezone(zone), lang)}",
        "publicada": fmt_date((ed.publicada_en or ed.publicacion_prevista).astimezone(zone), lang),
        "aprobada_por": ed.aprobada_por}


def country_common(p: Profile, base: dict, nav: list[dict], lang: str) -> dict:
    """Variables shared by every page of a country, in one language."""
    return {**base, "root": f"/{p.slug}", "country_id": p.id, "source_lang": p.source_lang, "htmllang": _htmllang(p),
            "countries": nav, "country_name": p.name(lang), "site_name": p.site_name(lang),
            "privacy_law": p.privacy_law.get(lang, ""), "casos_tab": bool(cases_of(base["casos"], p.id)), "zone": p.zone, "lang": lang,
            # The purpose page describes a working edition, so it exists only where there is one (D91).
            "con_edicion": p.id in base.get("con_edicion", ()), "P": PURPOSE[lang]}


def build_country(s: Session, env: Environment, tmp: Path, p: Profile, base: dict, nav: list[dict]) -> dict:
    root = f"/{p.slug}"
    croot = tmp / p.slug
    eds = published_editions(s, p.id)
    mine = cases_of(base["casos"], p.id)

    def c(lang: str) -> dict:
        return country_common(p, base, nav, lang)

    for lang in LANGS:
        (croot / lang / "eventos").mkdir(parents=True, exist_ok=True)
        _write(croot / lang / "privacidad.html", env.get_template("privacy.html").render(path="privacidad.html", **c(lang)))
        if base["newsletter"]:  # no analytics on the page that carries the reader's link
            _write(croot / lang / "confirmar.html", env.get_template("confirm.html").render(
                path="confirmar.html", **{**c(lang), "umami_id": "", "newsletter": False}))
    pages = ["index.html"]
    if not eds:
        for lang in LANGS:
            _write(croot / lang / "index.html", env.get_template("empty.html").render(path="index.html", **c(lang)))
    else:
        ed = eds[0]
        ctx = Ctx(s, ed)
        method = _method_for(p)
        moved = moved_abroad(s, ed)
        for lang in LANGS:
            evs = [event_view(ctx, ee, lang, i) for i, ee in enumerate(ed.events)]
            ordered = sorted(evs, key=lambda e: -e["impacto"])
            meta = edition_meta(ed, p, lang)
            cl = c(lang)
            _write(croot / lang / "index.html", env.get_template("cover.html").render(
                path="index.html", ed=meta, events=ordered, archive=[e.numero for e in eds],
                caso=card(mine[0], p, lang) if mine else None, **cl))
            for e in evs:
                _write(croot / lang / "eventos" / f"{e['slug']}.html", env.get_template("event.html").render(
                    path=f"eventos/{e['slug']}.html", ed=meta, ev=e, **cl))
            for ev_id, when in moved.items():  # foreign news taken off this edition: its address explains why (D87)
                ev = s.get(m.Event, ev_id)
                b = approved_brief(s, ev, ed)
                _write(croot / lang / "eventos" / f"{ev.slug}.html", env.get_template("moved.html").render(
                    path=f"eventos/{ev.slug}.html", fecha=fmt_date(when.astimezone(p.zone), lang),
                    titulo=ctx.tr.get("neutral_brief", b.id, "titulo", lang, b.titulo) if b else ev.titulo_provisional, **cl))
            _write(croot / lang / "metodologia.html", env.get_template("methodology.html").render(
                path="metodologia.html", ed=meta, mv=methodology_view(ctx, lang), method=method,
                pole_order=[{"slug": e["slug"], "titulo": e["titulo"], "flip": e["flip"]} for e in evs], **cl))
            _write(croot / lang / "contestar.html", env.get_template("dispute.html").render(
                path="contestar.html", ed=meta, **cl))
            _write(croot / lang / "proposito.html", env.get_template("purpose.html").render(
                path="proposito.html", ed=meta, classified=bool(ctx.pole_of[ctx.principal.id]), **cl))
            (croot / lang / "claims.json").write_text(json.dumps(_claims_json(ctx, ed, lang), ensure_ascii=False),
                                                      encoding="utf-8")
        pages += ["metodologia.html", "contestar.html", "proposito.html", "claims.json"] + [f"eventos/{e['slug']}.html" for e in evs]
        pages += [f"eventos/{s.get(m.Event, i).slug}.html" for i in moved]
    # /pe/ -> /pe/es/index.html (the source language of the country).
    _write(croot / "index.html", _redirect_html(f"{root}/{p.source_lang}/index.html"))
    return {"id": p.id, "root": root, "pages": pages, "edition": eds[0].numero if eds else None,
            "demo": bool(eds and eds[0].es_demo)}


def _redirect_html(target: str) -> str:
    """Static redirect that keeps the query string and the #fragment (claim links)."""
    t_json = json.dumps(target)
    return ("<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"robots\" content=\"noindex\">"
            f"<link rel=\"canonical\" href=\"{escape(target)}\"><meta http-equiv=\"refresh\" content=\"0; url={escape(target)}\">"
            f"<script>location.replace({t_json}+location.search+location.hash);</script></head>"
            f"<body><a href=\"{escape(target)}\">{escape(target)}</a></body></html>")


def build_site(s: Session, out: Path | None = None) -> Path:
    settings = get_settings()
    out = Path(out or settings.site_dir)
    tmp = out.with_name(out.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    shutil.copytree(HERE / "static", tmp / "static")
    env = _env()
    base = {"base_url": settings.public_base_url.rstrip("/"), "retention": settings.chat_retention_days,
            "umami_id": settings.umami_website_id, "newsletter": newsletter_enabled(), "contact_email": settings.contact_email,
            # The Internacional tab exists only once the section has a published edition (D76).
            "intl_tab": bool(published_editions(s, INTERNATIONAL)), "sub": "", "canon": {}, "chat_country": None,
            # The Casos tab exists in a country only once it has an approved case (D83).
            "casos": load_cases(), "page_langs": None,
            # The channel's videos, as last read by the web process; without any, no tab and no band (D86).
            "videos": youtube.current(), "youtube_channel": settings.youtube_channel_id}
    profiles = site_countries(s)
    base["con_edicion"] = {p.id for p in profiles if published_editions(s, p.id)}
    nav = [{"id": p.id, "root": f"/{p.slug}", "names": {lang: p.name(lang) for lang in LANGS},
            "source_lang": p.source_lang} for p in profiles]
    built = [build_country(s, env, tmp, p, base, nav) for p in profiles]
    if base["intl_tab"]:
        from .international import build_international
        build_international(s, env, tmp, profiles, base, nav)
    with_edition = {b["id"] for b in built if b["edition"]}
    build_cases(env, tmp, base["casos"], profiles, lambda p, lang: {
        **country_common(p, base, nav, lang), "contestar": p.id in with_edition})
    youtube.build_videos(env, tmp, base["videos"], profiles, lambda p, lang: country_common(p, base, nav, lang))
    # Links from before the country sections (/pt/..., /es/..., /en/...) keep working: they were Brazil's.
    br = next((b for b in built if b["id"] == "BR"), None)
    if br is not None:
        for lang in LANGS:
            for page in br["pages"]:
                if page.endswith(".html"):
                    _write(tmp / lang / page, _redirect_html(f"/br/{lang}/{page}"))
    _write(tmp / "index.html", env.get_template("root.html").render(
        lang=DEFAULT_LANG, countries=nav, built={b["id"]: b for b in built}, LANGS=LANGS, **base))
    # Swap by renaming, so the pages being served are never deleted before the new ones are in place.
    old = out.with_name(out.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if out.exists():
        out.rename(old)
    tmp.rename(out)
    shutil.rmtree(old, ignore_errors=True)
    return out


def _write(path: Path, html: str) -> None:
    html = re.sub(r"\n\s*\n+", "\n", html)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def page_weight(site: Path, page: Path) -> int:
    """First-load weight: HTML + CSS + JS + fonts referenced (all self-hosted)."""
    total = page.stat().st_size
    for f in ("static/aletheia.css", "static/aletheia.js"):
        total += (site / f).stat().st_size
    for f in (site / "static" / "fonts").glob("*.woff2"):
        total += f.stat().st_size
    return total
