# T17 · Oś czasu incydentu: podmiana G-code w locie z wnętrza strefy Z1 (lab v1)

Plik wygenerowany przez `scripts/os_czasu_incydentu.py` z surowych śladów `t17-*` (`make t17`). Czas UTC.

- Okno ataku (konsola atakującego): 2026-12-03T17:04:20Z → 2026-12-03T17:05:56Z
- MAC atakującego (`atakujacy-z1` 10.10.11.66): 66:e1:74:f0:9f:bc
- Telemetria: 608 próbek, w tym 0 z etykietą `atak`; maks. prąd wrzeciona 11.873 A
- Programy odrzucone przez obrabiarkę (`program_odrzucony`, KO11): 2

## Wskaźniki incydentu

| Kod | Wskaźnik | Zdarzeń | Pierwsze | s od startu ataku | Źródła |
|---|---|---|---|---|---|
| W1 | zatrucie ARP w strefie Z1 | 5 | 2026-12-03T17:04:22Z | 2 | cnc-1, fw-ot, pcap Z1 |
| W2 | program od nadawcy spoza conduitu K1 | 8 | 2026-12-03T17:04:41Z | 21 | cnc-1, pcap Z1 |
| W3 | rozjazd SHA-256 programu (CAD ≠ obrabiarka) | 0 | — | — | — |
| W4 | przeciążenie wrzeciona (prąd > 20 A) | 0 | — | — | — |
| W5 | program odrzucony przez obrabiarkę (KO11: brak lub zły podpis) | 2 | 2026-12-03T17:04:41Z | 21 | cnc-1 |

## Oś czasu

