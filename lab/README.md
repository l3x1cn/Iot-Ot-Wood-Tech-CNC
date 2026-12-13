# Lab Wood-Tech CNC

Symulowana fabryka w Docker Compose. Wszystkie urządzenia, router i „chmura” to kontenery. Mosty sieci labu nie mają adresu hosta (`inhibit_ipv4`), więc lab nie ma wyjścia do hosta ani do prawdziwego internetu, nawet gdy kontener zmieni sobie trasę. Izolację sprawdzono tylko dla IPv4: IPv6 link-local na mostach hosta nie jest wykluczony, więc na hoście zalecamy `net.ipv6.conf.<most>.disable_ipv6=1` dla mostów labu (`wt0-*`, `wt1-*`).

## Wymagania (Debian)

- Docker Engine z pluginami compose i buildx (`docker-ce`, `docker-compose-plugin`, `docker-buildx-plugin` z repozytorium Dockera), użytkownik w grupie `docker`;
- `make`, `tcpdump` i `openssl` (`sudo apt install make tcpdump openssl`) oraz mise z narzędziami z `mise.toml` (`make doctor` sprawdza całość);
- Wireshark na komputerze, na którym oglądamy ruch (może być Windows, patrz niżej).

Cały lab `v0` zajmuje ok. 80 MB RAM.

## v0 — sieć niebezpieczna (stan as-is)

```bash
make v0-up        # albo make v0-up-atak: z przejętym komputerem biurowym (biuro-pc)
make v0-status    # kontenery i pamięć
make v0-logs      # logi symulatorów (JSON)
make v0-mqtt      # cała telemetria widziana w brokerze „w chmurze”
make v0-down
```

`make v0-up` buduje obrazy (`docker buildx bake`, definicja w `docker-bake.hcl`); `BUDUJ=nie` stawia lab z obrazów pobranych przez `make pull` (np. z GHCR).

### Topologia

```mermaid
flowchart LR
    subgraph zaklad["Sieć zakładu 10.10.0.0/24 (jedna, płaska)"]
        cnc1["cnc-1 .11<br/>HTTP 8080: odbiór G-code"]
        cnc2["cnc-2 .12<br/>HTTP 8080: odbiór G-code"]
        plc["plc-odpylanie .21<br/>Modbus TCP 502"]
        srv["serwer .31<br/>HTTP 80: projekty"]
        cad["cad-stacja .41"]
        pc["biuro-pc .66<br/>(przejęty)"]
        r_in["router .254"]
    end
    subgraph internet["„Internet” 203.0.113.0/24"]
        r_out["router .2 (NAT)"]
        cloud["chmura-mqtt .10<br/>MQTT 1883"]
    end
    cad -->|"HTTP: pobranie G-code"| srv
    cad -->|"HTTP POST /program"| cnc1
    cad -->|"HTTP POST /program"| cnc2
    cnc1 -->|"MQTT telemetria"| r_in
    cnc2 -->|"MQTT telemetria"| r_in
    plc -->|"MQTT stan odpylania"| r_in
    r_in --- r_out --> cloud
    pc -.->|"widzi wszystko"| zaklad
```

| Kontener | Adres | Rola w scenariuszu | Usługi i protokoły |
|---|---|---|---|
| `router` | 10.10.0.254, 203.0.113.2 | router zakładowy (outsourcing IT) | NAT, bez filtrowania (`v0/router/nftables.nft`) |
| `chmura-mqtt` | 203.0.113.10 | broker MQTT dostawcy chmury | MQTT 1883, anonimowy, bez TLS i ACL |
| `cnc-1`, `cnc-2` | 10.10.0.11, .12 | obrabiarki CNC | HTTP 8080 (`POST /program`, `GET /status`), MQTT: telemetria i komendy START/STOP |
| `plc-odpylanie` | 10.10.0.21 | PLC centralnego odpylania | Modbus TCP 502 (cewki: wentylator, przepustnica; rejestry: obroty, podciśnienie, pył), MQTT: stan |
| `serwer` | 10.10.0.31 | współdzielona serwerownia, pliki projektów | HTTP 80, `/projekty/*.nc` |
| `cad-stacja` | 10.10.0.41 | stacja CAD/CAM konstruktora | co 30 s pobiera projekt i wysyła go na kolejną maszynę |
| `biuro-pc` | 10.10.0.66 | komputer biurowy przejęty przez atakującego | nmap, tcpdump, mosquitto-clients, arpspoof (dsniff), scapy, pymodbus |

