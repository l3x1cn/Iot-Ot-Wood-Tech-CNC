# Etap 4 po korekcie architektury (T34): dowody T16 i T17 z KO11 i KO12

Te same eksperymenty co w [evidence/etap-4/](../README.md), powtórzone w labie po korekcie T28–T33: kanał C01
(stacja CAD → obrabiarka) idzie po HTTPS 8443, obrabiarka wczytuje tylko program z poprawnym podpisem wydania
Ed25519 (KO11), a IDMZ nie otwiera żadnego połączenia do OT (KO12: most A14 sam wypycha dane do A18). Migawka
sprzed korekty w katalogu nadrzędnym zostaje bez zmian (pilnuje tego test skrótów SHA-256 w
`tests/dokumentacja/test_dowody_etap_4.py`).

Pliki powstają na runnerze GitHub Actions przez workflow `dowody` (cel `t16` i `t17`), a lokalnie tak samo:

```bash
make v0-down v1-down
make t16           # ok. 4 min: trzy pozycje ataku, nagrania, zrzuty, zatrzymanie labów
make t17           # ok. 6 min: incydent, zbieranie śladów, oś czasu, zatrzymanie labu
make t17-os-czasu  # oś czasu od nowa z plików t17-* (bez labu)
```

## T16 · Eksperyment po korekcie: podmiana G-code w locie

Narzędzie i pozycje jak przed korektą ([docs/eksperymenty/t16-podmiana-gcode.md](../../../docs/eksperymenty/t16-podmiana-gcode.md)).
W pozycji C atakujący po nieudanym przechwyceniu wysyła zmieniony program (posuw `F9000`) prosto na obrabiarkę:
raz bez podpisu i raz z fałszywym podpisem. Zna treść programu, ale nie ma klucza wydania.

### Trzy pozycje atakującego

| Pozycja | Skąd | Ofiary (AiTM) | Wynik |
|---|---|---|---|
| A | v0, przejęte biuro `biuro-pc` 10.10.0.66 (płaska sieć) | stacja CAD 10.10.0.41 ↔ cnc-1 10.10.0.11 | podmiana **udana** |
| B | v1, przejęte biuro `biuro-pc` 10.10.40.66 (strefa Z6) | stacja CAD 10.10.30.41 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** (segmentacja) |
| C | v1, przejęte urządzenie `atakujacy-z1` 10.10.11.66 (strefa Z1) | zapora fw-ot 10.10.11.254 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** (KO11: HTTPS i podpis wydania) |

Zmienił się tylko wynik pozycji C. Przed korektą był to jedyny udany atak w `v1` (ZG10); teraz przechwycone
połączenie niesie wyłącznie rekordy TLS, których proxy nie umie zmienić, a program wysłany wprost obrabiarka
odrzuca (`program_odrzucony`, HTTP 403).

### Pliki

| Plik | Co widać | Fragment w pliku |
|---|---|---|
| `v0-zaklad.pcap` | ruch sieci zakładu v0 w czasie pozycji A: żądania HTTP `POST /program` i odpowiedzi obrabiarki | — |
| `v1-z1-komorka.pcap` | ruch strefy Z1 v1: G-code po HTTPS 8443 przez zaporę OT, przechwycenie i wysyłka z wnętrza strefy (pozycja C) | — |
| `v1-z6-biuro.pcap` | ruch strefy biura v1 w czasie pozycji B: kilka ramek, bo `arpspoof` z biura nie znajduje ofiar z OT | — |
| `logi-v0.txt` | zdarzenia `program_wyslany` (stacja CAD) i `program_wczytany` (cnc-1) w v0, z podmienionym skrótem | `program_wczytany` |
| `logi-v1.txt` | zdarzenia v1: legalne programy z podpisem i odrzucenia programów z wnętrza Z1 | `program_wyslany`, `program_odrzucony` |
| `zrzut-t16-1-podmiana-v0.txt` | tshark: strumień HTTP ze stacji CAD do cnc-1 w v0 z podmienionym posuwem | `Pozycja A` |
| `zrzut-t16-2-biuro-v1.txt` | tshark: w nagraniu biura v1 żadnego połączenia z obrabiarką na :8443 | `Pozycja B` |
| `zrzut-t16-3-wnetrze-v1.txt` | tshark: w strefie Z1 brak jawnego `POST /program`, tylko rekordy TLS na 8443 | `Pozycja C`, `8443` |
| `zapory-v1.txt` | liczniki reguł `forward` obu zapór: ile pakietów spoza conduitów odrzuciły | `fw-ot`, `counter packets` |
| `konsola-t16.txt` | wyniki trzech pozycji (linie `WYNIK`) i kody HTTP wysyłek z wnętrza Z1 | `[C] WYNIK`, `[C] wstrzykniecie`, `HTTP 403` |

