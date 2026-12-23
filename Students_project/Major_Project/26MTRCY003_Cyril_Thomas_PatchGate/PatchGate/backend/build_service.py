
import hashlib
import os
from functools import lru_cache
from pathlib import Path
from typing import Tuple

from azure.identity import AzureCliCredential, DefaultAzureCredential, ManagedIdentityCredential
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.storage.blob import BlobServiceClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.database_models import Build

from .config import settings
from .policy_engine import REJECTED, parse_version


def get_current_version(db: Session) -> str:
    """Highest version already submitted and not rejected."""
    best = parse_version(settings.baseline_version) or (0, 0, 0)
    for (version,) in db.execute(
        select(Build.version).where(Build.status != REJECTED)
    ):
        parsed = parse_version(version)
        if parsed and parsed > best:
            best = parsed
    return ".".join(map(str, best))


@lru_cache(maxsize=1)
def _blob_container():
    """Create an authenticated Azure Blob container client on first use."""
    if not settings.azure_storage_account_url:
        raise RuntimeError("Azure Blob Storage account URL is not configured.")

    auth_mode = os.environ.get("PATCHGATE_AZURE_AUTH", "default").strip().lower()

    if auth_mode == "cli":
        credential = AzureCliCredential()
    elif auth_mode == "managed_identity":
        credential = ManagedIdentityCredential()
    else:
        credential = DefaultAzureCredential()

    service = BlobServiceClient(
        account_url=settings.azure_storage_account_url,
        credential=credential,
    )
    return service.get_container_client(settings.azure_storage_container)


def _is_azure() -> bool:
    backend = settings.storage_backend
    if backend not in ("local", "azure_blob"):
        raise RuntimeError("Unsupported artifact storage backend.")
    return backend == "azure_blob"


def artifact_path(storage_name: str) -> Path:
    return settings.storage_dir / storage_name


def store_artifact(sha256_hex: str, data: bytes) -> Tuple[str, bool]:
    """Store an artifact under its SHA-256 content-addressed name."""
    if hashlib.sha256(data).hexdigest() != sha256_hex:
        raise ValueError("Artifact SHA-256 does not match its content.")

    name = f"{sha256_hex}.bin"

    if _is_azure():
        blob = _blob_container().get_blob_client(name)
        try:
            blob.upload_blob(data, overwrite=False)
            return name, True
        except ResourceExistsError:
            return name, False

    path = artifact_path(name)
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return name, False

    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return name, True


def remove_artifact(storage_name: str) -> None:
    if _is_azure():
        try:
            _blob_container().delete_blob(storage_name)
        except ResourceNotFoundError:
            pass
        return

    artifact_path(storage_name).unlink(missing_ok=True)


def artifact_intact(build: Build) -> bool:
    """Re-hash stored bytes and compare with the signed database digest."""
    try:
        if _is_azure():
            data = _blob_container().download_blob(build.storage_name).readall()
        else:
            data = artifact_path(build.storage_name).read_bytes()
    except (OSError, ResourceNotFoundError):
        return False

    return hashlib.sha256(data).hexdigest() == build.sha256


def rollout_bucket(build_id: int, device_id: int) -> int:
    """Stable 0-99 bucket so a percentage always selects the same devices."""
    digest = hashlib.sha256(f"{build_id}:{device_id}".encode()).hexdigest()
    return int(digest[:8], 16) % 100