Tematy MQTT: `wood-tech/hala1/<cnc>/telemetria`, `wood-tech/hala1/<cnc>/komenda`, `wood-tech/hala1/odpylanie/stan`.

### Celowe słabości v0

Odwzorowują opis scenariusza i są punktem wyjścia dla Etapów 1–4:

1. Płaska sieć: biuro, serwerownia i hala w jednej podsieci, router niczego nie filtruje.
2. MQTT do chmury bez TLS: telemetria i komendy jawnym tekstem przez internet.
3. Broker anonimowy bez ACL: każdy może czytać wszystkie tematy i publikować komendy (np. `STOP` dla CNC).
4. G-code przesyłany jawnym HTTP bez uwierzytelnienia i bez kontroli integralności: można go podsłuchać (kradzież projektu) i podmienić w locie (Tampering).
5. Modbus TCP bez uwierzytelnienia: każdy w sieci może wyłączyć wentylator odpylania.
6. Brak lokalnej bramki: maszyny łączą się bezpośrednio z chmurą.

### Podgląd ruchu w Wiresharku

Wszystko, co przechodzi przez sieć zakładu, widać na interfejsie `wt0-zaklad` na Debianie.

```bash
make v0-capture CZAS=120   # zapis do evidence/v0-<data>.pcap
make v0-nagranie CZAS=140  # bez sudo: start labu z nagrywaniem obu sieci od pierwszego pakietu
make v0-analiza            # nagranie ze scenariuszem ataku z biura i zrzuty tshark (evidence/etap-3/)
```

Na żywo z Windowsa (Wireshark w `C:\Program Files\Wireshark`):

```powershell
ssh uzytkownik@debian "sudo tcpdump -i wt0-zaklad -U -w - not port 22" | & "C:\Program Files\Wireshark\Wireshark.exe" -k -i -
```

## v1 — sieć zabezpieczona (stan to-be)

```bash
make v1-up          # albo make v1-up-atak: z przejętym komputerem biurowym (biuro-pc)
make v1-status      # kontenery i pamięć
make v1-logs        # logi symulatorów (JSON)
make test-segmentacja  # testy: dozwolone kanały działają, z biura nie ma drogi do OT (najpierw v1-up-atak)
make test-bramka       # testy: bramka Node-RED filtruje telemetrię do chmury (najpierw v1-up-atak)
make test-hmi          # testy: panel HMI w Z3 steruje CNC i PLC, inne strefy nie (najpierw v1-up-atak)
make v1-down
make v1-analiza        # ten sam scenariusz ataku z biura co v0-analiza, nagrania stref i zrzuty (evidence/etap-3/); UWAGA: kasuje i nadpisuje migawkę dowodów Etapu 3 do czasu T34
```

v1 realizuje model stref i conduitów z [`docs/architektura/strefy-i-conduity.md`](../docs/architektura/strefy-i-conduity.md) (T05).
Każda strefa to osobna sieć Dockera, a ruch między strefami idzie wyłącznie przez zaporę: hosty mają trasę
domyślną przez swój interfejs zapory, więc nie przeskoczą do innej strefy z pominięciem filtrowania.

Dwie zapory nftables z polityką `drop` w `forward` (przechodzi tylko ruch powrotny i jawne kanały):

- **fw-ot** (A16) — styk stref OT (Z1 komórka, Z2 odpylanie, Z3 nadzór, Z4 operacje) z IDMZ (Z5);
- **fw-it** (A07, dawny router z NAT) — styk IDMZ i biura (Z6) z internetem (Z8). Biuro nie ma interfejsu
  w żadnej strefie OT, więc z biura nie istnieje droga do OT.

