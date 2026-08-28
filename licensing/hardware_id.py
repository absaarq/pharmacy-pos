"""
licensing/hardware_id.py
Generates a fingerprint identifying THIS specific computer, so a
license file issued for one PC can't just be copied onto another one.

IMPORTANT DESIGN NOTE: uuid.getnode() (Python's usual "get the MAC
address" function) is NOT reliable enough on its own -- on machines
without a real, consistently-detected network adapter (some VMs,
some minimal environments, Wi-Fi MAC randomization on modern OSes),
it silently falls back to a RANDOM number generated fresh on every
single call, which would make the hardware ID change between runs
and break every license. That defeats the entire point.

So instead we try, in order:
  1. A genuine, stable OS-level hardware identifier:
       - Windows: the motherboard UUID (via `wmic csproduct get uuid`)
       - macOS:   the hardware UUID (via `ioreg`)
       - Linux:   /etc/machine-id
  2. If none of those are available, fall back to a random ID that we
     generate ONCE and then store permanently in a hidden file next
     to the app -- so it's stable across every future run on this
     machine, even though it's not tied to physical hardware. This is
     the same fallback strategy many commercial offline-licensed
     apps use.
"""
import platform
import subprocess
import hashlib
import os
import uuid

_FALLBACK_ID_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".device_id"
)


def _try_windows_uuid():
    try:
        output = subprocess.check_output(
            ["wmic", "csproduct", "get", "uuid"], stderr=subprocess.DEVNULL, timeout=5
        ).decode(errors="ignore")
        lines = [l.strip() for l in output.splitlines() if l.strip() and "UUID" not in l]
        return lines[0] if lines else None
    except Exception:
        return None


def _try_mac_uuid():
    try:
        output = subprocess.check_output(
            ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], stderr=subprocess.DEVNULL, timeout=5
        ).decode(errors="ignore")
        for line in output.splitlines():
            if "IOPlatformUUID" in line:
                return line.split('"')[-2]
        return None
    except Exception:
        return None


def _try_linux_machine_id():
    for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(path) as f:
                value = f.read().strip()
                if value:
                    return value
        except Exception:
            continue
    return None


def _get_or_create_fallback_id():
    """Last resort: a random ID generated once and persisted forever
    in a hidden file next to the app, so it survives future runs."""
    if os.path.exists(_FALLBACK_ID_FILE):
        with open(_FALLBACK_ID_FILE) as f:
            existing = f.read().strip()
            if existing:
                return existing
    new_id = str(uuid.uuid4())
    try:
        with open(_FALLBACK_ID_FILE, "w") as f:
            f.write(new_id)
    except Exception:
        pass  # if we can't even write the fallback file, we'll just regenerate each run
    return new_id


def get_hardware_id() -> str:
    system = platform.system()
    raw_id = None

    if system == "Windows":
        raw_id = _try_windows_uuid()
    elif system == "Darwin":
        raw_id = _try_mac_uuid()
    elif system == "Linux":
        raw_id = _try_linux_machine_id()

    if not raw_id:
        raw_id = _get_or_create_fallback_id()

    digest = hashlib.sha256(raw_id.encode("utf-8")).hexdigest().upper()
    short = digest[:16]
    return "-".join(short[i:i+4] for i in range(0, 16, 4))
