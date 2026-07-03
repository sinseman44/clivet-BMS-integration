"""Home Assistant setup entry points for the Clivet water heater integration."""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry

from .clivet.device import WaterHeater

from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN, PLATFORMS

from .coordinator import WaterHeaterCoordinator

_LOGGER = logging.getLogger(__name__)

async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload a config entry after options are changed.

    Args:
        hass: Home Assistant runtime instance.
        entry: Config entry whose options were updated.
    """
    await hass.config_entries.async_reload(entry.entry_id)

async def async_setup_entry(hass: HomeAssistant, 
                            entry: ConfigEntry) -> bool: # pylint: disable=unused-argument
    """Set up the Clivet water heater from a config entry.

    Args:
        hass: Home Assistant runtime instance.
        entry: Stored config entry containing Modbus settings and options.

    Returns:
        True when the Modbus connection is validated and platforms are forwarded,
        False when the configured transport cannot be initialized.
    """
    hass.data.setdefault(DOMAIN, {})
    config = {**entry.data, **entry.options}
    device:WaterHeater = None
    debug:bool = config['Debug']
    timeout:int = config['Timeout']
    name:str = config['Name']
    choice:str = config['Choice']
    update_interval:int = config.get('Update_interval', DEFAULT_UPDATE_INTERVAL)
    if config['Mode'] == 'Modbus RTU':
        port:str = config['Device']
        addr:int = config['Address']
        baudrate:int = config['Baudrate']
        parity:str = config['Parity'][0]
        bytesize:int = config['Sizebyte']
        stopbits:int = config['Stopbits']
        device = WaterHeater(mode=config['Mode'],
                            name=name,
                            timeout=timeout,
                            debug=debug,
                            choice=choice,
                            port=port,
                            addr=addr,
                            baudrate=baudrate,
                            parity=parity,
                            bytesize=bytesize,
                            stopbits=stopbits)
    elif config['Mode'] == 'Modbus TCP':
        port:int = config['Port']
        addr:str = config['Address']
        modbus:int = config['Modbus']
        retries:int = config['Retries']
        reco_delay_min:float = config['Reconnect_delay_min']
        reco_delay_max:float = config['Reconnect_delay_max']
        device = WaterHeater(mode=config['Mode'],
                            name=name,
                            timeout=timeout,
                            debug=debug,
                            choice=choice,
                            port=port,
                            addr=addr,
                            modbus=modbus,
                            retries=retries,
                            reco_delay_min=reco_delay_min,
                            reco_delay_max=reco_delay_max)
    else:
        _LOGGER.error("Integration initialisation failed (Mode unknown)")
        return False
    try:
        # Establish the Modbus session before creating entities so platforms only
        # receive a usable device and coordinator.
        ret = await device.async_connect()
        if not ret:
            _LOGGER.error("Something went wrong when connecting to modbus ...")
            return False
        # Prime the device cache once; entity setup relies on these initial values.
        ret = await device.async_update()
        if not ret:
            _LOGGER.error("Something went wrong when updating datas ...")
            return False
        hass.data[DOMAIN]['device'] = device
        coordinator = WaterHeaterCoordinator(hass, device, update_interval)
        hass.data[DOMAIN]['coordinator'] = coordinator
    except Exception as e:
        _LOGGER.exception("Something went wrong ... {}".format(e))

    # Forward the entry to every Home Assistant platform exposed by this integration.
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True

async def async_unload_entry(hass: HomeAssistant,
                            entry: ConfigEntry) -> bool:
    """Unload a Clivet config entry and disconnect the Modbus client.

    Args:
        hass: Home Assistant runtime instance.
        entry: Config entry being unloaded.

    Returns:
        True when all platforms unload cleanly, otherwise False.
    """
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok and hass.data.get(DOMAIN):
        device = hass.data[DOMAIN].pop('device', None)
        hass.data[DOMAIN].pop('coordinator', None)
        if device and device.connected():
            device.disconnect()
    _LOGGER.debug("Unload entries: {}".format(unload_ok))
    return unload_ok

async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Disconnect the Modbus client when a config entry is removed.

    Args:
        hass: Home Assistant runtime instance.
        entry: Config entry being removed from Home Assistant.
    """
    _LOGGER.debug("Remove entry")
    if hass.data[DOMAIN]:
        device = hass.data[DOMAIN]['device']
        if device.connected():
            device.disconnect()
