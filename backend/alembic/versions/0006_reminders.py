"""Durable in-app debt reminders and dispatch indexes."""

from alembic import op

revision = "0006"
down_revision = "0005"

DDL = """
CREATE TABLE debt_reminders(
 id INTEGER PRIMARY KEY,workspace_id INTEGER NOT NULL REFERENCES workspaces,debt_id INTEGER NOT NULL REFERENCES debts,
 sender INTEGER NOT NULL REFERENCES memberships,due_at INTEGER NOT NULL,status TEXT NOT NULL CHECK(status IN ('pending','sent','cancelled')),
 created_at INTEGER NOT NULL,processed_at INTEGER
);
CREATE INDEX due_reminders ON debt_reminders(status,due_at);
CREATE INDEX inbox ON notifications(recipient,id);
CREATE INDEX payments_by_debt ON debt_payments(debt_id,status);
CREATE INDEX adjustments_by_debt ON debt_adjustments(debt_id)
"""


def upgrade():
    for statement in DDL.split(";"):
        op.execute(statement.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
