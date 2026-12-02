# Etap 5 — Edge AI i detekcja anomalii

Data: 2026-12-02

## Cel

Zbudować detektor anomalii prądu wrzeciona obrabiarki CNC, który działa na urządzeniu brzegowym przy maszynie i podnosi lokalny alarm bez połączenia z chmurą. Według instrukcji oddajemy zbiory danych (treningowy bez danych z ataku i testowy), model detekcji anomalii (TinyML) zoptymalizowany przez kwantyzację dla ESP32, raport z metryk (Detection Rate, False Positive Rate, Detection Latency) i działający mechanizm detekcji z alarmem lokalnym.

Detektor jest kontrolą **KP04** z [modelu zagrożeń](../bezpieczenstwo.md): wykrywa skutek podmiany G-code (zagrożenie **ZG10**, eksperyment T16 z [Etapu 4](etap-4.md)) na samej obrabiarce, także gdy kanał do reszty zakładu nie działa albo jest przejęty.

## Co zrobiliśmy

1. **Dane prądu wrzeciona** (T19, [docs/eksperymenty/t19-dane-pradu.md](../eksperymenty/t19-dane-pradu.md)): generator [dane_pradu_t19.py](../../scripts/dane_pradu_t19.py) wykonuje programy G-code tym samym kodem co obrabiarka w labie ([wtsim/cnc.py](../../lab/obrazy/sim/wtsim/cnc.py): parser, model prądu, szum ±4 %) i próbkuje prąd co 100 ms. Anomalie powstają tak jak w ataku z T16: zamiana jednego tokenu w programie (posuw albo głębokość). Zbiory w formacie CSV Edge Impulse są w [edge-ai/dane/](../../edge-ai/dane/) (`make t19`).
2. **Model anomalii i kwantyzacja** (T20, [docs/detekcja.md](../detekcja.md)): okno 2 s z przesunięciem 0,5 s, cechy *Flatten* (średnia, minimum, maksimum, odchylenie standardowe), *Anomaly detection (K-means)* z 16 skupiskami, próg z walidacji i alarm po dwóch kolejnych oknach. To ten sam impuls, który zespół ustawia w Edge Impulse; w repozytorium model liczy skrypt [model_anomalii_t20.py](../../scripts/model_anomalii_t20.py) (`make t20`), który zapisuje też wersję int8 jako nagłówek C [model_anomalii.h](../../edge-ai/model/model_anomalii.h) (parametry 160 B).
3. **Detektor na ESP32 w QEMU** (T21, [docs/eksperymenty/t21-esp32-qemu.md](../eksperymenty/t21-esp32-qemu.md)): firmware ESP-IDF w [edge-ai/firmware/](../../edge-ai/firmware/) odtwarza próbki testowe jak czujnik prądu, liczy okna, decyzję int8 z nagłówka T20 i alarmuje wierszem `ALARM` w logu UART oraz stanem wysokim na GPIO2. Firmware jest zbudowany bez Wi-Fi i stosu TCP/IP, QEMU startuje bez karty sieciowej, a kontener bez sieci (`make t21`).

Najważniejsze decyzje:

- **Anomalie prądowe, a nie drgania**, bo tak brzmi scenariusz Wood-Tech CNC, a prąd wrzeciona to sygnał, który zmienia podmiana posuwu albo głębokości w G-code.
- **Dane z generatora, a nie z nagrania labu.** Obrabiarka w labie publikuje telemetrię co 1 s, a okno cech potrzebuje gęstszego próbkowania. Generator używa tego samego modelu prądu co lab, a test sprawdza, że w każdym stanie maszyny średni prąd z generatora mieści się w 5 % telemetrii z incydentu T17.
- **Trening tylko na pracy normalnej.** Detektor uczy się, jak wygląda norma, i nie widzi żadnego przebiegu z ataku, więc wykrywa też odmiany ataku, których nie znał (trzy z czterech wariantów testowych to nie jest dokładny atak z T16).
- **Punkt odniesienia to reguła progowa W4 z Etapu 4** (prąd powyżej 20 A). Model ma sens tylko wtedy, gdy wykrywa więcej niż ten próg i nie podnosi fałszywych alarmów.
- **Model odtwarzalny bez konta w chmurze.** Ten sam impuls liczymy w Pythonie bez zewnętrznych bibliotek, więc metryki da się sprawdzić `make t20` i testem, a firmware używa nagłówka C wprost.

