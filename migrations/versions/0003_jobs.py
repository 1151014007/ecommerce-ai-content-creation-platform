"""Durable jobs, immutable events and Credits reservations. Frozen DDL."""
from alembic import op
revision = '0003'
down_revision = '0002'
branch_labels = depends_on = None

def upgrade():
    op.execute('\nCREATE TABLE creator.quotes (\n\tid UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\tcommand_hash VARCHAR(64) NOT NULL, \n\toperation VARCHAR(80) NOT NULL, \n\tamount NUMERIC(18, 6) NOT NULL, \n\tunit VARCHAR(20) NOT NULL, \n\tmetrics JSON NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tconsumed_job_id UUID, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_quotes_owner_id ON creator.quotes (owner_id)')
    op.execute('\nCREATE TABLE creator.jobs (\n\tid UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\toperation VARCHAR(80) NOT NULL, \n\tidempotency_key VARCHAR(120) NOT NULL, \n\tcommand_hash VARCHAR(64) NOT NULL, \n\tcommand JSON NOT NULL, \n\tlane VARCHAR(16) NOT NULL, \n\tstatus VARCHAR(32) NOT NULL, \n\tfence INTEGER NOT NULL, \n\tworker_id VARCHAR(120), \n\tlease_until TIMESTAMP WITH TIME ZONE, \n\twake_at TIMESTAMP WITH TIME ZONE, \n\tseq INTEGER NOT NULL, \n\tresult JSON NOT NULL, \n\terror VARCHAR(1000), \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (owner_id, operation, idempotency_key), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_jobs_owner_id ON creator.jobs (owner_id)')
    op.execute('CREATE INDEX ix_creator_jobs_created_at ON creator.jobs (created_at)')
    op.execute('CREATE INDEX ix_creator_jobs_status ON creator.jobs (status)')
    op.execute('\nCREATE TABLE creator.attempts (\n\tid UUID NOT NULL, \n\tjob_id UUID NOT NULL, \n\tstep_key VARCHAR(120) NOT NULL, \n\tstate VARCHAR(24) NOT NULL, \n\ttrace_id VARCHAR(64) NOT NULL, \n\tprovider_task_id VARCHAR(200), \n\tprovider_request_id VARCHAR(200), \n\tcheckpoint JSON NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (job_id, step_key), \n\tFOREIGN KEY(job_id) REFERENCES creator.jobs (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_attempts_job_id ON creator.attempts (job_id)')
    op.execute('\nCREATE TABLE creator.job_events (\n\tjob_id UUID NOT NULL, \n\tseq INTEGER NOT NULL, \n\ttype VARCHAR(40) NOT NULL, \n\tdata JSON NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (job_id, seq), \n\tFOREIGN KEY(job_id) REFERENCES creator.jobs (id)\n)\n\n')
    op.execute('\nCREATE TABLE creator.reservations (\n\tjob_id UUID NOT NULL, \n\towner_id UUID NOT NULL, \n\tamount NUMERIC(18, 6) NOT NULL, \n\tunit VARCHAR(20) NOT NULL, \n\tstatus VARCHAR(24) NOT NULL, \n\tevidence JSON NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (job_id), \n\tFOREIGN KEY(job_id) REFERENCES creator.jobs (id), \n\tFOREIGN KEY(owner_id) REFERENCES creator.users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_creator_reservations_owner_id ON creator.reservations (owner_id)')

def downgrade():
    op.drop_table('reservations', schema='creator')
    op.drop_table('job_events', schema='creator')
    op.drop_table('attempts', schema='creator')
    op.drop_table('jobs', schema='creator')
    op.drop_table('quotes', schema='creator')
