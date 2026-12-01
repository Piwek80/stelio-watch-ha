"""Koordynator z dwoma rytmami (lokalizacja vs reszta) i oknem nocnym.

Bazowy tick = krótszy z interwałów. Każdy typ danych odświeżany tylko, gdy
minął jego interwał; w nocy (okno) wszystko zwalnia do interwału nocnego.
Lokalizacja może najpierw wymusić GPS (ask_location), odczekać chwilę i odczytać.
"""
from __future__ import annotations
import logging
import time
from datetime import time as dtime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import StelioApi, StelioAuthError
from .const import (
    CONF_FORCE_GPS, CONF_GPS_WAIT, CONF_HEALTH_INTERVAL, CONF_LOCATION_INTERVAL,
    CONF_NIGHT_END, CONF_NIGHT_START, CONF_NO_GPS_WIFI_MACS, CONF_NO_GPS_ZONES,
    CONF_NO_GPS_ZONE_ENTITIES, CONF_SKIP_GPS_ON_WIFI, DEFAULT_FORCE_GPS, DEFAULT_GPS_WAIT,
    DEFAULT_HEALTH_INTERVAL, DEFAULT_LOCATION_INTERVAL, DEFAULT_NIGHT_END,
    DEFAULT_NIGHT_INTERVAL, DEFAULT_NIGHT_START, DEFAULT_NO_GPS_WIFI_MACS,
    DEFAULT_NO_GPS_ZONE_ENTITIES, DEFAULT_NO_GPS_ZONES, DEFAULT_SKIP_GPS_ON_WIFI,
    DEFAULT_ZONE_RADIUS,
    DOMAIN, MIN_INTERVAL,
)
from .geo import connected_wifi_mac, in_any_zone, parse_macs, parse_zones

_LOGGER = logging.getLogger(__name__)


def _parse_hhmm(value: str, fallback: dtime) -> dtime:
    try:
        h, m = value.split(":")
        return dtime(int(h), int(m))
    except (ValueError, AttributeError):
        return fallback


class StelioCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: StelioApi) -> None:
        opt = entry.options
        self._health_interval = max(MIN_INTERVAL,
                                    int(opt.get(CONF_HEALTH_INTERVAL, DEFAULT_HEALTH_INTERVAL)))
        self._location_interval = max(MIN_INTERVAL,
                                      int(opt.get(CONF_LOCATION_INTERVAL, DEFAULT_LOCATION_INTERVAL)))
        self._night_interval = DEFAULT_NIGHT_INTERVAL
        self._night_start = _parse_hhmm(opt.get(CONF_NIGHT_START, DEFAULT_NIGHT_START),
                                        dtime(21, 0))
        self._night_end = _parse_hhmm(opt.get(CONF_NIGHT_END, DEFAULT_NIGHT_END),
                                      dtime(7, 0))
        self._force_gps = bool(opt.get(CONF_FORCE_GPS, DEFAULT_FORCE_GPS))
        self._gps_wait = int(opt.get(CONF_GPS_WAIT, DEFAULT_GPS_WAIT))
        self._skip_on_wifi = bool(opt.get(CONF_SKIP_GPS_ON_WIFI, DEFAULT_SKIP_GPS_ON_WIFI))
        self._home_macs = parse_macs(opt.get(CONF_NO_GPS_WIFI_MACS, DEFAULT_NO_GPS_WIFI_MACS))
        self._manual_zones = parse_zones(opt.get(CONF_NO_GPS_ZONES, DEFAULT_NO_GPS_ZONES),
                                         DEFAULT_ZONE_RADIUS)
        self._zone_entities = list(opt.get(CONF_NO_GPS_ZONE_ENTITIES,
                                           DEFAULT_NO_GPS_ZONE_ENTITIES) or [])
        self._default_radius = DEFAULT_ZONE_RADIUS
        self._resolved_zones: list[tuple[float, float, float]] = list(self._manual_zones)

        base_tick = min(self._health_interval, self._location_interval)
        super().__init__(hass, _LOGGER, name=DOMAIN,
                         update_interval=timedelta(seconds=base_tick))
        self.api = api
        self.entry = entry
        self._last_health: float | None = None
        self._last_gps: float | None = None     # ostatnie WYMUSZENIE GPS (nie sam odczyt)
        self.notify: dict = {}                       # powiadomienia (per konto)
        self.pv_cache = {"phoneVoice": 1, "phoneVibration": 1}  # pola write-only
        self.tiles: dict[str, dict] = {}             # optymistyczny stan kafelków per did
        self._tiles_pending: dict[str, float] = {}   # okno, w którym ufamy cache zamiast serwera

    # — okno nocne (obsługuje przedział przez północ, np. 21:00–07:00) —
    def _is_night(self) -> bool:
        now = dt_util.now().time()
        s, e = self._night_start, self._night_end
        if s <= e:
            return s <= now < e
        return now >= s or now < e

    def _loc_is_stale(self, prev_loc: dict | None) -> bool:
        """Czy ostatnia pozycja z chmury jest przeterminowana (starsza niż interwał GPS).

        Gdy w zegarku wyłączone jest cykliczne raportowanie, chmura oddaje wciąż tę
        samą starą pozycję — nie wolno jej ufać przy decyzji o pomijaniu GPS.
        """
        if not prev_loc:
            return True
        up = prev_loc.get("uploadtime")
        try:
            age = time.time() - float(up) / 1000.0  # uploadtime to epoch ms
        except (TypeError, ValueError):
            return True  # brak znacznika czasu — traktuj jak nieaktualne
        return age >= self._location_interval

    def _should_force_gps(self, prev_loc: dict | None) -> bool:
        """Czy wymusić GPS. Pomija, gdy zegarek jest na znanym WiFi lub w strefie
        bez GPS — to ma pierwszeństwo, więc w domu na WiFi nie forsujemy GPS,
        nawet jeśli ostatnia pozycja jest stara (tryb Manualny).

        Uwaga: w trybie Manualnym, gdy dziecko wyjdzie z domu, chmura może
        nie zaktualizować WiFi i pozycja utknie na 'w domu'. Do śledzenia
        poza domem używaj trybu 'Co 9 minut' (encja Tryb lokalizacji)."""
        if not self._force_gps:
            return False
        mac = connected_wifi_mac(prev_loc)
        if self._skip_on_wifi and mac:
            if not self._home_macs or mac in self._home_macs:
                return False
        if in_any_zone(prev_loc, self._resolved_zones):
            return False
        return True

    def note_tiles(self, did, values: dict, hold: float = 45.0) -> None:
        """Zapamiętaj zamierzony stan kafelków i przez 'hold' s nie nadpisuj go serwerem."""
        self.tiles[str(did)] = {k: int(values.get(k, 0)) for k in
                                ("weather", "game", "ai", "spotify")}
        self._tiles_pending[str(did)] = time.monotonic() + hold

    def _zones_from_entities(self) -> list[tuple[float, float, float]]:
        out: list[tuple[float, float, float]] = []
        for ent in self._zone_entities:
            st = self.hass.states.get(ent)
            if not st:
                continue
            a = st.attributes
            try:
                lat = float(a["latitude"]); lng = float(a["longitude"])
            except (KeyError, TypeError, ValueError):
                continue
            try:
                r = float(a.get("radius", self._default_radius))
            except (TypeError, ValueError):
                r = self._default_radius
            out.append((lat, lng, r))
        return out

    async def _async_update_data(self) -> dict:
        # Strefy z HA odczytujemy w pętli zdarzeń (dostęp do states), reszta w executorze.
        self._resolved_zones = list(self._manual_zones) + self._zones_from_entities()
        try:
            return await self.hass.async_add_executor_job(self._fetch)
        except StelioAuthError as err:
            raise UpdateFailed(f"Autoryzacja: {err}") from err
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Błąd odczytu Stelio: {err}") from err

    def _fetch(self) -> dict:
        mono = time.monotonic()
        night = self._is_night()
        first = not self.data

        read_iv = self._night_interval if night else self._health_interval
        gps_iv = self._night_interval if night else self._location_interval

        # read_due: pełny odczyt (zdrowie, status, lokalizacja, bateria) — tani, nie budzi zegarka
        read_due = first or self._last_health is None or (mono - self._last_health) >= read_iv
        # gps_due: dodatkowo WYMUŚ GPS (ask_location) — rzadziej, bo zużywa baterię zegarka
        gps_due = first or self._last_gps is None or (mono - self._last_gps) >= gps_iv

        data: dict = {str(k): dict(v) for k, v in (self.data or {}).items()}

        if read_due:
            for dev in self.api.device_list():
                did = dev.get("d_id") or dev.get("did")
                if did is None:
                    continue
                block = data.setdefault(str(did), {})
                block["info"] = dev
                try:
                    block["health"] = self.api.health_last(did)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("health %s: %s", did, err)
                try:
                    block["status"] = self.api.device_status(did)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("status %s: %s", did, err)
                st = block.get("status") or {}
                block["ctrl_host"] = st.get("last_online_ip") or st.get("service_ip") or None
                dids = str(did)
                if dids not in self.tiles or mono > self._tiles_pending.get(dids, 0.0):
                    def _ti(v):
                        try:
                            return int(v)
                        except (TypeError, ValueError):
                            return 0
                    self.tiles[dids] = {k: _ti(st.get(f"{k}_status"))
                                        for k in ("weather", "game", "ai", "spotify")}
                try:
                    block["class_raw"] = self.api.get_disabled_in_class(
                        did, host=block["ctrl_host"])
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("class %s: %s", did, err)
                try:
                    block["loc_mode"] = self.api.get_location_frequency(
                        did, host=block["ctrl_host"])
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("loc_mode %s: %s", did, err)

                imei = dev.get("imei")
                # Wymuś GPS tylko gdy minął interwał GPS i reguły na to pozwalają
                if gps_due and imei and self._should_force_gps(block.get("location")):
                    try:
                        self.api.ask_location(imei, host=block.get("ctrl_host"))
                        if self._gps_wait > 0:
                            time.sleep(self._gps_wait)  # wątek executora — OK
                    except Exception as err:  # noqa: BLE001
                        _LOGGER.debug("ask_location %s: %s", did, err)
                # Odczyt lokalizacji ZAWSZE przy read_due (świeża pozycja + bateria)
                try:
                    block["location"] = self.api.location_last(int(did), imei)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("location %s: %s", did, err)

            try:
                self.notify = self.api.get_notify_status() or self.notify
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("notify: %s", err)
            if gps_due:
                self._last_gps = mono
            self._last_health = mono

        return data

    async def async_force_location_now(self, did) -> None:
        """Przycisk: wymuś GPS i od razu odczytaj pozycję, z pominięciem interwałów."""
        did = str(did)
        block = dict((self.data or {}).get(did) or {})
        info = block.get("info", {}) or {}
        imei = info.get("imei")
        host = block.get("ctrl_host")
        if not imei:
            return

        def work():
            try:
                self.api.ask_location(imei, host=host)
                if self._gps_wait > 0:
                    time.sleep(self._gps_wait)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("ask_location(btn) %s: %s", did, err)
            return self.api.location_last(int(did), imei)

        loc = await self.hass.async_add_executor_job(work)
        new = {k: dict(v) for k, v in (self.data or {}).items()}
        new.setdefault(did, {})["location"] = loc
        self._last_gps = time.monotonic()
        self.async_set_updated_data(new)
