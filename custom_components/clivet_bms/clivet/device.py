"""High-level Clivet water heater device wrapper."""

import re, sys, os
import logging as log
import asyncio

from homeassistant.helpers.entity import DeviceInfo
from ..const import DOMAIN

from . import const
from .operations import Operations, ModbusConnexionError

_LOGGER = log.getLogger(__name__)

class WaterHeater:
    """Cache and command facade for a Clivet Modbus water heater."""

    def __init__(self, 
                    mode: str = "",
                    name: str = "",
                    timeout: int = 1,
                    debug: bool = False, 
                    choice: str = "",
                    **kwargs) -> None:
        """Initialize the water heater wrapper and its Modbus client.

        Args:
            mode: Transport mode, either `Modbus RTU` or `Modbus TCP`.
            name: User-facing device name stored in Home Assistant.
            timeout: Modbus operation timeout in seconds.
            debug: Whether pymodbus debug logging should be enabled.
            choice: Strategy used to derive the current tank temperature.
            **kwargs: Transport-specific Modbus settings.

        Raises:
            InitialisationError: When the supplied transport mode is unknown.
        """

        self._mode = mode
        self._name = name
        self._debug = debug
        self._timeout = timeout
        self._choice = choice

        # Initialize connection settings
        if self._mode == "Modbus RTU":
            self._init_rtu(kwargs)
        elif self._mode == "Modbus TCP":
            self._init_tcp(kwargs)
        else:
            raise InitialisationError(f"Unknown mode ({self._mode})")

        # Initialize operational states
        self._initialize_states()

        _LOGGER.info(f"WaterHeater initialized in {self._mode} mode")

    def _init_rtu(self, kwargs: dict):
        """Initialize RTU communication settings.

        Args:
            kwargs: Serial settings collected by the config flow.
        """
        self._rtu_port = kwargs.get('port', const.DEFAULT_ADDR)
        self._rtu_addr = kwargs.get('addr', const.DEFAULT_ADDR)
        self._rtu_baudrate = kwargs.get('baudrate', const.DEFAULT_BAUDRATE)
        self._rtu_parity = kwargs.get('parity', const.DEFAULT_PARITY)
        self._rtu_bytesize = kwargs.get('bytesize', const.DEFAULT_BYTESIZE)
        self._rtu_stopbits = kwargs.get('stopbits', const.DEFAULT_STOPBITS)

        self._client = Operations(
            mode=self._mode,
            timeout=self._timeout,
            debug=self._debug,
            port=self._rtu_port,
            addr=self._rtu_addr,
            baudrate=self._rtu_baudrate,
            parity=self._rtu_parity,
            bytesize=self._rtu_bytesize,
            stopbits=self._rtu_stopbits
        )

        _LOGGER.debug(f"RTU settings: Port={self._rtu_port}, Addr={self._rtu_addr}, Baudrate={self._rtu_baudrate}")

    def _init_tcp(self, kwargs: dict):
        """Initialize TCP communication settings.

        Args:
            kwargs: Network settings collected by the config flow.
        """
        self._tcp_port = kwargs.get('port', const.DEFAULT_TCP_PORT)
        self._tcp_addr = kwargs.get('addr', const.DEFAULT_TCP_ADDR)
        self._tcp_modbus = kwargs.get('modbus', const.DEFAULT_ADDR)
        self._tcp_retries = kwargs.get('retries', const.DEFAULT_TCP_RETRIES)
        self._tcp_reco_delay_min = kwargs.get('reco_delay_min', const.DEFAULT_TCP_RECO_DELAY)
        self._tcp_reco_delay_max = kwargs.get('reco_delay_max', const.DEFAULT_TCP_RECO_DELAY_MAX)

        self._client = Operations(
            mode=self._mode,
            timeout=self._timeout,
            debug=self._debug,
            addr=self._tcp_addr,
            port=self._tcp_port,
            modbus=self._tcp_modbus,
            retries=self._tcp_retries,
            reco_delay_min=self._tcp_reco_delay_min,
            reco_delay_max=self._tcp_reco_delay_max
        )

        _LOGGER.debug(f"TCP settings: Addr={self._tcp_addr}, Port={self._tcp_port}, Retries={self._tcp_retries}")

    def _initialize_states(self):
        """Initialize the cached water heater state with safe defaults."""
        self._power = const.PowerState.STATE_OFF
        self._target_temp: float = 0.0
        self._current_temp: float = 0.0
        self._model = const.Model.MODEL_190
        self._firm_vers = 1
        self._wire_controller_vers = 1
        self._unit_mode = const.UnitMode.CELCIUS
        self._desinfect = const.DisinfectFunc.OFF
        self._remoter_mode = const.RemoterMode.OFF
        self._remoter_signal = const.RemoterSignal.PANEL_CANNOT_WORK
        self._sg = const.SGCmd.OFF
        self._evu = const.EVUCmd.OFF
        self._solar = const.SolarSignal.PANEL_CANNOT_WORK
        self._operation_mode = const.OperatingMode.INVALID
        self._min_temp_ts: float = 0.0
        self._max_temp_ts: float = 0.0
        self._temp_t5l: float = 0.0
        self._temp_t5u: float = 0.0
        self._temp_t3: float = 0.0
        self._temp_t4: float = 0.0
        self._temp_tp: float = 0.0
        self._temp_th: float = 0.0
        self._temp_tx: float = 0.0
        self._remaining_hot_water: int = 0
        self._compressor_time: int = 0
        self._compressor_current: int = 0
        self._wifi_status = const.WifiStatus.NOT_CONNECT
        self._defrost = const.DefrostMode.OFF
        self._solar_kit = const.SolarKitMode.OFF
        self._vacation = const.VacationMode.NOT_ACTIVE
        self._alarm = const.AlarmStatus.OFF
        self._solar_pump = const.SolarPanelWaterPumpStatus.OFF
        self._compressor = const.CompressorStatus.OFF
        self._elecheater = const.ElectricHeaterStatus.OFF
        self._fourwayvalve = const.FourWayValveStatus.OFF
        self._fan_speed: str = "OFF"
        self._err_code:str = ""

        _LOGGER.debug("Operational states initialized")

    async def async_connect(self) -> bool:
        """Open the configured Modbus connection.

        Returns:
            True when the underlying client reports an open connection.

        Raises:
            ClientNotConnectedError: When the client cannot connect.
        """
        ret = True
        await self._client.async_connect()
        if not self.connected():
            ret = False
            raise ClientNotConnectedError("Client Modbus connexion error")
        return ret

    def connected(self) -> bool:
        """Return whether the underlying Modbus client is connected.

        Returns:
            True when the Modbus client connection is open.
        """
        return self._client.connected

    def disconnect(self) -> None:
        """Close the underlying Modbus connection."""
        self._client.disconnect()

    async def async_update(self) -> dict:
        """Read all supported Modbus values and refresh the local cache.

        Returns:
            Dictionary of normalized values consumed by Home Assistant entities,
            or an empty dictionary when the refresh fails.
        """
        _ret:bool = True
        _vals:dict = {}
        _LOGGER.debug("Update Modbus values")
        _ret, _vals = await self._client.async_get_cmd_values()
        if not _ret:
            _LOGGER.error("Error retreiving modbus values")
            return {}
        
        self._power = _vals['power']
        #_vals['setting_mode']
        self._solar = _vals['solar']
        self._evu = _vals['evu']
        self._sg = _vals['sg']
        self._remoter_signal = _vals['remoterSignal']
        self._remoter_mode = _vals['remoterMode']
        self._desinfect = _vals['desinfect']
        self._unit_mode = _vals['unit']
        self._target_temp = _vals['target_temp']
        self._operation_mode = _vals['ope']
        self._temp_t5u = _vals['T5U']
        self._temp_t5l = _vals['T5L']
        self._temp_t3 = _vals['T3']
        self._temp_t4 = _vals['T4']
        self._temp_tp = _vals['TP']
        self._temp_th = _vals['TH']
        #_vals['PMV']
        self._compressor_current = _vals['comp_current']
        self._compressor = _vals['compressor']
        self._elecheater = _vals['elecHeater']
        self._fourwayvalve = _vals['valve']
        if _vals['fanLow'] == const.FanSpeedLowStatus.ON:
            self._fan_speed = 'LOW'
            _vals['fan_speed'] = 'LOW'
        elif _vals['fanMed'] == const.FanSpeedMediumStatus.ON:
            self._fan_speed = 'MEDIUM'
            _vals['fan_speed'] = 'MEDIUM'
        elif _vals['fanHigh'] == const.FanSpeedHighStatus.ON:
            self._fan_speed = 'HIGH'
            _vals['fan_speed'] = 'HIGH'
        else:
            self._fan_speed = 'OFF'
            _vals['fan_speed'] = 'OFF'
        self._solar_pump = _vals['solarPump']
        self._alarm = _vals['alarm']
        self._err_code = _vals['err_code']
        self._max_temp_ts = _vals['max_ts']
        self._min_temp_ts = _vals['min_ts']
        self._temp_tx = _vals['TX']
        self._remaining_hot_water = _vals['remaining_hot_water']
        self._vacation = _vals['vacation']
        self._solar_kit = _vals['solar_kit']
        self._defrost = _vals['defrost']
        self._wifi_status = _vals['wifi']
        self._compressor_time = _vals['comp_time']
        self._model = _vals['model']
        self._firm_vers = _vals['pcb_firm']
        self._wire_controller_vers = _vals['wire_firm']

        _LOGGER.debug("Update current temperature")
        _ret, _vals['cur_temp'] = await self.async_get_current_temp()
        if not _ret:
            _LOGGER.error("Error retreiving current temperature")
            return {}
        return _vals

    @property
    def device_info(self) -> DeviceInfo:
        """Return a device description for the Home Assistant device registry.

        Returns:
            Device registry metadata shared by all entities for this heater.
        """
        return {
            "name": self._name,
            "manufacturer": "Clivet",
            "identifiers": {(DOMAIN, "{}-{}".format("Clivet", self._name))},
        }

    @property
    def name(self) -> str:
        """Return the configured device name.

        Returns:
            User-facing name stored in the config entry.
        """
        return self._name

    @property
    def debug(self) -> bool:
        """Return whether Modbus debug logging is enabled.

        Returns:
            True when debug logging is enabled.
        """
        return self._debug

    @property
    def unit_mode(self) -> const.UnitMode:
        """Return the cached temperature unit mode.

        Returns:
            Unit mode reported by the controller.
        """
        return self._unit_mode

    @property
    def disinfect(self) -> const.DisinfectFunc:
        """Return the cached disinfect function state.

        Returns:
            Disinfect command state reported by the controller.
        """
        return self._desinfect

    @property
    def remoter(self) -> const.RemoterMode:
        """Return the cached remote controller mode.

        Returns:
            Remote controller enable state reported by the controller.
        """
        return self._remoter_mode
    
    @property
    def remoter_signal(self) -> const.RemoterSignal:
        """Return the cached remote controller signal.

        Returns:
            Remote panel availability signal reported by the controller.
        """
        return self._remoter_signal

    @property
    def smart_grid(self) -> const.SGCmd:
        """Return the cached Smart Grid command state.

        Returns:
            Smart Grid command bit reported by the controller.
        """
        return self._sg

    @property
    def evu(self) -> const.EVUCmd:
        """Return the cached EVU command state.

        Returns:
            EVU command bit reported by the controller.
        """
        return self._evu

    @property
    def solar_signal(self) -> const.SolarSignal:
        """Return the cached solar signal state.

        Returns:
            Solar signal status reported by the controller.
        """
        return self._solar

    @property
    def err_code(self) -> str:
        """Return the latest error/protect code.

        Returns:
            Decoded controller error/protect code, or `None` as text.
        """
        return self._err_code

    async def async_set_unit(self, unit:str) -> bool:
        """Set the controller temperature unit.

        Args:
            unit: `fahrenheit` to enable Fahrenheit, `celcius` to enable Celsius.

        Returns:
            True when the Modbus write succeeds.

        Raises:
            AssertionError: When the unit value is invalid.
            UpdateValueError: When the controller rejects the write.
        """
        _ret:bool = False
        _new_unit:const.UnitMode = const.UnitMode.CELCIUS
        if not isinstance(unit, str):
            raise AssertionError('Input variable must be a string')
        if unit == 'fahrenheit':
            _ret = await self._client.async_set_unit(const.UnitMode.FAHRENHEIT)
            _new_unit = const.UnitMode.FAHRENHEIT
        elif unit == 'celcius':
            _ret = await self._client.async_set_unit(const.UnitMode.CELCIUS)
        else:
            raise AssertionError('unit must be "fahrenheit" or "celcius"')
        if not _ret:
            _LOGGER.error("Error setting {}".format(unit))
            raise UpdateValueError('Error setting/reseting unit mode') 
        self._unit_mode = _new_unit

        return _ret

    async def async_set_disinfect(self, state:const.DisinfectFunc) -> bool:
        """Set the disinfect function state.

        Args:
            state: Disinfect command enum to write.

        Returns:
            True when the Modbus write succeeds.

        Raises:
            AssertionError: When `state` is not a disinfect enum.
            UpdateValueError: When the controller rejects the write.
        """
        _ret:bool = False
        if not isinstance(state, const.DisinfectFunc):
            raise AssertionError('Input variable must be a const.DisinfectFunc')
        _ret = await self._client.async_set_disinfect(state)
        if not _ret:
            _LOGGER.error("Error setting/reseting {}".format(state))
            raise UpdateValueError('Error setting/reseting disinfection') 
        self._desinfect = state

        return _ret

    async def async_set_smart_grid(self, state:const.SGCmd) -> bool:
        """Set the Smart Grid command state.

        Args:
            state: Smart Grid command enum to write.

        Returns:
            True when the Modbus write succeeds.

        Raises:
            AssertionError: When `state` is not a Smart Grid enum.
            UpdateValueError: When the controller rejects the write.
        """
        _ret:bool = False
        if not isinstance(state, const.SGCmd):
            raise AssertionError('Input variable must be a const.SGCmd')
        _ret = await self._client.async_set_smart_grid(state)
        if not _ret:
            _LOGGER.error("Error setting/reseting {}".format(state))
            raise UpdateValueError('Error setting/reseting smart grid') 
        self._sg = state

        return _ret

    async def async_set_solar_signal_evu(self, state:const.EVUCmd) -> bool:
        """Set the EVU solar signal command state.

        Args:
            state: EVU command enum to write.

        Returns:
            True when the Modbus write succeeds.

        Raises:
            AssertionError: When `state` is not an EVU enum.
            UpdateValueError: When the controller rejects the write.
        """
        _ret:bool = False
        if not isinstance(state, const.EVUCmd):
            raise AssertionError('Input variable must be a const.EVUCmd')
        _ret = await self._client.async_set_solar_signal_evu(state)
        if not _ret:
            _LOGGER.error("Error setting/reseting {}".format(state))
            raise UpdateValueError('Error setting/reseting solar signal EVU') 
        self._evu = state

        return _ret

    async def async_set_remoter(self, state:const.RemoterMode) -> bool:
        """Set the remote controller mode.

        Args:
            state: Remote controller mode enum to write.

        Returns:
            True when the Modbus write succeeds.

        Raises:
            AssertionError: When `state` is not a remote mode enum.
            UpdateValueError: When the controller rejects the write.
        """
        _ret:bool = False
        if not isinstance(state, const.RemoterMode):
            raise AssertionError('Input variable must be a const.RemoterMode')
        _ret = await self._client.async_set_remoter(state)
        if not _ret:
            _LOGGER.error("Error setting/reseting {}".format(state))
            raise UpdateValueError('Error setting/reseting remoter mode function') 
        self._remoter_mode = state

        return _ret

    @property
    def model(self) -> const.Model:
        """Return the cached water heater model.

        Returns:
            Model enum reported by the controller.
        """
        return self._model

    @property
    def firm_vers(self) -> int:
        """Return the cached main PCB firmware version.

        Returns:
            Firmware version reported by the controller.
        """
        return self._firm_vers

    @property
    def wire_vers(self) -> int:
        """Return the cached wire controller firmware version.

        Returns:
            Wire controller firmware version reported by the controller.
        """
        return self._wire_controller_vers

    @property
    def compressor_time(self) -> int:
        """Return the cached compressor running time.

        Returns:
            Compressor running time in seconds.
        """
        return self._compressor_time

    async def async_set_debug(self,
                                val:bool,
                                ) -> None:
        """Enable or disable Modbus debug logging.

        Args:
            val: True to enable debug logging, False to restore normal logging.

        Raises:
            AssertionError: When `val` is not a boolean.
            UpdateValueError: When the debug setting cannot be applied.
        """
        if not isinstance(val, bool):
            raise AssertionError('Input variable must be a boolean')
        _LOGGER.debug("set debug mode : {}".format(val))
        ret = await self._client.async_set_debug(val)
        if not ret:
            _LOGGER.error("[DEBUG] Error setting/reseting {}".format(val))
            raise UpdateValueError('Error setting/reseting debug mode') 
        self._debug = val

    @property
    def wifi_status(self) -> const.WifiStatus:
        """Return the cached Wi-Fi connectivity status.

        Returns:
            Wi-Fi status reported by the controller.
        """
        return self._wifi_status

    @property
    def defrost_status(self) -> const.DefrostMode:
        """Return the cached defrost status.

        Returns:
            Defrost status reported by the controller.
        """
        return self._defrost

    @property
    def solar_kit_status(self) -> const.SolarKitMode:
        """Return the cached solar kit status.

        Returns:
            Solar kit status reported by the controller.
        """
        return self._solar_kit

    @property
    def vacation_status(self) -> const.VacationMode:
        """Return the cached vacation mode status.

        Returns:
            Vacation status reported by the controller.
        """
        return self._vacation

    @property
    def alarm(self) -> const.AlarmStatus:
        """Return the cached alarm status.

        Returns:
            Alarm status reported by the controller.
        """
        return self._alarm

    @property
    def solar_pump(self) -> const.SolarPanelWaterPumpStatus:
        """Return the cached solar panel water pump status.

        Returns:
            Solar panel water pump status reported by the controller.
        """
        return self._solar_pump

    @property
    def compressor(self) -> const.CompressorStatus:
        """Return the cached compressor status.

        Returns:
            Compressor status reported by the controller.
        """
        return self._compressor

    @property
    def elecheater(self) -> const.ElectricHeaterStatus:
        """Return the cached electric heater status.

        Returns:
            Electric heater status reported by the controller.
        """
        return self._elecheater

    @property
    def fourwayvalve(self) -> const.FourWayValveStatus:
        """Return the cached four-way valve status.

        Returns:
            Four-way valve status reported by the controller.
        """
        return self._fourwayvalve

    @property
    def fan_speed(self) -> str:
        """Return the cached fan speed label.

        Returns:
            `OFF`, `LOW`, `MEDIUM`, or `HIGH`.
        """
        return self._fan_speed

    @property
    def current_temp(self) -> float:
        """Return the cached current water temperature.

        Returns:
            Current water temperature according to the configured strategy.
        """
        return self._current_temp

    async def async_get_current_temp(self) -> (bool, float):
        """Read the current water temperature according to the selected strategy.

        Returns:
            Tuple containing success flag and computed current temperature.
        """
        _ret:bool = False
        # Retreive temp value
        _ret, self._current_temp = await self._client.async_get_current_temp(unit = self._unit_mode, choice = self._choice)
        if not _ret:
            _LOGGER.error("[GET CURRENT TEMP] Error reading current temp")
            return _ret, 0.0

        _LOGGER.debug("[GET CURRENT TEMP] Temp:{} (Unit Mode: {})".format(self._current_temp, self._unit_mode))
        return _ret, self._current_temp

    @property
    def target_temp(self) -> float:
        """Return the cached target setpoint.

        Returns:
            Target water temperature setpoint.
        """
        return self._target_temp

    async def async_set_target_temp(self,
                                    temp:float,
                                    ) -> bool:
        """Set the target water temperature.

        Args:
            temp: Target setpoint in the controller's active unit.

        Returns:
            True when the Modbus write succeeds, otherwise False.
        """
        _ret:bool = False
        _ret = await self._client.async_set_target_temp(unit = self._unit_mode, val = temp)
        if not _ret:
            _LOGGER.error("Error writing target temp ({})".format(temp))
            return _ret
        self._target_temp = temp
        return _ret

    @property
    def power(self) -> const.PowerState:
        """Return the cached power state.

        Returns:
            Power state reported by the controller.
        """
        return self._power

    async def async_set_off(self) -> bool:
        """Turn the water heater off.

        Returns:
            True when the Modbus write succeeds, otherwise False.
        """
        ret = await self._client.async_set_power_status(opt = const.PowerState.STATE_OFF)
        if not ret:
            _LOGGER.error("Error writing area state (STATE_OFF)")
            return False
        self._power = const.PowerState.STATE_OFF
        return True
    
    async def async_set_on(self) -> bool:
        """Turn the water heater on.

        Returns:
            True when the Modbus write succeeds, otherwise False.
        """
        ret = await self._client.async_set_power_status(opt = const.PowerState.STATE_ON)
        if not ret:
            _LOGGER.error("Error writing area state (STATE_ON)")
            return False
        self._power = const.PowerState.STATE_ON
        return True

    @property
    def operation_mode(self) -> const.OperatingMode:
        """Return the cached operating mode.

        Returns:
            Operating mode reported by the controller.
        """
        return self._operation_mode

    async def async_set_setting_mode(self,
                                    mode:const.OperatingMode,
                                    ) -> bool:
        """Set the operating mode.

        Args:
            mode: Operating mode enum to write to the controller.

        Returns:
            True when the Modbus write succeeds, otherwise False.
        """
        ret = await self._client.async_set_setting_mode(opt = mode)
        if not ret:
            _LOGGER.error("Error setting operation mode")
            return False
        self._operation_mode = mode
        return True

    @property
    def min_temp_ts(self) -> float:
        """Return the minimum allowed target setpoint.

        Returns:
            Minimum target temperature reported by the controller.
        """
        return self._min_temp_ts

    @property
    def max_temp_ts(self) -> float:
        """Return the maximum allowed target setpoint.

        Returns:
            Maximum target temperature reported by the controller.
        """
        return self._max_temp_ts

    @property
    def temp_t5u(self) -> float:
        """Return the upper tank water temperature T5U.

        Returns:
            Cached T5U temperature.
        """
        return self._temp_t5u

    @property
    def temp_t5l(self) -> float:
        """Return the lower tank water temperature T5L.

        Returns:
            Cached T5L temperature.
        """
        return self._temp_t5l

    @property
    def temp_t3(self) -> float:
        """Return the condenser temperature T3.

        Returns:
            Cached T3 temperature.
        """
        return self._temp_t3

    @property
    def temp_t4(self) -> float:
        """Return the outdoor ambient temperature T4.

        Returns:
            Cached T4 temperature.
        """
        return self._temp_t4

    @property
    def temp_tp(self) -> float:
        """Return the compressor exhaust gas temperature TP.

        Returns:
            Cached TP temperature.
        """
        return self._temp_tp

    @property
    def temp_th(self) -> float:
        """Return the suction temperature TH.

        Returns:
            Cached TH temperature.
        """
        return self._temp_th

    @property
    def temp_tx(self) -> float:
        """Return the display temperature TX.

        Returns:
            Cached TX temperature.
        """
        return self._temp_tx

    @property
    def remaining_hot_water(self) -> int:
        """Return the remaining hot water indicator.

        Returns:
            Cached remaining hot water value reported by the controller.
        """
        return self._remaining_hot_water

    @property
    def comp_current(self) -> int:
        """Return the compressor current.

        Returns:
            Cached compressor current.
        """
        return self._compressor_current

    def __repr__(self) -> str:
        """Return a compact debug representation.

        Returns:
            String representation for this water heater wrapper.
        """
        return repr('System()')
