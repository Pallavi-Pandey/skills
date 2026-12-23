"""Independent, fast unit checks for cryptographic invariants."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import secrets
import pytest
from cryptography.exceptions import InvalidTag
from security import encrypt_file, decrypt_file, password_hash, password_matches, issue_token, decode_token
import jwt


def test_unique_file_keys_and_nonce():
    keys={"master":secrets.token_bytes(32)}
    n,c,wn,w=encrypt_file(keys,"a",b"same content")
    n2,c2,wn2,w2=encrypt_file(keys,"b",b"same content")
    assert n!=n2 and wn!=wn2 and c!=c2 and w!=w2
    row={"id":"a","nonce":n,"ciphertext":c,"wrap_nonce":wn,"wrapped_key":w}
    assert decrypt_file(keys,row)==b"same content"
    row["id"]="b"
    with pytest.raises(InvalidTag):
        decrypt_file(keys,row)


def test_corrupt_ciphertext():
    keys={"master":secrets.token_bytes(32)}
    n,c,wn,w=encrypt_file(keys,"a",b"content")
    row={"id":"a","nonce":n,"ciphertext":c[:-1]+bytes([c[-1]^1]),"wrap_nonce":wn,"wrapped_key":w}
    with pytest.raises(InvalidTag):
        decrypt_file(keys,row)


def test_bcrypt_hashes_are_salted():
    a=password_hash("synthetic-password")
    b=password_hash("synthetic-password")
    assert a!=b and password_matches("synthetic-password",a)
    assert not password_matches("incorrect",a)


def test_jwt_expiration():
    keys={"jwt":secrets.token_bytes(32)}
    user={"id":1,"token_version":0}
    valid=issue_token(keys,user)
    assert decode_token(keys,valid)["sub"]=="1"
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(keys,issue_token(keys,user,ttl=-1))
