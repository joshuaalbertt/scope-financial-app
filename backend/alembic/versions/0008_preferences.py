"""Account display and privacy preferences, workspace period selection."""

from alembic import op

revision = "0008"
down_revision = "0007"

DDL = """
CREATE TABLE preferences (
 user_id INTEGER PRIMARY KEY REFERENCES users,language TEXT NOT NULL,theme TEXT NOT NULL,
 lock_screen TEXT NOT NULL, home_order TEXT NOT NULL
);
CREATE TABLE report_periods (
 workspace_id INTEGER NOT NULL REFERENCES workspaces,user_id INTEGER NOT NULL REFERENCES users,
 year INTEGER NOT NULL,month INTEGER,PRIMARY KEY(workspace_id,user_id)
)
"""


def upgrade():
    for statement in DDL.split(";"):
        op.execute(statement.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
