"""Ed25519 build signing and verification (SHA-256 over the artifact, canonical JSON metadata)."""
import base64
import hashlib
import json
from typing import Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def generate_keypair() -> Tuple[str, str]:
    """Return (private_pem, public_pem). Private key is unencrypted PKCS8: store it safely."""
    private = Ed25519PrivateKey.generate()
    private_pem = private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = private.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return private_pem, public_pem


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_metadata(version: str, artifact_sha256: str, developer: str) -> bytes:
    """The exact bytes that get signed. Binds version, artifact hash and developer identity."""
    return json.dumps(
        {"artifact_sha256": artifact_sha256, "developer": developer, "version": version},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _load_private(pem: str) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(pem.encode(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("not an Ed25519 private key")
    return key


def validate_public_key(pem: str) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(pem.encode())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("not an Ed25519 public key")
    return key


def public_key_fingerprint(pem: str) -> str:
    der = validate_public_key(pem).public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(der).hexdigest()


def sign_bytes(private_pem: str, message: bytes) -> str:
    return base64.b64encode(_load_private(private_pem).sign(message)).decode()


def verify_bytes(public_pem: str, message: bytes, signature_b64: str) -> bool:
    """Never raises: any failure (bad key, bad base64, bad signature) is simply 'not valid'."""
    try:
        signature = base64.b64decode(signature_b64, validate=True)
        validate_public_key(public_pem).verify(signature, message)
        return True
    except Exception:
        return False


def sign_build(private_pem: str, artifact: bytes, version: str, developer: str) -> dict:
    digest = sha256_hex(artifact)
    signature = sign_bytes(private_pem, canonical_metadata(version, digest, developer))
    return {"sha256": digest, "signature": signature}


def verify_build(public_pem: str, artifact: bytes, version: str, developer: str, signature_b64: str) -> bool:
    message = canonical_metadata(version, sha256_hex(artifact), developer)
    return verify_bytes(public_pem, message, signature_b64)
