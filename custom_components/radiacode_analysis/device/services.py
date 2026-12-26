import voluptuous as vol

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)

from .const import ATTR_ACCUMULATED, CONF_ADDRESS, DOMAIN, SERVICE_GET_SPECTRUM
from ..i18n import LocalizedError
from .coordinator import RadiaCodeCoordinator
from .errors import run_action


@callback
def async_setup_services(hass: HomeAssistant) -> None:

    async def _handle_get_spectrum(call: ServiceCall) -> ServiceResponse:
        coordinators: dict[str, RadiaCodeCoordinator] = hass.data.get(DOMAIN, {})
        address = call.data.get(CONF_ADDRESS)
        matches = []
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            coordinator = coordinators.get(entry.entry_id)
            if coordinator is not None and (
                address is None or coordinator.address == address.upper()
            ):
                matches.append(coordinator)

        if not matches:
            raise LocalizedError("err.dev_none")
        if len(matches) > 1:
            raise LocalizedError("err.dev_multiple")

        spectrum = await run_action(matches[0], matches[0].async_get_spectrum(
            accumulated=call.data.get(ATTR_ACCUMULATED, False)
        ), "spectrum")

        return {
            "duration_s": spectrum.duration_s,
            "channel_count": len(spectrum.counts),
            "total_counts": sum(spectrum.counts),
            "calibration": {
                "a0": spectrum.a0,
                "a1": spectrum.a1,
                "a2": spectrum.a2,
            },
            "truncated": spectrum.truncated,
            "channels": spectrum.counts,
        }

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_SPECTRUM,
        _handle_get_spectrum,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_ACCUMULATED, default=False): bool,
                vol.Optional(CONF_ADDRESS): str,
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
