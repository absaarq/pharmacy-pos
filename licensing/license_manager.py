"""
licensing/license_manager.py
Two halves:
  - create_license(): OWNER-ONLY. Needs your private key. Signs a
    license tied to one specific computer's hardware ID.
  - verify_license_file(): runs INSIDE the app on the pharmacy's PC.
    Only needs the embedded public key (never the private one) to
    check the signature is genuinely yours, matches this exact
    computer, and hasn't expired. Fully offline -- no internet call,
    no phone-home, ever.
"""
import json
import base64
import os
import shutil
from datetime import date

from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

from licensing.hardware_id import get_hardware_id
from licensing.public_key import EMBEDDED_PUBLIC_KEY_PEM

# Where the active license lives once installed, next to the database.
LICENSE_FILE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "license.lic"
)


def _canonical_payload_bytes(payload: dict) -> bytes:
    """Deterministic byte representation so signing/verifying always
    agree, regardless of dict key order."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def create_license(private_key_path: str, pharmacy_name: str, hardware_id: str,
                    expiry_date_str: str, output_path: str) -> str:
    """
    OWNER-ONLY. Requires private_key.pem, which never ships with the app.
    expiry_date_str: 'YYYY-MM-DD', or the literal string 'PERPETUAL'.
    """
    with open(private_key_path, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)

    payload = {
        "pharmacy_name": pharmacy_name,
        "hardware_id": hardware_id.strip().upper(),
        "expiry_date": expiry_date_str,
        "issued_date": date.today().isoformat(),
    }
    signature = private_key.sign(_canonical_payload_bytes(payload))

    license_data = {
        "payload": payload,
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    with open(output_path, "w") as f:
        json.dump(license_data, f, indent=2)
    return output_path


def verify_license_file(license_path: str = None):
    """
    Runs on the pharmacy's PC, fully offline.
    Returns (is_valid: bool, info: dict|None, error: str|None)
    """
    path = license_path or LICENSE_FILE_PATH
    if not os.path.exists(path):
        return False, None, "No license file found. This copy is not activated."

    try:
        with open(path, "r") as f:
            license_data = json.load(f)
        payload = license_data["payload"]
        signature = base64.b64decode(license_data["signature"])

        public_key = serialization.load_pem_public_key(EMBEDDED_PUBLIC_KEY_PEM.encode("utf-8"))
        public_key.verify(signature, _canonical_payload_bytes(payload))
    except InvalidSignature:
        return False, None, "License signature is invalid -- this file was tampered with or is not genuine."
    except (KeyError, ValueError, json.JSONDecodeError):
        return False, None, "License file is corrupted or in the wrong format."
    except Exception as e:
        return False, None, f"Could not read license file: {e}"

    current_hw_id = get_hardware_id()
    if payload["hardware_id"] != current_hw_id:
        return False, payload, (
            "This license was issued for a different computer.\n"
            f"This PC's ID: {current_hw_id}\n"
            f"License is for: {payload['hardware_id']}"
        )

    if payload["expiry_date"] != "PERPETUAL":
        if date.today().isoformat() > payload["expiry_date"]:
            return False, payload, f"License expired on {payload['expiry_date']}."

    return True, payload, None


def install_license(source_path: str):
    """Copies a received .lic file into place and verifies it immediately."""
    shutil.copy2(source_path, LICENSE_FILE_PATH)
    return verify_license_file()


def deactivate_local_license():
    """Removes the active license from this PC (e.g. before reselling
    the computer, or to force re-activation)."""
    if os.path.exists(LICENSE_FILE_PATH):
        os.remove(LICENSE_FILE_PATH)
