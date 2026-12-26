import importlib.util
import os
import sys
import pytest

if importlib.util.find_spec("pytest_homeassistant") is None:
    pytest_plugins = ["pytest_homeassistant_custom_component"]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.append(HERE)


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir):
    return hass_tmp_config_dir


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    import custom_components
    p = os.path.join(HERE, "custom_components")
    if p not in custom_components.__path__:
        custom_components.__path__.insert(0, p)
    yield


@pytest.fixture(autouse=True)
def fake_bluetooth(hass):
    from unittest.mock import patch

    import rc
    from homeassistant.components import bluetooth
    from custom_components.radiacode_analysis.device.coordinator import RadiaCodeCoordinator
    rc.PENDING.clear()
    rc.GET.clear()
    hass.config.components.update({"bluetooth", "bluetooth_adapters"})
    with patch.object(bluetooth, "async_register_callback", return_value=lambda: None), \
            patch.object(bluetooth, "async_ble_device_from_address", return_value=None), \
            patch.object(bluetooth, "async_last_service_info", return_value=None), \
            patch.object(bluetooth, "async_discovered_service_info", return_value=[]), \
            patch("custom_components.radiacode_analysis.config_flow.async_discovered_service_info", return_value=[]), \
            patch.object(RadiaCodeCoordinator, "async_start_discovery", rc.start), \
            patch.object(RadiaCodeCoordinator, "async_get_spectrum", rc.fake_get_spectrum):
        yield
