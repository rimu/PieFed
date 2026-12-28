"""home page indexes

Revision ID: 95d9bb923159
Revises: 4bff1c89257d
Create Date: 2026-12-28 15:25:44.631185

Indexes for get_deduped_post_ids()
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '95d9bb923159'
down_revision = '4bff1c89257d'
branch_labels = None
depends_on = None

TIGHT_WHERE = 'private = false AND deleted = false AND status > 0 AND instance_sticky = false'
BROAD_WHERE = 'deleted = false AND status > 0 AND instance_sticky = false'


def upgrade():
    # CONCURRENTLY cannot run inside a transaction; use an autocommit block.
    with op.get_context().autocommit_block():
        # Drop old-definition feed indexes (same names, looser predicates).
        for name in ('ix_post_feed_new', 'ix_post_feed_hot', 'ix_post_feed_scaled',
                     'ix_post_feed_top', 'ix_post_feed_active', 'ix_post_feed_community'):
            try:
                op.drop_index(name, table_name='post', postgresql_concurrently=True)
            except:
                pass

        # Tight partial indexes for anonymous/local/all feeds.
        op.create_index('ix_post_feed_new', 'post', [sa.text('posted_at DESC')],
                        postgresql_where=sa.text(TIGHT_WHERE), postgresql_concurrently=True)
        op.create_index('ix_post_feed_hot', 'post', [sa.text('ranking DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text(TIGHT_WHERE), postgresql_concurrently=True)
        op.create_index('ix_post_feed_scaled', 'post', [sa.text('ranking_scaled DESC'), sa.text('ranking DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text(TIGHT_WHERE), postgresql_concurrently=True)
        op.create_index('ix_post_feed_top', 'post', [sa.text('posted_at DESC'), sa.text('score DESC')],
                        postgresql_where=sa.text(TIGHT_WHERE), postgresql_concurrently=True)
        op.create_index('ix_post_feed_active', 'post', [sa.text('last_active DESC')],
                        postgresql_where=sa.text(TIGHT_WHERE + ' AND last_active IS NOT NULL'),
                        postgresql_concurrently=True)
        op.create_index('ix_post_feed_community', 'post', ['community_id', sa.text('sticky DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text(TIGHT_WHERE), postgresql_concurrently=True)

        # Subscribed feed (include_following=True skips the post.private filter).
        op.create_index('ix_post_feed_community_subscribed', 'post', ['community_id', sa.text('posted_at DESC')],
                        postgresql_where=sa.text(BROAD_WHERE), postgresql_concurrently=True)
        op.create_index('ix_post_feed_community_subscribed_hot', 'post', ['community_id', sa.text('ranking DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text(BROAD_WHERE), postgresql_concurrently=True)


def downgrade():
    with op.get_context().autocommit_block():
        for name in ('ix_post_feed_new', 'ix_post_feed_hot', 'ix_post_feed_scaled',
                     'ix_post_feed_top', 'ix_post_feed_active', 'ix_post_feed_community',
                     'ix_post_feed_community_subscribed', 'ix_post_feed_community_subscribed_hot'):
            op.drop_index(name, table_name='post', postgresql_concurrently=True)

        op.create_index('ix_post_feed_new', 'post', [sa.text('instance_sticky DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text('deleted = false AND status > 0'), postgresql_concurrently=True)
        op.create_index('ix_post_feed_hot', 'post', [sa.text('instance_sticky DESC'), sa.text('ranking DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text('deleted = false AND status > 0'), postgresql_concurrently=True)
        op.create_index('ix_post_feed_scaled', 'post', [sa.text('instance_sticky DESC'), sa.text('ranking_scaled DESC'), sa.text('ranking DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text('deleted = false AND status > 0'), postgresql_concurrently=True)
        op.create_index('ix_post_feed_top', 'post', [sa.text('posted_at DESC'), sa.text('score DESC')],
                        postgresql_where=sa.text('deleted = false AND status > 0'), postgresql_concurrently=True)
        op.create_index('ix_post_feed_active', 'post', [sa.text('last_active DESC')],
                        postgresql_where=sa.text('deleted = false AND status > 0 AND last_active IS NOT NULL'),
                        postgresql_concurrently=True)
        op.create_index('ix_post_feed_community', 'post', ['community_id', sa.text('sticky DESC'), sa.text('posted_at DESC')],
                        postgresql_where=sa.text('deleted = false AND status > 0'), postgresql_concurrently=True)
