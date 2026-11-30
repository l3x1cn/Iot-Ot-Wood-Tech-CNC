# T19: dane prądu wrzeciona do Edge Impulse

Etap 5, zadanie T19. Przygotowujemy zbiory do modelu detekcji anomalii prądu wrzeciona (T20, Edge Impulse):
zbiór **treningowy** wyłącznie z pracy normalnej i zbiór **testowy** z pracą normalną i anomaliami. Anomalie
to programy zmienione tak jak w ataku z [T16](t16-podmiana-gcode.md) (zagrożenie **ZG10**), więc detektor
z T20–T21 jest kontrolą wykrywającą skutek podmiany G-code tam, gdzie segmentacja `v1` jej nie zatrzymuje
(pozycja C, ryzyko szczątkowe).

## Skąd sygnał

Generator [`scripts/dane_pradu_t19.py`](../../scripts/dane_pradu_t19.py) (`make t19`) wykonuje programy
G-code **tym samym kodem co obrabiarka w labie**: klasa `Maszyna` z
[`wtsim/cnc.py`](../../lab/obrazy/sim/wtsim/cnc.py) (parser G-code, model prądu, szum ±4 %). Model prądu:

```text
prąd = 0,3 A (elektronika)
     + 1,2 A + 0,00008 · obroty          gdy wrzeciono pracuje
     + 0,00022 · posuw · |głębokość|     gdy frez skrawa (G1 poniżej Z0)
```

Dlaczego generator, a nie nagranie z labu: obrabiarka w labie publikuje telemetrię po MQTT co 1 s, a to za
mało na okna cech w Edge Impulse (okno 2 s miałoby dwie próbki). Generator próbkuje ten sam model co
**100 ms (10 Hz)**, bez Dockera, w kilka sekund i powtarzalnie (stałe ziarna szumu). To, że to ten sam
sygnał co w labie, sprawdza test na telemetrii z incydentu T17
([`t17-telemetria-cnc.csv`](../../evidence/etap-4/t17-telemetria-cnc.csv)): w każdym stanie maszyny (wrzeciono,
posuw, głębokość) średni prąd z generatora mieści się w 5 % średniej z labu, także w stanach ataku
(posuw 9000 mm/min). Telemetrii z labu nie wgrywamy do Edge Impulse, bo ma inną częstotliwość próbkowania.

Jedna próbka to jeden przebieg programu na świeżej maszynie: 2–5 s postoju, cały program (ruch G0/G1 trwa
1,5 s jak w labie), 2–5 s postoju. Próbka ma 24–32 s, czyli 241–322 odczyty.

## Warianty

Programy pochodzą z serwera projektów (`lab/wspolne/projekty/`, ten sam katalog serwują `v0` i `v1`). Anomalie
powstają tak jak w [`podmien_gcode.py`](../../lab/obrazy/atakujacy/podmien_gcode.py): zamiana jednego
tokenu w całym programie.

| Wariant | Program | Zmiana | Prąd maks. | W4 (> 20 A) |
|---|---|---|---|---|
| `blat-stolu` | `blat-stolu.nc` | brak (legalny, posuw 3000, przejścia Z-6 i Z-12) | 11,5–12,4 A | nie |
| `front-szafki` | `front-szafki.nc` | brak (legalny, posuw 2500, Z-4) | 5,7–6,0 A | nie |
| `posuw-t16` | `blat-stolu.nc` | `F3000` → `F9000`, dokładnie atak T16 (SHA-256 `cc20b398…` jak w T16) | 28,9–30,0 A | tak |
| `posuw-front` | `front-szafki.nc` | `F2500` → `F7500`, ta sama technika na innym programie | 10,4–11,1 A | nie |
| `glebokosc-blat` | `blat-stolu.nc` | `Z-12` → `Z-20`, głębsze drugie przejście | 17,4–18,2 A | nie |
| `posuw-subtelny` | `blat-stolu.nc` | `F3000` → `F4500`, ostrożniejszy atakujący | 16,0–16,6 A | nie |

