"""Nieoficjalny klient API Stelio Tracker (reverse-engineered, apka v1.0.9).

Koperta: 3c3c + idx(1) + iv(16) + hmac_sha256_hex(64) + ct_hex + 2f2f
Szyfr: AES-256-CTR, integralność HMAC-SHA256. Kod sync; w HA wołany przez executor.

Część komend sterujących (ask_location, tryb lekcyjny) apka kieruje na host
konkretnego urządzenia (last_online_ip z deviceStatus); obsługujemy to przez
parametr host=..., z fallbackiem na host domyślny.
"""
from __future__ import annotations
import hmac, hashlib, random, json, time
import requests
from Crypto.Cipher import AES

from .const import VERSION_GUARD

_IV_SUFFIX = ["!mXnPGMeO8Xi@GkT", "uJfOmj7O3XHSRj5b", "Rt3Bn!BYDSSkyNzV",
              "rVM92NHRu!j*Qb^^", "@rtUcxScGPK&LdVg"]
_AES_KEYS = ["su6lmuo9a6NgaFUMANWRz0OvgCl3JL0t", "eJRoYBlux@$9ZPbmHU#drC%sLZw^a9Sl",
             "y2mKusCvDTxAe$UJcFJOM7C8el$L6o^R", "nGZkr88fdLYSfZYxg4PlkL^*HpGIHKSX",
             "e&tJRUol6py7aIZmiV#Zi$uij2sU9DiL", "RuBrakydnjb^DOX@yomQYziZIuHv0r6M",
             "FLaltOoogH#dR#scv%OBS6kxvrC4cEuO"]


def _hmac_hex(k: str, m: str) -> str:
    return hmac.new(k.encode(), m.encode(), hashlib.sha256).hexdigest()


def _rand_iv(n: int = 16) -> str:
    out = []
    for _ in range(n):
        k = random.randint(0, 2)
        out.append(chr(random.randint(65, 90)) if k == 0
                   else chr(random.randint(48, 57)) if k == 1
                   else chr(random.randint(97, 122)))
    return "".join(out)


def enc(plaintext: str) -> str:
    L = len(plaintext); x = L % 6
    if x > 5: x = L % 3
    if x == 0: x = L % 2
    idx = 5 if x == 0 else x
    i = idx - 1; iv = _rand_iv(16)
    ct = AES.new(_AES_KEYS[i].encode(), AES.MODE_CTR, nonce=b"",
                 initial_value=iv.encode()).encrypt(plaintext.encode()).hex()
    return "3c3c" + str(idx) + iv + _hmac_hex(iv + _IV_SUFFIX[i], ct) + ct + "2f2f"


def dec(env: str) -> str:
    i = int(env[4:5]); iv = env[5:21]; tag = env[21:85]; ct = env[85:len(env) - 4]
    if _hmac_hex(iv + _IV_SUFFIX[i - 1], ct) != tag:
        raise ValueError("HMAC mismatch")
    return AES.new(_AES_KEYS[i - 1].encode(), AES.MODE_CTR, nonce=b"",
                   initial_value=iv.encode()).decrypt(bytes.fromhex(ct)).decode()


class StelioAuthError(Exception):
    """Błędne dane logowania lub wygasły token."""


class StelioBusyError(Exception):
    """Serwer przeciążony/limit (kod 555/501) — spróbuj później."""


_BUSY_CODES = (555, 501)


