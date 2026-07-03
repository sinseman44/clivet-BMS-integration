"""Coordinator used to poll the Clivet Modbus device."""
from __future__ import annotations
from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import (
    DOMAIN,
)

from .clivet.device import WaterHeater

_LOGGER = logging.getLogger(__name__)

class WaterHeaterCoordinator(DataUpdateCoordinator):
    """Coordinate periodic state refreshes for Clivet entities."""

    def __init__(self,
                    hass: HomeAssistant, 
                    device: WaterHeater,
                    update_interval: int,
                ) -> None:
        """Initialize the coordinator.

        Args:
            hass: Home Assistant runtime instance.
            device: Clivet water heater client used as the polling backend.
            update_interval: Polling interval in seconds, configured by the user.
        """
        self._device = device
        super().__init__(
            hass,
            _LOGGER,
            # Name of the data. For logging purposes.
            name=DOMAIN,
            update_method=self._async_update_data,
            # Polling interval. Will only be polled if there are subscribers.
            update_interval=timedelta(seconds=update_interval),
        )

    async def _async_update_data(self) -> dict:
        """Fetch the latest device state.

        Returns:
            Dictionary of normalized water heater values consumed by entities.

        Raises:
            UpdateFailed: When the Modbus client raises an exception or returns
                no state payload.
        """
        try:
            data = await self._device.async_update()
        except Exception as err:
            raise UpdateFailed(
                f"Error communicating with Clivet water heater: {err}"
            ) from err

        if not data:
            raise UpdateFailed("Clivet water heater returned no update data")

        return data
