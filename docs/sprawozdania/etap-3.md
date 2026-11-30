# Etap 3 — Bezpieczeństwo komunikacji MQTT

Data: 2026-11-30

## Cel

Pokazać, że w stanie as-is (`v0`) dane i komendy idą jawnym tekstem i da się je podsłuchać oraz wstrzyknąć, a potem zabezpieczyć komunikację według modelu stref z Etapu 2: segmentacja i zapory, MQTT tylko po TLS z własnym CA, konta i ACL brokera oraz bramka Node-RED w IDMZ jako jedyne wyjście do chmury. Na koniec powtórzyć ten sam atak na sieci zabezpieczonej (`v1`) i porównać nagrania w Wiresharku przed i po. Oddajemy dowód z Wiresharka i plik ACL.

## Co zrobiliśmy

1. **Analiza ruchu `v0`** (T08, [evidence/etap-3/](../../evidence/etap-3/README.md)): `make v0-analiza` startuje lab, nagrywa oba mosty Dockera i z przejętego komputera biurowego podsłuchuje wszystkie tematy brokera, wyłącza wentylator odpylania zapisem Modbus i wysyła obrabiarce `STOP` i `START` przez MQTT. Skrypt: [scripts/analiza_v0.sh](../../scripts/analiza_v0.sh).
2. **Lab `v1`: segmentacja i zapory** (T09, [lab/README.md](../../lab/README.md)): każda strefa z T05 to osobna sieć Dockera, a ruch między strefami idzie tylko przez dwie zapory nftables z polityką `drop`. fw-ot ([lab/v1/fw-ot/nftables.nft](../../lab/v1/fw-ot/nftables.nft)) przepuszcza kanały K1–K5, fw-it ([lab/v1/fw-it/nftables.nft](../../lab/v1/fw-it/nftables.nft)) kanały K6–K9 i NAT do internetu. Biuro nie ma interfejsu w żadnej strefie OT. Maszyny piszą telemetrię do lokalnego brokera A14 w strefie operacji, a nie wprost do chmury.
3. **PKI i TLS** (T10, [lab/v1/certs/](../../lab/v1/certs/README.md)): własne CA labu (RSA 4096, SHA-256) i certyfikaty serwerowe brokerów A14 i A09 (RSA 2048, SAN z nazwą i adresem, `serverAuth`). Oba brokery słuchają tylko na 8883 po TLS ([mosquitto.conf](../../lab/v1/mosquitto/mosquitto.conf), [chmura.conf](../../lab/v1/mosquitto/chmura.conf)); jawnego 1883 nie ma. `make v1-certs` generuje klucze poza repozytorium.
4. **Konta i ACL MQTT** (T11): `allow_anonymous false`, plik haseł z `make v1-passwd` (poza repozytorium) i ACL, w której każde urządzenie publikuje i czyta tylko swoje tematy, a bramka tylko czyta. Tematów komend nie publikuje żadne konto (pełny plik niżej).
5. **Bramka Node-RED A15 w IDMZ** (T12, [lab/v1/bramka/flows.json](../../lab/v1/bramka/flows.json)): czyta A14 kontem tylko do odczytu, wybiera pola telemetrii (odcina m.in. `sha256`, numer linii i pozycje osi) i publikuje je do chmury A09 po TLS pod `wood-tech/chmura/...`. Nie subskrybuje chmury, więc z chmury nie ma drogi do OT. Edytor i API admina są wyłączone.
6. **Analiza ruchu `v1`** (T13): `make v1-analiza` powtarza scenariusz z biura na labie `v1` (dodatkowo skan portów) i nagrywa strefy Z1, Z2, Z4, Z6 oraz internet. Skrypt: [scripts/analiza_v1.sh](../../scripts/analiza_v1.sh).

Najważniejsze decyzje:

- Pierwszą linią obrony jest segmentacja, a nie broker: z biura pakiet nie dochodzi do żadnego brokera ani PLC. Konto i ACL to druga linia na wypadek, gdyby atakujący znalazł się w strefie OT.
- TLS jest jednostronny: klient sprawdza broker po naszym CA, a broker klienta po haśle. Wzajemne uwierzytelnianie certyfikatami (mTLS) zostawiamy jako rozszerzenie T25.
- Komendy `START` i `STOP` nie mają w `v1` nadawcy w sieci: wydaje je tylko operator z panelu A10 (poza symulacją), a ACL nie daje prawa zapisu tematów komend nikomu.
- Do chmury trafia tylko to, czego dostawca potrzebuje do monitoringu. Skrót programu i geometria toru zostają w zakładzie.

## Dowody

