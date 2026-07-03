"""Config and options flows for the Clivet water heater integration."""

import logging
import voluptuous as vol

from homeassistant import exceptions
import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow, FlowResult
from homeassistant.const import CONF_BASE
from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN, CONF_NAME

from .clivet.operations import Operations
from .clivet.const import (
    DEFAULT_MODE,
    DEFAULT_TCP_ADDR,
    DEFAULT_TCP_PORT,
    DEFAULT_TCP_RETRIES,
    DEFAULT_TCP_RECO_DELAY,
    DEFAULT_TCP_RECO_DELAY_MAX,
    DEFAULT_ADDR,
    DEFAULT_BAUDRATE,
    DEFAULT_PARITY,
    DEFAULT_STOPBITS,
    DEFAULT_BYTESIZE
)

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL_VALIDATOR = vol.All(vol.Coerce(int), vol.Range(min=5, max=3600))

def _create_conn_from_config(config: dict) -> Operations:
    """Create a temporary Modbus client from config flow data or options.

    Args:
        config: Merged config entry data and options containing transport fields.

    Returns:
        Operations client configured for Modbus RTU or Modbus TCP.
    """
    if config["Mode"] == "Modbus RTU":
        return Operations(mode="Modbus RTU",
                          timeout=config["Timeout"],
                          debug=config["Debug"],
                          port=config["Device"],
                          addr=config["Address"],
                          baudrate=int(config["Baudrate"]),
                          parity=config["Parity"][0],
                          stopbits=config["Stopbits"],
                          bytesize=config["Sizebyte"])
    return Operations(mode="Modbus TCP",
                      timeout=config["Timeout"],
                      debug=config["Debug"],
                      addr=config["Address"],
                      port=config["Port"],
                      modbus=config["Modbus"],
                      retries=config["Retries"],
                      reco_delay_min=config["Reconnect_delay_min"],
                      reco_delay_max=config["Reconnect_delay_max"])

class WaterHeaterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle first-time configuration of a Clivet Modbus water heater."""

    # Home Assistant uses this version to run future config entry migrations.
    VERSION = 1

    def __init__(self) -> None:
        """Initialize config flow instance state."""
        # Collected inputs are kept between flow steps until the entry is created.
        self._user_inputs: dict = {}
        self._conn: Operations | None = None

    def _disconnect_conn(self) -> None:
        """Disconnect the temporary Modbus client used during config flow."""
        if self._conn and self._conn.connected():
            self._conn.disconnect()
        self._conn = None

    def _create_conn(self) -> Operations:
        """Create a fresh temporary Modbus client from collected inputs.

        Returns:
            Operations client using the values already collected by the flow.
        """
        return _create_conn_from_config(self._user_inputs)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow for this integration.

        Args:
            config_entry: Existing config entry whose options will be edited.

        Returns:
            Options flow instance bound to the supplied config entry.
        """
        return WaterHeaterOptionsFlow(config_entry)

    async def _set_unique_id_and_abort_if_configured(self) -> None:
        """Set a stable unique id for this controller and abort duplicates."""
        if self._user_inputs["Mode"] == "Modbus RTU":
            unique_id = (
                f"rtu:{self._user_inputs['Device']}:"
                f"{self._user_inputs['Address']}"
            )
        else:
            unique_id = (
                f"tcp:{self._user_inputs['Address']}:"
                f"{self._user_inputs['Port']}:"
                f"{self._user_inputs['Modbus']}"
            )
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()

    async def async_step_user(self,
                                user_input: dict | None = None) -> FlowResult:
        """Handle the initial flow step where the transport mode is selected.

        Args:
            user_input: Optional values submitted by Home Assistant from the form.

        Returns:
            Flow result that either shows the mode form or advances to the
            transport-specific step.
        """
        errors = {}
        user_form = vol.Schema( #pylint: disable=invalid-name
            {
                vol.Required("Mode", default=str(DEFAULT_MODE)): vol.In(["Modbus TCP", "Modbus RTU"])
            }
        )

        if user_input:
            self._user_inputs.update(user_input)
            if user_input["Mode"] == "Modbus RTU":
                # Continue with serial-specific fields.
                return await self.async_step_rtu()
            elif user_input["Mode"] == "Modbus TCP":
                # Continue with network-specific fields.
                return await self.async_step_tcp()
            else:
                _LOGGER.warning("no choice :p")

        # First call or validation error: display the mode selection form.
        return self.async_show_form(step_id="user", 
                                    data_schema=user_form,
                                    errors=errors)

    async def async_step_tcp(self, 
                            user_input: dict | None = None) -> FlowResult:
        """Handle the Modbus TCP configuration step.

        Args:
            user_input: Optional TCP settings submitted by Home Assistant.

        Returns:
            Flow result that shows the TCP form, reports validation errors, or
            advances to the temperature selection step after a successful probe.
        """
        errors = {}
        tcp_form = vol.Schema( #pylint: disable=invalid-name
            {
                vol.Required("Name", default="clivet"): vol.Coerce(str),
                vol.Required("Modbus", default=DEFAULT_ADDR): vol.Coerce(int),
                vol.Required("Address", default=DEFAULT_TCP_ADDR): vol.Coerce(str),
                vol.Required("Port", default=DEFAULT_TCP_PORT): vol.Coerce(int),
                vol.Required("Retries", default=DEFAULT_TCP_RETRIES): vol.Coerce(int),
                vol.Required("Reconnect_delay_min", default=DEFAULT_TCP_RECO_DELAY): vol.Coerce(float),
                vol.Required("Reconnect_delay_max", default=DEFAULT_TCP_RECO_DELAY_MAX): vol.Coerce(float),
                vol.Required("Timeout", default=5): vol.Coerce(int),
                vol.Required("Update_interval", default=DEFAULT_UPDATE_INTERVAL): UPDATE_INTERVAL_VALIDATOR,
                vol.Optional("Debug", default=False): cv.boolean
            }
        )
        if user_input:
            _LOGGER.debug("[config_flow|tcp] values received: {}".format(user_input))
            self._user_inputs.update(user_input)
            self._conn = self._create_conn()
            try:
                await self._conn.async_connect()
                if not self._conn.connected():
                    raise CannotConnectError(reason="Client Modbus TCP not connected")
                _LOGGER.debug("test communication with water heater system")
                ret, _ = await self._conn.async_get_firmware_version()
                if not ret:
                    self._disconnect_conn()
                    raise CannotConnectError(reason="Communication error")
                self._disconnect_conn()
                await self._set_unique_id_and_abort_if_configured()

                # The controller answered over Modbus, so continue with entity
                # preference selection.
                return await self.async_step_temp()

            except CannotConnectError:
                _LOGGER.exception("Cannot connect to water heater system")
                self._disconnect_conn()
                errors[CONF_BASE] = "cannot_connect"
            except AbortFlow:
                self._disconnect_conn()
                raise
            except Exception:
                self._disconnect_conn()
                _LOGGER.exception("Config Flow generic error")

        # First call or validation error: display the TCP settings form.
        return self.async_show_form(step_id="tcp", 
                                    data_schema=tcp_form,
                                    errors=errors)

    async def async_step_rtu(self, 
                            user_input: dict | None = None) -> FlowResult:
        """Handle the Modbus RTU configuration step.

        Args:
            user_input: Optional serial settings submitted by Home Assistant.

        Returns:
            Flow result that shows the RTU form, reports validation errors, or
            advances to the temperature selection step after a successful probe.
        """
        errors = {}
        rtu_form = vol.Schema( #pylint: disable=invalid-name
            {
                vol.Required("Name", default="clivet"): vol.Coerce(str),
                vol.Required("Device", default="/dev/ttyUSB0"): vol.Coerce(str),
                vol.Required("Address", default=DEFAULT_ADDR): vol.Coerce(int),
                vol.Required("Baudrate", default=str(DEFAULT_BAUDRATE)): vol.In(["9600", "19200"]),
                vol.Required("Sizebyte", default=DEFAULT_BYTESIZE): vol.Coerce(int),
                vol.Required("Parity", default="NONE"): vol.In(["EVEN", "NONE"]),
                vol.Required("Stopbits", default=DEFAULT_STOPBITS): vol.Coerce(int),
                vol.Required("Timeout", default=5): vol.Coerce(int),
                vol.Required("Update_interval", default=DEFAULT_UPDATE_INTERVAL): UPDATE_INTERVAL_VALIDATOR,
                vol.Optional("Debug", default=False): cv.boolean
            }
        )

        if user_input:
            _LOGGER.debug("[config_flow|rtu] values received: {}".format(user_input))
            # Persist the submitted serial settings for the next flow step.
            self._user_inputs.update(user_input)
            self._conn = self._create_conn()
            try:
                await self._conn.async_connect()
                if not self._conn.connected():
                    raise CannotConnectError(reason="Client Modbus RTU not connected")
                ret, _ = await self._conn.async_get_firmware_version()
                if not ret:
                    self._disconnect_conn()
                    raise CannotConnectError(reason="Communication error")
                self._disconnect_conn()
                await self._set_unique_id_and_abort_if_configured()

                # The controller answered over Modbus, so continue with entity
                # preference selection.
                return await self.async_step_temp()

            except CannotConnectError:
                _LOGGER.exception("Cannot connect to water heater system")
                self._disconnect_conn()
                errors[CONF_BASE] = "cannot_connect"
            except AbortFlow:
                self._disconnect_conn()
                raise
            except Exception:
                self._disconnect_conn()
                _LOGGER.exception("Config Flow generic error")

        # First call or validation error: display the serial settings form.
        return self.async_show_form(step_id="rtu", 
                                    data_schema=rtu_form,
                                    errors=errors)

    async def async_step_temp(self, 
                                user_input: dict | None = None) -> FlowResult:
        """Handle the temperature aggregation preference step.

        Args:
            user_input: Optional preference selecting the maximum, average, or
                minimum water temperature strategy.

        Returns:
            Flow result that shows the preference form or creates the config
            entry with all collected values.
        """
        errors = {}
        temp_form = vol.Schema({ #pylint: disable=invalid-name
            vol.Required("Choice",
                        default=str("Maximum")): vol.In(["Maximum", "Moyenne", "Minimum"])
        })

        if user_input:
            self._user_inputs.update(user_input)
            # Create the entry; platforms are set up by async_setup_entry.
            return self.async_create_entry(title=CONF_NAME,
                                            data=self._user_inputs)

        # First call or validation error: display the temperature preference form.
        return self.async_show_form(step_id="temp", 
                                    data_schema=temp_form,
                                    errors=errors)

