"""Keep the event that creates an obligation distinct from its original expense."""

from alembic import op

revision = "0009"
down_revision = "0008"

DDL = """
ALTER TABLE debts ADD COLUMN created_by_tx INTEGER REFERENCES transactions;
UPDATE debts SET created_by_tx=origin_transaction_id;
CREATE INDEX tx_members ON transaction_allocations(membership_id,transaction_id);
CREATE INDEX contributions_member ON goal_contributions(membership_id);
CREATE INDEX revisions_by_version ON transaction_revisions(transaction_id,created_at);
CREATE INDEX debts_workspace ON debts(workspace_id,origin_transaction_id)
"""


def upgrade():
    for statement in DDL.split(";"):
        op.execute(statement.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
