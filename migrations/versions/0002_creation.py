"""Private media, card and immutable work revisions."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = depends_on = None


def col_id():
    return sa.Column('id', sa.Uuid(), primary_key=True)


def owner():
    return sa.Column('owner_id', sa.Uuid(), sa.ForeignKey('creator.users.id'), nullable=False, index=True)


def created():
    return sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade():
    op.create_table('assets', col_id(), owner(), sa.Column('name', sa.String(240), nullable=False),
        sa.Column('mime', sa.String(80), nullable=False), sa.Column('size', sa.BigInteger(), nullable=False),
        sa.Column('sha256', sa.String(64), nullable=False), sa.Column('storage_key', sa.String(200), nullable=False),
        sa.Column('source', sa.String(60), nullable=False), sa.Column('info', sa.JSON(), nullable=False),
        created(), schema='creator')
    op.create_table('product_cards', col_id(), owner(), sa.Column('revision', sa.Integer(), nullable=False),
                    created(), schema='creator')
    op.create_table('card_revisions', col_id(),
        sa.Column('card_id', sa.Uuid(), sa.ForeignKey('creator.product_cards.id'), nullable=False, index=True),
        sa.Column('revision', sa.Integer(), nullable=False), sa.Column('data', sa.JSON(), nullable=False), created(),
        sa.UniqueConstraint('card_id', 'revision'), schema='creator')
    op.create_table('works', col_id(), owner(), sa.Column('title', sa.String(200), nullable=False),
        sa.Column('kind', sa.String(40), nullable=False), sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('current_revision_id', sa.Uuid()), created(), schema='creator')
    op.create_table('work_revisions', col_id(),
        sa.Column('work_id', sa.Uuid(), sa.ForeignKey('creator.works.id'), nullable=False, index=True),
        sa.Column('revision', sa.Integer(), nullable=False), sa.Column('parent_id', sa.Uuid()),
        sa.Column('candidate', sa.Boolean(), nullable=False), sa.Column('data', sa.JSON(), nullable=False),
        sa.Column('snapshot', sa.JSON(), nullable=False), sa.Column('content_hash', sa.String(64), nullable=False),
        created(), sa.UniqueConstraint('work_id', 'revision'), schema='creator')


def downgrade():
    for name in ('work_revisions', 'works', 'card_revisions', 'product_cards', 'assets'):
        op.drop_table(name, schema='creator')
