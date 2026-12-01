# Etap 4: zagrożenia i incydent

> **Stan sprzed korekty T28–T33.** Dowody T16 i T17 z tego katalogu pokazują lab z commitu `2539592`: pozycja C
> „udana”, G-code po HTTP 8080, bramka czyta lokalny broker A14. Po korekcie architektury (KO11: podpis G-code i
> HTTPS, KO12: C07 jako push do A18) pozycja C jest nieudana, więc te pliki zostają jako migawka. **Uwaga:** na
> obecnym commicie `make t16` i `make t17` kasują i nadpisują te pliki (skrypty piszą do tego katalogu), a testy
> sprawozdania Etapu 4 przestaną przechodzić; do czasu T34 nie uruchamiaj ich tutaj. Odtworzenie tamtego stanu:
> `git switch --detach 2539592 && make t17` (T16: `make t16`). Świeże dowody po korekcie powstaną w osobnym
> podkatalogu (zadanie T34).

## T16 · Eksperyment: podmiana G-code w locie (Tampering)

Dowód do zagrożenia **ZG10** z [docs/bezpieczenstwo.md](../../docs/bezpieczenstwo.md): w kanale C01
(stacja CAD → obrabiarka, jawny HTTP 8080 bez uwierzytelnienia i bez kontroli integralności) da się
podmienić program G-code w locie, a obrabiarka wykona zmieniony program. Pełny opis metody i wniosków:
[docs/eksperymenty/t16-podmiana-gcode.md](../../docs/eksperymenty/t16-podmiana-gcode.md).

Wszystko z tego katalogu powstaje jednym poleceniem na wyłączonych labach:

```bash
make v0-down v1-down
make t16           # ok. 4 min: trzy pozycje ataku, nagrania, zrzuty, zatrzymanie labów
```

Skrypt [scripts/eksperyment_t16.sh](../../scripts/eksperyment_t16.sh) uruchamia narzędzie
[podmien_gcode.py](../../lab/obrazy/atakujacy/podmien_gcode.py) (Adversary-in-the-Middle: `arpspoof`
+ `nftables redirect` + proxy HTTP, który w ciele G-code podmienia posuw `F3000` na `F9000`). Dowód
podmiany: obrabiarka loguje `program_wczytany` z innym skrótem SHA-256 niż stacja CAD w `program_wyslany`
dla tego samego pliku `blat-stolu.nc`. Legalny SHA-256:
`7633861ec8c20eaefcc9a85f6a22098be069b8c76e4ca82041faf51f3c9d3e25`; po podmianie posuwu program ma
13 ruchów, inny skrót i przeciąża wrzeciono (prąd > 20 A na głębokim przejściu).

### Trzy pozycje atakującego

| Pozycja | Skąd | Ofiary (AiTM) | Wynik |
|---|---|---|---|
| A | v0, przejęte biuro `biuro-pc` 10.10.0.66 (płaska sieć) | stacja CAD 10.10.0.41 ↔ cnc-1 10.10.0.11 | podmiana **udana** |
| B | v1, przejęte biuro `biuro-pc` 10.10.40.66 (strefa Z6) | stacja CAD 10.10.30.41 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** (segmentacja) |
| C | v1, przejęte urządzenie `atakujacy-z1` 10.10.11.66 (strefa Z1) | zapora fw-ot 10.10.11.254 ↔ cnc-1 10.10.11.11 | podmiana **udana** (ryzyko ZG10) |

Pozycja B spełnia kryterium issue #18 („w v1 atak się nie udaje”): z biura nie ma drogi do OT. Pozycja C
pokazuje ryzyko szczątkowe: segmentacja nie chroni przed atakującym, który już jest w strefie OT, bo
kanał C01 nadal nie ma kontroli integralności (KO11 (po korekcie), wtedy jeszcze niewdrożona).

### Pliki