#        return repr('System(Global Mode:{}, Efficiency:{}, State:{})'.format(
#                        self._global_mode,
#                        self._efficiency,
#                        self._sys_state))

class NumUnitError(Exception):
    """Error raised when a numeric unit value is invalid."""

    def __init__(self,
                    msg:str = "") -> None:
        """Initialize the exception.

        Args:
            msg: Human-readable error message.
        """
        self._msg = msg

    def __str__(self):
        """Return the stored exception message.

        Returns:
            Human-readable error message.
        """
        return self._msg

class OrderTempError(Exception):
    """Error raised when temperature ordering is invalid."""

    def __init__(self,
                    msg:str = "") -> None:
        """Initialize the exception.

        Args:
            msg: Human-readable error message.
        """
        self._msg = msg

    def __str__(self):
        """Return the stored exception message.

        Returns:
            Human-readable error message.
        """
        return self._msg

class ClientNotConnectedError(Exception):
    """Error raised when a command requires a connected Modbus client."""

    def __init__(self,
                    msg:str = "") -> None:
        """Initialize the exception.

        Args:
            msg: Human-readable error message.
        """
        self._msg = msg

    def __str__(self):
        """Return the stored exception message.

        Returns:
            Human-readable error message.
        """
        return self._msg

class UpdateValueError(Exception):
    """Error raised when a Modbus write cannot update a cached value."""

    def __init__(self,
                    msg:str = "") -> None:
        """Initialize the exception.

        Args:
            msg: Human-readable error message.
        """
        self._msg = msg

    def __str__(self):
        """Return the stored exception message.

        Returns:
            Human-readable error message.
        """
        return self._msg

class InitialisationError(Exception):
    """Error raised when the water heater wrapper cannot be initialized."""

    def __init__(self,
                    msg:str = "") -> None:
        """Initialize the exception.

        Args:
            msg: Human-readable error message.
        """
        self._msg = msg

    def __str__(self):
        """Return the stored exception message.

        Returns:
            Human-readable error message.
        """
        return self._msg
