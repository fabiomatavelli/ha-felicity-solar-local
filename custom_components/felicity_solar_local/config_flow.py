"""Config flow for the Felicity Solar Local integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .api import (
    FelicityConnectionError,
    FelicityLocalClient,
    FelicityProtocolError,
    FelicityTimeoutError,
)
from .const import (
    CONF_ENABLE_RAW_DATA_SENSOR,
    CONF_HOST,
    CONF_INVERT_CURRENT_SIGN,
    CONF_MAC,
    CONF_PERSISTENT_CONNECTION,
    CONF_PORT,
    CONF_UPDATE_INTERVAL,
    DEFAULT_ENABLE_RAW_DATA_SENSOR,
    DEFAULT_INVERT_CURRENT_SIGN,
    DEFAULT_PERSISTENT_CONNECTION,
    DEFAULT_PORT,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MIN_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL_PERSISTENT,
)
from .profiles import is_inverter_payload

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): selector.TextSelector(),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=65535, mode=selector.NumberSelectorMode.BOX)
        ),
    }
)


class FelicityLocalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Felicity Solar Local."""

    VERSION = 1

    _discovered_host: str
    _discovered_mac: str
    _discovered_title: str

    async def _async_validate(
        self, host: str, port: int
    ) -> tuple[dict[str, Any] | None, dict[str, str]]:
        """Open a connection and fetch one snapshot to validate host/port.

        Returns ``(raw, errors)``: on success ``raw`` is the device snapshot and
        ``errors`` is empty; on failure ``raw`` is ``None`` and ``errors`` carries
        a ``base`` key for the form.
        """
        errors: dict[str, str] = {}
        client = FelicityLocalClient(host, port)
        try:
            raw = await client.async_get_data()
        except FelicityTimeoutError:
            errors["base"] = "timeout"
        except FelicityConnectionError:
            errors["base"] = "cannot_connect"
        except FelicityProtocolError:
            errors["base"] = "invalid_response"
        except Exception:
            _LOGGER.exception("Unexpected error validating Felicity Solar battery")
            errors["base"] = "unknown"
        else:
            return raw, errors
        finally:
            await client.async_close()
        return None, errors

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial setup step: host + port."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = int(user_input[CONF_PORT])

            raw, errors = await self._async_validate(host, port)
            if raw is not None:
                if is_inverter_payload(raw):
                    return self.async_abort(reason="not_a_battery")
                serial_number = raw.get("DevSN")
                unique_id = serial_number or f"{host}:{port}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                title = f"Felicity Solar Battery {serial_number or host}"
                return self.async_create_entry(
                    title=title,
                    data={CONF_HOST: host, CONF_PORT: port},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> config_entries.ConfigFlowResult:
        """Handle a battery WiFi module found by its DHCP hostname."""
        host = discovery_info.ip
        mac = format_mac(discovery_info.macaddress)
        # Nothing to learn from DHCP renewals of known batteries.
        self._async_abort_entries_match({CONF_HOST: host, CONF_MAC: mac})

        raw = await self._async_poll_loaded_entry(host)
        if raw is None:
            raw, _ = await self._async_validate(host, DEFAULT_PORT)
        if raw is None:
            return self.async_abort(reason="cannot_connect")
        if is_inverter_payload(raw):
            return self.async_abort(reason="not_a_battery")

        serial_number = raw.get("DevSN")
        await self.async_set_unique_id(serial_number or f"{host}:{DEFAULT_PORT}")
        # The module's address comes from DHCP and can change: follow it. A loaded entry
        # is reloaded by its update listener.
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: host, CONF_MAC: mac}, reload_on_update=False
        )
        # Never offer an address in use as a new battery (e.g. one that reports no serial
        # and was set up under another address).
        self._async_abort_entries_match({CONF_HOST: host})

        self._discovered_host = host
        self._discovered_mac = mac
        self._discovered_title = f"Felicity Solar Battery {serial_number or host}"
        self.context["title_placeholders"] = {"name": self._discovered_title}
        return await self.async_step_discovery_confirm()

    async def _async_poll_loaded_entry(self, host: str) -> dict[str, Any] | None:
        """Get a snapshot through the loaded entry that already polls this host, if any.

        Saves opening a second connection, which the module may not tolerate. Polls again
        because another battery may have taken the address since the last update.
        """
        for entry in self._async_current_entries(include_ignore=False):
            if (
                entry.data[CONF_HOST] == host
                and entry.state is config_entries.ConfigEntryState.LOADED
            ):
                await entry.runtime_data.async_refresh()
                if entry.runtime_data.last_update_success:
                    return entry.runtime_data.data.raw
        return None

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Confirm adding a discovered battery."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._discovered_title,
                data={
                    CONF_HOST: self._discovered_host,
                    CONF_PORT: DEFAULT_PORT,
                    CONF_MAC: self._discovered_mac,
                },
            )

        self._set_confirm_only()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={
                "name": self._discovered_title,
                "host": self._discovered_host,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle reconfiguration of an existing entry: change host/port."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = int(user_input[CONF_PORT])

            raw, errors = await self._async_validate(host, port)
            if raw is not None:
                if is_inverter_payload(raw):
                    return self.async_abort(reason="not_a_battery")
                # Only verify identity when the battery reports a serial. A
                # serial-less device can't be told apart from another by anything
                # but its address, so there's nothing to check against - refusing
                # the change would lock the user out of the one case (a device
                # with no serial) where editing the host matters most.
                serial_number = raw.get("DevSN")
                if serial_number:
                    await self.async_set_unique_id(serial_number)
                    self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    data_updates={CONF_HOST: host, CONF_PORT: port},
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA,
                {
                    CONF_HOST: reconfigure_entry.data[CONF_HOST],
                    CONF_PORT: reconfigure_entry.data[CONF_PORT],
                },
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> FelicityLocalOptionsFlow:
        """Get the options flow for this handler."""
        return FelicityLocalOptionsFlow()


class FelicityLocalOptionsFlow(config_entries.OptionsFlow):
    """Handle options for an existing Felicity Solar Local entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage the update interval and persistent-connection options."""
        errors: dict[str, str] = {}
        current_interval = self.config_entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
        )
        current_persistent = self.config_entry.options.get(
            CONF_PERSISTENT_CONNECTION, DEFAULT_PERSISTENT_CONNECTION
        )
        current_raw_data = self.config_entry.options.get(
            CONF_ENABLE_RAW_DATA_SENSOR, DEFAULT_ENABLE_RAW_DATA_SENSOR
        )
        current_invert_sign = self.config_entry.options.get(
            CONF_INVERT_CURRENT_SIGN, DEFAULT_INVERT_CURRENT_SIGN
        )

        if user_input is not None:
            interval = int(user_input[CONF_UPDATE_INTERVAL])
            persistent = bool(user_input[CONF_PERSISTENT_CONNECTION])

            if not persistent and interval < MIN_UPDATE_INTERVAL:
                errors["base"] = "interval_too_low_for_one_shot"
            else:
                return self.async_create_entry(data=user_input)

            current_interval = interval
            current_persistent = persistent
            current_raw_data = bool(user_input[CONF_ENABLE_RAW_DATA_SENSOR])
            current_invert_sign = bool(user_input[CONF_INVERT_CURRENT_SIGN])

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PERSISTENT_CONNECTION, default=current_persistent
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_UPDATE_INTERVAL, default=current_interval
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_UPDATE_INTERVAL_PERSISTENT,
                        max=3600,
                        unit_of_measurement="s",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_ENABLE_RAW_DATA_SENSOR, default=current_raw_data
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_INVERT_CURRENT_SIGN, default=current_invert_sign
                ): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
