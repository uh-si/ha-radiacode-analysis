import importlib.util
import sys
from pathlib import Path

import pytest

_PROTOCOL_PATH = (
    Path(__file__).resolve().parents[2]
    / "custom_components"
    / "radiacode_analysis"
    / "device"
    / "radiacode_ble"
    / "protocol.py"
)


@pytest.fixture(scope="session")
def protocol():
    spec = importlib.util.spec_from_file_location("radiacode_protocol", _PROTOCOL_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["radiacode_protocol"] = module
    spec.loader.exec_module(module)
    return module
