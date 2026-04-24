from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from jose import jwt
from pydantic import BaseModel

from backend.config import CREDENTIALS, JWT_ALGORITHM, JWT_EXPIRE_SECONDS, JWT_SECRET
from backend.dependencies import get_current_user

router = APIRouter(prefix="/api/auth")

_COOKIE = "auth_token"


class LoginRequest(BaseModel):
    username: str
    password: str


def _make_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(seconds=JWT_EXPIRE_SECONDS)
    return jwt.encode({"sub": username, "exp": expire}, JWT_SECRET, algorithm=JWT_ALGORITHM)


@router.post("/login")
def login(body: LoginRequest, response: Response):
    expected = CREDENTIALS.get(body.username)
    if expected is None or expected != body.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = _make_token(body.username)
    response.set_cookie(
        key=_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=JWT_EXPIRE_SECONDS,
    )
    return {"username": body.username}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(key=_COOKIE, samesite="lax")
    return {"ok": True}


@router.get("/me")
def me(username: str = Depends(get_current_user)):
    return {"username": username}