Wszystkie pliki są w [evidence/etap-3/](../../evidence/etap-3/README.md) i powstają poleceniami `make v0-analiza` oraz `make v1-analiza`. Zrzuty to wynik tsharka, czyli Wiresharka w wierszu poleceń z tymi samymi dekoderami. Każdy zrzut ma w nagłówku nagranie i filtr, którym ten sam widok otwiera się w Wiresharku. Wycinki niżej są skopiowane ze zrzutów, a `…` oznacza ucięty koniec linii.

### Wireshark przed zabezpieczeniem (`v0`)

Telemetria obrabiarki w internecie, jawny JSON na porcie 1883 (filtr `mqtt.topic contains "cnc-1/telemetria"`):

```text
# zrzut-1-telemetria-mqtt.txt (v0-internet.pcap)
   48   2.455971  203.0.113.2 → 203.0.113.10 MQTT 369 Publish Message [wood-tech/hala1/cnc-1/telemetria]
   55   3.457434  203.0.113.2 → 203.0.113.10 MQTT 371 Publish Message [wood-tech/hala1/cnc-1/telemetria]
Transmission Control Protocol, Src Port: 44961, Dst Port: 1883, Seq: 56, Ack: 10, Len: 303
    Topic: wood-tech/hala1/cnc-1/telemetria
    Message […]: {"cnc": "cnc-1", "pracuje": true, "program": "blat-stolu.nc", "sha256": "7633861ec8c20eaefcc9 …
```

Komendy z biura (10.10.0.66): broker przekazuje `STOP` i `START` obrabiarce `cnc-1` (10.10.0.11), która subskrybuje swój temat komend:

```text
# zrzut-4-wstrzykniecie-mqtt.txt (v0-zaklad.pcap)
   48   1.506261   10.10.0.11 → 203.0.113.10 MQTT 102 Subscribe Request (id=1) [wood-tech/hala1/cnc-1/komenda]
  655  68.789921   10.10.0.66 → 203.0.113.10 MQTT 103 Publish Message [wood-tech/hala1/cnc-1/komenda]
  657  68.789979 203.0.113.10 → 10.10.0.11   MQTT 103 Publish Message [wood-tech/hala1/cnc-1/komenda]
  733  78.901390   10.10.0.66 → 203.0.113.10 MQTT 104 Publish Message [wood-tech/hala1/cnc-1/komenda]
  735  78.901453 203.0.113.10 → 10.10.0.11   MQTT 104 Publish Message [wood-tech/hala1/cnc-1/komenda]
    Topic: wood-tech/hala1/cnc-1/komenda
    Message: STOP
```

Zapis cewki wentylatora PLC odpylania z biura, PLC go potwierdza:

```text
# zrzut-3-modbus.txt (v0-zaklad.pcap)
  459  46.660110   10.10.0.66 → 10.10.0.21   Modbus/TCP 78    Query: Trans:     3; Unit:   1, Func:   5: Write Single Coil
  460  46.660277   10.10.0.21 → 10.10.0.66   Modbus/TCP 78 Response: Trans:     3; Unit:   1, Func:   5: Write Single Coil
```

### Wireshark po zabezpieczeniu (`v1`)

Telemetria `cnc-1` do lokalnego brokera A14 to tylko rekordy TLS; Wireshark rozpoznaje, że w środku jest MQTT, ale nie widzi tematu ani treści (filtr `ip.addr == 10.10.11.11 && tcp.port == 8883`):

```text
# zrzut-v1-1-telemetria-tls.txt (v1-z1-komorka.pcap)
ramki MQTT jawnym tekstem we wszystkich nagraniach v1: 0
ramki TLS z danymi (Application Data) we wszystkich nagraniach v1: 1718
   34   1.664661  10.10.11.11 → 10.10.30.14  TLSv1.2 1573 Client Hello
   36   1.665936  10.10.30.14 → 10.10.11.11  TLSv1.3 4162 Server Hello, Change Cipher Spec, Application Data, Application Data
   40   1.666670  10.10.11.11 → 10.10.30.14  TLSv1.3 146 Change Cipher Spec, Application Data
   41   1.666818  10.10.30.14 → 10.10.11.11  TLSv1.3 337 Application Data
    TLSv1.3 Record Layer: Application Data Protocol: MQ Telemetry Transport Protocol
        Encrypted Application Data: 52eebc5f4056070d31ef81be860d63fb0b20c9ded8cb5eea232ff543ddb4a7e74f4327ae85 …
```

Podsłuch i komendy z biura (10.10.40.66): same SYN bez odpowiedzi, żadnej wiadomości PUBLISH w żadnym nagraniu:

```text
# zrzut-v1-4-mqtt-z-biura.txt (v1-z6-biuro.pcap)
wiadomości MQTT PUBLISH we wszystkich nagraniach v1: 0
połączenia z internetu na jawny MQTT 1883: 0
ramki z biura (10.10.40.66) w strefie operacji Z4 (broker A14): 0
   68  71.642278  10.10.40.66 → 203.0.113.10 TCP 74 50044 → 1883 [SYN] Seq=0 Win=64240 Len=0 MSS=1460 SACK_PERM TSval=930435741 TSecr=0 WS=128
   69  72.667200  10.10.40.66 → 203.0.113.10 TCP 74 [TCP Retransmission] 50044 → 1883 [SYN] Seq=0 Win=64240 Len=0 MSS=1460 SACK_PERM TSval=930436766 TSecr=0 WS=128
```

Modbus z biura do PLC: SYN nie dociera do strefy odpylania:

```text
# zrzut-v1-3-modbus.txt (v1-z6-biuro.pcap)
ramki Modbus we wszystkich nagraniach v1: 0
ramki z biura (10.10.40.66) w strefie odpylania Z2: 0
   49  43.265250  10.10.40.66 → 10.10.12.21  TCP 58 33324 → 502 [SYN] Seq=0 Win=1024 Len=0 MSS=1460
```

### Przed i po w skrócie

| Atak z biura | `v0` | `v1` | Co go zatrzymuje |
|---|---|---|---|
| Podsłuch telemetrii | jawny JSON w sieci zakładu i w internecie | 0 ramek MQTT jawnym tekstem, 1718 rekordów TLS z danymi | TLS (T10) |
| Subskrypcja wszystkich tematów (`#`) | działa bez konta | SYN bez odpowiedzi do obu brokerów | strefy i fw-it (T09), konto i ACL (T11) |
| `STOP` i `START` dla obrabiarki | obrabiarka wykonuje obie komendy | 0 wiadomości PUBLISH, brak `komenda_mqtt` w logach | strefy i fw-it (T09), ACL bez prawa zapisu komend (T11) |
| Wyłączenie wentylatora odpylania | jeden zapis Modbus | 0 ramek Modbus, 0 pakietów biura w Z2 | strefa Z2 i brak drogi z biura do OT (T09) |
| Skan portów | całe OT w tej samej sieci | wszystkie porty `filtered`, 0 SYN-ACK | polityka `drop` zapór (T09) |
| Dane w chmurze | wszystkie pola, od każdego urządzenia | tylko pola wybrane przez bramkę A15 | bramka (T12) |
| G-code ze stacji CAD | jawny HTTP, wysłać może każdy | **nadal jawny HTTP**, wysłać może tylko stacja CAD | fw-ot, kanał C01 (T09) |

Pełne porównanie z liczbą ramek i plikami jest w [evidence/etap-3/README.md](../../evidence/etap-3/README.md). Zapory odrzuciły w czasie scenariusza 22 pakiety na fw-it i 0 na fw-ot, bo żaden pakiet z biura nie doszedł do zapory OT ([zapory-v1.txt](../../evidence/etap-3/zapory-v1.txt)).

### Plik ACL

Lokalny broker A14 w strefie operacji ([lab/v1/mosquitto/acl](../../lab/v1/mosquitto/acl)):

```text
# ACL lokalnego brokera MQTT A14 (lab v1, T11). Każde urządzenie publikuje i czyta tylko swoje tematy.
# Prefiks tematów: wood-tech/hala1 (MQTT_PREFIKS w symulatorach). allow_anonymous jest wyłączone,
# więc bez konta i bez pasującej reguły broker odrzuca połączenie i każdą publikację/subskrypcję.

# Obrabiarki: piszą własną telemetrię, czytają własne komendy (START/STOP).
user cnc-1
topic write wood-tech/hala1/cnc-1/telemetria
topic read wood-tech/hala1/cnc-1/komenda

user cnc-2
topic write wood-tech/hala1/cnc-2/telemetria
topic read wood-tech/hala1/cnc-2/komenda

# PLC centralnego odpylania: pisze tylko stan odpylania.
user plc-odpylanie
topic write wood-tech/hala1/odpylanie/stan

# Bramka Node-RED z IDMZ (A15, dochodzi w T12): TYLKO odczyt telemetrii i stanu.
# Nie publikuje niczego i nie czyta tematów komend — po jej przejęciu atakujący dostaje sam odczyt.
user bramka
topic read wood-tech/hala1/+/telemetria
topic read wood-tech/hala1/odpylanie/stan

# Tematów komend (wood-tech/hala1/+/komenda) nie publikuje żadne konto w labie: START/STOP wydaje panel
# operatora A10 (poza symulacją). Dzięki temu z przejętego biura ani z chmury nie da się wstrzyknąć komendy.
```

