"""Sensory: bateria, tętno, SpO2, kroki, dystans, kalorie, ostatnia aktualizacja."""
from __future__ import annotations
from dataclasses import dataclass
from collections.abc import Callable

from homeassistant.components.sensor import (
    SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import StelioEntity


def _num(v):
    try:
        f = float(v)
        return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True, kw_only=True)
class StelioSensor(SensorEntityDescription):
    source: str = "health"          # "health" | "location"
    value: Callable[[dict], object] = lambda d: None


SENSORS: tuple[StelioSensor, ...] = (
    StelioSensor(key="battery", translation_key="battery", source="location",
                 device_class=SensorDeviceClass.BATTERY, native_unit_of_measurement=PERCENTAGE,
                 state_class=SensorStateClass.MEASUREMENT,
                 value=lambda d: _num(d.get("Electricity"))),
    StelioSensor(key="heart_rate", translation_key="heart_rate", source="health",
                 native_unit_of_measurement="bpm", icon="mdi:heart-pulse",
                 state_class=SensorStateClass.MEASUREMENT,
                 value=lambda d: _num(d.get("heart_rate"))),
    StelioSensor(key="blood_oxygen", translation_key="blood_oxygen", source="health",
                 native_unit_of_measurement=PERCENTAGE, icon="mdi:water-percent",
                 state_class=SensorStateClass.MEASUREMENT,
                 value=lambda d: _num(d.get("blood_oxygen"))),
    StelioSensor(key="steps", translation_key="steps", source="health",
                 native_unit_of_measurement="kroki", icon="mdi:shoe-print",
                 state_class=SensorStateClass.TOTAL_INCREASING,
                 value=lambda d: _num(d.get("devicestep"))),
    StelioSensor(key="distance", translation_key="distance", source="health",
                 device_class=SensorDeviceClass.DISTANCE,
                 native_unit_of_measurement=UnitOfLength.KILOMETERS,
                 state_class=SensorStateClass.TOTAL_INCREASING,
                 value=lambda d: _num(d.get("km"))),
    StelioSensor(key="calories", translation_key="calories", source="health",
                 native_unit_of_measurement="kcal", icon="mdi:fire",
                 state_class=SensorStateClass.TOTAL_INCREASING,
                 value=lambda d: _num(d.get("calories"))),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            add: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    ents = []
    for did in coord.data:
        for desc in SENSORS:
            ents.append(StelioSensorEntity(coord, did, desc))
    add(ents)


class StelioSensorEntity(StelioEntity, SensorEntity):
    entity_description: StelioSensor

    def __init__(self, coordinator, did, desc: StelioSensor) -> None:
        super().__init__(coordinator, did)
        self.entity_description = desc

    @property
    def unique_id(self) -> str:
        return f"{self._did}_{self.entity_description.key}"

    @property
    def native_value(self):
        block = self._dev.get(self.entity_description.source, {}) or {}
        return self.entity_description.value(block)
