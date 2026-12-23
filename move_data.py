"""Copy existing data into MySQL or PostgreSQL: python move_data.py better.db (or a database URL)
The source is only read. The target must be empty."""
import os, sys
from dotenv import load_dotenv
load_dotenv()
from sqlalchemy import create_engine, inspect, select, insert, text, func
from main import engine, Base, migrate

arg = sys.argv[1] if len(sys.argv) == 2 else ""
if "://" not in arg and not os.path.isfile(arg): sys.exit("Usage: python move_data.py better.db")
if engine.dialect.name == "sqlite": sys.exit("Set DATABASE_URL in .env to your MySQL database first.")
source = create_engine(arg if "://" in arg else "sqlite:///" + arg)
with source.connect() as src, engine.begin() as dst:   # one transaction: all or nothing
    migrate(dst)
    if any(dst.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables):
        sys.exit("The target database already has data. Nothing was copied.")
    for t in Base.metadata.sorted_tables:
        if not inspect(src).has_table(t.name): continue
        have = {c["name"] for c in inspect(src).get_columns(t.name)}
        rows = [dict(r) for r in src.execute(select(*[c for c in t.columns if c.name in have])).mappings()]
        if rows: dst.execute(insert(t), rows)
        if engine.dialect.name == "postgresql": dst.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.name}','id'), coalesce(max(id),0)+1, false) FROM {t.name}"))
        print(f"{t.name}: {len(rows)} copied")
