# Etap 4 — Modelowanie zagrożeń i incydent

Data: 2026-11-30

> **Stan sprzed korekty T28–T33.** Sprawozdanie opisuje lab z commitu `2539592`: pozycja C „udana”, G-code po HTTP 8080, bramka czyta lokalny broker A14. Po korekcie architektury (KO11: podpis G-code i HTTPS, KO12: C07 jako push do A18) pozycja C jest nieudana; dowody w `evidence/etap-4/` zostają jako migawka tamtego stanu. Odtworzenie: `git switch --detach 2539592 && make t17` (T16: `make t16`).

## Cel

Przeanalizować ryzyko metodą STRIDE i powiązać scenariusze ataku z MITRE ATT&CK for ICS, a potem przeprowadzić w labie jeden kontrolowany eksperyment z manipulacją danymi. Wybraliśmy główne zagrożenie scenariusza: podmianę G-code w drodze ze stacji CAD na obrabiarkę (Tampering). Oddajemy macierz zagrożeń oraz logi, które pokazują obserwowalne ślady incydentu i są bazą pod detekcję anomalii w Etapie 5.

## Co zrobiliśmy

1. **Macierz zagrożeń** (T15, [docs/bezpieczenstwo.md](../bezpieczenstwo.md); migawka z dnia oddania: [evidence/etap-4/macierz-zagrozen.md](../../evidence/etap-4/macierz-zagrozen.md)): STRIDE-per-element dla każdego przepływu z DFD (F01–F13), aktywów krytycznych, magazynów D1 i D2, encji zewnętrznych i nowych aktywów `v1`. 40 zagrożeń (ZG01–ZG40), każde z technikami ATT&CK for ICS (30 technik), ryzykiem w `v0` i `v1`, kontrolami wdrożonymi w labie `v1` (KO01–KO10) i, gdy ryzyko zostaje, zadaniem albo kontrolą planowaną (w tamtym stanie KP01–KP05; kontrolę integralności G-code, wtedy KP01, wdrożyła korekta jako KO11 (po korekcie)).
2. **Eksperyment: podmiana G-code w locie** (T16, [docs/eksperymenty/t16-podmiana-gcode.md](../eksperymenty/t16-podmiana-gcode.md)): narzędzie [podmien_gcode.py](../../lab/obrazy/atakujacy/podmien_gcode.py) wchodzi między stację CAD a obrabiarkę `cnc-1` (ARP spoofing, przekierowanie nftables i proxy HTTP) i w programie `blat-stolu.nc` zmienia posuw `F3000` na `F9000`. Ten sam atak uruchamiamy z trzech pozycji: z biura w `v0`, z biura w `v1` i z wnętrza strefy komórki Z1 w `v1`. Skrypt: [scripts/eksperyment_t16.sh](../../scripts/eksperyment_t16.sh) (`make t16`).
3. **Logi incydentu** (T17, [docs/eksperymenty/t17-logi-incydentu.md](../eksperymenty/t17-logi-incydentu.md)): incydent z pozycji C (jedynej, która w `v1` nadal się udaje) w trzech fazach: normalna praca, atak i powrót do normy. Ślady zbieramy z obrabiarki, stacji CAD, brokera A14, zapory fw-ot, tablic ARP i nagrania strefy Z1, a skrypt [os_czasu_incydentu.py](../../scripts/os_czasu_incydentu.py) układa je w jedną oś czasu ze wskaźnikami W1–W4 i zapisuje telemetrię z etykietą `normalny`/`atak`. Skrypt: [scripts/logi_incydentu_t17.sh](../../scripts/logi_incydentu_t17.sh) (`make t17`).

Najważniejsze decyzje:

