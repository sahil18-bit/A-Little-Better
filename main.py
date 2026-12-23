import os, shutil, calendar, datetime as dt
from contextlib import asynccontextmanager
from alembic import command
from alembic.config import Config
from auth import install, current
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import create_engine, String, Text, ForeignKey, UniqueConstraint, select, delete, inspect, text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as col, Session

URL = os.getenv("DATABASE_URL") or "sqlite:///./better.db"
engine = create_engine(URL, pool_pre_ping=True, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})

class Base(DeclarativeBase): pass
class Row:
    id: Mapped[int] = col(primary_key=True)
    user_id: Mapped[int | None] = col(index=True)
    created: Mapped[dt.datetime] = col(default=dt.datetime.now)
    updated: Mapped[dt.datetime] = col(default=dt.datetime.now, onupdate=dt.datetime.now)
class Habit(Row, Base):
    __tablename__ = "habits"
    name: Mapped[str] = col(String(100)); category: Mapped[str] = col(String(40))
    days: Mapped[str] = col(String(7)); archived: Mapped[bool] = col(default=False)
class Check(Row, Base):
    __tablename__ = "checks"; __table_args__ = (UniqueConstraint("habit_id", "day"),)
    habit_id: Mapped[int] = col(ForeignKey("habits.id"), index=True); day: Mapped[dt.date] = col(index=True)
class Block(Row, Base):
    __tablename__ = "blocks"
    title: Mapped[str] = col(String(100)); weekday: Mapped[int] = col(index=True)
    start: Mapped[str] = col(String(5)); end: Mapped[str] = col(String(5)); category: Mapped[str] = col(String(40))
    on_date: Mapped[dt.date | None]; replaces: Mapped[int | None]; cancelled: Mapped[bool] = col(default=False)
class Task(Row, Base):
    __tablename__ = "tasks"
    title: Mapped[str] = col(String(200)); due: Mapped[dt.date | None] = col(index=True)
    priority: Mapped[str] = col(String(6)); done_on: Mapped[dt.date | None]
    status: Mapped[str] = col(String(5), default="todo"); repeat: Mapped[str] = col(String(7), default="none")
    subtasks: Mapped[str] = col(Text, default=""); spawned: Mapped[bool] = col(default=False)
class Note(Row, Base):
    __tablename__ = "notes"
    title: Mapped[str] = col(String(150)); body: Mapped[str] = col(Text().with_variant(MEDIUMTEXT, "mysql", "mariadb")); tags: Mapped[str] = col(String(200), default=""); day: Mapped[dt.date] = col(index=True)
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = col(primary_key=True); google_id: Mapped[str] = col(String(64), unique=True)
    name: Mapped[str] = col(String(200)); email: Mapped[str] = col(String(320)); picture: Mapped[str] = col(Text)
    created: Mapped[dt.datetime] = col(default=dt.datetime.now); last_login: Mapped[dt.datetime]; version: Mapped[int]

def migrate(con):
    """Creates missing tables and columns. Existing rows are untouched."""
    Base.metadata.create_all(con)
    have = {t: {c["name"] for c in inspect(con).get_columns(t)} for t in Base.metadata.tables}
    new = [(t, c) for t in Base.metadata.sorted_tables for c in t.columns if c.name not in have[t.name]]
    if new and engine.url.drivername.startswith("sqlite"):
        shutil.copy(engine.url.database, engine.url.database + ".bak")
    for t, c in new:
        d = c.default.arg if c.default is not None else None
        d = "" if d is None else f" DEFAULT {str(d).upper() if isinstance(d, bool) else repr(d)}"
        con.execute(text(f"ALTER TABLE {t.name} ADD COLUMN {engine.dialect.identifier_preparer.quote(c.name)} {c.type.compile(engine.dialect)}{d}"))
    for t in Base.metadata.sorted_tables:
        for i in t.indexes: i.create(con, checkfirst=True)

Name = Field(min_length=1, max_length=100, pattern=r"\S")
Time = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
class HabitIn(BaseModel):
    name: str = Name; category: str = Field("Other", max_length=40); days: str = Field("0123456", pattern=r"^[0-6]{1,7}$"); archived: bool = False
class BlockIn(BaseModel):
    title: str = Name; weekday: int = Field(ge=0, le=6); start: str = Time; end: str = Time; category: str = Field("Other", max_length=40)
    on_date: dt.date | None = None; replaces: int | None = None; cancelled: bool = False
class TaskIn(BaseModel):
    title: str = Name; due: dt.date | None = None; priority: str = Field("Medium", pattern="^(Low|Medium|High)$"); done_on: dt.date | None = None
    status: str = Field("todo", pattern="^(todo|doing)$"); repeat: str = Field("none", pattern="^(none|daily|weekly|monthly)$")
    subtasks: str = Field("", max_length=5000)
class NoteIn(BaseModel):
    title: str = Name; body: str = Field("", max_length=100000); tags: str = Field("", max_length=200); day: dt.date
class CheckIn(BaseModel):
    habit_id: int; day: dt.date; done: bool

def db(request: Request):
    with Session(engine) as s:
        u = current(request, s, User)
        if not u: raise HTTPException(401, "Please sign in")
        s.info["uid"] = u.id
        yield s
