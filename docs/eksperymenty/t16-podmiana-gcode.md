# Eksperyment T16: podmiana G-code w locie (Tampering)

Etap 4, zadanie T16. Kontrolowany incydent, który potwierdza zagrożenie **ZG10** z
[modelu zagrożeń](../bezpieczenstwo.md) (T15): w kanale **C01** (stacja CAD → obrabiarka) G-code idzie
jawnym HTTP na port 8080, bez uwierzytelnienia i bez kontroli integralności, więc da się go podmienić
w locie, a obrabiarka wykona zmieniony program. Eksperyment uruchamia ten sam atak w trzech pozycjach i
pokazuje uczciwie, co zatrzymuje segmentacja z `v1`, a czego nie.

## Technika

Adversary-in-the-Middle (ATT&CK for ICS **T0830**) i Program Download (**T0843**). Z przejętego hosta w
tej samej sieci L2 co dwie ofiary narzędzie [`podmien_gcode.py`](../../lab/obrazy/atakujacy/podmien_gcode.py):

1. zatruwa tablice ARP obu ofiar (`arpspoof`), więc ruch do obrabiarki trafia najpierw do atakującego;
2. regułą `nftables` (nat, `redirect`) przekierowuje połączenia na port 8080 obrabiarki do lokalnego proxy;
3. proxy czyta żądanie `POST /program`, w ciele G-code podmienia posuw frezowania `F3000` na `F9000`,
   przelicza `Content-Length` i wysyła zmieniony program do prawdziwej obrabiarki, a jej odpowiedź odsyła
   stacji CAD.

Obrabiarka nie ma jak odrzucić podmienionego programu, bo w `v0` i `v1` kanał C01 nie niesie podpisu ani
tożsamości nadawcy. Dowodem podmiany jest **rozjazd SHA-256**: stacja CAD w zdarzeniu `program_wyslany`
loguje skrót wysłanego pliku, a obrabiarka w `program_wczytany` — skrót tego, co faktycznie wykonała.
Podmieniony program `blat-stolu.nc` ma wciąż 13 ruchów, więc wgrywa się bez błędu, ale głębokie przejście
rusza z posuwem 9000 zamiast 3000 mm/min i **przeciąża wrzeciono** (prąd > 20 A, zdarzenie
`przeciazenie_wrzeciona`) — wadliwy wyrób albo uszkodzone narzędzie.

## Przebieg

Lab stawia i nagrywa skrypt [`scripts/eksperyment_t16.sh`](../../scripts/eksperyment_t16.sh)
(`make t16`); testy automatyczne w CI sprawdzają pozycje A i B (`make test-tampering`,
`make test-tampering-v1`). Legalny skrót `blat-stolu.nc`:
`7633861ec8c20eaefcc9a85f6a22098be069b8c76e4ca82041faf51f3c9d3e25`.

| Pozycja | Sieć | Atakujący | Ofiary (AiTM) | Wynik |
|---|---|---|---|---|
| A | `v0` płaska sieć zakładu | `biuro-pc` 10.10.0.66 (przejęte biuro) | CAD 10.10.0.41 ↔ cnc-1 10.10.0.11 | podmiana **udana** |
| B | `v1` strefy | `biuro-pc` 10.10.40.66 (biuro, Z6) | CAD 10.10.30.41 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** |
| C | `v1` strefy | `atakujacy-z1` 10.10.11.66 (komórka CNC, Z1) | fw-ot 10.10.11.254 ↔ cnc-1 10.10.11.11 | podmiana **udana** |

### Pozycja A — v0, atak z biura (udany)

W płaskiej sieci `v0` biuro jest w tej samej podsieci co stacja CAD i obrabiarki. Zatrucie ARP ustawia
`biuro-pc` między nie, proxy podmienia posuw, a `cnc-1` wykonuje program o innym SHA-256
(`cc20b398df902a87a97ffa7f1fce92d18c1a3e74974c653879a2d1e38c8c18ea`) i przeciąża wrzeciono. To realizuje
słabość 4 z [lab/README.md](../../lab/README.md).

### Pozycja B — v1, atak z biura (nieudany)

W `v1` biuro (Z6) nie ma interfejsu w żadnej strefie OT, a obie zapory mają w `forward` politykę `drop`
(conduity z [T05](../architektura/strefy-i-conduity.md)). Zatrucie ARP nie przechodzi między sieciami
Dockera, więc atakujący z biura nie widzi ruchu kanału C01 — program `cnc-1` zostaje nienaruszony. To
spełnia kryterium akceptacji issue #18: **w v1 atak z biura się nie udaje**.

### Pozycja C — v1, atak z wnętrza strefy (udany, ryzyko szczątkowe)

Segmentacja chroni przed atakiem z biura, ale nie zmienia kanału C01: G-code nadal idzie jawnym HTTP bez
integralności. Atakujący, który już przebił się do strefy komórki (Z1) — na przykład przez zainfekowaną
drugą obrabiarkę — zatruwa ARP między zaporą `fw-ot` a `cnc-1` i podmienia program w locie tak samo jak
w `v0`. To jest **ryzyko szczątkowe ZG10**: FR3 strefy Z1 pozostaje poniżej SL-T 3, dopóki C01 nie dostanie
kontroli integralności.

## Wnioski

- Podmiana G-code w locie działa wszędzie tam, gdzie atakujący widzi kanał C01, bo obrabiarka ufa każdemu
  programowi. Segmentacja `v1` zawęża to do wnętrza stref OT, ale nie usuwa przyczyny.
- Przyczynę usuwa dopiero **KP01**: integralność i poufność C01 — obrabiarka przyjmuje tylko program z
  poprawnym podpisem (HMAC albo podpis stacji CAD) i po kanale szyfrowanym. Dopóki KP01 nie jest wdrożone,
  ZG10 zostaje na poziomie średnim.
- Rozjazd SHA-256 między `program_wyslany` a `program_wczytany` (oraz skok prądu wrzeciona) to gotowe,
  obserwowalne ślady incydentu — baza pod **T17** (logi incydentu) i Etap 5 (detekcja anomalii prądu).

## Odtworzenie

```bash
make v0-down v1-down
make t16                 # pełny eksperyment, dowody w evidence/etap-4/
# albo same testy na żywym labie:
make v0-up-atak && make test-tampering      # pozycja A (udana)
make v1-up-atak && make test-tampering-v1   # pozycja B (nieudana)
```
