""" for Coordinator integration. """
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
    """ clivet coordinator """

    def __init__(self,
                    hass: HomeAssistant, 
                    device: WaterHeater,
                    update_interval: int,
                ) -> None:
        """ Class constructor """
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
        """Fetch data from the Clivet water heater."""
        try:
            data = await self._device.async_update()
        except Exception as err:
            raise UpdateFailed(
                f"Error communicating with Clivet water heater: {err}"
            ) from err

        if not data:
            raise UpdateFailed("Clivet water heater returned no update data")

        return data
