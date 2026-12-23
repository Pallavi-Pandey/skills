"""Central configuration. Fails closed: the app refuses to start without real secrets."""
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet

BASE_DIR = Path(__file__).resolve().parent.parent


class ConfigError(RuntimeError):
    pass


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or value.startswith("change-me"):
        raise ConfigError(f"{name} is not set. Copy .env.example to .env and generate a real value.")
    return value


@dataclass(frozen=True)
class Settings:
    secret_key: str
    mfa_encryption_key: str
    database_url: str
    storage_dir: Path
    storage_backend: str = "local"
    azure_storage_account_url: str = ""
    azure_storage_container: str = "patchgate-builds"
    baseline_version: str = "1.0.0"
    access_token_minutes: int = 15
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "patchgate"
    max_artifact_bytes: int = 5 * 1024 * 1024
    max_failed_attempts: int = 5
    lockout_minutes: int = 15
    min_password_length: int = 12


def load_settings() -> Settings:
    secret = _required("PATCHGATE_SECRET_KEY")
    if len(secret) < 32:
        raise ConfigError("PATCHGATE_SECRET_KEY must be at least 32 characters.")
    mfa_key = _required("PATCHGATE_MFA_ENCRYPTION_KEY")
    try:
        Fernet(mfa_key.encode())
    except Exception as exc:
        raise ConfigError("PATCHGATE_MFA_ENCRYPTION_KEY is not a valid Fernet key.") from exc
    return Settings(
        secret_key=secret,
        mfa_encryption_key=mfa_key,
        database_url=os.environ.get("PATCHGATE_DATABASE_URL", f"sqlite:///{BASE_DIR / 'patchgate.db'}"),
        storage_dir=Path(os.environ.get("PATCHGATE_STORAGE_DIR", str(BASE_DIR / "storage" / "builds"))),
        storage_backend=os.environ.get("PATCHGATE_STORAGE_BACKEND", "local").strip().lower(),
        azure_storage_account_url=os.environ.get("PATCHGATE_AZURE_STORAGE_ACCOUNT_URL", "").strip(),
        azure_storage_container=os.environ.get("PATCHGATE_AZURE_STORAGE_CONTAINER", "patchgate-builds").strip(),
        baseline_version=os.environ.get("PATCHGATE_BASELINE_VERSION", "1.0.0"),
    )


settings = load_settings()
