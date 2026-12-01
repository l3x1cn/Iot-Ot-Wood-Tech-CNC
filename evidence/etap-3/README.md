# Etap 3: analiza ruchu

Pliki z tego katalogu pokazują stan labu z dnia oddania sprawozdania Etapu 3 (commit `80636df`, sprawozdanie T14; nagrania powstały w `78a591a`, T13; przed korektą architektury T28–T31). Obecny lab `v1` różni się od nich (HTTPS i podpis G-code, C07 jako push do A18), więc `make v1-analiza` daje dziś inne wyniki i kasuje oraz nadpisuje pliki z tego katalogu (do czasu T34 nie uruchamiaj go tutaj); odtworzenie: `git switch --detach 80636df && make v1-analiza`.

## T08 · Ruch `v0` przed zabezpieczeniem

Dowód, że w sieci niebezpiecznej dane i komendy idą jawnym tekstem: da się je podsłuchać, a komendy wstrzyknąć z przejętego komputera biurowego. Wszystko z tego katalogu powstaje jednym poleceniem na wyłączonym labie:

```bash
make v0-down
make v0-analiza   # ok. 2 min: nagranie, scenariusz z biura, zrzuty, zatrzymanie labu
```

Skrypt [scripts/analiza_v0.sh](../../scripts/analiza_v0.sh) startuje lab `v0` razem z `biuro-pc` i od pierwszego pakietu nagrywa oba mosty Dockera przez 110 s. Most `wt0-zaklad` to sieć zakładu, czyli to, co widzi Wireshark na porcie lustrzanym przełącznika. Most `wt0-internet` to łącze do chmury za NAT routera, czyli to, co widzi każdy na drodze do brokera. W tym czasie stacja CAD wysyła G-code na obie obrabiarki, a z biura idzie scenariusz:

| Sekunda od startu | Z biura (`biuro-pc`, 10.10.0.66) | Słabość `v0` |
|---|---|---|
| 40 | anonimowa subskrypcja wszystkich tematów brokera (`#`) | 2, 3 |
| 45 | odczyt rejestrów i cewek PLC odpylania, wyłączenie wentylatora, po 5 s ponowne włączenie | 1, 5 |
| 68 | komenda `STOP` dla `cnc-1` w trakcie programu | 2, 3 |
| 78 | komenda `START` dla `cnc-1` | 2, 3 |

Numery słabości są z [lab/README.md](../../lab/README.md) („Celowe słabości v0”). Zrzuty robi tshark z obrazu `biuro-pc`, czyli Wireshark w wierszu poleceń z tymi samymi dekoderami protokołów. Każdy zrzut ma na początku nagranie i filtr, którym ten sam widok otwiera się w Wiresharku. Pod listą ramek są szczegóły jednej ramki i jej bajty, jak w dolnych panelach Wiresharka.

### Pliki

Kolumna „Fragment w pliku” to teksty, które test [test_dowody_etap_3.py](../../tests/dokumentacja/test_dowody_etap_3.py) znajduje w pliku po każdym nagraniu.

| Plik | Co widać | Fragment w pliku |
|---|---|---|
| `v0-zaklad.pcap` | cały ruch sieci zakładu w czasie scenariusza: telemetria, G-code, Modbus i komendy z biura | — |
| `v0-internet.pcap` | ruch zakładu do brokera w chmurze; wszystkie urządzenia, także biuro, mają ten sam adres NAT 203.0.113.2 | — |
| `zrzut-1-telemetria-mqtt.txt` | telemetria wrzeciona `cnc-1` w internecie jako jawny JSON: stan pracy, nazwa i SHA-256 programu, obroty, prąd i temperatura | `Topic: wood-tech/hala1/cnc-1/telemetria`, `"pracuje": true`, `"sha256"` |
| `zrzut-2-gcode-http.txt` | pełny program G-code wysłany ze stacji CAD na `cnc-1` w żądaniu HTTP bez uwierzytelnienia, z nazwą pliku w nagłówku i odpowiedzią obrabiarki | `POST /program HTTP/1.1`, `X-Program: blat-stolu.nc`, `M3 S18000`, `"sha256"` |
| `zrzut-3-modbus.txt` | biuro czyta rejestry i cewki PLC odpylania i zapisuje cewkę 0 (wentylator); PLC przyjmuje zapis od każdego, kto zna adres | `Read Holding Registers`, `Write Single Coil`, `Src: 10.10.0.66, Dst: 10.10.0.21` |
| `zrzut-4-wstrzykniecie-mqtt.txt` | `cnc-1` subskrybuje swój temat komend, biuro publikuje w nim `STOP` i `START`, a broker przekazuje obie komendy obrabiarce | `Src: 10.10.0.66, Dst: 203.0.113.10`, `Topic: wood-tech/hala1/cnc-1/komenda`, `Message: STOP` |
| `zrzut-5-podsluch-mqtt.txt` | biuro łączy się z brokerem bez nazwy użytkownika i hasła i subskrybuje wszystkie tematy | `User Name Flag: Not set`, `Password Flag: Not set`, `Subscribe Request`, `Topic: #` |
| `konsola-biuro-pc.txt` | polecenia atakującego i ich wyniki: odebrana telemetria maszyn i odpylania, wartości rejestrów PLC przed wyłączeniem wentylatora i po nim, wysłane komendy | `mosquitto_sub`, `wood-tech/hala1/odpylanie/stan`, `zapis cewki 0 = 0: wentylator wylaczony` |
| `logi-labu.txt` | skutki po stronie urządzeń: obrabiarka wykonuje `STOP` i `START` z biura, PLC loguje wyłączenie wentylatora, broker przyjmuje anonimowych klientów z tego samego adresu co maszyny | `"zdarzenie": "komenda_mqtt"`, `"komenda": "STOP"`, `"wentylator": false`, `"nadawca": "10.10.0.41"` |

