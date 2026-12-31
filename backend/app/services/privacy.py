"""Erase account-private data only on authorized account deletion. Never invoked for workspace closure."""


def erase_personal(db):
    db.run("DELETE FROM preferences WHERE user_id=?", db.uid)
    db.run("DELETE FROM report_periods WHERE user_id=?", db.uid)
    db.run("DELETE FROM receipts WHERE actor=?", db.uid)
    db.run(
        "DELETE FROM notifications WHERE recipient IN (SELECT id FROM memberships WHERE user_id=?)",
        db.uid,
    )
    for w in (
        db.run(
            """SELECT w.id FROM workspaces w JOIN memberships m ON w.id=m.workspace_id
             WHERE m.user_id=? AND w.kind='private'""",
            db.uid,
        )
        .scalars()
        .all()
    ):
        # The shared side keeps its own transaction, provenance and money totals.
        ids = "SELECT id FROM transactions WHERE workspace_id=?"
        for col in ("source_tx", "destination_tx", "fee_tx"):
            db.run(f"UPDATE transfers SET {col}=NULL WHERE {col} IN ({ids})", w)
        db.run(
            "DELETE FROM transfers WHERE initiator=? AND source_tx IS NULL AND destination_tx IS NULL",
            db.uid,
        )
        db.run(f"DELETE FROM transaction_revisions WHERE transaction_id IN ({ids})", w)
        for table in (
            "transaction_disputes",
            "reconciliations",
            "transaction_allocations",
            "transactions",
            "budgets",
            "categories",
            "goal_contributions",
            "saving_goals",
        ):
            db.run(f"DELETE FROM {table} WHERE workspace_id=?", w)
