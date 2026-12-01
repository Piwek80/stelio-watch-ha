"""Wspólna baza encji — jedno urządzenie HA na zegarek."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import StelioCoordinator


class StelioEntity(CoordinatorEntity[StelioCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: StelioCoordinator, did: str) -> None:
        super().__init__(coordinator)
        self._did = did

    @property
    def _dev(self) -> dict:
        return self.coordinator.data.get(self._did, {})

    @property
    def _name(self) -> str:
        return (self._dev.get("info", {}) or {}).get("name") or f"Stelio {self._did}"

    @property
    def device_info(self) -> DeviceInfo:
        info = self._dev.get("info", {}) or {}
        return DeviceInfo(
            identifiers={(DOMAIN, self._did)},
            name=self._name,
            manufacturer="Stelio",
            model="Junior Pro AI 4G",
            serial_number=info.get("imei"),
        )

    @property
    def available(self) -> bool:
        return super().available and self._did in self.coordinator.data