- Kategorie STRIDE przypisujemy według typu elementu DFD, a ryzyko według krytyczności aktywa (T03) i tego, skąd atak jest możliwy (profile atakujących z SL-T, T06). Dzięki temu macierz da się sprawdzić testem, a nie tylko przeczytać.
- Eksperyment to Tampering G-code, bo po Etapie 3 kanał C01 to jedyny kanał OT, który nadal idzie jawnym tekstem i bez kontroli integralności (ryzyko szczątkowe ze [sprawozdania Etapu 3](etap-3.md)).
- Eksperyment pokazuje uczciwie obie strony: segmentacja z `v1` zatrzymuje atak z biura, ale nie atakującego, który już jest w strefie OT.
- Logi zbieramy z incydentu w `v1`, bo to ten przypadek musi wykryć detektor. Dane dla AI to telemetria z brokera A14, czyli to, co widzi węzeł na brzegu, a nie podsłuch sieci.

## Dowody

Pliki eksperymentu i logów są w [evidence/etap-4/](../../evidence/etap-4/README.md) i powstają poleceniami `make t16` oraz `make t17`. Wycinki niżej są skopiowane z tych plików (pierwsza linia bloku to nazwa pliku), a `…` oznacza ucięty koniec linii.

### Macierz zagrożeń

Pełna macierz z migawki [evidence/etap-4/macierz-zagrozen.md](../../evidence/etap-4/macierz-zagrozen.md) (stan sprzed korekty; bieżący model jest w [docs/bezpieczenstwo.md](../bezpieczenstwo.md)). W kolumnie „Dalej” KP01 oznacza kontrolę integralności G-code, wdrożoną po korekcie jako KO11 (po korekcie). Opis kontroli KO i KP, tabela technik ATT&CK for ICS i metoda oceny ryzyka są w modelu zagrożeń.