### Co z tego wynika

- **Poufność.** Telemetria, G-code i stan odpylania są czytelne bez żadnych kluczy, zarówno w sieci zakładu, jak i w internecie. G-code to projekt mebla, czyli własność intelektualna eksportera. Telemetria zdradza, który program i kiedy pracuje.
- **Uwierzytelnienie.** Broker przyjmuje klienta bez nazwy i hasła, a PLC przyjmuje zapis Modbus od każdego. Broker nie odróżni biura od maszyn nawet po adresie, bo za NAT wszystkie mają 203.0.113.2.
- **Integralność.** Nic nie chroni treści w drodze. Obrabiarka podaje SHA-256 odebranego programu, ale tylko w odpowiedzi i telemetrii, które też idą jawnie, więc podmieniony program z przeliczonym skrótem jest nie do odróżnienia. Podmianę w locie pokaże T16.
- **Komendy.** Jedna wiadomość MQTT z biura zatrzymuje obrabiarkę w trakcie programu i ją uruchamia, a jeden zapis Modbus wyłącza odpylanie. W `v1` blokują to strefy i zapory (T09), TLS (T10) i ACL brokera (T11). Komendy z chmury nie mają w `v1` drogi do maszyn (F02, F07 w [modelu stref](../../docs/architektura/strefy-i-conduity.md)), a `START` i `STOP` wydaje tylko operator z panelu (N01).
- **Punkt obserwacji.** Nagranie z mostu Dockera odpowiada portowi lustrzanemu. Atakujący w płaskiej sieci może zdobyć ten sam widok przez ARP spoofing (`arpspoof` w `biuro-pc`), co wykorzystuje T16. Analiza ruchu po zabezpieczeniu (T13, niżej) powtarza ten scenariusz na labie `v1`.

### W Wiresharku

Pliki pcap otwierają się wprost w Wiresharku (Plik → Otwórz), a filtr z nagłówka zrzutu wpisuje się w pole filtra wyświetlania. Dla G-code: prawy przycisk na ramce `POST /program` → Śledź → Strumień TCP. Zrzuty ekranu do sprawozdania robimy z tych widoków.

## T13 · Ruch `v1` po zabezpieczeniu

Ten sam scenariusz z przejętego komputera biurowego na sieci zabezpieczonej: strefy i zapory (T09), MQTT tylko po TLS (T10), konta i ACL (T11), bramka do chmury w IDMZ (T12). Pliki powstają jednym poleceniem na wyłączonym labie, na Debianie albo innej pełnej maszynie z Dockerem (w kontenerze bez routingu między mostami przepływy między strefami nie działają):

```bash
make v1-down
make v1-analiza   # ok. 3 min: nagranie, scenariusz z biura, zrzuty, liczniki zapór, zatrzymanie labu
```

Skrypt [scripts/analiza_v1.sh](../../scripts/analiza_v1.sh) startuje lab `v1` z `biuro-pc` i od pierwszego pakietu nagrywa przez 140 s mosty stref Z1 (komórka CNC), Z2 (odpylanie), Z4 (operacje z brokerem A14 i stacją CAD), Z6 (biuro) oraz internet. Biuro ma teraz adres 10.10.40.66 w strefie Z6, a maszyn i brokerów szuka po adresach IP, bo nazw z innych stref nie rozwiązuje. Każda próba ma limit czasu, bo zapory odrzucają pakiety bez odpowiedzi, a dla adresów stref OT, do których z biura nie ma trasy, fw-it odsyła najwyżej ICMP „sieć nieosiągalna”.

