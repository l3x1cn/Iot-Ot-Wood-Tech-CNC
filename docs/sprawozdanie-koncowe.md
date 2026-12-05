# Sprawozdanie końcowe — Cyber-ochrona IoT/OT w zakładzie Wood-Tech CNC

Data: 2026-12-03

## Cel

Projekt miał pokazać, jak zabezpieczyć zakład meblarski Wood-Tech CNC (dwie obrabiarki CNC, PLC centralnego odpylania, stacja CAD/CAM, serwer projektów, broker MQTT w chmurze) bez wymiany maszyn. Pracowaliśmy metodą „najpierw atak, potem obrona”: odtworzyliśmy w Dockerze sieć w stanie as-is (lab `v0`), znaleźliśmy w niej podatności i zaatakowaliśmy ją, a potem zbudowaliśmy sieć zabezpieczoną (lab `v1`) i powtórzyliśmy na niej te same testy. Całość działa w symulacji na jednej maszynie wirtualnej, a testy na obu labach uruchamia CI.

To sprawozdanie składa sprawozdania cząstkowe z [docs/sprawozdania/](sprawozdania/README.md) i opisuje stan końcowy projektu. Sprawozdania Etapów 1–3 opisują stan sprzed korekty architektury (T28–T33), dlatego osobna sekcja pokazuje, co się po niej zmieniło.

## Streszczenia etapów

### Etapy 1–2: inwentaryzacja, przepływy, Purdue i strefy

Sprawozdanie: [etap-1-2.md](sprawozdania/etap-1-2.md).

- [Inwentaryzacja](architektura/inwentaryzacja-aktywow.md) opisuje 13 aktywów (A01–A13) z poziomem Purdue, właścicielem i krytycznością, a [DFD](architektura/przeplywy-danych.md) 13 przepływów (F01–F13) z inicjatorem, protokołem i granicami zaufania. Przepływy z labu potwierdza nagranie ruchu `v0`.
- [Model stref](architektura/strefy-i-conduity.md) dzieli zakład na strefy Z1–Z8 z IDMZ na poziomie 3.5 między dwiema zaporami (fw-it i fw-ot). Biuro i OT nie mają wspólnej zapory ani kanału, a każdy przepływ z DFD ma kanał w conduicie albo jest celowo zablokowany (np. sterowanie z chmury).
- [SL-T](architektura/sl-t.md) ustala docelowe poziomy bezpieczeństwa stref. Najsłabsze miejsca względem SL-T to integralność G-code (FR3 w Z1 i Z4) i brak uwierzytelnienia Modbus (FR1 w Z2).

### Etap 3: bezpieczeństwo komunikacji MQTT

Sprawozdanie: [etap-3.md](sprawozdania/etap-3.md).

- W `v0` z przejętego komputera biurowego podsłuchaliśmy całą telemetrię, wyłączyliśmy wentylator odpylania zapisem Modbus i zatrzymaliśmy obrabiarkę komendą MQTT.
- Lab `v1` realizuje model stref: każda strefa to osobna sieć, a ruch między strefami przechodzi tylko przez zapory nftables z polityką drop. MQTT działa tylko po TLS na 8883 z certyfikatami z własnego CA, z kontami urządzeń i ACL. Bramka Node-RED w IDMZ jest jedynym wyjściem danych do chmury.
- Ten sam scenariusz ataku z biura kończy się w `v1` na pierwszym pakiecie, co pokazują nagrania z Wiresharka przed i po.

### Etap 4: modelowanie zagrożeń i incydent

Sprawozdanie: [etap-4.md](sprawozdania/etap-4.md).

- [Model zagrożeń](bezpieczenstwo.md) ma 41 zagrożeń STRIDE dla przepływów, aktywów i magazynów danych, powiązanych z 30 technikami MITRE ATT&CK for ICS, 13 kontrolami wdrożonymi w `v1` (KO01–KO13) i 4 kontrolami planowanymi.
- Kontrolowany incydent to podmiana G-code w locie (Tampering, ZG10) w trzech pozycjach: z biura w `v0` (udana), z biura w `v1` (nieudana, brak drogi) i z wnętrza strefy Z1 w `v1`. Logi incydentu z obrabiarki, stacji CAD, brokera, zapory i ruchu strefy składa oś czasu ze wskaźnikami W1–W4 ([T17](eksperymenty/t17-logi-incydentu.md)).
- Przed korektą pozycja C (z wnętrza Z1) była udana, bo kanał C01 nie miał podpisu ani szyfrowania. Te dowody zostały w [evidence/etap-4/](../evidence/etap-4/README.md) jako migawka sprzed korekty.

