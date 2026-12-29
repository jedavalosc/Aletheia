"""Argentina configuration seed. Real, not fictional; drafted by Claude for the editor's signature
(docs/agentes.md, "agente de arranque de país"). Sources and open questions: docs/paises/argentina.md.

Axes and poles are HYPOTHESES (es_hipotesis=True). The outlet list is for ingestion only: no outlet
receives a position here. Election results and the government in office live in CONTEXT, with source
and date, never in code.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from .. import models as m

START = date(2026, 12, 14)

AXES = [
    ("libertarios-peronismo", "Oficialismo libertario / peronismo", "principal", True, 0,
     "Fractura que ordena la cobertura desde 2023: La Libertad Avanza y aliados frente al peronismo en sus "
     "variantes. El PRO y los bloques de la UCR que votan con el gobierno cuentan como aliados; el Frente de "
     "Izquierda y Provincias Unidas quedan fuera de los dos campos (D81).",
     [("campo-libertario", "Gobierno de Milei y aliados"), ("campo-peronista", "Peronismo y aliados")]),
    ("amba-interior", "AMBA / interior", "territorial", True, 1,
     "Polo por sede: Ciudad de Buenos Aires y conurbano (AMBA, incluida La Plata) frente al resto de las "
     "provincias. Mide cuánto de la agenda nacional se escribe desde el puerto.",
     [("amba", "Medios del AMBA"), ("interior", "Medios del interior")]),
    ("ortodoxia-heterodoxia", "Ortodoxia de mercado / heterodoxia", "secundario", False, 2,
     "Explica la cobertura económica (inflación, ajuste, tipo de cambio, FMI), que no siempre sigue al eje 1.",
     [("ortodoxia", "Ortodoxia de mercado"), ("heterodoxia", "Heterodoxia y desarrollismo")]),
    ("agenda-de-derechos", "Agenda de derechos / agenda conservadora", "candidato", False, 3,
     "Candidato: evaluar si añade información frente al eje 1 (aborto, género, memoria de la dictadura) antes "
     "de activarlo.",
     [("agenda-de-derechos", "Agenda de derechos"), ("agenda-conservadora", "Agenda conservadora")]),
]

TRANSLATED_AXES = {
    "pt": {
        "Oficialismo libertario / peronismo": "Governismo libertário / peronismo",
        "AMBA / interior": "AMBA / interior",
        "Ortodoxia de mercado / heterodoxia": "Ortodoxia de mercado / heterodoxia",
        "Agenda de derechos / agenda conservadora": "Agenda de direitos / agenda conservadora",
        "Gobierno de Milei y aliados": "Governo de Milei e aliados", "Peronismo y aliados": "Peronismo e aliados",
        "Medios del AMBA": "Veículos da AMBA", "Medios del interior": "Veículos do interior",
        "Ortodoxia de mercado": "Ortodoxia de mercado", "Heterodoxia y desarrollismo": "Heterodoxia e desenvolvimentismo",
        "Agenda de derechos": "Agenda de direitos", "Agenda conservadora": "Agenda conservadora",
    },
    "en": {
        "Oficialismo libertario / peronismo": "Libertarian government / Peronism",
        "AMBA / interior": "Greater Buenos Aires / interior provinces",
        "Ortodoxia de mercado / heterodoxia": "Market orthodoxy / heterodoxy",
        "Agenda de derechos / agenda conservadora": "Rights agenda / conservative agenda",
        "Gobierno de Milei y aliados": "Milei government and allies", "Peronismo y aliados": "Peronism and allies",
        "Medios del AMBA": "Greater Buenos Aires outlets", "Medios del interior": "Interior-province outlets",
        "Ortodoxia de mercado": "Market orthodoxy", "Heterodoxia y desarrollismo": "Heterodoxy and developmentalism",
        "Agenda de derechos": "Rights agenda", "Agenda conservadora": "Conservative agenda",
    },
}

# Region codes: CABA Ciudad de Buenos Aires, GBA conurbano y La Plata, BA resto de la provincia de Buenos Aires,
# CBA Córdoba, SFE Santa Fe, MZA Mendoza, TUC Tucumán, SAL Salta, SJU San Juan, RNG Río Negro/Neuquén, MIS Misiones.
OUTLETS = [
    ("Clarín", "diario", "nacional", "CABA", "https://www.clarin.com"),
    ("La Nación", "diario", "nacional", "CABA", "https://www.lanacion.com.ar"),
    ("Infobae", "digital", "nacional", "CABA", "https://www.infobae.com"),
    ("Página/12", "diario", "nacional", "CABA", "https://www.pagina12.com.ar"),
    ("Perfil", "diario", "nacional", "CABA", "https://www.perfil.com"),
    ("Ámbito", "diario", "nacional", "CABA", "https://www.ambito.com"),
    ("El Cronista", "diario", "nacional", "CABA", "https://www.cronista.com"),
    ("La Política Online", "digital", "nacional", "CABA", "https://www.lapoliticaonline.com"),
    ("El Destape", "digital", "nacional", "CABA", "https://www.eldestapeweb.com"),
    ("elDiarioAR", "digital", "nacional", "CABA", "https://www.eldiarioar.com"),
    ("Tiempo Argentino", "diario", "nacional", "CABA", "https://www.tiempoar.com.ar"),
    ("La Izquierda Diario", "digital", "nacional", "CABA", "https://www.laizquierdadiario.com"),
    ("La Derecha Diario", "digital", "nacional", "CABA", "https://derechadiario.com.ar"),
    ("Chequeado", "digital", "nacional", "CABA", "https://chequeado.com"),
    ("Letra P", "digital", "nacional", "CABA", "https://www.letrap.com.ar"),
    ("TN", "tv", "nacional", "CABA", "https://tn.com.ar"),
    ("C5N", "tv", "nacional", "CABA", "https://www.c5n.com"),
    ("A24", "tv", "nacional", "CABA", "https://www.a24.com"),
    ("Radio Mitre", "radio", "nacional", "CABA", "https://radiomitre.cienradios.com"),
    ("El Día (La Plata)", "diario", "regional", "GBA", "https://www.eldia.com"),
    ("La Nueva (Bahía Blanca)", "diario", "regional", "BA", "https://www.lanueva.com"),
    ("La Voz del Interior", "diario", "regional", "CBA", "https://www.lavoz.com.ar"),
    ("La Capital (Rosario)", "diario", "regional", "SFE", "https://www.lacapital.com.ar"),
    ("El Litoral", "diario", "regional", "SFE", "https://www.ellitoral.com"),
    ("Los Andes (Mendoza)", "diario", "regional", "MZA", "https://www.losandes.com.ar"),
    ("La Gaceta (Tucumán)", "diario", "regional", "TUC", "https://www.lagaceta.com.ar"),
    ("El Tribuno (Salta)", "diario", "regional", "SAL", "https://www.eltribuno.com"),
    ("Diario de Cuyo", "diario", "regional", "SJU", "https://www.diariodecuyo.com.ar"),
    ("Río Negro", "diario", "regional", "RNG", "https://www.rionegro.com.ar"),
    ("Misiones Online", "digital", "regional", "MIS", "https://misionesonline.net"),
]
# No state news agency since Télam closed; the official voice is the Boletín Oficial and public media.
OFFICIAL = [
    ("Radio Nacional", "radio", "nacional", "CABA", "https://www.radionacional.com.ar"),
    ("TV Pública", "tv", "nacional", "CABA", "https://www.tvpublica.com.ar"),
]

PRIMARY_SOURCES = [
    "Boletín Oficial de la República Argentina", "Honorable Cámara de Diputados de la Nación", "Senado de la Nación",
    "Corte Suprema de Justicia de la Nación (CIJ)", "Cámara Nacional Electoral", "INDEC",
    "Banco Central de la República Argentina (BCRA)", "Ministerio de Economía", "Auditoría General de la Nación",
    "Oficina de Presupuesto del Congreso",
]

DATA_GAPS = [
    {"es": "La radio AM y FM del interior, los canales provinciales y las redes (X, YouTube, streaming, TikTok) no entran en el conteo. La cobertura medida aquí es la del texto publicado en la web, dominada por medios del AMBA: el eje territorial existe para hacer visible ese sesgo.",
     "pt": "O rádio AM e FM do interior, os canais provinciais e as redes (X, YouTube, streaming, TikTok) não entram na contagem. A cobertura medida aqui é a do texto publicado na web, dominada por veículos da AMBA: o eixo territorial existe para tornar visível esse viés.",
     "en": "AM and FM radio in the interior, provincial channels and social platforms (X, YouTube, streaming, TikTok) are not counted. The coverage measured here is text published on the web, dominated by Greater Buenos Aires outlets: the territorial axis exists to make that bias visible."},
    {"es": "No hay agencia estatal de noticias desde el cierre de Télam; las fuentes de ingesta de Argentina se verifican con el flujo feeds-check antes de la primera edición.",
     "pt": "Não há agência estatal de notícias desde o fechamento da Télam; as fontes de ingestão da Argentina são verificadas com o fluxo feeds-check antes da primeira edição.",
     "en": "There has been no state news agency since Télam closed; Argentina's ingestion sources are checked with the feeds-check workflow before the first edition."},
]

CONTEXT = [
    {"texto": "La Libertad Avanza ganó las elecciones legislativas del 26 de octubre de 2025 con más del 40% de los votos a nivel nacional.",
     "fuente": "Chequeado / Infobae, 27 de octubre de 2025", "fecha": "2025-10-27", "verificado": False},
    {"texto": "En las sesiones extraordinarias de diciembre de 2026 el Congreso trata el Presupuesto 2027, una reforma electoral que suspende las PASO y la llamada Ley Malvinas.",
     "fuente": "Infobae, 30 de noviembre de 2026", "fecha": "2026-11-30", "verificado": False},
]

EXCLUSIONS = [
    ("Violeta de La Libertad Avanza (polo del eje principal)", ["#6C2C91", "#7B2D8E"], "partidario"),
    ("Celeste y blanco (bandera; usado por casi todos los partidos)", ["#74ACDF", "#FFFFFF"], "emblema"),
    ("Iconografía peronista (Perón, Evita, escudo del PJ, marcha)", [], "partidario"),
    ("León y motosierra", [], "partidario"),
    ("Pañuelos verde y celeste (debate del aborto)", ["#00A651", "#74ACDF"], "partidario"),
    ("Pañuelos blancos de Madres y Abuelas de Plaza de Mayo", [], "conflicto"),
    ("Imágenes de Malvinas", [], "conflicto"),
    ("Sol de Mayo y escudo nacional", [], "emblema"),
]

CULTURAL_CANDIDATES = [
    ("Fileteado porteño", "tipografia", "solo_seccion",
     "Patrimonio de la UNESCO pero porteño: solo en Sociedad y cultura, nunca en la cabecera."),
    ("Cuero y lana cruda", "material", "candidata", "Base provisional del color de marca, compartida por el interior."),
    ("Ladrillo y adoquín", "material", "candidata", "Textura urbana común a muchas ciudades del país."),
    ("Señalética de rutas nacionales", "tipografia", "candidata", "Posible raíz de la tipografía de titulares."),
    ("Obelisco, Glaciar Perito Moreno, Quebrada de Humahuaca", "paisaje", "solo_seccion",
     "Emblemas de un lugar: nunca en la cabecera; fotografía de sección con paridad territorial."),
]

THEME_TOKENS = {
    "font_read": "Source Serif 4", "font_ui": "Inter",
    "font_headline": "Source Serif 4 (provisional)",
    "brand": "#584C42",         # cuero y lana cruda, oscuro y poco saturado (provisional)
    "brand_politica": "#5C5A55",
    "pole_a": "#2C7277", "pole_b": "#865F4B",  # CIELAB L* 44, croma 22: verde azulado / arcilla; ni violeta ni celeste
    "accent_ui": "#1F5E8C",
    "status_scale": ["#3A3A3A", "#5C5C5C", "#8A8A8A", "#B5B5B5", "transparent"],
}
PHOTO_DIRECTION = ("Luz natural, territorio con escala humana; cuota de imágenes del interior igual a la del AMBA.")
SECTIONS = [
    ("politica", "#5C5A55", False, "Instituciones y documentos, sin rostros en acción", 4),
    ("justica", "#5C5A55", False, "Sedes y documentos", 4),
    ("economia", "#584C42", False, "Lugares de trabajo, comercios y campo con paridad AMBA/interior; cifras tabulares", 3),
    ("meio-ambiente", "#6A6355", True, "Territorio y paisaje con escala humana", 2),
    ("sociedade", "#6E6556", True, "Oficios, espacios públicos, vida cotidiana", 1),
]

LOADED_TERMS_FILE = "loaded_terms_ar.json"


def seed_argentina(s: Session) -> m.Country:
    from .country import seed_country
    return seed_country(s, "AR")
