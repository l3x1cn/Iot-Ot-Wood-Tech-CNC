# Scenariusz demo na obronę (T24)

Pokaz idzie na obrazach, które przeszły CI i zostały opublikowane w GHCR z podpisem cosign (T33), a nie na obrazach
budowanych w dniu obrony. Budowanie zależy od apt, PyPI i rejestrów obrazów bazowych, a każde z nich może akurat
nie działać. Wszystkie kroki to cele `make`, więc ten sam scenariusz przechodzi jako próba generalna w workflow
[`demo.yml`](../.github/workflows/demo.yml) na czystej maszynie runnera GitHub.

## Wersja do pokazu

Pokazujemy tag `v1.0.0`, ustawiony na commicie z `main` po scaleniu wszystkich zadań. Push tagu uruchamia w CI job
`publikacja`: obrazy `sim`, `router`, `atakujacy` i `bramka` dostają alias `v1.0.0` i podpis cosign z tożsamością
workflow `ci.yml` z tagu. Tagi `v*` chroni ruleset ([.github/rulesets/tagi.json](../.github/rulesets/tagi.json)),
więc tag zakłada właściciel repozytorium. Do czasu utworzenia tagu ten sam scenariusz działa z `WT_TAG=main`.

## Dzień przed obroną

Na maszynie do pokazu (Debian, 8 GB RAM, 4 CPU, Docker bez sudo, narzędzia z `mise.toml`):

```bash
make doctor
make pull WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0
make demo-weryfikuj WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0
make demo-paczka WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0
```

- `make pull` pobiera obrazy labu `v0`, `v1` i dashboardu (Loki, Alloy, Grafana).
- `make demo-weryfikuj` sprawdza `cosign verify` dla czterech obrazów labu z tagu demo, z tą samą tożsamością co
  [README](../README.md): tylko podpis złożony przez `ci.yml` z `main` albo z tagu `v*` tego repozytorium.
- `make demo-paczka` zapisuje wszystkie obrazy (`docker save`) do `demo/obrazy-v1.0.0.tar` (plan B, poza Gitem).
  Paczkę kopiujemy też na pendrive.

Próba generalna na czystej maszynie: `gh workflow run demo.yml -f tag=v1.0.0`. Workflow sprawdza podpisy, pobiera
obrazy, stawia oba laby z `BUDUJ=nie` i uruchamia `make test-v0` i `make test-v1`, czyli wszystkie testy pokazywane
niżej. Zielony przebieg tego workflow to dowód, że polecenia z tego dokumentu działają bez budowania.

## Scenariusz pokazu

Na początku w terminalu ustawiamy zmienne raz, żeby kolejne polecenia były krótkie:

```bash
export WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0 BUDUJ=nie
```

Czasy są orientacyjne, z przebiegów CI na runnerze GitHub (2 CPU); na maszynie labu bywają krótsze.

| Krok | Polecenie | Co pokazujemy | Czas |
|---|---|---|---|
| 1 | `make v0-up-atak` | lab `v0`: płaska sieć zakładu, przejęte biuro w tej samej sieci co obrabiarki i PLC | 1 min |
| 2 | `make test-tampering` | T16, pozycja A: podmiana G-code w locie z biura, obrabiarka wykonuje program o innym SHA-256 | 1 min |
| 3 | `make test-odpylanie` | T26, pozycja A: zapis cewki PLC z biura wyłącza odpylanie, pył przekracza próg alarmu | 2 min |
| 4 | `make v0-down` | koniec `v0` | 10 s |
| 5 | `make v1-up-atak` | lab `v1`: strefy Z1–Z8, dwie zapory, IDMZ, TLS i ACL na brokerach, podpis G-code | 1 min |
| 6 | `make t27-up` | dashboard bezpieczeństwa na `http://127.0.0.1:3000` (z Windowsa przez `ssh -L 3000:127.0.0.1:3000`) | 1 min |
| 7 | `make test-tampering-v1` | T16, pozycje B i C: z biura brak drogi do OT, z wnętrza Z1 obrabiarka odrzuca program bez podpisu | 2 min |
| 8 | `make test-odpylanie-v1` | T26, pozycje B i C: z biura brak drogi do PLC, z panelu HMI zapis przechodzi (ryzyko rezydualne) | 3 min |
| 9 | `make test-hmi` | T35: legalne sterowanie z panelu HMI w Z3 i odmowa z innych stref | 2 min |
| 10 | `make t27-esp32` | T21: alarmy detektora anomalii ESP32 (powtórka logu UART) pojawiają się na dashboardzie | 30 s |
| 11 | dashboard w przeglądarce | panele z ostatniej godziny: `program_odrzucony` (krok 7), odrzucenia zapór, alarmy ESP32 | 2 min |
| 12 | `make t27-down v1-down` | koniec pokazu | 10 s |

Całość trwa około 15 minut. Gdy czasu jest mniej, pomijamy kroki 3 i 9, a wyniki T26 i T35 pokazujemy z dowodów
w repozytorium ([T26](eksperymenty/t26-odpylanie.md), [lab/README.md](../lab/README.md)).

Pełne wersje poleceń z kroków 1 i 5 bez `export`, na przykład do skopiowania z tej strony:

```bash
make v0-up-atak BUDUJ=nie WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0
make v1-up BUDUJ=nie WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0
make v1-up-atak BUDUJ=nie WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=v1.0.0
```

`make v1-up` stawia sam zakład bez kontenerów atakującego, gdyby trzeba było pokazać tylko działającą
produkcję.

## Plan B: brak sieci albo rejestru

Gdy w sali nie ma internetu albo GHCR nie odpowiada, obrazy wczytujemy z paczki zrobionej dzień wcześniej:

```bash
make demo-wczytaj WT_TAG=v1.0.0
```

`docker load` przywraca obrazy z tymi samymi nazwami i tagami, więc dalej idzie zwykły scenariusz z `BUDUJ=nie`.
Paczka nie zawiera podpisów, dlatego `make demo-weryfikuj` robimy dzień wcześniej, kiedy rejestr jest dostępny.

## Plan C: brak maszyny labu

Gdy maszyna do pokazu nie działa, pokazujemy wyniki z repozytorium: zielony przebieg workflow `demo.yml` dla tagu
demo (logi testów w artefakcie `demo-v1.0.0`), dowody Etapu 4 w [evidence/etap-4/](../evidence/etap-4/README.md),
dowody po korekcie w [evidence/etap-4/po-korekcie/](../evidence/etap-4/po-korekcie/README.md) i dashboard opisany w
[docs/dashboard.md](dashboard.md).
