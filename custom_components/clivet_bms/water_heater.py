"""Water heater platform for the Clivet integration."""
# https://github.com/home-assistant/core/tree/master/homeassistant/components/water_heater

from __future__ import annotations
from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import Throttle
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.water_heater import (
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
    ConfigEntry,
)

from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from homeassistant.components.water_heater.const import (
    STATE_ECO,
    STATE_ELECTRIC,
    STATE_PERFORMANCE,
    STATE_HIGH_DEMAND,
    STATE_HEAT_PUMP
)

from .const import (
    DOMAIN,
    SUPPORTED_OPE_LIST,
    OPE_TRANSLATION,
)

from .coordinator import WaterHeaterCoordinator

from homeassistant.const import (
    ATTR_TEMPERATURE,
    PRECISION_TENTHS,
    PRECISION_WHOLE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    UnitOfTemperature,
)

from .clivet.device import WaterHeater
from .clivet.const import (
    MIN_C_TEMP,
    MAX_C_TEMP,
    MIN_F_TEMP,
    MAX_F_TEMP,
    MIN_VAC_C_TEMP,
    MAX_VAC_C_TEMP,
    MIN_VAC_F_TEMP,
    MAX_VAC_F_TEMP,
    UnitMode,
    OperatingMode,
    PowerState,
)

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass: HomeAssistant,
                            entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback
                            ) -> None:
    """Set up the Clivet water heater entity.

    Args:
        hass: Home Assistant runtime instance.
        entry: Config entry that owns the platform setup.
        async_add_entities: Callback used to register platform entities.
    """

    entities = []
    coordinator = hass.data[DOMAIN]["coordinator"]
    device = hass.data[DOMAIN]["device"]

    entities.append(ClivetWaterHeaterEntity(coordinator, device))
    async_add_entities(entities)

