"""Przełączniki:
- kafelki menu zegarka (pogoda/gry/AI) — per urządzenie,
- tryb lekcyjny (wycisza wg harmonogramu) — per urządzenie,
- powiadomienia apki (SOS, strefa, kroki...) — per konto.
"""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import classmode
from .const import DOMAIN
from .entity import StelioEntity

TILES = {
    "weather": ("weather_status", "tile_weather", "mdi:weather-partly-cloudy"),
    "game": ("game_status", "tile_game", "mdi:gamepad-variant"),
    "ai": ("ai_status", "tile_ai", "mdi:robot-happy"),
}

# powiadomienia konta: klucz pola -> (translation_key, ikona)
NOTIFY = {
    "sos": ("ntf_sos", "mdi:alarm-light"),
    "fence": ("ntf_fence", "mdi:map-marker-radius"),
    "arriveHome": ("ntf_arrive_home", "mdi:home-import-outline"),
    "location": ("ntf_location", "mdi:crosshairs-gps"),
    "step": ("ntf_step", "mdi:shoe-print"),
    "addFriend": ("ntf_add_friend", "mdi:account-plus"),
    "uploadPhoto": ("ntf_upload_photo", "mdi:image-plus"),
    "phoneLog": ("ntf_phone_log", "mdi:phone-log"),
    "cost": ("ntf_cost", "mdi:cash"),
    "upgrade": ("ntf_upgrade", "mdi:update"),
    "phoneVoice": ("ntf_phone_voice", "mdi:volume-high"),
    "phoneVibration": ("ntf_phone_vibration", "mdi:vibrate"),
}


def _i(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            add: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    ents: list = []
    for did in coord.data:
        for key in TILES:
            ents.append(StelioTileSwitch(coord, did, key))
        ents.append(StelioClassModeSwitch(coord, did))
    for field in NOTIFY:
        ents.append(StelioNotifySwitch(coord, entry, field))
    add(ents)


# ——— kafelki menu ———
class StelioTileSwitch(StelioEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, did, key: str) -> None:
        super().__init__(coordinator, did)
        self._key = key
        self._field, tkey, icon = TILES[key]
        # _key = weather/game/ai (klucz w cache)
        self._attr_translation_key = tkey
        self._attr_icon = icon

    @property
    def unique_id(self) -> str:
        return f"{self._did}_{self._key}"

    @property
    def is_on(self) -> bool:
        return _i(self.coordinator.tiles.get(self._did, {}).get(self._key)) == 1

    async def _set(self, value: int) -> None:
        imei = (self._dev.get("info", {}) or {}).get("imei")
        # źródłem prawdy jest optymistyczny cache, nie (opóźniony) status z serwera
        base = self.coordinator.tiles.get(self._did) or {
            "weather": 0, "game": 0, "ai": 0, "spotify": 0}
        vals = dict(base)
        vals[self._key] = value
        await self.hass.async_add_executor_job(
            lambda: self.coordinator.api.set_device_status(
                int(self._did), imei, weather=vals["weather"], game=vals["game"],
                ai=vals["ai"], spotify=vals["spotify"]))
        self.coordinator.note_tiles(self._did, vals)   # natychmiast utrwal zamiar
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(1)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(0)


# ——— tryb lekcyjny ———
class StelioClassModeSwitch(StelioEntity, SwitchEntity):
    _attr_translation_key = "class_mode"
    _attr_icon = "mdi:school"

    @property
    def unique_id(self) -> str:
        return f"{self._did}_class_mode"

    @property
    def is_on(self) -> bool:
        return classmode.any_enabled(self._dev.get("class_raw", ""))

    @property
    def extra_state_attributes(self):
        raw = self._dev.get("class_raw", "")
        return {"schedule": classmode.describe(raw), "raw": raw}

    async def _set(self, flag: int) -> None:
        raw = self._dev.get("class_raw", "")
        new = classmode.set_all_flags(raw, flag)
        if not new:
            return  # brak zdefiniowanych slotów — ustaw je w aplikacji Stelio
        imei = (self._dev.get("info", {}) or {}).get("imei")
        host = self._dev.get("ctrl_host")
        await self.hass.async_add_executor_job(
            lambda: self.coordinator.api.set_disabled_in_class(
                int(self._did), imei, new, host=host))
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(1)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(0)


# ——— powiadomienia konta ———
class StelioNotifySwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, entry: ConfigEntry, field: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._field = field
        tkey, icon = NOTIFY[field]
        self._attr_translation_key = tkey
        self._attr_icon = icon

    @property
    def unique_id(self) -> str:
        return f"{self._entry.entry_id}_ntf_{self._field}"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self._entry.entry_id}_account")},
            name="Stelio (konto)",
            manufacturer="Stelio",
            model="Konto / powiadomienia",
        )

    def _current(self, field: str) -> int:
        if field in ("phoneVoice", "phoneVibration"):
            return _i(self.coordinator.pv_cache.get(field, 1))
        return _i(self.coordinator.notify.get(field))

    @property
    def is_on(self) -> bool:
        return self._current(self._field) == 1

    async def _set(self, value: int) -> None:
        fields = ("arriveHome", "sos", "location", "addFriend", "step", "uploadPhoto",
                  "phoneLog", "cost", "upgrade", "fence", "phoneVoice", "phoneVibration")
        vals = {f: self._current(f) for f in fields}
        vals[self._field] = value
        await self.hass.async_add_executor_job(
            lambda: self.coordinator.api.set_notify(vals))
        # optymistycznie zaktualizuj lokalny stan
        if self._field in ("phoneVoice", "phoneVibration"):
            self.coordinator.pv_cache[self._field] = value
        else:
            self.coordinator.notify[self._field] = value
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(1)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(0)
