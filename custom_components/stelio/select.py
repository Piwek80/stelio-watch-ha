"""Wybór trybu lokalizacji zegarka: co 9 min / co godzinę / manualnie.

Wartość wysyłana do API ('time') to indeks opcji: "0"/"1"/"2".
Kolejność przyjęta wg konwencji; po instalacji zweryfikuj, czy wskazanie
zgadza się z aplikacją Stelio (patrz README).
"""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import StelioEntity

# etykieta (widoczna w HA) -> wartość API ('time') = liczba minut jako string.
# POTWIERDZONE na żywo: Manual="0". 9 minut="9", godzina="60" (wartość = minuty).
MODES: dict[str, str] = {
    "Co 9 minut": "9",
    "Co godzinę": "60",
    "Manualnie": "0",
}
VALUE_TO_LABEL = {v: k for k, v in MODES.items()}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            add: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    add(StelioLocationMode(coord, did) for did in coord.data)


class StelioLocationMode(StelioEntity, SelectEntity):
    _attr_translation_key = "loc_mode"
    _attr_icon = "mdi:map-clock"
    _attr_options = list(MODES.keys())

    @property
    def unique_id(self) -> str:
        return f"{self._did}_loc_mode"

    @property
    def current_option(self) -> str | None:
        return VALUE_TO_LABEL.get(str(self._dev.get("loc_mode")))

    @property
    def extra_state_attributes(self):
        # Diagnostyka: surowa wartość 'time' zwrócona przez API i co wysyłamy.
        return {
            "raw": self._dev.get("loc_mode"),
            "value_map": MODES,
        }

    async def async_select_option(self, option: str) -> None:
        value = MODES.get(option)
        if value is None:
            return
        imei = (self._dev.get("info", {}) or {}).get("imei")
        host = self._dev.get("ctrl_host")
        await self.hass.async_add_executor_job(
            lambda: self.coordinator.api.set_location_frequency(
                int(self._did), imei, value, host=host))
        await self.coordinator.async_request_refresh()
