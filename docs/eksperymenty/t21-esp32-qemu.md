# T21: detektor anomalii na ESP32 w QEMU

Etap 5, zadanie T21. Model anomalii prądu wrzeciona z [T20](../detekcja.md) (int8) działa w firmware na
emulowanym ESP32 i podnosi **lokalny alarm bez chmury i bez sieci**. To realizacja kontroli **KP04** z
[bezpieczenstwo.md](../bezpieczenstwo.md): urządzenie brzegowe A11 w strefie Z1 wykrywa skutek podmiany G-code
(zagrożenie **ZG10**) także wtedy, gdy kanał C03 do reszty zakładu nie działa albo jest przejęty.

## Wynik w skrócie

Firmware na emulowanym ESP32 wykrywa wszystkie anomalie ze zbioru testowego T19 i nie alarmuje przy pracy
normalnej. Alarm pada w tej samej chwili co w modelu int8 z T20 w każdej próbce, więc emulacja nie zmienia
decyzji modelu (ryzyko 3 z [karty projektu](../karta-projektu.md) nie wystąpiło).

| Uruchomienie | Anomalie z alarmem | Normalne z alarmem | Opóźnienie śr. | Opóźnienie min. | Opóźnienie maks. | Zgodne z T20 (int8) |
|---|---|---|---|---|---|---|
| ESP32 w QEMU (int8) | 32/32 | 0/20 | 2,2 s | 0,9 s | 2,8 s | 52/52 |

Na wariant (po 8 próbek anomalii i po 10 próbek normalnych):

| Wariant | Etykieta | Z alarmem | Opóźnienie śr. |
|---|---|---|---|
| `blat-stolu` | normalny | 0/10 | — |
| `front-szafki` | normalny | 0/10 | — |
| `posuw-t16` | anomalia | 8/8 | 1,2 s |
| `posuw-front` | anomalia | 8/8 | 2,6 s |
| `glebokosc-blat` | anomalia | 8/8 | 2,4 s |
| `posuw-subtelny` | anomalia | 8/8 | 2,6 s |

Obliczenie jednego okna (cechy i decyzja int8) zajmuje w emulatorze średnio 52 µs, czyli ułamek promila
przesunięcia okna (500 ms). Opóźnienie detekcji wynika więc z samego okna i reguły dwóch kolejnych okien, a nie
z mocy obliczeniowej. QEMU nie odwzorowuje taktowania ESP32 co do cyklu, więc ten czas traktujemy jako
orientacyjny.

Liczby pochodzą z logu UART [`evidence/etap-5/t21-uart.log`](../../evidence/etap-5/t21-uart.log) i zestawienia
[`evidence/etap-5/t21-wyniki.csv`](../../evidence/etap-5/t21-wyniki.csv). Test
[`test_esp32_t21.py`](../../tests/skrypty/test_esp32_t21.py) pilnuje, że tabele powyżej zgadzają się z logiem.

## Jak to działa

```text
edge-ai/dane/test/*.csv ──(scripts/esp32_t21.py dane, przy budowaniu)──▶ dane_testowe.h ─┐
edge-ai/model/model_anomalii.h (T20) ────────────────────────────────────────────────────┼─▶ firmware (ESP-IDF)
edge-ai/firmware/main/main.c ────────────────────────────────────────────────────────────┘        │
                                                         QEMU esp32, -nic none, kontener bez sieci │
                                     evidence/etap-5/t21-uart.log ◀── UART0 ◀────────────────────────┘
                                     evidence/etap-5/t21-wyniki.csv ◀── scripts/esp32_t21.py wyniki (+ T20)
```

- **Firmware** [`edge-ai/firmware/`](../../edge-ai/firmware/) (ESP-IDF, C): odtwarza próbki testowe T19 tak, jak
  czujnik prądu podawałby odczyty co 100 ms, liczy okno 20 odczytów z przesunięciem 5, cechy *Flatten* (średnia,
  minimum, maksimum, odchylenie standardowe), decyzję int8 z nagłówka T20 i alarmuje po dwóch kolejnych oknach z
  anomalią. Próbki (prąd w mA, `uint16`) generuje przy budowaniu
  [`scripts/esp32_t21.py`](../../scripts/esp32_t21.py) z `edge-ai/dane/manifest.csv`, więc firmware zawsze
  używa danych z repozytorium. Cechy firmware liczy w `double`, jak skrypt T20, a decyzję w `int8`/`int32`.
