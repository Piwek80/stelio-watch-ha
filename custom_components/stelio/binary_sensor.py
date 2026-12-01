"""Binarny sensor SOS."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass, BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import StelioEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            add: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    add(StelioSos(coord, did) for did in coord.data)


class StelioSos(StelioEntity, BinarySensorEntity):
    _attr_translation_key = "sos"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    @property
    def unique_id(self) -> str:
        return f"{self._did}_sos"

    @property
    def is_on(self) -> bool:
        return bool(self._dev.get("location", {}).get("sos_status"))