| ID | Element | STRIDE | Zagrożenie | ATT&CK for ICS | Ryzyko v0 | Kontrole v1 | Ryzyko v1 | Dalej |
|---|---|---|---|---|---|---|---|---|
| ZG01 | F01 | I | podsłuch telemetrii obrabiarek w sieci zakładu i w internecie | T0842, T0801 | średnie | KO05, KO01, KO08 | niskie | — |
| ZG02 | F01 | T | zmiana telemetrii w drodze: fałszywe dane w podglądzie i w zbiorze dla modelu AI | T0830, T0856, T0832 | wysokie | KO05, KO06, KO07 | niskie | — |
| ZG03 | F01 | D | zablokowanie raportów: zerwane połączenie albo zalany broker | T0804, T0815 | średnie | KO01, KO09 | niskie | — |
| ZG04 | F02 | T | wstrzyknięta albo zmieniona komenda START/STOP; niespodziewany START zagraża operatorowi | T0830, T0855, T0831 | wysokie | KO05, KO07, KO08 | niskie | — |
| ZG05 | F02 | D | zablokowana komenda STOP, operator nie zatrzyma maszyny zdalnie | T0803, T0813 | średnie | KO07, KO09 | niskie | — |
| ZG06 | F03 | T | fałszywy stan odpylania ukrywa wzrost stężenia pyłu | T0830, T0856, T0832 | wysokie | KO05, KO06, KO07 | niskie | — |
| ZG07 | F03 | I | podsłuch stanu odpylania | T0842, T0801 | niskie | KO05 | niskie | — |
| ZG08 | F04 | T | podmiana programu przy pobieraniu z serwera projektów (jawny HTTP 80) | T0830, T0831 | wysokie | KO01, KO04 | średnie | T16, KP01 |
| ZG09 | F04 | I | podsłuch G-code i projektów pobieranych z serwera | T0842, T0882 | wysokie | KO01, KO04 | średnie | KP01 |
| ZG10 | F05 | T | podmiana G-code w locie w kanale C01 (jawny HTTP 8080): wadliwe wyroby, przeciążone wrzeciono; w `v1` z przejętego urządzenia w Z4 albo Z1 | T0830, T0843, T0831, T0879 | wysokie | KO02, KO01 | średnie | T16, KP01, KP04 |
| ZG11 | F05 | I | podsłuch G-code w kanale C01 | T0842, T0882 | wysokie | KO02, KO01 | średnie | KP01 |
| ZG12 | F05 | D | blokada wysyłki programów, przestój obrabiarek | T0814, T0828 | średnie | KO01, KO02 | niskie | — |
| ZG13 | F06 | I | odczyt danych zakładu w brokerze w chmurze przez dowolnego klienta | T0883, T0882 | średnie | KO06, KO08 | niskie | — |
| ZG14 | F07 | T | komenda z internetu przez broker w chmurze trafia na obrabiarkę | T0883, T0855, T0831 | wysokie | KO01, KO08 | niskie | — |
| ZG15 | F08 | T | fałszywe pomiary prądu ukrywają przeciążenie wrzeciona | T0856, T0832 | średnie | KO05, KO06 | średnie | T21, KP02, KP04 |
| ZG16 | F09 | T | zapis cewki wyłącza wentylator albo zamyka przepustnicę: pył powyżej progu alarmu | T0855, T0836, T0831, T0880 | wysokie | KO03 | średnie | T26, KP05 |
| ZG17 | F09 | D | zalanie PLC połączeniami Modbus, panel traci sterowanie odpylaniem | T0814, T0813 | wysokie | KO03 | niskie | — |
| ZG18 | F10 | T | złośliwy załącznik albo strona przejmuje komputer biurowy | T0865, T0817 | wysokie | KO01 | średnie | poza zakresem OT: biuro ma SL-T 1 (T06), OT chroni granica (T05) |
| ZG19 | F11 | T | zmieniony harmonogram produkcji z przejętego biura | T0828 | niskie | KO01 | niskie | — |
| ZG20 | F12 | T | plan zleceń przenosi plik na stację CAD przez granicę IT i OT | T0867, T0828 | średnie | KO01 | niskie | — |
| ZG21 | F13 | I | podsłuch projektów zapisywanych na serwerze | T0842, T0882 | średnie | KO04 | niskie | — |
| ZG22 | A01, A02 | S | dowolny host podszywa się pod stację CAD i wgrywa program (API 8080 bez uwierzytelnienia) | T0843, T0831 | wysokie | KO02 | średnie | T16, KP01 |
| ZG23 | A01, A02 | R | brak śladu, kto wgrał program i kto wydał komendę | — | średnie | KO10 | średnie | T17, KP03 |
| ZG24 | A01, A02 | D | zalanie API obrabiarki albo seria komend STOP | T0814, T0855, T0813 | wysokie | KO01, KO02, KO07 | niskie | — |
| ZG25 | A01, A02 | E | przejęta obrabiarka atakuje drugą w tej samej strefie, ruch wewnątrz Z1 nie jest filtrowany | T0866, T0843 | wysokie | KO01 | średnie | T16, KP01 |
| ZG26 | A03 | S | dowolny klient Modbus udaje panel HMI | T0848, T0855 | wysokie | KO03 | średnie | T26, KP05 |
| ZG27 | A03 | R | zapis cewki PLC nie zostawia śladu, kto go wykonał | — | średnie | KO10 | średnie | T17, KP03 |
| ZG28 | A08 | E | płaska sieć: każde urządzenie dociera do każdego, skan i ruch boczny z biura | T0846, T0886 | wysokie | KO01 | niskie | — |
| ZG29 | A08 | S | ARP spoofing z biura w tej samej sieci L2 co maszyny | T0830 | wysokie | KO01 | niskie | — |
| ZG30 | A09 | S | anonimowy klient brokera w chmurze publikuje w imieniu obrabiarki | T0883, T0856 | wysokie | KO05, KO06 | niskie | — |
| ZG31 | A09 | E | przejęty broker w chmurze steruje zakładem | T0883, T0855 | wysokie | KO08 | niskie | — |
| ZG32 | A09 | D | niedostępność brokera w chmurze | T0815 | średnie | KO09 | niskie | — |
| ZG33 | A14 | S | skradzione hasło urządzenia pozwala publikować w jego imieniu | T0859, T0856 | — | KO06, KO07 | średnie | T25, KP02 |
| ZG34 | A15 | E | przejęta bramka w IDMZ jako przyczółek do OT | T0886, T0866 | — | KO07, KO01 | niskie | — |
| ZG35 | A12 | S | obcy telefon w Wi-Fi hali ze wspólnym hasłem jest w sieci maszyn | T0860 | wysokie | KO01 | średnie | strefa Z7 poza symulacją, opis w T05 |
| ZG36 | D1 | T | zmieniony plik `.nc` na serwerze projektów trafia na maszyny | T0873, T0843 | wysokie | KO04 | średnie | T16, KP01 |
| ZG37 | D1 | I | kradzież projektów CAD (własność intelektualna) | T0811, T0882 | wysokie | KO04 | niskie | — |
| ZG38 | D2 | T | zmiana cewek i rejestrów PLC odpylania | T0836, T0855 | wysokie | KO03 | średnie | T26, KP05 |
| ZG39 | E1 | S | obcy klient udaje odbiorcę danych w chmurze i czyta albo publikuje | T0883, T0859 | wysokie | KO06, KO08 | niskie | — |
| ZG40 | E1 | R | wyparcie się komendy wysłanej z chmury | — | średnie | KO08 | niskie | — |

