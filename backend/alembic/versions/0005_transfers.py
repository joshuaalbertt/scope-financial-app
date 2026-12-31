"""Both legs are local ledger entries. The link is only for authorized reads."""

from alembic import op

revision = "0005"
down_revision = "0004"

DDL = """
CREATE TABLE transfers(
 id INTEGER PRIMARY KEY, initiator INTEGER NOT NULL REFERENCES users,
 source_tx INTEGER UNIQUE REFERENCES transactions, destination_tx INTEGER UNIQUE REFERENCES transactions,
 fee_tx INTEGER UNIQUE REFERENCES transactions, principal INTEGER NOT NULL CHECK(principal>0), currency TEXT NOT NULL,
 created_at INTEGER NOT NULL, CHECK(source_tx!=destination_tx)
)
"""


def upgrade():
    for statement in DDL.split(";"):
        op.execute(statement.strip())


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
