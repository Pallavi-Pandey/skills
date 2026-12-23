"""User management, credential checks, lockout and TOTP MFA."""
import hmac
import re
import time
from datetime import timedelta
from typing import Optional

import pyotp
from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.orm import Session

from crypto import signature_service
from models.database_models import User

from . import auth
from .config import settings
from .database import utcnow
from .policy_engine import MFA_REQUIRED_ROLES, ROLES

_fernet = Fernet(settings.mfa_encryption_key.encode())
_USERNAME_RE = re.compile(r"[A-Za-z0-9_.-]{3,64}")
TOTP_PERIOD = 30


def _now() -> float:
    """Clock hook (tests replace this to move through TOTP windows)."""
    return time.time()


class AuthFailure(Exception):
    def __init__(self, code: str, status: int, message: str):
        super().__init__(message)
        self.code, self.status, self.message = code, status, message


# ---- account management ------------------------------------------------------
def get_by_username(db: Session, username: str) -> Optional[User]:
    return db.execute(select(User).where(User.username == username)).scalar_one_or_none()


def create_user(db: Session, username: str, email: str, password: str, role: str) -> User:
    if role not in ROLES:
        raise ValueError(f"role must be one of {sorted(ROLES)}")
    if not _USERNAME_RE.fullmatch(username):
        raise ValueError("username must be 3-64 characters of letters, digits, . _ -")
    if len(password) < settings.min_password_length:
        raise ValueError(f"password must be at least {settings.min_password_length} characters")
    if get_by_username(db, username):
        raise ValueError("username already exists")
    user = User(username=username, email=email, password_hash=auth.hash_password(password), role=role)
    db.add(user)
    db.commit()
    return user


def set_public_key(db: Session, user: User, public_pem: str) -> str:
    """Register a trusted Ed25519 public key (done out-of-band by an administrator)."""
    signature_service.validate_public_key(public_pem)  # raises on invalid key
    user.public_key_pem = public_pem
    db.commit()
    return signature_service.public_key_fingerprint(public_pem)


# ---- lockout -----------------------------------------------------------------
def _register_failure(db: Session, user: User) -> None:
    user.failed_attempts += 1
    if user.failed_attempts >= settings.max_failed_attempts:
        user.locked_until = utcnow() + timedelta(minutes=settings.lockout_minutes)
        user.failed_attempts = 0
    db.commit()


def reset_failures(db: Session, user: User) -> None:
    if user.failed_attempts or user.locked_until:
        user.failed_attempts = 0
        user.locked_until = None
        db.commit()


# ---- password ----------------------------------------------------------------
def verify_credentials(db: Session, username: str, password: str) -> User:
    user = get_by_username(db, username)
    if user is None:
        auth.verify_password(password, auth.DUMMY_HASH)  # equalise timing
        raise AuthFailure("BAD_CREDENTIALS", 401, "Invalid credentials")
    if user.locked_until and user.locked_until > utcnow():
        raise AuthFailure("ACCOUNT_LOCKED", 429, "Too many failed attempts; try again later")
    if not auth.verify_password(password, user.password_hash):
        _register_failure(db, user)
        raise AuthFailure("BAD_CREDENTIALS", 401, "Invalid credentials")
    if not user.is_active:
        raise AuthFailure("ACCOUNT_INACTIVE", 403, "Account is disabled")
    return user


# ---- MFA (TOTP) --------------------------------------------------------------
def _secret(user: User) -> str:
    return _fernet.decrypt(user.mfa_secret.encode()).decode()


def begin_mfa_enrollment(db: Session, user: User) -> dict:
    if user.role not in MFA_REQUIRED_ROLES:
        raise AuthFailure("MFA_NOT_APPLICABLE", 400, "MFA is not required for this role")
    if user.mfa_enabled:
        # Prevents someone who merely knows the password from replacing the authenticator.
        raise AuthFailure("MFA_ALREADY_ENABLED", 409, "MFA is already enabled")
    secret = pyotp.random_base32()
    user.mfa_secret = _fernet.encrypt(secret.encode()).decode()
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name="PatchGate")
    return {"secret": secret, "provisioning_uri": uri}


def _check_otp(user: User, otp: str) -> Optional[int]:
    """Return the matched time-step if valid and not replayed, else None."""
    if not user.mfa_secret or not re.fullmatch(r"\d{6}", otp or ""):
        return None
    totp = pyotp.TOTP(_secret(user))
    current = int(_now()) // TOTP_PERIOD
    matched = None
    for offset in (-1, 0, 1):  # +/- one window of clock drift
        step = current + offset
        if hmac.compare_digest(totp.at(step * TOTP_PERIOD), otp) and step > user.last_totp_step:
            matched = step
    return matched


def verify_otp(db: Session, user: User, otp: str) -> None:
    step = _check_otp(user, otp)
    if step is None:
        _register_failure(db, user)
        raise AuthFailure("BAD_OTP", 401, "Invalid or already-used one-time code")
    user.last_totp_step = step  # a code can be used once
    db.commit()


def confirm_mfa_enrollment(db: Session, user: User, otp: str) -> None:
    if user.mfa_enabled:
        raise AuthFailure("MFA_ALREADY_ENABLED", 409, "MFA is already enabled")
    if not user.mfa_secret:
        raise AuthFailure("MFA_NOT_STARTED", 400, "Start enrollment first")
    verify_otp(db, user, otp)
    user.mfa_enabled = True
    db.commit()
