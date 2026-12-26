from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from homeassistant.helpers.update_coordinator import UpdateFailed

from ..i18n import LocalizedError


async def run_action(coordinator: Any, action: Awaitable, kind: str) -> Any:
    try:
        return await action
    except UpdateFailed as err:
        if coordinator.user_disconnected:
            raise LocalizedError("err.dev_disconnected") from err
        if not coordinator.is_ble_connected:
            raise LocalizedError("err.dev_not_connected") from err
        raise LocalizedError(f"err.dev_{kind}") from err
