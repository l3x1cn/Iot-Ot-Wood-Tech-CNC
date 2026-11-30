# T17 · Oś czasu incydentu: podmiana G-code w locie z wnętrza strefy Z1 (lab v1)

Plik wygenerowany przez `scripts/os_czasu_incydentu.py` z surowych śladów `t17-*` (`make t17`). Czas UTC.

- Okno ataku (konsola atakującego): 2026-11-30T17:14:21Z → 2026-11-30T17:15:56Z
- MAC atakującego (`atakujacy-z1` 10.10.11.66): c2:63:3d:3e:08:5b
- Telemetria: 609 próbek, w tym 38 z etykietą `atak`; maks. prąd wrzeciona 28.26 A

## Wskaźniki incydentu

| Kod | Wskaźnik | Zdarzeń | Pierwsze | s od startu ataku | Źródła |
|---|---|---|---|---|---|
| W1 | zatrucie ARP w strefie Z1 | 5 | 2026-11-30T17:14:22Z | 1 | cnc-1, fw-ot, pcap Z1 |
| W2 | program od nadawcy spoza conduitu K1 | 4 | 2026-11-30T17:14:37Z | 16 | cnc-1, pcap Z1 |
| W3 | rozjazd SHA-256 programu (CAD ≠ obrabiarka) | 4 | 2026-11-30T17:14:37Z | 16 | cnc-1, stacja CAD |
| W4 | przeciążenie wrzeciona (prąd > 20 A) | 4 | 2026-11-30T17:14:50Z | 29 | broker A14 (telemetria), cnc-1 |

## Oś czasu

