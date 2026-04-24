from fastapi import Cookie, HTTPException
from jose import JWTError, jwt

from backend.config import JWT_ALGORITHM, JWT_SECRET


def get_current_user(auth_token: str | None = Cookie(default=None)) -> str:
    if not auth_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(auth_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username: str = payload["sub"]
    except (JWTError, KeyError):
        raise HTTPException(status_code=401, detail="Invalid token")
    return username
