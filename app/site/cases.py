"""Pages of the cases (D83): in-depth pieces, separate from the weekly editions.

/pe/es/casos/index.html and /pe/es/casos/<slug>.html. A case is a folder in app/casos/ with one Markdown file per
language and its cartoon; docs/casos.md gives the format. Only approved cases reach the site. This repository is
public, so a draft must not be committed either. A case of the international section (XW) appears in every country."""
from __future__ import annotations

import datetime as dt
import logging
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from jinja2 import Environment
from markdown_it import MarkdownIt
from markupsafe import Markup

from ..config import LANGS
from ..countries import ALL, INTERNATIONAL, Profile, profile
from ..i18n import fmt_date, t

log = logging.getLogger("aletheia")
CASES_DIR = Path(__file__).resolve().parent.parent / "casos"
SUB = "casos/"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REQUIRED = ("titulo", "resumen", "alt")
LANG_NAMES = {"pt": "português", "es": "español", "en": "English"}
# The section where Aletheia gives its own judgement: the conversation never shows it as a fact.
OPINION = re.compile(r"mirada de aletheia|olhar d[ae] aletheia|aletheia.s view", re.I)
_md = MarkdownIt("commonmark", {"html": False}).enable("table")


@dataclass(frozen=True)
class Passage:
    """A paragraph, list item or table row, with the anchor its page gives it. What the conversation can cite."""
    id: str
    tipo: str            # texto / fila / referencia
    seccion: str         # title of its section; empty before the first one
    campo: str
    texto: str
    fuentes: tuple = ()  # addresses it links to
    mirada: bool = field(default=False)


class CaseError(ValueError):
    """An approved case that cannot be published as it is."""


@dataclass(frozen=True)
class Case:
    slug: str
    country_id: str
    published: dt.date
    updated: dt.date | None
    approved_by: str
    image: Path
    texts: dict          # {lang: {"titulo", "resumen", "alt", "pie", "html", "toc", "pasajes"}}

    def lang_for(self, lang: str, source_lang: str) -> str:
        """The language the reader gets: the one asked for, the country's, or whichever exists."""
        return next(x for x in (lang, source_lang, *LANGS) if x in self.texts)


def _plain(inline) -> tuple[str, tuple]:
    text = "".join(" " if c.type in ("softbreak", "hardbreak") else c.content for c in inline.children or [])
    return text.strip(), tuple(c.attrGet("href") for c in inline.children or [] if c.type == "link_open")


def _parse(text: str) -> tuple[list, list[Passage]]:
    """The Markdown tokens, with an anchor (p1, p2...) on every passage, and the passages themselves."""
    tokens, out, section, campo, header, cells = _md.parse(text), [], "", "", [], None
    in_head = False

    def add(token, tipo: str, body: str, links: tuple) -> None:
        if body:
            token.attrSet("id", f"p{len(out) + 1}")
            out.append(Passage(f"p{len(out) + 1}", tipo, section, campo, body, links, bool(OPINION.search(section))))

    pending = ""
    for i, tk in enumerate(tokens):
        if tk.type == "heading_open" and tk.tag == "h2":
            section, campo, pending = _plain(tokens[i + 1])[0], pending, ""
        elif tk.type in ("thead_open", "thead_close"):
            in_head = tk.type == "thead_open"
        elif tk.type == "tr_open":
            row, cells = tk, []
        elif tk.type == "inline" and cells is not None:
            cells.append(_plain(tk))
        elif tk.type == "tr_close":
            if in_head:
                header = [c[0] for c in cells]
            else:
                body = ". ".join(f"{h}: {c[0]}" for h, c in zip(header, cells) if c[0])
                links = tuple(u for c in cells for u in c[1])
                add(row, "referencia" if links else "fila", body, links)
            cells = None
        elif tk.type == "paragraph_open":
            body, links = _plain(tokens[i + 1])
            after = tokens[i + 3] if i + 3 < len(tokens) else None
            if (after is not None and after.type == "heading_open" and after.tag == "h2"
                    and re.fullmatch(r"\*[^*]+\*|_[^_]+_", tokens[i + 1].content.strip())):
                pending = body  # the field of the next section, not a passage
                continue
            # In a list without blank lines the paragraph is not rendered: the item carries the anchor.
            add(tokens[i - 1] if tk.hidden else tk, "texto", body, links)
    return tokens, out


def passages(text: str) -> list[Passage]:
    return _parse(text)[1]


def render_body(text: str) -> tuple[Markup, list[dict]]:
    """Markdown to HTML, with an anchor on each section title and the field ("Derecho administrativo") above it."""
    toc: list[dict] = []

    def heading(mo: re.Match) -> str:
        anchor = f"s{len(toc) + 1}"
        toc.append({"id": anchor, "text": Markup(mo[2])})
        field = f'<p class="campo">{mo[1]}</p>\n' if mo[1] else ""
        return f'{field}<h2 id="{anchor}">{mo[2]}</h2>'

    html = re.sub(r"(?:<p><em>([^<]+)</em></p>\n)?<h2>(.*?)</h2>", heading,
                  _md.renderer.render(_parse(text)[0], _md.options, {}))
    html = html.replace("<table>", '<div class="tabla" tabindex="0"><table class="idx">').replace("</table>", "</table></div>")
    html = re.sub(r'<a href="(https?://)', r'<a rel="noopener" href="\1', html)
    return Markup(html), toc


