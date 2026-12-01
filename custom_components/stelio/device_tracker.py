"""Pozycja zegarka na mapie."""
from __future__ import annotations

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import StelioEntity
from .geo import connected_wifi_mac


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            add: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    add(StelioTracker(coord, did) for did in coord.data)


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class StelioTracker(StelioEntity, TrackerEntity):
    _attr_translation_key = "location"

    @property
    def unique_id(self) -> str:
        return f"{self._did}_tracker"

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self):
        return _f(self._dev.get("location", {}).get("lat"))

    @property
    def longitude(self):
        return _f(self._dev.get("location", {}).get("lng"))

    @property
    def location_accuracy(self):
        return int(self._dev.get("location", {}).get("accuracy") or 0)

    @property
    def battery_level(self):
        loc = self._dev.get("location", {})
        return int(loc.get("Electricity") or 0) or None

    @property
    def extra_state_attributes(self):
        loc = self._dev.get("location", {}) or {}
        return {
            "address": loc.get("desc"),
            "last_fix": loc.get("update_time"),
            "location_type": loc.get("locationType"),  # 1=GPS, 2=LBS/WiFi
            "connected_wifi": connected_wifi_mac(loc),  # MAC routera — skopiuj do opcji "bez GPS na WiFi"
            "sos": bool(loc.get("sos_status")),
        }
