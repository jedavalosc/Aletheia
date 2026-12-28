"""Language helpers shared by the verifiers: attribution markers, quotes,
certainty formulas and figure extraction, for PT, ES and EN."""
from __future__ import annotations

import re

ATTRIBUTION = {
    "pt": [r"segundo", r"de acordo com", r"conforme", r"disse", r"disseram", r"afirmou", r"afirmaram",
           r"informou", r"informaram", r"relatou", r"relataram", r"registrou", r"estimou", r"declarou",
           r"declararam", r"argumentou", r"argumentam", r"sustentou", r"sustentam", r"reportou", r"reportaram",
           r"denunciou", r"acusou", r"admitiu", r"na avaliação de", r"contabilizou", r"indicou", r"apontou", r"calculou",
           # present tense, used in headlines and for ongoing statements
           r"diz", r"dizem", r"afirma", r"afirmam", r"informa", r"informam", r"declara", r"declaram", r"relata",
           r"relatam", r"registra", r"estima", r"estimam", r"aponta", r"apontam", r"indica", r"indicam", r"acusa",
           r"dizem veículos", r"segundo veículos", r"avalia", r"avaliou", r"avaliam", r"avaliaram",
           r"ouvido pelo", r"ouvida pelo", r"ouvidos pelo", r"ouvido pela", r"ouvida pela"],
    "es": [r"según", r"de acuerdo con", r"conforme a", r"dijo", r"dijeron", r"afirmó", r"afirmaron",
           r"informó", r"informaron", r"relató", r"registró", r"estimó", r"declaró", r"declararon",
           r"argumentó", r"sostuvo", r"sostienen", r"reportó", r"reportaron", r"denunció", r"acusó", r"admitió",
           r"contabilizó", r"indicó", r"señaló", r"calculó",
           r"dice", r"dicen", r"afirma", r"afirman", r"informa", r"informan", r"declara", r"estima", r"señala",
           r"indica", r"acusa", r"evalúa", r"evaluó", r"consultado por"],
    "en": [r"according to", r"said", r"says", r"stated", r"reported", r"estimated", r"declared",
           r"argued", r"argue", r"contended", r"maintain", r"recorded", r"denounced", r"accused", r"admitted",
           r"found", r"counted", r"calculated",
           r"reports", r"estimates", r"accuses", r"states", r"assessed", r"assesses",
           r"interviewed by"],
}

# Verbs that carry meaning: allowed only when they describe the act exactly.
CHARGED_ATTRIBUTIVE = {"pt": ["denunciou", "acusou", "admitiu"], "es": ["denunció", "acusó", "admitió"],
                       "en": ["denounced", "accused", "admitted"]}

CERTAINTY_FORMULAS = {
    "pt": [r"é evidente que", r"sem dúvida", r"tudo indica", r"está claro que", r"obviamente", r"certamente"],
    "es": [r"es evidente que", r"sin duda", r"todo indica", r"está claro que", r"obviamente", r"ciertamente"],
    "en": [r"it is evident that", r"without (?:a )?doubt", r"everything indicates", r"clearly", r"obviously", r"certainly"],
}

_QUOTE_RE = re.compile(r"[\"“”«»]([^\"“”«»]{1,400})[\"“”«»]")
# pt/es: 21.500 / 21 500 thousands, 3,5 decimal. en: 21,500 thousands, 3.5 decimal.
_NUM_RE = {
    "latin": re.compile(r"(?<![\w.,])(\d{1,3}(?:[.\s]\d{3})+|\d+)(?:,(\d+))?(?![\w])"),
    "en": re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![\w])"),
}


def has_attribution(text: str, lang: str) -> bool:
    low = text.lower()
    return any(re.search(r"(?<!\w)" + p + r"(?!\w)", low) for p in ATTRIBUTION.get(lang, []) + ATTRIBUTION["pt"])


def quoted_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _QUOTE_RE.finditer(text)]


def certainty_hits(text: str, lang: str) -> list[str]:
    low = text.lower()
    return [p for p in CERTAINTY_FORMULAS.get(lang, []) if re.search(r"(?<!\w)" + p + r"(?!\w)", low)]


def numbers_in(text: str, lang: str = "pt") -> set[float]:
    """Extract numeric values using the number conventions of the language."""
    out: set[float] = set()
    style = "en" if lang == "en" else "latin"
    for mt in _NUM_RE[style].finditer(text):
        whole, dec = mt.group(1), mt.group(2)
        digits = re.sub(r"[.,\s]", "", whole)
        try:
            out.add(float(digits + ("." + dec if dec else "")))
        except ValueError:
            continue
    return out


