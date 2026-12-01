# Stelio Junior Watch — integracja Home Assistant (nieoficjalna)

Łączy zegarek **Stelio Junior Pro AI 4G** z Home Assistant przez chmurę
używaną przez aplikację Stelio Tracker (odtworzone API, backend Lagenio).
Tylko dla własnego konta i własnego zegarka.

## Co dostajesz (jedno urządzenie HA na zegarek)
- **device_tracker** — pozycja na mapie (GPS/LBS), dokładność, adres, bateria, flaga SOS
- **Sensory** — bateria, tętno, SpO2, kroki, dystans, kalorie
- **Binary sensor** — SOS
- **Przycisk** — „Odśwież lokalizację" (wymusza fix na zegarku)

## Instalacja
1. Skopiuj folder `custom_components/stelio` do `config/custom_components/` w HA.
   Docelowo: `config/custom_components/stelio/…`
2. Zrestartuj Home Assistant.
3. **Ustawienia → Urządzenia i usługi → Dodaj integrację → „Stelio"**.
4. Podaj login i hasło z aplikacji Stelio Tracker, wybierz typ (e-mail/telefon).
   Serwer zostaw domyślny (`lagenio.com.cn`); zmień tylko jeśli logowanie nie działa
   (alternatywy: `appawsus.lagenio.net`, `lagenio.vip`).
5. Interwał odpytywania zmienisz w opcjach integracji (domyślnie 600 s).

## Uwagi
- To **nieoficjalne** API — aktualizacja aplikacji może zmienić format i zepsuć integrację.
- Nie ustawiaj zbyt krótkiego interwału (min. 120 s) — ryzyko blokady konta.
- Logujesz się tym samym kontem co w telefonie; działa równolegle z aplikacją.
- `pycryptodome` instaluje się automatycznie (jest w `manifest.json`).

## HACS (opcjonalnie)
Można dodać jako custom repository (kategoria *Integration*), jeśli wrzucisz to repo na GitHuba.

## Dodatkowe encje (wersja rozszerzona)
- **Przełączniki kafelków**: Pogoda, Gry, AI.
- **Tryb lekcyjny** (`switch`) — włącza/wyłącza wszystkie zdefiniowane sloty wyciszenia. Sloty (nazwa, godziny, dni) definiujesz w aplikacji Stelio; HA włącza/wyłącza je zbiorczo. Atrybut `schedule` pokazuje aktualny harmonogram.
- **Powiadomienia konta** (`switch`, kategoria *Konfiguracja*): SOS, Strefa, Dotarł do domu, Lokalizacja, Kroki, Dodanie znajomego, Nowe zdjęcie, Bilingi, Saldo, Aktualizacja oraz dźwięk/wibracja powiadomień w telefonie. Dotyczą całego konta (nie pojedynczego zegarka) — zebrane pod urządzeniem „Stelio (konto)".

### Uwaga o komendach sterujących
Odczyty (lokalizacja, zdrowie, bateria, status) potwierdzone działają. Komendy zapisujące, które apka kieruje na serwer konkretnego zegarka (wymuszenie GPS, tryb lekcyjny), integracja wysyła na `last_online_ip` z deviceStatus, a gdy go brak — na host domyślny. Jeśli któraś z tych komend nie zadziała, zgłoś — dołożymy pełne pobieranie adresu serwera urządzenia.

## Tryb lokalizacji (select) i świeżość danych
- Encja **„Tryb lokalizacji"** przełącza raportowanie zegarka: **Co 9 minut / Co godzinę / Manualnie** (endpoint LocationFrequency).
- WAŻNE – weryfikacja kolejności: wartości wysyłane to indeksy "0/1/2". Po instalacji sprawdź, czy wskazanie selecta zgadza się z aplikacją Stelio (jeśli w apce masz „Manualnie", select też powinien pokazać „Manualnie"). Jeśli jest przesunięte, kolejność w MODES w select.py trzeba zamienić.
- Gdy wybierzesz **Manualnie**, chmura nie dostaje świeżych pozycji — integracja i tak odświeża wymuszając GPS co interwał (domyślnie 1 h) oraz na żądanie przyciskiem. Gdy ostatnia pozycja jest przeterminowana, GPS jest wymuszany niezależnie od reguł WiFi/stref (inaczej integracja utyka na „w domu").
- Dla najświeższych danych przy najmniejszym zamieszaniu: ustaw **Co 9 minut** (większe zużycie baterii) albo **Co godzinę** (kompromis).
