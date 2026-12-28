"""Country profiles: everything that changes from one country to another in CODE
(time zone, source language, prompt examples, scope filters, territorial rule).

Editable editorial configuration (axes, poles, outlets, loaded terms, exclusions)
lives in the database and is seeded from app/seed/<country>.py. A profile holds
only what the pipeline needs before it can read the database, or what is a
language convention rather than an editorial decision.

Brazil renders every prompt exactly as before (tests check it), so its prompt
versions did not change. Peru, Bolivia and Argentina are new instances of the
same process (docs/agentes.md, "Proceso general"); see docs/paises/.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from zoneinfo import ZoneInfo

LANGS = ("pt", "es", "en")  # every edition is published in the three platform languages


@dataclass(frozen=True)
class Profile:
    id: str                      # ISO 3166-1 alpha-2, as in country.id
    slug: str                    # URL prefix: /br/pt/..., /pe/es/...
    nombre: dict                 # {lang: country name}
    tz: str                      # IANA zone; the weekly window runs on local time
    tz_label: dict               # {lang: label after the time}
    source_lang: str             # language the chronicle is written in; the other two are translations
    lang_name: str               # for prompts: "Brazilian Portuguese", "Spanish as written in Peru"
    lang_short: str              # "Portuguese" / "Spanish"
    adjective: str               # "Brazil" -> prompts say "for Brazil"; "Brazilian news headlines"
    demonym_en: str
    seed_module: str             # app.seed.<module>
    feeds_file: str              # app/seed/<file>
    accept_language: str
    # Prompt fragments, in the source language.
    prompt_terms: str            # loaded terms named in prompts (the full list is in the database)
    attr_verbs: str              # neutral attribution verbs
    attr_outlets_example: str    # "segundo a Folha de S.Paulo e o g1"
    primary_examples: str        # "IBGE, TSE"
    title_speaker_example: str   # '"Lula diz que..."'
    title_outlets_example: str   # '"..., dizem veículos" or "..., segundo veículos"'
    title_facts_example: str     # '"STF decide…", "Governo anuncia…"'
    day_example: str             # '"neste domingo (11)"'
    assessment_examples: str
    attrib_example: str          # '("Segundo X, ...", "X afirmou que ...")'
    evaluative_examples: str     # "(polêmico, histórico, duro, radical)"
    intent_examples: str         # "(tentou esconder, manobrou)"
    banned_verbs: str            # '"alegou", "revelou", ...'
    certainty_examples: str      # "(sem dúvida, é evidente que, tudo indica)"
    pronoun_examples: str        # '"ele", "a decisão"'
    faithful_outlets_example: str
    faithful_title_example: str
    # Translation: target languages and equivalences, from the source language.
    translate: dict = field(default_factory=dict)
    # Clustering and scope.
    stopwords: frozenset = frozenset()
    scope_path_extra: str = ""   # regex alternatives (URL sections) added to the shared list
    scope_title_extra: str = ""  # regex alternatives (headline cues) added to the shared list
    # Territorial axis: head-office region -> pole. A set of regions for pole A (-1) and/or pole B (+1);
    # None means "every other region". Outlets in neither set get no territorial position.
    territorial_a: frozenset | None = None
    territorial_b: frozenset | None = None
    privacy_law: dict = field(default_factory=dict)
    official_note: dict = field(default_factory=dict)  # methodology: which official sources belong to no pole
    fragments: dict = field(default_factory=dict)      # other prompt fragments, by placeholder name
    # The international section (XW) is not a country: no political axis, facts rest on independent origins (D76).
    con_eje: bool = True
    min_events: int = 6
    max_events: int = 12
    prompt_extra: dict = field(default_factory=dict)   # {step: rules appended to that step's system prompt}

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.tz)

    @property
    def langs(self) -> tuple[str, ...]:
        """Source language first, then the translations."""
        return (self.source_lang,) + tuple(l for l in LANGS if l != self.source_lang)

    @property
    def targets(self) -> tuple[str, ...]:
        return tuple(l for l in LANGS if l != self.source_lang)

    def name(self, lang: str) -> str:
        return self.nombre.get(lang) or self.nombre[self.source_lang]

    def site_name(self, lang: str) -> str:
        return f"Aletheia News {self.name(lang)}"

    def territorial_score(self, region: str | None) -> float | None:
        r = region or ""
        a, b = self.territorial_a, self.territorial_b
        if b is not None and r in b:
            return 1.0
        if a is not None and r in a:
            return -1.0
        if a is not None and b is None:
            return 1.0   # every region outside A is B
        if b is not None and a is None:
            return -1.0  # every region outside B is A
        return None      # region in neither set: no territorial position

    def system(self, step: str, template: str) -> str:
        """The rendered system prompt of a step, plus this profile's own rules for it (none for a country)."""
        extra = self.prompt_extra.get(step)
        return self.render(template) + (f"\n{extra}" if extra else "")

    def render(self, text: str) -> str:
        """Fill the {{KEY}} placeholders of a prompt template."""
        values = {
            "COUNTRY": self.nombre["en"], "LANG": self.lang_name, "LANG_SHORT": self.lang_short,
            "ADJ": self.adjective, "TERMS": self.prompt_terms, "ATTR_VERBS": self.attr_verbs,
            "ATTR_OUTLETS": self.attr_outlets_example, "PRIMARY": self.primary_examples,
            "TITLE_SPEAKER": self.title_speaker_example, "TITLE_OUTLETS": self.title_outlets_example,
            "TITLE_FACTS": self.title_facts_example, "DAY": self.day_example,
            "ASSESS": self.assessment_examples, "ATTRIB": self.attrib_example,
            "EVALUATIVE": self.evaluative_examples, "INTENT": self.intent_examples,
            "BANNED_VERBS": self.banned_verbs, "CERTAINTY": self.certainty_examples,
            "PRONOUNS": self.pronoun_examples, "FAITHFUL_OUTLETS": self.faithful_outlets_example,
            "FAITHFUL_TITLE": self.faithful_title_example, "NAME_PT": self.nombre["pt"],
            "CLUSTER_TERMS": self.prompt_terms,
            **self.fragments,
        }
        return re.sub(r"\{\{([A-Z_]+)\}\}", lambda mt: values[mt.group(1)], text)


