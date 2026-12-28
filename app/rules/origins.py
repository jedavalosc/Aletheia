"""Origin of a report, for the international section (D76).

An origin is whoever MADE the information: an outlet with its own reporting, or the agency that
signed the cable. One cable counts once, however many outlets publish it. What a feed does not say
stays unknown (None) and never counts as a second origin; state-controlled media never count either.

Deterministic and conservative: only the byline and an explicit agency mark in the summary are read.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .selection import Decision

PROPIO, AGENCIA = "propio", "agencia"

# name shown -> pattern. Short acronyms are case-sensitive on purpose ("AP", not "ap").
AGENCIES = {
    "EFE": r"\bEFE\b|\bEfe\b",
    "AFP": r"\bAFP\b|Agence France[- ]Presse",
    "Reuters": r"\bReuters\b|\bREUTERS\b",
    "AP": r"\bAP\b|Associated Press",
    "ANSA": r"\bANSA\b|\bAnsa\b",
    "Europa Press": r"Europa Press|EUROPA PRESS",
    "DPA": r"\bDPA\b|\bdpa\b",
    "Lusa": r"\bLusa\b|\bLUSA\b",
    "Bloomberg": r"\bBloomberg\b",
    "PTI": r"\bPTI\b|Press Trust of India",
    "PA Media": r"\bPA Media\b|Press Association",
    "Xinhua": r"\bXinhua\b", "TASS": r"\bTASS\b", "Sputnik": r"\bSputnik\b", "Prensa Latina": r"Prensa Latina",
    "Anadolu": r"\bAnadolu\b", "KCNA": r"\bKCNA\b", "Agência Brasil": r"Ag[êe]ncia Brasil",
}
STATE_AGENCIES = {"Xinhua", "TASS", "Sputnik", "Prensa Latina", "Anadolu", "KCNA", "Agência Brasil"}
_GENERIC = re.compile(r"\b(agenc(?:y|ies|ias?)|ag[êe]ncias?|wires?|staff|redacci[óo]n|reda[çc][ãa]o|guest contributor)\b", re.I)
_IN_SUMMARY = re.compile(r"\((EFE|AFP|Reuters|AP|ANSA|DPA|Europa Press|Xinhua|TASS)\)")


def _fold(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().casefold()


def note_origin(autor: str | None, resumen: str | None, outlet: str, signs: bool) -> tuple[str | None, str | None]:
    """-> (origin, agency): ('agencia', 'EFE'), ('propio', None) or (None, None) when the feed does not say.

    `signs`: the outlet's feed carries bylines, so a person's name means its own reporting. Without that
    flag only an agency can be recognised."""
    text = autor or ""
    found = [name for name, rx in AGENCIES.items() if re.search(rx, text)]
    if not found:
        found = sorted({mt.group(1) for mt in _IN_SUMMARY.finditer(resumen or "")})
    if len(found) == 1:
        return AGENCIA, found[0]
    if found or not signs or not text.strip():
        return None, None
    if _GENERIC.search(text) or _fold(text) == _fold(outlet):
        return None, None  # "Sam Jones and agencies", "Redacción", the outlet's own name: not a clear origin
    return PROPIO, None


def bylines(autor: str | None) -> set[str]:
    """People in a byline, comparable across outlets: 'Andrew Roth in Washington' == 'Andrew Roth'."""
    out = set()
    for part in re.split(r"[,/;]|\s+(?:and|y|e|&)\s+|\.\s", autor or ""):
        words = re.split(r"\s+(?:in|en|em|for)\s+", part.strip())[0].split()
        names = []
        for w in words:
            if not w[:1].isupper():
                break
            names.append(w)
        if len(names) >= 2:
            out.add(_fold(" ".join(names[:2])))
    return out


@dataclass(frozen=True)
class Source:
    """One article seen as evidence."""
    outlet_id: int
    outlet: str
    origen: str | None          # propio / agencia / None
    agencia: str | None
    autor: str | None = None
    oficial: bool = False       # state-controlled media or an official institution
    institucion: bool = False   # official institution speaking for itself (European Commission)
    region: str | None = None


def origin_key(src: Source, republished: dict[int, tuple[int, set[str]]] | None = None) -> str | None:
    """Who made the information, or None when it is unknown or state-controlled.

    `republished`: outlet id -> (outlet it translates, that outlet's bylines). elDiario.es publishes
    translations of The Guardian under the original byline: those are The Guardian's reporting."""
    if src.institucion:
        return f"institucion:{src.outlet_id}"
    if src.oficial:
        return None
    if src.origen == AGENCIA and src.agencia:
        return None if src.agencia in STATE_AGENCIES else f"agencia:{src.agencia}"
    if src.origen == PROPIO:
        other = (republished or {}).get(src.outlet_id)
        if other and bylines(src.autor) & other[1]:
            return f"medio:{other[0]}"
        return f"medio:{src.outlet_id}"
    return None


def decide_by_origin(supports: list[tuple[str | None, str]], fuente_primaria_verificada: bool = False) -> Decision:
    """Selection rule without political poles: supports = [(origin key, stance)].

    Plain fact: two independent origins affirm it and none contradicts it, or a verified primary source."""
    affirming = sorted({k for k, p in supports if p == "afirma" and k})
    if fuente_primaria_verificada:
        return Decision("llano", "fuente primaria verificable", affirming)
    if not any(p == "afirma" for _, p in supports):
        return Decision("excluido", "sin respaldo afirmativo", affirming)
    if any(p == "contradice" for _, p in supports):
        return Decision("atribuido", "las fuentes se contradicen", affirming)
    if len(affirming) >= 2:
        return Decision("llano", f"{len(affirming)} orígenes independientes", affirming)
    return Decision("atribuido", "un solo origen" if affirming else "origen desconocido o medio estatal", affirming)