# Written-out numbers. "One" and "two" are left out: they are mostly articles or fixed expressions ("os dois lados").
_NUMBER_WORDS = {
    "pt": "três 3 quatro 4 cinco 5 seis 6 sete 7 oito 8 nove 9 dez 10 onze 11 doze 12 treze 13 catorze 14 quatorze 14 "
          "quinze 15 dezesseis 16 dezessete 17 dezoito 18 dezenove 19 vinte 20 trinta 30 quarenta 40 cinquenta 50 "
          "sessenta 60 setenta 70 oitenta 80 noventa 90 cem 100",
    "es": "tres 3 cuatro 4 cinco 5 seis 6 siete 7 ocho 8 nueve 9 diez 10 once 11 doce 12 trece 13 catorce 14 quince 15 "
          "dieciséis 16 diecisiete 17 dieciocho 18 diecinueve 19 veinte 20 treinta 30 cuarenta 40 cincuenta 50 "
          "sesenta 60 setenta 70 ochenta 80 noventa 90 cien 100",
    "en": "three 3 four 4 five 5 six 6 seven 7 eight 8 nine 9 ten 10 eleven 11 twelve 12 thirteen 13 fourteen 14 "
          "fifteen 15 sixteen 16 seventeen 17 eighteen 18 nineteen 19 twenty 20 thirty 30 forty 40 fifty 50 "
          "sixty 60 seventy 70 eighty 80 ninety 90",
}
_NUMBER_WORDS = {lang: dict(zip(w.split()[::2], map(float, w.split()[1::2]))) for lang, w in _NUMBER_WORDS.items()}
# A written number next to another one ("treinta y seis", "vinte mil", "forty-five") is part of a larger figure.
_COMPOUND = {"pt": r"(?:e|mil|milh\w+|bilh\w+)", "es": r"(?:y|mil|mill\w+|bill\w+)", "en": r"(?:hundred|thousand|million|billion)"}


def number_words_in(text: str, lang: str = "pt") -> set[float]:
    """Values of the simple written-out numbers in `text` ("ocho años" -> 8). Compound figures are ignored."""
    lang = lang if lang in _NUMBER_WORDS else "pt"
    words, low, out = _NUMBER_WORDS[lang], text.lower(), set()
    any_word = "|".join(words)
    for mt in re.finditer(r"(?<![\w-])(" + any_word + r")(?![\w-])", low):
        before, after = low[:mt.start()], low[mt.end():]
        joined = r"(?:y|e)\s+(?:" + any_word + r"|un\w*|uma?|dos|dois|duas)(?!\w)"
        if re.match(r"\s+(?:" + joined + "|" + _COMPOUND[lang].replace("y|", "").replace("e|", "") + r"(?!\w))", after):
            continue
        if re.search(r"(?:" + any_word + r")\s+(?:y|e)\s+$", before) and words[mt.group(1)] < 10:
            continue
        out.add(words[mt.group(1)])
    return out


def allowed_numbers(text: str, lang: str = "pt") -> set[float]:
    """Numbers a translation or paraphrase of `text` may contain: the parsed values, plus digit runs
    glued to units or ordinals (6h, 1º, 3ª) and the 12-hour form of 24-hour times (22h -> 10 p.m.)."""
    out = set(numbers_in(text, lang))
    for mt in re.finditer(r"\d+", text):
        out.add(float(mt.group(0)))
    for mt in re.finditer(r"(?<!\d)(\d{1,2})\s?h", text):
        h = int(mt.group(1))
        if 13 <= h <= 23:
            out.add(float(h - 12))
    return out


# Attributive verbs the style guide rules out (they suggest falsehood, secrecy or aggression). Outside quotes only.
DISCOURAGED_VERBS = {
    "pt": ["alegou", "alegaram", "alega", "alegam", "revelou", "revelaram", "disparou", "rebateu", "rebateram",
           "atacou", "atacaram", "detonou", "confessou", "confessaram"],
    "es": ["alegó", "alegaron", "reveló", "revelaron", "disparó", "arremetió", "fustigó", "atacó", "confesó"],
    "en": ["claimed", "claims", "slammed", "blasted", "lashed out", "revealed", "confessed"],
}


def discouraged_verbs(text: str, lang: str) -> list[str]:
    spans = quoted_spans(text)
    low = text.lower()
    hits = []
    for v in DISCOURAGED_VERBS.get(lang, []):
        for mt in re.finditer(r"(?<!\w)" + re.escape(v) + r"(?!\w)", low):
            if not any(a <= mt.start() < b for a, b in spans):
                hits.append(v)
                break
    return hits