class ClivetWaterHeaterEntity(CoordinatorEntity, WaterHeaterEntity):
    """Represent the Clivet appliance as a Home Assistant water heater."""
    # pylint: disable = too-many-instance-attributes

    _attr_current_operation: str | None = None
    _attr_current_temperature: float | None = 0.0
    _attr_is_away_mode_on: bool | None = False
    _attr_max_temp: float = MAX_C_TEMP
    _attr_min_temp: float = MIN_C_TEMP
    _attr_operation_list: list[str] | None = SUPPORTED_OPE_LIST
    _attr_precision: float = PRECISION_TENTHS
    _attr_state: None = STATE_ON
    _attr_supported_features: WaterHeaterEntityFeature = WaterHeaterEntityFeature(WaterHeaterEntityFeature.TARGET_TEMPERATURE | 
                                                                                WaterHeaterEntityFeature.OPERATION_MODE |
                                                                                WaterHeaterEntityFeature.AWAY_MODE |
                                                                                WaterHeaterEntityFeature.ON_OFF)
    _attr_target_temperature_high: float | None = MAX_C_TEMP
    _attr_target_temperature_low: float | None = MIN_C_TEMP
    _attr_target_temperature: float | None = 0.0
    _attr_target_temperature_step: float | None = 1.0
    _attr_temperature_unit: str = UnitOfTemperature.CELSIUS

    def __init__(self,
                coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                device: WaterHeater, # pylint: disable=unused-argument
                ) -> None:
        """Initialize the water heater entity.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for commands and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        self._attr_name = f"{self._device.name}"
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-water-heater"
        self._attr_current_temperature = self._device.current_temp
        self._attr_target_temperature = self._device.target_temp
        if self._device.operation_mode == OperatingMode.VACATION:
            self._attr_is_away_mode_on = True
        self._update_temperature_unit(self._device.unit_mode)
        self._attr_current_operation = OPE_TRANSLATION[int(self._device.operation_mode)]

    def _update_temperature_unit(self, unit_mode: UnitMode) -> None:
        """Update Home Assistant temperature unit and allowed setpoint range.

        Args:
            unit_mode: Unit reported by the controller's command register.
        """
        if unit_mode == UnitMode.FAHRENHEIT:
            self._attr_temperature_unit = UnitOfTemperature.FAHRENHEIT
            if self._attr_is_away_mode_on:
                self._attr_max_temp = MAX_VAC_F_TEMP
                self._attr_min_temp = MIN_VAC_F_TEMP
            else:
                self._attr_max_temp = MAX_F_TEMP
                self._attr_min_temp = MIN_F_TEMP
            self._attr_target_temperature_high = self._attr_max_temp
            self._attr_target_temperature_low = self._attr_min_temp
            return

        self._attr_temperature_unit = UnitOfTemperature.CELSIUS
        if self._attr_is_away_mode_on:
            self._attr_max_temp = MAX_VAC_C_TEMP
            self._attr_min_temp = MIN_VAC_C_TEMP
        else:
            self._attr_max_temp = MAX_C_TEMP
            self._attr_min_temp = MIN_C_TEMP
        self._attr_target_temperature_high = self._attr_max_temp
        self._attr_target_temperature_low = self._attr_min_temp

    async def async_set_temperature(self,
                                    **kwargs,
                                    ) -> None:
        """Set a new target water temperature.

        Args:
            **kwargs: Home Assistant service data; expects `temperature`.
        """
        _LOGGER.debug("[Water Heater] set target temp - kwargs: {}".format(kwargs))
        if "temperature" in kwargs:
            _target_temp = kwargs.get("temperature")
            _ret = await self._device.async_set_target_temp(temp = _target_temp)
            if not _ret:
                _LOGGER.error("[Water Heater] Error sending target temperature: {}".format(_target_temp))
        else:
            _LOGGER.exception("[Water Heater] Target temperature not defined")
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, 
                             **kwargs: Any
                            ) -> None:
        """Turn the water heater on.

        Args:
            **kwargs: Home Assistant service data, currently unused.
        """
        _LOGGER.debug("[Water Heater] turn on - kwargs: {}".format(kwargs))
        _ret = await self._device.async_set_on()
        if not _ret:
            _LOGGER.exception("[Water Heater] Error setting on")
        self.__attr_state = STATE_ON
        await self.coordinator.async_request_refresh()
        
    async def async_turn_off(self, 
                             **kwargs: Any,
                            ) -> None:
        """Turn the water heater off.

        Args:
            **kwargs: Home Assistant service data, currently unused.
        """
        _LOGGER.debug("[Water Heater] turn off - kwargs: {}".format(kwargs))
        ret = await self._device.async_set_off()
        if not ret:
            _LOGGER.exception("[Water Heater] Error setting off")
        self.__attr_state = STATE_OFF
        await self.coordinator.async_request_refresh()

    async def async_set_operation_mode(self,
                                        operation_mode: str,
                                        ) -> None:
        """Set a new operating mode.

        Args:
            operation_mode: Home Assistant operation mode label selected by the
                user.
        """
        for k,v in OPE_TRANSLATION.items():
            if v == operation_mode:
                opt = k
                break
        _LOGGER.debug("[Water Heater] new setting mode: {} ({})".format(OperatingMode(opt), operation_mode))
        _ret = await self._device.async_set_setting_mode(mode = OperatingMode(opt))
        if not _ret:
            _LOGGER.exception("Error setting new operating mode ({})".format(OperatingMode(opt)))
        elif OperatingMode(opt) != OperatingMode.VACATION:
            # turn off away mode if a new setting is done
            self._attr_is_away_mode_on = False
            self._update_temperature_unit(self._device.unit_mode)
        await self.coordinator.async_request_refresh()

    async def async_turn_away_mode_on(self) -> None:
        """Enable away mode by switching the controller to vacation mode."""
        _LOGGER.debug("[Water Heater] Turn away (vacation) mode on")
        _ret = await self._device.async_set_setting_mode(mode = OperatingMode.VACATION)
        if not _ret:
            _LOGGER.exception("Error setting operating mode: vacation ON")
        self._attr_is_away_mode_on = True
        self._update_temperature_unit(self._device.unit_mode)
        await self.coordinator.async_request_refresh()

    async def async_turn_away_mode_off(self) -> None:
        """Disable away mode by restoring hybrid mode."""
        _LOGGER.debug("[Water Heater] Turn away (vacation) mode off")
        _ret = await self._device.async_set_setting_mode(mode = OperatingMode.HYBRID)
        if not _ret:
            _LOGGER.exception("Error setting operating mode: vacation OFF")
        self._attr_is_away_mode_on = False
        self._update_temperature_unit(self._device.unit_mode)
        await self.coordinator.async_request_refresh()

    @property
    def target_temperature(self) -> int:
        """Return the configured target temperature.

        Returns:
            Target setpoint reported by the Clivet controller.
        """
        return self._device.target_temp

    @property
    def min_temp(self):
        """Return the minimum allowed target temperature.

        Returns:
            Lower setpoint bound reported by the Clivet controller.
        """
        return self._device.min_temp_ts

    @property
    def max_temp(self):
        """Return the maximum allowed target temperature.

        Returns:
            Upper setpoint bound reported by the Clivet controller.
        """
        return self._device.max_temp_ts

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator data to the water heater entity state."""
        if 'cur_temp' and 'target_temp' and 'ope' and 'power' in self.coordinator.data.keys():
            _LOGGER.debug("[Water Heater] (UPDATE) temp: {} - target: {} - ope mode: {} - power: {}".format(
                self.coordinator.data['cur_temp'],
                self.coordinator.data['target_temp'],
                self.coordinator.data['ope'],
                self.coordinator.data['power']))
            self._attr_current_temperature = self.coordinator.data['cur_temp']
            self._attr_target_temperature = self.coordinator.data['target_temp']
            
            # Operation mode
            if self.coordinator.data['ope'] == OperatingMode.VACATION:
                self._attr_is_away_mode_on = True
                self._attr_current_operation = "Vacation"
            else:
                self._attr_is_away_mode_on = False
                self._attr_current_operation = OPE_TRANSLATION[int(self.coordinator.data['ope'])]
            if 'unit' in self.coordinator.data.keys():
                self._update_temperature_unit(self.coordinator.data['unit'])
            # Power state
            if self.coordinator.data['power'] == PowerState.STATE_OFF:
                self.__attr_state = STATE_OFF
            elif self.coordinator.data['power'] == PowerState.STATE_ON:
                self.__attr_state = STATE_ON
        else:
            _LOGGER.exception('[UPDATE] error updating water heater values')
        self.async_write_ha_state()