_PT_STOP = """a o e é de da do das dos em no na nos nas um uma uns umas que se por para com como ao aos à às
ser foi são era sobre mais mas ou já não sim seu sua seus suas ele ela eles elas isso essa esse este esta
entre após até sem sob pelo pela pelos pelas onde quando quem qual quais também ainda muito muita
diz dizem disse afirma afirmou segundo contra após durante depois antes hoje ontem amanhã ano anos dia dias
vai vão ter tem têm pode podem deve devem há fica ficam faz fazem veja confira saiba entenda vídeo vídeos
ao-vivo acompanhe novo nova novos novas primeiro primeira mil milhões bilhões r$ brasil brasileiro brasileira"""

_ES_STOP = """a al ante bajo con contra de del desde durante e el ella ellas ellos en entre era es esa ese eso esta
este esto fue fueron ha han hasta hay la las le les lo los más mas muy ni no nos o otra otro para pero por
porque que quien quienes se ser sin sobre son su sus también tras un una unos unas y ya
dice dicen dijo afirma afirmó según tras luego antes hoy ayer mañana año años día días
va van tiene tienen puede pueden debe deben hace hacen vea mira conoce entérate video videos en-vivo minuto
nuevo nueva nuevos nuevas primer primero primera mil millones s/ us$ bs ars"""

_ES_SCOPE_PATH = (r"deportes|deporte|futbol|fútbol|olimpicos|tenis|voley|vóley|automovilismo|espectaculos|espectáculos|"
                  r"farandula|farándula|entretenimiento|famosos|celebridades|show|tv|television|teleserie|telenovela|"
                  r"horoscopo|horóscopo|recetas|gastronomia|cocina|moda|belleza|viajes|turismo|mascotas|videojuegos|"
                  r"loteria|lotería|quiniela|tinka|bienestar|estilo-de-vida|vida-y-estilo|ocio")
_ES_SCOPE_TITLE = (r"gol|goles|fecha \d+|liga 1|liga profesional|libertadores|sudamericana|copa américa|selección peruana|"
                   r"la verde|la albiceleste|la blanquirroja|clásico|hinchas|director técnico|dt de|fichaje|"
                   r"reality|telenovela|farándula|influencer|romance|horóscopo|signo|receta|lotería|quiniela|tinka|"
                   r"look|celebridad|famosa|famoso")

_ES_TRANSLATE = {
    "pt": dict(lang_name="Brazilian Portuguese (agency register, as Agência Brasil or Folha's news pages)",
               said="disse/afirmou", according="segundo/de acordo com", reported="informou",
               investigated="investigado", defendant="réu/processado", injunction="medida cautelar/liminar",
               chamber="{chamber_pt}",
               extra="Use 'disse' as the default verb; avoid 'disparou', 'rebateu'. Figures: 1.240; 3,5%."),
    "en": dict(lang_name="English (AP style)", said="said", according="according to", reported="said/reported",
               investigated="under investigation", defendant="defendant", injunction="injunction/preliminary ruling",
               chamber="{chamber_en}",
               extra="Use 'said' almost always; avoid 'claimed', 'slammed', 'blasted'. Figures: 1,240; 3.5%."),
}


def _es_translate(chamber_pt: str, chamber_en: str) -> dict:
    return {lang: {k: (v.format(chamber_pt=chamber_pt, chamber_en=chamber_en) if k == "chamber" else v)
                   for k, v in cfg.items()} for lang, cfg in _ES_TRANSLATE.items()}


def _es_common(**kw) -> dict:
    base = dict(
        lang_short="Spanish", source_lang="es",
        attr_verbs="dijo, afirmó, informó, según, de acuerdo con",
        day_example='"este domingo 11"',
        assessment_examples='("expuso fallas", "representa continuidad", "genera impacto")',
        attrib_example='("Según X, ...", "X afirmó que ...")',
        evaluative_examples="(polémico, histórico, duro, radical)",
        intent_examples="(intentó ocultar, maniobró)",
        banned_verbs='"alegó", "reveló", "disparó", "arremetió", "fustigó", "atacó"',
        certainty_examples="(sin duda, es evidente que, todo indica)",
        pronoun_examples='"él", "la decisión"',
        stopwords=frozenset(_ES_STOP.split()),
        scope_path_extra=_ES_SCOPE_PATH, scope_title_extra=_ES_SCOPE_TITLE,
    )
    base["fragments"] = {
        "SEGUNDO": "según", "TENSE_EX": '("gana 3 a 0" -> "ganaba 3 a 0")',
        "SRC_SAID": "dijo/afirmó", "SRC_ACCORDING": "según/de acuerdo con", "SRC_REPORTED": "informó",
        "SRC_INVESTIGATED": "investigado", "SRC_DEFENDANT": "procesado/acusado", "SRC_INJUNCTION": "medida cautelar",
        "SRC_CHAMBER": "Cámara de Diputados",
        **kw.pop("fragments", {}),
    }
    base.update(kw)
    city, abbr = base.pop("_city"), base.pop("_abbr")
    city_pt = base.pop("_city_pt", city)
    base["tz_label"] = {"pt": f"horário de {city_pt}", "es": f"hora de {city}", "en": abbr}
    return base


