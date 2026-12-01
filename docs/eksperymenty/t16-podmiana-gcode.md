# Eksperyment T16: podmiana G-code w locie (Tampering)

Etap 4, zadanie T16. Kontrolowany incydent, który sprawdza zagrożenie **ZG10** z
[modelu zagrożeń](../bezpieczenstwo.md) (T15): w kanale **C01** (stacja CAD → obrabiarka) G-code w `v0`
idzie jawnym HTTP na port 8080, bez uwierzytelnienia i bez kontroli integralności, więc da się go podmienić
w locie, a obrabiarka wykona zmieniony program. W `v1` kanał C01 idzie po HTTPS (8443), a obrabiarka
wczytuje tylko program z poprawnym podpisem wydania (KO11). Eksperyment uruchamia ten sam atak w trzech
pozycjach i pokazuje uczciwie, co zatrzymuje segmentacja, a co podpis wydania.

## Technika

Adversary-in-the-Middle (ATT&CK for ICS **T0830**) i Program Download (**T0843**). Z przejętego hosta w
tej samej sieci L2 co dwie ofiary narzędzie [`podmien_gcode.py`](../../lab/obrazy/atakujacy/podmien_gcode.py):

1. zatruwa tablice ARP obu ofiar (`arpspoof`), więc ruch do obrabiarki trafia najpierw do atakującego;
2. regułą `nftables` (nat, `redirect`) przekierowuje połączenia na port 8080 obrabiarki do lokalnego proxy;
3. proxy czyta żądanie `POST /program`, w ciele G-code podmienia posuw frezowania `F3000` na `F9000`,
   przelicza `Content-Length` i wysyła zmieniony program do prawdziwej obrabiarki, a jej odpowiedź odsyła
   stacji CAD.

Obrabiarka nie ma jak odrzucić podmienionego programu w `v0`, bo kanał C01 nie niesie podpisu ani
tożsamości nadawcy; w `v1` (KO11) C01 idzie po HTTPS, a obrabiarka sprawdza podpis wydania i odrzuca
program, którego treść się zmieniła. Dowodem podmiany jest **rozjazd SHA-256**: stacja CAD w zdarzeniu `program_wyslany`
loguje skrót wysłanego pliku, a obrabiarka w `program_wczytany` — skrót tego, co faktycznie wykonała.
Podmieniony program `blat-stolu.nc` ma wciąż 13 ruchów, więc wgrywa się bez błędu, ale głębokie przejście
rusza z posuwem 9000 zamiast 3000 mm/min i **przeciąża wrzeciono** (prąd > 20 A, zdarzenie
`przeciazenie_wrzeciona`) — wadliwy wyrób albo uszkodzone narzędzie.

## Przebieg

Lab stawia i nagrywa skrypt [`scripts/eksperyment_t16.sh`](../../scripts/eksperyment_t16.sh)
(`make t16`); testy automatyczne w CI sprawdzają pozycje A, B i C (`make test-tampering`,
`make test-tampering-v1`). Legalny skrót `blat-stolu.nc`:
`7633861ec8c20eaefcc9a85f6a22098be069b8c76e4ca82041faf51f3c9d3e25`.

| Pozycja | Sieć | Atakujący | Ofiary (AiTM) | Wynik |
|---|---|---|---|---|
| A | `v0` płaska sieć zakładu | `biuro-pc` 10.10.0.66 (przejęte biuro) | CAD 10.10.0.41 ↔ cnc-1 10.10.0.11 | podmiana **udana** |
| B | `v1` strefy | `biuro-pc` 10.10.40.66 (biuro, Z6) | CAD 10.10.30.41 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** |
| C | `v1` strefy | `atakujacy-z1` 10.10.11.66 (komórka CNC, Z1) | fw-ot 10.10.11.254 ↔ cnc-1 10.10.11.11 | podmiana **nieudana** (KO11) |

> **Migawka dowodów.** Wynik pozycji C w tabeli powyżej to stan po korekcie (KO11). Dowody w `evidence/etap-4/`
> pokazują stan sprzed korekty (commit `2539592`), w którym pozycja C była **udana** (HTTP 8080, bez podpisu);
> odświeżenie dowodów to zadanie T34.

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

### Pozycja C — v1, atak z wnętrza strefy (nieudany po KO11)

Segmentacja chroni przed atakiem z biura, ale nie dzieli urządzeń w jednej strefie. Atakujący, który już
przebił się do strefy komórki (Z1) — na przykład przez zainfekowaną drugą obrabiarkę — zatruwa ARP między
zaporą `fw-ot` a `cnc-1`, ale w Z1 widać tylko rekordy TLS na 8443, więc nie ma czego podmienić. Program
bez poprawnego podpisu wydania obrabiarka odrzuca (zdarzenie `program_odrzucony`). Ryzyko szczątkowe
to powtórzenie legalnego, podpisanego programu (ZG22) i brak filtrowania ruchu wewnątrz strefy (ZG25). Tego
lab świadomie nie wdraża; w produkcji zaleca się izolację portów (KP06, decyzja zespołu w T36).

## Wnioski

- Podmiana G-code w locie działa wszędzie tam, gdzie atakujący widzi kanał C01 jawnym tekstem i obrabiarka
  ufa każdemu programowi (`v0`). Segmentacja `v1` zawęża atak do stref OT, ale nie usuwa przyczyny.
- Przyczynę usuwa **KO11**: C01 idzie po HTTPS, a obrabiarka przyjmuje tylko program z poprawnym podpisem
  wydania. Ryzyko szczątkowe to powtórzenie podpisanego programu (ZG22) i brak filtrowania w strefie; to
  drugie zostaje rekomendacją produkcyjną (KP06), nie zadaniem labu.
- Rozjazd SHA-256 między `program_wyslany` a `program_wczytany` (oraz skok prądu wrzeciona) to gotowe,
  obserwowalne ślady incydentu — baza pod **T17** (logi incydentu) i Etap 5 (detekcja anomalii prądu).

## Odtworzenie

```bash
make v0-down v1-down
make t16                 # pełny eksperyment; UWAGA: nadpisuje migawkę dowodów w evidence/etap-4/ (patrz niżej)
# albo same testy na żywym labie:
make v0-up-atak && make test-tampering      # pozycja A (udana)
make v1-up-atak && make test-tampering-v1   # pozycje B i C (nieudane)
```

> **Uwaga: `make t16` kasuje i nadpisuje migawkę dowodów.** Skrypt `eksperyment_t16.sh` zapisuje do
> `evidence/etap-4/` i najpierw usuwa pliki T16 (`zrzut-t16-*.txt`, `konsola-t16.txt`, `logi-*.txt`,
> `zapory-v1.txt`, nagrania `.pcap`). Katalog jest zamrożoną migawką sprzed korekty (commit `2539592`),
> którą cytuje [sprawozdanie Etapu 4](../sprawozdania/etap-4.md), a odświeżenie dowodów to zadanie T34.
> Do tego czasu nie uruchamiaj `make t16` w obecnym commicie ani na gałęzi roboczej bez kopii katalogu;
> odtworzenie dawnego stanu: `git switch --detach 2539592 && make t16`.
