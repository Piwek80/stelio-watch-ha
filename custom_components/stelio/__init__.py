"""Integracja Stelio Junior Watch (nieoficjalna)."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .api import StelioApi, StelioAuthError, StelioBusyError
from .const import (
    CONF_COUNTRY, CONF_HOST, CONF_LOGIN_TYPE, CONF_PASSWORD, CONF_USERNAME, DOMAIN,
)
from .coordinator import StelioCoordinator

PLATFORMS = [Platform.DEVICE_TRACKER, Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SWITCH, Platform.SELECT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    data = entry.data
    api = StelioApi(
        host=data[CONF_HOST],
        username=data[CONF_USERNAME],
        password=data[CONF_PASSWORD],
        login_type=int(data.get(CONF_LOGIN_TYPE, 1)),
        country=data.get(CONF_COUNTRY),
    )
    try:
        await hass.async_add_executor_job(api.login)
    except StelioBusyError as err:
        # 555/501 — serwer zajęty/limit; HA ponowi później
        raise ConfigEntryNotReady(str(err)) from err
    except StelioAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err

    coordinator = StelioCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok
