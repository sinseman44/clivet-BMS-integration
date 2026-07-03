""" Initialisation du package de l'intégration Chauffe-Eau Clivet """

import logging

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry

from .clivet.device import WaterHeater

from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN, PLATFORMS

from .coordinator import WaterHeaterCoordinator

_LOGGER = logging.getLogger(__name__)

async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_setup_entry(hass: HomeAssistant, 
                            entry: ConfigEntry) -> bool: # pylint: disable=unused-argument
    """ Creation des entités à partir d'une configEntry """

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
        # connect to modbus client
        ret = await device.async_connect()
        if not ret:
            _LOGGER.error("Something went wrong when connecting to modbus ...")
            return False
        # update attributes
        ret = await device.async_update()
        if not ret:
            _LOGGER.error("Something went wrong when updating datas ...")
            return False
        hass.data[DOMAIN]['device'] = device
        coordinator = WaterHeaterCoordinator(hass, device, update_interval)
        hass.data[DOMAIN]['coordinator'] = coordinator
    except Exception as e:
        _LOGGER.exception("Something went wrong ... {}".format(e))

    # Propagation du configEntry à toutes les plateformes déclarées dans notre intégration
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True

async def async_unload_entry(hass: HomeAssistant,
                            entry: ConfigEntry) -> bool:
    """ Unload a config entry. """
    # This is called when an entry/configured device is to be removed. The class
    # needs to unload itself, and remove callbacks
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok and hass.data.get(DOMAIN):
        device = hass.data[DOMAIN].pop('device', None)
        hass.data[DOMAIN].pop('coordinator', None)
        if device and device.connected():
            device.disconnect()
    _LOGGER.debug("Unload entries: {}".format(unload_ok))
    return unload_ok

async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """ Handle removal of an entry """
    _LOGGER.debug("Remove entry")
    if hass.data[DOMAIN]:
        device = hass.data[DOMAIN]['device']
        if device.connected():
            device.disconnect()