PROFILES: dict[str, Profile] = {
    "BR": Profile(
        id="BR", slug="br", nombre={"pt": "Brasil", "es": "Brasil", "en": "Brazil"}, tz="America/Sao_Paulo",
        tz_label={"pt": "horário de Brasília", "es": "hora de Brasilia", "en": "BRT"},
        source_lang="pt", lang_name="Brazilian Portuguese", lang_short="Portuguese", adjective="Brazilian",
        demonym_en="Brazilian", seed_module="brasil", feeds_file="feeds_br.json", accept_language="pt-BR,pt;q=0.9",
        prompt_terms=("invasão, ocupação, golpe, censura, ditadura, fascista, comunista, petralha, bolsominion, mito,\n"
                      "  ladrão, terrorista, baderneiro, regime de X"),
        attr_verbs="disse, afirmou, informou,\n  segundo, de acordo com",
        attr_outlets_example='"segundo a Folha de S.Paulo e o g1"', primary_examples="IBGE, TSE",
        title_speaker_example='"Lula diz que..."',
        title_outlets_example='"..., dizem veículos" or "..., segundo veículos"',
        title_facts_example='"STF decide…", "Governo anuncia…"', day_example='"neste domingo (11)"',
        assessment_examples='("expôs falhas", "representa continuidade", "gera impacto")',
        attrib_example='("Segundo X, ...", "X afirmou que ...")',
        evaluative_examples="(polêmico,\n  histórico, duro, radical)", intent_examples="(tentou esconder, manobrou)",
        banned_verbs='"alegou", "revelou", "disparou", "rebateu", "atacou"',
        certainty_examples="(sem dúvida, é evidente que, tudo indica)", pronoun_examples='"ele", "a decisão"',
        faithful_outlets_example='"segundo o g1 e a Folha"', faithful_title_example='"segundo veículos" / "dizem veículos"',
        translate={},  # Brazil keeps draft.LANGS (es, en) unchanged
        stopwords=frozenset(_PT_STOP.split()),
        territorial_a=None, territorial_b=frozenset({"N", "NE"}),
        privacy_law={"pt": "LGPD", "es": "LGPD", "en": "LGPD"},
        official_note={"pt": "Agência Brasil/EBC", "es": "Agência Brasil/EBC", "en": "Agência Brasil/EBC"},
        fragments={
            "CLUSTER_TERMS": ("invasão, ocupação, golpe,\n  censura, ditadura, fascista, comunista, petralha, bolsominion, "
                              "mito, ladrão, terrorista, baderneiro, regime"),
            "SEGUNDO": "segundo", "TENSE_EX": '("tem 3 a 0" -> "estava em 3 a 0")',
            "SRC_SAID": "disse/afirmou", "SRC_ACCORDING": "segundo/de acordo com", "SRC_REPORTED": "informou",
            "SRC_INVESTIGATED": "investigado", "SRC_DEFENDANT": "réu", "SRC_INJUNCTION": "liminar",
            "SRC_CHAMBER": "Câmara dos Deputados",
            "CHAT_TERMS": '"invasão", "ocupação", "golpe", "censura"',
        },
    ),
    "PE": Profile(
        id="PE", slug="pe", nombre={"pt": "Peru", "es": "Perú", "en": "Peru"}, tz="America/Lima",
        lang_name="Spanish as written in Peru", adjective="Peruvian", demonym_en="Peruvian",
        seed_module="peru", feeds_file="feeds_pe.json", accept_language="es-PE,es;q=0.9",
        prompt_terms=("terruco, terruqueo, caviar, golpe, golpista, dictadura, régimen de X, fujimontesinista,\n"
                      "  comunista, senderista, violentistas, vándalos, azuzadores, pacto mafioso, masacre, invasión, usurpación"),
        attr_outlets_example='"según El Comercio y La República"', primary_examples="INEI, JNE, ONPE",
        title_speaker_example='"Fujimori dice que..."',
        title_outlets_example='"..., según medios" or "..., informan medios"',
        title_facts_example='"TC resuelve…", "Gobierno anuncia…", "Congreso aprueba…"',
        faithful_outlets_example='"según RPP y El Comercio"', faithful_title_example='"según medios" / "informan medios"',
        translate=_es_translate("Câmara de Deputados (Peru)", "Chamber of Deputies (Peru)"),
        territorial_a=frozenset({"LIM", "CAL"}),
        territorial_b=frozenset({"ARE", "CUS", "PUN", "APU", "AYA", "HUV", "MOQ", "TAC"}),
        privacy_law={"pt": "Lei 29.733 de proteção de dados pessoais do Peru",
                     "es": "Ley 29733 de Protección de Datos Personales",
                     "en": "Peru's Personal Data Protection Law 29733"},
        official_note={"pt": "Andina, El Peruano e TV Perú", "es": "Andina, El Peruano y TV Perú",
                       "en": "Andina, El Peruano and TV Perú"},
        **_es_common(_city="Lima", _abbr="PET", fragments={"CHAT_TERMS": '"terruco", "caviar", "golpe", "dictadura"'}),
    ),
    "BO": Profile(
        id="BO", slug="bo", nombre={"pt": "Bolívia", "es": "Bolivia", "en": "Bolivia"}, tz="America/La_Paz",
        lang_name="Spanish as written in Bolivia", adjective="Bolivian", demonym_en="Bolivian",
        seed_module="bolivia", feeds_file="feeds_bo.json", accept_language="es-BO,es;q=0.9",
        prompt_terms=("golpe, golpista, fraude, dictadura, régimen de X, masista, evista, arcista, pitita, camba, colla,\n"
                      "  indio, narco, narcoestado, terrorista, guerreros digitales, persecución política, lawfare"),
        attr_outlets_example='"según El Deber y La Razón"', primary_examples="INE, TSE, BCB",
        title_speaker_example='"Paz dice que..."',
        title_outlets_example='"..., según medios" or "..., informan medios"',
        title_facts_example='"TCP resuelve…", "Gobierno anuncia…", "Asamblea aprueba…"',
        faithful_outlets_example='"según Unitel y El Deber"', faithful_title_example='"según medios" / "informan medios"',
        translate=_es_translate("Câmara de Deputados (Bolívia)", "Chamber of Deputies (Bolivia)"),
        territorial_a=frozenset({"LP", "OR", "PT"}),
        territorial_b=frozenset({"SC", "BE", "PA", "TJ"}),
        privacy_law={"pt": "Constituição da Bolívia (art. 21 e 130)", "es": "Constitución Política del Estado (arts. 21 y 130)",
                     "en": "Bolivia's Constitution (arts. 21 and 130)"},
        official_note={"pt": "ABI e Bolivia TV", "es": "ABI y Bolivia TV", "en": "ABI and Bolivia TV"},
        **_es_common(_city="La Paz", _abbr="BOT", fragments={"CHAT_TERMS": '"golpe", "fraude", "masista", "dictadura"'}),
    ),
    "AR": Profile(
        id="AR", slug="ar", nombre={"pt": "Argentina", "es": "Argentina", "en": "Argentina"},
        tz="America/Argentina/Buenos_Aires",
        lang_name="Spanish as written in Argentina", adjective="Argentine", demonym_en="Argentine",
        seed_module="argentina", feeds_file="feeds_ar.json", accept_language="es-AR,es;q=0.9",
        prompt_terms=("casta, kuka, kirchnerista chorro, planero, gorila, facho, zurdo, golpe, golpista, dictadura,\n"
                      "  régimen de X, negacionista, motosierra, ajuste salvaje, usurpación, toma, terrorista"),
        attr_outlets_example='"según Clarín y Página/12"', primary_examples="INDEC, BCRA",
        title_speaker_example='"Milei dice que..."',
        title_outlets_example='"..., según medios" or "..., informan medios"',
        title_facts_example='"La Corte resuelve…", "El Gobierno anuncia…", "Diputados aprueba…"',
        faithful_outlets_example='"según Infobae y La Nación"', faithful_title_example='"según medios" / "informan medios"',
        translate=_es_translate("Câmara dos Deputados (Argentina)", "Chamber of Deputies (Argentina)"),
        territorial_a=frozenset({"CABA", "GBA"}), territorial_b=None,
        privacy_law={"pt": "Lei 25.326 de proteção de dados pessoais da Argentina",
                     "es": "Ley 25.326 de Protección de los Datos Personales",
                     "en": "Argentina's Personal Data Protection Law 25,326"},
        official_note={"pt": "Boletín Oficial e meios públicos (Radio Nacional, TV Pública)",
                       "es": "Boletín Oficial y medios públicos (Radio Nacional, TV Pública)",
                       "en": "Boletín Oficial and public broadcasters (Radio Nacional, TV Pública)"},
        **_es_common(_city="Buenos Aires", _abbr="ART", fragments={"CHAT_TERMS": '"casta", "kuka", "golpe", "dictadura"'}),
    ),
}

