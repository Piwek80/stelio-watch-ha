DOMAIN = "stelio"

# Domyślny backend OEM (server_address=5 w apce). Alternatywy: lagenio.vip, appawsus.lagenio.net
DEFAULT_HOST = "lagenio.com.cn"
VERSION_GUARD = "YkMG%4#^4LUIunhg"   # stałe pole "version" w każdym żądaniu

CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_LOGIN_TYPE = "login_type"       # 1=email, 2=telefon
CONF_COUNTRY = "country"

# Dwa niezależne rytmy odpytywania + okno nocne
CONF_HEALTH_INTERVAL = "health_interval"       # tętno/SpO2/bateria/kroki (dzień)
CONF_LOCATION_INTERVAL = "location_interval"   # lokalizacja + wymuszenie GPS
CONF_NIGHT_START = "night_start"               # "HH:MM"
CONF_NIGHT_END = "night_end"                   # "HH:MM"
CONF_FORCE_GPS = "force_gps"                   # wymuszać GPS przy auto-odczycie lokalizacji
CONF_GPS_WAIT = "gps_wait"                     # ile sekund czekać na fix po wymuszeniu

DEFAULT_HEALTH_INTERVAL = 900      # 15 min w dzień
DEFAULT_LOCATION_INTERVAL = 3600   # 1 h
DEFAULT_NIGHT_START = "21:00"
DEFAULT_NIGHT_END = "07:00"
DEFAULT_NIGHT_INTERVAL = 3600      # w nocy wszystko raz na godzinę
DEFAULT_FORCE_GPS = True
DEFAULT_GPS_WAIT = 12              # s — zegarek potrzebuje chwili na fix GPS

CONF_SKIP_GPS_ON_WIFI = "skip_gps_on_wifi"    # nie wymuszaj GPS gdy zegarek na WiFi
CONF_NO_GPS_WIFI_MACS = "no_gps_wifi_macs"    # (opcjonalnie) tylko te MAC-i routera, oddzielone przecinkiem
CONF_NO_GPS_ZONES = "no_gps_zones"            # (opcjonalnie) ręczne strefy "lat,lng,promien_m" oddzielone ;
CONF_NO_GPS_ZONE_ENTITIES = "no_gps_zone_entities"  # strefy z HA (encje domeny zone)

DEFAULT_SKIP_GPS_ON_WIFI = True
DEFAULT_NO_GPS_WIFI_MACS = ""
DEFAULT_NO_GPS_ZONES = ""
DEFAULT_NO_GPS_ZONE_ENTITIES: list[str] = []
DEFAULT_ZONE_RADIUS = 150                      # m, gdy w strefie nie podano promienia

MIN_INTERVAL = 120                 # nie odpytuj za często (ryzyko blokady konta)
