# Backlog

Źródłem prawdy są [Issues](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues) i [Milestones](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/milestones); ten plik to migawka na potrzeby przeglądu i sprawozdań. Jeden issue to jeden PR. Kolumna „Zależy od” to kolejność prac. Etapy nie mają terminów.

## Przygotowanie

Szkielet repozytorium, harness i lab v0 (sieć niebezpieczna).

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T01](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/3) Szkielet repozytorium i harness | Repozytorium ma opis projektu ze statusem etapów, kartę projektu, szablon sprawozdań i backlog w Issues, a każda zmiana przechodzi te same kontrole lokalnie i w CI. | — | zamknięte |
| [T02](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/4) Lab v0: sieć niebezpieczna | Stan as-is ze scenariusza odtworzony w Docker Compose i uruchamiany jednym poleceniem, z testami potwierdzającymi jego celowe słabości. | [T01](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/3) | zamknięte |

## Etapy 1–2 · Inwentaryzacja i architektura

Asset Inventory, DFD, model Purdue, Zones & Conduits, SL-T. Oddanie: tabela inwentaryzacji i schemat sieci.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T03](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/5) Asset Inventory | Pełna inwentaryzacja aktywów stanu as-is, z której wynikają strefy i poziomy Purdue. | [T02](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/4) | zamknięte |
| [T04](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/6) Data Flow Diagram | Przepływy danych v0 z protokołami i granicami zaufania jako podstawa STRIDE i reguł zapór. | [T03](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/5) | zamknięte |
| [T05](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/7) Model Purdue i Zones & Conduits | Docelowy podział sieci na strefy i kanały zgodnie z IEC 62443, z IDMZ na poziomie 3.5. | [T04](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/6) | zamknięte |
| [T06](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/8) SL-T | Uzasadniony docelowy poziom bezpieczeństwa dla każdej strefy. | [T05](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/7) | zamknięte |
| [T07](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/9) Sprawozdanie Etapów 1–2 | Sprawozdanie cząstkowe Etapów 1–2 dla prowadzącego. | [T03](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/5), [T04](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/6), [T05](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/7), [T06](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/8) | zamknięte |

## Etap 3 · Bezpieczeństwo komunikacji

MQTT z TLS, certyfikaty, ACL, segmentacja, Node-RED gateway. Oddanie: Wireshark przed i po, plik ACL.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T08](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/10) Analiza ruchu v0 | Dowód, że w v0 dane i komendy idą jawnym tekstem i dają się podsłuchać oraz wstrzyknąć. | [T02](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/4) | zamknięte |
| [T09](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/11) Lab v1: segmentacja i zapory | Sieci stref i dwie zapory nftables realizujące conduity z T05. | [T05](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/7) | zamknięte |
| [T10](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/12) PKI i TLS | Własne CA i certyfikaty; MQTT tylko po TLS. | [T09](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/11) | zamknięte |
| [T11](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/13) ACL MQTT | Każde urządzenie publikuje i czyta tylko swoje tematy. | [T10](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/12) | zamknięte |
| [T12](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/14) Node-RED gateway | Bramka w IDMZ: lokalny broker → filtrowanie i agregacja → chmura. | [T10](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/12) | zamknięte |
| [T13](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/15) Analiza ruchu v1 | Porównanie ruchu po zabezpieczeniu z T08. | [T10](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/12), [T11](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/13), [T12](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/14) | zamknięte |
| [T14](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/16) Sprawozdanie Etapu 3 | Sprawozdanie cząstkowe Etapu 3 dla prowadzącego. | [T08](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/10), [T09](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/11), [T10](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/12), [T11](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/13), [T12](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/14), [T13](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/15) | zamknięte |

## Etap 4 · Zagrożenia i incydent

STRIDE, MITRE ATT&CK for ICS, kontrolowany eksperyment. Oddanie: macierz zagrożeń i logi incydentu.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T15](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/17) STRIDE i MITRE ATT&CK for ICS | Macierz zagrożeń dla przepływów z DFD z mapowaniem na techniki ATT&CK for ICS i kontrolami w v1. | [T04](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/6) | zamknięte |
| [T16](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/18) Eksperyment: Tampering G-code | Kontrolowana modyfikacja G-code w locie w v0 i ten sam test w v1. | [T02](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/4), [T09](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/11) | zamknięte |
| [T17](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/19) Logi incydentu | Obserwowalne ślady incydentu jako baza pod AI. | [T16](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/18) | zamknięte |
| [T18](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/20) Sprawozdanie Etapu 4 | Sprawozdanie cząstkowe Etapu 4 dla prowadzącego. | [T15](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/17), [T16](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/18), [T17](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/19) | zamknięte |

## Korekta architektury i CI/CD

