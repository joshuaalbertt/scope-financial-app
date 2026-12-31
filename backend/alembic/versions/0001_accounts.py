"""Private accounts, scoped authorization and the opening ledger."""

from alembic import op

revision = "0001"
down_revision = None

DDL = """
CREATE TABLE users (
 id INTEGER PRIMARY KEY, email TEXT UNIQUE, username TEXT, normalized_username TEXT UNIQUE,
 display_name TEXT NOT NULL, bio TEXT, password_hash TEXT, admin INTEGER NOT NULL DEFAULT 0 CHECK(admin IN (0,1)),
 created_at INTEGER NOT NULL, deleted_at INTEGER,
 CHECK(deleted_at IS NOT NULL OR (email IS NOT NULL AND password_hash IS NOT NULL AND normalized_username IS NOT NULL))
);
CREATE TABLE sessions (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users,
 digest TEXT UNIQUE NOT NULL, expires_at INTEGER NOT NULL, created_at INTEGER NOT NULL,
 last_seen_at INTEGER NOT NULL, revoked_at INTEGER
);
CREATE INDEX sessions_user ON sessions(user_id,revoked_at);
CREATE TABLE recovery_codes (
 digest TEXT PRIMARY KEY NOT NULL, user_id INTEGER NOT NULL REFERENCES users,
 created_at INTEGER NOT NULL, used_at INTEGER, revoked_at INTEGER
);
CREATE TABLE registration_invitations (
 id INTEGER PRIMARY KEY, creator_id INTEGER NOT NULL REFERENCES users,
 digest TEXT UNIQUE NOT NULL, expires_at INTEGER NOT NULL, redeemed_at INTEGER, revoked_at INTEGER
);
CREATE TABLE attempts (
 bucket TEXT PRIMARY KEY NOT NULL, count INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE workspaces (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('private','shared')),
 currency TEXT NOT NULL, timezone TEXT NOT NULL, created_at INTEGER NOT NULL,
 version INTEGER NOT NULL DEFAULT 1, closed_at INTEGER, closed_by INTEGER,
 FOREIGN KEY(id,closed_by) REFERENCES memberships(workspace_id,id)
);
CREATE TABLE memberships (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces, user_id INTEGER NOT NULL REFERENCES users,
 role TEXT NOT NULL CHECK(role IN ('owner','editor','viewer')),
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','left','revoked')),
 joined_at INTEGER NOT NULL, closed_at INTEGER, UNIQUE(workspace_id,user_id), UNIQUE(workspace_id,id)
);
CREATE UNIQUE INDEX one_owner ON memberships(workspace_id) WHERE role='owner' AND status='active';
CREATE INDEX user_spaces ON memberships(user_id,status);
CREATE TABLE membership_permissions (
 membership_id INTEGER NOT NULL REFERENCES memberships, permission TEXT NOT NULL,
 PRIMARY KEY(membership_id,permission)
);
CREATE TABLE workspace_invitations (
 id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces, issuer INTEGER NOT NULL,
 digest TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('editor','viewer')),
 expires_at INTEGER NOT NULL, redeemed_at INTEGER, revoked_at INTEGER,
 FOREIGN KEY(workspace_id,issuer) REFERENCES memberships(workspace_id,id)
);
CREATE UNIQUE INDEX live_code ON workspace_invitations(digest) WHERE redeemed_at IS NULL AND revoked_at IS NULL;
CREATE TABLE opening_balances (
 workspace_id INTEGER PRIMARY KEY REFERENCES workspaces, amount_minor INTEGER NOT NULL CHECK(amount_minor>=0 AND typeof(amount_minor)='integer'),
 business_date TEXT NOT NULL
);
CREATE TABLE opening_shares (
 workspace_id INTEGER NOT NULL REFERENCES opening_balances, membership_id INTEGER NOT NULL,
 amount_minor INTEGER NOT NULL CHECK(typeof(amount_minor)='integer'),
 PRIMARY KEY(workspace_id,membership_id),
 FOREIGN KEY(workspace_id,membership_id) REFERENCES memberships(workspace_id,id)
);
CREATE TABLE idempotency_records (
 actor INTEGER NOT NULL REFERENCES users, operation TEXT NOT NULL, request_key TEXT NOT NULL,
 digest TEXT NOT NULL, resource_id INTEGER NOT NULL REFERENCES workspaces, created_at INTEGER NOT NULL,
 PRIMARY KEY(actor,operation,request_key)
);
CREATE TABLE audit_events (
 id INTEGER PRIMARY KEY, actor INTEGER NOT NULL REFERENCES users, workspace_id INTEGER REFERENCES workspaces,
 action TEXT NOT NULL, target INTEGER, created_at INTEGER NOT NULL, source TEXT NOT NULL DEFAULT 'manual'
)
"""


def upgrade():
    for stmt in DDL.split(";"):
        op.execute(stmt.strip())
    op.execute("""CREATE TRIGGER private_owner BEFORE INSERT ON memberships
    WHEN (SELECT kind FROM workspaces WHERE id=NEW.workspace_id)='private' AND NEW.role!='owner'
    BEGIN SELECT RAISE(ABORT,'private workspace'); END""")
    op.execute("""CREATE TRIGGER currency_lock BEFORE UPDATE OF currency ON workspaces
    WHEN NEW.currency!=OLD.currency AND EXISTS(SELECT 1 FROM opening_balances WHERE workspace_id=OLD.id)
    BEGIN SELECT RAISE(ABORT,'currency locked'); END""")


def downgrade():
    raise RuntimeError("Restore a verified backup instead of destroying financial history")
