"""Protect existing and future events, and make the audited resource explicit."""

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade():
    # Retroactive attribution is unambiguous: one membership per workspace/user, even on rejoin.
    op.execute("""
        CREATE VIEW audit_trail AS
        SELECT a.id, a.created_at, a.actor AS actor_user_id, a.workspace_id,
               m.id AS actor_membership_id, a.source, a.action,
               CASE
                 WHEN a.action LIKE 'export.%' OR a.action LIKE 'period.%' THEN 'workspace'
                 WHEN a.action LIKE 'workspace.%' THEN 'workspace'
                 WHEN a.action LIKE 'admin.%' OR a.action LIKE 'profile.%'
                   OR a.action LIKE 'account.%' OR a.action LIKE 'password.%'
                   OR a.action LIKE 'preferences.%' OR a.action LIKE 'photo.%'
                   OR a.action LIKE 'recovery.%' THEN 'account'
                 ELSE substr(a.action,1,instr(a.action,'.')-1)
               END AS entity_type,
               CASE WHEN a.action LIKE 'workspace.%' THEN a.workspace_id
                    ELSE coalesce(a.target,a.workspace_id,a.actor) END AS entity_id,
               a.target AS original_target
        FROM audit_events a
        LEFT JOIN memberships m ON m.user_id=a.actor AND m.workspace_id=a.workspace_id
    """)
    for operation in ("UPDATE", "DELETE"):
        op.execute(f"""CREATE TRIGGER audit_no_{operation.lower()} BEFORE {operation} ON audit_events
                    BEGIN SELECT RAISE(ABORT,'append-only audit'); END""")
    # INSERT OR REPLACE can otherwise remove the old row even with a DELETE trigger.
    op.execute("""CREATE TRIGGER audit_validate BEFORE INSERT ON audit_events
                  WHEN NEW.source NOT IN ('manual','agent','system')
                    OR EXISTS (SELECT 1 FROM audit_events WHERE id=NEW.id)
                  BEGIN SELECT RAISE(ABORT,'invalid audit insert'); END""")
    op.execute("CREATE INDEX audit_by_workspace ON audit_events(workspace_id,id)")


def downgrade():
    raise RuntimeError("Restore a verified backup to downgrade")
