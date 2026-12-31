"""Virtual goals and independent workspace and member budget limits."""

from alembic import op

revision = "0007"
down_revision = "0006"

DDL = """
ALTER TABLE saving_goals ADD COLUMN owner INTEGER REFERENCES memberships;
ALTER TABLE saving_goals ADD COLUMN scope TEXT NOT NULL DEFAULT 'shared' CHECK(scope IN ('personal','shared'));
ALTER TABLE saving_goals ADD COLUMN target_date TEXT;
ALTER TABLE saving_goals ADD COLUMN version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE saving_goals ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
ALTER TABLE saving_goals ADD COLUMN icon_key TEXT;
ALTER TABLE saving_goals ADD COLUMN color_key TEXT;
ALTER TABLE saving_goals ADD COLUMN created_at INTEGER;
CREATE INDEX goal_member ON goal_contributions(goal_id,membership_id);
CREATE TABLE budgets (
 id INTEGER PRIMARY KEY,workspace_id INTEGER NOT NULL,category_id INTEGER NOT NULL,membership_id INTEGER,
 year INTEGER NOT NULL,month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),title TEXT NOT NULL,
 limit_minor INTEGER NOT NULL CHECK(limit_minor>=0),icon_key TEXT,color_key TEXT,
 version INTEGER NOT NULL DEFAULT 1,status TEXT NOT NULL DEFAULT 'active',created_at INTEGER NOT NULL,
 FOREIGN KEY(workspace_id,category_id) REFERENCES categories(workspace_id,id),
 FOREIGN KEY(workspace_id,membership_id) REFERENCES memberships(workspace_id,id)
);
CREATE UNIQUE INDEX budget_workspace ON budgets(workspace_id,category_id,year,month) WHERE membership_id IS NULL AND status='active';
CREATE UNIQUE INDEX budget_member ON budgets(workspace_id,category_id,year,month,membership_id) WHERE membership_id IS NOT NULL AND status='active'
"""


def upgrade():
    for statement in DDL.split(";"):
        op.execute(statement.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