class StelioApi:
    def __init__(self, host: str, username: str, password: str,
                 login_type: int = 1, country: str | None = None,
                 language: str = "14") -> None:
        self._host = host
        self._base = f"https://{host}/watchxr"
        self._user = username
        self._pass = password
        self._type = login_type
        self._country = country
        self._lang = language
        self._token: str | None = None
        self._s = requests.Session()
        self._s.headers.update({
            "Content-Type": "text/plain;charset=UTF-8",
            "User-Agent": "okhttp/ion",
        })

    @property
    def token(self) -> str | None:
        return self._token

    def _base_for(self, host: str | None) -> str:
        return f"https://{host}/watchxr" if host else self._base

    def _call(self, path: str, payload: dict, host: str | None = None) -> dict:
        payload.setdefault("version", VERSION_GUARD)
        r = self._s.post(self._base_for(host) + path, data=enc(json.dumps(payload)), timeout=20)
        r.raise_for_status()
        body = r.text.strip()
        return json.loads(dec(body)) if body.startswith("3c3c") else json.loads(body)

    def login(self, retries: int = 1, backoff: float = 5.0) -> dict:
        p = {"username": self._user, "pwd": self._pass, "type": str(self._type),
             "languageType": self._lang, "app-version": "Android-StelioTracker-1.0.9"}
        if self._country:
            p["country"] = self._country
        last = None
        for attempt in range(retries):
            res = self._call("/user/login", p)
            code = res.get("code")
            if code == 0:
                rb = res.get("resultBean") or {}
                self._token = rb.get("token") or res.get("token")
                if not self._token:
                    raise StelioAuthError(f"Brak tokenu w odpowiedzi: {res}")
                return res
            if code in _BUSY_CODES:
                last = code
                if attempt < retries - 1:
                    time.sleep(backoff * (attempt + 1))  # 4s, 8s, ...
                    continue
                raise StelioBusyError(f"Serwer zajęty (code={code})")
            raise StelioAuthError(f"Login code={code} msg={res.get('msg')}")
        raise StelioBusyError(f"Serwer zajęty (code={last})")

    def _authed(self, path: str, payload: dict, host: str | None = None) -> dict:
        if not self._token:
            self.login()
        payload["token"] = self._token
        res = self._call(path, payload, host=host)
        if res.get("code") in (401, 402, 403):
            self.login()
            payload["token"] = self._token
            res = self._call(path, payload, host=host)
        return res

    # — odczyty (host domyślny) —
    def device_list(self) -> list[dict]:
        res = self._authed("/watchAppUser/getbindDeviceListPost", {})
        return res.get("deviceList") or res.get("List") or []

    def location_last(self, did: int, imei: str) -> dict:
        return self._authed("/location/getlast/searchPost", {"imei": imei, "did": did})

    def health_last(self, did: int) -> dict:
        return self._authed("/heath/getLastAllPost", {"did": did})

    def device_status(self, did: int) -> dict:
        return self._authed("/common/deviceStatusGetByAppPost", {"did": did})

    # — sterowanie (host urządzenia, fallback domyślny) —
    def ask_location(self, imei: str, host: str | None = None) -> dict:
        return self._authed("/controllerDevice/ask/localtionPost", {"imei": imei}, host=host)

    # kafelki menu (host domyślny)
    def set_device_status(self, did: int, imei: str, *, weather: int,
                          game: int, ai: int, spotify: int) -> dict:
        return self._authed("/common/deviceStatusSetByAppPost", {
            "did": did, "imei": imei,
            "weather_status": weather, "game_status": game,
            "ai_status": ai, "spotify_status": spotify,
        })

    # powiadomienia apki (per konto, host domyślny)
    def get_notify_status(self) -> dict:
        res = self._authed("/sys/getNotifyStatusPost", {})
        return res.get("resultBean") or res.get("requestObject") or res

    def set_notify(self, values: dict) -> dict:
        keys = ("arriveHome", "sos", "location", "addFriend", "step", "uploadPhoto",
                "phoneLog", "cost", "upgrade", "fence", "phoneVoice", "phoneVibration")
        payload = {k: int(values.get(k, 0)) for k in keys}
        return self._authed("/sys/setNotifyStatus", payload)

    # tryb lekcyjny (host urządzenia)
    def get_disabled_in_class(self, did: int, host: str | None = None) -> str:
        res = self._authed("/app/getDisabledInClassPost", {"did": did}, host=host)
        for src in (res.get("resultBean"), res.get("requestObject"), res):
            if isinstance(src, dict) and src.get("disabledInClass") is not None:
                return str(src.get("disabledInClass") or "")
        return ""

    def set_disabled_in_class(self, did: int, imei: str, value: str,
                              host: str | None = None) -> dict:
        return self._authed("/app/setDisabledInClass",
                             {"imei": imei, "d_id": did, "disabledInClass": value},
                             host=host)

    # częstotliwość lokalizacji ("0"/"1"/"2" = co 9 min / co godzinę / manualnie)
    def get_location_frequency(self, did: int, host: str | None = None) -> str | None:
        res = self._authed("/app/getLocationFrequencyPost", {"did": did}, host=host)
        for src in (res.get("resultBean"), res.get("requestObject"), res):
            if isinstance(src, dict) and src.get("time") is not None:
                return str(src.get("time"))
        return None

    def set_location_frequency(self, did: int, imei: str, value: str,
                               host: str | None = None) -> dict:
        return self._authed("/app/LocationFrequencyPost",
                             {"did": did, "imei": imei, "time": str(value)},
                             host=host)
