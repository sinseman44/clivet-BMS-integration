"""Sensor platform exposing Clivet measurements and diagnostics."""
# https://github.com/home-assistant/core/blob/master/homeassistant/components/sensor/__init__.py

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant, callback, Event, State
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)

from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)

from  homeassistant.helpers.event import (
    async_track_time_interval,
    async_track_state_change_event,
)

from homeassistant.const import (
    ATTR_TEMPERATURE,
    UnitOfTime,
    UnitOfTemperature,
    UnitOfElectricCurrent,
)

from .const import (
    DOMAIN,
    MODEL_TRANSLATION,
)

from .coordinator import WaterHeaterCoordinator

from .clivet.device import WaterHeater
from .clivet.const import (
    UnitMode,
)


_LOGGER = logging.getLogger(__name__)
MIN_TIME_BETWEEN_UPDATES = timedelta(seconds=30)

def _temperature_unit(unit_mode: UnitMode) -> str:
    """Translate a Clivet unit mode to a Home Assistant temperature unit.

    Args:
        unit_mode: Unit enum read from the controller command register.

    Returns:
        Home Assistant temperature unit constant.
    """
    if unit_mode == UnitMode.FAHRENHEIT:
        return UnitOfTemperature.FAHRENHEIT
    return UnitOfTemperature.CELSIUS

def _update_temperature_unit(entity: SensorEntity, data: dict) -> None:
    """Update a temperature sensor unit from coordinator data.

    Args:
        entity: Sensor entity whose native unit should be updated.
        data: Coordinator payload that may contain the latest `unit` value.
    """
    if 'unit' in data:
        entity._attr_native_unit_of_measurement = _temperature_unit(data['unit'])

async def async_setup_entry(hass: HomeAssistant,
                            entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback):
    """Set up Clivet sensor entities.

    Args:
        hass: Home Assistant runtime instance.
        entry: Config entry that owns the platform setup.
        async_add_entities: Callback used to register platform entities.
    """
    entities = []
    device = hass.data[DOMAIN]["device"]
    coordinator = hass.data[DOMAIN]["coordinator"]
    if entry.data.get("Mode") == "Modbus RTU":
        entities.append(DiagnosticsSensor(device, "Device", entry.data))
        entities.append(DiagnosticsSensor(device, "Address", entry.data))
        entities.append(DiagModbusSensor(device, entry.data))
    elif entry.data.get("Mode") == "Modbus TCP":
        entities.append(DiagModbusSensor(device, entry.data))
    else:
        _LOGGER.error("Mode unknown")

    entities.append(DiagT5USensor(coordinator, device))
    entities.append(DiagT5LSensor(coordinator, device))
    entities.append(DiagT3Sensor(coordinator, device))
    entities.append(DiagT4Sensor(coordinator, device))
    entities.append(DiagTPSensor(coordinator, device))
    entities.append(DiagTHSensor(coordinator, device))
    entities.append(DiagTXSensor(coordinator, device))
    entities.append(RemainingHotWaterSensor(coordinator, device))
    entities.append(DiagCompTimeSensor(coordinator, device))
    entities.append(CompCurrentSensor(coordinator, device))
    entities.append(FanSpeedSensor(coordinator, device))
    entities.append(ErrCodeSensor(coordinator, device))
    entities.append(DiagModelSensor(device))
    entities.append(DiagMainVersionSensor(device))
    entities.append(DiagWireVersionSensor(device))

    async_add_entities(entities)

class DiagnosticsSensor(SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Static diagnostic sensor exposing one config entry field."""
    _attr_has_entity_name: bool = True
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    device: WaterHeater, # pylint: disable=unused-argument,
                    name:str, # pylint: disable=unused-argument
                    entry_infos, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize a static config diagnostic sensor.

        Args:
            device: Clivet water heater client used for device metadata.
            name: Config entry field name exposed as the sensor value.
            entry_infos: Config entry data used as the static value source.
        """
        self._device = device
        self._attr_name = f"{self._device.name} {name}"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{name}-sensor"
        self._attr_native_value = entry_infos.get(name)

    @property
    def icon(self) -> str | None:
        """Return the icon for configuration diagnostics.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:monitor"

    @property
    def should_poll(self) -> bool:
        """Return whether Home Assistant should poll this static sensor.

        Returns:
            Always False because the value comes from config entry data.
        """
        return False

class DiagModbusSensor(SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Static diagnostic sensor describing the Modbus connection."""
    _attr_has_entity_name: bool = True
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    device: WaterHeater, # pylint: disable=unused-argument,
                    entry_infos, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the Modbus connection diagnostic sensor.

        Args:
            device: Clivet water heater client used for device metadata.
            entry_infos: Config entry data containing RTU or TCP settings.
        """
        self._device = device
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-Modbus-RTU-sensor"
        if entry_infos.get("Mode") == 'Modbus RTU':
            self._attr_name = f"{self._device.name} Modbus RTU"
            self._attr_native_value = "{} {}{}{}".format(entry_infos.get("Baudrate"),
                                                        entry_infos.get("Sizebyte"),
                                                        entry_infos.get("Parity")[0],
                                                        entry_infos.get("Stopbits"))
        elif entry_infos.get("Mode") == 'Modbus TCP':
            self._attr_name = f"{self._device.name} Modbus TCP"
            self._attr_native_value = "{}:{}".format(entry_infos.get("Address"),
                                                        entry_infos.get("Port"))

    @property
    def icon(self) -> str | None:
        """Return the icon for Modbus diagnostics.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:monitor"

    @property
    def should_poll(self) -> bool:
        """Return whether Home Assistant should poll this static sensor.

        Returns:
            Always False because the value comes from config entry data.
        """
        return False

class DiagT5USensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing the upper tank water temperature T5U."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "water_temp_upper_pos"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the upper tank water temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Water temp in upper position"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-water-temp-upper-sensor"
        self._attr_native_value = "{}".format(self._device.temp_t5u)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator T5U temperature data to the sensor state."""
        if 'T5U' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] T5U:{}".format(self.coordinator.data['T5U']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['T5U'])
        else:
            _LOGGER.exception('[UPDATE] error updating T5U value')
        self.async_write_ha_state()

class DiagT5LSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing the lower tank water temperature T5L."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "water_temp_lower_pos"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the lower tank water temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Water temp in lower position"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-water-temp-lower-sensor"
        self._attr_native_value = "{}".format(self._device.temp_t5l)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator T5L temperature data to the sensor state."""
        if 'T5L' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] T5L:{}".format(self.coordinator.data['T5L']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['T5L'])
        else:
            _LOGGER.exception('[UPDATE] error updating T5L value')
        self.async_write_ha_state()

