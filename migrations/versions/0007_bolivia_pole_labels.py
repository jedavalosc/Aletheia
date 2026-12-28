"""Bolivia: pole labels without "masista", a loaded term in the country's own list (D75)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28 17:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (pole slug, language or None for the pole itself, old text, new text). English did not use the term.
LABELS = [
    ('campo-masista', None, 'Campo masista (evista y arcista)', 'Campo del MAS (seguidores de Morales y de Arce)'),
    ('campo-masista', 'pt', 'Campo masista (evista e arcista)', 'Campo do MAS (seguidores de Morales e de Arce)'),
    ('campo-antimasista', None, 'Campo antimasista', 'Campo opositor al MAS'),
    ('campo-antimasista', 'pt', 'Campo antimasista', 'Campo opositor ao MAS'),
]
POLES = "SELECT p.id FROM pole p JOIN cleavage c ON c.id = p.cleavage_id WHERE c.country_id = 'BO' AND p.slug = :slug"


def _apply(pairs) -> None:
    conn = op.get_bind()
    for slug, lang, old, new in pairs:
        if lang is None:
            conn.execute(sa.text(f"UPDATE pole SET etiqueta = :new WHERE etiqueta = :old AND id IN ({POLES})"),
                         {'new': new, 'old': old, 'slug': slug})
        else:
            conn.execute(sa.text("UPDATE translation SET texto = :new WHERE source_tipo = 'pole' AND campo = 'etiqueta' "
                                 f"AND idioma = :lang AND texto = :old AND source_id IN ({POLES})"),
                         {'new': new, 'old': old, 'slug': slug, 'lang': lang})


def upgrade() -> None:
    _apply(LABELS)


def downgrade() -> None:
    _apply([(slug, lang, new, old) for slug, lang, old, new in LABELS])
