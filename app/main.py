from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from app.auth import NotAuthenticated
from app.config import settings
from app.db import Base, engine
from app.routers import auth as auth_router
from app.routers import expenses as expenses_router
from app.routers import groups as groups_router
from app.routers import settlements as settlements_router

app = FastAPI(title="Splitty")

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret_key,
    same_site="lax",
    https_only=settings.base_url.startswith("https://"),
)


@app.exception_handler(NotAuthenticated)
def not_authenticated_handler(request: Request, exc: NotAuthenticated):
    return RedirectResponse(url=f"/login?next={exc.next_path}", status_code=303)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


app.include_router(auth_router.router)
app.include_router(groups_router.router)
app.include_router(expenses_router.router)
app.include_router(settlements_router.router)