# English words the international section drops besides the Spanish and Portuguese ones.
_EN_STOP = """a about after against all also amid an and are as at be been before but by can could for from had has have
he her his how if in into is it its more new no not of off on or our out over said say says she than that the their
them they this to under up us was were what when where which who why will with would year years live latest update"""

_XW_SCOPE_PATH = ("|".join([_ES_SCOPE_PATH, "sport|sports|football|cricket|lifestyle|lifeandstyle|culture|music|film|books|"
                            "food|fashion|esporte|esportes|entretenimento|cultura|estilo|gastronomia"]))
_XW_SCOPE_TITLE = (r"horóscopo|receta|lotería|influencer|reality|telenovela|celebrity|recipe|premier league|champions league|"
                   r"world cup|copa mundial|fichaje|crossword|quiz")

_XW_MIXED = """The articles come from several countries, in Spanish, English or Portuguese; the outlet line gives each one's
language and, when known, whether the note is the outlet's own or an agency cable."""

INTERNATIONAL = "XW"  # not "XX": Cloudflare sends that code for visitors whose country it does not know

# Sections shared by every country. They have a profile, an edition and a queue of their own, but no entry in the
# country menu: the site shows them inside each country (D76).
SECTIONS: dict[str, Profile] = {
    INTERNATIONAL: Profile(
        id=INTERNATIONAL, slug="internacional", tz="America/Lima",
        nombre={"pt": "Internacional", "es": "Internacional", "en": "International"},
        lang_name="neutral Latin American Spanish", adjective="foreign", demonym_en="foreign",
        seed_module="internacional", feeds_file="feeds_xw.json", accept_language="es,en;q=0.8,pt;q=0.6",
        prompt_terms=("régimen, terrorista, genocidio, limpieza étnica, masacre, golpe, dictadura, invasión, ocupación,\n"
                      "  rebeldes, separatistas, ilegales, operación especial, eje del mal, títere"),
        attr_outlets_example='"según The Guardian y EFE"', primary_examples="ONU, Comisión Europea",
        title_speaker_example='"Zelenski dice que..."',
        title_outlets_example='"..., según medios" or "..., informan medios"',
        title_facts_example='"La Corte ordena…", "El Gobierno de X anuncia…", "El Parlamento aprueba…"',
        faithful_outlets_example='"según El País y EFE"', faithful_title_example='"según medios" / "informan medios"',
        translate=_es_translate("câmara baixa", "lower house"),
        privacy_law={}, official_note={}, con_eje=False, min_events=5, max_events=8,
        prompt_extra={
            "cluster": _XW_MIXED + """
- "secao": where the event belongs: politica, economia, justica, sociedade, meio-ambiente, saude, ciencia, educacao, or
  "seguridad" for war, attacks, armed forces and defence. Never "internacional": everything here is.
- The title names the country or place where it happened. Write it in Spanish whatever the language of the headlines.""",
            "extract": _XW_MIXED + """
- Write every claim in Spanish. Copy each "fragmento" in the ORIGINAL language of its article, never translated.
- Keep figures as the article writes them (1.2 billion stays "1,2 mil millones"); never convert units or currencies.
- Name the country when the texts do. Add a support for every article that states the claim, in any language.
- For an agency cable, attribute to the agency (EFE, Reuters), not to the outlet that republished it.""",
            "verify": _XW_MIXED + """
- A claim in Spanish and its fragment in another language match when they say the same thing: translation is not a change.
- For an agency cable, "según <agencia>" is a correct attribution.""",
            "draft": """- Say in which country it happened: readers are in Brazil, Peru, Bolivia and Argentina.
- The sources listed for a claim are its origins: attribute to them by the name given (an agency, not who republished it).
- When sources contradict each other, give both versions, each with its source.""",
        },
        **{**_es_common(_city="Lima", _abbr="Lima time", fragments={
            "COUNTRY": "readers in Brazil, Peru, Bolivia and Argentina (its international section)",
            "SRC_CHAMBER": "cámara baixa", "CHAT_TERMS": '"régimen", "terrorista", "genocidio", "invasión"'}),
           "stopwords": frozenset((_ES_STOP + " " + _PT_STOP + " " + _EN_STOP).split()),
           "scope_path_extra": _XW_SCOPE_PATH, "scope_title_extra": _XW_SCOPE_TITLE},
    ),
}
ALL = {**PROFILES, **SECTIONS}  # everything that has an edition

DEFAULT_COUNTRY = "BR"


@lru_cache(maxsize=None)
def profile(country_id: str | None) -> Profile:
    cid = (country_id or DEFAULT_COUNTRY).upper()
    if cid not in ALL:
        raise KeyError(f"País sem perfil: {country_id}. Perfis: {', '.join(ALL)}")
    return ALL[cid]


def by_slug(slug: str) -> Profile | None:
    for p in PROFILES.values():
        if p.slug == slug.lower():
            return p
    return None
