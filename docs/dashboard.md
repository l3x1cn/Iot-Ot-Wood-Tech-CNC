# Dashboardy: bezpieczeństwo (T27) i praca zakładu (T44)

Dashboard zbiera w jednym widoku zdarzenia z ostatniej godziny: programy G-code odrzucone przez obrabiarki (`program_odrzucony`, KO11), odrzucenia zapór fw-ot i fw-it (liczniki z T17) i alarmy detektora anomalii na ESP32 (T21). Jest podglądem dla kontroli KP03 (zbieranie logów incydentu) i nie otwiera żadnego połączenia do stref OT (zasada KO12).

Obok niego działa dashboard „Praca zakładu” (T44), który jest stroną startową Grafany. Pokazuje ciągły przebieg pracy: prąd, temperaturę, obroty i posuw obrabiarek, odpylanie, połączenia na brokerach MQTT i aktywność usług. Dashboard bezpieczeństwa w spokojnej pracy pokazuje same zera, bo liczy tylko zdarzenia alarmowe, więc bez widoku pracy nie było widać, czy lab w ogóle działa.

## Wybór narzędzia

Zespół wybrał Grafanę z Loki, a logi zbiera Alloy na hoście labu. Uzasadnienie:

- **Zero połączeń z OT.** Alloy czyta pliki logów kontenerów z dysku hosta (`/var/lib/docker/containers`, tylko do odczytu, bez `docker.sock`) i wypycha je do Loki w osobnej sieci `monitoring`. Ta sieć nie należy do żadnej strefy i nie ma interfejsu na zaporach, więc ani dashboard nie dociera do OT, ani OT do dashboardu. W wariancie z Node-RED Dashboard w IDMZ zdarzenia musiałyby iść nowymi tematami mostu A14 → A18, a zapory musiałyby same coś wysyłać.
- **Bez zmian w urządzeniach.** Symulatory już piszą zdarzenia jako JSON na stdout (T17). Wystarczyły etykiety compose w logach (`logging: *logi` w `lab/v1/compose.yaml`) i wiersz z licznikiem odrzuceń, który zapora wypisuje co 15 s (`lab/obrazy/router/start.sh`).
- **Mało zasobów.** Loki, Alloy i Grafana mają limity 256, 192 i 256 MB i mieszczą się obok labu na maszynie z 8 GB RAM.
- **Zapytania w pliku.** Panele to wyrażenia LogQL w [bezpieczenstwo.json](../lab/monitoring/grafana/dashboards/bezpieczenstwo.json). Test e2e wykonuje te same wyrażenia, więc sprawdza to, co widzi operator.

## Uruchomienie

```bash
make up              # lab v1 i dashboard jednym poleceniem (make up-atak: z przejętym komputerem biurowym)
make down            # zatrzymuje dashboard i lab v1
```

Albo osobno:

```bash
make v1-up-atak      # albo make v1-up
make t27-up          # Loki, Alloy, Grafana; widok: http://127.0.0.1:3000 („Praca zakładu”, „Bezpieczeństwo zakładu”)
make t27-status      # czy logi labu docierają do Loki: wiersze na usługę z ostatnich 5 min
make t27-esp32       # powtórka logu UART z make t21 (domyślnie evidence/etap-5/t21-uart.log)
make test-dashboard  # testy e2e dashboardu (część make test-v1)
make t27-down
```

Grafana i Loki słuchają tylko na `127.0.0.1` hosta. Z Windowsa widok otwiera tunel SSH: `ssh -L 3000:127.0.0.1:3000 <debian>`, a potem `http://127.0.0.1:3000`. Grafana działa bez logowania, tylko z rolą przeglądającego.

Między dashboardami przełącza przycisk w prawym górnym rogu widoku. `make t27-status` (wołane też przez `make up`) kończy się błędem, gdy w Loki nie ma żadnego wiersza z labu, czyli gdy panele byłyby puste. Katalog logów kontenerów Makefile bierze z `docker info` (`WT_LOGI_DOCKERA`), więc dashboard działa też przy innym `data-root` Dockera niż `/var/lib/docker`.

## Co pokazuje widok

| Panel | Źródło | Zapytanie (skrót) |
|---|---|---|
| Odrzucone programy G-code (1 h) | logi `cnc-1`, `cnc-2` | `count_over_time` zdarzeń `program_odrzucony` |
| Odrzucenia zapór fw-ot i fw-it (pakiety, 1 h) | logi `fw-ot`, `fw-it` | suma `przyrost` ze zdarzeń `odrzucone_pakiety` |
| Alarmy detektora anomalii ESP32 (1 h) | log UART z T21 (`esp32-t21`) | liczba wierszy `ALARM` |
| Odrzucenia zapór w czasie | jak wyżej | suma `przyrost` w przedziałach |
| program_odrzucony: nadawca, program, powód | logi obrabiarek | wiersze zdarzeń |
| Alarmy ESP32 (UART) | log UART | wiersze `ALARM` |

## Dashboard pracy zakładu (T44)

