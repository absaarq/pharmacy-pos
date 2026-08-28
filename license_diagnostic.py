#!/usr/bin/env python3
"""
license_diagnostic.py
Run this from your POS folder (with venv activated) to check every
piece of the licensing system and pinpoint exactly what's broken:

    python3 license_diagnostic.py

Paste the FULL output back to Claude -- it tells us precisely which
step is failing instead of guessing.
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("PHARMACY POS - LICENSE DIAGNOSTIC")
print("=" * 60)

# ---- Step 1: cryptography package ----
print("\n[1] Checking 'cryptography' package...")
try:
    import cryptography
    print(f"    OK - cryptography version {cryptography.__version__}")
except ImportError as e:
    print(f"    FAIL - {e}")
    print("    FIX: run 'pip install cryptography' with your venv activated.")
    sys.exit(1)

# ---- Step 2: embedded public key is readable ----
print("\n[2] Checking licensing/public_key.py is valid PEM...")
try:
    from cryptography.hazmat.primitives import serialization
    from licensing.public_key import EMBEDDED_PUBLIC_KEY_PEM
    print("    Raw value:")
    print("    " + repr(EMBEDDED_PUBLIC_KEY_PEM))
    key = serialization.load_pem_public_key(EMBEDDED_PUBLIC_KEY_PEM.encode("utf-8"))
    print("    OK - public key loads correctly.")
except Exception as e:
    print(f"    FAIL - {e}")
    print("    FIX: open licensing/public_key.py and check the EMBEDDED_PUBLIC_KEY_PEM block --")
    print("    it must have exactly 5 dashes on each side of BEGIN/END, and match your public_key.pem exactly.")
    sys.exit(1)

# ---- Step 3: hardware ID is generated and stable ----
print("\n[3] Checking hardware ID generation...")
try:
    from licensing.hardware_id import get_hardware_id
    hwid1 = get_hardware_id()
    hwid2 = get_hardware_id()
    print(f"    This computer's Hardware ID: {hwid1}")
    if hwid1 != hwid2:
        print("    FAIL - hardware ID is NOT stable between calls!")
        sys.exit(1)
    print("    OK - stable within this run.")
except Exception as e:
    print(f"    FAIL - {e}")
    sys.exit(1)

# ---- Step 4: does license.lic exist? ----
print("\n[4] Checking for license.lic...")
license_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "license.lic")
if not os.path.exists(license_path):
    print(f"    NOT FOUND at {license_path}")
    print("    This is expected if you haven't activated yet, or if it's not in this exact folder.")
    print("    FIX: issue a license with license_generator.py, then Import License File in the app.")
    sys.exit(0)
print(f"    Found at {license_path}")

# ---- Step 5: is license.lic valid JSON with the right structure? ----
print("\n[5] Checking license.lic file structure...")
try:
    with open(license_path) as f:
        raw = f.read()
    print("    Raw file content:")
    print("    " + raw.replace("\n", "\n    "))
    data = json.loads(raw)
    payload = data["payload"]
    signature = data["signature"]
    print("    OK - valid JSON with payload + signature.")
except Exception as e:
    print(f"    FAIL - {e}")
    print("    FIX: this license.lic is corrupted or malformed -- regenerate it with license_generator.py.")
    sys.exit(1)

# ---- Step 6: does the hardware ID in the license match THIS computer? ----
print("\n[6] Checking hardware ID match...")
print(f"    License is issued for: {payload['hardware_id']}")
print(f"    This computer's ID is: {hwid1}")
if payload["hardware_id"] != hwid1:
    print("    FAIL - MISMATCH. This license will never activate on this computer.")
    print("    FIX: re-run license_generator.py issue with --hardware-id \"" + hwid1 + "\"")
else:
    print("    OK - matches.")

# ---- Step 7: expiry check ----
print("\n[7] Checking expiry...")
from datetime import date
if payload["expiry_date"] == "PERPETUAL":
    print("    OK - perpetual license, never expires.")
elif date.today().isoformat() > payload["expiry_date"]:
    print(f"    FAIL - expired on {payload['expiry_date']} (today is {date.today().isoformat()})")
else:
    print(f"    OK - valid until {payload['expiry_date']}.")

# ---- Step 8: full signature verification (the real test) ----
print("\n[8] Verifying signature against embedded public key...")
try:
    from licensing.license_manager import verify_license_file
    is_valid, info, error = verify_license_file()
    print(f"    is_valid = {is_valid}")
    print(f"    info     = {info}")
    print(f"    error    = {error}")
    if is_valid:
        print("\n" + "=" * 60)
        print("RESULT: License is VALID. The app should let you log in.")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print(f"RESULT: License is INVALID. Reason: {error}")
        print("=" * 60)
except Exception as e:
    print(f"    FAIL - unexpected error during verification: {e}")
    import traceback
    traceback.print_exc()
