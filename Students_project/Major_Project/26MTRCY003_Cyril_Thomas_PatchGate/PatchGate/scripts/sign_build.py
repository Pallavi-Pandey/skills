"""Developer tool: sign a build and print the JSON body for POST /builds.

    python -m scripts.sign_build --key keys/alice_private.pem --developer alice \
        --version 1.1.0 --artifact build.bin > upload.json
"""
import argparse
import base64
import json
from pathlib import Path

from crypto import signature_service


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--key", required=True, help="Ed25519 private key (PEM)")
    p.add_argument("--developer", required=True, help="your PatchGate username")
    p.add_argument("--version", required=True)
    p.add_argument("--artifact", required=True)
    a = p.parse_args()
    artifact = Path(a.artifact).read_bytes()
    signed = signature_service.sign_build(Path(a.key).read_text(), artifact, a.version, a.developer)
    print(json.dumps({"version": a.version, "artifact_b64": base64.b64encode(artifact).decode(), "signature": signed["signature"]}))


if __name__ == "__main__":
    main()