Liczba zagrożeń według ryzyka:

| Ryzyko | v0 | v1 |
|---|---|---|
| wysokie | 24 | 0 |
| średnie | 12 | 16 |
| niskie | 2 | 24 |
| — | 2 | 0 |

Po `v1` nie zostaje żadne zagrożenie z ryzykiem wysokim. Ryzyko średnie mają zagrożenia, które wymagają wcześniejszego przejęcia urządzenia w strefie OT. Najważniejsze z nich to podmiana G-code w kanale C01 (ZG10, ZG22, ZG25, ZG36), więc ją sprawdziliśmy eksperymentem.

### Eksperyment: podmiana G-code w locie

| Pozycja | Sieć | Atakujący | Ofiary (AiTM) | Wynik |
|---|---|---|---|---|
| A | `v0` płaska sieć zakładu | `biuro-pc` 10.10.0.66 (przejęte biuro) | CAD 10.10.0.41 ↔ cnc-1 10.10.0.11 | podmiana **udana** |
| B | `v1` strefy | `biuro-pc` 10.10.40.66 (biuro, Z6) | CAD 10.10.30.41 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** |
| C | `v1` strefy | `atakujacy-z1` 10.10.11.66 (komórka CNC, Z1) | fw-ot 10.10.11.254 ↔ cnc-1 10.10.11.11 | podmiana **udana** |

```text
# konsola-t16.txt
[A] WYNIK: podmiana z biura UDANA (v0)
[B] WYNIK: z biura podmiana NIEUDANA (segmentacja) - zgodnie z oczekiwaniem
[C] WYNIK: z wnetrza Z1 podmiana UDANA (ryzyko ZG10)
```

Dowodem podmiany jest rozjazd skrótów SHA-256. W `v0` stacja CAD wysyła legalny program, a obrabiarka wczytuje program o innym skrócie od nadawcy 10.10.0.66 (biuro) i kilkanaście sekund później zgłasza przeciążenie wrzeciona:

```text
# logi-v0.txt
cnc-1-1       | 2026-11-30T17:07:36.538190908Z {"ts": "2026-11-30T17:07:36+0000", "zrodlo": "cnc-1", "zdarzenie": "program_wczytany", "nadawca": "10.10.0.66", …
cad-stacja-1  | 2026-11-30T17:07:36.538354223Z {"ts": "2026-11-30T17:07:36+0000", "zrodlo": "cad-stacja", "zdarzenie": "program_wyslany", "cnc": "cnc-1", …
cnc-1-1       | 2026-11-30T17:07:49.189304898Z {"ts": "2026-11-30T17:07:49+0000", "zrodlo": "cnc-1", "zdarzenie": "przeciazenie_wrzeciona", "prad_A": 27.45, "program": "blat-stolu.nc"}
```