Kolumna W4 to reguła progowa z T17 (prąd powyżej 20 A, ten sam próg co ostrzeżenie w symulatorze). Łapie
ona tylko dokładny atak z T16. Trzy pozostałe anomalie zostają pod progiem, a `posuw-front` ma nawet
niższy prąd maksymalny niż legalny blat: odróżnia go dopiero kształt przebiegu w czasie (prąd za wysoki
**jak na ten program**). To jest punkt odniesienia dla metryk modelu w T20: model ma sens, jeżeli wykrywa
więcej niż sam próg W4 przy niskim odsetku fałszywych alarmów na normie.

## Podział zbiorów

| Zbiór | Wariant | Próbek | Etykieta |
|---|---|---|---|
| trening | `blat-stolu` | 30 | `normalny` |
| trening | `front-szafki` | 30 | `normalny` |
| test | `blat-stolu` | 10 | `normalny` |
| test | `front-szafki` | 10 | `normalny` |
| test | `posuw-t16` | 8 | `anomalia` |
| test | `posuw-front` | 8 | `anomalia` |
| test | `glebokosc-blat` | 8 | `anomalia` |
| test | `posuw-subtelny` | 8 | `anomalia` |

- **Trening: 60 próbek, tylko praca normalna** (kryterium akceptacji issue #21). Detektor anomalii w
  Edge Impulse uczy się, jak wygląda norma, więc w treningu nie ma żadnego przebiegu z ataku. Pilnuje tego
  test: każdy plik treningowy ma etykietę `normalny`, program o skrócie legalnego pliku z serwera projektów
  i prąd nie wyższy niż 20 A.
- **Test: 52 próbki**, 20 normalnych i 32 anomalie (po 8 na wariant). Normalne próbki testowe mają inne
  ziarna szumu i postoju niż treningowe, więc test nie powtarza przebiegów z treningu. Norma w teście
  pozwala policzyć odsetek fałszywych alarmów (FPR), anomalie skuteczność wykrycia (DR) osobno dla każdego
  wariantu.
- Proporcja normy trening : test to 75 : 25.

## Pliki

Katalog [`edge-ai/dane/`](../../edge-ai/dane/):

| Plik | Zawartość |
|---|---|
| `trening/normalny.<wariant>-NN.csv` | próbki treningowe |
| `test/<etykieta>.<wariant>-NN.csv` | próbki testowe |
| `manifest.csv` | jedna linia na plik: zbiór, etykieta, wariant, program i jego SHA-256, ziarno, liczba odczytów, prąd maks., czy przekracza próg W4 |

Format CSV Edge Impulse: kolumna `timestamp` (ms od początku próbki, krok 100 ms) i jedna oś `prad_A`
(prąd wrzeciona w amperach, trzy miejsca po przecinku). Etykieta to część nazwy pliku przed pierwszą
kropką, więc Edge Impulse odczytuje ją z nazwy przy wgrywaniu.

## Wgranie do Edge Impulse

Projekt i konto w Edge Impulse zakłada zespół (T20). Dane wgrywamy tak:

- **Studio:** *Data acquisition* → *Upload data* → pliki z `edge-ai/dane/trening/` z kategorią *Training*,
  potem pliki z `edge-ai/dane/test/` z kategorią *Testing*; etykieta: *infer from filename*.
- **CLI** (Edge Impulse CLI, `npm install -g edge-impulse-cli`):

  ```bash
  edge-impulse-uploader --category training edge-ai/dane/trening/*.csv
  edge-impulse-uploader --category testing  edge-ai/dane/test/*.csv
  ```

Jeżeli Edge Impulse wymaga innej nazwy etykiety anomalii, nadajemy ją przy wgrywaniu (`--label`) albo
zmieniamy stałe `ETYKIETA_*` w generatorze i uruchamiamy `make t19` od nowa.

## Odtworzenie

```bash
make t19     # zbiory od nowa w edge-ai/dane/ (kilka sekund, bez labu)
make unit    # m.in. tests/skrypty/test_dane_pradu_t19.py
```

Test [`tests/skrypty/test_dane_pradu_t19.py`](../../tests/skrypty/test_dane_pradu_t19.py) sprawdza, że
pliki w repozytorium są dokładnie wynikiem generatora, że trening nie ma danych z ataku, że zbiory są
rozłączne, format CSV, opis wariantów w tym pliku i zgodność modelu prądu z telemetrią labu z T17. Zmiana
modelu prądu w `wtsim/cnc.py` albo programów na serwerze projektów wymaga więc `make t19` i aktualizacji
tabel powyżej.
