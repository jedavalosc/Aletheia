"""Portuguese stays in Brazil unless the reader asks for it (D84)."""
import re

import pytest

from app.agents import positions
from app.site.build import method_label, nav_lang


@pytest.mark.parametrize("lang,target,expected", [
    ("pt", "es", "es"), ("pt", "pt", "pt"), ("es", "pt", "es"), ("es", "es", "es"), ("en", "es", "en"), ("en", "pt", "en")])
def test_country_menu_language(lang, target, expected):
    assert nav_lang(lang, target) == expected


def test_method_is_shown_in_the_readers_language():
    stored = positions.TERRITORIAL_METHOD
    assert method_label(stored, "pt") == stored
    assert method_label(stored, "es").startswith("Región de la sede")
    assert method_label(stored, "en").startswith("Head-office region")
    two = "Dois modelos (kimi-k3, gpt-6.1-terra), correlação por veículo 0.85; desvio no mesmo evento; IC 95% bootstrap"
    assert method_label(two, "pt") == two
    assert method_label(two, "es").startswith("Dos modelos (kimi-k3, gpt-6.1-terra), correlación por medio 0.85;")
    assert method_label("otro método", "es") == "otro método"


def test_links_from_brazil_open_other_countries_in_spanish(demo_db, monkeypatch):
    from app.db import session
    from app.site.build import build_site
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE,BO,AR")
    with session() as s:
        site = build_site(s, demo_db["site"])

    def menu(page):
        nav = re.search(r'<nav class="paises.*?</nav>', (site / page).read_text(), re.S)[0]
        return re.findall(r'href="(/\w\w/\w\w/)', nav)

    assert menu("br/pt/index.html") == ["/br/pt/", "/pe/es/", "/bo/es/", "/ar/es/"]
    assert menu("br/pt/casos/index.html") == ["/br/pt/", "/pe/es/", "/bo/es/", "/ar/es/"]
    assert menu("pe/es/index.html") == ["/br/es/", "/pe/es/", "/bo/es/", "/ar/es/"]
    assert menu("pe/en/index.html") == ["/br/en/", "/pe/en/", "/bo/en/", "/ar/en/"]
    chooser = (site / "index.html").read_text()
    assert chooser.index("Cada oración") < chooser.index("Cada oração")
