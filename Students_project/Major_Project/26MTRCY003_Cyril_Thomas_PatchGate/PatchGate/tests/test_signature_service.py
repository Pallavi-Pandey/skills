from crypto import signature_service as s

ART = b"simulated build contents"


def keys():
    return s.generate_keypair()


def test_keypair_generation():
    priv, pub = keys()
    assert "PRIVATE KEY" in priv and "PUBLIC KEY" in pub
    assert s.public_key_fingerprint(pub) == s.public_key_fingerprint(pub)


def test_sha256_hashing():
    assert s.sha256_hex(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_valid_signature_accepted():
    priv, pub = keys()
    sig = s.sign_build(priv, ART, "1.1.0", "alice")["signature"]
    assert s.verify_build(pub, ART, "1.1.0", "alice", sig)


def test_modified_artifact_rejected():
    priv, pub = keys()
    sig = s.sign_build(priv, ART, "1.1.0", "alice")["signature"]
    assert not s.verify_build(pub, ART + b"!", "1.1.0", "alice", sig)


def test_modified_version_rejected():
    priv, pub = keys()
    sig = s.sign_build(priv, ART, "1.1.0", "alice")["signature"]
    assert not s.verify_build(pub, ART, "9.9.9", "alice", sig)


def test_wrong_public_key_rejected():
    priv, _ = keys()
    _, other_pub = keys()
    sig = s.sign_build(priv, ART, "1.1.0", "alice")["signature"]
    assert not s.verify_build(other_pub, ART, "1.1.0", "alice", sig)


def test_different_developer_rejected():
    priv, pub = keys()
    sig = s.sign_build(priv, ART, "1.1.0", "alice")["signature"]
    assert not s.verify_build(pub, ART, "1.1.0", "mallory", sig)


def test_garbage_signature_never_raises():
    _, pub = keys()
    for bad in ("", "not base64!!", "AAAA", "A" * 200):
        assert s.verify_build(pub, ART, "1.1.0", "alice", bad) is False
