from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import oauth
from app.config import settings
from app.db import get_db
from app.models import User
from app.templates_env import templates

router = APIRouter()


@router.get("/login")
def login(request: Request, next: str = "/"):
    next_path = next if next.startswith("/") else "/"
    return templates.TemplateResponse("login.html", {"request": request, "user": None, "next": next_path})


@router.get("/auth/google")
async def auth_google(request: Request, next: str = "/"):
    request.session["next"] = next if next.startswith("/") else "/"
    redirect_uri = f"{settings.base_url.rstrip('/')}/auth/callback"
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/auth/callback")
async def auth_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.google.authorize_access_token(request)
    userinfo = token.get("userinfo")
    if not userinfo:
        userinfo = await oauth.google.userinfo(token=token)

    google_sub = userinfo["sub"]
    email = userinfo["email"]
    name = userinfo.get("name") or email
    avatar_url = userinfo.get("picture")

    user = db.query(User).filter_by(google_sub=google_sub).first()
    if user is None:
        user = User(google_sub=google_sub, email=email, name=name, avatar_url=avatar_url)
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.name = name
        user.avatar_url = avatar_url
        db.commit()

    request.session["user_id"] = user.id
    next_path = request.session.pop("next", "/")
    return RedirectResponse(url=next_path, status_code=303)


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)
