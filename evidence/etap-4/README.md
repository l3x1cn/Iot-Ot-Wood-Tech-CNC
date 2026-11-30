# Etap 4: zagrożenia i incydent

## T16 · Eksperyment: podmiana G-code w locie (Tampering)

Dowód do zagrożenia **ZG10** z [docs/bezpieczenstwo.md](../../docs/bezpieczenstwo.md): w kanale C01
(stacja CAD → obrabiarka, jawny HTTP 8080 bez uwierzytelnienia i bez kontroli integralności) da się
podmienić program G-code w locie, a obrabiarka wykona zmieniony program. Pełny opis metody i wniosków:
[docs/eksperymenty/t16-podmiana-gcode.md](../../docs/eksperymenty/t16-podmiana-gcode.md).

Wszystko z tego katalogu powstaje jednym poleceniem na wyłączonych labach:

```bash
make v0-down v1-down
make t16           # ok. 4 min: trzy pozycje ataku, nagrania, zrzuty, zatrzymanie labów
```

Skrypt [scripts/eksperyment_t16.sh](../../scripts/eksperyment_t16.sh) uruchamia narzędzie
[podmien_gcode.py](../../lab/obrazy/atakujacy/podmien_gcode.py) (Adversary-in-the-Middle: `arpspoof`
+ `nftables redirect` + proxy HTTP, który w ciele G-code podmienia posuw `F3000` na `F9000`). Dowód
podmiany: obrabiarka loguje `program_wczytany` z innym skrótem SHA-256 niż stacja CAD w `program_wyslany`
dla tego samego pliku `blat-stolu.nc`. Legalny SHA-256:
`7633861ec8c20eaefcc9a85f6a22098be069b8c76e4ca82041faf51f3c9d3e25`; po podmianie posuwu program ma
13 ruchów, inny skrót i przeciąża wrzeciono (prąd > 20 A na głębokim przejściu).

### Trzy pozycje atakującego

| Pozycja | Skąd | Ofiary (AiTM) | Wynik |
|---|---|---|---|
| A | v0, przejęte biuro `biuro-pc` 10.10.0.66 (płaska sieć) | stacja CAD 10.10.0.41 ↔ cnc-1 10.10.0.11 | podmiana **udana** |
| B | v1, przejęte biuro `biuro-pc` 10.10.40.66 (strefa Z6) | stacja CAD 10.10.30.41 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** (segmentacja) |
| C | v1, przejęte urządzenie `atakujacy-z1` 10.10.11.66 (strefa Z1) | zapora fw-ot 10.10.11.254 ↔ cnc-1 10.10.11.11 | podmiana **udana** (ryzyko ZG10) |

Pozycja B spełnia kryterium issue #18 („w v1 atak się nie udaje”): z biura nie ma drogi do OT. Pozycja C
pokazuje ryzyko szczątkowe: segmentacja nie chroni przed atakującym, który już jest w strefie OT, bo
kanał C01 nadal nie ma kontroli integralności (kontrola KP01, jeszcze niewdrożona).

### Pliki

| Plik | Co widać |
|---|---|
| `v0-zaklad.pcap` | ruch sieci zakładu v0 w czasie pozycji A: żądania HTTP `POST /program` i odpowiedzi obrabiarki |
| `v1-z1-komorka.pcap` | ruch strefy Z1 v1: legalny G-code przez zaporę OT i podmiana z wnętrza strefy (pozycja C) |
| `v1-z6-biuro.pcap` | ruch strefy biura v1: próby ataku z biura bez odpowiedzi stref OT (pozycja B) |
| `logi-v0.txt` | zdarzenia `program_wyslany` (stacja CAD) i `program_wczytany` (cnc-1) oraz `przeciazenie_wrzeciona` w v0 |
| `logi-v1.txt` | te same zdarzenia w v1: legalny program i podmiana z wnętrza Z1 |
| `zrzut-t16-1-podmiana-v0.txt` | tshark: strumień HTTP ze stacji CAD do cnc-1 w v0 — wysłany G-code i SHA potwierdzony przez obrabiarkę |
| `zrzut-t16-2-biuro-v1.txt` | tshark: z biura v1 same próby SYN na :8080 bez odpowiedzi, brak ramek z biura w strefie Z1 |
| `zrzut-t16-3-wnetrze-v1.txt` | tshark: strumień HTTP w strefie Z1 — podmieniony program trafiający na cnc-1 z wnętrza strefy |
| `zapory-v1.txt` | liczniki reguł `forward` obu zapór: ile pakietów spoza conduitów odrzuciły |
| `konsola-t16.txt` | wyniki trzech pozycji ataku (linie `WYNIK`) i legalny skrót odniesienia |

### Co z tego wynika

W `v0` podmiana w locie udaje się z dowolnego miejsca płaskiej sieci. W `v1` segmentacja odcina ten atak
od strony biura (pozycja B), ale nie usuwa przyczyny: kanał C01 wciąż jest jawny i bez podpisu, więc
atakujący w strefie OT (pozycja C) nadal podmienia program. Zatrzyma to dopiero kontrola integralności
G-code (KP01: podpis/HMAC stacji CAD i kanał szyfrowany). Zaobserwowany rozjazd SHA między `program_wyslany`
a `program_wczytany` jest też punktem wyjścia do logów incydentu (T17).
