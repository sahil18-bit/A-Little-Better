from alembic import context
from main import engine
with engine.connect() as con:
    context.configure(connection=con)
    with context.begin_transaction(): context.run_migrations()
    con.commit()
