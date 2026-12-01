"""Konfiguracja + opcje przez UI."""
from __future__ import annotations
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import StelioApi, StelioAuthError, StelioBusyError
from .const import (
    CONF_COUNTRY, CONF_FORCE_GPS, CONF_GPS_WAIT, CONF_HEALTH_INTERVAL, CONF_HOST,
    CONF_LOCATION_INTERVAL, CONF_LOGIN_TYPE, CONF_NIGHT_END, CONF_NIGHT_START,
    CONF_NO_GPS_WIFI_MACS, CONF_NO_GPS_ZONE_ENTITIES, CONF_NO_GPS_ZONES, CONF_PASSWORD,
    CONF_SKIP_GPS_ON_WIFI,
    CONF_USERNAME, DEFAULT_FORCE_GPS, DEFAULT_GPS_WAIT, DEFAULT_HEALTH_INTERVAL,
    DEFAULT_HOST, DEFAULT_LOCATION_INTERVAL, DEFAULT_NIGHT_END, DEFAULT_NIGHT_START,
    DEFAULT_NO_GPS_WIFI_MACS, DEFAULT_NO_GPS_ZONE_ENTITIES, DEFAULT_NO_GPS_ZONES,
    DEFAULT_SKIP_GPS_ON_WIFI,
    DOMAIN, MIN_INTERVAL,
)


class StelioConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            api = StelioApi(
                host=user_input[CONF_HOST],
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
                login_type=int(user_input[CONF_LOGIN_TYPE]),
                country=user_input.get(CONF_COUNTRY) or None,
            )
            try:
                await self.hass.async_add_executor_job(api.login)
            except StelioBusyError:
                errors["base"] = "too_busy"
            except StelioAuthError:
                errors["base"] = "invalid_auth"
            except Exception:  # noqa: BLE001
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(user_input[CONF_USERNAME].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Stelio ({user_input[CONF_USERNAME]})", data=user_input,
                )

        schema = vol.Schema({
            vol.Required(CONF_USERNAME): str,
            vol.Required(CONF_PASSWORD): str,
            vol.Required(CONF_LOGIN_TYPE, default=1): vol.In({1: "E-mail", 2: "Telefon"}),
            vol.Optional(CONF_COUNTRY): str,
            vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(entry):
        return StelioOptionsFlow(entry)


class StelioOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, entry) -> None:
        self.entry = entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        o = self.entry.options
        schema = vol.Schema({
            vol.Required(CONF_HEALTH_INTERVAL,
                         default=o.get(CONF_HEALTH_INTERVAL, DEFAULT_HEALTH_INTERVAL)):
                vol.All(vol.Coerce(int), vol.Clamp(min=MIN_INTERVAL)),
            vol.Required(CONF_LOCATION_INTERVAL,
                         default=o.get(CONF_LOCATION_INTERVAL, DEFAULT_LOCATION_INTERVAL)):
                vol.All(vol.Coerce(int), vol.Clamp(min=MIN_INTERVAL)),
            vol.Required(CONF_FORCE_GPS,
                         default=o.get(CONF_FORCE_GPS, DEFAULT_FORCE_GPS)): bool,
            vol.Required(CONF_GPS_WAIT,
                         default=o.get(CONF_GPS_WAIT, DEFAULT_GPS_WAIT)):
                vol.All(vol.Coerce(int), vol.Clamp(min=0, max=60)),
            vol.Required(CONF_SKIP_GPS_ON_WIFI,
                         default=o.get(CONF_SKIP_GPS_ON_WIFI, DEFAULT_SKIP_GPS_ON_WIFI)): bool,
            vol.Optional(CONF_NO_GPS_WIFI_MACS,
                         default=o.get(CONF_NO_GPS_WIFI_MACS, DEFAULT_NO_GPS_WIFI_MACS)): str,
            vol.Optional(CONF_NO_GPS_ZONE_ENTITIES,
                         default=o.get(CONF_NO_GPS_ZONE_ENTITIES, DEFAULT_NO_GPS_ZONE_ENTITIES)):
                selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="zone", multiple=True)),
            vol.Optional(CONF_NO_GPS_ZONES,
                         default=o.get(CONF_NO_GPS_ZONES, DEFAULT_NO_GPS_ZONES)): str,
            vol.Required(CONF_NIGHT_START,
                         default=o.get(CONF_NIGHT_START, DEFAULT_NIGHT_START)): str,
            vol.Required(CONF_NIGHT_END,
                         default=o.get(CONF_NIGHT_END, DEFAULT_NIGHT_END)): str,
        })
        return self.async_show_form(step_id="init", data_schema=schema)
