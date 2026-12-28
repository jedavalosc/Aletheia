"""International section seed (code XW): the outside sources, the loaded terms and nothing else.

No political axis: a fact rests on independent origins, not on poles (D76). The editor chose the sources
on 2026-12-28.
Agência Brasil's international feed is collected as part of Brazil's outlet and reaches this section with
the other national outlets' international notes.
"""
from __future__ import annotations

from datetime import date

START = date(2026, 12, 28)

AXES: list = []
TRANSLATED_AXES: dict = {}
CONTEXT: list = []

# nombre, tipo, alcance, region (country shown to the reader; None = several), url
OUTLETS = [
    ("El País", "diario", "nacional", "ES", "https://elpais.com"),
    ("elDiario.es", "digital", "nacional", "ES", "https://www.eldiario.es"),
    ("The Guardian", "diario", "nacional", "GB", "https://www.theguardian.com"),
    ("DW", "tv", "nacional", "DE", "https://www.dw.com"),
    ("El Tiempo", "diario", "nacional", "CO", "https://www.eltiempo.com"),
    ("The Hindu", "diario", "nacional", "IN", "https://www.thehindu.com"),
    ("Daily Maverick", "digital", "nacional", "ZA", "https://www.dailymaverick.co.za"),
    ("Global Voices", "digital", "nacional", None, "https://globalvoices.org"),
]
OFFICIAL = [
    ("Comisión Europea", "institucion", "nacional", "EU", "https://commission.europa.eu"),
]
# Main language of each outlet; a feed in another language says so in feeds_xw.json.
OUTLET_LANG = {"The Guardian": "en", "The Hindu": "en", "Daily Maverick": "en", "Global Voices": "en",
               "Comisión Europea": "en"}
# Outlets that publish translations of another one under the original byline: those are the other's reporting.
REPUBLISHES = {"elDiario.es": "The Guardian"}

DATA_GAPS = [
    {"pt": "Os feeds trazem o título e um resumo, não a matéria completa. DW, El Tiempo e The Hindu não dizem no feed se uma nota é própria ou de agência; por isso não contam como segunda origem.",
     "es": "Los canales traen el titular y un resumen, no la nota completa. DW, El Tiempo y The Hindu no dicen en su canal si una nota es propia o de agencia; por eso no cuentan como segundo origen.",
     "en": "Feeds carry the headline and a summary, not the full story. DW, El Tiempo and The Hindu do not say in their feeds whether a note is their own or an agency's, so they do not count as a second origin."},
    {"pt": "As fontes estão sobretudo na Europa. África, Ásia e Oriente Médio têm menos vozes próprias aqui.",
     "es": "Las fuentes están sobre todo en Europa. África, Asia y Medio Oriente tienen menos voces propias aquí.",
     "en": "The sources are mostly in Europe. Africa, Asia and the Middle East have fewer voices of their own here."},
]
EXCLUSIONS: list = []
CULTURAL_CANDIDATES: list = []
# The section takes the look of the country page it opens in; these tokens are only its record.
THEME_TOKENS = {"font_read": "Source Serif 4", "font_ui": "Inter", "font_headline": "Inter Display", "brand": "#5A4E40",
                "accent_ui": "#1F5E8C", "status_scale": ["#3A3A3A", "#5C5C5C", "#8A8A8A", "#B5B5B5", "transparent"]}
PHOTO_DIRECTION = ""
SECTIONS: list = []
LOADED_TERMS_FILE = "loaded_terms_xw.json"