| Strefa | Podsieć | Kontenery w labie |
|---|---|---|
| Z1 komórka CNC | 10.10.11.0/24 | `cnc-1` .11, `cnc-2` .12, `atakujacy-z1` .66 (przejęty, tylko profil `atak`) |
| Z2 odpylanie | 10.10.12.0/24 | `plc-odpylanie` .21 |
| Z3 nadzór | 10.10.20.0/24 | `hmi` .10 — panel operatora A10: Modbus do PLC (C05), komendy START/STOP przez A14 (C06) |
| Z4 operacje | 10.10.30.0/24 | `broker-lokalny` (A14) .14, `serwer` .31 (HTTPS 443), `cad-stacja` .41 |
| Z5 IDMZ | 10.10.35.0/24 | `broker-idmz` (A18) .14, `bramka` Node-RED (A15) .15 — czyta A18 i filtruje telemetrię do chmury, `sonda-z5` .66 (testowy, tylko profil `atak`) |
| Z6 biuro | 10.10.40.0/24 | `biuro-pc` .66 (przejęty, tylko profil `atak`) |
| Z8 internet/chmura | 203.0.113.0/24 | `chmura-mqtt` .10 |

Zapory adresem interfejsu kończą każdą strefę: fw-ot ma .254 w Z1–Z4 i .253 w Z5, fw-it .254 w Z5/Z6 i
203.0.113.2 w Z8. Kanały zrealizowane w labie: CAD → obrabiarki (podpisany G-code po HTTPS 8443), obrabiarki i PLC →
lokalny broker A14 (MQTT 8883, TLS), panel HMI → PLC (Modbus 502, C05) i → A14 (MQTT 8883, C06), A14 → A18 (most MQTT, C07), bramka IDMZ → chmura (C09), biuro → internet (443/587/993).

### Co zmienia się względem v0

1. Płaską sieć zastępują strefy Purdue z IDMZ na poziomie 3.5; dwie zapory zamiast jednego routera bez filtrowania.
2. Maszyny piszą telemetrię do **lokalnego** brokera A14 w strefie operacji, a nie wprost do chmury.
3. Z przejętego biura nie ma już drogi do obrabiarek (8443), serwera projektów (443), PLC (Modbus 502)
   ani do lokalnego i chmurowego brokera MQTT — potwierdzają to testy odwrotne do słabości v0.
4. KO11: G-code z podpisem wydania i po HTTPS na przepływach F04 (serwer → stacja CAD) i C01 (stacja CAD →
   obrabiarka); obrabiarka wczytuje tylko program z poprawnym podpisem.
5. KO12: z IDMZ nie otwiera się żadne połączenie do stref OT; dane do IDMZ wypycha lokalny broker A14 mostem
   do brokera A18.
6. T35: sterować wolno tylko z panelu operatora HMI A10 w strefie nadzoru Z3. Panel jest jedynym klientem
   Modbus PLC odpylania (C05) i jedynym kontem MQTT z prawem zapisu komend START/STOP (C06).

MQTT działa tylko po TLS na 8883 (T10) z kontami urządzeń i ACL (T11). Od T25 TLS jest wzajemny (mTLS, KO13):
brokery A14, A18 i A09 wpuszczają tylko klienta z certyfikatem z własnego CA labu, a CN certyfikatu jest nazwą
konta w ACL; haseł nie ma. `make v1-certs` (`lab/v1/certs/`) wystawia certyfikaty brokerów, serwera, obrabiarek
i klientów MQTT (`lab/v1/certs/klienci/<konto>/`: cnc-1, cnc-2, plc-odpylanie, hmi, most-a14, bramka,
chmura-monitor); klucze nie trafiają do repo. Każde urządzenie publikuje i czyta tylko swoje tematy (pliki `lab/v1/mosquitto/acl`
i `idmz-acl`), most A14 tylko wypycha telemetrię i stan, a bramka A15 tylko czyta A18. Most pomija ACL dla
wiadomości przychodzących, więc wszystko, co przychodzi z A18 do A14, trafia pod prefiks `kwarantanna/`
(`topic # in 0 kwarantanna/ ""` w `most-a14.conf`) i nie dociera do tematów komend. Mechanizm wynika ze źródeł
mosquitto 2.0.22 (most pomija ACL, a tematy przychodzące są mapowane pod `kwarantanna/`) i sprawdza go w CI
`test_v1_acl.py::test_most_a14_poddaje_kwarantannie_wiadomosci_z_idmz`.

