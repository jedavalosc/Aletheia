"""Bolivia configuration seed. Real, not fictional; drafted by Claude for the editor's signature
(docs/agentes.md, "agente de arranque de país"). Sources and open questions: docs/paises/bolivia.md.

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
    ("gobierno-oposicion", "Gobierno / oposición", "principal", True, 0,
     "Ordena la cobertura desde 2026: a favor o en contra del gobierno de Rodrigo Paz, por encima de los partidos. "
     "La oposición es diversa (el vicepresidente Lara, Quiroga, Doria Medina, los seguidores de Morales), así que "
     "este eje no distingue izquierda de derecha. Reemplaza al eje del MAS (D81).",
     [("oficialismo", "Gobierno de Rodrigo Paz y quienes lo apoyan"), ("oposicion", "Críticos del gobierno de Paz")]),
    ("occidente-oriente", "Occidente andino / oriente", "territorial", True, 1,
     "Polo por departamento de la sede: La Paz, Oruro y Potosí frente a Santa Cruz, Beni, Pando y Tarija. "
     "Cochabamba y Chuquisaca no entran en este eje (voto y cobertura mixtos).",
     [("occidente", "Medios del occidente andino"), ("oriente", "Medios del oriente y Tarija")]),
    ("mercado-estado", "Reformas de mercado / Estado y organizaciones sociales", "secundario", False, 2,
     "Separa a los opositores que el eje principal junta. Inactivo: no se muestra hasta que se pueda medir (D81).",
     [("reformas-mercado", "Partidarios de las reformas de mercado"),
      ("estado-organizaciones", "Defensores del papel del Estado y las organizaciones sociales")]),
    ("indigena-urbano", "Agenda indígena originaria / urbana", "candidato", False, 3,
     "Candidato: evaluar si añade información frente a los ejes 1 y 2 antes de activarlo.",
     [("indigena-originario", "Organizaciones indígenas originarias campesinas"),
      ("urbano-empresarial", "Sectores urbanos y empresariales")]),
]

TRANSLATED_AXES = {
    "pt": {
        "Gobierno / oposición": "Governo / oposição",
        "Occidente andino / oriente": "Ocidente andino / oriente",
        "Reformas de mercado / Estado y organizaciones sociales": "Reformas de mercado / Estado e organizações sociais",
        "Agenda indígena originaria / urbana": "Agenda indígena originária / urbana",
        "Gobierno de Rodrigo Paz y quienes lo apoyan": "Governo de Rodrigo Paz e quem o apoia",
        "Críticos del gobierno de Paz": "Críticos do governo de Paz",
        "Medios del occidente andino": "Veículos do ocidente andino", "Medios del oriente y Tarija": "Veículos do oriente e de Tarija",
        "Partidarios de las reformas de mercado": "Partidários das reformas de mercado",
        "Defensores del papel del Estado y las organizaciones sociales": "Defensores do papel do Estado e das organizações sociais",
        "Organizaciones indígenas originarias campesinas": "Organizações indígenas originárias camponesas",
        "Sectores urbanos y empresariales": "Setores urbanos e empresariais",
    },
    "en": {
        "Gobierno / oposición": "Government / opposition",
        "Occidente andino / oriente": "Andean west / eastern lowlands",
        "Reformas de mercado / Estado y organizaciones sociales": "Market reforms / state and social organisations",
        "Agenda indígena originaria / urbana": "Indigenous / urban agenda",
        "Gobierno de Rodrigo Paz y quienes lo apoyan": "Rodrigo Paz's government and its supporters",
        "Críticos del gobierno de Paz": "Critics of the Paz government",
        "Medios del occidente andino": "Andean west outlets", "Medios del oriente y Tarija": "Eastern lowlands and Tarija outlets",
        "Partidarios de las reformas de mercado": "Supporters of market reforms",
        "Defensores del papel del Estado y las organizaciones sociales": "Defenders of the role of the state and social organisations",
        "Organizaciones indígenas originarias campesinas": "Indigenous and peasant organisations",
        "Sectores urbanos y empresariales": "Urban and business sectors",
    },
}

# Region codes: LP La Paz, OR Oruro, PT Potosí, CB Cochabamba, CH Chuquisaca, TJ Tarija, SC Santa Cruz, BE Beni, PA Pando.
OUTLETS = [
    ("El Deber", "diario", "nacional", "SC", "https://eldeber.com.bo"),
    ("La Razón (Bolivia)", "diario", "nacional", "LP", "https://www.la-razon.com"),
    ("Los Tiempos", "diario", "nacional", "CB", "https://www.lostiempos.com"),
    ("Opinión", "diario", "regional", "CB", "https://www.opinion.com.bo"),
    ("Correo del Sur", "diario", "regional", "CH", "https://correodelsur.com"),
    ("El Diario (Bolivia)", "diario", "nacional", "LP", "https://www.eldiario.net"),
    ("El Potosí", "diario", "regional", "PT", "https://elpotosi.net"),
    ("El País (Tarija)", "diario", "regional", "TJ", "https://www.elpais.bo"),
    ("Brújula Digital", "digital", "nacional", "LP", "https://brujuladigital.net"),
    ("Visión 360", "digital", "nacional", "LP", "https://www.vision360.bo"),
    ("eju.tv", "digital", "nacional", "SC", "https://eju.tv"),
    ("Urgente.bo", "digital", "nacional", "LP", "https://urgente.bo"),
    ("Unitel", "tv", "nacional", "SC", "https://unitel.bo"),
    ("Red Uno", "tv", "nacional", "SC", "https://www.reduno.com.bo"),
    ("ATB", "tv", "nacional", "LP", "https://www.atb.com.bo"),
    ("Erbol", "radio", "nacional", "LP", "https://www.erbol.com.bo"),
    ("Radio Fides", "radio", "nacional", "LP", "https://www.radiofides.com"),
    ("Kawsachun Coca", "radio", "regional", "CB", "https://www.kawsachuncoca.com"),
]
OFFICIAL = [
    ("ABI (agencia estatal)", "agencia", "nacional", "LP", "https://abi.bo"),
    ("Bolivia TV", "tv", "nacional", "LP", "https://www.boliviatv.bo"),
]

PRIMARY_SOURCES = [
    "Gaceta Oficial del Estado Plurinacional", "Asamblea Legislativa Plurinacional",
    "Tribunal Supremo Electoral (TSE / OEP)", "Tribunal Constitucional Plurinacional", "Tribunal Supremo de Justicia",
    "Ministerio Público – Fiscalía General del Estado", "INE", "Banco Central de Bolivia (BCB)",
    "Ministerio de Economía y Finanzas Públicas (MEFP)", "Contraloría General del Estado", "Defensoría del Pueblo",
]

DATA_GAPS = [
    {"es": "La radio comunitaria y sindical (en aimara, quechua y guaraní, muy escuchada en el área rural y en el Chapare) y los grupos de WhatsApp y Facebook no entran en el conteo. La cobertura medida aquí es la del texto publicado en la web, que pesa más en las ciudades del eje troncal.",
     "pt": "O rádio comunitário e sindical (em aimará, quíchua e guarani, muito ouvido na área rural e no Chapare) e os grupos de WhatsApp e Facebook não entram na contagem. A cobertura medida aqui é a do texto publicado na web, que pesa mais nas cidades do eixo central.",
     "en": "Community and union radio (in Aymara, Quechua and Guarani, widely heard in rural areas and the Chapare) and WhatsApp and Facebook groups are not counted. The coverage measured here is text published on the web, which skews toward the cities of the central axis."},
    {"es": "Página Siete cerró en 2023; las fuentes de ingesta de Bolivia se verifican con el flujo feeds-check antes de la primera edición.",
     "pt": "O Página Siete fechou em 2023; as fontes de ingestão da Bolívia são verificadas com o fluxo feeds-check antes da primeira edição.",
     "en": "Página Siete closed in 2023; Bolivia's ingestion sources are checked with the feeds-check workflow before the first edition."},
]

CONTEXT = [
    {"texto": "Rodrigo Paz (PDC) ganó la segunda vuelta del 19 de octubre de 2025 frente a Jorge Tuto Quiroga (Alianza Libre); Edman Lara es vicepresidente. Asumió el 8 de noviembre de 2025.",
     "fuente": "eju.tv, proclamación del TSE", "fecha": "2025-10-24", "verificado": False},
    {"texto": "El gobierno declaró un estado de excepción desde el 20 de junio de 2026 por bloqueos de organizaciones campesinas del altiplano, la COB y seguidores de Evo Morales; el DS 5707 lo extendió hasta el 17 de diciembre de 2026.",
     "fuente": "Infobae, 17 de diciembre de 2026", "fecha": "2026-12-17", "verificado": False},
    {"texto": "En la oposición parlamentaria figuran Tuto Quiroga (Alianza Libre) y Samuel Doria Medina (Unidad Nacional).",
     "fuente": "Visión 360, 16 de diciembre de 2026", "fecha": "2026-12-16", "verificado": False},
]

EXCLUSIONS = [
    ("Azul del MAS-IPSP", ["#0033A0", "#1E4C9A"], "partidario"),
    ("Wiphala", [], "emblema"),
    ("Tricolor rojo, amarillo y verde (bandera)", ["#D52B1E", "#F9E300", "#007934"], "emblema"),
    ("Verde y blanco de Santa Cruz (bandera departamental, identidad cívica del oriente)", ["#00843D", "#FFFFFF"], "emblema"),
    ("Biblia y crucifijo en el Palacio (noviembre de 2019)", [], "religioso"),
    ("Imágenes de la crisis de 2019 (Sacaba, Senkata) y de los bloqueos de 2026", [], "conflicto"),
]

CULTURAL_CANDIDATES = [
    ("Textil andino (aguayo) en tonos crudos, sin la paleta de la wiphala", "material", "candidata",
     "Textura de marca; nunca el colorido completo, que se lee como emblema."),
    ("Piedra y adobe del altiplano", "material", "candidata", "Base del color de marca."),
    ("Madera y fibras del oriente", "material", "candidata", "Contrapeso territorial al material andino."),
    ("Rotulación de minibuses y letreros de mercado", "tipografia", "solo_seccion",
     "Fuerte identidad paceña; solo en Sociedad y cultura si pasa la prueba ciega."),
    ("Illimani, salar de Uyuni, misiones jesuíticas", "paisaje", "solo_seccion",
     "Emblemas de una región: nunca en la cabecera; fotografía de sección con paridad territorial."),
]

THEME_TOKENS = {
    "font_read": "Source Serif 4", "font_ui": "Inter",
    "font_headline": "Source Serif 4 (provisional)",
    "brand": "#5B5146",         # piedra y adobe del altiplano, oscuro y poco saturado (provisional)
    "brand_politica": "#5C5A55",
    "pole_a": "#2C7277", "pole_b": "#865F4B",  # CIELAB L* 44, croma 22: verde azulado / arcilla; ni azul MAS ni verde cruceño
    "accent_ui": "#1F5E8C",
    "status_scale": ["#3A3A3A", "#5C5C5C", "#8A8A8A", "#B5B5B5", "transparent"],
}
PHOTO_DIRECTION = ("Luz natural, territorio con escala humana; paridad entre altiplano, valles y oriente, y entre ciudad "
                   "y área rural.")
SECTIONS = [
    ("politica", "#5C5A55", False, "Instituciones y documentos, sin rostros en acción; bloqueos con el mismo tratamiento", 4),
    ("justica", "#5C5A55", False, "Sedes y documentos", 4),
    ("economia", "#5B5146", False, "Mercados, minería y agroindustria con paridad territorial; cifras tabulares", 3),
    ("meio-ambiente", "#6A6355", True, "Territorio y paisaje con escala humana", 2),
    ("sociedade", "#6E6556", True, "Oficios, espacios públicos, vida cotidiana", 1),
]

LOADED_TERMS_FILE = "loaded_terms_bo.json"


def seed_bolivia(s: Session) -> m.Country:
    from .country import seed_country
    return seed_country(s, "BO")