def dump(x): return {c.name: getattr(x, c.name) for c in x.__table__.columns}
def get(s, M, i):
    x = s.get(M, i)
    if not x: raise HTTPException(404, "Not found")
    return x

HERE = os.path.dirname(os.path.abspath(__file__))
@asynccontextmanager
async def lifespan(app):
    cfg = Config(); cfg.set_main_option("script_location", os.path.join(HERE, "migrations"))
    command.upgrade(cfg, "head"); yield
app = FastAPI(title="A Little Better", lifespan=lifespan)

@app.get("/api/all")
def everything(s: Session = Depends(db)):
    return {n: [dump(x) for x in s.scalars(select(M).order_by(M.id))] for n, M in
            [("habits", Habit), ("checks", Check), ("blocks", Block), ("tasks", Task), ("notes", Note)]}

@app.post("/api/check")
def check(c: CheckIn, s: Session = Depends(db)):
    get(s, Habit, c.habit_id)
    x = s.scalar(select(Check).filter_by(habit_id=c.habit_id, day=c.day))
    if c.done and not x: s.add(Check(habit_id=c.habit_id, day=c.day))
    if not c.done and x: s.delete(x)
    s.commit(); return {"ok": True}

def crud(path, M, Schema):
    def save(s, data, x):
        if M is Block:
            if data.end <= data.start: raise HTTPException(422, "End time must be after start time")
            if data.replaces: get(s, Block, data.replaces)
            if data.on_date: data.weekday = data.on_date.weekday()
            rows = s.scalars(select(Block).where(Block.weekday == data.weekday, Block.id != (x.id or 0))).all()
            day = [r for r in rows if r.on_date == data.on_date and not r.cancelled]
            if data.on_date:
                gone = {r.replaces for r in rows if r.on_date == data.on_date} | {data.replaces}
                day += [r for r in rows if not r.on_date and r.id not in gone]
            clash = next((r for r in day if not data.cancelled and r.start < data.end and r.end > data.start), None)
            if clash: raise HTTPException(409, f"Overlaps with {clash.title} ({clash.start}-{clash.end})")
        for k, v in data.model_dump().items(): setattr(x, k, v)
        s.add(x)
        if M is Task and x.done_on and x.repeat != "none" and not x.spawned:
            base = x.due or x.done_on
            if x.repeat == "monthly":
                y, mo = divmod(base.year * 12 + base.month, 12)
                nxt = dt.date(y, mo + 1, min(base.day, calendar.monthrange(y, mo + 1)[1]))
            else: nxt = base + dt.timedelta(days=1 if x.repeat == "daily" else 7)
            x.spawned = True
            s.add(Task(title=x.title, due=nxt, priority=x.priority, repeat=x.repeat,
                       subtasks=x.subtasks.replace("[x] ", "")))
        s.commit(); return dump(x)
    @app.post(f"/api/{path}", status_code=201)
    def add(data: Schema, s: Session = Depends(db)): return save(s, data, M())
    @app.put(f"/api/{path}/{{i}}")
    def edit(i: int, data: Schema, s: Session = Depends(db)): return save(s, data, get(s, M, i))
    @app.delete(f"/api/{path}/{{i}}", status_code=204)
    def remove(i: int, s: Session = Depends(db)):
        x = get(s, M, i)
        if M is Habit: x.archived = True   # history is kept
        else:
            if M is Block:
                for r in s.scalars(select(Block).where(Block.replaces == i)): s.delete(r)
            s.delete(x)
        s.commit()

for args in [("habits", Habit, HabitIn), ("blocks", Block, BlockIn), ("tasks", Task, TaskIn), ("notes", Note, NoteIn)]:
    crud(*args)
TABLES = [("habits", Habit, HabitIn), ("checks", Check, None), ("blocks", Block, BlockIn), ("tasks", Task, TaskIn), ("notes", Note, NoteIn)]
def wipe(s):
    for M in (Check, Habit, Block, Task, Note): s.execute(delete(M).where(M.user_id == s.info["uid"]))

@app.post("/api/reset")
def reset(confirm: str, s: Session = Depends(db)):
    if confirm != "RESET": raise HTTPException(422, "Type RESET to confirm")
    wipe(s); s.commit(); return {"ok": True}

@app.post("/api/import")
def restore(data: dict, s: Session = Depends(db)):
    try:
        wipe(s)
        ids = {"habits": {}, "blocks": {}}
        for name, M, Schema in TABLES:
            for row in sorted(data[name], key=lambda r: r.get("replaces") is not None):
                if Schema: Schema(**row)
                v = {c.name: TypeAdapter(c.type.python_type | None).validate_python(row[c.name])
                     for c in M.__table__.columns if c.name in row and c.name not in ("id", "user_id")}
                if name == "checks": v["habit_id"] = ids["habits"][v["habit_id"]]
                if v.get("replaces"): v["replaces"] = ids["blocks"][v["replaces"]]
                x = M(**v); s.add(x); s.flush()
                if name in ids: ids[name][row["id"]] = x.id
        s.commit()
    except Exception:
        s.rollback(); raise HTTPException(422, "That file is not a valid backup. Nothing was changed.")
    return {"ok": True}

install(app, engine, Row, User, [Habit, Check, Block, Task, Note], os.path.join(HERE, "static"))
app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True))