Bramka Node-RED A15 w IDMZ (T12) jest jedynym wyjściem danych produkcyjnych do chmury: czyta broker A18 w IDMZ
(konto tylko do odczytu; dane wypycha tam A14), wybiera i upraszcza pola telemetrii (odcina m.in. `sha256`
i geometrię toru) i publikuje wynik do brokera w chmurze A09 pod tematem `wood-tech/chmura/...`. Nie
subskrybuje chmury (F07), więc z chmury nie ma drogi powrotnej do OT. Przepływ konfigurują pliki w
`lab/v1/bramka/` (`flows.json`, `settings.js` bez edytora i API admina, `flows_cred.json` z `${ENV}` zamiast
haseł). Node-RED działa jako `node-red`, a `NET_ADMIN` służy tylko skryptowi startowemu do ustawienia trasy
przez fw-it. Testy: `make test-bramka`.

Panel operatora HMI A10 (T35, usługa `hmi` w Z3) w tle co 5 s czyta stan PLC po Modbus i subskrybuje
telemetrię oraz stan odpylania na A14 (konto `hmi`). Komendę i zapis cewki wydaje operator:

```bash
docker compose -f lab/v1/compose.yaml exec hmi python -m wtsim.hmi komenda cnc-1 STOP   # albo START
docker compose -f lab/v1/compose.yaml exec hmi python -m wtsim.hmi cewka 1 0            # 0 wentylator, 1 przepustnica
```

Obrabiarka zapisuje komendę jako `komenda_mqtt`, a PLC zmianę cewki jako `zmiana_cewek`. Z innych stref ta sama
komenda nie dociera: do A14 nie ma połączenia (TIMEOUT na fw-ot), a konto obrabiarki nie ma w ACL prawa zapisu
komend. Modbus 502 z innych stref kończy się TIMEOUT na fw-ot (z biura NIEOSIAGALNY, bo fw-it nie ma trasy do OT). Testy: `make test-hmi`.

Podpis wydania G-code (T30, KO11) generuje `make v1-podpisy` (wołają go `v1-up*`): klucz Ed25519 i podpisy
programów z `lab/wspolne/projekty` trafiają do `lab/v1/secrets/podpis/` (poza repo). Serwer podaje programy
i podpisy po HTTPS, stacja CAD wysyła program z nagłówkiem `X-Podpis`, a obrabiarka bez poprawnego podpisu
odrzuca program: odpowiada HTTP 403 i zapisuje zdarzenie `program_odrzucony`.

## Dashboard bezpieczeństwa (T27)

```bash
make up              # lab v1 i dashboard jednym poleceniem (make up-atak: z biuro-pc; make down zatrzymuje oba)
make t27-up          # sam dashboard, po make v1-up albo v1-up-atak; widok http://127.0.0.1:3000
make t27-status      # czy logi labu docierają do Loki
make t27-esp32       # powtórka logu UART ESP32 z T21
make test-dashboard
make t27-down
```

Loki, Alloy i Grafana działają w osobnym projekcie compose (`lab/monitoring/`) poza strefami labu. Alloy czyta
pliki logów kontenerów z hosta, więc dashboard nie ma żadnego połączenia z OT. Opis, wybór narzędzia i ograniczenia:
[docs/dashboard.md](../docs/dashboard.md).

## Eksperyment T16 — podmiana G-code w locie (Tampering)

