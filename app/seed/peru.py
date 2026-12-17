"""Peru configuration seed. Real, not fictional; drafted by Claude for the editor's signature
(docs/agentes.md, "agente de arranque de país"). Sources and open questions: docs/paises/peru.md.

Starting point: the worked example of the EII architecture document (section 4, "Ejemplo práctico:
Perú") and of the visual style guide, updated to December 2026. Axes and poles are HYPOTHESES
(es_hipotesis=True). The outlet list is for ingestion only: no outlet receives a position here.
Election results and the government in office live in CONTEXT, with source and date, never in code.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from .. import models as m

START = date(2026, 12, 14)

AXES = [
    # slug, nombre, tipo, activo, orden, descripcion, poles[(slug, etiqueta)]
    ("fujimorismo-antifujimorismo", "Fujimorismo / antifujimorismo", "principal", True, 0,
     "Fractura más estable desde los noventa; cruza izquierda y derecha. Desde el 28 de julio de 2026 el "
     "fujimorismo gobierna, así que el polo fujimorista coincide en buena parte con el oficialismo: revisar "
     "los nombres de los polos con el primer índice de medios.",
     [("campo-fujimorista", "Campo fujimorista y aliados"), ("campo-antifujimorista", "Campo antifujimorista")]),
    ("lima-sur-andino", "Lima y Callao / sur andino", "territorial", True, 1,
     "Con 98% de actas de la segunda vuelta de 2026, Sánchez rondaba 81% en Apurímac y Huancavelica y 78% en "
     "Cusco; Fujimori ganaba el Callao con cerca de 66% (Infobae, citado en el documento de arquitectura). "
     "Polo por región de la sede: Lima y Callao frente a Arequipa, Cusco, Puno, Apurímac, Ayacucho, "
     "Huancavelica, Moquegua y Tacna. Los medios del norte y la Amazonía no entran en este eje.",
     [("lima-callao", "Medios de Lima y Callao"), ("sur-andino", "Medios regionales del sur andino")]),
    ("establishment-antisistema", "Establishment institucional / antisistema", "secundario", True, 2,
     "No coincide del todo con el eje 1. Explica cobertura sobre el JNE, la ONPE, el Congreso bicameral y el "
     "Tribunal Constitucional, incluida la disputa sobre la proclamación del 3 de julio de 2026.",
     [("institucional", "Defensores del Congreso y los organismos electorales"),
      ("antisistema", "Críticos del sistema político")]),
    ("agenda-de-valores", "Agenda de valores", "candidato", False, 3,
     "Candidato: evaluar si añade información frente al eje 1 (educación sexual, enfoque de género, "
     "derechos reproductivos) antes de activarlo.",
     [("conservador-religioso", "Conservadurismo religioso"), ("progresista-secular", "Progresismo secular")]),
]

TRANSLATED_AXES = {
    "pt": {
        "Fujimorismo / antifujimorismo": "Fujimorismo / antifujimorismo",
        "Lima y Callao / sur andino": "Lima e Callao / sul andino",
        "Establishment institucional / antisistema": "Establishment institucional / antissistema",
        "Agenda de valores": "Agenda de costumes",
        "Campo fujimorista y aliados": "Campo fujimorista e aliados", "Campo antifujimorista": "Campo antifujimorista",
        "Medios de Lima y Callao": "Veículos de Lima e Callao",
        "Medios regionales del sur andino": "Veículos regionais do sul andino",
        "Defensores del Congreso y los organismos electorales": "Defensores do Congresso e dos órgãos eleitorais",
        "Críticos del sistema político": "Críticos do sistema político",
        "Conservadurismo religioso": "Conservadorismo religioso", "Progresismo secular": "Progressismo secular",
    },
    "en": {
        "Fujimorismo / antifujimorismo": "Fujimorismo / anti-Fujimorismo",
        "Lima y Callao / sur andino": "Lima and Callao / Andean south",
        "Establishment institucional / antisistema": "Institutional establishment / anti-system",
        "Agenda de valores": "Social-values agenda",
        "Campo fujimorista y aliados": "Fujimorista camp and allies", "Campo antifujimorista": "Anti-Fujimorista camp",
        "Medios de Lima y Callao": "Lima and Callao outlets",
        "Medios regionales del sur andino": "Regional outlets of the Andean south",
        "Defensores del Congreso y los organismos electorales": "Defenders of Congress and the electoral bodies",
        "Críticos del sistema político": "Critics of the political system",
        "Conservadurismo religioso": "Religious conservatism", "Progresismo secular": "Secular progressivism",
    },
}

# Ingestion list only: tipo, alcance, region (department code), url. No positions, no pole.
# Region codes: LIM Lima, CAL Callao, ARE Arequipa, CUS Cusco, PUN Puno, LAL La Libertad, PIU Piura, LOR Loreto.
OUTLETS = [
    ("El Comercio", "diario", "nacional", "LIM", "https://elcomercio.pe"),
    ("La República", "diario", "nacional", "LIM", "https://larepublica.pe"),
    ("Perú21", "diario", "nacional", "LIM", "https://peru21.pe"),
    ("Correo", "diario", "nacional", "LIM", "https://diariocorreo.pe"),
    ("Expreso", "diario", "nacional", "LIM", "https://www.expreso.com.pe"),
    ("Gestión", "diario", "nacional", "LIM", "https://gestion.pe"),
    ("La Razón (Perú)", "diario", "nacional", "LIM", "https://larazon.pe"),
    ("RPP Noticias", "radio", "nacional", "LIM", "https://rpp.pe"),
    ("Exitosa", "radio", "nacional", "LIM", "https://www.exitosanoticias.pe"),
    ("Canal N", "tv", "nacional", "LIM", "https://canaln.pe"),
    ("América Noticias", "tv", "nacional", "LIM", "https://www.americatv.com.pe/noticias"),
    ("Latina Noticias", "tv", "nacional", "LIM", "https://www.latina.pe/noticias"),
    ("Willax", "tv", "nacional", "LIM", "https://willax.pe"),
    ("Infobae Perú", "digital", "nacional", "LIM", "https://www.infobae.com/peru/"),
    ("Ojo Público", "digital", "nacional", "LIM", "https://ojo-publico.com"),
    ("IDL-Reporteros", "digital", "nacional", "LIM", "https://www.idl-reporteros.pe"),
    ("Convoca", "digital", "nacional", "LIM", "https://convoca.pe"),
    ("Wayka", "digital", "nacional", "LIM", "https://wayka.pe"),
    ("Caretas", "revista", "nacional", "LIM", "https://caretas.pe"),
    ("El Búho", "digital", "regional", "ARE", "https://elbuho.pe"),
    ("Diario Sin Fronteras", "diario", "regional", "ARE", "https://www.diariosinfronteras.com.pe"),
    ("Los Andes", "diario", "regional", "PUN", "https://www.losandes.com.pe"),
    ("Pachamama Radio", "radio", "regional", "PUN", "https://pachamamaradio.org"),
    ("Diario del Cusco", "diario", "regional", "CUS", "https://www.diariodelcusco.com"),
    ("La Industria", "diario", "regional", "LAL", "https://www.laindustria.pe"),
    ("El Tiempo (Piura)", "diario", "regional", "PIU", "https://eltiempo.pe"),
    ("Pro & Contra", "digital", "regional", "LOR", "https://www.proycontra.com.pe"),
]
OFFICIAL = [
    ("Andina (agencia estatal)", "agencia", "nacional", "LIM", "https://andina.pe"),
    ("El Peruano (diario oficial)", "diario", "nacional", "LIM", "https://elperuano.pe"),
    ("TV Perú Noticias", "tv", "nacional", "LIM", "https://www.tvperu.gob.pe"),
]

# Primary sources (fuente_primaria; listed for the methodology page).
PRIMARY_SOURCES = [
    "El Peruano (Normas Legales)", "Congreso de la República (Senado y Cámara de Diputados)",
    "Jurado Nacional de Elecciones (JNE)", "Oficina Nacional de Procesos Electorales (ONPE)",
    "Tribunal Constitucional", "Poder Judicial", "Ministerio Público – Fiscalía de la Nación", "INEI",
    "Banco Central de Reserva del Perú (BCRP)", "Ministerio de Economía y Finanzas (MEF)",
    "Contraloría General de la República", "Defensoría del Pueblo (reporte mensual de conflictos sociales)",
]

DATA_GAPS = [
    {"es": "La radio regional y comunitaria del sur andino y la Amazonía, buena parte en quechua y aimara, no entra en el conteo; tampoco WhatsApp, Facebook ni TikTok. La cobertura medida aquí es la del texto publicado en la web: sin esta nota, el sur andino aparecería con falsos puntos ciegos.",
     "pt": "O rádio regional e comunitário do sul andino e da Amazônia, em boa parte em quíchua e aimará, não entra na contagem; nem WhatsApp, Facebook ou TikTok. A cobertura medida aqui é a do texto publicado na web: sem esta nota, o sul andino apareceria com falsos pontos cegos.",
     "en": "Regional and community radio in the Andean south and the Amazon, much of it in Quechua and Aymara, is not counted; nor are WhatsApp, Facebook or TikTok. The coverage measured here is text published on the web: without this note, the Andean south would show false blind spots."},
    {"es": "Las fuentes de ingesta de Perú se verifican con el flujo feeds-check antes de la primera edición; los medios sin feed ni sitemap utilizable quedan fuera hasta tener uno.",
     "pt": "As fontes de ingestão do Peru são verificadas com o fluxo feeds-check antes da primeira edição; veículos sem feed ou sitemap utilizável ficam de fora até terem um.",
     "en": "Peru's ingestion sources are checked with the feeds-check workflow before the first edition; outlets without a usable feed or sitemap stay out until they have one."},
]

CONTEXT = [
    {"texto": "El JNE proclamó el 3 de julio de 2026 a Keiko Fujimori (Fuerza Popular) presidenta electa tras la segunda vuelta del 7 de junio, con 50,135% frente a 49,865% de Roberto Sánchez (Juntos por el Perú), según el conteo de la ONPE al 100% de actas.",
     "fuente": "El Comercio, 3 de julio de 2026", "fecha": "2026-07-03", "verificado": False},
    {"texto": "El 7 de julio de 2026 Roberto Sánchez calificó de ilegítimo al gobierno entrante porque el JNE proclamó con una apelación de su partido pendiente, y anunció un bloque opositor.",
     "fuente": "NODAL, 7 de julio de 2026", "fecha": "2026-07-07", "verificado": False},
    {"texto": "Desde 2026 el Congreso es bicameral: 60 senadores y 130 diputados.",
     "fuente": "Wikipedia, Elecciones generales de Perú de 2026", "fecha": "2026-12-17", "verificado": False},
]

EXCLUSIONS = [
    ("Naranja (identificado con Fuerza Popular, polo del eje principal)", ["#FF6600", "#F28C28"], "partidario"),
    ("Rojo y blanco (bandera; usado por varios partidos y por el Estado)", ["#D91023", "#FFFFFF"], "emblema"),
    ("Celeste (asociado a Renovación Popular)", ["#5BC2E7", "#00A3E0"], "partidario"),
    ("Color de Juntos por el Perú (por confirmar)", [], "partidario"),
    ("Bandera y escudo nacionales", ["#D91023"], "emblema"),
    ("Revista Amauta y gráfica indigenista de los años veinte", [], "partidario"),
    ("Diario oficial El Peruano como referencia visual (voz del Estado)", [], "emblema"),
    ("Símbolos religiosos", [], "religioso"),
    ("Imágenes de las protestas de 2022-2023 (Juliaca, Ayacucho, Lima) y de otros conflictos recientes", [], "conflicto"),
]

CULTURAL_CANDIDATES = [
    ("Quipu (registro en cuerdas y nudos)", "lenguaje", "candidata",
     "Patrimonio compartido; su sentido (un registro auditable) coincide con la promesa de la plataforma. Motivo de marca y separadores."),
    ("Algodón nativo de color (pardos y crudos)", "material", "candidata", "Base provisional del color de marca."),
    ("Tierra y adobe", "material", "candidata", "Textura sí; color no: la terracota queda cerca del naranja."),
    ("Rotulación pública peruana", "tipografia", "candidata", "Posible raíz de la tipografía de titulares."),
    ("Gráfica chicha (carteles de Lima y el valle del Mantaro)", "tipografia", "solo_seccion",
     "Puente entre Lima y los Andes, pero marcada por clase y usada en campañas: solo en Sociedad y cultura si pasa la prueba ciega."),
    ("Machu Picchu, huacas, balcones limeños", "paisaje", "solo_seccion",
     "Emblemas de un territorio o del turismo: nunca en la cabecera; fotografía de sección con paridad territorial."),
]

THEME_TOKENS = {
    "font_read": "Source Serif 4", "font_ui": "Inter",
    "font_headline": "Source Serif 4 (provisional; familia con raíz en la rotulación pública peruana pendiente del inventario)",
    "brand": "#5A4E40",        # pardo de algodón nativo, oscuro y poco saturado (provisional)
    "brand_politica": "#5C5A55",  # desaturado hacia gris piedra
    "pole_a": "#4C6A8B", "pole_b": "#7F5E7C",  # CIELAB L* 44, croma 22; ni naranja, ni rojo, ni celeste; prueba ciega pendiente
    "accent_ui": "#1F5E8C",
    "status_scale": ["#3A3A3A", "#5C5C5C", "#8A8A8A", "#B5B5B5", "transparent"],
}
PHOTO_DIRECTION = ("Luz natural, territorio con escala humana; cuota de imágenes del sur andino, la Amazonía y la costa "
                   "norte igual a la de Lima.")
SECTIONS = [
    ("politica", "#5C5A55", False, "Instituciones y documentos, sin rostros en acción; un conflicto minero va con este tratamiento", 4),
    ("justica", "#5C5A55", False, "Sedes y documentos", 4),
    ("economia", "#5A4E40", False, "Lugares de trabajo y mercados, paridad Lima/regiones; cifras tabulares", 3),
    ("meio-ambiente", "#6A6355", True, "Territorio y paisaje con escala humana; crudo del algodón con textura", 2),
    ("sociedade", "#6E6556", True, "Oficios, espacios públicos, vida cotidiana", 1),
]

LOADED_TERMS_FILE = "loaded_terms_pe.json"


def seed_peru(s: Session) -> m.Country:
    from .country import seed_country
    return seed_country(s, "PE")