class DiagT3Sensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing condenser temperature T3."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "t3_temp"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the condenser temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Condenser temperature"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-condenser-temp-sensor"
        self._attr_native_value = "{}".format(self._device.temp_t3)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator T3 temperature data to the sensor state."""
        if 'T3' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] T3:{}".format(self.coordinator.data['T3']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['T3'])
        else:
            _LOGGER.exception('[UPDATE] error updating T3 value')
        self.async_write_ha_state()

class DiagT4Sensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing outdoor ambient temperature T4."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "t4_temp"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the outdoor ambient temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Outdoor ambient temperature"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-outdoor-ambient-temp-sensor"
        self._attr_native_value = "{}".format(self._device.temp_t4)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator T4 temperature data to the sensor state."""
        if 'T4' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] T4:{}".format(self.coordinator.data['T4']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['T4'])
        else:
            _LOGGER.exception('[UPDATE] error updating T4 value')
        self.async_write_ha_state()

class DiagTPSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing compressor exhaust gas temperature TP."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "tp_temp"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the compressor exhaust gas temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Compressor exhaust temperature"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-compressor-exhaust-temp-sensor"
        self._attr_native_value = "{}".format(self._device.temp_tp)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator TP temperature data to the sensor state."""
        if 'TP' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] TP:{}".format(self.coordinator.data['TP']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['TP'])
        else:
            _LOGGER.exception('[UPDATE] error updating TP value')
        self.async_write_ha_state()

class DiagTHSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing suction temperature TH."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "th_temp"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the suction temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Suction temperature"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-suction-temp-sensor"
        self._attr_native_value = "{}".format(self._device.temp_th)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator TH temperature data to the sensor state."""
        if 'TH' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] TH:{}".format(self.coordinator.data['TH']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['TH'])
        else:
            _LOGGER.exception('[UPDATE] error updating TH value')
        self.async_write_ha_state()

class DiagTXSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing display temperature TX."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "tx_temp"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the display temperature sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Display temperature"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-display-temp-sensor"
        self._attr_native_value = "{}".format(self._device.temp_tx)
        self._attr_native_unit_of_measurement = _temperature_unit(self._device.unit_mode)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for this temperature sensor.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:thermometer"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator TX temperature data to the sensor state."""
        if 'TX' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] TX:{}".format(self.coordinator.data['TX']))
            _update_temperature_unit(self, self.coordinator.data)
            self._attr_native_value = "{}".format(self.coordinator.data['TX'])
        else:
            _LOGGER.exception('[UPDATE] error updating TX value')
        self.async_write_ha_state()

class RemainingHotWaterSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing the remaining hot water value reported by the unit."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "remaining_hot_water"

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the remaining hot water sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-remaining-hot-water-sensor"
        self._attr_native_value = self._device.remaining_hot_water

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for remaining hot water.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:water-boiler"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator remaining hot water data to the sensor state."""
        if 'remaining_hot_water' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] Remaining hot water:{}".format(self.coordinator.data['remaining_hot_water']))
            self._attr_native_value = self.coordinator.data['remaining_hot_water']
        else:
            _LOGGER.exception('[UPDATE] error updating remaining hot water')
        self.async_write_ha_state()

class DiagCompTimeSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing compressor running time."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "comp_time"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement: str = UnitOfTime.SECONDS

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the compressor running time sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Compressor running time"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-compressor-running-time-sensor"
        self._attr_native_value = "{}".format(self._device.compressor_time)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for compressor running time.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:clock-outline"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator compressor running time data to the sensor state."""
        if 'comp_time' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] Compressor time:{}".format(self.coordinator.data['comp_time']))
            self._attr_native_value = "{}".format(self.coordinator.data['comp_time'])
        else:
            _LOGGER.exception('[UPDATE] error updating compressor time')
        self.async_write_ha_state()

class DiagModelSensor(SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Static diagnostic sensor exposing the controller model."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "model"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the model diagnostic sensor.

        Args:
            device: Clivet water heater client used for state and metadata.
        """
        self._device = device
        #self._attr_name = f"Model"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-model-sensor"
        self._attr_native_value = "{}".format(MODEL_TRANSLATION[int(self._device.model)])

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for model diagnostics.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:text-short"

    @property
    def should_poll(self) -> bool:
        """Return whether Home Assistant should poll this static sensor.

        Returns:
            Always False because the value is populated during device updates.
        """
        return False

class DiagMainVersionSensor(SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Static diagnostic sensor exposing the main PCB firmware version."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "pcb_version"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the main PCB firmware version sensor.

        Args:
            device: Clivet water heater client used for state and metadata.
        """
        self._device = device
        #self._attr_name = f"PCB firmware version"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-pcb-firmware-version-sensor"
        self._attr_native_value = "{}".format(self._device.firm_vers)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for firmware diagnostics.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:text-short"

    @property
    def should_poll(self) -> bool:
        """Return whether Home Assistant should poll this static sensor.

        Returns:
            Always False because the value is populated during device updates.
        """
        return False

class DiagWireVersionSensor(SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Static diagnostic sensor exposing the wire controller firmware version."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "wire_version"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the wire controller firmware version sensor.

        Args:
            device: Clivet water heater client used for state and metadata.
        """
        self._device = device
        #self._attr_name = f"Wire controller firmware version"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-wire-firmware-version-sensor"
        self._attr_native_value = "{}".format(self._device.wire_vers)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for firmware diagnostics.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:text-short"

    @property
    def should_poll(self) -> bool:
        """Return whether Home Assistant should poll this static sensor.

        Returns:
            Always False because the value is populated during device updates.
        """
        return False

class CompCurrentSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing compressor current."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "comp_current"
    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.CURRENT
    _attr_native_unit_of_measurement: str = UnitOfElectricCurrent.AMPERE

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the compressor current sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Compressor current"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-compressor-current-sensor"
        self._attr_native_value = "{}".format(self._device.comp_current)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for compressor current.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:pump"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator compressor current data to the sensor state."""
        if 'comp_current' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] compressor current:{}".format(self.coordinator.data['comp_current']))
            self._attr_native_value = "{}".format(self.coordinator.data['comp_current'])
        else:
            _LOGGER.exception('[UPDATE] error updating electric heater status')
        self.async_write_ha_state()

class FanSpeedSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing fan speed."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "fan_speed"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the fan speed sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Fan speed"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-fan-speed-sensor"
        self._attr_native_value = "{}".format(self._device.fan_speed)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for fan speed.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:fan"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator fan speed data to the sensor state."""
        if 'fan_speed' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] fan speed:{}".format(self.coordinator.data['fan_speed']))
            self._attr_native_value = "{}".format(self.coordinator.data['fan_speed'])
        else:
            _LOGGER.exception('[UPDATE] error updating fan speed status')
        self.async_write_ha_state()

class ErrCodeSensor(CoordinatorEntity, SensorEntity):
    # pylint: disable = too-many-instance-attributes
    """Sensor exposing the error/protect code string."""
    _attr_has_entity_name: bool = True
    _attr_translation_key:str = "err_code"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC

    def __init__(self,
                    coordinator: WaterHeaterCoordinator, # pylint: disable=unused-argument
                    device: WaterHeater, # pylint: disable=unused-argument
                    ) -> None:
        """Initialize the error/protect code sensor.

        Args:
            coordinator: Shared coordinator that publishes Modbus state updates.
            device: Clivet water heater client used for initial state and metadata.
        """
        super().__init__(coordinator)
        self._device = device
        #self._attr_name = f"Error Code"
        self._attr_entity_registry_enabled_default = True
        self._attr_device_info = self._device.device_info
        self._attr_unique_id = f"{DOMAIN}-{self._device.name}-error-code-sensor"
        self._attr_native_value = "{}".format(self._device.err_code)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry information.

        Returns:
            Device registry metadata shared by all Clivet entities.
        """
        return self._attr_device_info

    @property
    def icon(self) -> str | None:
        """Return the icon for error/protect codes.

        Returns:
            Icon name used by Home Assistant.
        """
        return "mdi:alert-circle-outline"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Apply coordinator error/protect code data to the sensor state."""
        if 'err_code' in self.coordinator.data.keys():
            _LOGGER.debug("[UPDATE] Error code:{}".format(self.coordinator.data['err_code']))
            self._attr_native_value = "{}".format(self.coordinator.data['err_code'])
        else:
            _LOGGER.exception('[UPDATE] error updating error code')
        self.async_write_ha_state()
