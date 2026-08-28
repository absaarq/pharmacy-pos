"""
licensing/public_key.py

*** THIS IS A TEST/DEMO KEY. DO NOT USE IT IN THE VERSION YOU SELL. ***

Because I (the AI assistant) generated this key pair to make the
licensing system testable end-to-end, I have technically "seen" the
private key -- which defeats the entire purpose of you being the only
one who can issue licenses. Before you distribute this app to a real
pharmacy, you MUST:

  1. Run:  python3 license_generator.py generate-keys
     (on YOUR machine -- this overwrites private_key.pem/public_key.pem
     with a brand new pair that only you have ever seen)

  2. Copy the new contents of public_key.pem into EMBEDDED_PUBLIC_KEY_PEM
     below, replacing the test key.

  3. Rebuild the app (build_mac.sh / the GitHub Actions Windows build)
     so the new public key is baked into the distributed copies.

  4. Keep the new private_key.pem somewhere safe and backed up -- it's
     the only thing that can ever issue a valid license again. If you
     lose it, already-activated copies keep working, but you can never
     issue a new one.

Until you do this, treat every license issued with the test key as
insecure -- fine for your own testing, not for a customer.
"""

EMBEDDED_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAY2xb2fRea1M9AJGrJL2K96+udIFAffUSmWQz2qBtoiw=
-----END PUBLIC KEY-----
"""
