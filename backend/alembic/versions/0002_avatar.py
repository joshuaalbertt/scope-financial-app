"""Private, normalized profile thumbnails."""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute(
        "CREATE TABLE avatars(user_id INTEGER PRIMARY KEY REFERENCES users, jpeg BLOB NOT NULL)"
    )


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