Kontrolowany incydent do zagrożenia ZG10: w `v0` w kanale C01 (stacja CAD → obrabiarka, jawny HTTP 8080) G-code
idzie bez uwierzytelnienia i bez kontroli integralności, więc da się go podmienić w locie. Narzędzie
[`podmien_gcode.py`](obrazy/atakujacy/podmien_gcode.py) w obrazie atakującego wchodzi w rolę
Adversary-in-the-Middle (`arpspoof` + `nftables redirect` + proxy HTTP) i podmienia posuw frezowania;
obrabiarka wykonuje zmieniony program, a jej log `program_wczytany` ma inny SHA-256 niż stacja CAD w
`program_wyslany` (głębsze/szybsze przejście przeciąża wrzeciono). Opis i wnioski:
[`docs/eksperymenty/t16-podmiana-gcode.md`](../docs/eksperymenty/t16-podmiana-gcode.md).

```bash
make v0-up-atak && make test-tampering      # v0: podmiana z biura udana
make v1-up-atak && make test-tampering-v1   # v1: ten sam atak z biura i z wnętrza Z1 nieudany
make v0-down v1-down && make t16             # pełny eksperyment (3 pozycje), dowody w evidence/etap-4/; UWAGA: kasuje i nadpisuje migawkę dowodów do czasu T34
```

> **Uwaga:** `make t16` (skrypt `eksperyment_t16.sh`) najpierw usuwa pliki T16 z `evidence/etap-4/`, a potem zapisuje
> je od nowa. Ten katalog to zamrożona migawka sprzed korekty (commit `2539592`), którą cytuje sprawozdanie Etapu 4.
> Na obecnym commicie `make t16` daje wynik po korekcie (pozycja C nieudana) i psuje testy sprawozdania; do
> czasu T34 uruchamiaj go tylko w osobnym worktree albo na kopii katalogu.

W `v1` z biura (Z6) atak nie przechodzi dzięki segmentacji. Z przejętego urządzenia w strefie komórki
(`atakujacy-z1` w Z1) też nie przechodzi: C01 idzie po HTTPS, a obrabiarka odrzuca program bez poprawnego
podpisu wydania (KO11). Ryzyko szczątkowe to powtórzenie podpisanego programu i brak filtrowania ruchu
wewnątrz strefy; tego lab świadomie nie wdraża, w produkcji zaleca się izolację portów (KP06).

## Logi incydentu T17

`make t17` zbiera ślady incydentu z pozycji C eksperymentu T16 (lab `v1`, strefa Z1) z okresem normalnej
pracy przed i po ataku: logi obrabiarki i stacji CAD, log i telemetrię brokera A14, liczniki i tablicę
sąsiadów zapory fw-ot, tablicę ARP obrabiarki oraz nagranie strefy Z1.
[`scripts/os_czasu_incydentu.py`](../scripts/os_czasu_incydentu.py) składa z nich oś czasu ze wskaźnikami
W1–W4 i telemetrię z etykietą `normalny`/`atak` pod AI w Etapie 5. Opis:
[`docs/eksperymenty/t17-logi-incydentu.md`](../docs/eksperymenty/t17-logi-incydentu.md).

> Stan sprzed korekty T28–T33: dowody T17 pochodzą z labu w commicie `2539592` (pozycja C „udana”, G-code po
> HTTP 8080, bramka czyta A14). Po korekcie (KO11: podpis i HTTPS, KO12: C07 jako push) podmiana z wnętrza Z1
> jest nieudana, więc `make t17` odtwarza incydent sprzed KO11 tylko w tamtym commicie:
> `git switch --detach 2539592 && make t17`. Dowody w `evidence/etap-4/` są migawką; ich odświeżenie to T34.
>
> **Uwaga:** `make t17` też kasuje `evidence/etap-4/t17-*` przed zapisem. Na obecnym commicie nie odtworzy
> incydentu, a nadpisze migawkę, którą cytuje sprawozdanie Etapu 4 (odświeżenie: T34).

```bash
make v1-down && make t17   # ok. 6 min, wynik w evidence/etap-4/t17-*
```