| Plik | Co widać |
|---|---|
| `v0-zaklad.pcap` | ruch sieci zakładu v0 w czasie pozycji A: żądania HTTP `POST /program` i odpowiedzi obrabiarki |
| `v1-z1-komorka.pcap` | ruch strefy Z1 v1: legalny G-code przez zaporę OT i podmiana z wnętrza strefy (pozycja C) |
| `v1-z6-biuro.pcap` | ruch strefy biura v1 w czasie pozycji B: kilka ramek (poniżej 1 kB), bo `arpspoof` z biura nie znajduje ofiar z OT i atak nie wychodzi poza Z6 |
| `logi-v0.txt` | zdarzenia `program_wyslany` (stacja CAD) i `program_wczytany` (cnc-1) oraz `przeciazenie_wrzeciona` w v0 |
| `logi-v1.txt` | te same zdarzenia w v1: legalny program i podmiana z wnętrza Z1 |
| `zrzut-t16-1-podmiana-v0.txt` | tshark: strumień HTTP ze stacji CAD do cnc-1 w v0 — wysłany G-code i SHA potwierdzony przez obrabiarkę |
| `zrzut-t16-2-biuro-v1.txt` | tshark: w nagraniu biura v1 tylko pojedyncze ramki z adresem obrabiarki i żadnego połączenia (SYN) na :8080 — kanał C01 jest poza zasięgiem biura |
| `zrzut-t16-3-wnetrze-v1.txt` | tshark: strumień HTTP w strefie Z1 — podmieniony program trafiający na cnc-1 z wnętrza strefy |
| `zapory-v1.txt` | liczniki reguł `forward` obu zapór: ile pakietów spoza conduitów odrzuciły |
| `konsola-t16.txt` | wyniki trzech pozycji ataku (linie `WYNIK`) i legalny skrót odniesienia |

### Co z tego wynika

W `v0` podmiana w locie udaje się z dowolnego miejsca płaskiej sieci. W `v1` segmentacja odcina ten atak
od strony biura (pozycja B), ale nie usuwa przyczyny: kanał C01 wciąż jest jawny i bez podpisu, więc
atakujący w strefie OT (pozycja C) nadal podmienia program. Zatrzyma to dopiero kontrola integralności
G-code (w tamtym stanie KP01: podpis/HMAC stacji CAD i kanał szyfrowany; wdrożona jako KO11: podpis wydania Ed25519 i HTTPS). Zaobserwowany rozjazd SHA między `program_wyslany`
a `program_wczytany` jest też punktem wyjścia do logów incydentu (T17).

## T17 · Logi incydentu: ślady podmiany G-code jako baza pod AI

Ślady incydentu z T16 ze wszystkich źródeł, które w labie widzą obrabiarkę, kanał C01 i strefę Z1, ułożone w
jedną oś czasu. Incydent to pozycja C z T16 (lab `v1`, przejęte urządzenie `atakujacy-z1` w strefie Z1), bo
tylko ona nadal się udaje w sieci zabezpieczonej, więc to ją musi wykryć detektor z Etapu 5. Przebieg ma okres
normalnej pracy przed atakiem (ok. 100 s), atak (90 s) i powrót do normy (ok. 110 s). Opis metody i wskaźników:
[docs/eksperymenty/t17-logi-incydentu.md](../../docs/eksperymenty/t17-logi-incydentu.md).

```bash
make v1-down
make t17           # ok. 6 min: incydent, zbieranie śladów, oś czasu, zatrzymanie labu
make t17-os-czasu  # oś czasu od nowa z plików t17-* (bez labu)
```

### Pliki