## T17 · Logi incydentu po korekcie

Ten sam przebieg co przed korektą (ok. 100 s normy, 90 s ataku, ok. 110 s po ataku) z pozycji C. Atak nie ma już
skutku fizycznego: obrabiarka pracuje tylko na legalnym programie, więc telemetria nie ma etykiety `atak`, a
wskaźniki W3 (rozjazd SHA) i W4 (przeciążenie) nie występują. Zostają ślady próby: zatrucie ARP (W1), połączenia
z obrabiarką spoza conduitu K1 (W2) i odrzucone programy (W5).

### Pliki

| Plik | Co widać | Fragment w pliku |
|---|---|---|
| `t17-z1-komorka.pcap` | ruch strefy Z1 przez cały przebieg: legalne programy po HTTPS przez zaporę, zatrucie ARP, sesje TLS atakującego | — |
| `t17-pcap-arp.tsv` | wyciąg tshark z nagrania: odpowiedzi ARP (czas, MAC nadawcy, ogłaszany adres, adresat) | `10.10.11.254` |
| `t17-pcap-tls.tsv` | wyciąg tshark z nagrania: powitania TLS (ClientHello) na 8443 (czas, MAC, nadawca, odbiorca, port); w czasie ataku nadawcą jest atakujący | `8443`, `10.10.11.66` |
| `t17-logi-cnc-1.jsonl` | log JSON obrabiarki cnc-1: legalne programy z `podpis: ok`, odrzucenia i zerwane połączenia od atakującego | `program_wczytany`, `program_odrzucony`, `10.10.11.66` |
| `t17-logi-cad-stacja.jsonl` | log JSON stacji CAD: wysłane programy z podpisem i ewentualne błędy wysyłki w czasie przechwycenia | `program_wyslany` |
| `t17-logi-broker.txt` | log lokalnego brokera A14: połączenia klientów MQTT po TLS | `New client connected` |
| `t17-telemetria.tsv` | surowa telemetria obrabiarek z brokera A18 (wypychana mostem z A14), subskrypcja kontem `bramka` | `wood-tech/hala1/cnc-1/telemetria`, `prad_A` |
| `t17-telemetria-cnc.csv` | ta sama telemetria jako tabela z etykietą; po korekcie wszystkie próbki są `normalny` | `ts,cnc,pracuje`, `normalny` |
| `t17-arp.txt` | migawki tablic sąsiadów zapory fw-ot i obrabiarki cnc-1 przed, w trakcie i po ataku | `w trakcie ataku`, `/proc/net/arp` |
| `t17-zapora-fw-ot.txt` | migawki reguł `forward` zapory fw-ot z licznikami | `fw-ot drop`, `counter packets` |
| `t17-konsola-atakujacego.txt` | konsola narzędzia AiTM i wysyłek wprost z czasem UTC: start, przechwycenia, odpowiedzi HTTP 403, koniec | `[atak] start`, `[wstrzykniecie]`, `HTTP 403` |
| `t17-os-czasu.md` | oś czasu incydentu i tabela wskaźników W1–W5 | `## Wskaźniki incydentu`, `program_odrzucony` |
| `t17-zdarzenia.jsonl` | te same zdarzenia jako JSON (wejście dla dashboardu T27) | `"wskaznik": "W1"`, `"wskaznik": "W2,W5"` |

### Wskaźniki incydentu po korekcie

| Kod | Wskaźnik | Po korekcie | Źródło |
|---|---|---|---|
| W1 | zatrucie ARP w strefie Z1 | występuje | `t17-pcap-arp.tsv`, `t17-arp.txt` |
| W2 | połączenie z obrabiarką spoza conduitu K1 | występuje | `t17-pcap-tls.tsv`, `t17-logi-cnc-1.jsonl` |
| W3 | rozjazd SHA-256 programu | brak | `t17-logi-cad-stacja.jsonl`, `t17-logi-cnc-1.jsonl` |
| W4 | przeciążenie wrzeciona | brak | `t17-logi-cnc-1.jsonl`, `t17-telemetria.tsv` |
| W5 | program odrzucony przez obrabiarkę (KO11) | występuje | `t17-logi-cnc-1.jsonl` |

### Co z tego wynika

KO11 zamienia skutek ataku z wnętrza Z1 (program z innym posuwem i przeciążenie wrzeciona) w zdarzenie w logu
obrabiarki. Detektor prądu z Etapu 5 nie ma tu czego wykryć, bo maszyna pracuje normalnie, więc o incydencie
mówią W1, W2 i W5: to reguły dla dashboardu bezpieczeństwa (T27). Ryzyko szczątkowe bez zmian: podpis nie
wiąże programu z maszyną ani czasem (powtórzenie podpisanego programu, ZG22) i w strefie Z1 nie ma filtrowania
ruchu między urządzeniami (KP06).
