"""Axes up to date in the four countries (D81): Bolivia's principal axis, camp labels, secondary axes hidden

Only touches countries already seeded: an empty database gets the same axes from app/seed.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-29 18:30:00

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DAY = '2026-12-29'
SECONDARY = [('BR', 'institucionalismo-antissistema'), ('PE', 'establishment-antisistema'), ('AR', 'ortodoxia-heterodoxia')]
# (country, axis slug, pole slug, {language or None for the pole itself: (old, new)})
LABELS = [
    ('BO', 'gobierno-oposicion', 'oficialismo', {
        None: ('Cercanos al gobierno', 'Gobierno de Rodrigo Paz y quienes lo apoyan'),
        'pt': ('Próximos do governo', 'Governo de Rodrigo Paz e quem o apoia'),
        'en': ('Close to the government', "Rodrigo Paz's government and its supporters")}),
    ('BO', 'gobierno-oposicion', 'oposicion', {
        None: ('Críticos del gobierno', 'Críticos del gobierno de Paz'),
        'pt': ('Críticos do governo', 'Críticos do governo de Paz'),
        'en': ('Critics of the government', 'Critics of the Paz government')}),
    ('PE', 'fujimorismo-antifujimorismo', 'campo-fujimorista', {
        None: ('Campo fujimorista y aliados', 'Gobierno de Keiko Fujimori y aliados'),
        'pt': ('Campo fujimorista e aliados', 'Governo de Keiko Fujimori e aliados'),
        'en': ('Fujimorista camp and allies', "Keiko Fujimori's government and allies")}),
    ('PE', 'fujimorismo-antifujimorismo', 'campo-antifujimorista', {
        None: ('Campo antifujimorista', 'Oposición al fujimorismo'),
        'pt': ('Campo antifujimorista', 'Oposição ao fujimorismo'),
        'en': ('Anti-Fujimorista camp', 'Opposition to Fujimorismo')}),
    ('AR', 'libertarios-peronismo', 'campo-libertario', {
        None: ('Oficialismo libertario y aliados', 'Gobierno de Milei y aliados'),
        'pt': ('Governismo libertário e aliados', 'Governo de Milei e aliados'),
        'en': ('Libertarian government and allies', 'Milei government and allies')}),
]
# Descriptions shown in the methodology; the previous ones contradict the new camps. Kept here so the migration
# does not change if the seed does.
DESCRIPTIONS = [
    ('BO', 'gobierno-oposicion',
     "Ordena la cobertura desde 2026: a favor o en contra del gobierno de Rodrigo Paz, por encima de los partidos. "
     "La oposición es diversa (el vicepresidente Lara, Quiroga, Doria Medina, los seguidores de Morales), así que "
     "este eje no distingue izquierda de derecha. Reemplaza al eje del MAS (D81)."),
    ('PE', 'fujimorismo-antifujimorismo',
     "Fractura más estable desde los noventa; cruza izquierda y derecha. Desde el 28 de julio de 2026 el "
     "fujimorismo gobierna, así que el primer campo es también el oficialismo (D81)."),
    ('AR', 'libertarios-peronismo',
     "Fractura que ordena la cobertura desde 2023: La Libertad Avanza y aliados frente al peronismo en sus "
     "variantes. El PRO y los bloques de la UCR que votan con el gobierno cuentan como aliados; el Frente de "
     "Izquierda y Provincias Unidas quedan fuera de los dos campos (D81)."),
    ('BR', 'lulismo-bolsonarismo',
     "Fratura que ordena boa parte do ecossistema desde 2018. Continua após a eleição de 2026, em que Lula venceu "
     "Flávio Bolsonaro; os partidos de centro não entram em nenhum campo (D81)."),
]
NEW_AXIS = ('Reformas de mercado / Estado y organizaciones sociales',
            'Reformas de mercado / Estado e organizações sociais', 'Market reforms / state and social organisations')
NEW_POLES = [
    ('reformas-mercado', '#2C7277', 'Partidarios de las reformas de mercado', 'Partidários das reformas de mercado',
     'Supporters of market reforms'),
    ('estado-organizaciones', '#865F4B', 'Defensores del papel del Estado y las organizaciones sociales',
     'Defensores do papel do Estado e das organizações sociais',
     'Defenders of the role of the state and social organisations'),
]
AXIS = "SELECT id FROM cleavage WHERE country_id = :c AND slug = :slug"


def _x(sql: str, **kw):
    return op.get_bind().execute(sa.text(sql), kw)


def _labels(i_old: int, i_new: int) -> None:
    for c, slug, pole, langs in LABELS:
        for lang, pair in langs.items():
            ids = f"SELECT p.id FROM pole p WHERE p.slug = :pole AND p.cleavage_id IN ({AXIS})"
            if lang is None:
                _x(f"UPDATE pole SET etiqueta = :new WHERE etiqueta = :old AND id IN ({ids})",
                   new=pair[i_new], old=pair[i_old], pole=pole, c=c, slug=slug)
            else:
                _x("UPDATE translation SET texto = :new WHERE source_tipo = 'pole' AND campo = 'etiqueta' "
                   f"AND idioma = :lang AND texto = :old AND source_id IN ({ids})",
                   new=pair[i_new], old=pair[i_old], lang=lang, pole=pole, c=c, slug=slug)


def _translate(tipo: str, sid: int, campo: str, pt: str, en: str) -> None:
    for lang, text in (('pt', pt), ('en', en)):
        _x("INSERT INTO translation (source_tipo, source_id, campo, idioma, texto, claim_ids, metodo) "
           "VALUES (:t, :s, :f, :l, :x, CAST('[]' AS jsonb), 'maquina_sin_revisar')", t=tipo, s=sid, f=campo, l=lang, x=text)


def upgrade() -> None:
    _labels(0, 1)
    for c, slug, desc in DESCRIPTIONS:
        _x("UPDATE cleavage SET descripcion = :d WHERE country_id = :c AND slug = :slug", d=desc, c=c, slug=slug)
    for c, slug in SECONDARY:
        _x("UPDATE cleavage SET activo = false WHERE country_id = :c AND slug = :slug", c=c, slug=slug)
    # Bolivia: government / opposition becomes the principal axis; the MAS axis is retired, not deleted.
    if _x(AXIS, c='BO', slug='masismo-antimasismo').first() is None:
        return
    _x("UPDATE cleavage SET activo = false, vigente_hasta = :d, orden = 9 "
       "WHERE country_id = 'BO' AND slug = 'masismo-antimasismo'", d=DAY)
    _x("UPDATE cleavage SET activo = true, tipo = 'principal', orden = 0 "
       "WHERE country_id = 'BO' AND slug = 'gobierno-oposicion'")
    axis = _x("INSERT INTO cleavage (country_id, slug, nombre, descripcion, tipo, activo, es_hipotesis, peso_relevancia, "
              "orden, vigente_desde) VALUES ('BO', 'mercado-estado', :n, :d, 'secundario', false, true, 1.0, 2, :day) "
              "RETURNING id", n=NEW_AXIS[0], day=DAY,
              d="Separa a los opositores que el eje principal junta. Inactivo: no se muestra hasta que se pueda medir (D81).").scalar()
    _translate('cleavage', axis, 'nombre', NEW_AXIS[1], NEW_AXIS[2])
    for i, (slug, _color, es, pt, en) in enumerate(NEW_POLES):
        pid = _x("INSERT INTO pole (cleavage_id, slug, etiqueta, descripcion, orden) VALUES (:a, :s, :e, '', :o) RETURNING id",
                 a=axis, s=slug, e=es, o=i).scalar()
        _translate('pole', pid, 'etiqueta', pt, en)
    _x("INSERT INTO palette (country_id, cleavage_id, asignacion_polo_color, contraste_verificado, provisional) "
       "VALUES ('BO', :a, CAST(:j AS jsonb), true, true)", a=axis, j=json.dumps({p[0]: p[1] for p in NEW_POLES}))


def downgrade() -> None:
    """Restores axes and labels; the replaced descriptions are not restored."""
    row = _x(AXIS, c='BO', slug='mercado-estado').first()
    if row is not None and _x(AXIS, c='BO', slug='masismo-antimasismo').first() is not None:
        a = row[0]
        _x("DELETE FROM translation WHERE (source_tipo = 'cleavage' AND source_id = :a) OR (source_tipo = 'pole' AND "
           "source_id IN (SELECT id FROM pole WHERE cleavage_id = :a))", a=a)
        for table in ('palette', 'pole'):
            _x(f"DELETE FROM {table} WHERE cleavage_id = :a", a=a)
        _x("DELETE FROM cleavage WHERE id = :a", a=a)
        _x("UPDATE cleavage SET activo = true, tipo = 'secundario', orden = 2 WHERE country_id = 'BO' AND slug = 'gobierno-oposicion'")
        _x("UPDATE cleavage SET activo = true, orden = 0, vigente_hasta = NULL "
           "WHERE country_id = 'BO' AND slug = 'masismo-antimasismo'")
    for c, slug in SECONDARY:
        _x("UPDATE cleavage SET activo = true WHERE country_id = :c AND slug = :slug", c=c, slug=slug)
    _labels(1, 0)
