# Model zagrożeń: STRIDE i MITRE ATT&CK for ICS

Etap 4, zadanie T15. Macierz zagrożeń obejmuje każdy przepływ z [DFD](architektura/przeplywy-danych.md) (T04), aktywa o krytyczności „Krytyczna” z [inwentaryzacji](architektura/inwentaryzacja-aktywow.md) (T03), magazyny danych D1 i D2, encje zewnętrzne oraz nowe aktywa `v1` z [modelu stref](architektura/strefy-i-conduity.md) (T05). Każde zagrożenie ma kategorię STRIDE, techniki z macierzy [MITRE ATT&CK for ICS](https://attack.mitre.org/matrices/ics/), ryzyko w `v0` i w `v1` oraz kontrole wdrożone w labie `v1` (T09–T13). To, co zostaje po `v1`, prowadzi do kolejnych zadań (kolumna „Dalej”).

## Metoda

**STRIDE dla elementów DFD.** Kategorie przypisujemy według typu elementu, tak jak w STRIDE-per-element:

| Typ elementu | Identyfikatory | Kategorie STRIDE |
|---|---|---|
| przepływ danych | F01–F13 | T, I, D |
| proces (aktywo) | `Axx` | S, T, R, I, D, E |
| magazyn danych | D1, D2 | T, R, I, D |
| encja zewnętrzna | E1, E2 | S, R |

S: podszywanie się (Spoofing), T: modyfikacja (Tampering), R: wyparcie się (Repudiation), I: ujawnienie informacji (Information disclosure), D: odmowa usługi (Denial of service), E: podniesienie uprawnień (Elevation of privilege). Fałszywa komenda to u nas S na procesie, który ją przyjmuje, albo T na przepływie, którym idzie, bo przepływ sam w sobie nie ma tożsamości.

**Ryzyko.** Trzy poziomy wynikają z krytyczności aktywa (T03) i z tego, kto może przeprowadzić atak. Profile atakujących są w [SL-T](architektura/sl-t.md) (T06).

| Ryzyko | Kiedy |
|---|---|
| wysokie | skutek krytyczny albo wysoki, a atak udaje się z przejętego biura, z Wi-Fi albo z internetu |
| średnie | skutek krytyczny albo wysoki, ale atak wymaga wcześniejszego przejęcia urządzenia w strefie OT; albo skutek średni osiągalny z zewnątrz |
| niskie | atakujący nie ma drogi do celu albo skutek jest niski |

„—” w kolumnie „Ryzyko v0” oznacza aktywo, którego w `v0` nie było. Zagrożenie z ryzykiem w `v1` innym niż niskie ma w kolumnie „Dalej” zadanie, kontrolę planowaną, która się nim zajmie, albo rekomendację produkcyjną (KP06), której w labie świadomie nie wdrażamy.

## Techniki ATT&CK for ICS

Techniki z macierzy, które występują w macierzy zagrożeń niżej. Taktyka to ta, w której technika ma u nas znaczenie (część technik należy w ATT&CK do kilku taktyk).

| ID | Technika | Taktyka | Przykład u nas |
|---|---|---|---|
| T0801 | Monitor Process State | Collection | odczyt telemetrii obrabiarek i stanu odpylania z jawnego MQTT |
| T0803 | Block Command Message | Inhibit Response Function | komenda STOP nie dociera do obrabiarki |
| T0804 | Block Reporting Message | Inhibit Response Function | telemetria nie dociera do brokera |
| T0811 | Data from Information Repositories | Collection | pobranie projektów CAD z serwera A04 |
| T0813 | Denial of Control | Impact | operator nie może zatrzymać maszyny ani wentylatora |
| T0814 | Denial of Service | Inhibit Response Function | zalanie API obrabiarki albo PLC połączeniami |
| T0815 | Denial of View | Impact | brak telemetrii w chmurze |
| T0817 | Drive-by Compromise | Initial Access | przejęcie komputera biurowego przez stronę WWW |
| T0828 | Loss of Productivity and Revenue | Impact | przestój produkcji, błędne zlecenia |
| T0830 | Adversary-in-the-Middle | Collection | ARP spoofing między stacją CAD a obrabiarką, podmiana w locie |
| T0831 | Manipulation of Control | Impact | obrabiarka wykonuje zmieniony program, wentylator się wyłącza |
| T0832 | Manipulation of View | Impact | fałszywa telemetria albo stan odpylania w podglądzie |
| T0836 | Modify Parameter | Impair Process Control | zmiana cewek i rejestrów PLC odpylania |
| T0842 | Network Sniffing | Discovery | podsłuch MQTT, HTTP i Modbus w sieci zakładu |
| T0843 | Program Download | Lateral Movement | `POST /program` z G-code na obrabiarkę |
| T0846 | Remote System Discovery | Discovery | skan płaskiej sieci `v0` z biura |
| T0848 | Rogue Master | Initial Access | dowolny klient Modbus udaje panel HMI |
| T0855 | Unauthorized Command Message | Impair Process Control | START/STOP przez MQTT, zapis cewki wentylatora |
| T0856 | Spoof Reporting Message | Impair Process Control | fałszywy stan odpylania albo pomiar prądu |
| T0859 | Valid Accounts | Lateral Movement | użycie skradzionego hasła urządzenia do brokera |
| T0860 | Wireless Compromise | Initial Access | obcy telefon w Wi-Fi hali ze wspólnym hasłem |
| T0865 | Spearphishing Attachment | Initial Access | złośliwy załącznik w poczcie biura |
| T0866 | Exploitation of Remote Services | Lateral Movement | przejęta obrabiarka atakuje drugą w tej samej strefie |
| T0867 | Lateral Tool Transfer | Lateral Movement | podrzucony plik w planie zleceń trafia na stację CAD |
| T0873 | Project File Infection | Persistence | zmieniony plik `.nc` na serwerze projektów |
| T0879 | Damage to Property | Impact | przeciążone wrzeciono, wadliwe wyroby |
| T0880 | Loss of Safety | Impact | wyłączone odpylanie, pył powyżej progu alarmu |
| T0882 | Theft of Operational Information | Impact | kradzież G-code i projektów, odczyt danych w chmurze |
| T0883 | Internet Accessible Device | Initial Access | broker A09 dostępny z internetu bez konta |
| T0886 | Remote Services | Lateral Movement | z przejętego hosta do usług w innych strefach |

## Kontrole wdrożone w `v1`

Każda kontrola jest w repozytorium i ma test na działającym labie `v1` albo dowód w `evidence/`.

| ID | Kontrola | Zadanie | Plik | Dowód |
|---|---|---|---|---|
| KO01 | strefy i dwie zapory z polityką drop: biuro nie ma kanału do OT, z internetu nie otwiera się żadne połączenie | T09 | `lab/v1/fw-ot/nftables.nft`, `lab/v1/fw-it/nftables.nft` | `test_v1_segmentacja.py::test_zapory_maja_polityke_drop`, `test_v1_segmentacja.py::test_segmentacja_broker_w_chmurze_niedostepny_z_biura` |
| KO02 | kanał C01: programy na port 8443 obrabiarek wysyła tylko stacja CAD/CAM | T09 | `lab/v1/fw-ot/nftables.nft` | `test_v1_segmentacja.py::test_cad_wysyla_gcode_na_obrabiarki`, `test_v1_segmentacja.py::test_segmentacja_api_cnc_niedostepne_z_biura` |
| KO03 | PLC odpylania sam w strefie Z2, Modbus 502 tylko kanałem C05 z panelu HMI A10 w Z3 | T09, T35 | `lab/v1/fw-ot/nftables.nft`, `lab/v1/compose.yaml` | `test_v1_segmentacja.py::test_segmentacja_modbus_plc_niedostepny_z_biura`, `test_v1_hmi.py::test_hmi_zapisuje_cewke_plc`, `test_v1_hmi.py::test_modbus_z_innej_strefy_timeout` |
| KO04 | serwer projektów osiągalny tylko w strefie Z4 | T09 | `lab/v1/fw-ot/nftables.nft` | `test_v1_segmentacja.py::test_segmentacja_serwer_projektow_niedostepny_z_biura` |
| KO05 | MQTT tylko po TLS na 8883 we wszystkich trzech brokerach (A14, A18, A09), certyfikaty z własnego CA | T10, T31 | `lab/v1/mosquitto/mosquitto.conf`, `lab/v1/mosquitto/idmz.conf`, `lab/v1/mosquitto/chmura.conf` | `test_v1_tls.py::test_broker_lokalny_przyjmuje_tls_z_certyfikatem`, `test_v1_tls.py::test_broker_lokalny_odrzuca_jawne_mqtt` |
| KO06 | konta urządzeń we wszystkich trzech brokerach (A14, A18, A09), bez klientów anonimowych; od T25 kontem jest CN certyfikatu klienta (KO13) | T11, T31 | `lab/v1/mosquitto/mosquitto.conf`, `lab/v1/mosquitto/idmz.conf`, `lab/v1/mosquitto/chmura.conf` | `test_v1_mtls.py::test_broker_wymaga_certyfikatu_klienta_z_ca_labu` |
| KO07 | ACL tematów: urządzenie pisze i czyta tylko swoje tematy, most A14 tylko wypycha telemetrię i stan, bramka w IDMZ tylko czyta, tematy komend publikuje tylko konto panelu HMI A10 (kanał C06 z Z3) | T11, T31, T35 | `lab/v1/mosquitto/acl`, `lab/v1/mosquitto/idmz-acl` | `test_v1_acl.py::test_publikacja_tylko_wlasnych_tematow`, `test_v1_acl.py::test_odczyt_tylko_wlasnych_tematow`, `test_v1_hmi.py::test_hmi_zatrzymuje_i_uruchamia_cnc_1`, `test_v1_hmi.py::test_komenda_z_konta_obrabiarki_odrzucona` |
| KO08 | bramka Node-RED w IDMZ jedynym wyjściem do chmury: wybiera pola, nie subskrybuje chmury, a w chmurze klient tylko czyta | T12 | `lab/v1/bramka/flows.json`, `lab/v1/mosquitto/chmura-acl` | `test_v1_bramka.py::test_bramka_wybiera_pola`, `test_v1_bramka.py::test_surowe_tematy_nie_wychodza_do_chmury`, `test_v1_segmentacja.py::test_telemetria_nie_idzie_do_chmury` |
| KO09 | lokalny broker A14 w strefie Z4: maszyny pracują i raportują bez chmury, a z biura broker jest nieosiągalny | T09, T10 | `lab/v1/compose.yaml` | `test_v1_segmentacja.py::test_telemetria_na_lokalnym_brokerze`, `test_v1_segmentacja.py::test_segmentacja_lokalny_broker_niedostepny_z_biura` |
| KO10 | liczniki odrzuconych pakietów na zaporach (`counter`) i logi połączeń brokerów z nazwą konta; zapis odrzuceń do logu nie jest wdrożony (reguła `log` w przestrzeni nazw kontenera bez `nf_log_all_netns` nic nie zapisuje), w labie są tylko liczniki | T09, T11 | `lab/v1/fw-ot/nftables.nft`, `lab/v1/mosquitto/mosquitto.conf` | `evidence/etap-3/zapory-v1.txt`, `evidence/etap-3/logi-labu-v1.txt` |
| KO11 | G-code podpisany przy wydaniu (Ed25519 nad nazwą i treścią): obrabiarka wczytuje tylko program z poprawnym podpisem, a F04 i C01 idą po HTTPS z certyfikatami z CA labu | T30 | `lab/obrazy/sim/wtsim/podpis.py`, `lab/obrazy/sim/wtsim/cnc.py`, `lab/v1/fw-ot/nftables.nft` | `test_v1_podpis.py::test_cnc_odrzuca_program_bez_podpisu`, `test_v1_podpis.py::test_cnc_odrzuca_zmieniony_program`, `test_v1_tampering.py::test_podmiana_z_wnetrza_z1_nie_przechodzi` |
| KO12 | kanał C07 jako push: lokalny broker A14 wypycha dane mostem do brokera A18 w IDMZ, a fw-ot nie przepuszcza żadnego połączenia otwieranego z IDMZ do OT; most pomija ACL (wynika to ze źródeł mosquitto 2.0.22), więc wszystko, co przychodzi z A18 do A14, jest mapowane pod prefiks `kwarantanna/` i nie pasuje do żadnej subskrypcji komend; sprawdza to test w CI | T31 | `lab/v1/fw-ot/nftables.nft`, `lab/v1/mosquitto/mosquitto.conf`, `lab/v1/mosquitto/most-a14.conf` | `test_v1_segmentacja.py::test_idmz_nie_otwiera_polaczen_do_ot`, `test_v1_segmentacja.py::test_a14_wypycha_dane_do_idmz`, `test_v1_acl.py::test_most_a14_poddaje_kwarantannie_wiadomosci_z_idmz` |
| KO13 | wzajemne uwierzytelnianie TLS (mTLS) wszystkich klientów MQTT zamiast haseł: brokery A14, A18 i A09 wpuszczają tylko klienta z certyfikatem z CA labu (`require_certificate`), a CN certyfikatu jest kontem w ACL (`use_identity_as_username`); most A14 → A18 i bramka też logują się certyfikatem | T25 | `lab/v1/certs/gen-certs.sh`, `lab/v1/mosquitto/mosquitto.conf`, `lab/v1/mosquitto/idmz.conf`, `lab/v1/mosquitto/chmura.conf`, `lab/v1/mosquitto/most-a14.conf` | `test_v1_mtls.py::test_broker_wymaga_certyfikatu_klienta_z_ca_labu`, `test_v1_acl.py::test_publikacja_tylko_wlasnych_tematow` |

## Kontrole planowane

Kontrole, których w `v1` jeszcze nie ma. Zajmują się zagrożeniami, które po `v1` mają ryzyko średnie albo wysokie. Kontrola z zadaniem w kolumnie „Zadanie” zostanie wdrożona w labie; KP06 jest tylko rekomendacją produkcyjną.

| ID | Kontrola | Zadanie |
|---|---|---|
| KP03 | zbieranie logów incydentu z obrabiarek, PLC, brokera i zapór oraz ich podgląd | T17, T27 |
| KP04 | lokalna detekcja anomalii prądu wrzeciona na ESP32 z alarmem bez chmury | T19, T20, T21 |
| KP05 | sprawdzenie, czy fałszywa komenda wyłączenia odpylania przechodzi w `v1` | T26 |
| KP06 | filtrowanie ruchu wewnątrz strefy Z1 (izolacja portów: protected ports albo private VLAN, albo osobne sieci i reguły dla każdej obrabiarki), żeby przejęta obrabiarka nie docierała do usług drugiej | tylko jako rekomendacja produkcyjna (decyzja zespołu w T36, nie wdrażamy w labie) |

## Macierz zagrożeń

| ID | Element | STRIDE | Zagrożenie | ATT&CK for ICS | Ryzyko v0 | Kontrole v1 | Ryzyko v1 | Dalej |
|---|---|---|---|---|---|---|---|---|
| ZG01 | F01 | I | podsłuch telemetrii obrabiarek w sieci zakładu i w internecie | T0842, T0801 | średnie | KO05, KO01, KO08 | niskie | — |
| ZG02 | F01 | T | zmiana telemetrii w drodze: fałszywe dane w podglądzie i w zbiorze dla modelu AI | T0830, T0856, T0832 | wysokie | KO05, KO06, KO07 | niskie | — |
| ZG03 | F01 | D | zablokowanie raportów: zerwane połączenie albo zalany broker | T0804, T0815 | średnie | KO01, KO09 | niskie | — |
| ZG04 | F02 | T | wstrzyknięta albo zmieniona komenda START/STOP; niespodziewany START zagraża operatorowi | T0830, T0855, T0831 | wysokie | KO05, KO07, KO08 | niskie | — |
| ZG05 | F02 | D | zablokowana komenda STOP, operator nie zatrzyma maszyny zdalnie | T0803, T0813 | średnie | KO07, KO09 | niskie | — |
| ZG06 | F03 | T | fałszywy stan odpylania ukrywa wzrost stężenia pyłu | T0830, T0856, T0832 | wysokie | KO05, KO06, KO07 | niskie | — |
| ZG07 | F03 | I | podsłuch stanu odpylania | T0842, T0801 | niskie | KO05 | niskie | — |
| ZG08 | F04 | T | podmiana programu przy pobieraniu z serwera projektów (w `v0` jawny HTTP 80) | T0830, T0831 | wysokie | KO01, KO04, KO11 | niskie | — |
| ZG09 | F04 | I | podsłuch G-code i projektów pobieranych z serwera | T0842, T0882 | wysokie | KO01, KO04, KO11 | niskie | — |
| ZG10 | F05 | T | podmiana G-code w locie w kanale C01: wadliwe wyroby, przeciążone wrzeciono; w `v1` obrabiarka odrzuca program bez poprawnego podpisu wydania, a C01 idzie po HTTPS | T0830, T0843, T0831, T0879 | wysokie | KO02, KO11, KO01 | niskie | KP04 |
| ZG11 | F05 | I | podsłuch G-code w kanale C01 | T0842, T0882 | wysokie | KO02, KO01, KO11 | niskie | — |
| ZG12 | F05 | D | blokada wysyłki programów, przestój obrabiarek | T0814, T0828 | średnie | KO01, KO02 | niskie | — |
| ZG13 | F06 | I | odczyt danych zakładu w brokerze w chmurze przez dowolnego klienta | T0883, T0882 | średnie | KO06, KO08 | niskie | — |
| ZG14 | F07 | T | komenda z internetu przez broker w chmurze trafia na obrabiarkę | T0883, T0855, T0831 | wysokie | KO01, KO08 | niskie | — |
| ZG15 | F08 | T | fałszywe pomiary prądu ukrywają przeciążenie wrzeciona | T0856, T0832 | średnie | KO05, KO06, KO13 | średnie | T21, KP04 |
| ZG16 | F09 | T | zapis cewki wyłącza wentylator albo zamyka przepustnicę: pył powyżej progu alarmu | T0855, T0836, T0831, T0880 | wysokie | KO03 | średnie | T26, KP05 |
| ZG17 | F09 | D | zalanie PLC połączeniami Modbus, panel traci sterowanie odpylaniem | T0814, T0813 | wysokie | KO03 | niskie | — |
| ZG18 | F10 | T | złośliwy załącznik albo strona przejmuje komputer biurowy | T0865, T0817 | wysokie | KO01 | średnie | poza zakresem OT: biuro ma SL-T 1 (T06), OT chroni granica (T05) |
| ZG19 | F11 | T | zmieniony harmonogram produkcji z przejętego biura | T0828 | niskie | KO01 | niskie | — |
| ZG20 | F12 | T | plan zleceń przenosi plik na stację CAD przez granicę IT i OT | T0867, T0828 | średnie | KO01 | niskie | — |
| ZG21 | F13 | I | podsłuch projektów zapisywanych na serwerze | T0842, T0882 | średnie | KO04 | niskie | — |
| ZG22 | A01, A02 | S | dowolny host podszywa się pod stację CAD i wgrywa program; w `v1` przechodzi tylko legalny, podpisany program (ryzyko szczątkowe: powtórzenie) | T0843, T0831 | wysokie | KO02, KO11 | niskie | — |
| ZG23 | A01, A02 | R | brak śladu, kto wgrał program i kto wydał komendę | — | średnie | KO10 | średnie | T17, KP03 |
| ZG24 | A01, A02 | D | zalanie API obrabiarki albo seria komend STOP | T0814, T0855, T0813 | wysokie | KO01, KO02, KO07 | niskie | — |
| ZG25 | A01, A02 | E | przejęta obrabiarka atakuje drugą w tej samej strefie, ruch wewnątrz Z1 nie jest filtrowany; wgranie programu blokuje KO11 | T0866, T0843 | wysokie | KO01, KO11 | średnie | KP06 (rekomendacja produkcyjna) |
| ZG26 | A03 | S | dowolny klient Modbus udaje panel HMI | T0848, T0855 | wysokie | KO03 | średnie | T26, KP05 |
| ZG27 | A03 | R | zapis cewki PLC nie zostawia śladu, kto go wykonał | — | średnie | KO10 | średnie | T17, KP03 |
| ZG28 | A08 | E | płaska sieć: każde urządzenie dociera do każdego, skan i ruch boczny z biura | T0846, T0886 | wysokie | KO01 | niskie | — |
| ZG29 | A08 | S | ARP spoofing z biura w tej samej sieci L2 co maszyny | T0830 | wysokie | KO01 | niskie | — |
| ZG30 | A09 | S | anonimowy klient brokera w chmurze publikuje w imieniu obrabiarki | T0883, T0856 | wysokie | KO05, KO06 | niskie | — |
| ZG31 | A09 | E | przejęty broker w chmurze steruje zakładem | T0883, T0855 | wysokie | KO08 | niskie | — |
| ZG32 | A09 | D | niedostępność brokera w chmurze | T0815 | średnie | KO09 | niskie | — |
| ZG33 | A14 | S | skradzione hasło urządzenia pozwala publikować w jego imieniu | T0859, T0856 | — | KO06, KO07, KO13 | niskie | — |
| ZG34 | A15 | E | przejęta bramka w IDMZ jako przyczółek do OT | T0886, T0866 | — | KO12, KO01 | niskie | — |
| ZG35 | A12 | S | obcy telefon w Wi-Fi hali ze wspólnym hasłem jest w sieci maszyn | T0860 | wysokie | KO01 | średnie | strefa Z7 poza symulacją, opis w T05 |
| ZG36 | D1 | T | zmieniony plik `.nc` na serwerze projektów trafia na maszyny; bez klucza wydania nie da się go podpisać | T0873, T0843 | wysokie | KO04, KO11 | niskie | — |
| ZG37 | D1 | I | kradzież projektów CAD (własność intelektualna) | T0811, T0882 | wysokie | KO04 | niskie | — |
| ZG38 | D2 | T | zmiana cewek i rejestrów PLC odpylania | T0836, T0855 | wysokie | KO03 | średnie | T26, KP05 |
| ZG39 | E1 | S | obcy klient udaje odbiorcę danych w chmurze i czyta albo publikuje | T0883, T0859 | wysokie | KO06, KO08 | niskie | — |
| ZG40 | E1 | R | wyparcie się komendy wysłanej z chmury | — | średnie | KO08 | niskie | — |
| ZG41 | A18 | E | przejęty broker MQTT w IDMZ jako przyczółek do OT | T0886 | — | KO12, KO07 | niskie | — |

## Podsumowanie

Liczba zagrożeń według ryzyka:

| Ryzyko | v0 | v1 |
|---|---|---|
| wysokie | 24 | 0 |
| średnie | 12 | 9 |
| niskie | 2 | 32 |
| — | 3 | 0 |

Według kategorii STRIDE:

| STRIDE | Zagrożenia |
|---|---|
| S | 7 |
| T | 13 |
| R | 3 |
| I | 7 |
| D | 6 |
| E | 5 |

Po `v1` nie zostaje żadne zagrożenie z ryzykiem wysokim. Segmentacja (KO01–KO04) zamyka drogę z biura, z Wi-Fi i z internetu, TLS, konta na certyfikatach klientów i ACL (KO05–KO07, KO13) zamykają MQTT, podpis wydania i HTTPS (KO11) zamykają podmianę G-code, a push C07 (KO12) odcina IDMZ od OT. Ryzyko średnie mają zagrożenia, które wymagają wcześniejszego przejęcia urządzenia w strefie OT.

## Ryzyko szczątkowe

1. **Powtórzenie legalnego programu (ZG22).** Podpis wiąże nazwę i treść programu, ale nie maszynę ani czas: urządzenie przejęte w Z1 może ponownie wysłać legalny, podpisany program. Skutek to wadliwy, ale niegroźny wyrób. Podmianę w locie z wnętrza Z1 zatrzymuje KO11, co pokazuje pozycja C eksperymentu [T16](eksperymenty/t16-podmiana-gcode.md).
2. **Ruch wewnątrz strefy nie jest filtrowany (ZG25).** Zapory dzielą strefy, ale nie urządzenia w jednej strefie.
   - *Ryzyko rezydualne v1:* brak filtracji wewnątrz Z1. Obrabiarki są we wspólnej sieci L2, a ruch między nimi nie przechodzi przez fw-ot, więc z przejętego urządzenia w Z1 działa zatrucie ARP ([T16](eksperymenty/t16-podmiana-gcode.md), pozycja C); podmianę treści programu zatrzymuje KO11.
   - *Rekomendacja produkcyjna:* izolacja portów (protected ports albo private VLAN) na switchu komórki; to treść kontroli KP06.
   - *W labie świadomie niewdrożone* (zakres dydaktyczny, decyzja zespołu w T36, PR #70): KP06 zostaje rekomendacją, nie zadaniem labu.
3. **Modbus nie ma uwierzytelnienia (ZG16, ZG26, ZG38).** PLC chroni tylko kanał C05 z jednym klientem: panelem HMI A10 w strefie Z3 (T35). Testy pokazują, że z Z1, Z4 i Z5 połączenie z 502 kończy się TIMEOUT na fw-ot, a z Z6 nie ma trasy (NIEOSIAGALNY na fw-it), ale kto przejmie panel, ten zapisze cewki bez żadnego uwierzytelnienia. Drugi scenariusz ataku ([T26](eksperymenty/t26-odpylanie.md), KP05) to potwierdza: w `v0` zapis cewki z biura wyłącza wentylator i pył przekracza próg alarmu, w `v1` z biura nie ma drogi do PLC, a z panelu HMI ten sam zapis przechodzi. W zakładzie potrzebna jest niezależna blokada bezpieczeństwa funkcjonalnego (SIS), której nie wyłączy komenda sieciowa.
4. **Klucz klienta na przejętym urządzeniu (ZG33).** Od T25 brokery wpuszczają tylko klienta z certyfikatem z CA labu (KO13), więc samo hasło nic nie daje. Kto przejmie urządzenie, ma jego klucz i publikuje w jego imieniu, ale tylko w granicach ACL (KO07). Odwoływania certyfikatów (CRL) w labie nie ma.
5. **Brak śladów do rozliczenia (ZG23, ZG27).** Zapory liczą odrzucone pakiety, a brokery logują połączenia, ale obrabiarka i PLC nie zapisują, kto wgrał program albo zmienił cewkę. Logi incydentu zbiera [T17](eksperymenty/t17-logi-incydentu.md): ślady podmiany G-code z obrabiarki, stacji CAD, brokera, zapory i ruchu strefy Z1 w jednej osi czasu; podgląd na bieżąco da T27.
