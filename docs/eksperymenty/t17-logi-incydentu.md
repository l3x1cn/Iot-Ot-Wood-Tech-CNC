# T17: logi incydentu podmiany G-code

Etap 4, zadanie T17. Zbieramy obserwowalne ślady incydentu z [T16](t16-podmiana-gcode.md) (podmiana G-code
w locie, zagrożenie **ZG10**) ze wszystkich źródeł w labie i układamy je w jedną oś czasu. To wejście dla
Etapu 5 (detekcja anomalii prądu wrzeciona, T19–T20) i dashboardu bezpieczeństwa (T27), a zarazem
częściowa realizacja kontroli **KP03** z [modelu zagrożeń](../bezpieczenstwo.md) (zbieranie logów incydentu).

> **Stan sprzed korekty T28–T33.** Dokument opisuje incydent z labu w commicie `2539592` (pozycja C „udana”,
> G-code po HTTP 8080, bramka czyta lokalny broker A14). Po korekcie architektury (KO11: podpis G-code i HTTPS,
> KO12: C07 jako push do A18) podmiana z wnętrza Z1 jest nieudana, więc `make t17` odtwarza incydent sprzed KO11
> tylko w tamtym commicie: `git switch --detach 2539592 && make t17`. Dowody w `evidence/etap-4/` zostają jako
> migawka tamtego stanu. Dowody po korekcie (T34, `make t17` zapisuje je teraz tam) są w
> [evidence/etap-4/po-korekcie/](../../evidence/etap-4/po-korekcie/README.md): obrabiarka odrzuca program
> atakującego (`program_odrzucony`, wskaźnik W5), a W3 i W4 nie występują.

## Który incydent

Pozycja C z T16: lab `v1`, przejęte urządzenie `atakujacy-z1` (10.10.11.66) w strefie komórki Z1 wchodzi
między zaporę fw-ot (10.10.11.254) a obrabiarkę cnc-1 (10.10.11.11) i podmienia posuw `F3000` na `F9000`.
Wybraliśmy ją, bo w sieci zabezpieczonej samą segmentacją (przed KO11) tylko ta pozycja nadal się udawała
(ryzyko szczątkowe ZG10 do czasu KO11 (po korekcie)), więc właśnie ją musi wykryć detektor. Atak z biura w `v0` zostawia te same ślady u ofiar, ale nie ma
tam zapory ani lokalnego brokera.

Skrypt [`scripts/logi_incydentu_t17.sh`](../../scripts/logi_incydentu_t17.sh) (`make t17`) prowadzi
przebieg w trzech fazach, żeby w danych była norma przed i po ataku:

1. **normalna praca** (ok. 100 s): stacja CAD co minutę wysyła legalny `blat-stolu.nc` na cnc-1;
2. **atak** (90 s): narzędzie [`podmien_gcode.py`](../../lab/obrazy/atakujacy/podmien_gcode.py) z T16;
3. **powrót do normy** (ok. 110 s): narzędzie samo sprząta, kolejny program dochodzi już legalny.

## Źródła śladów

| Źródło | Jak zbierane | Co niesie |
|---|---|---|
| obrabiarka cnc-1 | log JSON symulatora (`docker compose logs`) | nadawca i SHA-256 każdego wczytanego programu, przeciążenie wrzeciona |
| stacja CAD | log JSON symulatora | SHA-256 wysłanego programu i SHA potwierdzony przez obrabiarkę |
| broker A14 | log brokera i subskrypcja telemetrii kontem `bramka` (w stanie sprzed KO12 w ACL tylko odczyt) | połączenia MQTT; prąd, obroty, posuw, głębokość, program co 1 s |
| zapora fw-ot | migawki `nft list chain` i `ip neigh` przed, w trakcie i po ataku | liczniki odrzuconych pakietów, MAC przypisany obrabiarce |
| obrabiarka cnc-1 (system) | migawki `/proc/net/arp` | MAC przypisany zaporze (bramie) |
| sieć Z1 | nagranie mostu `wt1-z1` i wyciągi tshark | odpowiedzi ARP, żądania `POST /program` z nadawcą |
| atakujący | konsola narzędzia z czasem UTC | punkt odniesienia: start, podmiany, koniec ataku |

Czas wszystkich źródeł to UTC (kontenery labu działają w UTC, tshark daje epokę). Hasło konta `bramka`
(stan sprzed KO12) skrypt czyta z `lab/v1/secrets` i nie zapisuje go w dowodach.

## Oś czasu i wskaźniki

[`scripts/os_czasu_incydentu.py`](../../scripts/os_czasu_incydentu.py) czyta pliki `t17-*` i zapisuje
`t17-os-czasu.md` (oś czasu i tabela wskaźników), `t17-zdarzenia.jsonl` (to samo jako JSON) oraz
`t17-telemetria-cnc.csv` (telemetria z etykietą `normalny`/`atak`). Wskaźniki:

| Kod | Wskaźnik | Faza ataku | ATT&CK for ICS |
|---|---|---|---|
| W1 | zatrucie ARP: jeden adres IP ogłaszany przez dwa MAC, jeden MAC dla kilku adresów, zmiana MAC w tablicy sąsiadów | przygotowanie (AiTM) | T0830 |
| W2 | program od nadawcy spoza conduitu K1 (nie od stacji CAD 10.10.30.41) | wgranie programu | T0843 |
| W3 | rozjazd SHA-256: stacja CAD wysłała legalny skrót, obrabiarka wczytała inny | wgranie programu | T0843, T0831 |
| W4 | przeciążenie wrzeciona: prąd powyżej 20 A | skutek fizyczny | T0831, T0879 |

Etykieta `atak` w telemetrii oznacza próbki, w których obrabiarka pracuje na programie o skrócie innym niż
legalny. Postój po podmienionym programie zostaje `normalny`, bo prąd nie różni się wtedy od zwykłego postoju.
Wyniki z nagrania na labie są w [evidence/etap-4/README.md](../../evidence/etap-4/README.md).

## Wnioski

- **Ofiary widzą atak, infrastruktura nie.** W `v1` zapora fw-ot nie odrzuca niczego nowego, bo podmiana
  dzieje się wewnątrz strefy Z1, a broker A14 widzi tylko skutek w telemetrii. Ślady W1–W3 są w tablicach
  ARP, w logu obrabiarki i stacji CAD oraz w ruchu strefy. Stąd potrzeba zbierania logów z urządzeń OT
  (KP03) i podglądu ruchu wewnątrz strefy, a nie tylko na zaporze.
- **Stacja CAD sama zauważa rozjazd.** Obrabiarka odsyła SHA-256 wczytanego programu, więc porównanie z
  wysłanym skrótem (W3) wykrywa podmianę bez podsłuchu sieci. Nie zapobiega jej: zatrzyma ją dopiero KO11 (po korekcie).
- **Sam prąd to późny sygnał.** W4 pojawia się dopiero na głębokim przejściu, kilka sekund po wgraniu
  programu. Dla AI z Etapu 5 to jednak jedyny wskaźnik, który działa na brzegu (ESP32) bez dostępu do sieci
  i logów, więc model uczymy na `t17-telemetria-cnc.csv`, a W1–W3 zostają regułami dla dashboardu (T27).
