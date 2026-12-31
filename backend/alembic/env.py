from alembic import context
from app.db import database_path, engine_for

engine = engine_for(context.config.attributes.get("path") or database_path())
with engine.connect() as conn:
    context.configure(connection=conn, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
