"""Scoped records read by membership settlement. Producers follow in S04-S07."""

from alembic import op

revision = "0003"
down_revision = "0002"

DDL = """
CREATE TABLE transactions (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces,
 creator_membership_id INTEGER NOT NULL, kind TEXT NOT NULL, funding_source TEXT NOT NULL,
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0), currency TEXT NOT NULL,
 business_date TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('active','cancelled')),
 version INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL,
 UNIQUE(workspace_id,id), FOREIGN KEY(workspace_id,creator_membership_id) REFERENCES memberships(workspace_id,id)
);
CREATE INDEX transaction_dates ON transactions(workspace_id,business_date,id);
CREATE TABLE transaction_allocations (
 workspace_id INTEGER NOT NULL, transaction_id INTEGER NOT NULL, membership_id INTEGER NOT NULL,
 share_minor INTEGER NOT NULL CHECK(share_minor>=0), ownership_delta_minor INTEGER NOT NULL,
 expense_delta_minor INTEGER NOT NULL, income_delta_minor INTEGER NOT NULL,
 PRIMARY KEY(transaction_id,membership_id),
 FOREIGN KEY(workspace_id,transaction_id) REFERENCES transactions(workspace_id,id),
 FOREIGN KEY(workspace_id,membership_id) REFERENCES memberships(workspace_id,id)
);
CREATE TABLE debts (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL, origin_transaction_id INTEGER NOT NULL,
 creditor INTEGER NOT NULL, debtor INTEGER NOT NULL CHECK(creditor!=debtor),
 original_minor INTEGER NOT NULL CHECK(original_minor>0), created_at INTEGER NOT NULL,
 UNIQUE(workspace_id,id),
 FOREIGN KEY(workspace_id,creditor) REFERENCES memberships(workspace_id,id),
 FOREIGN KEY(workspace_id,debtor) REFERENCES memberships(workspace_id,id),
 FOREIGN KEY(workspace_id,origin_transaction_id) REFERENCES transactions(workspace_id,id)
);
CREATE TABLE debt_payments (
 id INTEGER PRIMARY KEY, debt_id INTEGER NOT NULL REFERENCES debts, amount_minor INTEGER NOT NULL CHECK(amount_minor>0),
 status TEXT NOT NULL CHECK(status IN ('pending','confirmed','rejected')), created_at INTEGER NOT NULL
);
CREATE TABLE debt_adjustments (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL, debt_id INTEGER NOT NULL, related_transaction_id INTEGER NOT NULL,
 delta_minor INTEGER NOT NULL, reason TEXT NOT NULL, created_at INTEGER NOT NULL,
 FOREIGN KEY(workspace_id,debt_id) REFERENCES debts(workspace_id,id),
 FOREIGN KEY(workspace_id,related_transaction_id) REFERENCES transactions(workspace_id,id)
);
CREATE TABLE saving_goals (
 id INTEGER PRIMARY KEY,workspace_id INTEGER NOT NULL REFERENCES workspaces,
 title TEXT NOT NULL,target_minor INTEGER NOT NULL CHECK(target_minor>0), UNIQUE(workspace_id,id)
);
CREATE TABLE goal_contributions (
 id INTEGER PRIMARY KEY,workspace_id INTEGER NOT NULL,goal_id INTEGER NOT NULL,membership_id INTEGER NOT NULL,
 delta_minor INTEGER NOT NULL, actor_membership_id INTEGER NOT NULL,created_at INTEGER NOT NULL, reason TEXT NOT NULL,
 FOREIGN KEY(workspace_id,goal_id) REFERENCES saving_goals(workspace_id,id),
 FOREIGN KEY(workspace_id,membership_id) REFERENCES memberships(workspace_id,id),
 FOREIGN KEY(workspace_id,actor_membership_id) REFERENCES memberships(workspace_id,id)
);
CREATE VIEW member_totals AS
 SELECT m.workspace_id,m.id membership_id,
 COALESCE(s.amount_minor,0)+COALESCE((
    SELECT SUM(a.ownership_delta_minor) FROM transaction_allocations a
    JOIN transactions t ON t.id=a.transaction_id
    WHERE a.membership_id=m.id AND t.status='active'
 ),0) AS balance
 FROM memberships m LEFT JOIN opening_shares s ON s.membership_id=m.id AND s.workspace_id=m.workspace_id;
CREATE VIEW open_debts AS
 SELECT d.* FROM debts d WHERE
 d.original_minor+COALESCE((SELECT SUM(delta_minor) FROM debt_adjustments WHERE debt_id=d.id),0)
 !=COALESCE((SELECT SUM(amount_minor) FROM debt_payments WHERE debt_id=d.id AND status='confirmed'),0)
 OR EXISTS(SELECT 1 FROM debt_payments WHERE debt_id=d.id AND status='pending')
"""


def upgrade():
    for stmt in DDL.split(";"):
        op.execute(stmt.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