def _split(path: Path) -> tuple[dict, str]:
    parts = path.read_text(encoding="utf-8").split("---\n", 2)
    if len(parts) != 3 or parts[0].strip():
        raise CaseError(f"{path}: falta la cabecera entre líneas ---")
    return yaml.safe_load(parts[1]) or {}, parts[2]


def load_case(folder: Path) -> Case | None:
    """The case in the folder, or None while nobody has approved it."""
    meta = yaml.safe_load((folder / "caso.yaml").read_text(encoding="utf-8")) or {}
    if meta.get("estado") != "publicado":
        return None
    name = folder.name
    if not SLUG.fullmatch(name) or name == "index":
        raise CaseError(f"{name}: la carpeta da la dirección de la página; solo minúsculas, números y guiones")
    if not str(meta.get("aprobado_por") or "").strip():
        raise CaseError(f"{name}: falta aprobado_por")
    if meta.get("pais") not in ALL:
        raise CaseError(f"{name}: país desconocido: {meta.get('pais')}")
    if not isinstance(meta.get("publicado_el"), dt.date):
        raise CaseError(f"{name}: publicado_el debe ser una fecha AAAA-MM-DD")
    image = folder / "caricatura.jpg"
    if not image.exists():
        raise CaseError(f"{name}: falta caricatura.jpg")
    texts = {}
    for lang in LANGS:
        path = folder / f"{lang}.md"
        if not path.exists():
            continue
        head, body = _split(path)
        missing = [k for k in REQUIRED if not str(head.get(k) or "").strip()]
        if missing:
            raise CaseError(f"{name}/{lang}.md: falta {', '.join(missing)}")
        html, toc = render_body(body)
        texts[lang] = {"titulo": head["titulo"], "resumen": head["resumen"], "alt": head["alt"],
                       "pie": head.get("pie") or "", "html": html, "toc": toc, "pasajes": passages(body)}
    if not texts:
        raise CaseError(f"{name}: no hay ningún texto (es.md, pt.md o en.md)")
    return Case(name, meta["pais"], meta["publicado_el"], meta.get("actualizado_el"),
                str(meta["aprobado_por"]).strip(), image, texts)


def load_cases(root: Path | None = None, strict: bool = False) -> list[Case]:
    """Approved cases, newest first. A case with an error is left out and logged, so it never takes the site down;
    the tests load the repository's cases with strict=True."""
    found = []
    for f in sorted((root or CASES_DIR).glob("*/caso.yaml")):
        try:
            found.append(load_case(f.parent))
        except (CaseError, yaml.YAMLError, OSError, UnicodeError):
            if strict:
                raise
            log.exception("case left out of the site: %s", f.parent.name)
    return sorted((c for c in found if c), key=lambda c: (c.published, c.slug), reverse=True)


def suggestions(tx: dict, n: int = 3) -> list[str]:
    """Questions to start the conversation with: the titles of the first sections, which are questions."""
    return [str(h["text"].unescape()) for h in tx["toc"] if h["text"].endswith("?")][:n]


def cases_of(cases: list[Case], country_id: str) -> list[Case]:
    return [c for c in cases if c.country_id in (country_id, INTERNATIONAL)]


def card(case: Case, p: Profile, lang: str) -> dict:
    """What the lists show: title, summary and cartoon, in the reader's language when it exists."""
    shown = case.lang_for(lang, p.source_lang)
    tx = case.texts[shown]
    return {"url": f"/{p.slug}/{shown}/{SUB}{case.slug}.html", "lang": shown,
            "note": "" if shown == lang else t("only_in", lang, l=LANG_NAMES[shown]),
            "titulo": tx["titulo"], "resumen": tx["resumen"], "img": f"/casos-img/{case.slug}.jpg",
            "where": t("intl", lang) if case.country_id == INTERNATIONAL else profile(case.country_id).name(lang),
            "fecha": fmt_date(case.published, lang)}


def build_cases(env: Environment, tmp: Path, cases: list[Case], profiles: list[Profile], common_for) -> None:
    """common_for(profile, lang) gives the variables every page of a country shares."""
    from .build import _write
    if not cases:
        return
    (tmp / "casos-img").mkdir()
    for case in cases:
        shutil.copyfile(case.image, tmp / "casos-img" / f"{case.slug}.jpg")
    for p in profiles:
        mine = cases_of(cases, p.id)
        if not mine:
            continue
        for lang in LANGS:
            _write(tmp / p.slug / lang / "casos" / "index.html", env.get_template("case_index.html").render(
                **common_for(p, lang), path=SUB + "index.html", cards=[card(c, p, lang) for c in mine]))
        for case in mine:
            canon = {}
            if case.country_id == INTERNATIONAL:
                # The same page in every country: search engines get one address per language.
                canon = {x: f"/{next((q for q in profiles if q.source_lang == x), profiles[0]).slug}" for x in LANGS}
            for lang, tx in case.texts.items():
                ctx = {**common_for(p, lang), "canon": canon, "page_langs": [x for x in LANGS if x in case.texts]}
                _write(tmp / p.slug / lang / "casos" / f"{case.slug}.html", env.get_template("case.html").render(
                    **ctx, path=f"{SUB}{case.slug}.html", case=case, tx=tx, caso_chat=case.slug, sugeridas=suggestions(tx), card=card(case, p, lang),
                    actualizado=fmt_date(case.updated, lang) if case.updated else None))
