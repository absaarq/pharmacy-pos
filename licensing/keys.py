"""
licensing/keys.py
Generates your personal signing key pair. Run this ONCE, on your own
machine, using license_generator.py (the owner-only CLI tool at the
project root -- NOT part of the app that gets shipped to pharmacies).

private_key.pem -> YOU keep this, forever, somewhere safe (and backed
                    up -- if you lose it, you can no longer issue new
                    licenses, though existing activated copies keep
                    working). NEVER put this in the app you distribute.

public_key.pem  -> gets baked into the app itself (licensing/public_key.py)
                    so every copy you ship can verify a license was
                    signed by you, without ever needing the internet.
"""
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization


def generate_keypair(private_key_path: str, public_key_path: str):
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    with open(private_key_path, "wb") as f:
        f.write(private_bytes)
    with open(public_key_path, "wb") as f:
        f.write(public_bytes)