### Korekta architektury (T28–T33)

Przegląd repozytorium wykazał, że część założeń z Etapów 2–4 nie była spełniona w labie. Korekta poprawiła `v1` i proces, zanim przeszliśmy do Etapu 5. Szczegóły są w sekcji [Zmiany po korekcie architektury](#zmiany-po-korekcie-architektury).

### Etap 5: Edge AI i detekcja anomalii

Sprawozdanie: [etap-5.md](sprawozdania/etap-5.md).

- Zbiory prądu wrzeciona do Edge Impulse ([T19](eksperymenty/t19-dane-pradu.md)): treningowy bez danych z ataku i testowy z anomaliami.
- [Model anomalii](detekcja.md) (K-means na cechach okna 2 s, kwantyzacja int8) wykrywa 32 z 32 anomalii bez fałszywego alarmu, a reguła progowa W4 tylko 8 z 32.
- Firmware ESP32 w QEMU bez sieci ([T21](eksperymenty/t21-esp32-qemu.md)) podnosi alarm lokalny (UART i GPIO) w tych samych chwilach co model int8 w Pythonie. Detektor jest kontrolą KP04: działa przy maszynie, bez chmury i bez sieci.

## Zmiany po korekcie architektury

| Obszar | Przed korektą | Po korekcie |
|---|---|---|
| Izolacja labu od hosta | mosty sieci `v1` miały adres hosta, więc kontener widział usługi hosta | mosty bez adresu hosta (`inhibit_ipv4`), test izolacji (T28) |
| PKI | CA bez `keyUsage`, łańcuch odrzucany przez ścisłą weryfikację | CA i certyfikaty zgodne z RFC 5280 (T29) |
| Integralność G-code (C01, F04) | jawny HTTP, obrabiarka wczytuje każdy program | HTTPS i podpis wydania Ed25519, obrabiarka odrzuca program bez poprawnego podpisu: kontrola KO11 (T30) |
| Kanał C07 (OT → IDMZ) | bramka z IDMZ łączyła się z brokerem A14 w OT | lokalny broker A14 wypycha dane mostem do brokera A18 w IDMZ, a z IDMZ nie otwiera się żadne połączenie do OT: kontrola KO12 (T31) |
| Bramka Node-RED | działała jako root | działa jako `node-red`, root tylko do ustawienia trasy (T31) |
| Testy | część testów przechodziła fałszywie, lab startował bez czekania na gotowość | testy spójności dokumentacji z labem, healthchecki, sondy odróżniające TIMEOUT od odmowy (T32) |
| CI/CD | bez bramek jakości i publikacji | bramki lint, unit, sekrety, Trivy, e2e obu labów, obrazy podpisane cosign w GHCR, ruleset `main` z wymaganym `ci-ok` (T33) |

Skutek dla wyników: po korekcie pozycja C eksperymentu T16 jest nieudana, bo obrabiarka odrzuca podmieniony program (`program_odrzucony`), a ZG10 ma w `v1` ryzyko niskie. Świeże dowody po korekcie zbiera T34. Mikrosegmentację strefy Z1 (T36) zespół zostawił jako rekomendację produkcyjną KP06.

## Wynik

Liczba zagrożeń według ryzyka (tabela z [modelu zagrożeń](bezpieczenstwo.md#podsumowanie)):

| Ryzyko | v0 | v1 |
|---|---|---|
| wysokie | 24 | 0 |
| średnie | 12 | 9 |
| niskie | 2 | 32 |
| — | 3 | 0 |

Po `v1` żadne z 41 zagrożeń nie ma ryzyka wysokiego. Segmentacja zamyka drogę z biura, z Wi-Fi i z internetu, TLS z certyfikatami klientów (mTLS) i ACL zamykają MQTT, podpis wydania i HTTPS zamykają podmianę G-code, a push C07 odcina IDMZ od OT. Ryzyko średnie mają zagrożenia, które wymagają wcześniejszego przejęcia urządzenia w strefie OT albo dotyczą aktywów poza symulacją.

## Ograniczenia

- **Izolacja Dockera to nie separacja fizyczna (ZG28, ZG34, ZG41).** Wszystkie strefy działają jako sieci Dockera na jednym jądrze jednej maszyny wirtualnej. Zapory i strefy zachowują się jak w zakładzie, ale przejęcie hosta albo błąd jądra przekracza każdą granicę naraz. W zakładzie strefy OT miałyby osobne przełączniki albo VLAN-y i sprzętowe zapory.
- **Panel HMI A10 długo był poza symulacją (ZG26, KP05).** Do T35 kanały panelu (C05, C06) były tylko opisane, więc nie było testu pozytywnego legalnego sterowania. Symulator panelu w strefie Z3 dodaje T35, ale fałszywą komendę wyłączenia odpylania sprawdzi dopiero T26.
- **Powtórzenie podpisanego programu (ZG22).** Podpis wiąże nazwę i treść programu, ale nie maszynę ani czas. Urządzenie przejęte w strefie Z1 może ponownie wysłać legalny program; skutkiem jest wadliwy, ale niegroźny wyrób.
- **Modbus bez uwierzytelnienia (ZG16, ZG26, ZG38, KP05).** Protokołu nie zmienimy, więc PLC odpylania chroni tylko kanał C05 z jednym klientem. Kto znajdzie się w strefie z tym kanałem, zapisze cewki bez żadnej kontroli.
- **Ruch wewnątrz strefy nie jest filtrowany (ZG25, KP06).** Obrabiarki widzą się w jednej sieci L2, więc zatrucie ARP w Z1 działa. Podmianę programu zatrzymuje KO11, a izolacja portów zostaje rekomendacją produkcyjną.
- **Klucz klienta na przejętym urządzeniu (ZG33, KO13).** Od T25 brokery wpuszczają tylko klienta z certyfikatem z CA labu, więc samo hasło nic nie daje. Kto przejmie urządzenie, ma jego klucz i publikuje w jego imieniu, ale tylko w granicach ACL. Odwoływania certyfikatów (CRL) w labie nie ma.
- **Rozliczalność (ZG23, ZG27, KP03).** Zapory tylko liczą odrzucone pakiety, a obrabiarka i PLC nie zapisują, kto wgrał program albo zmienił cewkę. Logi incydentu zbiera T17, a bieżący podgląd da dashboard (T27).
- **Dane z symulacji (ZG15, KP04).** Model anomalii uczyliśmy na prądzie z modelu symulatora, a QEMU nie emuluje ADC. Na prawdziwej obrabiarce trzeba go douczyć na nowych programach i materiałach.

## Wnioski

1. Segmentacja według Purdue z IDMZ i dwiema zaporami daje najwięcej: sama usuwa większość ryzyk wysokich, bo atak z biura nie dociera do żadnego urządzenia OT.
2. Segmentacja nie chroni przed atakującym, który już jest w strefie. Tam działają kontrole na samych danych: mTLS i ACL dla MQTT oraz podpis wydania dla G-code (KO11). To one zamknęły ZG10, główne zagrożenie scenariusza.
3. Detekcja anomalii na brzegu (KP04) uzupełnia integralność: widzi skutek podmiany bez sieci i bez chmury, ale nie zapobiega pierwszym sekundom złej obróbki.
4. Testy spójności dokumentacji z labem i e2e w CI pozwoliły wykryć błędy architektury (korekta T28–T33), zanim trafiły do sprawozdania końcowego.

## Sprawozdania cząstkowe

| Sprawozdanie | Zakres |
|---|---|
| [etap-1-2.md](sprawozdania/etap-1-2.md) | inwentaryzacja, DFD, Purdue, Zones & Conduits, SL-T |
| [etap-3.md](sprawozdania/etap-3.md) | bezpieczeństwo komunikacji MQTT |
| [etap-4.md](sprawozdania/etap-4.md) | modelowanie zagrożeń i incydent |
| [etap-5.md](sprawozdania/etap-5.md) | Edge AI i detekcja anomalii |
