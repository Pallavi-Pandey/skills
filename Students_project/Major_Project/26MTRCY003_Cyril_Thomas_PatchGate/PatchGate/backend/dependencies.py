from dataclasses import dataclass
from typing import Iterator, Optional

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from models.database_models import User

from . import auth
from .database import SessionLocal

_bearer = HTTPBearer(auto_error=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@dataclass
class Identity:
    user: Optional[User] = None
    error: Optional[str] = None
    mfa_verified: bool = False
    token_tampered: bool = False


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def get_identity(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer), db: Session = Depends(get_db)
) -> Identity:
    """Resolve the caller. Never trusts token claims for authorization: role/active state come from the DB."""
    if creds is None:
        return Identity(error="Missing bearer token")
    try:
        claims = auth.decode_access_token(creds.credentials)
        user = db.get(User, int(claims["sub"]))
    except jwt.ExpiredSignatureError:
        return Identity(error="Token expired")
    except (jwt.PyJWTError, ValueError, KeyError):
        return Identity(error="Invalid token")
    if user is None:
        return Identity(error="Unknown user")
    return Identity(
        user=user,
        mfa_verified=bool(claims.get("mfa")) and user.mfa_enabled,
        token_tampered=claims.get("role") != user.role,
    )