Poprawki błędnych założeń z przeglądu: izolacja labu, PKI, KP01, C07, testy i CI/CD.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T28](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/60) Izolacja labu od hosta i platforma labu | Lab nie ma dostępu do hosta ani do internetu, także po zmianie trasy w kontenerze z `NET_ADMIN`; gotowość labu wynika z healthchecków, a obrazy powstają jednym poleceniem z przypiętych źródeł. | — | zamknięte |
| [T29](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/61) PKI labu zgodne z RFC 5280 | Certyfikaty labu `v1` przechodzą ścisłą weryfikację Pythona 3.13 (RFC 5280), a klucz CA czyta tylko właściciel. | — | zamknięte |
| [T30](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/62) KP01: podpis programów G-code i HTTPS na F04 i C01 | Obrabiarka wykonuje tylko program podpisany przy wydaniu, a G-code jest szyfrowany w drodze serwer → CAD → CNC (kontrola integralności KP01 wdrożona jako KO11). | [T29](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/61) | zamknięte |
| [T31](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/63) C07 jako push: broker A18 w IDMZ, bramka bez roota | Żadne połączenie nie jest otwierane ze strefy IDMZ do OT: A14 wypycha dane do brokera A18 w IDMZ, skąd czyta je bramka; bramka działa bez roota. | [T29](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/61) | zamknięte |
| [T32](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/64) Architektura testów: spójność lab ↔ dokumentacja, testy bez fałszywych zaliczeń | Testy wiążą konfigurację labu z dokumentacją i nie przechodzą fałszywie. | — | zamknięte |
| [T33](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/65) CI/CD: bramki jakości, ruleset, obrazy w GHCR | Te same bramki jakości lokalnie i w CI, chroniony `main`, publikowane i podpisane obrazy. | [T28](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/60) | zamknięte |
| [T34](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/66) Dowody Etapu 4 po korekcie (KO11, KO12) | Świeże dowody T16 i T17 po korekcie architektury w `evidence/etap-4/po-korekcie/`: pozycja C eksperymentu nieudana, w logach obrabiarki `program_odrzucony`. | [T30](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/62), [T31](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/63), [T33](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/65) | do zrobienia |

## Etap 5 · Edge AI

Dane prądu wrzeciona, model TinyML w Edge Impulse, kwantyzacja, alarm lokalny na ESP32. Oddanie: metryki DR, FPR, opóźnienie.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T19](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/21) Dane prądu wrzeciona | Zbiory treningowy (tylko praca normalna) i testowy (normalna i anomalie) do Edge Impulse. | [T02](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/4) | zamknięte |
| [T20](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/22) Model TinyML w Edge Impulse | Model detekcji anomalii prądu w int8 z metrykami DR, FPR i opóźnienia detekcji. | [T19](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/21) | zamknięte |
| [T21](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/23) ESP32 w QEMU | Firmware z modelem na emulowanym ESP32 podnosi lokalny alarm bez chmury. | [T20](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/22) | do zrobienia |
| [T22](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/24) Sprawozdanie Etapu 5 | Sprawozdanie cząstkowe Etapu 5 według szablonu. | [T19](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/21), [T20](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/22), [T21](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/23) | do zrobienia |

## Obrona

Sprawozdanie końcowe, ograniczenia rozwiązania, demo.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T23](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/25) Sprawozdanie końcowe | Jedno sprawozdanie ze sprawozdań cząstkowych, opisujące stan końcowy projektu. | [T07](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/9), [T14](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/16), [T18](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/20), [T22](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/24) | do zrobienia |
| [T24](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/26) Scenariusz demo | Powtarzalny pokaz na obronie na wcześniej przetestowanych obrazach. | [T23](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/25), [T33](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/65) | do zrobienia |

## Rozszerzenia

Zadania rozszerzone podwyższające ocenę.

| Zadanie | Cel | Zależy od | Stan |
|---|---|---|---|
| [T25](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/27) mTLS | Klienci MQTT uwierzytelniają się certyfikatami zamiast haseł. | [T29](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/61) | do zrobienia |
| [T26](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/28) Drugi scenariusz ataku: wyłączenie odpylania | Eksperyment: czy fałszywa komenda wyłączenia odpylania przechodzi w `v0` i `v1` (KP05). | [T16](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/18), [T35](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/67) | do zrobienia |
| [T27](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/29) Dashboard bezpieczeństwa | Zdarzenia z brokerów, zapór, obrabiarek i detektora w jednym widoku. | [T17](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/19), [T21](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/23) | do zrobienia |
| [T35](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/67) Symulator panelu HMI A10 w strefie Z3 | Legalna ścieżka sterowania (N01, C05) istnieje w `v1` i ma testy pozytywne obok negatywnych. | [T31](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/63) | do zrobienia |
| [T36](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/68) Mikrosegmentacja strefy Z1 (KP06) | Przejęta obrabiarka nie dociera do usług drugiej obrabiarki w strefie Z1 (kontrola KP06). Zamknięte bez wdrożenia w labie: ryzyko rezydualne i rekomendacja produkcyjna w docs/bezpieczenstwo.md (PR #70). | [T30](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/62) | zamknięte |

