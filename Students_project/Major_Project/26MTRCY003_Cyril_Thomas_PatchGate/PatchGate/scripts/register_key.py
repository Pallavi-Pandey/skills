"""Administrator tool: register (or rotate) a developer's trusted Ed25519 public key.

    python -m scripts.register_key alice path/to/alice_public.pem

Trust is anchored out-of-band on purpose: the API offers no way to register a signing key.
"""
import sys
from pathlib import Path

from backend import user_service
from backend.database import SessionLocal, init_db


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    username, pem_path = sys.argv[1], Path(sys.argv[2])
    init_db()
    with SessionLocal() as db:
        user = user_service.get_by_username(db, username)
        if user is None or user.role != "developer":
            sys.exit(f"'{username}' is not a developer account")
        fp = user_service.set_public_key(db, user, pem_path.read_text())
    print(f"Registered key for {username}. Fingerprint: {fp}")


if __name__ == "__main__":
    main()