| Plik | Co widać | Fragment w pliku |
|---|---|---|
| `t17-z1-komorka.pcap` | ruch strefy Z1 przez cały przebieg: legalne programy od stacji CAD przez zaporę, zatrucie ARP i program wgrywany przez proxy atakującego | — |
| `t17-pcap-arp.tsv` | wyciąg tshark z nagrania: odpowiedzi ARP (czas, MAC nadawcy, ogłaszany adres, adresat); atakujący ogłasza adresy zapory i obrabiarki | `10.10.11.254` |
| `t17-pcap-http.tsv` | wyciąg tshark z nagrania: żądania `POST /program` (czas, MAC, nadawca, odbiorca, długość); w czasie ataku nadawcą jest proxy atakującego | `/program`, `10.10.11.66` |
| `t17-logi-cnc-1.jsonl` | log JSON obrabiarki cnc-1: wczytane programy z nadawcą i SHA-256, przeciążenie wrzeciona, koniec programu | `program_wczytany`, `10.10.11.66`, `przeciazenie_wrzeciona` |
| `t17-logi-cad-stacja.jsonl` | log JSON stacji CAD: wysłane programy z SHA-256 i odpowiedzią obrabiarki, w której w czasie ataku wraca inny skrót | `program_wyslany` |
| `t17-logi-broker.txt` | log lokalnego brokera A14: połączenia klientów MQTT po TLS (atak nie dotyka MQTT, broker niesie tylko skutek w telemetrii) | `New client connected`, `bramka` |
| `t17-telemetria.tsv` | surowa telemetria wszystkich obrabiarek z brokera A14 (czas brokera, temat, JSON), subskrypcja kontem `bramka` tylko do odczytu | `wood-tech/hala1/cnc-1/telemetria`, `prad_A` |
| `t17-telemetria-cnc.csv` | ta sama telemetria jako tabela z etykietą `normalny`/`atak` (praca na podmienionym programie): dane pod model TinyML w Etapie 5 | `ts,cnc,pracuje`, `atak` |
| `t17-arp.txt` | migawki tablic sąsiadów zapory fw-ot i obrabiarki cnc-1 przed, w trakcie i po ataku; w trakcie adres zapory ma MAC atakującego | `w trakcie ataku`, `/proc/net/arp` |
| `t17-zapora-fw-ot.txt` | migawki reguł `forward` zapory fw-ot z licznikami: atak wewnątrz strefy Z1 nie przechodzi przez zaporę, więc licznik drop prawie nie rośnie | `fw-ot drop`, `counter packets` |
| `t17-konsola-atakujacego.txt` | konsola narzędzia AiTM z czasem UTC: start, każda podmiana, koniec (punkt odniesienia osi czasu, nie ślad po stronie ofiary) | `[podmiana]`, `F9000` |
| `t17-os-czasu.md` | oś czasu incydentu i tabela wskaźników W1–W4 z chwilą pierwszego wystąpienia i opóźnieniem od startu ataku | `## Wskaźniki incydentu`, `## Oś czasu` |
| `t17-zdarzenia.jsonl` | te same zdarzenia jako JSON (czas, źródło, zdarzenie, opis, wskaźnik, dane): wejście dla dashboardu T27 | `"wskaznik": "W1"`, `"wskaznik": "W4"` |
| `macierz-zagrozen.md` | migawka macierzy zagrożeń z `docs/bezpieczenstwo.md` z dnia oddania sprawozdania Etapu 4 (stan sprzed korekty), z którą porównuje się sprawozdanie | `## Macierz zagrożeń`, `ZG10` |

### Wskaźniki incydentu

| Kod | Wskaźnik | Źródło | Jak wykryć |
|---|---|---|---|
| W1 | zatrucie ARP w strefie Z1 | `t17-pcap-arp.tsv`, `t17-arp.txt` | adres IP ogłaszany przez dwa MAC albo jeden MAC dla kilku adresów; zmiana MAC zapory w tablicy obrabiarki |
| W2 | program od nadawcy spoza conduitu K1 | `t17-logi-cnc-1.jsonl`, `t17-pcap-http.tsv` | `POST /program` od innego adresu niż stacja CAD 10.10.30.41 |
| W3 | rozjazd SHA-256 programu | `t17-logi-cad-stacja.jsonl`, `t17-logi-cnc-1.jsonl` | stacja CAD wysłała legalny skrót, obrabiarka wczytała i potwierdziła inny |
| W4 | przeciążenie wrzeciona | `t17-logi-cnc-1.jsonl`, `t17-telemetria.tsv` | prąd wrzeciona powyżej 20 A (podmieniony posuw F9000 na głębokim przejściu) |

W1 i W2 widać w sieci i u ofiar zanim maszyna zacznie skrawać, W3 w chwili wgrania programu, a W4 dopiero
w skutku fizycznym. Zapora fw-ot i broker A14 nie mają wskaźnika: atak nie przechodzi przez zaporę i nie
dotyka MQTT. Detektor z Etapu 5 uczy się na `t17-telemetria-cnc.csv` (W4 i kształt prądu), a W1–W3 to reguły
dla dashboardu bezpieczeństwa (T27).