class KnownError(exceptions.HomeAssistantError):
    """Base class for errors that can be displayed in the config flow.

    Attributes:
        error_name: Translation key passed to the Home Assistant form errors map.
        applies_to_field: Form field that should display the error; falls back
            to the base form error when the field is not present.
    """
    error_name = "unknown_error"
    applies_to_field = CONF_BASE

    def __init__(self, *args: object, **kwargs: dict[str, str]) -> None:
        """Initialize a known flow error.

        Args:
            *args: Positional exception arguments.
            **kwargs: Description placeholders exposed to the form.
        """
        super().__init__(*args)
        self._extra_info = kwargs

    def get_errors_and_placeholders(self, schema):
        """Build Home Assistant form errors and placeholders.

        Args:
            schema: Voluptuous schema used by the form that will display the
                error.

        Returns:
            Tuple containing the errors dictionary and description placeholders.
        """
        key = self.applies_to_field
        if key not in {k.schema for k in schema}:
            key = CONF_BASE
        return ({key: self.error_name}, self._extra_info or {})

class CannotConnectError(KnownError):
    """Error raised when the integration cannot communicate with the device."""
    error_name = "cannot_connect"

class WaterHeaterOptionsFlow(OptionsFlow):
    """Options flow to update runtime connection settings."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow.

        Args:
            config_entry: Config entry whose options are being modified.
        """
        self._config_entry = config_entry
        self._conn: Operations | None = None

    def _disconnect_conn(self) -> None:
        """Disconnect the temporary Modbus client used during options flow."""
        if self._conn and self._conn.connected():
            self._conn.disconnect()
        self._conn = None

    def _disconnect_runtime_device(self) -> None:
        """Disconnect the currently loaded runtime device before testing options."""
        runtime_data = self.hass.data.get(DOMAIN, {})
        device = runtime_data.get("device")
        if device and device.connected():
            device.disconnect()

    async def _reload_runtime_device(self) -> None:
        """Reload the config entry to restore the previous runtime connection."""
        if self.hass.data.get(DOMAIN, {}).get("device"):
            await self.hass.config_entries.async_reload(self._config_entry.entry_id)

    async def async_step_init(self,
                              user_input: dict | None = None) -> FlowResult:
        """Manage editable Clivet options.

        Args:
            user_input: Optional option values submitted by Home Assistant.

        Returns:
            Flow result that shows the options form, reports validation errors,
            or stores updated options.
        """
        config = {
            **self._config_entry.data,
            **self._config_entry.options,
        }
        errors = {}
        options_fields = {
            vol.Required(
                "Update_interval",
                default=config.get("Update_interval", DEFAULT_UPDATE_INTERVAL),
            ): UPDATE_INTERVAL_VALIDATOR,
        }
        if config["Mode"] == "Modbus RTU":
            options_fields[
                vol.Required("Device", default=config["Device"])
            ] = vol.Coerce(str)
        options_form = vol.Schema(options_fields)

        if user_input:
            updated_config = {**config, **user_input}
            if updated_config["Mode"] == "Modbus RTU":
                self._disconnect_runtime_device()
                self._conn = _create_conn_from_config(updated_config)
                try:
                    await self._conn.async_connect()
                    if not self._conn.connected():
                        raise CannotConnectError(reason="Client Modbus RTU not connected")
                    ret, _ = await self._conn.async_get_firmware_version()
                    if not ret:
                        raise CannotConnectError(reason="Communication error")
                    self._disconnect_conn()
                except CannotConnectError:
                    _LOGGER.exception("Cannot connect to water heater system")
                    self._disconnect_conn()
                    await self._reload_runtime_device()
                    errors[CONF_BASE] = "cannot_connect"
                    return self.async_show_form(step_id="init",
                                                data_schema=options_form,
                                                errors=errors)
                except Exception:
                    self._disconnect_conn()
                    _LOGGER.exception("Options Flow generic error")
                    await self._reload_runtime_device()
                    errors[CONF_BASE] = "cannot_connect"
                    return self.async_show_form(step_id="init",
                                                data_schema=options_form,
                                                errors=errors)

            return self.async_create_entry(
                title="",
                data={
                    **self._config_entry.options,
                    **user_input,
                },
            )

        return self.async_show_form(step_id="init",
                                    data_schema=options_form,
                                    errors=errors)
