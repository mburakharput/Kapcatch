"""Protocol metadata regression check; source files are authoritative only in JSON."""
import json
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"native-messaging"))
from bridge_contract import load_bridge_contract, BRIDGE_PROTOCOL_VERSION
import native_host

class BridgeContractTests(unittest.TestCase):
    def test_release_and_native_host_use_one_protocol(self):
        contract=load_bridge_contract()
        release=json.loads((ROOT/"RELEASE-INFO.json").read_text(encoding="utf-8"))
        self.assertEqual(contract["protocolVersion"],7)
        self.assertEqual(BRIDGE_PROTOCOL_VERSION,contract["protocolVersion"])
        self.assertEqual(native_host.dispatch({"type":"bridge_info"})["bridge_protocol_version"],7)
        self.assertEqual(release["components"]["nativeProtocol"],7)
        self.assertEqual(release["features"]["videoTools"]["nativeProtocol"],7)

    def test_mismatch_explanation_is_actionable(self):
        contract=load_bridge_contract()
        self.assertEqual(contract["compatibilityError"],
            "Kapcatch eklentisi ve yerel motor sürümleri uyumsuz. Lütfen uygulamayı güncelleyin.")

if __name__=="__main__":
    unittest.main()