Brokery nie są źródłem danych, bo dashboard nie może łączyć się ze strefami. Dlatego obrabiarki i sterownik odpylania w labie `v1` dopisują do logu wiersz `telemetria` co 2 s (`LOG_TELEMETRII_S` w `lab/v1/compose.yaml`; w `v0` wyłączone). To ten sam odczyt, który urządzenie publikuje po MQTT co sekundę, tylko zapisany na stdout, skąd Alloy czyta go z hosta.

| Panel | Źródło | Zapytanie (skrót) |
|---|---|---|
| Usługi labu z logami (5 min) | logi wszystkich usług `wt-v1` | liczba usług z co najmniej jednym wierszem |
| Prąd wrzeciona teraz, Prąd wrzeciona | `telemetria` z `cnc-1`, `cnc-2` | `prad_A`, linia progu 20 A |
| Temperatura wrzeciona, Obroty wrzeciona, Posuw | `telemetria` obrabiarek | `temperatura_C`, `obroty_rpm`, `posuw_mm_min` |
| Programy zakończone (1 h), Programy wczytane i zakończone | logi obrabiarek | `program_wczytany`, `program_zakonczony` |
| Stężenie pyłu teraz, Odpylanie: stężenie pyłu, obroty wentylatora, podciśnienie | `telemetria` z `plc-odpylanie` | `pyl_mg_m3` (próg alarmu 50), `obroty_rpm`, `podcisnienie_Pa` |
| Połączenia klientów MQTT (1 h), Brokery MQTT: połączenia i rozłączenia klientów | logi `broker-lokalny`, `broker-idmz`, `chmura-mqtt` | wiersze o połączeniach i rozłączeniach |
| Telemetria urządzeń (wiersze na minutę) | `telemetria` wszystkich urządzeń | liczba wierszy na usługę, norma 30 |
| Aktywność usług (wiersze logów, 5 min) | logi wszystkich usług | liczba wierszy na usługę |
| Zdarzenia pracy, Logi brokerów MQTT | logi urządzeń i brokerów | wiersze bez telemetrii |

## Testy

- [tests/dokumentacja/test_dashboard.py](../tests/dokumentacja/test_dashboard.py) (bez labu): sieć dashboardu poza strefami i bez wspólnej sieci z labem, żadna reguła fw-ot ani fw-it nie wskazuje podsieci dashboardu, brak `docker.sock`, logi wszystkich usług labu z etykietami compose, panele obejmują trzy rodzaje zdarzeń z ostatniej godziny, obrazy przypięte skrótem; dashboard pracy jest stroną startową, czyta pola, które symulatory zapisują w wierszu `telemetria`, a `make up` stawia lab z dashboardem.
- [tests/security/test_t27_dashboard.py](../tests/security/test_t27_dashboard.py) (lab v1 i dashboard, w CI w jobie e2e-v1): program bez podpisu z `atakujacy-z1`, połączenie z PLC odrzucone na fw-ot i powtórka alarmów ESP32 pojawiają się w panelach; z Grafany nie ma drogi do A14 i PLC, a z `cnc-1` do Loki; w zwykłej pracy bez ataku panele dashboardu pracy mają dane (prąd obu obrabiarek, pył, aktywne usługi).

## Ograniczenia

- **Logi z hosta to skrót labu.** W zakładzie strefy nie dzielą hosta: urządzenia wysyłałyby zdarzenia (syslog, MQTT) do kolektora w IDMZ albo strefie bezpieczeństwa, a kanał trzeba by dodać do tabeli conduitów. W labie host jest jedynym miejscem, które widzi logi wszystkich stref bez nowych kanałów.
- **Alloy czyta logi wszystkich kontenerów hosta.** Wysyła tylko te z etykietą usługi compose, ale sam ma do nich dostęp do odczytu. Kto przejmie Alloy, ten przeczyta logi labu, ale nie zmieni ich i nie dotrze do stref.
- **ESP32 nie ma sieci.** Alarm jest lokalny (UART, GPIO2). Do dashboardu trafia log UART z `make t21` przez krótki kontener bez sieci (`make t27-esp32`), czyli powtórka, a nie strumień na żywo.
- **Zapory tylko liczą.** Reguła `log` w kontenerze nic nie zapisuje (KO10), więc panel pokazuje liczbę odrzuconych pakietów, a nie ich adresy.
- **Ruch MQTT tylko pośrednio.** Dashboard nie subskrybuje brokerów, więc nie liczy wiadomości. Widać połączenia i rozłączenia klientów z logów brokerów oraz to, czy urządzenia zapisują telemetrię.
- **Aktywność to nie stan kontenera.** Bez dostępu do API Dockera dashboard wie tylko, kto pisze logi. Zapory piszą przy odrzuceniach, a serwer plików przy pobraniach, więc brak słupka nie musi oznaczać awarii.
- **Telemetria co 2 s.** Wykres prądu jest podglądem pracy, a nie danymi dla detektora: model z T20 pracuje na próbkach 10 Hz na ESP32.
- **Dane w pamięci.** Loki trzyma dane w tmpfs (retencja 24 h). Po `make t27-down` dashboard startuje od zera i czyta logi kontenerów, które wciąż istnieją.