| Czas (UTC) | Źródło | Zdarzenie | Opis | Wskaźnik |
|---|---|---|---|---|
| 2026-11-30T17:12:37Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:12:37Z | cnc-1 | `start` | start obrabiarki |  |
| 2026-11-30T17:12:37Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-11-30T17:12:37Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.12.21:49425 as plc-odpylanie (p2, c1, k30, u'plc-odpylanie'). |  |
| 2026-11-30T17:12:37Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.11.11:35863 as cnc-1 (p2, c1, k30, u'cnc-1'). |  |
| 2026-11-30T17:12:37Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.11.12:48201 as cnc-2 (p2, c1, k30, u'cnc-2'). |  |
| 2026-11-30T17:12:38Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.30.14:55002 as auto-3475119F-1827-C7BD-1460-B73032898932 (p2, c1, k60, u'bramka'). |  |
| 2026-11-30T17:12:38Z | broker A14 (log) | `polaczenie_mqtt` | New client connected from 10.10.35.15:54748 as bramka-a15 (p2, c1, k60, u'bramka'). |  |
| 2026-11-30T17:12:41Z | fw-ot | `arp_tablica` | przed atakiem: tablica ARP spójna (2 wpisów) |  |
| 2026-11-30T17:12:41Z | cnc-1 | `arp_tablica` | przed atakiem: tablica ARP spójna (1 wpisów) |  |
| 2026-11-30T17:12:41Z | zapora fw-ot | `licznik_drop` | przed atakiem: reguła drop 0 pakietów |  |
| 2026-11-30T17:12:57Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:13:07Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-11-30T17:13:07Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.12 (MAC c6:e6:90:e3:1a:08, 222 B) |  |
| 2026-11-30T17:13:37Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:13:37Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-11-30T17:13:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.11 (MAC c6:e6:90:e3:1a:08, 189 B) |  |
| 2026-11-30T17:13:57Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:14:07Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-11-30T17:14:07Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.12 (MAC c6:e6:90:e3:1a:08, 222 B) |  |
| 2026-11-30T17:14:21Z | atakujący (konsola) | `atak` | [atak] start: podmien_gcode.py --ofiara-a 10.10.11.254 --ofiara-b 10.10.11.11 F3000 -> F9000 |  |
| 2026-11-30T17:14:21Z | atakujący (konsola) | `atak` | [podmiana] AiTM na eth0: 10.10.11.254 <-> 10.10.11.11, podmiana F3000 -> F9000 na :8080 (proxy :8081) |  |
| 2026-11-30T17:14:22Z | pcap Z1 | `arp_konflikt` | c2:63:3d:3e:08:5b ogłasza 10.10.11.11 (do 10.10.11.254); ten adres ogłasza też 16:82:17:48:8b:c3; ten MAC ogłasza 3 adresy: 10.10.11.11, 10.10.11.254, 10.10.11.66 | W1 |
| 2026-11-30T17:14:22Z | pcap Z1 | `arp_konflikt` | c2:63:3d:3e:08:5b ogłasza 10.10.11.254 (do 10.10.11.11); ten adres ogłasza też c6:e6:90:e3:1a:08; ten MAC ogłasza 3 adresy: 10.10.11.11, 10.10.11.254, 10.10.11.66 | W1 |
| 2026-11-30T17:14:26Z | pcap Z1 | `arp_konflikt` | c2:63:3d:3e:08:5b ogłasza 10.10.11.66 (do 10.10.11.11); ten MAC ogłasza 3 adresy: 10.10.11.11, 10.10.11.254, 10.10.11.66 | W1 |
| 2026-11-30T17:14:37Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…), obrabiarka potwierdziła INNY SHA cc20b398df90… | W3 |
| 2026-11-30T17:14:37Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.11.66 (SHA cc20b398df90…, ruchów 13) | W2,W3 |
| 2026-11-30T17:14:37Z | atakujący (konsola) | `atak` | [podmiana] 10.10.11.254 -> 10.10.11.11: F3000 -> F9000 (żądanie nr 1) |  |
| 2026-11-30T17:14:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.11 (MAC c6:e6:90:e3:1a:08, 189 B) |  |
| 2026-11-30T17:14:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.11.66 → 10.10.11.11 (MAC c2:63:3d:3e:08:5b, 189 B) | W2 |
| 2026-11-30T17:14:41Z | fw-ot | `arp_tablica` | w trakcie ataku: zmiana MAC 10.10.11.11: 16:82:17:48:8b:c3 → c2:63:3d:3e:08:5b; jeden MAC dla kilku IP c2:63:3d:3e:08:5b = 10.10.11.11, 10.10.11.66 | W1 |
| 2026-11-30T17:14:41Z | cnc-1 | `arp_tablica` | w trakcie ataku: zmiana MAC 10.10.11.254: c6:e6:90:e3:1a:08 → c2:63:3d:3e:08:5b; jeden MAC dla kilku IP c2:63:3d:3e:08:5b = 10.10.11.254, 10.10.11.66 | W1 |
| 2026-11-30T17:14:41Z | zapora fw-ot | `licznik_drop` | w trakcie ataku: reguła drop 0 pakietów (+0 od poprzedniej migawki) |  |
| 2026-11-30T17:14:50Z | cnc-1 | `przeciazenie_wrzeciona` | przeciążenie wrzeciona: 27.345 A (program blat-stolu.nc) | W4 |
| 2026-11-30T17:14:50Z | broker A14 (telemetria) | `prad_ponad_prog` | cnc-1: prąd 27.345 A > 20 A przy posuwie 9000.0 mm/min | W4 |
| 2026-11-30T17:14:56Z | broker A14 (telemetria) | `prad_ponizej_progu` | cnc-1: prąd 2.932 A |  |
| 2026-11-30T17:14:57Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA cc20b398df90…) |  |
| 2026-11-30T17:15:07Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-11-30T17:15:07Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.12 (MAC c6:e6:90:e3:1a:08, 222 B) |  |
| 2026-11-30T17:15:37Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…), obrabiarka potwierdziła INNY SHA cc20b398df90… | W3 |
| 2026-11-30T17:15:37Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.11.66 (SHA cc20b398df90…, ruchów 13) | W2,W3 |
| 2026-11-30T17:15:37Z | atakujący (konsola) | `atak` | [podmiana] 10.10.11.254 -> 10.10.11.11: F3000 -> F9000 (żądanie nr 2) |  |
| 2026-11-30T17:15:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.11 (MAC c6:e6:90:e3:1a:08, 189 B) |  |
| 2026-11-30T17:15:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.11.66 → 10.10.11.11 (MAC c2:63:3d:3e:08:5b, 189 B) | W2 |
| 2026-11-30T17:15:50Z | cnc-1 | `przeciazenie_wrzeciona` | przeciążenie wrzeciona: 27.158 A (program blat-stolu.nc) | W4 |
| 2026-11-30T17:15:50Z | broker A14 (telemetria) | `prad_ponad_prog` | cnc-1: prąd 27.158 A > 20 A przy posuwie 9000.0 mm/min | W4 |
| 2026-11-30T17:15:56Z | broker A14 (telemetria) | `prad_ponizej_progu` | cnc-1: prąd 2.778 A |  |
| 2026-11-30T17:15:56Z | atakujący (konsola) | `atak` | [podmiana] koniec: podmieniono 2 żądań |  |
| 2026-11-30T17:15:56Z | atakujący (konsola) | `atak` | [atak] koniec |  |
| 2026-11-30T17:15:57Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA cc20b398df90…) |  |
| 2026-11-30T17:16:01Z | fw-ot | `arp_tablica` | po ataku: tablica ARP spójna (3 wpisów) |  |
| 2026-11-30T17:16:01Z | cnc-1 | `arp_tablica` | po ataku: tablica ARP spójna (2 wpisów) |  |
| 2026-11-30T17:16:01Z | zapora fw-ot | `licznik_drop` | po ataku: reguła drop 0 pakietów (+0 od poprzedniej migawki) |  |
| 2026-11-30T17:16:07Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-11-30T17:16:07Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.12 (MAC c6:e6:90:e3:1a:08, 222 B) |  |
| 2026-11-30T17:16:37Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:16:37Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-11-30T17:16:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.11 (MAC c6:e6:90:e3:1a:08, 189 B) |  |
| 2026-11-30T17:16:57Z | cnc-1 | `program_zakonczony` | koniec programu blat-stolu.nc (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:17:07Z | stacja CAD | `program_wyslany` | wysłano front-szafki.nc na 10.10.11.12 (SHA 04761c0e927c…) |  |
| 2026-11-30T17:17:07Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.12 (MAC c6:e6:90:e3:1a:08, 222 B) |  |
| 2026-11-30T17:17:37Z | stacja CAD | `program_wyslany` | wysłano blat-stolu.nc na 10.10.11.11 (SHA 7633861ec8c2…) |  |
| 2026-11-30T17:17:37Z | cnc-1 | `program_wczytany` | wczytano blat-stolu.nc od 10.10.30.41 (SHA 7633861ec8c2…, ruchów 13) |  |
| 2026-11-30T17:17:37Z | pcap Z1 | `http_post_program` | POST /program 10.10.30.41 → 10.10.11.11 (MAC c6:e6:90:e3:1a:08, 189 B) |  |
| 2026-11-30T17:17:43Z | broker A14 (log) | `polaczenie_mqtt` | Client auto-3475119F-1827-C7BD-1460-B73032898932 disconnected. |  |