- **Alarm lokalny:** wiersz `ALARM plik=… t_ms=… gpio2=1` w logu UART w chwili detekcji i stan wysoki na GPIO2
  (dioda na płytce). Nic nie wychodzi poza urządzenie; wysyłanie alarmów do dashboardu to T27.
- **Bez sieci, trzy razy:** firmware jest zbudowany bez Wi-Fi i stosu TCP/IP (`MINIMAL_BUILD`, w logu nie ma
  komunikatów sterownika `wifi:`, `esp_netif` ani `lwip`), QEMU startuje z `-nic none` (bez emulowanej karty Ethernet, którą
  `idf.py qemu` dodaje domyślnie), a kontener z `--network none` (w logu: interfejsy kontenera `lo`).
- **Czas w logu** to czas próbki (znacznik odczytu), a nie zegar ścienny: 52 próbki po 24–32 s to ok. 25 minut
  danych, które emulator przetwarza w kilka sekund. Dzięki temu opóźnienie detekcji liczymy tak samo jak w T20
  i porównujemy z nim co do milisekundy.

## Opóźnienie detekcji

Tak jak w [T20](../detekcja.md#jak-liczymy-metryki): od początku anomalii (pierwszy odczyt, w którym prąd różni
się od tego samego przebiegu z legalnym programem, kolumna `poczatek_anomalii_ms` z
`edge-ai/model/wyniki-testu.csv`) do końca okna, w którym firmware podniósł alarm (`alarm_esp32_ms`). Najkrótsze
opóźnienie (0,9 s) to atak z T16, w którym prąd rośnie skokowo w pierwszym przejściu frezu; najdłuższe (2,8 s)
to subtelne anomalie, przy których potrzeba pełnego okna z nowym stanem pracy i drugiego okna do potwierdzenia.
Reguła W4 (prąd powyżej 20 A) wykrywa tylko atak z T16, średnio po 7,6 s.

## Uruchomienie

```bash
make t21   # pierwszy raz pobiera obraz ESP-IDF (ok. 4 GB), potem ok. 1 min: budowanie, QEMU, zestawienie
```

Skrypt [`scripts/esp32_t21.sh`](../../scripts/esp32_t21.sh) uruchamia przypięty obraz
`espressif/idf:v6.1.1` (`sha256:2b4f966c37eaedc19542b0637a5f850b2eff9478d8e858192aa0073d92c2dc91`), który ma
ESP-IDF, kompilator Xtensa i `qemu-system-xtensa` z maszyną `esp32` (fork Espressif). Buduje firmware
(`idf.py build`), skleja obraz pamięci flash 4 MB (`esptool merge-bin`), uruchamia QEMU i czeka na wiersz
`KONIEC` w logu UART. Potem `scripts/esp32_t21.py wyniki` zestawia wynik każdej próbki z T20 i zapisuje
`t21-wyniki.csv`. `make t21 T21_WYJSCIE=katalog` zapisuje wynik gdzie indziej (tak robi CI).

Job `esp32` w CI uruchamia `make t21` przy każdej zmianie w `edge-ai/`, skrypcie T21 albo dowodach Etapu 5 i
sprawdza, że świeży `t21-wyniki.csv` jest identyczny z plikiem w repozytorium. Zmiana modelu (`make t20`) albo
danych (`make t19`) wymaga więc ponownego `make t21` i aktualizacji tabel wyżej.

## Ograniczenia

- QEMU emuluje procesor i pamięć ESP32, ale nie przetwornik ADC ani czujnik prądu: próbki są wkompilowane w
  firmware. Na płytce źródłem odczytów byłby ADC z przekładnikiem prądowym, a pętla detekcji zostaje ta sama.
- Czas obliczeń z emulatora jest orientacyjny (brak taktowania co do cyklu); na prawdziwym ESP32 przy 240 MHz
  rząd wielkości jest ten sam, bo okno to kilkadziesiąt operacji na 20 liczbach i 16 skupiskach.
- Alternatywa z Edge Impulse (biblioteka C++ z *Deployment* w T20) nie jest wbudowana: firmware używa
  `model_anomalii.h`, którego zgodność z Pythonem pilnuje test T20.