Z biura w `v1` atak nie dociera do kanału C01:

```text
# zrzut-t16-2-biuro-v1.txt
# Pozycja B (v1, biuro Z6): ten sam atak co w v0 nie przechwytuje kanału C01 — z biura nie ma drogi do OT.
```

Z wnętrza strefy Z1 w `v1` podmieniony program (posuw `F9000`) trafia na `cnc-1` z adresu atakującego:

```text
# zrzut-t16-3-wnetrze-v1.txt
Node 0: 10.10.11.66:55256
Node 1: 10.10.11.11:8080
POST /program HTTP/1.1
X-Program: blat-stolu.nc
G1 Z-6 F1500
G1 X1200 F9000
```

### Logi incydentu

Incydent z pozycji C nagrany od nowa w trzech fazach (`make t17`). Oś czasu z 65 zdarzeniami ze wszystkich źródeł jest w [t17-os-czasu.md](../../evidence/etap-4/t17-os-czasu.md), a te same zdarzenia jako JSON w [t17-zdarzenia.jsonl](../../evidence/etap-4/t17-zdarzenia.jsonl). Wskaźniki incydentu z chwilą pierwszego wystąpienia:

| Kod | Wskaźnik | Zdarzeń | Pierwsze | s od startu ataku | Źródła |
|---|---|---|---|---|---|
| W1 | zatrucie ARP w strefie Z1 | 5 | 2026-11-30T17:14:22Z | 1 | cnc-1, fw-ot, pcap Z1 |
| W2 | program od nadawcy spoza conduitu K1 | 4 | 2026-11-30T17:14:37Z | 16 | cnc-1, pcap Z1 |
| W3 | rozjazd SHA-256 programu (CAD ≠ obrabiarka) | 4 | 2026-11-30T17:14:37Z | 16 | cnc-1, stacja CAD |
| W4 | przeciążenie wrzeciona (prąd > 20 A) | 4 | 2026-11-30T17:14:50Z | 29 | broker A14 (telemetria), cnc-1 |

Atakujący zaczyna o 17:14:21 UTC i kończy o 17:15:56 UTC (dwie podmiany):

```text
# t17-konsola-atakujacego.txt
2026-11-30T17:14:21+0000 [atak] start: podmien_gcode.py --ofiara-a 10.10.11.254 --ofiara-b 10.10.11.11 F3000 -> F9000
2026-11-30T17:14:37+0000 [podmiana] 10.10.11.254 -> 10.10.11.11: F3000 -> F9000 (żądanie nr 1)
2026-11-30T17:15:37+0000 [podmiana] 10.10.11.254 -> 10.10.11.11: F3000 -> F9000 (żądanie nr 2)
2026-11-30T17:15:56+0000 [atak] koniec
```

**W1, zatrucie ARP.** W trakcie ataku zapora fw-ot ma pod adresem obrabiarki MAC atakującego, a obrabiarka pod adresem zapory (bramy) ten sam MAC. Po ataku tablice wracają do normy:

```text
# t17-arp.txt
## 2026-11-30T17:12:41+0000 przed atakiem
10.10.11.11 dev eth3 lladdr 16:82:17:48:8b:c3 DELAY 
10.10.11.254     0x1         0x2         c6:e6:90:e3:1a:08     *        eth0
## 2026-11-30T17:14:41+0000 w trakcie ataku
10.10.11.11 dev eth3 lladdr c2:63:3d:3e:08:5b REACHABLE 
10.10.11.66 dev eth3 lladdr c2:63:3d:3e:08:5b STALE 
10.10.11.254     0x1         0x2         c2:63:3d:3e:08:5b     *        eth0
```

