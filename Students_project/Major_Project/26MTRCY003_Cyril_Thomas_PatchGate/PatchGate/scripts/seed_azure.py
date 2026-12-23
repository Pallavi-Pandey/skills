
"""Safely seed PatchGate demo data into Azure SQL."""

from scripts.seed import DEMO_PASSWORD
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from sqlalchemy import select

from backend import user_service
from backend.config import BASE_DIR
from backend.database import SessionLocal, engine, init_db
from crypto import signature_service
from models.database_models import Device


USERS = [
    ("alice", "developer"),
    ("bob", "approver"),
    ("carol", "app_user"),
    ("erin", "app_user"),
    ("dave", "auditor"),
]


def main():
    if engine.dialect.name != "mssql":
        raise RuntimeError(
            "Refusing to seed: Azure SQL (mssql) is not selected."
        )

    private_key_path = BASE_DIR / "keys" / "alice_private.pem"

    if not private_key_path.is_file():
        raise FileNotFoundError("Alice's existing private key was not found.")

    private_pem = private_key_path.read_text(encoding="utf-8")
    private_key = serialization.load_pem_private_key(
        private_pem.encode(),
        password=None,
    )

    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    fingerprint = signature_service.public_key_fingerprint(public_pem)

    password = DEMO_PASSWORD

    if len(password) < 12:
        raise ValueError("Configured demo password is too short.")

    init_db()

    with SessionLocal() as db:
        for username, role in USERS:
            user = user_service.get_by_username(db, username)

            if user is None:
                user = user_service.create_user(
                    db, username, f"{username}@example.test",
                    password, role
                )
                print(f"Created: {username} ({role})")
            else:
                if user.role != role:
                    raise RuntimeError(
                        f"Role mismatch for existing account: {username}"
                    )
                print(f"Already exists: {username} ({role})")

            if username == "alice":
                if user.public_key_pem:
                    existing_fp = signature_service.public_key_fingerprint(
                        user.public_key_pem
                    )
                    if existing_fp != fingerprint:
                        raise RuntimeError(
                            "Azure Alice key differs from the existing local key. "
                            "No replacement was made."
                        )
                    print("Alice's existing signing key matches.")
                else:
                    user_service.set_public_key(db, user, public_pem)
                    print("Registered Alice's existing public key.")

            if role == "app_user":
                device_name = f"{username}-phone"
                existing_device = db.execute(
                    select(Device).where(
                        Device.owner_id == user.id,
                        Device.name == device_name,
                    )
                ).scalar_one_or_none()

                if existing_device is None:
                    db.add(
                        Device(
                            owner_id=user.id,
                            name=device_name,
                            installed_version="1.0.0",
                        )
                    )
                    db.commit()
                    print(f"Created device: {device_name}")
                else:
                    print(f"Device already exists: {device_name}")

    print("Azure demo seeding completed.")
    print("Alice public-key fingerprint:", fingerprint)


if __name__ == "__main__":
    main()
