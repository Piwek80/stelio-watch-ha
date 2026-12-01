"""Przycisk: wymuś odświeżenie lokalizacji na zegarku."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import StelioEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            add: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    add(StelioLocateButton(coord, did) for did in coord.data)


class StelioLocateButton(StelioEntity, ButtonEntity):
    _attr_translation_key = "locate"
    _attr_icon = "mdi:crosshairs-gps"

    @property
    def unique_id(self) -> str:
        return f"{self._did}_locate"

    async def async_press(self) -> None:
        # Wymusza GPS i od razu pobiera świeżą pozycję do HA (bez czekania na interwał)
        await self.coordinator.async_force_location_now(self._did)