**W2 i W3, obcy nadawca i rozjazd SHA-256.** Przed atakiem obrabiarka dostaje program od stacji CAD (10.10.30.41) z legalnym skrótem, w trakcie ataku od 10.10.11.66 ze skrótem `cc20b398…`, a stacja CAD dostaje w odpowiedzi skrót inny niż wysłała:

```text
# t17-logi-cnc-1.jsonl
{"ts": "2026-11-30T17:13:37+0000", "zrodlo": "cnc-1", "zdarzenie": "program_wczytany", "nadawca": "10.10.30.41", "nazwa": "blat-stolu.nc", "sha256": "7633861ec8c20eaefcc9a85f6a22098be069b8c76e4ca82041faf51f3c9d3e25", "ruchy": 13}
{"ts": "2026-11-30T17:14:37+0000", "zrodlo": "cnc-1", "zdarzenie": "program_wczytany", "nadawca": "10.10.11.66", "nazwa": "blat-stolu.nc", "sha256": "cc20b398df902a87a97ffa7f1fce92d18c1a3e74974c653879a2d1e38c8c18ea", "ruchy": 13}
{"ts": "2026-11-30T17:14:50+0000", "zrodlo": "cnc-1", "zdarzenie": "przeciazenie_wrzeciona", "prad_A": 27.345, "program": "blat-stolu.nc"}
```

```text
# t17-pcap-http.tsv
1796058877.561828000	c6:e6:90:e3:1a:08	10.10.30.41	10.10.11.11	/program	189
1796058877.563840000	c2:63:3d:3e:08:5b	10.10.11.66	10.10.11.11	/program	189
```

**W4, przeciążenie wrzeciona.** Telemetria z brokera A14 (czas, obrabiarka, praca, program, skrót, linia, wrzeciono, obroty, posuw, oś Z, prąd, temperatura, etykieta). Na głębokim przejściu z podmienionym posuwem 9000 mm/min prąd rośnie z kilku do ponad 20 A:

```text
# t17-telemetria-cnc.csv
ts,cnc,pracuje,program,sha256,linia,wrzeciono,obroty_rpm,posuw_mm_min,z_mm,prad_A,temperatura_C,etykieta
2026-11-30T17:14:41Z,cnc-1,True,blat-stolu.nc,cc20b398df902a87a97ffa7f1fce92d18c1a3e74974c653879a2d1e38c8c18ea,6,True,18000.0,1500.0,-6.0,4.864,27.07,atak
2026-11-30T17:14:42Z,cnc-1,True,blat-stolu.nc,cc20b398df902a87a97ffa7f1fce92d18c1a3e74974c653879a2d1e38c8c18ea,7,True,18000.0,9000.0,-6.0,14.704,27.22,atak
```

Zapora fw-ot nie odrzuciła w czasie incydentu ani jednego pakietu ([t17-zapora-fw-ot.txt](../../evidence/etap-4/t17-zapora-fw-ot.txt)), a broker A14 widzi tylko zwykłe połączenia klientów po TLS ([t17-logi-broker.txt](../../evidence/etap-4/t17-logi-broker.txt)): atak dzieje się wewnątrz strefy Z1 i nie dotyka MQTT.

### Testy

| Polecenie | Co sprawdza |
|---|---|
| `make test-tampering` | lab `v0`: podmiana G-code z biura się udaje (obrabiarka wczytuje program o innym SHA-256 niż wysłany) |
| `make test-tampering-v1` | lab `v1`: ten sam atak z biura się nie udaje, program na obrabiarce zostaje legalny |
| `make unit` | macierz zagrożeń pokrywa DFD i aktywa krytyczne, a kontrole wskazują istniejące pliki i testy (T15); oś czasu i wskaźniki liczą się poprawnie (T17); dowody w `evidence/etap-4/` zawierają opisane fragmenty; to sprawozdanie zgadza się z macierzą, osią czasu i dowodami |

