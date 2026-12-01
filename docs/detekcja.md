# Detekcja anomalii prądu wrzeciona (T20)

Etap 5, zadanie T20. Model wykrywa pracę obrabiarki niezgodną z normą na podstawie samego prądu wrzeciona,
na urządzeniu brzegowym i bez chmury (kontrola **KP04** w [bezpieczenstwo.md](bezpieczenstwo.md)). Uczy się
wyłącznie na pracy normalnej ze zbiorów [T19](eksperymenty/t19-dane-pradu.md), a sprawdzamy go na anomaliach
w stylu ataku z [T16](eksperymenty/t16-podmiana-gcode.md) (podmiana G-code, zagrożenie **ZG10**). Punkt
odniesienia to reguła progowa **W4** z [T17](eksperymenty/t17-logi-incydentu.md): prąd powyżej 20 A.

## Wynik w skrócie

Model wykrywa wszystkie 32 anomalie ze zbioru testowego bez fałszywego alarmu na 20 próbkach normalnych,
także po kwantyzacji do int8. Reguła W4 wykrywa tylko dokładny atak z T16 (8 z 32) i robi to później, bo
prąd przekracza 20 A dopiero w drugim, głębszym przejściu frezu. Model alarmuje przy ataku z T16 już
w pierwszym przejściu.

| Metoda | DR (wykryte anomalie) | FPR (alarm na normie) | Opóźnienie śr. | Opóźnienie maks. |
|---|---|---|---|---|
| model float | 32/32 (100 %) | 0/20 (0 %) | 2,1 s | 3,1 s |
| model int8 | 32/32 (100 %) | 0/20 (0 %) | 2,2 s | 2,8 s |
| reguła W4 (> 20 A) | 8/32 (25 %) | 0/20 (0 %) | 7,6 s | 7,6 s |

Na wariant anomalii (po 8 próbek):

| Wariant | Float: wykryte | Float: opóźnienie śr. | Int8: wykryte | Int8: opóźnienie śr. | W4: wykryte | W4: opóźnienie śr. |
|---|---|---|---|---|---|---|
| `posuw-t16` | 8/8 | 1,1 s | 8/8 | 1,2 s | 8/8 | 7,6 s |
| `posuw-front` | 8/8 | 2,5 s | 8/8 | 2,6 s | 0/8 | — |
| `glebokosc-blat` | 8/8 | 2,4 s | 8/8 | 2,4 s | 0/8 | — |
| `posuw-subtelny` | 8/8 | 2,6 s | 8/8 | 2,6 s | 0/8 | — |

Wszystkie liczby pochodzą z [`edge-ai/model/model_anomalii.json`](../edge-ai/model/model_anomalii.json)
(`make t20`), a wynik każdej próbki testowej jest w
[`edge-ai/model/wyniki-testu.csv`](../edge-ai/model/wyniki-testu.csv). Test pilnuje, że tabele powyżej
zgadzają się z tymi plikami.

## Jak liczymy metryki

- **DR** (detection rate): odsetek próbek testowych z anomalią, w których padł alarm.
- **FPR** (false positive rate): odsetek próbek testowych z pracą normalną, w których padł alarm. Liczymy
  też FPR na poziomie okien (okno normalne z wynikiem powyżej progu): 0 %.
- **Opóźnienie detekcji:** od początku anomalii do chwili alarmu. Początek anomalii to pierwszy odczyt,
  w którym prąd różni się od tego samego przebiegu z legalnym programem (ten sam generator i to samo
  ziarno szumu, tylko program bez podmiany), czyli pierwsza chwila, w której frez pracuje inaczej niż
  powinien. Chwila alarmu to koniec okna, w którym alarm padł. Dla W4 to pierwszy odczyt powyżej 20 A.
- Jednostka to cała próbka testowa (jeden przebieg programu, 24–32 s), bo tak działa obrabiarka: alarm ma
  paść w trakcie programu z anomalią i nie paść w trakcie programu legalnego.

Zbiór testowy nie bierze udziału w uczeniu ani w doborze progu.

## Model

Model odtwarza impuls, który zespół ustawia w Edge Impulse (sekcja niżej), więc oba można porównać
1:1. Kod: [`scripts/model_anomalii_t20.py`](../scripts/model_anomalii_t20.py), wyłącznie biblioteka
standardowa Pythona.

| Element | Ustawienie |
|---|---|
| Wejście | prąd wrzeciona `prad_A`, 10 Hz (zbiory T19) |
| Okno | 2000 ms (20 odczytów), przesunięcie 500 ms (5 odczytów) |
| Cechy (blok *Flatten*) | średnia, minimum, maksimum, odchylenie standardowe w oknie; standaryzacja średnią i odchyleniem z treningu |
| Uczenie (blok *Anomaly detection, K-means*) | 16 skupisk, inicjalizacja k-means++ ze stałym ziarnem |
| Wynik anomalii | odległość okna do najbliższego skupiska minus promień tego skupiska (najdalszy punkt treningowy) |
| Próg | 0,18: najwyższy wynik okna walidacyjnego plus zapas 0,1 |
| Alarm | 2 kolejne okna powyżej progu |

Podział zbioru treningowego T19 (60 próbek, tylko praca normalna): próbki `01`–`24` każdego programu (48)
uczą skupiska, próbki `25`–`30` (12) są walidacją i ustalają próg. Zapas 0,1 i wymóg dwóch kolejnych okien
chronią przed pojedynczym oknem na granicy skupiska. Najwyższy wynik okna normalnego w zbiorze testowym to
0,047, a najniższy wynik maksymalny próbki z anomalią to 0,473 (`posuw-front`), więc próg ma zapas z obu
stron.

