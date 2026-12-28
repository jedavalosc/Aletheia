"""Generic country seed. Each country module (app/seed/brasil.py, peru.py, bolivia.py,
argentina.py) declares its configuration as data; this function loads it.

Idempotent: every block is written only when the country has none yet, so a
re-run never overwrites what the editor changed in the panel. Axes and poles
enter as hypotheses (es_hipotesis=True); outlets enter with no position (the
system estimates it); exclusions enter unconfirmed.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..countries import profile

HERE = Path(__file__).parent


def config_module(country_id: str):
    return importlib.import_module(f"app.seed.{profile(country_id).seed_module}")


def seed_country(s: Session, country_id: str) -> m.Country:
    p = profile(country_id)
    cid = p.id
    C = config_module(cid)
    start = C.START
    country = s.get(m.Country, cid)
    if country is None:
        country = m.Country(id=cid, nombre=p.name(p.source_lang), idiomas=list(p.langs), zona_horaria=p.tz,
                            fecha_inicializacion=start, contexto=C.CONTEXT, data_gaps=C.DATA_GAPS)
        s.add(country)
        s.flush()
    if len(country.data_gaps or []) < len(C.DATA_GAPS):
        country.data_gaps = C.DATA_GAPS
    if len(country.contexto or []) < len(C.CONTEXT):
        country.contexto = C.CONTEXT
    if not s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == cid)).first():
        for slug, nombre, tipo, activo, orden, desc, poles in C.AXES:
            c = m.Cleavage(country_id=cid, slug=slug, nombre=nombre, tipo=tipo, activo=activo, orden=orden,
                           descripcion=desc, es_hipotesis=True, vigente_desde=start)
            s.add(c)
            s.flush()
            for i, (pslug, etq) in enumerate(poles):
                s.add(m.Pole(cleavage_id=c.id, slug=pslug, etiqueta=etq, orden=i))
            s.flush()
            for lang, table in C.TRANSLATED_AXES.items():
                _tr(s, "cleavage", c.id, "nombre", lang, table.get(nombre, nombre))
                for pole in c.poles:
                    _tr(s, "pole", pole.id, "etiqueta", lang, table.get(pole.etiqueta, pole.etiqueta))
            s.add(m.Palette(country_id=cid, cleavage_id=c.id, provisional=True, contraste_verificado=True,
                            asignacion_polo_color={poles[0][0]: C.THEME_TOKENS["pole_a"],
                                                   poles[1][0]: C.THEME_TOKENS["pole_b"]}))
    if not s.scalars(select(m.Outlet).where(m.Outlet.country_id == cid, m.Outlet.es_ficticio.is_(False))).first():
        langs = getattr(C, "OUTLET_LANG", {})  # outlets that do not write in the section's language
        for nombre, tipo, alcance, region, url in C.OUTLETS:
            s.add(m.Outlet(country_id=cid, nombre=nombre, tipo=tipo, alcance=alcance, region=region, url=url,
                           idioma=langs.get(nombre, p.source_lang), activo=True, feeds=[]))
        for nombre, tipo, alcance, region, url in C.OFFICIAL:
            s.add(m.Outlet(country_id=cid, nombre=nombre, tipo=tipo, alcance=alcance, region=region, url=url,
                           idioma=langs.get(nombre, p.source_lang), es_fuente_oficial=True, activo=True, feeds=[]))
    if not s.scalars(select(m.LoadedTerm).where(m.LoadedTerm.country_id == cid)).first():
        for t in json.loads((HERE / C.LOADED_TERMS_FILE).read_text(encoding="utf-8")):
            s.add(m.LoadedTerm(country_id=cid, vigente_desde=start, **t))
    if not s.scalars(select(m.ExclusionList).where(m.ExclusionList.country_id == cid)).first():
        for elemento, colores, motivo in C.EXCLUSIONS:
            s.add(m.ExclusionList(country_id=cid, elemento=elemento, colores=colores, motivo=motivo,
                                  confirmado=False, vigente_desde=start))
        for nombre, fam, dec, just in C.CULTURAL_CANDIDATES:
            s.add(m.CulturalReference(country_id=cid, nombre=nombre, familia=fam, decision=dec, justificacion=just))
    if not s.scalars(select(m.ThemeCountry).where(m.ThemeCountry.country_id == cid)).first():
        th = m.ThemeCountry(country_id=cid, tipografia_titulares=C.THEME_TOKENS["font_headline"],
                            color_marca=C.THEME_TOKENS["brand"], textura_id=None, provisional=True,
                            direccion_foto=C.PHOTO_DIRECTION, tokens=C.THEME_TOKENS, vigente_desde=start)
        s.add(th)
        s.flush()
        for sec, tono, tex, img, aust in C.SECTIONS:
            s.add(m.ThemeSection(theme_country_id=th.id, seccion=sec, tono_derivado=tono, uso_textura=tex,
                                 direccion_imagen=img, austeridad=aust))
    s.flush()
    return country


def _tr(s: Session, tipo: str, sid: int, campo: str, lang: str, texto: str, claim_ids=None,
        metodo: str = "maquina_sin_revisar", revisor: str | None = None) -> None:
    s.add(m.Translation(source_tipo=tipo, source_id=sid, campo=campo, idioma=lang, texto=texto,
                        claim_ids=claim_ids or [], metodo=metodo, revisor=revisor))
