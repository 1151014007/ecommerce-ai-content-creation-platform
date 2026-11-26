"""Revision confirmation and verified private exports. Frozen DDL."""
from alembic import op
revision = '0005'
down_revision = '0004'
branch_labels = depends_on = None

def upgrade():
    op.execute('\nCREATE TABLE creator.confirmations (\n\trevision_id UUID NOT NULL, \n\tcontent_hash VARCHAR(64) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (revision_id), \n\tFOREIGN KEY(revision_id) REFERENCES creator.work_revisions (id)\n)\n\n')
    op.execute('\nCREATE TABLE creator.exports (\n\tid UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\trevision_id UUID NOT NULL, \n\tidempotency_key VARCHAR(120) NOT NULL, \n\tselection JSON NOT NULL, \n\tstorage_key VARCHAR(200) NOT NULL, \n\tsha256 VARCHAR(64) NOT NULL, \n\tmanifest JSON NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (owner_id, idempotency_key), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id), \n\tFOREIGN KEY(revision_id) REFERENCES creator.work_revisions (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_exports_revision_id ON creator.exports (revision_id)')
    op.execute('CREATE INDEX ix_creator_exports_owner_id ON creator.exports (owner_id)')

def downgrade():
    op.drop_table('exports', schema='creator')
    op.drop_table('confirmations', schema='creator')