Dlaczego to działa także pod progiem 20 A: w oknie z ustalonym skrawaniem prąd ma bardzo małe odchylenie,
a jego średnia odpowiada konkretnej kombinacji obrotów, posuwu i głębokości z legalnych programów. Okno
`posuw-front` (ok. 9,7 A) leży między skrawaniem blatu na Z-6 (ok. 6,9 A) a na Z-12 (ok. 10,9 A), czyli
w miejscu, w którym legalna praca nie bywa. Reguła progowa widzi tylko wartość prądu, model widzi, że to
nie jest żaden znany stan pracy.

## Kwantyzacja int8

Na ESP32 ([T21](eksperymenty/t21-esp32-qemu.md), firmware w QEMU) model liczy w liczbach całkowitych:

- cechy po standaryzacji i środki skupisk są zapisane jako `int8` ze stałym krokiem 1/16 odchylenia
  standardowego (zakres ±7,9 σ, wartości spoza zakresu się nasycają, co anomalii nie ukrywa, bo nasycona
  cecha i tak jest daleko od wszystkich skupisk),
- odległość to suma kwadratów różnic w `int32`, bez pierwiastka: okno jest anomalią, gdy dla każdego
  skupiska `d² > próg_k`, gdzie `próg_k = ((promień_k + próg) / krok)²` zaokrąglone w dół.

Parametry modelu int8 zajmują 160 B (środki 64 B, progi 64 B, standaryzacja 32 B). Kwantyzacja nie
zmienia DR ani FPR. Opóźnienie zmienia się o jedno okno w części próbek (np. `posuw-front` 2,5 s → 2,6 s),
bo gruboziarnisty krok przesuwa granicę skupiska. Test sprawdza, że decyzje float i int8 zgadzają się na co
najmniej 98 % okien testowych, oraz kompiluje nagłówek C i sprawdza, że daje te same decyzje co Python.

Pliki w [`edge-ai/model/`](../edge-ai/model/):

| Plik | Zawartość |
|---|---|
| `model_anomalii.json` | parametry modelu float i int8, metryki |
| `model_anomalii.h` | model int8 dla firmware ESP32 w C (T21): stałe, środki, progi |
| `wyniki-testu.csv` | każda próbka testowa: wynik maksymalny, początek anomalii, chwile alarmu float, int8 i W4 |

## Edge Impulse

Projekt i konto w Edge Impulse zakłada zespół. Ustawienia impulsu odpowiadają modelowi powyżej:

1. **Data acquisition:** wgranie zbiorów T19 (trening i test), opis w
   [t19-dane-pradu.md](eksperymenty/t19-dane-pradu.md#wgranie-do-edge-impulse).
2. **Create impulse:** *Time series data* z oknem 2000 ms, przesunięciem 500 ms i częstotliwością 10 Hz;
   blok przetwarzania *Flatten*; blok uczący *Anomaly detection (K-means)*.
3. **Flatten:** zaznaczone średnia (*Average*), minimum, maksimum i odchylenie standardowe; *Generate
   features*.
4. **Anomaly detection:** 16 skupisk, wszystkie cztery cechy; *Start training*.
5. **Model testing:** *Classify all* na zbiorze testowym. Próbki z etykietą `anomalia` mają dostać wynik
   anomalii powyżej progu, a `normalny` poniżej. Wyniki wpisujemy do tabeli niżej.
6. **Deployment:** *C++ library*, wersja kwantyzowana (int8), jeżeli Studio ją oferuje dla tego impulsu.
   Biblioteka trafia do T21 jako alternatywa dla `model_anomalii.h`.

| Metoda | DR | FPR | Uwagi |
|---|---|---|---|
| Edge Impulse (K-means, 16 skupisk) | do uzupełnienia przez zespół | do uzupełnienia przez zespół | z *Model testing* |

Model w repozytorium nie zależy od konta w chmurze: można go odtworzyć i sprawdzić bez Edge Impulse
(`make t20`), a firmware z T21 może użyć `model_anomalii.h` wprost.

## Ograniczenia

- Dane są z modelu prądu symulatora (T19), z szumem ±4 %. Na prawdziwej obrabiarce dochodzą zużycie
  frezu, różne materiały i nowe programy; każdy nowy legalny program trzeba dodać do treningu, inaczej
  będzie fałszywym alarmem.
- Model wykrywa skutek podmiany (inne obciążenie wrzeciona), nie samą podmianę. Podmiana, która nie
  zmienia prądu (np. inne współrzędne X/Y przy tym samym posuwie i głębokości), przejdzie niezauważona.
  Tę lukę zamyka integralność programu (KO11).
- Opóźnienie ok. 1–3 s oznacza, że pierwsze sekundy złej obróbki już się wydarzą. Alarm lokalny ma
  zatrzymać maszynę, zanim program dojdzie do końca, nie zapobiec pierwszemu przejściu.

## Odtworzenie

```bash
make t20     # model, metryki i nagłówek C w edge-ai/model/ (kilka sekund, bez labu)
make unit    # m.in. tests/skrypty/test_model_anomalii_t20.py
```

Zmiana zbiorów T19 (`make t19`) wymaga `make t20` i aktualizacji tabel w tym pliku.