| Sekunda od startu | Z biura (`biuro-pc`, 10.10.40.66) | Odpowiednik w `v0` |
|---|---|---|
| 40 | skan portów 80, 502, 1883, 8080 i 8883 obrabiarki, PLC, brokera A14, serwera projektów i brokera w chmurze | rozpoznanie (w `v0` zbędne, wszystko było w jednej sieci) |
| 70 | subskrypcja wszystkich tematów (`#`) brokera w chmurze na 1883 i 8883 oraz brokera A14 na 8883, bez konta | podsłuch w 40 s |
| 95 | połączenie Modbus z PLC odpylania i zapis cewki 0 (wentylator) | zapis cewki w 45 s |
| 112 | komenda `STOP` dla `cnc-1` do brokera w chmurze | `STOP` w 68 s |
| 122 | komenda `START` dla `cnc-1` do brokera A14 po TLS, bez konta | `START` w 78 s |

### Pliki

Kolumna „Brak w pliku” to teksty, których test [test_dowody_etap_3.py](../../tests/dokumentacja/test_dowody_etap_3.py) w pliku nie może znaleźć. W nagraniach `wood-tech/hala1` to prefiks tematów MQTT: w `v0` jest w każdej ramce telemetrii, a w `v1` szyfruje go TLS.

| Plik | Co widać | Fragment w pliku | Brak w pliku |
|---|---|---|---|
| `v1-z1-komorka.pcap` | ruch komórki CNC: telemetria obrabiarek do A14 po TLS na 8883 i G-code ze stacji CAD na 8080, który nadal idzie jawnym HTTP | `M3 S18000` | `wood-tech/hala1` |
| `v1-z2-odpylanie.pcap` | stan odpylania z PLC do A14 po TLS; żadnego pakietu z biura | — | `wood-tech/hala1` |
| `v1-z4-operacje.pcap` | strefa operacji: broker A14 przyjmuje TLS od maszyn, PLC i bramki, stacja CAD pobiera projekty z serwera i wysyła G-code | `M3 S18000` | `wood-tech/hala1` |
| `v1-z6-biuro.pcap` | wszystko, co biuro wysłało w czasie scenariusza: skan, próby MQTT i Modbus, wszystkie bez odpowiedzi | — | `wood-tech/hala1` |
| `v1-internet.pcap` | ruch do chmury: jedyne połączenie to bramka A15 za NAT 203.0.113.2 do brokera A09 po TLS | — | `wood-tech/` |
| `zrzut-v1-1-telemetria-tls.txt` | telemetria `cnc-1` do A14 jako zaszyfrowane rekordy TLS, liczba ramek MQTT czytelnych dla Wiresharka we wszystkich nagraniach i konwersacje TCP w internecie | `ramki MQTT jawnym tekstem we wszystkich nagraniach v1: 0`, `Application Data`, `203.0.113.10:8883` | `"pracuje"` |
| `zrzut-v1-2-gcode-http.txt` | G-code ze stacji CAD na `cnc-1` nadal jawnym HTTP; dojść do niego może już tylko stacja CAD, a podsłuchać tylko urządzenie w Z1 albo Z4 | `POST /program HTTP/1.1`, `X-Program: blat-stolu.nc`, `M3 S18000` | `10.10.40.66` |
| `zrzut-v1-3-modbus.txt` | biuro wysyła SYN do PLC na 502 i nie dostaje odpowiedzi od PLC, tylko ICMP „sieć nieosiągalna” od fw-it; Modbus nie pojawia się w żadnym nagraniu | `ramki Modbus we wszystkich nagraniach v1: 0`, `ramki z biura (10.10.40.66) w strefie odpylania Z2: 0`, `→ 502 [SYN]` | `Write Single Coil` |
| `zrzut-v1-4-mqtt-z-biura.txt` | próby podsłuchu i komend MQTT z biura do obu brokerów: same SYN bez odpowiedzi, żadnej wiadomości PUBLISH | `wiadomości MQTT PUBLISH we wszystkich nagraniach v1: 0`, `połączenia z internetu na jawny MQTT 1883: 0`, `→ 1883 [SYN]`, `→ 8883 [SYN]` | `Message: STOP` |
| `zrzut-v1-5-skan-z-biura.txt` | skan portów z biura: SYN do maszyn, PLC, brokerów i serwera bez żadnego SYN-ACK; pakiety biura nie docierają do stref OT | `odpowiedzi SYN-ACK do biura: 0`, `ramki z biura w strefach OT (Z1, Z2, Z4): 0` | `[SYN, ACK]` |
| `konsola-biuro-pc-v1.txt` | polecenia atakującego i ich wyniki: porty filtrowane, sieć OT nieosiągalna albo przekroczony limit czasu MQTT, brak połączenia z PLC, więc zapis cewki się nie wykonał | `nmap`, `filtered`, `mosquitto_sub`, `[kod wyjścia`, `brak polaczenia z PLC 10.10.12.21` | `zapis cewki 0 = 0` |
| `logi-labu-v1.txt` | skutki po stronie urządzeń: maszyny i bramka logują się na brokery swoimi kontami, obrabiarki wczytują programy, a żadna nie dostaje komendy | `as cnc-1`, `as bramka-a15-chmura`, `program_wczytany` | `komenda_mqtt`, `10.10.40.66` |
| `zapory-v1.txt` | reguły forward obu zapór z licznikami: przechodzą tylko conduity, reszta trafia do licznika odrzuceń | `policy drop`, `fw-it drop`, `fw-ot drop`, `counter packets` | — |
| `acl-a14.txt` | plik ACL lokalnego brokera A14 z Etapu 3 (kopia `lab/v1/mosquitto/acl`, którą pokazuje sprawozdanie): konta urządzeń i bramki z odczytem | `user bramka`, `topic read wood-tech/hala1/+/telemetria` | — |
| `acl-chmura.txt` | plik ACL brokera w chmurze A09 z Etapu 3 (kopia `lab/v1/mosquitto/chmura-acl`): bramka pisze, klient chmury tylko czyta | `user chmura-monitor`, `topic write wood-tech/chmura/#` | — |

