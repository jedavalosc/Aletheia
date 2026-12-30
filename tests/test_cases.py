"""Pages of the cases (D83)."""
import pytest

from app.countries import profile
from app.site import build, cases

TEXT = """---
titulo: {titulo}
resumen: Un resumen <con signos>.
alt: Una caricatura.
---
Primer párrafo con [un enlace](https://ex.com/a).

*Derecho administrativo*

## ¿Quién debe probarlo?

Texto. <script>alert(1)</script>

## Referencias

| Referencia | Tipo |
| --- | --- |
| Libro | Norma |
"""


def add(root, slug, pais="PE", langs=("es",), **meta):
    d = root / slug
    d.mkdir(parents=True)
    fields = {"pais": pais, "estado": "publicado", "publicado_el": "2026-12-30", "aprobado_por": "Editora", **meta}
    (d / "caso.yaml").write_text("".join(f"{k}: {v}\n" for k, v in fields.items() if v), encoding="utf-8")
    (d / "caricatura.jpg").write_bytes(b"jpg")
    for lang in langs:
        (d / f"{lang}.md").write_text(TEXT.format(titulo=f"Título {slug} {lang}"), encoding="utf-8")


def pages(tmp_path, root):
    loaded = cases.load_cases(root, strict=True)
    profiles = [profile(c) for c in ("BR", "PE")]
    base = {"base_url": "https://ex.com", "retention": 30, "umami_id": "", "intl_tab": False, "sub": "", "canon": {},
            "chat_country": None, "casos": loaded, "page_langs": None}
    nav = [{"id": p.id, "root": f"/{p.slug}", "names": {x: p.name(x) for x in build.LANGS}, "source_lang": p.source_lang}
           for p in profiles]
    out = tmp_path / "site"
    out.mkdir()
    cases.build_cases(build._env(), out, loaded, profiles, lambda p, lang: {
        **build.country_common(p, base, nav, lang), "contestar": p.id == "PE"})
    return out


def test_the_cases_in_the_repository_are_valid():
    cases.load_cases(strict=True)


def test_only_approved_cases_are_loaded(tmp_path):
    add(tmp_path, "borrador", estado="borrador")
    add(tmp_path, "bueno")
    assert [c.slug for c in cases.load_cases(tmp_path, strict=True)] == ["bueno"]


def test_a_broken_case_is_left_out_without_stopping_the_site(tmp_path):
    add(tmp_path, "sin-firma", aprobado_por=None)
    add(tmp_path, "bueno")
    assert [c.slug for c in cases.load_cases(tmp_path)] == ["bueno"]
    with pytest.raises(cases.CaseError, match="aprobado_por"):
        cases.load_cases(tmp_path, strict=True)


def test_field_anchor_table_and_no_html():
    html, toc = cases.render_body(TEXT.split("---\n", 2)[2])
    assert '<p class="campo">Derecho administrativo</p>\n<h2 id="s1">¿Quién debe probarlo?</h2>' in html
    assert [h["id"] for h in toc] == ["s1", "s2"]
    assert '<table class="idx">' in html and 'rel="noopener"' in html and "<script>" not in html


def test_pages_by_country_and_language(tmp_path):
    root = tmp_path / "casos"
    add(root, "luz")
    add(root, "mundo", pais="XW", langs=("es", "pt"))
    out = pages(tmp_path, root)
    # The national case stays in its country; the international one is in both.
    assert not (out / "br/pt/casos/luz.html").exists()
    assert (out / "br/pt/casos/mundo.html").exists() and (out / "pe/es/casos/mundo.html").exists()
    # No page in a language the case does not have: the list links to the one that exists and says so.
    assert not (out / "pe/en/casos/luz.html").exists()
    index = (out / "pe/en/casos/index.html").read_text()
    assert 'href="/pe/es/casos/luz.html"' in index and "In español" in index
    luz = (out / "pe/es/casos/luz.html").read_text()
    assert 'hreflang="en"' not in luz and "&lt;con signos&gt;" in luz and "Aprobado por Editora" in luz
    assert "contestar.html?ref=casos/luz" in luz
    assert 'rel="canonical" href="https://ex.com/pe/es/casos/luz.html"' in luz
    # One address per language for the shared page.
    assert 'rel="canonical" href="https://ex.com/pe/es/casos/mundo.html"' in (out / "br/es/casos/mundo.html").read_text()
    assert (out / "casos-img/luz.jpg").exists()


def test_without_cases_nothing_changes(tmp_path):
    root = tmp_path / "casos"
    root.mkdir()
    out = pages(tmp_path, root)
    assert not list(out.iterdir())


def test_cover_and_tab(demo_db, tmp_path, monkeypatch):
    from app import db
    from tests.test_unclassified_poles import _empty_poles
    add(tmp_path / "casos", "luz", pais="BR", langs=("pt",))
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "casos")
    with db.session() as s:
        _empty_poles(s)  # publishes the demo edition inside this transaction
        out = build.build_site(s, tmp_path / "out")
        s.rollback()
    cover = (out / "br/pt/index.html").read_text()
    assert 'href="/br/pt/casos/index.html"' in cover and "Título luz pt" in cover
    assert 'href="/br/pt/casos/luz.html"' in (out / "br/en/index.html").read_text()
