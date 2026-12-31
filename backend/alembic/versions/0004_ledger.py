"""Ledger, categories, dispute history and scoped replay."""

from alembic import op

revision = "0004"
down_revision = "0003"

DDL = """
CREATE TABLE categories (
 id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL REFERENCES workspaces,
 direction TEXT NOT NULL CHECK(direction IN ('income','expense')), name TEXT NOT NULL,
 normalized TEXT NOT NULL, archived_at INTEGER, version INTEGER NOT NULL DEFAULT 1, UNIQUE(workspace_id,id)
);
CREATE UNIQUE INDEX active_category ON categories(workspace_id,direction,normalized) WHERE archived_at IS NULL;
ALTER TABLE transactions ADD COLUMN category_id INTEGER REFERENCES categories;
ALTER TABLE transactions ADD COLUMN payer INTEGER REFERENCES memberships;
ALTER TABLE transactions ADD COLUMN related_transaction_id INTEGER REFERENCES transactions;
ALTER TABLE transactions ADD COLUMN description TEXT;
ALTER TABLE transactions ADD COLUMN cash_minor INTEGER NOT NULL DEFAULT 0;
CREATE INDEX tx_links ON transactions(workspace_id,related_transaction_id);
CREATE INDEX tx_kind ON transactions(workspace_id,kind,category_id);
CREATE TABLE transaction_revisions (
 transaction_id INTEGER NOT NULL REFERENCES transactions, version INTEGER NOT NULL,
 actor INTEGER NOT NULL REFERENCES memberships, snapshot TEXT NOT NULL, reason TEXT, created_at INTEGER NOT NULL,
 PRIMARY KEY(transaction_id,version)
);
CREATE TABLE transaction_disputes (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL, transaction_id INTEGER NOT NULL, raised_by INTEGER NOT NULL,
 reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', resolution TEXT, resolved_by INTEGER REFERENCES memberships,
 created_at INTEGER NOT NULL,resolved_at INTEGER,
 FOREIGN KEY(workspace_id,transaction_id) REFERENCES transactions(workspace_id,id),
 FOREIGN KEY(workspace_id,raised_by) REFERENCES memberships(workspace_id,id)
);
CREATE TABLE reconciliations (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL, actor INTEGER NOT NULL,
 observed INTEGER NOT NULL, recorded INTEGER NOT NULL, observed_date TEXT NOT NULL, created_at INTEGER NOT NULL,
 correction INTEGER REFERENCES transactions, FOREIGN KEY(workspace_id,actor) REFERENCES memberships(workspace_id,id)
);
CREATE TABLE notifications (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL, recipient INTEGER NOT NULL, type TEXT NOT NULL,
 related_id INTEGER NOT NULL, created_at INTEGER NOT NULL, read_at INTEGER, dedup TEXT NOT NULL UNIQUE,
 FOREIGN KEY(workspace_id,recipient) REFERENCES memberships(workspace_id,id)
);
CREATE TABLE receipts (
 actor INTEGER NOT NULL REFERENCES users, workspace_id INTEGER NOT NULL REFERENCES workspaces,
 operation TEXT NOT NULL, request_key TEXT NOT NULL, fingerprint TEXT NOT NULL, result TEXT NOT NULL,
 created_at INTEGER NOT NULL, PRIMARY KEY(actor,operation,request_key)
);
ALTER TABLE debts ADD COLUMN reversed_from INTEGER REFERENCES debts;
ALTER TABLE debt_payments ADD COLUMN submitted_by INTEGER REFERENCES memberships;
ALTER TABLE debt_payments ADD COLUMN payment_date TEXT;
ALTER TABLE debt_payments ADD COLUMN decided_by INTEGER REFERENCES memberships;
ALTER TABLE debt_payments ADD COLUMN decided_at INTEGER;
ALTER TABLE debt_payments ADD COLUMN rejection_reason TEXT;
CREATE UNIQUE INDEX debt_party ON debts(origin_transaction_id,creditor,debtor);
CREATE VIEW debt_totals AS
 SELECT d.*, d.original_minor + COALESCE((SELECT SUM(delta_minor) FROM debt_adjustments WHERE debt_id=d.id),0) principal,
 COALESCE((SELECT SUM(amount_minor) FROM debt_payments WHERE debt_id=d.id AND status='confirmed'),0) paid,
 COALESCE((SELECT SUM(amount_minor) FROM debt_payments WHERE debt_id=d.id AND status='pending'),0) pending
 FROM debts d;
DROP VIEW open_debts;
CREATE VIEW open_debts AS SELECT * FROM debt_totals WHERE principal!=paid OR pending>0
"""


def upgrade():
    for statement in DDL.split(";"):
        op.execute(statement.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
