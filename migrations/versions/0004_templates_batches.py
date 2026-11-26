"""Private recipes and bounded batches. Frozen DDL."""
from alembic import op
revision = '0004'
down_revision = '0003'
branch_labels = depends_on = None

def upgrade():
    op.execute('\nCREATE TABLE creator.templates (\n\tid UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tkind VARCHAR(30) NOT NULL, \n\trevision INTEGER NOT NULL, \n\tdocument JSON NOT NULL, \n\tbrand_recipe JSON NOT NULL, \n\tsource_card JSON NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_templates_owner_id ON creator.templates (owner_id)')
    op.execute('\nCREATE TABLE creator.batch_quotes (\n\tid UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\tcommand_hash VARCHAR(64) NOT NULL, \n\tdata JSON NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tconsumed_batch_id UUID, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_batch_quotes_owner_id ON creator.batch_quotes (owner_id)')
    op.execute('\nCREATE TABLE creator.batches (\n\tid UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\twork_id UUID NOT NULL, \n\tcommand_hash VARCHAR(64) NOT NULL, \n\tidempotency_key VARCHAR(120) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (owner_id, idempotency_key), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id), \n\tFOREIGN KEY(work_id) REFERENCES creator.works (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_batches_owner_id ON creator.batches (owner_id)')
    op.execute('CREATE INDEX ix_creator_batches_work_id ON creator.batches (work_id)')
    op.execute('\nCREATE TABLE creator.batch_items (\n\tid UUID NOT NULL, \n\tbatch_id UUID NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tjob_id UUID NOT NULL, \n\thistory JSON NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(batch_id) REFERENCES creator.batches (id), \n\tFOREIGN KEY(job_id) REFERENCES creator.jobs (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_batch_items_batch_id ON creator.batch_items (batch_id)')

def downgrade():
    op.drop_table('batch_items', schema='creator')
    op.drop_table('batches', schema='creator')
    op.drop_table('batch_quotes', schema='creator')
    op.drop_table('templates', schema='creator')