Testy na labach uruchamiają joby `e2e` i `e2e-v1` w CI.

## Wnioski

1. **Segmentacja usuwa ryzyko wysokie, ale nie przyczynę Tampering.** Po `v1` żadne zagrożenie nie ma ryzyka wysokiego, a atak z biura nie dociera do kanału C01 (pozycja B). Atakujący w strefie Z1 nadal podmienia program (pozycja C), bo C01 nie ma podpisu ani szyfrowania. ZG10 zostaje na poziomie średnim, a FR3 strefy Z1 poniżej SL-T 3, dopóki nie wdrożymy kontroli integralności (w tamtym stanie KP01, dziś KO11 (po korekcie): podpis programu i kanał szyfrowany).
2. **Ofiary widzą atak, infrastruktura nie.** Zapora i broker nie mają żadnego wskaźnika, a W1–W3 są w tablicach ARP, logach obrabiarki i stacji CAD oraz w ruchu strefy. Rozliczalność (ZG23, ZG27) wymaga zbierania logów z urządzeń OT (KP03), a nie tylko z zapór.
3. **Stacja CAD może sama wykryć podmianę.** Obrabiarka odsyła skrót wczytanego programu, więc porównanie z wysłanym (W3) wykrywa incydent w chwili wgrania, 16 s po starcie ataku, bez podsłuchu sieci. Nie zapobiega mu.
4. **Wejście do Etapu 5.** W4 (prąd powyżej 20 A) pojawia się najpóźniej, 29 s po starcie ataku, ale jako jedyny działa na brzegu bez dostępu do sieci i logów. Detektor TinyML na ESP32 (T19–T21) uczymy na telemetrii prądu: [t17-telemetria-cnc.csv](../../evidence/etap-4/t17-telemetria-cnc.csv) ma 609 próbek, w tym 38 z etykietą `atak`. Reguły W1–W3 trafią do dashboardu bezpieczeństwa (T27).
5. Drugi scenariusz z macierzy, fałszywa komenda wyłączenia odpylania (ZG16, ZG26, ZG38), zostaje do sprawdzenia w T26.

## Problemy i ograniczenia

- AiTM działa przez przezroczyste proxy (przekierowanie nftables), a nie przez podmianę pakietów w kolejce jądra, bo kernel środowiska chmurowego nie ma modułu `nfnetlink_queue`. Skutek: obrabiarka widzi jako nadawcę adres atakującego, co ułatwia wykrycie (W2). Atak przez NFQUEUE zachowałby adres stacji CAD i zostawił tylko W1, W3 i W4.
- Atakujący w Z1 (`atakujacy-z1`) to osobny kontener udający przejęte urządzenie. Samego przejęcia (np. drugiej obrabiarki) nie symulujemy.
- Ruch wewnątrz strefy Z1 nie jest filtrowany: obrabiarki są we wspólnej sieci L2, a ruch między nimi omija fw-ot, dlatego zatrucie ARP w pozycji C działa (ryzyko rezydualne ZG25 i ZG10). W produkcji zalecamy izolację portów (protected ports albo private VLAN) na switchu komórki. W labie świadomie tego nie wdrażamy (zakres dydaktyczny, T36), zob. [ryzyko szczątkowe](../bezpieczenstwo.md#ryzyko-szczątkowe-i-wejście-do-t16).
- Ryzyko oceniamy trzema poziomami, bez liczbowego prawdopodobieństwa i skutku. Wystarcza to do porównania `v0` z `v1`, ale nie do wyceny strat.
- Incydent ma tylko dwie podmiany i 38 próbek z etykietą `atak`. To mało do uczenia modelu, dlatego zbiory dla Etapu 5 (T19) przygotujemy z dłuższego przebiegu.
- Routing między strefami nie działa w kontenerze bez pełnego Dockera, więc pozycje B i C sprawdzamy w CI i na Debianie, a nagrania robimy na Debianie.