## Dowody

Liczby pochodzą z plików w [edge-ai/](../../edge-ai/README.md) i [evidence/etap-5/](../../evidence/etap-5/README.md), a tabele są skopiowane z dokumentów T19–T21 (test pilnuje, że się zgadzają). Wycinki są skopiowane z plików (pierwsza linia bloku to ścieżka pliku w repozytorium).

### Zbiory danych

Podział zbiorów z [T19](../eksperymenty/t19-dane-pradu.md#podział-zbiorów):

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

Zbiór treningowy ma 60 próbek wyłącznie z legalnych programów, a testowy 52 próbki: 20 normalnych z innymi ziarnami szumu niż w treningu i 32 anomalie, po 8 na wariant. Wariant `posuw-t16` to dokładnie atak z T16 (posuw `F3000` → `F9000`, ten sam skrót SHA-256 programu co w Etapie 4), pozostałe to ta sama technika na innym programie albo ostrożniejszy atakujący. Każdy plik ma wpis w manifeście:

```text
# edge-ai/dane/manifest.csv
plik,zbior,etykieta,wariant,program,sha256,ziarno,probki,prad_max_A,w4_powyzej_20A
trening/normalny.blat-stolu-01.csv,trening,normalny,blat-stolu,blat-stolu.nc,7633861ec8c20eaefcc9a85f6a22098be069b8c76e4ca82041faf51f3c9d3e25,1001,265,11.611,nie
test/anomalia.posuw-t16-01.csv,test,anomalia,posuw-t16,blat-stolu.nc,cc20b398df902a87a97ffa7f1fce92d18c1a3e74974c653879a2d1e38c8c18ea,6001,263,28.860,tak
test/anomalia.posuw-front-01.csv,test,anomalia,posuw-front,front-szafki.nc,e26ad994ee5ef3d2753a72bc796ceccc3f63f5418d96e7c190a7528686cb4163,6101,295,10.510,nie
```

Próbka to CSV Edge Impulse: znacznik czasu w ms i prąd wrzeciona w amperach.

```text
# edge-ai/dane/test/anomalia.posuw-front-01.csv
timestamp,prad_A
0,0.297
100,0.302
200,0.290
```

### Metryki modelu

Metryki z [T20](../detekcja.md#wynik-w-skrócie) na zbiorze testowym. DR to odsetek próbek z anomalią, w których padł alarm, FPR odsetek próbek normalnych z alarmem, a opóźnienie liczymy od pierwszego odczytu, w którym prąd różni się od przebiegu z legalnym programem, do końca okna z alarmem ([definicje](../detekcja.md#jak-liczymy-metryki)).

| Metoda | DR (wykryte anomalie) | FPR (alarm na normie) | Opóźnienie śr. | Opóźnienie maks. |
|---|---|---|---|---|
| model float | 32/32 (100 %) | 0/20 (0 %) | 2,1 s | 3,1 s |
| model int8 | 32/32 (100 %) | 0/20 (0 %) | 2,2 s | 2,8 s |
| reguła W4 (> 20 A) | 8/32 (25 %) | 0/20 (0 %) | 7,6 s | 7,6 s |

| Wariant | Float: wykryte | Float: opóźnienie śr. | Int8: wykryte | Int8: opóźnienie śr. | W4: wykryte | W4: opóźnienie śr. |
|---|---|---|---|---|---|---|
| `posuw-t16` | 8/8 | 1,1 s | 8/8 | 1,2 s | 8/8 | 7,6 s |
| `posuw-front` | 8/8 | 2,5 s | 8/8 | 2,6 s | 0/8 | — |
| `glebokosc-blat` | 8/8 | 2,4 s | 8/8 | 2,4 s | 0/8 | — |
| `posuw-subtelny` | 8/8 | 2,6 s | 8/8 | 2,6 s | 0/8 | — |

Wynik każdej próbki testowej jest w [wyniki-testu.csv](../../edge-ai/model/wyniki-testu.csv). Przy ataku z T16 model alarmuje 1,1 s po początku anomalii, a reguła W4 dopiero w drugim, głębszym przejściu frezu. Wariant `posuw-front` ma niższy prąd maksymalny niż legalny blat, więc progu nie przekracza nigdy:

```text
# edge-ai/model/wyniki-testu.csv
plik,etykieta,wariant,okna,okna_powyzej_progu,wynik_max,poczatek_anomalii_ms,alarm_ms,alarm_int8_ms,w4_ms
test/normalny.blat-stolu-01.csv,normalny,blat-stolu,49,0,-0.001,,,,
test/anomalia.posuw-t16-01.csv,anomalia,posuw-t16,49,30,11.507,8800,9900,9900,16400
test/anomalia.posuw-front-01.csv,anomalia,posuw-front,56,19,0.535,8600,11400,11400,
```

Kwantyzacja do int8 nie zmienia DR ani FPR. Zmienia opóźnienie o jedno okno w części próbek, bo gruboziarnisty krok przesuwa granice skupisk. Model int8 to stałe w nagłówku C:

```text
# edge-ai/model/model_anomalii.h
#define WT_OKNO 20
#define WT_KROK 5
#define WT_CECHY 4
#define WT_SKUPISKA 16
#define WT_OKIEN_DO_ALARMU 2
```

### Alarm lokalny na ESP32

Wynik firmware na emulowanym ESP32 z [T21](../eksperymenty/t21-esp32-qemu.md#wynik-w-skrócie):

| Uruchomienie | Anomalie z alarmem | Normalne z alarmem | Opóźnienie śr. | Opóźnienie min. | Opóźnienie maks. | Zgodne z T20 (int8) |
|---|---|---|---|---|---|---|
| ESP32 w QEMU (int8) | 32/32 | 0/20 | 2,2 s | 0,9 s | 2,8 s | 52/52 |

Firmware startuje bez sieci, a alarm to wiersz w logu UART i stan wysoki na GPIO2 w chwili detekcji. Na końcu firmware podsumowuje wszystkie próbki:

```text
# evidence/etap-5/t21-uart.log
# kontener: docker run --network none (brak interfejsów sieciowych poza lo)
MODEL okno=20 krok=5 cechy=4 skupiska=16 okien_do_alarmu=2 parametry_int8=160 B
SIEC brak: firmware bez Wi-Fi i stosu TCP/IP, alarm lokalny (UART, GPIO2)
ALARM plik=test/anomalia.posuw-t16-01.csv t_ms=9900 gpio2=1
WYNIK plik=test/anomalia.posuw-t16-01.csv etykieta=anomalia okna=49 okna_anomalii=30 alarm_ms=9900
ALARM plik=test/anomalia.posuw-front-01.csv t_ms=11400 gpio2=1
KONIEC anomalie_z_alarmem=32/32 normalne_z_alarmem=0/20
```

Alarm ESP32 pada w tej samej milisekundzie próbki co alarm modelu int8 z T20 (kolumna `zgodny_z_t20`):

```text
# evidence/etap-5/t21-wyniki.csv
plik,etykieta,wariant,okna,okna_anomalii,poczatek_anomalii_ms,alarm_esp32_ms,alarm_int8_t20_ms,opoznienie_ms,zgodny_z_t20
test/anomalia.posuw-t16-01.csv,anomalia,posuw-t16,49,30,8800,9900,9900,1100,tak
test/anomalia.posuw-front-01.csv,anomalia,posuw-front,56,19,8600,11400,11400,2800,tak
```

Obliczenie jednego okna (cechy i decyzja int8) zajmuje w emulatorze średnio 52 µs, więc opóźnienie detekcji wynika z długości okna i reguły dwóch okien, a nie z mocy obliczeniowej.

### Testy

| Polecenie | Co sprawdza |
|---|---|
| `make unit` | zbiory w repozytorium są dokładnie wynikiem generatora, trening nie ma danych z ataku, zbiory są rozłączne, model prądu zgadza się z telemetrią z T17 (T19); metryki i tabele w `docs/detekcja.md` zgadzają się z `model_anomalii.json`, decyzje float i int8 zgadzają się na co najmniej 98 % okien, nagłówek C daje te same decyzje co Python (T20); log UART i zestawienie T21 są spójne; to sprawozdanie zgadza się z dokumentami T19–T21 i dowodami |
| `make t21` | firmware buduje się i działa w QEMU bez sieci; job `esp32` w CI porównuje świeży `t21-wyniki.csv` z plikiem w repozytorium |

## Wnioski

1. **Model wykrywa więcej niż próg i wcześniej.** Na tych samych danych model int8 wykrywa 32 z 32 anomalii bez fałszywego alarmu, a reguła W4 tylko 8 z 32 (dokładny atak z T16) i średnio po 7,6 s zamiast 1,2 s. Atakujący, który podniesie posuw ostrożniej albo zmieni inny program, przechodzi pod progiem 20 A, ale nie przez model, bo ten rozpoznaje, że okno nie pasuje do żadnego znanego stanu pracy.
2. **Kwantyzacja i emulacja nie zmieniają decyzji.** Int8 zachowuje DR i FPR, a firmware na ESP32 alarmuje w tej samej chwili co model int8 w Pythonie w 52 z 52 próbek. Model mieści się w 160 B parametrów, więc ESP32 ma duży zapas pamięci i czasu.
3. **Alarm działa bez chmury i bez sieci.** Detektor nie potrzebuje brokera, zapory ani logów z innych urządzeń, więc działa także wtedy, gdy atakujący jest już w strefie Z1 albo kanał do IDMZ nie działa. To uzupełnia wskaźniki W1–W3 z Etapu 4, które widać tylko w logach i ruchu sieci.
4. **Detekcja nie zastępuje integralności programu.** Model widzi skutek podmiany (inne obciążenie wrzeciona), więc alarmuje dopiero po rozpoczęciu złej obróbki, średnio po ok. 2 s. Zapobiega podmianie dopiero podpis G-code i HTTPS (KO11) wdrożone w korekcie architektury; detektor zostaje jako druga linia obrony (KP04).
5. Alarmy z detektora i wskaźniki W1–W4 trafią do dashboardu bezpieczeństwa (T27), a krótki pokaz alarmu do scenariusza demo na obronę (T24).

## Problemy i ograniczenia

- **Dane z symulacji.** Prąd pochodzi z modelu symulatora z szumem ±4 %. Na prawdziwej obrabiarce dochodzą zużycie frezu, różne materiały i nowe programy. Każdy nowy legalny program trzeba dodać do treningu, inaczej będzie fałszywym alarmem.
- **Podmiana, która nie zmienia prądu, przechodzi.** Inne współrzędne X/Y przy tym samym posuwie i głębokości dają ten sam przebieg prądu. Tę lukę zamyka tylko integralność programu (KO11).
- **Pierwsze sekundy złej obróbki już się dzieją.** Opóźnienie 0,9–2,8 s oznacza, że alarm ma zatrzymać maszynę przed końcem programu, a nie zapobiec pierwszemu przejściu.
- **QEMU nie emuluje ADC ani czujnika prądu.** Próbki są wkompilowane w firmware, a czas obliczeń z emulatora jest orientacyjny (brak taktowania co do cyklu). Na płytce źródłem odczytów byłby ADC z przekładnikiem prądowym, a pętla detekcji zostaje ta sama.
- **Edge Impulse po stronie zespołu.** Impuls w Edge Impulse odtwarza model z repozytorium, ale wyniki z *Model testing* zespół wpisuje do tabeli w [docs/detekcja.md](../detekcja.md#edge-impulse) po założeniu projektu. Firmware używa nagłówka `model_anomalii.h`, a nie biblioteki C++ z *Deployment*.
- **Zbiór testowy jest mały** (52 próbki, po 8 na wariant anomalii). Wystarcza do porównania modelu z regułą W4, ale DR i FPR równe dokładnie 100 % i 0 % nie oznaczają, że detektor nigdy się nie pomyli.