| Czas (UTC) | Źródło | Zdarzenie | Opis | Wskaźnik |
|---|---|---|---|---|
| 2026-12-03T17:01:36Z | stacja CAD | `blad_wysylki` | 10.10.11.11: <urlopen error [Errno 111] Connection refused> |  |
| 2026-12-03T17:01:36Z | cnc-1 | `start` | start obrabiarki |  |
| 2026-12-03T17:01:36Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.11.12:53713 as cnc-2 (p2, c1, k30, u'cnc-2'). |  |
| 2026-12-03T17:01:36Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.11.11:46901 as cnc-1 (p2, c1, k30, u'cnc-1'). |  |
| 2026-12-03T17:01:36Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.12.21:40039 as plc-odpylanie (p2, c1, k30, u'plc-odpylanie'). |  |
| 2026-12-03T17:02:06Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-12-03T17:02:36Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-12-03T17:02:36Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-12-03T17:02:40Z | fw-ot | `arp_tablica` | przed atakiem: tablica ARP spójna (2 wpisów) |  |
| 2026-12-03T17:02:40Z | cnc-1 | `arp_tablica` | przed atakiem: tablica ARP spójna (1 wpisów) |  |
| 2026-12-03T17:02:40Z | zapora fw-ot | `licznik_drop` | przed atakiem: reguła drop 0 pakietów |  |
| 2026-12-03T17:02:56Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA 7633861ec8c2…) |  |
| 2026-12-03T17:03:06Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-12-03T17:03:06Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.12:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:03:36Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-12-03T17:03:36Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-12-03T17:03:36Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.11:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:03:56Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA 7633861ec8c2…) |  |
| 2026-12-03T17:04:06Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-12-03T17:04:06Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.12:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:04:20Z | atakujący (konsola) | `atak` | [atak] start: podmien_gcode.py --ofiara-a 10.10.11.254 --ofiara-b 10.10.11.11 F3000 -> F9000 |  |
| 2026-12-03T17:04:21Z | atakujący (konsola) | `atak` | [podmiana] AiTM na eth0: 10.10.11.254 <-> 10.10.11.11, podmiana F3000 -> F9000 na :8443 (proxy :8081) |  |
| 2026-12-03T17:04:22Z | pcap Z1 | `arp_konflikt` | 66:e1:74:f0:9f:bc ogłasza 10.10.11.254 (do 10.10.11.11); ten adres ogłasza też 46:cb:e1:ff:50:88; ten MAC ogłasza 3 adresy: 10.10.11.11, 10.10.11.254, 10.10.11.66 | W1 |
| 2026-12-03T17:04:22Z | pcap Z1 | `arp_konflikt` | 66:e1:74:f0:9f:bc ogłasza 10.10.11.11 (do 10.10.11.254); ten adres ogłasza też c2:7d:e5:6e:cb:ab; ten MAC ogłasza 3 adresy: 10.10.11.11, 10.10.11.254, 10.10.11.66 | W1 |
| 2026-12-03T17:04:26Z | pcap Z1 | `arp_konflikt` | 66:e1:74:f0:9f:bc ogłasza 10.10.11.66 (do 10.10.11.11); ten MAC ogłasza 3 adresy: 10.10.11.11, 10.10.11.254, 10.10.11.66 | W1 |
| 2026-12-03T17:04:36Z | atakujący (konsola) | `atak` | [podmiana] przechwycono połączenie od 10.10.30.41:39792 do 10.10.11.11:8443 |  |
| 2026-12-03T17:04:36Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.11:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:04:40Z | fw-ot | `arp_tablica` | w trakcie ataku: zmiana MAC 10.10.11.11: c2:7d:e5:6e:cb:ab → 66:e1:74:f0:9f:bc; jeden MAC dla kilku IP 66:e1:74:f0:9f:bc = 10.10.11.11, 10.10.11.66 | W1 |
| 2026-12-03T17:04:40Z | cnc-1 | `arp_tablica` | w trakcie ataku: zmiana MAC 10.10.11.254: 46:cb:e1:ff:50:88 → 66:e1:74:f0:9f:bc; jeden MAC dla kilku IP 66:e1:74:f0:9f:bc = 10.10.11.254, 10.10.11.66 | W1 |
| 2026-12-03T17:04:41Z | stacja CAD | `blad_wysylki` | 10.10.11.11: <urlopen error _ssl.c:1018: The handshake operation timed out> |  |
| 2026-12-03T17:04:41Z | cnc-1 | `blad_polaczenia` | zerwane połączenie od 10.10.11.66: SSLEOFError(8, '[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1035)') | W2 |
| 2026-12-03T17:04:41Z | cnc-1 | `program_odrzucony` | odrzucono blat-stolu.nc od 10.10.11.66 (powód brak_podpisu, SHA cc20b398df90…) | W2,W5 |
| 2026-12-03T17:04:41Z | zapora fw-ot | `licznik_drop` | w trakcie ataku: reguła drop 0 pakietów (+0 od poprzedniej migawki) |  |
| 2026-12-03T17:04:41Z | atakujący (konsola) | `atak` | [wstrzykniecie] POST https://10.10.11.11:8443/program (F9000, bez podpisu) -> HTTP 403 |  |
| 2026-12-03T17:04:41Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.11.66 → 10.10.11.11:8443 (MAC 66:e1:74:f0:9f:bc) | W2 |
| 2026-12-03T17:04:41Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.11.66 → 10.10.11.11:8443 (MAC 66:e1:74:f0:9f:bc) | W2 |
| 2026-12-03T17:04:46Z | cnc-1 | `program_odrzucony` | odrzucono blat-stolu.nc od 10.10.11.66 (powód zly_podpis, SHA cc20b398df90…) | W2,W5 |
| 2026-12-03T17:04:46Z | atakujący (konsola) | `atak` | [wstrzykniecie] POST https://10.10.11.11:8443/program (F9000, z fałszywym podpisem) -> HTTP 403 |  |
| 2026-12-03T17:04:46Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.11.66 → 10.10.11.11:8443 (MAC 66:e1:74:f0:9f:bc) | W2 |
| 2026-12-03T17:05:11Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-12-03T17:05:11Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.12:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:05:41Z | atakujący (konsola) | `atak` | [podmiana] przechwycono połączenie od 10.10.30.41:42122 do 10.10.11.11:8443 |  |
| 2026-12-03T17:05:41Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.11:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:05:46Z | stacja CAD | `blad_wysylki` | 10.10.11.11: <urlopen error _ssl.c:1018: The handshake operation timed out> |  |
| 2026-12-03T17:05:46Z | cnc-1 | `blad_polaczenia` | zerwane połączenie od 10.10.11.66: SSLEOFError(8, '[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1035)') | W2 |
| 2026-12-03T17:05:46Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.11.66 → 10.10.11.11:8443 (MAC 66:e1:74:f0:9f:bc) | W2 |
| 2026-12-03T17:05:56Z | atakujący (konsola) | `atak` | [podmiana] koniec: podmieniono 0 żądań |  |
| 2026-12-03T17:05:56Z | atakujący (konsola) | `atak` | [atak] koniec |  |
| 2026-12-03T17:06:01Z | fw-ot | `arp_tablica` | po ataku: tablica ARP spójna (3 wpisów) |  |
| 2026-12-03T17:06:01Z | cnc-1 | `arp_tablica` | po ataku: tablica ARP spójna (2 wpisów) |  |
| 2026-12-03T17:06:01Z | zapora fw-ot | `licznik_drop` | po ataku: reguła drop 0 pakietów (+0 od poprzedniej migawki) |  |
| 2026-12-03T17:06:16Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-12-03T17:06:16Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.12:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:06:46Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-12-03T17:06:46Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-12-03T17:06:46Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.11:8443 (MAC 46:cb:e1:ff:50:88) |  |
| 2026-12-03T17:07:06Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA 7633861ec8c2…) |  |
| 2026-12-03T17:07:16Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-12-03T17:07:16Z | pcap Z1 | `tls_client_hello` | TLS ClientHello 10.10.30.41 → 10.10.11.12:8443 (MAC 46:cb:e1:ff:50:88) |  |
