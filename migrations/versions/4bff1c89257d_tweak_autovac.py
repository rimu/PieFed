"""tweak autovac

Revision ID: 4bff1c89257d
Revises: ca0dc7f53e0b
Create Date: 2026-12-26 18:16:25.117496

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

# revision identifiers, used by Alembic.
revision = '4bff1c89257d'
down_revision = 'ca0dc7f53e0b'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    conn.execute(text("""ALTER TABLE post_reply SET (
                              autovacuum_vacuum_scale_factor = 0.02,
                              autovacuum_vacuum_insert_scale_factor = 0.02,
                              autovacuum_analyze_scale_factor = 0.01
                            );"""))
    conn.execute(text("""ALTER TABLE post SET (
                          autovacuum_vacuum_scale_factor = 0.02,
                          autovacuum_vacuum_insert_scale_factor = 0.02,
                          autovacuum_analyze_scale_factor = 0.01
                        );"""))


def downgrade():
    pass
