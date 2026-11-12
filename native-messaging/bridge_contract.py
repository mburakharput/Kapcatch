"""Single source of truth for Kapcatch Native Messaging contract.

The same protocol/bridge-contract.json is statically bundled into the
browser extension and included as PyInstaller data for the native host.
"""
import json
import sys
from pathlib import Path

def contract_path():
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / "protocol" / "bridge-contract.json"

def load_bridge_contract():
    data = json.loads(contract_path().read_text(encoding="utf-8"))
    version = data.get("protocolVersion")
    if type(version) is not int or version < 1:
        raise RuntimeError("Native Messaging protokol tanımı geçersiz")
    return data

BRIDGE_CONTRACT = load_bridge_contract()
BRIDGE_PROTOCOL_VERSION = BRIDGE_CONTRACT["protocolVersion"]
BRIDGE_MISMATCH_ERROR = BRIDGE_CONTRACT["compatibilityError"]