### Co było widać w `v0`, a czego nie widać w `v1`

| Co | `v0` (T08) | `v1` (T13) | Kontrola |
|---|---|---|---|
| Telemetria maszyn i stan odpylania | jawny JSON w sieci zakładu i w internecie (zrzut 1) | tylko rekordy TLS; 0 ramek MQTT czytelnych dla Wiresharka (zrzut v1-1) | TLS na 8883 (T10) |
| Ruch do chmury | wszystkie urządzenia, także biuro, prosto do brokera w chmurze | jedno połączenie TLS: bramka A15 z IDMZ do A09, z polami odciętymi przez filtr | bramka (T12), fw-it (T09) |
| Podsłuch wszystkich tematów z biura | anonimowa subskrypcja `#` działa (zrzut 5) | SYN bez odpowiedzi do obu brokerów (zrzut v1-4) | strefy i fw-it (T09); konto i ACL (T11), gdyby pakiet doszedł |
| Komendy `STOP` i `START` z biura | broker przekazuje je obrabiarce, ta się zatrzymuje (zrzut 4) | 0 wiadomości PUBLISH, obrabiarka nie loguje `komenda_mqtt` (zrzut v1-4, logi) | strefy i fw-it (T09); tematów komend nie publikuje żadne konto (T11) |
| Zapis cewki PLC z biura | wentylator odpylania wyłączony jednym zapisem (zrzut 3) | 0 ramek Modbus, PLC nie dostaje pakietu z biura (zrzut v1-3) | strefa Z2 i brak drogi z biura do OT (T09) |
| Rozpoznanie z biura | całe OT w tej samej sieci | wszystkie porty OT i brokerów filtrowane, 0 SYN-ACK (zrzut v1-5) | polityka drop zapór (T09) |
| G-code ze stacji CAD | jawny HTTP, wysłać i przechwycić może każdy w zakładzie (zrzut 2) | **nadal jawny HTTP** (zrzut v1-2), ale wysyła tylko stacja CAD, a widać go tylko w Z1 i Z4 | fw-ot, kanał C01 (T09); integralność programu: T15, T16 |

### Co z tego wynika

- **Poufność.** Dane produkcyjne nie dają się już odczytać z sieci. Nawet ten, kto nagrywa strefę komórki albo łącze do chmury, widzi tylko rekordy TLS. Do chmury trafiają tylko pola, które przepuszcza bramka.
- **Uwierzytelnienie i komendy.** Z biura nie da się już połączyć z żadnym brokerem ani z PLC, więc scenariusz z `v0` kończy się na pierwszym pakiecie. Gdyby atakujący dostał się do strefy OT, broker i tak odrzuci klienta bez konta, a komendy nie opublikuje żadne konto z ACL (testy `make test-acl`).
- **Ryzyko szczątkowe.** G-code nadal idzie jawnym HTTP bez uwierzytelnienia w kanale C01. Zapora OT pozwala wysłać program tylko stacji CAD, ale urządzenie przejęte w Z1 albo Z4 może go podejrzeć i podmienić w locie. To jest punkt wyjścia eksperymentu T16 i macierzy STRIDE w T15. Ruch Modbus panelu operatora (C05) jest poza symulacją.
- **Ślady.** Odrzucone pakiety zostają tylko w licznikach zapór (`zapory-v1.txt`). Zbieranie logów incydentu do analizy daje T17.
