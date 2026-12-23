"""Create the local demo users, a developer signing key and two demo devices.

    python -m scripts.seed

Demo passwords are for LOCAL USE ONLY. The developer's private key is written to keys/ (git-ignored).
"""
from pathlib import Path

from backend import user_service
from backend.config import BASE_DIR
from backend.database import SessionLocal, init_db
from crypto import signature_service
from models.database_models import Device

DEMO_PASSWORD = "Demo-Passw0rd-Change-Me!"
USERS = [("alice", "developer"), ("bob", "approver"), ("carol", "app_user"), ("erin", "app_user"), ("dave", "auditor")]


def main() -> None:
    init_db()
    keys_dir = BASE_DIR / "keys"
    keys_dir.mkdir(exist_ok=True)
    with SessionLocal() as db:
        for name, role in USERS:
            if user_service.get_by_username(db, name):
                print(f"exists   {name} ({role})")
                continue
            user_service.create_user(db, name, f"{name}@example.test", DEMO_PASSWORD, role)
            print(f"created  {name} ({role})")
            if role == "developer":
                private_pem, public_pem = signature_service.generate_keypair()
                key_file = keys_dir / f"{name}_private.pem"
                key_file.write_text(private_pem)
                try:
                    key_file.chmod(0o600)
                except OSError:
                    pass
                fp = user_service.set_public_key(db, user_service.get_by_username(db, name), public_pem)
                print(f"         trusted key registered, fingerprint {fp[:16]}…  private key: {key_file}")
            if role == "app_user":
                user = user_service.get_by_username(db, name)
                db.add(Device(owner_id=user.id, name=f"{name}-phone", installed_version="1.0.0"))
                db.commit()
    print(f"\nDemo password for every account: {DEMO_PASSWORD}")
    print("Approver 'bob' must enrol MFA first: POST /auth/mfa/enroll then /auth/mfa/confirm.")


if __name__ == "__main__":
    main()
