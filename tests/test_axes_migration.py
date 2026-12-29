"""Migration 0009 (D81) turns the axes already in production into the ones app/seed gives a new database."""
import os
import subprocess

from sqlalchemy import create_engine, text

from conftest import ROOT

DUMP = """SELECT c.country_id, c.slug, c.nombre, c.tipo, c.activo, c.orden, c.descripcion, p.slug, p.etiqueta, p.orden,
 (SELECT string_agg(idioma || ':' || texto, '|' ORDER BY idioma) FROM translation WHERE source_tipo='pole' AND source_id=p.id),
 (SELECT string_agg(idioma || ':' || texto, '|' ORDER BY idioma) FROM translation WHERE source_tipo='cleavage' AND source_id=c.id),
 (SELECT asignacion_polo_color ->> p.slug FROM palette WHERE cleavage_id=c.id)
 FROM cleavage c JOIN pole p ON p.cleavage_id=c.id WHERE c.vigente_hasta IS NULL ORDER BY 1,2,8"""


def test_migration_matches_the_seed(db_url):
    url = db_url.rsplit("/", 1)[0] + "/aletheia_axes_migration"
    admin = create_engine(db_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text("DROP DATABASE IF EXISTS aletheia_axes_migration"))
        c.execute(text("CREATE DATABASE aletheia_axes_migration"))
    eng = create_engine(url)
    env = {**os.environ, "DATABASE_URL": url}
    alembic = lambda *a: subprocess.run(["alembic", *a], cwd=ROOT, env=env, check=True, capture_output=True)
    try:
        alembic("upgrade", "head")
        code = ("from app.db import session\nfrom app.seed.country import seed_country\n"
                "with session() as s:\n    [seed_country(s, c) for c in ('BR', 'PE', 'BO', 'AR')]")
        subprocess.run(["python", "-c", code], cwd=ROOT, env=env, check=True, capture_output=True)
        with eng.begin() as c:
            seeded = c.execute(text(DUMP)).all()
            # Rebuild what production had: the MAS axis as principal, the rest undone by the downgrade.
            c.execute(text("INSERT INTO cleavage (country_id, slug, nombre, descripcion, tipo, activo, es_hipotesis, "
                           "peso_relevancia, orden, vigente_desde) VALUES ('BO', 'masismo-antimasismo', 'M', '', 'principal', "
                           "false, true, 1, 9, '2026-12-14')"))
        eng.dispose()
        alembic("downgrade", "0008")
        with eng.connect() as c:
            old = c.execute(text("SELECT slug FROM cleavage WHERE country_id='BO' AND tipo='principal' AND activo")).scalars().all()
            assert old == ["masismo-antimasismo"]
        eng.dispose()
        alembic("upgrade", "head")
        with eng.connect() as c:
            assert c.execute(text(DUMP)).all() == seeded
            one = c.execute(text("SELECT country_id, count(*) FROM cleavage WHERE tipo='principal' AND activo GROUP BY 1")).all()
            assert sorted(one) == [("AR", 1), ("BO", 1), ("BR", 1), ("PE", 1)]
    finally:
        eng.dispose()
        with admin.connect() as c:
            c.execute(text("DROP DATABASE IF EXISTS aletheia_axes_migration WITH (FORCE)"))
