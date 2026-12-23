import os, time, secrets, datetime as dt
from fastapi import Request, HTTPException
from fastapi.responses import RedirectResponse, FileResponse
from starlette.middleware.sessions import SessionMiddleware
from authlib.integrations.starlette_client import OAuth
from sqlalchemy import select, update, event
from sqlalchemy.orm import Session, with_loader_criteria

APP_URL = (os.getenv("APP_URL") or "http://localhost:8000").rstrip("/")
SECURE = APP_URL.startswith("https://")
SECRET = os.getenv("SECRET_KEY")
if SECURE and len(SECRET or "") < 32: raise RuntimeError("SECRET_KEY must be at least 32 characters")
TTL = 7 * 86400
oauth = OAuth()
oauth.register("google", client_id=os.getenv("GOOGLE_CLIENT_ID"), client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"})

def current(request, s, User):
    d = request.session
    u = s.get(User, d["uid"]) if d.get("uid") and d.get("exp", 0) > time.time() else None
    return u if u and u.version == d.get("v") else None

def install(app, engine, Row, User, models, static):
    @event.listens_for(Session, "do_orm_execute")
    def scope(state):
        uid = state.session.info.get("uid")
        if uid: state.statement = state.statement.options(with_loader_criteria(Row, lambda cls: cls.user_id == uid, include_aliases=True))
    @event.listens_for(Session, "before_flush")
    def own(s, *_):
        for x in s.new:
            if isinstance(x, Row) and s.info.get("uid"): x.user_id = s.info["uid"]

    @app.middleware("http")
    async def same_origin(request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin") != APP_URL:
            return RedirectResponse("/login", 303) if request.url.path.startswith("/auth") else __import__("fastapi").responses.JSONResponse({"detail": "Blocked: open the app at " + APP_URL}, 403)
        return await call_next(request)
    app.add_middleware(SessionMiddleware, secret_key=SECRET or secrets.token_hex(32), max_age=TTL, same_site="lax", https_only=SECURE)

    @app.get("/auth/google")
    async def login(request: Request):
        if not os.getenv("GOOGLE_CLIENT_ID"): return RedirectResponse("/login?error=config")
        return await oauth.google.authorize_redirect(request, APP_URL + "/auth/callback")

    @app.get("/auth/callback")
    async def callback(request: Request):
        try:
            info = (await oauth.google.authorize_access_token(request))["userinfo"]  # verifies state, signature, nonce
            if not info.get("email_verified"): raise ValueError
        except Exception:
            return RedirectResponse("/login?error=failed")
        with Session(engine) as s:
            u = s.scalar(select(User).filter_by(google_id=info["sub"])) or User(google_id=info["sub"], version=0)
            u.email, u.name, u.picture = info["email"], info.get("name") or info["email"], info.get("picture") or ""
            u.last_login = dt.datetime.now(); s.add(u); s.flush()
            if u.email.lower() == (os.getenv("OWNER_EMAIL") or "").lower():   # adopt pre-account records
                for M in models: s.execute(update(M).where(M.user_id.is_(None)).values(user_id=u.id))
            s.commit()
            request.session.clear(); request.session.update(uid=u.id, v=u.version, exp=time.time() + TTL)
        return RedirectResponse("/dashboard")

    @app.post("/auth/logout")
    def logout(request: Request):
        with Session(engine) as s:
            u = current(request, s, User)
            if u: u.version += 1; s.commit()   # revokes copied cookies too
        request.session.clear(); return {"ok": True}

    @app.get("/api/me")
    def me(request: Request):
        with Session(engine) as s:
            u = current(request, s, User)
            if not u: raise HTTPException(401, "Please sign in")
            return {"name": u.name, "email": u.email, "picture": u.picture}

    def page(request: Request):
        path = request.url.path
        if path != "/":
            with Session(engine) as s: signed = bool(current(request, s, User))
            if path == "/login" and signed: return RedirectResponse("/dashboard")
            if path != "/login" and not signed: return RedirectResponse("/login")
        return FileResponse(os.path.join(static, "index.html"), headers={"Cache-Control": "no-store"})
    for path in "/ /login /dashboard /habits /schedule /calendar /tasks /journal /progress /settings".split():
        app.get(path, include_in_schema=False)(page)