Broker w chmurze A09 ([lab/v1/mosquitto/chmura-acl](../../lab/v1/mosquitto/chmura-acl)):

```text
# ACL brokera MQTT „w chmurze" A09 (lab v1, T11/T12). allow_anonymous wyłączone.
# Bramka Node-RED z IDMZ (A15) publikuje dane wybrane i zagregowane; konsument chmury (klient z internetu,
# np. dashboard dostawcy) tylko je czyta. Komendy z chmury nie mają tu żadnej reguły zapisu, a bramka nie
# subskrybuje chmury (F07) — więc nawet przejęty broker w chmurze nie ma drogi do OT.
user bramka
topic write wood-tech/chmura/#

user chmura-monitor
topic read wood-tech/chmura/#
```

### Testy

| Polecenie | Co sprawdza |
|---|---|
| `make test-segmentacja` | zapory mają politykę `drop`, dozwolone kanały działają, a z biura nie ma dostępu do API obrabiarki, serwera projektów, Modbus PLC ani do żadnego brokera |
| `make test-pki` | broker A14 przyjmuje klienta po TLS z kontem i odrzuca jawne MQTT |
| `make test-acl` | broker A14 odrzuca klienta anonimowego i konto ze złym hasłem; konto obrabiarki publikuje i czyta tylko swoje tematy |
| `make test-bramka` | dane docierają do chmury, bramka wybiera pola, a surowe tematy zakładu nie wychodzą do chmury |
| `make unit` | dowody w `evidence/etap-3/` zawierają fragmenty z opisu i nie zawierają tego, czego po zabezpieczeniu nie powinno być widać; to sprawozdanie zgadza się z dowodami i plikami ACL |

Testy na labie `v1` uruchamia job `e2e-v1` w CI.

## Wnioski

1. Etap 3 zamyka wszystkie ścieżki ataku z biura pokazane w `v0`. Scenariusz kończy się na pierwszym pakiecie, bo z biura nie ma trasy do stref OT, a do brokera w chmurze przepuszczana jest tylko bramka A15.
2. Poufność telemetrii i stanu odpylania daje TLS: nawet ktoś, kto nagrywa strefę komórki albo łącze do chmury, widzi tylko zaszyfrowane rekordy. Do chmury trafia wyłącznie to, co przepuszcza bramka.
3. ACL ogranicza skutki przejęcia jednego urządzenia do jego własnych tematów. Przejęta bramka daje tylko odczyt, a przejęty broker w chmurze nie ma drogi do OT.
4. **Ryzyko szczątkowe: G-code w kanale C01.** Program idzie ze stacji CAD na obrabiarki jawnym HTTP bez uwierzytelnienia ([zrzut-v1-2-gcode-http.txt](../../evidence/etap-3/zrzut-v1-2-gcode-http.txt)). fw-ot pozwala go wysłać tylko stacji CAD, ale urządzenie przejęte w Z1 albo Z4 może program podejrzeć i podmienić w locie, a obrabiarka nie odróżni podmiany, bo skrót SHA-256 liczy sama po odebraniu. To jest wejście do Etapu 4: w macierzy STRIDE (T15) kanał C01 to główne zagrożenie Tampering dla integralności (FR3 w Z1 i Z4), a eksperyment T16 pokaże podmianę G-code w `v0` i powtórzy ją w `v1`.
5. Odrzucone pakiety zostają na razie tylko w licznikach zapór, a logi brokerów są w `docker logs`. Zebranie śladów incydentu w jednym miejscu daje T17.

## Problemy i ograniczenia

- TLS jest jednostronny, a klienci uwierzytelniają się hasłem. mTLS z certyfikatami klientów to rozszerzenie T25.
- CA i klucze są efemeryczne i generowane w labie, z prawami `644`, żeby broker w kontenerze mógł je czytać. W zakładzie klucze byłyby chronione, a CA trzymane poza siecią.
- Panel operatora A10, Wi-Fi pracowników i serwer wymiany A17 w IDMZ są poza symulacją, więc kanały C05 (Modbus panelu) i C10 są w zaporach opisane, ale zakomentowane. Przez to tematów komend w labie nie publikuje nikt.
- Ruch wewnątrz strefy nie jest filtrowany: w Z1 i Z4 urządzenia widzą się nawzajem. To właśnie umożliwia atak na C01.
- Routing między mostami nie działa w kontenerze bez pełnego Dockera, więc nagrania `v1` robimy na Debianie, a testy `v1` przechodzą w CI.
- Zrzuty to tekst z tsharka, a nie zrzuty ekranu. Te same widoki otwiera się w Wiresharku z pliku pcap i filtra z nagłówka zrzutu.
