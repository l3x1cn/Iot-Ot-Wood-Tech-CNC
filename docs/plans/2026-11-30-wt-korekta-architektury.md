# Korekta architektury labu Wood-Tech CNC i CI/CD

## Kontekst

Przegląd repozytorium wykazał błędne założenia: lab nie jest odizolowany od hosta (sieci `v1` nie są `internal`, choć wymaga tego `docs/architektura/strefy-i-conduity.md`, a most każdej sieci Dockera, także `internal`, ma adres hosta), IDMZ otwiera połączenia do OT (kanał C07), główna kontrola scenariusza KP01 (integralność G-code) nie ma zadania, T16 zamknięto bez dowodów w `evidence/etap-4/`, PKI nie spełnia RFC 5280, bramka Node-RED działa jako root, a reguła `log` nftables w kontenerze niczego nie zapisuje. Do tego testy przechodzą fałszywie, CI nie ma bramek jakości ani publikacji, a issues są zbyt ogólne. Stan końcowy: `v1` realizuje własny projekt (podpis G-code i HTTPS na F04/C01, C07 jako push do brokera A18 w IDMZ, PKI zgodne z RFC 5280, bramka bez roota), lab nie widzi hosta, gotowość labu wynika z healthchecków, testy wiążą konfigurację labu z dokumentacją bez fałszywych zaliczeń, CI ma bramki jakości i publikuje podpisane obrazy do GHCR, a backlog ma szczegółowe issues. Właściciel repo wybrał pełną korektę `v1`, publikację obrazów do GHCR i zmiany w GitHubie (issues, ruleset) przez `gh`.

Cała praca idzie na jednej gałęzi `t28-korekta-architektury-i-cicd`; jeden PR zamyka T28–T33, bo zmiany są współzależne (np. KO11 wymaga PKI z T29). Teksty w repo (kod, komentarze, dokumenty, commity) piszemy po polsku, jak dotąd. Lokalny demon Dockera nie jest wymagany: testy e2e sprawdza CI na PR (sekcja „Verification”).

## Kontrakt (nazwy i wartości wspólne dla zadań)

| Element | Wartość |
|---|---|
| Nowe issues | T28 izolacja i platforma labu, T29 PKI, T30 KP01 (podpis G-code, HTTPS), T31 C07 jako push i bramka bez roota, T32 architektura testów, T33 CI/CD i proces, T34 dowody T16, T35 symulator HMI A10 (rozszerzenie), T36 mikrosegmentacja Z1 / KP06 (rozszerzenie) |
| Nowe aktywo | A18: broker MQTT w IDMZ, usługa `broker-idmz`, 10.10.35.14, strefa Z5, MQTT po TLS na 8883 |
| Kontener testowy | `sonda-z5`: obraz `atakujacy`, profil `atak`, 10.10.35.66 w Z5, `BRAMA=10.10.35.254` |
| C01 w `v1` | HTTPS 8443/tcp z podpisem programu (w `v0` bez zmian: HTTP 8080) |
| F04 w `v1` | HTTPS 443: `https://serwer/projekty/<plik>` i `https://serwer/podpisy/<plik>.sig` |
| C07 | A14 (10.10.30.14) otwiera połączenie do A18 (10.10.35.14:8883); most mosquitto `connection idmz`, `remote_clientid broker-lokalny-most`, konto `most-a14`, tematy `wood-tech/hala1/+/telemetria` i `wood-tech/hala1/odpylanie/stan` w kierunku `out` |
| Konta MQTT `v1` | A14 (`secrets/passwd`): `cnc-1`, `cnc-2`, `plc-odpylanie`; A18 (`secrets/idmz_passwd`): `most-a14` (zapis), `bramka` (odczyt); A09 (`secrets/chmura_passwd`): `bramka`, `chmura-monitor` |
| `lab/v1/secrets/` | `accounts.env`, `<konto>.env` (`MQTT_USER`, `MQTT_PASSWORD`), `passwd`, `idmz_passwd`, `chmura_passwd`, `most-a14.conf`, `podpis/gcode-wydanie.key` (0600), `podpis/gcode-wydanie.pub` (0644), `podpis/podpisy/<plik>.sig` |
| `lab/v1/certs/` | `ca/ca.crt`, `ca/ca.key` (0600), `ca/WERSJA` (treść `2`), `<nazwa>/{<nazwa>.crt,<nazwa>.key,ca.crt}` dla `broker-lokalny` 10.10.30.14, `chmura-mqtt` 203.0.113.10, `broker-idmz` 10.10.35.14, `serwer` 10.10.30.31, `cnc-1` 10.10.11.11, `cnc-2` 10.10.11.12 (SAN: `DNS:<nazwa>`, `IP:<adres>`) |
| Zmienne symulatorów | CNC: `HTTP_PORT`, `HTTP_TLS_CERT`, `HTTP_TLS_KEY`, `GCODE_KLUCZ_PUBLICZNY`; CAD: `SERWER_URL`, `PODPISY_URL`, `CNC_SCHEMAT` (domyślnie `http`), `CNC_PORT` (domyślnie `8080`), `TLS_CA`; zdrowie: `ZDROWIE_PLIK` (domyślnie `/tmp/wtsim-zdrowie`), `ZDROWIE_MAX_WIEK` (domyślnie `5`) |
| Zdarzenia logów JSON | CNC: `program_wczytany` (z polem `podpis: "ok"`, gdy podpis jest wymagany), `program_odrzucony` (`nadawca`, `nazwa`, `sha256`, `powod`: `brak_podpisu` albo `zly_podpis`), `blad_polaczenia` (`nadawca`, `blad`); CAD: `program_wyslany` (z polem `podpis: true`, gdy ustawiono `PODPISY_URL`), `blad_wysylki` |
| Odpowiedź CNC na odrzucenie | HTTP 403, JSON `{"blad": "podpis", "powod": "<powod>"}` |
| Obrazy | `${WT_REJESTR:-wood-tech}/{sim,router,atakujacy,bramka}:${WT_TAG:-dev}`; publikacja: `ghcr.io/l3x1cn/iot-ot-wood-tech-cnc/<obraz>` |
| Cele i zmienne make | nowe cele `obrazy`, `pull`, `v1-podpisy`, `test-v0`, `test-v1`, `trivy-obrazy`, `obrazy-publikuj`, `gh-ruleset`; zmienne `WT_REJESTR`, `WT_TAG`, `WT_CACHE` (`gha` w CI), `WT_ATTEST` (`tak` przy publikacji), `BUDUJ` (`tak`/`nie`) |
| Markery pytest | `v0`, `v1` (nadaje `tests/security/conftest.py` według użytej fixture), `security`, `segmentacja`, `pki`, `acl`, `bramka`, `tampering`, `izolacja`, `podpis` |
| `docs/bezpieczenstwo.md` | KO11: podpis G-code i TLS na F04/C01 (T30); KO12: C07 jako push, z IDMZ żadnego nowego połączenia do OT (T31); KP01 usunięte (wdrożone jako KO11); KP06: mikrosegmentacja Z1 (T36); ZG41: przejęty A18 |
| Wymagany check w rulesecie `main` | `ci-ok` |

## Approach

Zadania wykonuj w kolejności numerów. Po każdym zadaniu `make lint unit` jest zielony (testy e2e z `tests/security` nie są częścią `make unit`; sprawdza je CI na PR).

### Task 1: Proces na GitHubie: gałąź, szablony, nowe i przepisane issues
**Commit:** chore(T33): szablony issue i PR z Definition of Done oraz CODEOWNERS

**Files:**
- Create: `.github/ISSUE_TEMPLATE/zadanie.yml`
- Create: `.github/ISSUE_TEMPLATE/config.yml`
- Create: `.github/pull_request_template.md`
- Create: `.github/CODEOWNERS`

1. Z aktualnego `main`: `git switch -c t28-korekta-architektury-i-cicd`. Wszystkie zadania tego planu commitują na tę gałąź.
2. Utwórz `.github/ISSUE_TEMPLATE/zadanie.yml`:

```yaml
name: Zadanie (Txx)
description: Jedno zadanie backlogu = jeden PR. Kryteria muszą być sprawdzalne poleceniem albo testem.
title: "Txx · "
body:
  - type: textarea
    id: cel
    attributes:
      label: Cel
      description: Stan końcowy i po co (1–3 zdania).
    validations:
      required: true
  - type: textarea
    id: kontekst
    attributes:
      label: Kontekst i założenia
      description: Z czego wynika zadanie (dokumenty, ZGxx, KOxx/KPxx) i które założenia mogą okazać się błędne (jak je sprawdzimy).
  - type: textarea
    id: zakres
    attributes:
      label: Zakres
      description: Pliki i elementy labu, które się zmienią.
    validations:
      required: true
  - type: textarea
    id: poza-zakresem
    attributes:
      label: Poza zakresem
  - type: textarea
    id: kryteria
    attributes:
      label: Kryteria akceptacji
      description: "Każde kryterium: polecenie (make …) albo test (plik.py::test) i oczekiwany wynik; przypadek negatywny (odmowa) i pozytywny (dozwolony kanał działa)."
      value: |
        - [ ] 
    validations:
      required: true
  - type: textarea
    id: dowody
    attributes:
      label: Dowody
      description: Ścieżki w evidence/ i docs/, które PR doda albo zaktualizuje.
  - type: textarea
    id: zalezy-od
    attributes:
      label: Zależy od
      description: "#numer (Txx)"
  - type: checkboxes
    id: dod
    attributes:
      label: Definition of Done
      options:
        - label: CI zielone (check `ci-ok`), z e2e dla zmian w labie
        - label: Tabele w docs/ zgodne z labem (testy tests/dokumentacja)
        - label: Dowody w evidence/ są w repozytorium i opisane w README katalogu
        - label: docs/backlog.md i tabela „Status projektu” w README zaktualizowane
```

3. `.github/ISSUE_TEMPLATE/config.yml` zawiera jeden wiersz `blank_issues_enabled: false`.
4. `.github/pull_request_template.md`:

```markdown
## Co i dlaczego

Closes #

## Jak sprawdzone

- [ ] `make lint unit gitleaks trivy-config`
- [ ] zmiany w labie: `make v0-up-atak test-v0` i `make v1-up-atak test-v1` albo zielone `e2e-v0` i `e2e-v1`
- [ ] przypadek negatywny (odmowa) i pozytywny (dozwolony kanał działa)

## Dowody i dokumentacja

- [ ] nowe pliki w `evidence/` opisane w README katalogu
- [ ] tabele w `docs/` zgodne z labem
```

5. `.github/CODEOWNERS`:

```text
# Automatyczna prośba o review zmian w labie, CI i narzędziach (review nie jest wymagane rulesetem).
/lab/ @l3x1cn
/.github/ @l3x1cn
/Makefile @l3x1cn
/mise.toml @l3x1cn
/docker-bake.hcl @l3x1cn
```

6. Utwórz issues T28–T36 w tej kolejności: `gh issue create --repo l3x1cn/Iot-Ot-Wood-Tech-CNC --title "<tytuł>" --label <etykieta> [--label …] --milestone "<milestone>" --body-file <plik tymczasowy poza repo>`. Treść każdego issue ma nagłówki drugiego poziomu w kolejności: Cel, Kontekst i założenia, Zakres, Poza zakresem, Kryteria akceptacji (lista `- [ ] …`), Dowody, Zależy od (`#numer (Txx)` albo `—`), Definition of Done (cztery pola wyboru z formularza z kroku 2). Tytuły mają separator ` · ` jak istniejące issues. Po utworzeniu zapisz numery (`gh issue list --repo l3x1cn/Iot-Ot-Wood-Tech-CNC --search "<Txx> in:title" --json number,title`); kroki 7–8 i Zadanie 10 wpisują je jako `#numer`. Pole „Zależy od” poniżej podaje Txx — wpisz `#numer (Txx)`. Milestone `Etap 4 · Zagrożenia i incydent`, o ile nie podano inaczej.

   - **T28 · Izolacja labu od hosta i platforma labu** (`lab`, `bezpieczenstwo`). Cel: lab nie ma dostępu do hosta ani internetu, także po zmianie trasy w kontenerze z `NET_ADMIN`; gotowość z healthchecków; obrazy jednym poleceniem z przypiętych źródeł. Kontekst: ryzyko 2 karty projektu zakłada sieci bez dostępu do hosta, a w `v1` żadna sieć nie jest `internal`; nawet sieć `internal` ma na moście adres hosta; CI czeka grepem logów; `compose down` trwa ok. 20 s (PID 1 ignoruje SIGTERM). Zakres: `inhibit_ipv4` na sieciach `v0`/`v1`, healthchecki i `up --wait`, `init`, `no-new-privileges`, `cap_drop`, `read_only`, `docker-bake.hcl`, obraz sim z `uv.lock`, digesty, `lab/wspolne/projekty`. Poza zakresem: kanały i kontrole `v1` (T29–T31). Kryteria: `pytest tests/security -m izolacja` zielone na `v0` i `v1` (mosty bez IPv4; brama `.1` nie odpowiada na ping, interfejs zapory `.254` odpowiada); `make v1-up-atak` kończy się po `healthy` `cnc-*` i `plc-odpylanie`; CI bez kroków czekających na logi; `make v*-down` poniżej 10 s. Dowody: JUnit w artefaktach `e2e-v0`/`e2e-v1`. Zależy od: —.
   - **T29 · PKI labu zgodne z RFC 5280** (`lab`, `bezpieczenstwo`). Cel: certyfikaty przechodzą ścisłą weryfikację Pythona 3.13, a klucz CA czyta tylko właściciel. Kontekst: CA bez `keyUsage` i SKI, certyfikaty bez AKI, klucz CA 644; `ssl.create_default_context()` w Pythonie 3.13 (`VERIFY_X509_STRICT`) odrzuca taki łańcuch, a paho tego nie widzi, bo tworzy własny kontekst. Zakres: rozszerzenia CA i certyfikatów serwerowych, `ca/WERSJA`, nowe certyfikaty `broker-idmz`, `serwer`, `cnc-1`, `cnc-2`. Poza zakresem: mTLS (T25), CRL. Kryteria: `tests/pki/test_gen_certs.py` w `make unit`; `ca.key` 0600; ponowne uruchomienie nie zmienia CA; brak `ca/WERSJA` odtwarza PKI. Zależy od: —.
   - **T30 · KP01: podpis programów G-code i HTTPS na F04 i C01** (`lab`, `bezpieczenstwo`). Cel: obrabiarka wykonuje tylko program podpisany przy wydaniu, a G-code jest szyfrowany w drodze serwer → CAD → CNC. Kontekst: karta obiecuje dla `v1` weryfikację integralności, SL-T wymaga FR3 = 3 w Z1 i Z4, T16 pokazało podmianę z wnętrza Z1 (ZG10); kryterium T16 obejmowało tylko pozycję z biura. Zakres: `wtsim/podpis.py` (Ed25519 nad nazwą i treścią), weryfikacja w `wtsim/cnc.py` (403, `program_odrzucony`), HTTPS na CNC (8443) i serwerze (443), nagłówek `X-Podpis` z CAD, `make v1-podpisy`, KO11. Poza zakresem: powiązanie podpisu z maszyną i ochrona przed powtórzeniem (ryzyko szczątkowe). Kryteria: `test_v1_podpis.py` (bez podpisu i zmieniony program → 403 i `program_odrzucony`, poprawny → wczytany); `test_v1_tampering.py::test_podmiana_z_wnetrza_z1_nie_przechodzi`; `test_cad_wysyla_gcode_na_obrabiarki` po HTTPS; ZG10 w `v1` niskie z KO11. Dowody: przez T34. Zależy od: T29.
   - **T31 · C07 jako push: broker A18 w IDMZ, bramka bez roota** (`lab`, `bezpieczenstwo`). Cel: żadne połączenie nie jest otwierane z IDMZ do OT; A14 wypycha dane do A18, skąd czyta je bramka. Kontekst: fw-ot przepuszcza nowe połączenia `10.10.35.15 → 10.10.30.14:8883`; NIST SP 800-82 i wzorce IDMZ zalecają, by połączenie otwierała strefa bardziej zaufana; bramka działa jako root z `NET_ADMIN`. Zakres: `broker-idmz`, most mosquitto (konto `most-a14`, kierunek `out`), reguła fw-ot A14 → A18, bramka czyta A18, obraz `lab/obrazy/bramka` z `su-exec`, `sonda-z5`, KO12. Poza zakresem: pola wysyłane do chmury. Kryteria: `test_idmz_nie_otwiera_polaczen_do_ot`, `test_a14_wypycha_dane_do_idmz`, `test_v1_bramka.py` (z `test_bramka_dziala_bez_roota`), `test_v1_acl.py`, `test_strefy.py::test_z_idmz_nie_otwiera_sie_polaczenie_do_ot`. Zależy od: T29.
   - **T32 · Architektura testów: spójność lab ↔ dokumentacja, testy bez fałszywych zaliczeń** (`ci`). Cel: testy wiążą konfigurację labu z dokumentacją i nie przechodzą fałszywie. Kontekst: nic nie czyta `lab/v1/compose.yaml` ani reguł nftables; siedem kopii parsera Markdown; testy negatywne zaliczają brak narzędzia; sondy MQTT nie odróżniają odmowy od awarii; `make unit` akceptuje brak testów. Zakres: `tests/pomocnicze/`, `test_lab_v1.py`, `tests/security/sondy/`, markery `v0`/`v1`, szersze reguły ruff. Kryteria: zmiana adresu albo reguły w labie bez zmiany tabel stref daje czerwony `make unit`; testy negatywne sprawdzają konkretny wynik sondy i mają kontrolę pozytywną; `make unit` bez testów kończy się błędem. Zależy od: —.
   - **T33 · CI/CD: bramki jakości, ruleset, obrazy w GHCR** (`ci`). Cel: te same bramki lokalnie i w CI, chroniony `main`, publikowane i podpisane obrazy. Kontekst: `main` bez ochrony (po merge T09 był czerwony), brak `concurrency`, filtrów ścieżek, skanu obrazów i lintów; nic nie jest publikowane; Dependabot pomija obrazy z compose. Zakres: `ci.yml` (filtr, obrazy z cache, `trivy image`, e2e, `ci-ok`, publikacja z SBOM, provenance i cosign), `dowody.yml`, lintery, pre-commit z ruff, Dependabot dla compose, ruleset, szablony issue i PR, CODEOWNERS. Kryteria: ruleset wymaga `ci-ok` i zabrania force-push oraz usuwania; PR tylko z `docs/` pomija e2e przy zielonym `ci-ok`; push na `main` publikuje cztery obrazy z tagiem `main`, a `cosign verify` przechodzi; `make lint` obejmuje Pythona, skrypty, Dockerfile i workflow. Zależy od: T28.
   - **T34 · Dowody T16 w `evidence/etap-4`** (`bezpieczenstwo`). Cel: pliki z `evidence/etap-4/README.md` są w repozytorium i pokazują stan po KO11. Kontekst: T16 zamknięto z samym README; workflow `dowody` działa dopiero z `main`. Zakres: `gh workflow run dowody.yml -f cel=t16` (albo `make t16`), commit plików, test `tests/dokumentacja/test_dowody_etap_4.py` wzorem Etapu 3. Kryteria: każdy plik z tabeli „Pliki” istnieje i zawiera opisane fragmenty (test); `konsola-t16.txt` ma trzy wiersze `WYNIK` zgodne z tabelą pozycji. Zależy od: T30, T31, T33.
   - **T35 · Symulator panelu HMI A10 w strefie Z3** (`lab`, `rozszerzenie`; milestone `Rozszerzenia`). Cel: legalna ścieżka sterowania (N01, C05) istnieje w `v1` i ma testy pozytywne obok negatywnych. Kontekst: A10 jest poza symulacją, reguła C05 zakomentowana, komend nie publikuje żadne konto, więc testy `v1` nie mają kontroli pozytywnej sterowania (KO03, KO07), a T26 nie ma punktu odniesienia. Zakres: `wtsim/hmi.py` w Z3 (10.10.20.10), Modbus do A03 (C05), MQTT do A14 kontem `hmi` z zapisem `wood-tech/hala1/+/komenda` (C06), reguły fw-ot, ACL, testy. Kryteria: HMI zatrzymuje i uruchamia `cnc-1` (wpis `komenda_mqtt`), ta sama komenda z innych stref jest odrzucana; HMI zapisuje cewkę PLC, inne strefy nie mają połączenia z 502. Zależy od: T31.
   - **T36 · Mikrosegmentacja strefy Z1 (KP06)** (`lab`, `bezpieczenstwo`, `rozszerzenie`; milestone `Rozszerzenia`). Cel: przejęta obrabiarka nie dociera do usług drugiej. Kontekst: ruch w Z1 nie jest filtrowany (ZG25 średnie w `v1`), KO11 blokuje tylko wgranie programu. Zakres: osobne sieci obrabiarek za fw-ot albo reguły nftables na każdej obrabiarce; aktualizacja stref, kanałów i ZG25. Kryteria: z `atakujacy-z1` połączenia na 8443 obu obrabiarek kończą się TIMEOUT, a CAD nadal wysyła programy; ZG25 w `v1` niskie. Zależy od: T30.
   Pola „Poza zakresem” i „Dowody”, których wyżej nie podano, wypełnij `—`.
7. Przepisz treść otwartych issues T17–T27 (`gh issue edit <numer> --repo l3x1cn/Iot-Ot-Wood-Tech-CNC --body-file <plik>`; tytuły, etykiety i milestone'y bez zmian) w strukturze z kroku 6; pola „Poza zakresem” i „Dowody”, których nie podano, wypełnij `—`:
   - **#19 T17 · Logi incydentu.** Cel: ślady incydentu z całego labu w jednym miejscu, z osią czasu, jako wejście dla Etapu 5 i T27. Kontekst: reguła `log` nftables w przestrzeni nazw kontenera nic nie zapisuje bez `net.netfilter.nf_log_all_netns=1` na hoście (dziś są tylko liczniki, KO10); próby z biura do OT kończą się na fw-it brakiem trasy, przed łańcuchem `forward`. Zakres: NFLOG (`log group 1`) i `ulogd2` w obrazie routera (JSON na stdout); reguła w łańcuchu `prerouting` fw-it dla ruchu biura do 10.10.0.0/16; skrypt T16 zapisuje `docker compose logs --timestamps` usług `cad-stacja`, `cnc-1`, `cnc-2`, `broker-lokalny`, `broker-idmz`, `fw-ot`, `fw-it` do `evidence/etap-4/incydent/<usługa>.jsonl`; oś czasu `evidence/etap-4/os-czasu.md`. Kryteria: po `make t16` `fw-it.jsonl` ma wpis z 10.10.40.66 (pozycja B), a `cnc-1.jsonl` `program_odrzucony` albo `blad_polaczenia` (pozycja C); oś czasu łączy zdarzenia CAD, CNC i zapór w kolejności czasu; test `tests/dokumentacja/test_dowody_etap_4.py`. Zależy od: #18 (T16), T34.
   - **#20 T18 · Sprawozdanie Etapu 4.** Cel: sprawozdanie cząstkowe Etapu 4 według szablonu. Kontekst: model zagrożeń zmienił się po korekcie (KO11, KO12), więc sprawozdanie opisuje różnicę względem Etapu 3. Zakres: `docs/sprawozdania/etap-4.md` (STRIDE i podsumowanie ryzyk z linkiem do `docs/bezpieczenstwo.md`, trzy pozycje T16 z dowodami, logi T17, zmiany T29–T31), test `test_sprawozdanie_etap_4.py`, wiersz w README. Kryteria: wycinki są kopiami plików z `evidence/etap-4/` (test); liczby ryzyk zgodne z `docs/bezpieczenstwo.md` (test); link w „Status projektu”. Zależy od: #17 (T15), #18 (T16), #19 (T17), T30, T31, T34.
   - **#21 T19 · Dane prądu wrzeciona.** Cel: zbiory do Edge Impulse: treningowy (praca normalna) i testowy (normalna i anomalie) z etykietami. Kontekst: telemetria MQTT ma jedną próbkę na sekundę, a model prądu w `wtsim.cnc.Maszyna` liczy krok co 0,1 s; generator próbkuje model bezpośrednio. Zakres: generator offline na `Maszyna.krok(0.1)` z ustalonym ziarnem; legalne programy z `lab/wspolne/projekty/` (normalne) oraz zmieniony posuw, głębokość i przeciążenie (anomalie); CSV do importu w Edge Impulse; opis w `docs/edge-ai/dane.md`. Kryteria: `make dane` tworzy `data/trening.csv` i `data/test.csv` deterministycznie (ten sam skrót przy dwóch uruchomieniach); test: trening bez próbek ze zmienionych programów, podział po przebiegach programu, nie po próbkach; liczności opisane. Zależy od: #4 (T02).
   - **#22 T20 · Model TinyML w Edge Impulse.** Cel: model detekcji anomalii prądu w int8 z metrykami DR, FPR i opóźnienia detekcji. Kontekst: karta wymaga tych metryk, a model ma się zmieścić w ESP32 w QEMU (T21). Zakres: projekt Edge Impulse (ID i wersja w `docs/edge-ai/model.md`), int8, eksport C++ do `firmware/model/`, raport na zbiorze testowym T19 (macierz pomyłek, próg z uzasadnieniem). Kryteria: DR, FPR i opóźnienie liczone na `data/test.csv`; rozmiar modelu i tensor arena mieszczą się w ESP32; eksport w repo z wersją projektu. Zależy od: #21 (T19).
   - **#23 T21 · ESP32 w QEMU.** Cel: firmware z modelem na emulowanym ESP32 podnosi lokalny alarm bez chmury. Kontekst: ryzyko 3 karty (QEMU może nie obsłużyć modelu); A11 działa w Z1, C03 jest opcjonalny. Zakres: firmware ESP-IDF w przypiętej wersji obrazu `espressif/idf`, `qemu-system-xtensa -M esp32`, odtwarzanie próbek z `data/test.csv`, alarm w logu UART, job CI. Kryteria: alarm przy anomalii, brak alarmu przy pracy normalnej; działa z wyłączoną siecią QEMU; opóźnienie detekcji zmierzone. Dowody: log UART w `evidence/etap-5/`. Zależy od: #22 (T20).
   - **#24 T22 · Sprawozdanie Etapu 5.** Cel: sprawozdanie cząstkowe Etapu 5 według szablonu. Zakres: `docs/sprawozdania/etap-5.md`, test `test_sprawozdanie_etap_5.py` (linki, metryki zgodne z `docs/edge-ai/model.md`, wycinki zgodne z dowodami), wiersz w README. Kryteria: test przechodzi; link w „Status projektu”. Zależy od: #21 (T19), #22 (T20), #23 (T21).
   - **#25 T23 · Sprawozdanie końcowe.** Cel: jedno sprawozdanie ze sprawozdań cząstkowych, opisujące stan końcowy. Kontekst: sprawozdania Etapów 1–3 opisują stan sprzed korekty (T28–T33). Zakres: `docs/sprawozdanie-koncowe.md` ze streszczeniami etapów, sekcją „Zmiany po korekcie architektury” i ograniczeniami (izolacja Dockera to nie separacja fizyczna, brak HMI, powtórzenie podpisanego programu, Modbus bez uwierzytelnienia) z odnośnikami do ZG albo KP; test linków i liczb. Kryteria: test zgodności liczb ryzyk z `docs/bezpieczenstwo.md`; każde ograniczenie ma odnośnik do ZG albo KP. Zależy od: #9 (T07), #16 (T14), #20 (T18), #24 (T22).
   - **#26 T24 · Scenariusz demo.** Cel: powtarzalny pokaz na obronie na przetestowanych obrazach. Kontekst: budowanie w dniu obrony zależy od apt i PyPI; obrazy publikuje T33. Zakres: `docs/demo.md` (kolejność, `make pull` i `make v1-up BUDUJ=nie WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=<wersja>`, czas kroków, plan B przez `docker save`/`docker load`), tag `v1.0.0` przed obroną. Kryteria: polecenia przechodzą na czystej maszynie bez budowania; `cosign verify` dla obrazów z tagu demo przechodzi. Zależy od: #25 (T23), T33.
   - **#27 T25 · mTLS.** Cel: klienci MQTT uwierzytelniają się certyfikatami zamiast haseł. Kontekst: ZG33 (skradzione hasło) ma w `v1` ryzyko średnie; poprawne PKI daje T29. Zakres: certyfikaty klientów z CA labu dla `cnc-1`, `cnc-2`, `plc-odpylanie`, `most-a14`, `bramka`; `require_certificate true` i `use_identity_as_username true` na A14, A18 i A09; usunięcie haseł urządzeń; KP02 → KO. Kryteria: klient bez certyfikatu i z certyfikatem spoza CA odrzucony (test); certyfikat `cnc-1` nie publikuje w tematach `cnc-2` (test); ZG33 w `v1` niskie. Zależy od: T29.
   - **#28 T26 · Drugi scenariusz ataku: wyłączenie odpylania.** Cel: eksperyment, czy fałszywa komenda wyłączenia odpylania przechodzi w `v0` i `v1` (KP05). Kontekst: Modbus nie ma uwierzytelnienia; w `v1` PLC chroni tylko C05 z panelu HMI, którego w labie nie ma (T35). Zakres: trzy pozycje wzorem T16 (biuro `v0`, biuro `v1`, panel HMI w Z3 `v1`), skutek mierzony stężeniem pyłu, dowody w `evidence/etap-4/`, testy e2e. Kryteria: w `v0` zapis cewki z biura wyłącza wentylator, a pył przekracza próg (test); w `v1` połączenie z biura na 502 kończy się TIMEOUT (test); wynik pozycji HMI opisany z dowodem. Zależy od: #18 (T16), T35.
   - **#29 T27 · Dashboard bezpieczeństwa.** Cel: zdarzenia z brokerów, zapór, obrabiarek i detektora w jednym widoku. Kontekst: logi zbiera T17; dashboard nie otwiera połączeń do OT (zasada KO12), dane są do niego wypychane. Zakres: wybór narzędzia (Grafana z Loki albo Node-RED Dashboard) z uzasadnieniem w issue, dostarczanie zdarzeń bez połączeń ze strefy dashboardu do OT. Kryteria: widok pokazuje `program_odrzucony`, odrzucenia zapór (T17) i alarmy detektora (T21) z ostatniej godziny; fw-ot nie ma reguły otwierającej połączenie ze strefy dashboardu do OT. Zależy od: #19 (T17), #23 (T21).
8. Komentarz do #18 (T16): `gh issue comment 18 --repo l3x1cn/Iot-Ot-Wood-Tech-CNC --body "Przegląd: kryteria nie zostały spełnione w pełni. (1) evidence/etap-4/ ma tylko README — dowody: #<T34>. (2) Kryterium „w v1 atak się nie udaje” obejmowało tylko pozycję z biura; z wnętrza strefy Z1 podmiana nadal się udawała — kontrola integralności: #<T30>."` (z prawdziwymi numerami).

### Task 2: Symulatory: bicie serca, podpis G-code i HTTPS w CNC i CAD
**Commit:** feat(T30): podpis G-code, HTTPS i bicie serca w symulatorach

**Files:**
- Create: `lab/obrazy/sim/wtsim/zdrowie.py`
- Create: `lab/obrazy/sim/wtsim/podpis.py`
- Modify: `lab/obrazy/sim/wtsim/cnc.py`
- Modify: `lab/obrazy/sim/wtsim/cad.py`
- Modify: `lab/obrazy/sim/wtsim/plc.py`
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Test: `lab/obrazy/sim/tests/test_zdrowie.py`
- Test: `lab/obrazy/sim/tests/test_podpis.py`
- Test: `lab/obrazy/sim/tests/test_cnc_http.py`
- Delete: `lab/obrazy/sim/tests/test_zaleznosci.py`

Nowy kod ma przechodzić także `ruff check --select E,W,F,I,B,UP,SIM,RUF` (te reguły włącza Zadanie 4). `lab/obrazy/sim/requirements.txt` zostaje do Zadania 6, które przenosi obraz na `uv.lock`.

1. Zależności: w `pyproject.toml` dopisz do `dependencies` `"cryptography==50.0.2"`; komentarz nad listą zastąp wierszem `# Zależności obrazu symulatorów (lab/obrazy/sim): obraz instaluje je z uv.lock.`; uruchom `uv lock`. Usuń `lab/obrazy/sim/tests/test_zaleznosci.py` (porównywał `requirements.txt` z `pyproject.toml`; po Zadaniu 6 jedynym źródłem wersji jest `uv.lock`).
2. Najpierw testy (czerwone przed krokami 3–7):
   - `test_zdrowie.py`: po `zglos(True, plik)` funkcja `sprawdz(plik, 5)` daje `True`; po `os.utime(plik, (t - 10, t - 10))` daje `False`; brak pliku daje `False`; `zglos(False, plik)` usuwa plik i nie zgłasza błędu, gdy pliku nie ma.
   - `test_podpis.py` (klucz z `Ed25519PrivateKey.generate()`): podpis z `podpisz(k, "a.nc", b"G1 X1")` przechodzi `sprawdz(k.public_key(), "a.nc", b"G1 X1", p)`; zmieniona treść, inna nazwa, podpis `"!!"` (zły base64) i 64 losowe bajty w base64 dają `False`; `utworz_klucze(tmp)` zwraca `True`, a drugi raz `False` bez zmiany plików; klucz prywatny ma prawa `0o600`, publiczny `0o644`; `podpisz_katalog(klucz, projekty, wyjscie)` dla dwóch plików `*.nc` tworzy dwa pliki `<nazwa>.sig` i każdy przechodzi `sprawdz`.
   - `test_cnc_http.py`: fixture startuje `SerwerHttp(("127.0.0.1", 0), obsluga)` w wątku (`serve_forever`, na końcu `shutdown()`), `monkeypatch.setattr(cnc, "MASZYNA", Maszyna())`; `obsluga` to podklasa `Http` z ustawionym `klucz`. Żądania przez `urllib.request` z nagłówkiem `X-Program: blat.nc`: bez `X-Podpis` → 403, ciało `{"blad": "podpis", "powod": "brak_podpisu"}`, `MASZYNA.nazwa is None`, w `capsys` wiersz z `"zdarzenie": "program_odrzucony"` i `"powod": "brak_podpisu"`; podpis innej treści → 403 i `"powod": "zly_podpis"`; poprawny podpis → 200, `MASZYNA.sha256` równe SHA-256 treści, w logu `"podpis": "ok"`; podklasa z `klucz = None` → program bez podpisu dostaje 200 (zachowanie `v0`).
3. `wtsim/zdrowie.py` (nowy; w repo nie ma odpowiednika):
   - `PLIK = Path(os.environ.get("ZDROWIE_PLIK", "/tmp/wtsim-zdrowie"))`, `MAX_WIEK = float(os.environ.get("ZDROWIE_MAX_WIEK", "5"))`;
   - `def zglos(gotowy: bool, plik: Path = PLIK) -> None` — `plik.touch()` albo `plik.unlink(missing_ok=True)`;
   - `def sprawdz(plik: Path = PLIK, max_wiek: float = MAX_WIEK) -> bool` — `time.time() - plik.stat().st_mtime <= max_wiek`; `FileNotFoundError` → `False`;
   - `def main() -> None` — `sys.exit(0 if sprawdz() else 1)`, plus `if __name__ == "__main__": main()` (healthcheck: `python -m wtsim.zdrowie`).
4. `wtsim/podpis.py` (nowy):
   - stałe `KONTEKST = b"wood-tech-gcode-v1"`, `KLUCZ = "gcode-wydanie.key"`, `PUBLICZNY = "gcode-wydanie.pub"`;
   - `def wiadomosc(nazwa: str, tresc: bytes) -> bytes` zwraca `KONTEKST + b"\n" + nazwa.encode() + b"\n" + tresc` (podpis jednego programu nie pasuje do innej nazwy ani treści);
   - `def podpisz(klucz: Ed25519PrivateKey, nazwa: str, tresc: bytes) -> str` — podpis `wiadomosc(...)` w base64 (ASCII);
   - `def sprawdz(klucz: Ed25519PublicKey, nazwa: str, tresc: bytes, podpis_b64: str) -> bool` — `base64.b64decode(podpis_b64, validate=True)`; `binascii.Error`, `ValueError` i `InvalidSignature` dają `False`;
   - `def wczytaj_publiczny(sciezka: Path) -> Ed25519PublicKey` i `def wczytaj_prywatny(sciezka: Path) -> Ed25519PrivateKey` (PEM; klucz innego typu → `TypeError`);
   - `def utworz_klucze(katalog: Path) -> bool` — gdy `katalog / KLUCZ` istnieje, zwraca `False`; inaczej tworzy katalog, zapisuje klucz prywatny (PKCS8 PEM bez szyfrowania) przez `os.open(..., os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` i publiczny (SubjectPublicKeyInfo PEM) z prawami `0o644`, zwraca `True`;
   - `def podpisz_katalog(klucz: Path, projekty: Path, wyjscie: Path) -> list[Path]` — `wyjscie.mkdir(parents=True, exist_ok=True)`; dla `sorted(projekty.glob("*.nc"))` zapisuje `wyjscie / f"{plik.name}.sig"` (base64 i `\n`, prawa `0o644`), nazwa w podpisie to `plik.name`; zwraca listę plików;
   - CLI `def main(argv: list[str] | None = None) -> int` (argparse, podkomendy): `klucz <katalog>` i `podpisz <klucz> <projekty> <wyjscie>`; wypisuje, co zrobiło; `if __name__ == "__main__": raise SystemExit(main())`.
5. `wtsim/cnc.py`:
   - `class Http`: atrybuty klasowe `klucz: Ed25519PublicKey | None = None` i `timeout = 10`; `setup()`: gdy `self.request` jest `ssl.SSLSocket`, najpierw `self.request.settimeout(self.timeout)` i `self.request.do_handshake()`, potem `super().setup()`;
   - `do_POST`: czyta surowe bajty (`Content-Length`), `nazwa = self.headers.get("X-Program")`; przy ustawionym `self.klucz`: brak `X-Podpis` → powód `brak_podpisu`; brak nazwy albo `podpis.sprawdz(...)` równe `False` → `zly_podpis`; przy odrzuceniu `log(CNC_ID, "program_odrzucony", nadawca=self.client_address[0], nazwa=nazwa, sha256=<SHA-256 surowych bajtów>, powod=...)`, odpowiedź 403 `{"blad": "podpis", "powod": ...}` i koniec (maszyna zostaje przy poprzednim programie); dalej jak dotąd (`MASZYNA.wczytaj(surowe.decode(errors="replace"), nazwa)`), a `program_wczytany` dostaje `podpis="ok"` tylko przy ustawionym kluczu;
   - `class SerwerHttp(ThreadingHTTPServer)`: `daemon_threads = True`; `handle_error(self, request, client_address)` loguje `blad_polaczenia` (`nadawca=client_address[0]`, `blad=repr(sys.exc_info()[1])`) zamiast śladu stosu;
   - `def utworz_serwer(port: int, cert: str | None = None, klucz_tls: str | None = None) -> SerwerHttp` — przy obu ścieżkach kontekst `ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)`, `minimum_version = ssl.TLSVersion.TLSv1_2`, `load_cert_chain(cert, klucz_tls)` i `serwer.socket = kontekst.wrap_socket(serwer.socket, server_side=True, do_handshake_on_connect=False)` (uścisk odbywa się w wątku obsługi, więc klient, który nic nie wysyła, nie blokuje `accept`);
   - `main()`: `Http.klucz = podpis.wczytaj_publiczny(Path(p))`, gdy ustawiono `GCODE_KLUCZ_PUBLICZNY`; serwer z `utworz_serwer(HTTP_PORT, os.environ.get("HTTP_TLS_CERT"), os.environ.get("HTTP_TLS_KEY"))`; zdarzenie `start` z polami `http_port`, `tls` (bool) i `podpis` (bool); w pętli co 10 kroków, po publikacji telemetrii, `zdrowie.zglos(klient.is_connected())`.
6. `wtsim/cad.py`: zmienne `PODPISY_URL` (opcjonalna), `CNC_SCHEMAT` (domyślnie `http`), `CNC_PORT` (domyślnie `8080`), `TLS_CA` (opcjonalna); `KONTEKST_TLS = ssl.create_default_context(cafile=TLS_CA) if TLS_CA else None`, przekazywany jako `context=` do każdego `urlopen`. Ciało pętli przenieś do `def wyslij(cnc: str, plik: str) -> None`: pobiera program; przy ustawionym `PODPISY_URL` pobiera `f"{PODPISY_URL}/{plik}.sig"` i wysyła nagłówek `X-Podpis` (treść po `.strip()`); adres `f"{CNC_SCHEMAT}://{cnc}:{CNC_PORT}/program"`; `program_wyslany` dostaje `podpis=True` tylko przy wysłanym podpisie; każdy `OSError` (także `HTTPError` 403 i błąd TLS) kończy się `blad_wysylki` jak dotąd. `main()` woła `wyslij` w dotychczasowym cyklu.
7. `wtsim/plc.py`: w pętli `proces`, po publikacji stanu, `zdrowie.zglos(klient.is_connected())`.
8. `make unit` i `make lint` są zielone.

### Task 3: Dokumenty pod testy spójności: migawka ACL z Etapu 3 i kolumna „W labie”
**Commit:** docs(T32): migawka ACL z Etapu 3 i kolumna „W labie” dla aktywów v1

**Files:**
- Create: `evidence/etap-3/acl-a14.txt`
- Create: `evidence/etap-3/acl-chmura.txt`
- Modify: `evidence/etap-3/README.md`
- Modify: `docs/architektura/strefy-i-conduity.md`

Sprawozdanie Etapu 3 (oddane prowadzącemu) ma się porównywać z migawką z dnia oddania, a nie z bieżącym labem, bo Zadanie 7 zmienia `lab/v1/mosquitto/acl`. Test z Zadania 4 potrzebuje mapowania aktywów `v1` na usługi compose.

1. `git show HEAD:lab/v1/mosquitto/acl > evidence/etap-3/acl-a14.txt` i `git show HEAD:lab/v1/mosquitto/chmura-acl > evidence/etap-3/acl-chmura.txt` (treść bez zmian; jest identyczna z blokami sekcji „Plik ACL” w `docs/sprawozdania/etap-3.md`).
2. `evidence/etap-3/README.md`: pod tytułem dodaj akapit: „Pliki z tego katalogu pokazują stan labu z dnia oddania sprawozdania Etapu 3 (commit `50e2e6b`, przed korektą architektury T28–T31). Obecny lab `v1` różni się od nich (HTTPS i podpis G-code, C07 jako push do A18), więc `make v1-analiza` daje dziś inne wyniki; dokładne odtworzenie: `git switch --detach 50e2e6b && make v1-analiza`.” W tabeli „Pliki” sekcji T13 dopisz na końcu dwa wiersze:

```text
| `acl-a14.txt` | plik ACL lokalnego brokera A14 z Etapu 3 (kopia `lab/v1/mosquitto/acl`, którą pokazuje sprawozdanie): konta urządzeń i bramki z odczytem | `user bramka`, `topic read wood-tech/hala1/+/telemetria` | — |
| `acl-chmura.txt` | plik ACL brokera w chmurze A09 z Etapu 3 (kopia `lab/v1/mosquitto/chmura-acl`): bramka pisze, klient chmury tylko czyta | `user chmura-monitor`, `topic write wood-tech/chmura/#` | — |
```

3. `docs/architektura/strefy-i-conduity.md`, tabela „Nowe i zmienione aktywa”: dodaj ostatnią kolumnę `W labie` z wartościami: A07 `` `fw-it` ``, A14 `` `broker-lokalny` ``, A15 `` `bramka` ``, A16 `` `fw-ot` ``, A17 `poza symulacją`.
4. `make unit` jest zielony (`test_dowody_etap_3.py` znajduje opisy nowych plików).

### Task 4: Testy dokumentacji: wspólny parser Markdown, spójność labu v1 z modelem stref, szersze reguły ruff
**Commit:** test(T32): wspólny parser Markdown, testy spójności labu v1 z modelem stref i szersze reguły ruff

**Files:**
- Create: `tests/pomocnicze/__init__.py`
- Create: `tests/pomocnicze/markdown.py`
- Create: `tests/dokumentacja/test_lab_v1.py`
- Modify: `tests/dokumentacja/test_bezpieczenstwo.py`
- Modify: `tests/dokumentacja/test_dowody_etap_3.py`
- Modify: `tests/dokumentacja/test_inwentaryzacja.py`
- Modify: `tests/dokumentacja/test_przeplywy.py`
- Modify: `tests/dokumentacja/test_sl_t.py`
- Modify: `tests/dokumentacja/test_sprawozdanie_etap_1_2.py`
- Modify: `tests/dokumentacja/test_sprawozdanie_etap_3.py`
- Modify: `tests/dokumentacja/test_strefy.py`
- Modify: `tests/security/test_v0_tampering.py`
- Modify: `tests/security/test_v1_bramka.py`
- Modify: `lab/obrazy/atakujacy/podmien_gcode.py`
- Modify: `lab/obrazy/sim/tests/test_plc.py`
- Modify: `pyproject.toml`
- Modify: `uv.lock`

1. `pyproject.toml`: `[dependency-groups] dev = ["pytest>=9.1.1", "pytest-timeout>=2.4.0", "pyyaml>=6.0.4"]`; w `[tool.pytest.ini_options]` `pythonpath = ["lab/obrazy/sim", "tests"]` i `timeout = 300`; w `[tool.ruff.lint]` `select = ["E", "W", "F", "I", "B", "UP", "SIM", "RUF"]` i `allowed-confusables = ["–"]`; uruchom `uv lock`.
2. `tests/pomocnicze/markdown.py` (obok pusty `__init__.py`) zastępuje siedem lokalnych kopii parsera: `KORZEN: Path` (`parents[2]` pliku); `sekcja(tekst, naglowek) -> str` (nagłówek z poziomem, np. `"## Strefy"`; tekst do następnego nagłówka tego samego albo wyższego poziomu; wiersze w blokach ``` nie są nagłówkami; brak nagłówka → `KeyError(f"{naglowek!r}: brak nagłówka")`); `tabele(tekst) -> list[list[dict[str, str]]]` (grupy sąsiednich wierszy `|`, kolumny z pierwszego, dane od trzeciego, `zip(..., strict=True)` — dziś żadna tabela nie ma złej liczby komórek); `tabela(plik, naglowek, ktora=0)`; `tabele_pod_kazdym(plik, naglowek) -> list[dict]` (pierwsza tabela pod każdym wystąpieniem nagłówka, wiersze połączone); `lista(tekst) -> list[str]` (przecinki, `strip()`, bez odwrotnych apostrofów, bez pustych i `—`); `strony(tekst) -> tuple[list[str], list[str]]` (`"A05 → A01, A02"` → `(["A05"], ["A01", "A02"])`); `bloki(tekst, jezyk="text") -> list[str]`; `diagram(plik) -> str` (pierwszy blok `mermaid`).
3. Przepnij moduły na helper (usuń lokalne `tabela`, `tabele`, `lista`, `sekcja`, `bloki`, `KORZEN`; nagłówki z `## `/`### `); reszta asercji bez zmian:
   - `test_bezpieczenstwo.py`: `PODSUMOWANIE_RYZYKA, PODSUMOWANIE_STRIDE = tabele(sekcja(DOK.read_text(encoding="utf-8"), "## Podsumowanie"))`; `test_podmiana_gcode_w_c01_prowadzi_do_t16` zastąp `test_podmiana_gcode_w_c01_jest_w_macierzy` (zagrożenia `F05`/`T` istnieją i mają `T0830` i `T0843`; przypięcie do `T16` i ryzyka ≠ niskie usuń, bo KO11 obniża ryzyko w Zadaniu 7), z odpowiednią zmianą punktu w docstringu;
   - `test_sl_t.py`: usuń `assert len(wiersz["Uzasadnienie"]) > 40`; `test_dowody_etap_3.py`: `PLIKI` z `tabele_pod_kazdym(KATALOG / "README.md", "### Pliki")`, usuń `assert len(opis["Co widać"]) > 40` (oba sprawdzają tylko długość tekstu);
   - `test_inwentaryzacja.py`: `wczytaj_compose()` przez `yaml.safe_load` (usługa → zbiór `ipv4_address` z mapy `networks`); usuń `test_parser_compose_widzi_lab`;
   - `test_przeplywy.py`: `set(lista(...))` tam, gdzie lokalna `lista` dawała zbiór; `strony` z helpera i `set(skad) | set(dokad)`; `DIAGRAM = diagram(DFD)`; `test_strefy.py`: `tabela`, `lista`, `strony`, `diagram` z helpera (`bez_gwiazdki`, `strefy_kanalu`, `poziom` zostają);
   - `test_sprawozdanie_etap_1_2.py`, `test_sprawozdanie_etap_3.py`: `sekcja`, `bloki`, `tabela` z helpera; `test_pliki_acl_zgodne_z_labem` → `test_pliki_acl_zgodne_z_dowodami` (bloki = `evidence/etap-3/acl-a14.txt` i `acl-chmura.txt` po `rstrip("\n")`), docstring odpowiednio.
4. `tests/dokumentacja/test_lab_v1.py` (nowy; dziś nic nie czyta `lab/v1/compose.yaml` ani reguł nftables). Wejścia: `lab/v1/compose.yaml` (`yaml.safe_load`), `lab/v1/fw-ot/nftables.nft`, `lab/v1/fw-it/nftables.nft` oraz tabele „Strefy”, „Zapory”, „Kanały” (pierwsza tabela) i „Nowe i zmienione aktywa” z `docs/architektura/strefy-i-conduity.md` i „Tabela aktywów” z `docs/architektura/inwentaryzacja-aktywow.md`.
   - Mapowania: strefa `Zn` ↔ sieć compose o nazwie z przedrostkiem `z<n>-`; strefy z `*` w kolumnie „Strefa” są poza symulacją i nie mają sieci; aktywo → usługa z kolumny „W labie” (wartość dokładnie `` `nazwa` ``; tabela nowych aktywów ma pierwszeństwo przed inwentaryzacją, np. A07 → `fw-it`); zapora `fw-ot`/`fw-it` → plik `lab/v1/<zapora>/nftables.nft`; ID kanałów z tabeli porównuj bez znacznika ` *` (np. `C11 *` → `C11`), a „bez `*`” znaczy, że ID w tabeli nie miało tego znacznika.
   - Reguły nftables: wiersz `ip saddr (\{[^}]*\}|\S+) ip daddr (\{[^}]*\}|\S+) tcp dport (\{[^}]*\}|\S+) ct state new accept`, poprzedzony komentarzem `# K<n> · C<nn>…` (ostatni taki komentarz wyznacza kanał reguły); wiersze zaczynające się od `#` nie są regułami (np. zakomentowane C05 i C10).
   - Testy: `test_kazda_strefa_ma_siec_z_podsiecia` (podsieć sieci = kolumna „Sieć v1”, compose nie ma innych sieci); `test_adresy_zapor_zgodne_z_tabela` (pary `Zn (adres)` z kolumny „Interfejsy” dla stref w symulacji = `ipv4_address` zapory w sieci strefy, bez innych interfejsów); `test_usluga_jest_aktywem_albo_ma_profil_atak` (każda usługa compose ma aktywo albo `profiles` zawiera `atak`); `test_adres_uslugi_w_podsieci_strefy` (adresy usług aktywów innych niż zapory leżą w podsieci strefy aktywa, `ipaddress`); `test_reguly_zapor_maja_kanal` (parametryzacja po `fw-ot`, `fw-it`: każdy kanał z reguł istnieje w tabeli „Kanały”); `test_kanal_bez_gwiazdki_ma_regule` (parametryzacja po kanałach bez `*`: reguła jest na zaporze conduitu kanału, zbiór `saddr` = adresy źródeł, `daddr` = adresy celów, porty = liczby z `(\d+)/tcp` w kolumnie „Protokół i port”).
5. Szersze reguły ruff: popraw zgłoszenia w `lab/obrazy/atakujacy/podmien_gcode.py` (dwa SIM105 → `contextlib.suppress(OSError)`), `lab/obrazy/sim/tests/test_plc.py` (I001), `tests/security/test_v0_tampering.py` (SIM105) i `tests/security/test_v1_bramka.py` (SIM300) oraz w modułach z kroku 3; potem `ruff format`. Jeśli `ruff check` wskaże inny plik, popraw go w tym samym zadaniu.
6. `make lint unit` zielone. Sprawdzenie nowego testu: tymczasowa zmiana `tcp dport 8080` na `tcp dport 8081` w `lab/v1/fw-ot/nftables.nft` daje błąd `test_kanal_bez_gwiazdki_ma_regule[C01]`; przywróć plik.

### Task 5: Testy na labie: wspólne narzędzia, sondy, markery v0/v1, testy nowych kontroli
**Commit:** test(T32): testy e2e bez fałszywych zaliczeń, izolacja od hosta, podpis G-code i C07 jako push

**Files:**
- Create: `tests/pomocnicze/lab.py`
- Create: `tests/security/sondy/tcp.py`
- Create: `tests/security/sondy/mqtt_polaczenie.py`
- Create: `tests/security/sondy/modbus.py`
- Create: `tests/security/test_izolacja.py`
- Create: `tests/security/test_v1_podpis.py`
- Modify: `tests/security/conftest.py`
- Modify: `tests/security/test_v0_podatnosci.py`
- Modify: `tests/security/test_v0_tampering.py`
- Modify: `tests/security/test_v1_segmentacja.py`
- Modify: `tests/security/test_v1_tls.py`
- Modify: `tests/security/test_v1_acl.py`
- Modify: `tests/security/test_v1_bramka.py`
- Modify: `tests/security/test_v1_tampering.py`
- Modify: `pyproject.toml`

Testy e2e piszemy pod lab po Zadaniach 6–7 (adresy, konta i zdarzenia z sekcji „Kontrakt”); `make unit` ich nie zbiera, uruchamia je CI (`make test-v0`, `make test-v1`). Nazwy funkcji cytowane w kolumnie „Dowód” `docs/bezpieczenstwo.md` zostają.

1. `pyproject.toml`, `markers`: dopisz `v0` i `v1` („test na działającym labie; marker nadaje conftest”), `izolacja` („lab nie widzi hosta”), `podpis` („podpis wydania G-code i HTTPS na obrabiarkach v1, KO11”); opis `tampering`: „eksperyment T16; lab wybiera `-m "tampering and v0"` albo `and v1`”.
2. `tests/pomocnicze/lab.py` (zastępuje `Lab` z `conftest.py` i lokalne funkcje testów):
   - `KORZEN`, `PROGRAM = KORZEN / "lab/wspolne/projekty/blat-stolu.nc"`, `SONDY = KORZEN / "tests/security/sondy"`;
   - `class Lab`: `__init__(self, wersja: str)` z publicznym `self.compose`; `exec(self, usluga: str, *polecenie: str, timeout: int = 30, wejscie: str | None = None) -> subprocess.CompletedProcess[str]`; `logi(self, usluga: str) -> str` (`timeout=30`, `check=True`); `uruchomione(self) -> set[str]` (`ps --status running --services`);
   - `rekordy(lab, usluga, zdarzenie) -> list[dict]` (rekordy JSON z logów; zastępuje `rekordy_json` i `wczytane_skroty`); `czekaj_az(warunek: Callable[[], T], *, limit: float, okres: float = 2.0, opis: str) -> T` (pierwszy prawdziwy wynik albo `pytest.fail(opis)`); `sonda(nazwa) -> str`; `polacz_tcp(lab, usluga, host, port, *, python="python3", czas=5.0) -> str` (`<python> - <host> <port> <czas>` ze skryptem `sondy/tcp.py` na stdin, zwraca ostatni wiersz); `legalny_skrot() -> str` (SHA-256 `PROGRAM`);
   - `uruchom_podmiane(lab, usluga, *, ofiara_a, ofiara_b, port, czas) -> None` i `zatrzymaj_podmiane(lab, usluga) -> None`: polecenia uruchamiania i sprzątania narzędzia scenariusza T16 przenieś bez zmian z `test_v0_tampering.py`, dopisz `--port <port>`; po starcie `czekaj_az` (10 s, okres 1 s) na wiersz `[podmiana] AiTM na` w `/tmp/podmiana.log` kontenera, inaczej `pytest.fail` z treścią logu (dziś test w `v1` przechodzi, nawet gdy narzędzie nie wystartowało).
3. Sondy (skrypt na stdin, biblioteki z obrazów): `sondy/tcp.py <host> <port> [czas]` wypisuje `POLACZONO`, `ODRZUCONE` (`ConnectionRefusedError`), `NIEOSIAGALNY` (`EHOSTUNREACH`/`ENETUNREACH`), `TIMEOUT` (`TimeoutError`) albo `BLAD <errno>`; `sondy/mqtt_polaczenie.py <host> <port> <tak|nie> [<użytkownik> <hasło>]` (paho, TLS z CA `/certs/ca.crt` przy `tak`, uruchamiana w `cad-stacja` przez `python`) wypisuje `OK` (CONNACK 0), `ODMOWA` (CONNACK ≠ 0), `BRAK_CONNACK` (brak CONNACK w 6 s) albo `FAIL <błąd>`; `sondy/modbus.py <host> czytaj_rejestry | czytaj_cewke <n> | zapisz_cewke <n> <0|1>` (pymodbus z obrazu `atakujacy`, wywołania jak dziś w `test_v0_podatnosci.py`) wypisuje JSON trzech rejestrów, `True`/`False` albo `OK`, a bez połączenia `BRAK_POLACZENIA` z kodem 2.
4. `conftest.py`: fixture `v0`/`v1` przez `Lab.uruchomione()` (komunikaty jak dziś); `konto_mqtt` bez zmian; nowa `podpis_programu` (treść `lab/v1/secrets/podpis/podpisy/blat-stolu.nc.sig` bez białych znaków); `pytest_collection_modifyitems(config, items)` dodaje `pytest.mark.v0`, gdy `"v0" in item.fixturenames`, i analogicznie `v1`.
5. `test_v0_podatnosci.py`: `test_lab_nie_ma_wyjscia_do_internetu` — kod `curl` w `{6, 7, 28}`; Modbus przez `sondy/modbus.py`; wstrzyknięcie STOP w `finally` publikuje `START` dla `cnc-2`; zapis cewki w `finally` przywraca cewkę 1 na 1; oczekiwanie przez `czekaj_az`. `test_v0_tampering.py`: `uruchom_podmiane(v0, "biuro-pc", ofiara_a=CAD, ofiara_b=CNC_1, port=8080, czas=100)`, `rekordy`, asercje bez zmian.
6. `test_izolacja.py` (marker `izolacja`): `test_v0_mosty_bez_adresu_hosta(v0)` i `test_v1_mosty_bez_adresu_hosta(v1)` — `ip -4 -o addr show dev <most>` na hoście (`check=True`) bez `inet ` dla `wt0-zaklad`, `wt0-internet` oraz `wt1-z1`…`wt1-z6`, `wt1-internet`; `test_v0_host_nieosiagalny_z_labu(v0)` — z `biuro-pc` `ping -c 2 -W 2` do 10.10.0.1 i 203.0.113.1 daje kod 1, a `ping -c 1 -W 2 10.10.0.254` kod 0; `test_v1_host_nieosiagalny_z_labu(v1)` — z `biuro-pc` 10.10.40.1 → 1 i 10.10.40.254 → 0, z `atakujacy-z1` 10.10.11.1 → 1 i 10.10.11.254 → 0.
7. `test_v1_segmentacja.py` (stała `BROKER_IDMZ = "10.10.35.14"`): testy funkcjonalne przez `logi`, `rekordy`, `czekaj_az` (`test_cad_wysyla_gcode_na_obrabiarki`: 90 s na `program_wczytany` w `cnc-1` albo `cnc-2`). Segmentacja z biura: `polacz_tcp(v1, "biuro-pc", …)` w `{"TIMEOUT", "NIEOSIAGALNY"}` dla: CNC_1:8443 i :8080 (`…api_cnc…`), SERWER:443 i :80 (`…serwer_projektow…`), PLC:502 (`…modbus_plc…`), BROKER_LOKALNY:8883 i BROKER_IDMZ:8883 (`…lokalny_broker…`), CHMURA:8883 i :1883 (`…broker_w_chmurze…`). Nowe: `test_biuro_ma_internet_przez_k8` (`polacz_tcp(v1, "biuro-pc", CHMURA, 443) == "ODRZUCONE"`: K8 przepuszcza, na 443 nic nie słucha); `test_a14_wypycha_dane_do_idmz` (60 s na `as broker-lokalny-most` w `v1.logi("broker-idmz")`); `test_idmz_nie_otwiera_polaczen_do_ot` (`v1.exec("sonda-z5", "ip", "route", "replace", "10.10.0.0/16", "via", "10.10.35.253")` z kodem 0, więc ruch trafia na fw-ot; z `sonda-z5` do BROKER_LOKALNY:8883, SERWER:443, CNC_1:8443, PLC:502 → `TIMEOUT`, do BROKER_IDMZ:8883 → `POLACZONO`).
8. `test_v1_tls.py`: sonda `mqtt_polaczenie.py` (`cad-stacja`, konto `cnc-1`): TLS → `OK`, bez TLS na 8883 → `BRAK_CONNACK`.
9. `test_v1_acl.py` — klienci `mosquitto_sub`/`mosquitto_pub` w kontenerze `broker-lokalny`, CA `/mosquitto/certs/ca.crt`, A14 = 10.10.30.14, A18 = 10.10.35.14 (z A14 do A18 prowadzi C07): funkcje `subskrybuj(lab, host, konto, temat, okno=8) -> subprocess.Popen` (`docker compose … exec -T broker-lokalny mosquitto_sub -h <host> -p 8883 --cafile … -u … -P … -t <temat> -v -W <okno>`) i `opublikuj(lab, host, konto, temat, tresc)` (`mosquitto_pub … -q 1 -m <tresc>`); subskrypcja jest poprawna, gdy w stderr nie ma `error` ani `refused`. `test_broker_odrzuca_anonimowe` i `test_broker_odrzuca_zle_haslo`: sonda `mqtt_polaczenie.py` (z `cad-stacja` do A14) wypisuje dokładnie `ODMOWA`. `test_publikacja_tylko_wlasnych_tematow`: subskrypcja na A18 kontem `bramka` tematu `wood-tech/hala1/+/telemetria` (okno 10 s), po 2 s `cnc-1` publikuje na A14 `ACL-WLASNY-<uuid4>` we własnym temacie i `ACL-OBCY-<uuid4>` w temacie `cnc-2`: pierwszy znacznik jest w wyjściu, drugiego nie ma. `test_odczyt_tylko_wlasnych_tematow`: `wood-tech/hala1/cnc-2/telemetria` przez 8 s — na A14 kontem `cnc-1` puste, na A18 kontem `most-a14` puste, na A18 kontem `bramka` niepuste.
10. `test_v1_bramka.py`: `_sub` zwraca `CompletedProcess`; testy pozytywne wymagają kodu 0, `test_surowe_tematy_nie_wychodza_do_chmury` pustego wyjścia bez `error`/`refused` w stderr. Nowy `test_bramka_dziala_bez_roota`: `v1.exec("bramka", "sh", "-c", "stat -c %u /proc/$(pidof node)")` wypisuje `1000` (w kontenerze działa jeden proces `node`).
11. `test_v1_tampering.py`: `test_podmiana_z_biura_nie_przechodzi` przez `uruchom_podmiane(v1, "biuro-pc", ofiara_a=CAD, ofiara_b=CNC_1, port=8443, czas=45)`. Nowy `test_podmiana_z_wnetrza_z1_nie_przechodzi`: czeka 90 s na legalny program w `cnc-1`, zapamiętuje liczbę zdarzeń CAD z `cnc == "10.10.11.11"` (`program_wyslany` i `blad_wysylki`), uruchamia narzędzie w `atakujacy-z1` (`ofiara_a="10.10.11.254"`, `ofiara_b=CNC_1`, `port=8443`, `czas=45`), przez 42 s żaden `program_wczytany` dla `blat-stolu.nc` nie ma obcego SHA-256, w `finally` sprząta, a na końcu liczba zdarzeń CAD dla `cnc-1` jest większa (kontrola pozytywna). Docstring: pozycję C sprawdza teraz CI.
12. `test_v1_podpis.py` (marker `podpis`; z `atakujacy-z1` 10.10.11.66 do `cnc-1` w tej samej strefie): `wyslij_program(v1, tresc, podpis=None) -> tuple[int, str]` uruchamia `curl -sk -o /dev/null -w %{http_code} -m 10 -X POST -H "X-Program: blat-stolu.nc" [-H "X-Podpis: <podpis>"] --data-binary @- https://10.10.11.11:8443/program` z treścią na stdin. `test_cnc_odrzuca_program_bez_podpisu`: `403` i nowy `program_odrzucony` z `nadawca == "10.10.11.66"`, `powod == "brak_podpisu"` (`czekaj_az`, 10 s); `test_cnc_odrzuca_zmieniony_program(v1, podpis_programu)`: `PROGRAM` z `F3000` → `F9000` (asercja, że treść się różni) i legalny podpis → `403`, `zly_podpis`; `test_cnc_przyjmuje_program_z_poprawnym_podpisem(v1, podpis_programu)`: `200` i `program_wczytany` z `nadawca == "10.10.11.66"` i legalnym SHA-256 (kontrola pozytywna; pokazuje ryzyko powtórzenia); `test_cnc_wymaga_tls`: `curl -s -o /dev/null -w %{http_code} -m 5 http://10.10.11.11:8443/status` → `000` i kod ≠ 0.
13. `make lint` i `make unit` zielone.

### Task 6: Platforma labu: obrazy z docker-bake i uv.lock, izolacja od hosta, healthchecki, hardening
**Commit:** feat(T28): izolacja labu od hosta, healthchecki, hardening kontenerów i obrazy z docker-bake

**Files:**
- Create: `docker-bake.hcl`
- Create: `lab/obrazy/sim/Dockerfile.dockerignore`
- Create: `lab/obrazy/bramka/Dockerfile`
- Create: `lab/obrazy/bramka/start.sh`
- Create: `.trivyignore.yaml`
- Create: `lab/wspolne/projekty/blat-stolu.nc`
- Create: `lab/wspolne/projekty/front-szafki.nc`
- Modify: `lab/obrazy/sim/Dockerfile`
- Modify: `lab/obrazy/router/Dockerfile`
- Modify: `lab/obrazy/atakujacy/Dockerfile`
- Modify: `lab/v0/compose.yaml`
- Modify: `lab/v1/compose.yaml`
- Modify: `lab/v1/gen-secrets.sh`
- Modify: `Makefile`
- Modify: `scripts/analiza_v0.sh`
- Modify: `scripts/analiza_v1.sh`
- Modify: `scripts/eksperyment_t16.sh`
- Modify: `scripts/doctor.sh`
- Modify: `docs/karta-projektu.md`
- Modify: `docs/architektura/strefy-i-conduity.md`
- Modify: `lab/README.md`
- Modify: `README.md`
- Delete: `lab/obrazy/sim/requirements.txt`
- Delete: `.trivyignore`
- Delete: `lab/v0/serwer/projekty/blat-stolu.nc`
- Delete: `lab/v0/serwer/projekty/front-szafki.nc`

Digesty obrazów bazowych (rozwiązane 2026-11-30; dalej podbija je Dependabot): `python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7`, `ubuntu:26.04@sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db`, `ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490`, `eclipse-mosquitto:2.0.22@sha256:81a6193ae693942a3231cd3ac52875b02b7e3a19da671b2fb4b55cc874c5b279`, `nginx:1.28-alpine@sha256:a8b39bd9cf0f83869a2162827a0caf6137ddf759d50a171451b335cecc87d236`, `nodered/node-red:4.0.9@sha256:0b295b3a14c512548567ca99db631bc37b23bfc79fd009ee8248a610fafdb4b5`.

1. Wspólne projekty G-code: `git mv lab/v0/serwer/projekty lab/wspolne/projekty`; wolumen usługi `serwer` w obu compose: `../wspolne/projekty:/usr/share/nginx/html/projekty:ro` (dziś `v1` montuje katalog z `v0`); w `scripts/eksperyment_t16.sh` `LEGALNY` liczy skrót z `lab/wspolne/projekty/blat-stolu.nc`.
2. `docker-bake.hcl` w katalogu głównym: jedyna definicja budowania obrazów (compose przestaje budować):

```hcl
# Obrazy labu (T28): jedna definicja budowania dla make obrazy, CI i publikacji do GHCR.
# Zmienne z otoczenia: WT_REJESTR i WT_TAG (nazwy obrazów jak w compose), WT_CACHE=gha (cache GitHub
# Actions w CI), WT_ATTEST=tak (SBOM i provenance przy publikacji).
variable "WT_REJESTR" {
  default = "wood-tech"
}
variable "WT_TAG" {
  default = "dev"
}
variable "WT_CACHE" {
  default = ""
}
variable "WT_ATTEST" {
  default = ""
}

function "cache_z" {
  params = [nazwa]
  result = WT_CACHE == "gha" ? ["type=gha,scope=${nazwa}"] : []
}
function "cache_do" {
  params = [nazwa]
  result = WT_CACHE == "gha" ? ["type=gha,scope=${nazwa},mode=max"] : []
}

group "default" {
  targets = ["sim", "router", "atakujacy", "bramka"]
}

target "_wspolne" {
  labels = { "org.opencontainers.image.source" = "https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC" }
  attest = WT_ATTEST == "tak" ? ["type=sbom", "type=provenance,mode=max"] : []
}

target "sim" {
  inherits   = ["_wspolne"]
  context    = "."
  dockerfile = "lab/obrazy/sim/Dockerfile"
  tags       = ["${WT_REJESTR}/sim:${WT_TAG}"]
  cache-from = cache_z("sim")
  cache-to   = cache_do("sim")
}
```

   Cele `router`, `atakujacy` i `bramka` mają postać celu `sim`, ale `context = "lab/obrazy/<nazwa>"`, bez `dockerfile`, z tagiem `${WT_REJESTR}/<nazwa>:${WT_TAG}` i `cache_z("<nazwa>")`/`cache_do("<nazwa>")`.

3. Obraz sim z `uv.lock` (koniec ręcznej synchronizacji `requirements.txt` z `pyproject.toml`; usuń `lab/obrazy/sim/requirements.txt`). `lab/obrazy/sim/Dockerfile`:

```dockerfile
# Obraz symulatorów (CNC, PLC, stacja CAD). Kontekst budowania to katalog główny repo (docker-bake.hcl),
# bo zależności instaluje uv z uv.lock: jedno źródło wersji z pyproject.toml.
FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin sim
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    uv sync --frozen --no-dev --no-install-project --no-cache
COPY lab/obrazy/sim/wtsim ./wtsim
RUN python -m compileall -q wtsim
ENTRYPOINT ["python", "-m", "wtsim.brama"]
CMD ["python", "-m", "wtsim.cnc"]
```

   `lab/obrazy/sim/Dockerfile.dockerignore` (BuildKit czyta plik `<Dockerfile>.dockerignore` obok Dockerfile):

```text
# Kontekst obrazu sim to katalog główny repo: do budowania trafia tylko to, czego potrzebuje Dockerfile.
*
!pyproject.toml
!uv.lock
!lab/obrazy/sim/wtsim
**/__pycache__
```

4. `lab/obrazy/router/Dockerfile`: `FROM` z digestem `ubuntu:26.04@sha256:…` i przed `ENTRYPOINT`:

```dockerfile
# Zdrowy, gdy reguły zapory są wczytane (start.sh ładuje je przed pętlą oczekiwania).
HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=15 CMD ["nft", "list", "table", "inet", "filter"]
```

5. `lab/obrazy/atakujacy/Dockerfile`: tylko `FROM` z digestem `ubuntu:26.04@sha256:…`.
6. Bramka bez roota w procesie Node-RED. `lab/obrazy/bramka/Dockerfile`:

```dockerfile
# Bramka Node-RED A15 (IDMZ, T31): obraz Node-RED z su-exec. start.sh jako root ustawia trasy przez zapory
# labu, a Node-RED uruchamia jako node-red (UID 1000), więc w kontenerze nie działa proces roota.
FROM nodered/node-red:4.0.9@sha256:0b295b3a14c512548567ca99db631bc37b23bfc79fd009ee8248a610fafdb4b5
USER root
RUN apk add --no-cache su-exec
COPY --chmod=0755 start.sh /usr/local/bin/start-bramka.sh
ENTRYPOINT ["/usr/local/bin/start-bramka.sh"]
```

   `lab/obrazy/bramka/start.sh` (tryb pliku 755 w git):

```sh
#!/bin/sh
# Bramka Node-RED A15 (IDMZ): jako root ustawia trasy przez zapory labu (BRAMA: trasa domyślna,
# TRASY: pary "sieć=brama" oddzielone spacjami), potem jako node-red kopiuje konfigurację z /config
# (montowanej tylko do odczytu z lab/v1/bramka) i uruchamia Node-RED.
set -eu
if [ -n "${BRAMA:-}" ]; then
  ip route replace default via "$BRAMA"
fi
for trasa in ${TRASY:-}; do
  ip route replace "${trasa%%=*}" via "${trasa#*=}"
done
su-exec node-red mkdir -p /data/certs
su-exec node-red cp /config/flows.json /config/flows_cred.json /config/settings.js /data/
su-exec node-red cp /certs/ca.crt /data/certs/ca.crt
exec su-exec node-red node-red --userDir /data --settings /data/settings.js
```

7. Compose (`lab/v0/compose.yaml` i `lab/v1/compose.yaml`), te same reguły w obu plikach:
   - każda sieć dostaje w `driver_opts` `com.docker.network.bridge.inhibit_ipv4: "true"` (most bez adresu hosta; `internal: true` tego nie daje, bo most sieci `internal` ma adres hosta); `internal: true` sieci `internet` w `v0` zostaje;
   - usuń wszystkie klucze `build:`; `image: wood-tech/<obraz>:dev` zamień na `image: ${WT_REJESTR:-wood-tech}/<obraz>:${WT_TAG:-dev}`;
   - kotwica `x-sim`: `init: true`, `read_only: true`, `tmpfs: [/tmp]`, `security_opt: ["no-new-privileges:true"]`, `cap_drop: [ALL]`, `cap_add: [NET_ADMIN, SETUID, SETGID]` (NET_ADMIN do trasy, SETUID/SETGID do przejścia `wtsim.brama` na UID 10001);
   - nowa kotwica i healthcheck usług `cnc-1`, `cnc-2`, `plc-odpylanie` (`healthcheck: *zdrowie-sim`; `cad-stacja` nie ma healthchecka):

```yaml
x-zdrowie-sim: &zdrowie-sim
  test: ["CMD", "python", "-m", "wtsim.zdrowie"]
  interval: 2s
  timeout: 2s
  start_period: 10s
  retries: 30
```

   - `router` (`v0`), `fw-ot`, `fw-it` (`v1`): `cap_drop: [ALL]`, `cap_add: [NET_ADMIN, NET_RAW]`, `read_only: true`, `security_opt: ["no-new-privileges:true"]` (healthcheck pochodzi z obrazu);
   - `biuro-pc` i `atakujacy-z1`: `init: true`, `security_opt: ["no-new-privileges:true"]`;
   - `chmura-mqtt`, `broker-lokalny`, `serwer`: obraz z digestem z nagłówka zadania i `security_opt: ["no-new-privileges:true"]`;
   - `bramka` (`v1`): zamiast `image: nodered/node-red:4.0.9`, `user: "0:0"` i całego `entrypoint:` wpisz `image: ${WT_REJESTR:-wood-tech}/bramka:${WT_TAG:-dev}`, `init: true`, `security_opt: ["no-new-privileges:true"]`, `cap_drop: [ALL]`, `cap_add: [NET_ADMIN, SETUID, SETGID]`, `environment: { BRAMA: 10.10.35.254, TRASY: "10.10.30.0/24=10.10.35.253" }`; pozostałe klucze bez zmian; komentarz: root ustawia tylko trasy, Node-RED działa jako `node-red`;
   - komentarze nagłówkowe obu plików: mosty bez adresu hosta (`inhibit_ipv4`), więc host nie routuje ruchu labu, a kontenery nie widzą jego usług (w `v1` zamiast zdania „a Docker izoluje mosty…”).
8. `lab/v1/gen-secrets.sh`: `OBRAZ="eclipse-mosquitto:2.0.22@sha256:81a6193ae693942a3231cd3ac52875b02b7e3a19da671b2fb4b55cc874c5b279"`.
9. `Makefile`:
   - na początku (po `V1_USLUGI`):

```make
# Obrazy labu (docker-bake.hcl). WT_REJESTR i WT_TAG wybierają nazwy obrazów w compose i skryptach;
# BUDUJ=nie stawia lab z obrazów pobranych przez make pull (np. z GHCR), bez budowania.
WT_REJESTR ?= wood-tech
WT_TAG ?= dev
export WT_REJESTR WT_TAG
BUDUJ ?= tak
OBRAZY := sim router atakujacy bramka
ZBUDUJ := $(if $(filter tak,$(BUDUJ)),obrazy)
# up czeka na healthchecki (cnc, plc, zapory); usługa bez healthchecka jest gotowa, gdy działa.
UP := up -d --wait --wait-timeout 120
```

   - nowe cele: `obrazy:` → `docker buildx bake --load`; `pull: v1-passwd` → `$(V0) pull` i `$(V1) pull`; `test-v0` i `test-v1` jak `test-security`, ale `uv run --locked pytest tests/security -m v0 -v --junitxml=reports/junit-v0.xml` (dla `v1` marker `v1` i `junit-v1.xml`), z komentarzem „Wszystkie testy na działającym labie (joby e2e-v0 i e2e-v1); markery v0/v1 nadaje tests/security/conftest.py”;
   - `v0-up: $(ZBUDUJ)` z `$(V0) $(UP) cnc-1 cnc-2 plc-odpylanie serwer cad-stacja`; `v0-up-atak: $(ZBUDUJ)` z `$(V0) $(UP)`; `v1-up: v1-certs v1-passwd $(ZBUDUJ)` z `$(V1) $(UP) $(V1_USLUGI)`; `v1-up-atak: v1-certs v1-passwd $(ZBUDUJ)` z `$(V1) $(UP)` (koniec `--build`);
   - `test-tampering`: `uv run --locked pytest tests/security -m "tampering and v0" -v --junitxml=reports/junit-tampering.xml`; `test-tampering-v1`: `-m "tampering and v1"` i `junit-tampering-v1.xml` (koniec wyboru po ścieżce pliku);
   - `trivy-config`: oba wywołania `trivy config` dostają `--ignorefile .trivyignore.yaml`;
   - `NAGRYWARKA`: `docker run -d --rm --no-healthcheck --net host …`; w `v0-nagranie` i `v0-przeplywy` obraz `$(WT_REJESTR)/router:$(WT_TAG)` zamiast `wood-tech/router:dev`; `v0-nagranie: $(ZBUDUJ)`;
   - `.PHONY` i `help`: dopisz `obrazy`, `pull`, `test-v0`, `test-v1` (po jednym wierszu opisu w stylu istniejących, bez polskich znaków).
10. Skrypty `scripts/analiza_v0.sh`, `scripts/analiza_v1.sh`, `scripts/eksperyment_t16.sh`: na początku zmienne `OBRAZ_ROUTER="${WT_REJESTR:-wood-tech}/router:${WT_TAG:-dev}"` i `OBRAZ_ATAKUJACY="${WT_REJESTR:-wood-tech}/atakujacy:${WT_TAG:-dev}"` zamiast literałów `wood-tech/router:dev` i `wood-tech/atakujacy:dev`; każde `docker run` nagrywarki dostaje `--no-healthcheck`; przed pierwszym `docker compose … up` wywołanie `make obrazy`, a z `up` usuń `--build`; w `eksperyment_t16.sh` oba `up -d` dostają `--wait --wait-timeout 120`.
11. `.trivyignore.yaml` (zastępuje `.trivyignore`, który usuń):

```yaml
# Wyjątki bramek Trivy (make trivy-config, make trivy-obrazy). Każdy wpis: uzasadnienie i termin przeglądu.
misconfigurations:
  - id: DS-0002
    paths:
      - "lab/obrazy/router/Dockerfile"
      - "lab/obrazy/atakujacy/Dockerfile"
      - "lab/obrazy/sim/Dockerfile"
      - "lab/obrazy/bramka/Dockerfile"
    statement: >-
      Obrazy startują jako root tylko po to, żeby ustawić trasy przez zapory labu: router i atakujący z
      założenia działają jako root (nftables, narzędzia testowe), sim zaraz przechodzi na UID 10001
      (wtsim/brama.py), a bramka na node-red (lab/obrazy/bramka/start.sh). Przegląd: 2027-06-30.
    expired_at: 2027-06-30
```

12. `scripts/doctor.sh`, sekcja Docker: po sprawdzeniu compose `docker buildx version` → `ok "Docker Buildx <wersja>"` (drugie pole wyniku) albo `fail "brak pluginu docker buildx" "sudo apt install docker-buildx-plugin (repozytorium Dockera)"`; w gałęzi bez Dockera dodatkowy `skip` dla Buildx.
13. Dokumenty:
   - `docs/karta-projektu.md`, ryzyko 2, kolumna „Ograniczenie”: „mosty sieci labu bez adresu hosta (`com.docker.network.bridge.inhibit_ipv4`): kontenery, także z `NET_ADMIN`, nie dochodzą do hosta ani do internetu; ruch między strefami tylko przez kontenery zapór; testy z markerem `izolacja` (`make test-v0`, `make test-v1`)”;
   - `docs/architektura/strefy-i-conduity.md`, punkt **T09** w „Co z tego wynika dla kolejnych zadań”: „sieci Dockera dla stref Z1–Z6 i Z8 (Z7 jest poza symulacją) bez adresu hosta na moście (`inhibit_ipv4`, T28; sieć `internal` nie wystarcza, bo jej most ma adres hosta)”, reszta punktu bez zmian;
   - `lab/README.md`: zdanie pod tytułem: „Wszystkie urządzenia, router i „chmura” to kontenery. Mosty sieci labu nie mają adresu hosta (`inhibit_ipv4`), więc lab nie ma wyjścia do hosta ani do prawdziwego internetu, nawet gdy kontener zmieni sobie trasę.”; w wymaganiach `docker-buildx-plugin`; przy poleceniach `v0` zdanie, że `make v0-up` buduje obrazy (`docker buildx bake`), a `BUDUJ=nie` używa obrazów z `make pull`;
   - `README.md`: w wymaganiach „Docker Engine z pluginami compose i buildx”; w „Szybki start” `make test-security` zamień na `make test-v0        # wszystkie testy na labie v0 (raport w reports/)`.
14. Sprawdzenie: `make lint unit trivy-config` zielone; `docker compose -f lab/v0/compose.yaml config -q` przechodzi; `docker buildx bake --print` pokazuje cztery cele z tagami `wood-tech/<obraz>:dev`; `bash -n` dla trzech skryptów z kroku 10.

### Task 7: Architektura bezpieczeństwa v1: PKI v2, podpis G-code i HTTPS, C07 jako push
**Commit:** feat(T29,T30,T31): PKI zgodne z RFC 5280, podpis G-code z HTTPS i C07 jako push do brokera A18

**Files:**
- Modify: `lab/v1/certs/gen-certs.sh`
- Modify: `lab/v1/certs/.gitignore`
- Modify: `lab/v1/certs/README.md`
- Modify: `lab/v1/gen-secrets.sh`
- Modify: `lab/v1/compose.yaml`
- Modify: `lab/v1/fw-ot/nftables.nft`
- Modify: `lab/v1/mosquitto/mosquitto.conf`
- Modify: `lab/v1/mosquitto/acl`
- Create: `lab/v1/mosquitto/idmz.conf`
- Create: `lab/v1/mosquitto/idmz-acl`
- Create: `lab/v1/serwer/tls.conf`
- Modify: `lab/v1/bramka/flows.json`
- Modify: `lab/v1/bramka/flows_cred.json`
- Modify: `Makefile`
- Modify: `scripts/eksperyment_t16.sh`
- Modify: `scripts/analiza_v1.sh`
- Modify: `docs/architektura/strefy-i-conduity.md`
- Modify: `docs/bezpieczenstwo.md`
- Modify: `docs/architektura/sl-t.md`
- Modify: `docs/eksperymenty/t16-podmiana-gcode.md`
- Modify: `evidence/etap-4/README.md`
- Modify: `lab/README.md`

Konfigurację labu i dokumenty zmieniaj w tym jednym zadaniu: `tests/dokumentacja/test_lab_v1.py` i `test_bezpieczenstwo.py` wymagają ich zgodności.

1. `lab/v1/certs/gen-certs.sh` (całość):

```bash
#!/usr/bin/env bash
# T10, T29: własne CA i certyfikaty serwerowe TLS labu v1, zgodne z RFC 5280 (Python 3.13 sprawdza je
# w trybie ścisłym: CA z basicConstraints i keyUsage, certyfikaty z SKI i AKI, SAN i EKU serverAuth).
#
# Klucze prywatne zostają tylko na tej maszynie (.gitignore, bramka gitleaks). Klucz CA ma prawa 600;
# klucze serwerów 644, bo czytają je procesy w kontenerach z innym UID (mosquitto 1883, sim 10001, nginx).
#
# Uruchomienie: make v1-certs (albo bash lab/v1/certs/gen-certs.sh [--force]).
# Idempotentny: tworzy tylko brakujące certyfikaty. Gdy CA ma inną wersję niż WERSJA_PKI (albo nie ma
# znacznika), tworzy całe PKI od nowa. Katalog wyjściowy zmienia WT_CERTS_KATALOG (testy).
set -euo pipefail

KAT="${WT_CERTS_KATALOG:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
CA_DIR="$KAT/ca"
WERSJA_PKI=2
DNI_SERWER=397   # < 398 dni: limit certyfikatów serwerowych u nowoczesnych klientów TLS
# nazwa:adres IP. SAN zawiera nazwę i adres, bo klienci łączą się po IP albo po nazwie usługi.
SERWERY="broker-lokalny:10.10.30.14 chmura-mqtt:203.0.113.10 broker-idmz:10.10.35.14 serwer:10.10.30.31 cnc-1:10.10.11.11 cnc-2:10.10.11.12"

nowe_ca() {
  rm -rf "$CA_DIR"
  for wpis in $SERWERY; do rm -rf "${KAT:?}/${wpis%%:*}"; done
  mkdir -p "$CA_DIR"
  openssl genrsa -out "$CA_DIR/ca.key" 4096
  chmod 600 "$CA_DIR/ca.key"
  openssl req -x509 -new -key "$CA_DIR/ca.key" -sha256 -days 3650 -out "$CA_DIR/ca.crt" -config <(cat <<'EOF'
[req]
distinguished_name = dn
x509_extensions = v3_ca
prompt = no
[dn]
O = Wood-Tech CNC (lab)
CN = Wood-Tech CNC Lab CA
[v3_ca]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
EOF
)
  echo "$WERSJA_PKI" > "$CA_DIR/WERSJA"
}

gen_serwer() {
  local nazwa="$1" ip="$2" out="$KAT/$1"
  mkdir -p "$out"
  openssl genrsa -out "$out/$nazwa.key" 2048
  openssl req -new -key "$out/$nazwa.key" -subj "/O=Wood-Tech CNC (lab)/CN=$nazwa" -out "$out/$nazwa.csr"
  openssl x509 -req -in "$out/$nazwa.csr" -CA "$CA_DIR/ca.crt" -CAkey "$CA_DIR/ca.key" -CAcreateserial \
    -days "$DNI_SERWER" -sha256 -out "$out/$nazwa.crt" -extfile <(printf '%s\n' \
      "basicConstraints = critical, CA:FALSE" \
      "keyUsage = critical, digitalSignature, keyEncipherment" \
      "extendedKeyUsage = serverAuth" \
      "subjectAltName = DNS:$nazwa, IP:$ip" \
      "subjectKeyIdentifier = hash" \
      "authorityKeyIdentifier = keyid, issuer")
  rm -f "$out/$nazwa.csr"
  cp "$CA_DIR/ca.crt" "$out/ca.crt"
  chmod 644 "$out/$nazwa.key"
}

if [[ "${1:-}" == "--force" ]] || [[ "$(cat "$CA_DIR/WERSJA" 2>/dev/null)" != "$WERSJA_PKI" ]]; then
  nowe_ca
fi
for wpis in $SERWERY; do
  nazwa="${wpis%%:*}"
  [[ -f "$KAT/$nazwa/$nazwa.crt" ]] || gen_serwer "$nazwa" "${wpis#*:}"
done
echo "gotowe: PKI w wersji $WERSJA_PKI w $KAT"
```

2. `lab/v1/certs/.gitignore` (całość; w repo zostają tylko trzy pliki):

```text
# Certyfikaty i klucze TLS generujemy lokalnie (make v1-certs); w repo zostają tylko te trzy pliki.
*
!.gitignore
!README.md
!gen-certs.sh
```

3. `lab/v1/gen-secrets.sh` (struktura jak dziś; zmiany):
   - komentarz nagłówka: T11 i T31, konta i hasła brokerów A14, A18 i A09 oraz konfiguracja mostu A14 → A18; katalogu `secrets/podpis` (klucz wydania, `make v1-podpisy`) skrypt nie rusza;
   - `KONTA="cnc-1 cnc-2 plc-odpylanie most-a14 bramka chmura-monitor"` i `PLIKI="accounts.env passwd idmz_passwd chmura_passwd most-a14.conf"`;
   - idempotencja: bez `--force` skrypt kończy się komunikatem, gdy istnieją wszystkie pliki z `PLIKI`; w przeciwnym razie (także po `--force`) usuwa tylko pliki z `PLIKI` i `<konto>.env` dla kont z `KONTA` (nie `rm -rf "$SEC"`) i tworzy je od nowa;
   - polecenia w `docker run … sh -s`: `passwd` (A14) z kontami `cnc-1`, `cnc-2`, `plc-odpylanie`; `idmz_passwd` (A18) z `most-a14` (`$MOST_A14_PASS`) i `bramka`; `chmura_passwd` (A09) z `bramka` i `chmura-monitor`; `chmod 644` wszystkich trzech plików;
   - po `docker run` hasło mostu (`grep '^MOST_A14_PASS=' "$SEC/accounts.env" | cut -d= -f2`) trafia do `"$SEC/most-a14.conf"` (prawa 644; tylko lokalnie):

```text
# Wygenerowane przez lab/v1/gen-secrets.sh (zawiera hasło: poza repo).
connection idmz
address 10.10.35.14:8883
bridge_cafile /mosquitto/certs/ca.crt
remote_clientid broker-lokalny-most
remote_username most-a14
remote_password <hasło mostu>
cleansession true
notifications false
try_private false
start_type automatic
topic wood-tech/hala1/+/telemetria out 1
topic wood-tech/hala1/odpylanie/stan out 1
```

4. Brokery MQTT:
   - `lab/v1/mosquitto/mosquitto.conf` (A14): w komentarzu nagłówka zdanie o bramce czytającej A14 zastąp „Bramka nie ma konta na A14: dane do IDMZ wypycha most (T31).”; na końcu pliku:

```text
# T31 (C07, KO12): most do brokera A18 w IDMZ. A14 sam otwiera połączenie i wypycha telemetrię i stan.
# Konfigurację mostu (z hasłem konta most-a14) generuje make v1-passwd do lab/v1/secrets/most-a14.conf.
include_dir /mosquitto/config/conf.d
```

   - `lab/v1/mosquitto/acl` (A14): usuń blok `user bramka` z jego komentarzem; w to miejsce komentarz: „# Most do A18 (T31) działa wewnątrz brokera: tematy telemetrii i stanu wypycha konfiguracja lab/v1/secrets/most-a14.conf, a prawa konta most-a14 są po stronie A18 (idmz-acl).”;
   - `lab/v1/mosquitto/idmz.conf` (nowy, A18):

```text
# A18: broker MQTT w IDMZ (Z5) labu v1 (T31). Przyjmuje dane wypychane mostem z A14 (konto most-a14);
# czyta je bramka A15 (konto bramka). Tylko TLS na 8883 z certyfikatem z CA labu, konta i ACL (idmz-acl).
listener 8883 0.0.0.0
cafile /mosquitto/certs/ca.crt
certfile /mosquitto/certs/broker-idmz.crt
keyfile /mosquitto/certs/broker-idmz.key
allow_anonymous false
password_file /mosquitto/secrets/idmz_passwd
acl_file /mosquitto/config/idmz-acl
persistence false
log_dest stdout
log_type warning
log_type notice
connection_messages true
log_timestamp_format %Y-%m-%dT%H:%M:%S
```

   - `lab/v1/mosquitto/idmz-acl` (nowy):

```text
# ACL brokera A18 w IDMZ (lab v1, T31). allow_anonymous wyłączone.
# Most z A14 (konto most-a14) tylko zapisuje telemetrię i stan; bramka A15 tylko je czyta.
# Tematów komend nie obejmuje żadna reguła: z IDMZ nie da się ich wysłać do OT.
user most-a14
topic write wood-tech/hala1/+/telemetria
topic write wood-tech/hala1/odpylanie/stan

user bramka
topic read wood-tech/hala1/+/telemetria
topic read wood-tech/hala1/odpylanie/stan
```

5. `lab/v1/fw-ot/nftables.nft`: regułę C01 zastąp

```text
    # K1 · C01: stacja CAD/CAM wysyła podpisane programy G-code na obrabiarki po HTTPS (KO11, T30).
    ip saddr 10.10.30.41 ip daddr { 10.10.11.11, 10.10.11.12 } tcp dport 8443 ct state new accept
```

   a regułę K5 · C07 (`ip saddr 10.10.35.15 …`) zastąp

```text
    # K5 · C07: lokalny broker A14 wypycha telemetrię i stan mostem MQTT do brokera A18 w IDMZ (KO12, T31).
    # Z IDMZ nie otwiera się żadne połączenie do stref OT: odpowiedzi wracają jako ruch powrotny.
    ip saddr 10.10.30.14 ip daddr 10.10.35.14 tcp dport 8883 ct state new accept
```

6. `lab/v1/compose.yaml`:
   - `cnc-1` (i analogicznie `cnc-2` z `cnc-2`, 10.10.11.12): do `environment` dopisz `HTTP_PORT: "8443"`, `HTTP_TLS_CERT: /certs/cnc/cnc-1.crt`, `HTTP_TLS_KEY: /certs/cnc/cnc-1.key`, `GCODE_KLUCZ_PUBLICZNY: /certs/gcode-wydanie.pub`; usługa dostaje własne `volumes` (lista z kotwicy `x-sim` nie łączy się z listą usługi, więc powtórz montowanie CA): `./certs/ca/ca.crt:/certs/ca.crt:ro`, `./certs/cnc-1:/certs/cnc:ro`, `./secrets/podpis/gcode-wydanie.pub:/certs/gcode-wydanie.pub:ro`;
   - `cad-stacja`, `environment`: `SERWER_URL: https://serwer/projekty`, `PODPISY_URL: https://serwer/podpisy`, `CNC_SCHEMAT: https`, `CNC_PORT: "8443"`, `TLS_CA: /certs/ca.crt` (pozostałe klucze bez zmian);
   - `serwer`, `volumes`: `../wspolne/projekty:/usr/share/nginx/html/projekty:ro`, `./secrets/podpis/podpisy:/usr/share/nginx/html/podpisy:ro`, `./certs/serwer:/etc/nginx/certs:ro`, `./serwer/tls.conf:/etc/nginx/conf.d/default.conf:ro`;
   - `broker-lokalny`, `volumes`: dopisz `./secrets/most-a14.conf:/mosquitto/config/conf.d/most-a14.conf:ro`;
   - nowa usługa A18 (po `broker-lokalny`):

```yaml
  # A18: broker MQTT w IDMZ (Z5, T31). A14 wypycha tu mostem telemetrię i stan, bramka A15 je czyta,
  # więc z IDMZ nie otwiera się żadne połączenie do OT (KO12). Trasa do Z4 tylko dla odpowiedzi A14.
  broker-idmz:
    image: eclipse-mosquitto:2.0.22@sha256:81a6193ae693942a3231cd3ac52875b02b7e3a19da671b2fb4b55cc874c5b279
    hostname: broker-idmz
    cap_add: [NET_ADMIN]
    security_opt: ["no-new-privileges:true"]
    command: ["/bin/sh", "-c", "ip route replace 10.10.30.0/24 via 10.10.35.253 && exec /docker-entrypoint.sh /usr/sbin/mosquitto -c /mosquitto/config/mosquitto.conf"]
    volumes:
      - ./mosquitto/idmz.conf:/mosquitto/config/mosquitto.conf:ro
      - ./certs/broker-idmz:/mosquitto/certs:ro
      - ./secrets/idmz_passwd:/mosquitto/secrets/idmz_passwd:ro
      - ./mosquitto/idmz-acl:/mosquitto/config/idmz-acl:ro
    networks: { z5-idmz: { ipv4_address: 10.10.35.14 } }
    mem_limit: 32m
    restart: unless-stopped
```

   - `bramka`: `environment: { BRAMA: 10.10.35.254 }` (bez `TRASY`: bramka nie ma już kanału do Z4), `depends_on: [fw-it, broker-idmz, chmura-mqtt]`; komentarz: czyta A18 w IDMZ, publikuje do A09;
   - nowa usługa testowa (po `atakujacy-z1`):

```yaml
  # Kontener testowy w IDMZ (Z5): sprawdza, że z IDMZ nie otwiera się żadne połączenie do stref OT
  # (KO12, test_v1_segmentacja.py). Obraz atakującego (python3, ip); tylko profil `atak`.
  sonda-z5:
    image: ${WT_REJESTR:-wood-tech}/atakujacy:${WT_TAG:-dev}
    profiles: [atak]
    hostname: sonda-z5
    init: true
    security_opt: ["no-new-privileges:true"]
    cap_add: [NET_ADMIN, NET_RAW]
    environment: { BRAMA: 10.10.35.254 }
    networks: { z5-idmz: { ipv4_address: 10.10.35.66 } }
    mem_limit: 128m
    depends_on: [fw-ot, fw-it]
```

   - komentarz nagłówkowy pliku: G-code po HTTPS z podpisem wydania (KO11), C07 jako push A14 → A18 (KO12).
7. `lab/v1/serwer/tls.conf` (nowy; zastępuje domyślną konfigurację nginx, więc port 80 w `v1` znika):

```nginx
# A04: serwer projektów labu v1 (T30). Tylko HTTPS na 443 z certyfikatem z CA labu: programy G-code
# (/projekty/) i ich podpisy wydania (/podpisy/, generuje make v1-podpisy).
server {
    listen 443 ssl;
    server_name serwer;
    ssl_certificate     /etc/nginx/certs/serwer.crt;
    ssl_certificate_key /etc/nginx/certs/serwer.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    root /usr/share/nginx/html;
    location /projekty/ { }
    location /podpisy/ { }
    location / { return 404; }
}
```

8. `lab/v1/bramka/flows.json`: węzeł `mqtt-broker` o `id` `br_a14` → `"id": "br_idmz"`, `"name": "A18 IDMZ"`, `"broker": "10.10.35.14"` (reszta pól bez zmian); w węzłach `in_tele` i `in_stan` `"broker": "br_idmz"`; `info` zakładki: „Czyta broker A18 w IDMZ (dane wypychane z A14), wybiera dane i publikuje do chmury A09 (T12, T31).”. `lab/v1/bramka/flows_cred.json`: klucz `br_a14` → `br_idmz`.
9. `Makefile`: do `V1_USLUGI` dopisz `broker-idmz`; nowy cel (prerekwizyt `v1-up` i `v1-up-atak` między `v1-passwd` a `$(ZBUDUJ)`, wpis w `.PHONY` i `help`):

```make
# Podpis wydania programów G-code (T30, KO11): klucz Ed25519 i podpisy w lab/v1/secrets/podpis (poza repo).
# Idempotentne: klucz powstaje raz, podpisy Ed25519 są deterministyczne. v1-up* wołają je same.
PODPIS := lab/v1/secrets/podpis
v1-podpisy:
	PYTHONPATH=lab/obrazy/sim uv run --locked python -m wtsim.podpis klucz $(PODPIS)
	PYTHONPATH=lab/obrazy/sim uv run --locked python -m wtsim.podpis podpisz $(PODPIS)/gcode-wydanie.key lab/wspolne/projekty $(PODPIS)/podpisy
```

10. Skrypty: w `scripts/eksperyment_t16.sh` i `scripts/analiza_v1.sh` `make v1-certs v1-passwd` → `make v1-certs v1-passwd v1-podpisy`. W `eksperyment_t16.sh` oba wywołania narzędzia w `v1` (pozycje B i C) dostają `--port 8443`; pozycja C wypisuje `[C] WYNIK: z wnetrza Z1 podmiana NIEUDANA (KO11: HTTPS i podpis wydania)`, gdy `czekaj_na_podmiane` zwraca 1, a `[C] WYNIK: z wnetrza Z1 podmiana UDANA`, gdy 0; filtr logów (`grep -E`) obejmuje też `program_odrzucony|blad_polaczenia|blad_wysylki`; komentarz nagłówka opisuje pozycję C jako nieudaną po KO11. W `analiza_v1.sh` lista portów `nmap` to `80,443,502,1883,8080,8443,8883`.

11. `docs/architektura/strefy-i-conduity.md`:
    - tabela „Strefy”, Z5, kolumna „Aktywa”: `A15, A17, A18`;
    - tabela „Nowe i zmienione aktywa”: wiersz A15 z opisem „bramka Node-RED: czyta broker A18 w IDMZ, filtruje i agreguje dane, wysyła je do chmury” i zadaniem `T12, T31`; nowy wiersz `| A18 | broker MQTT w IDMZ (Mosquitto, tylko TLS na 8883, ACL): przyjmuje dane wypychane mostem z A14 | L3.5 | Z5 | OT | T31 | `broker-idmz` |`;
    - akapit pod tabelą „Zapory”: zdanie o logowaniu zastąp „…a resztę liczą (`counter`) i odrzucają; zapis odrzuceń do logu daje T17, bo reguła `log` w przestrzeni nazw kontenera bez `nf_log_all_netns` nic nie zapisuje”; zdanie o trasach w IDMZ zastąp „Bramka A15 ma trasę domyślną przez fw-it; broker A18 ma trasę do strefy operacji przez fw-ot tylko dla odpowiedzi na połączenia A14.”;
    - „Conduity”: K1 „Po co” → „programy G-code (HTTPS, podpis wydania) na maszyny; telemetria i komendy przez lokalny broker”; K5 „Po co” → „dane wypychane z A14 do IDMZ; plan zleceń z IDMZ”;
    - „Kanały”: C01 → protokół „HTTPS 8443/tcp, podpis Ed25519”, uzasadnienie „programy wysyła tylko stacja CAD/CAM, a obrabiarka wczytuje tylko program z poprawnym podpisem wydania (KO11); w `v0` mogło to zrobić każde urządzenie”; C07 → `| C07 | K5 | A14 → A18 | A14 | MQTT 8883/tcp, TLS | F01, F03, F08 | lokalny broker wypycha mostem tylko tematy telemetrii i stanu do brokera A18 w IDMZ; z IDMZ nie otwiera się żadne połączenie do OT (KO12) |`;
    - diagram: w `subgraph Z5` dodaj `A18(["A18 broker MQTT IDMZ"])`; krawędź `A15 -- "K5" --- FWOT` zamień na `A18 -- "K5" --- FWOT`;
    - „Ryzyka, które zostają”: pierwszy punkt → „Wewnątrz strefy ruch nie jest filtrowany: przejęta obrabiarka widzi drugą (ZG25, KP06/T36). Podmianę programu w locie zatrzymują podpis wydania i HTTPS (KO11).”; drugi punkt → „Z IDMZ nie otwiera się żadne połączenie do OT (KO12): po przejęciu bramki albo brokera A18 atakujący nie ma kanału do stref OT, a A18 przyjmuje tylko dane wypychane przez A14.”;
    - punkt **T10–T12** w „Co z tego wynika dla kolejnych zadań”: dopisz na końcu „(od T31 A14 wypycha dane do A18, a bramka czyta A18)”.
12. `docs/bezpieczenstwo.md` (liczby w „Podsumowaniu” sprawdza `test_bezpieczenstwo.py`):
    - zdanie we wstępie „To, co zostaje po `v1`, prowadzi do kolejnych zadań: przede wszystkim do eksperymentu z podmianą G-code (T16).” → „To, co zostaje po `v1`, prowadzi do kolejnych zadań (kolumna „Dalej”).”;
    - „Kontrole wdrożone w `v1`”: KO07 → `| KO07 | ACL tematów: urządzenie pisze i czyta tylko swoje tematy, most A14 tylko wypycha telemetrię i stan, bramka w IDMZ tylko czyta, tematów komend nie publikuje żadne konto w labie | T11, T31 | `lab/v1/mosquitto/acl`, `lab/v1/mosquitto/idmz-acl` | `test_v1_acl.py::test_publikacja_tylko_wlasnych_tematow`, `test_v1_acl.py::test_odczyt_tylko_wlasnych_tematow` |`; KO10, kolumna „Kontrola” → „liczniki odrzuconych pakietów na zaporach (`counter`) i logi połączeń brokerów z nazwą konta; zapis odrzuceń do logu daje T17, bo reguła `log` w przestrzeni nazw kontenera bez `nf_log_all_netns` nic nie zapisuje” (pozostałe kolumny bez zmian); nowe wiersze:

```text
| KO11 | G-code podpisany przy wydaniu (Ed25519 nad nazwą i treścią): obrabiarka wczytuje tylko program z poprawnym podpisem, a F04 i C01 idą po HTTPS z certyfikatami z CA labu | T30 | `lab/obrazy/sim/wtsim/podpis.py`, `lab/obrazy/sim/wtsim/cnc.py`, `lab/v1/fw-ot/nftables.nft` | `test_v1_podpis.py::test_cnc_odrzuca_program_bez_podpisu`, `test_v1_podpis.py::test_cnc_odrzuca_zmieniony_program`, `test_v1_tampering.py::test_podmiana_z_wnetrza_z1_nie_przechodzi` |
| KO12 | kanał C07 jako push: lokalny broker A14 wypycha dane mostem do brokera A18 w IDMZ, a fw-ot nie przepuszcza żadnego połączenia otwieranego z IDMZ do OT | T31 | `lab/v1/fw-ot/nftables.nft`, `lab/v1/mosquitto/mosquitto.conf` | `test_v1_segmentacja.py::test_idmz_nie_otwiera_polaczen_do_ot`, `test_v1_segmentacja.py::test_a14_wypycha_dane_do_idmz` |
```

    - „Kontrole planowane”: usuń wiersz KP01; dopisz `| KP06 | filtrowanie ruchu wewnątrz strefy Z1 (osobne sieci albo reguły dla każdej obrabiarki), żeby przejęta obrabiarka nie docierała do usług drugiej | T36 |`;
    - „Macierz zagrożeń”: zastąp wiersze ZG08, ZG09, ZG10, ZG11, ZG22, ZG25, ZG34 i ZG36 i dopisz ZG41 na końcu:

```text
| ZG08 | F04 | T | podmiana programu przy pobieraniu z serwera projektów (w `v0` jawny HTTP 80) | T0830, T0831 | wysokie | KO01, KO04, KO11 | niskie | — |
| ZG09 | F04 | I | podsłuch G-code i projektów pobieranych z serwera | T0842, T0882 | wysokie | KO01, KO04, KO11 | niskie | — |
| ZG10 | F05 | T | podmiana G-code w locie w kanale C01: wadliwe wyroby, przeciążone wrzeciono; w `v1` obrabiarka odrzuca program bez poprawnego podpisu wydania, a C01 idzie po HTTPS | T0830, T0843, T0831, T0879 | wysokie | KO02, KO11, KO01 | niskie | KP04 |
| ZG11 | F05 | I | podsłuch G-code w kanale C01 | T0842, T0882 | wysokie | KO02, KO01, KO11 | niskie | — |
| ZG22 | A01, A02 | S | dowolny host podszywa się pod stację CAD i wgrywa program; w `v1` przechodzi tylko legalny, podpisany program (ryzyko szczątkowe: powtórzenie) | T0843, T0831 | wysokie | KO02, KO11 | niskie | — |
| ZG25 | A01, A02 | E | przejęta obrabiarka atakuje drugą w tej samej strefie, ruch wewnątrz Z1 nie jest filtrowany; wgranie programu blokuje KO11 | T0866, T0843 | wysokie | KO01, KO11 | średnie | KP06 |
| ZG34 | A15 | E | przejęta bramka w IDMZ jako przyczółek do OT | T0886, T0866 | — | KO12, KO01 | niskie | — |
| ZG36 | D1 | T | zmieniony plik `.nc` na serwerze projektów trafia na maszyny; bez klucza wydania nie da się go podpisać | T0873, T0843 | wysokie | KO04, KO11 | niskie | — |
| ZG41 | A18 | E | przejęty broker MQTT w IDMZ jako przyczółek do OT | T0886 | — | KO12, KO07 | niskie | — |
```

    - „Podsumowanie”, tabela ryzyk: v0 `wysokie 24`, `średnie 12`, `niskie 2`, `— 3`; v1 `wysokie 0`, `średnie 10`, `niskie 31`, `— 0`; tabela STRIDE: `S 7`, `T 13`, `R 3`, `I 7`, `D 6`, `E 5`; akapit pod tabelami: „Po `v1` nie zostaje żadne zagrożenie z ryzykiem wysokim. Segmentacja (KO01–KO04) zamyka drogę z biura, z Wi-Fi i z internetu, TLS, konta i ACL (KO05–KO07) zamykają MQTT, podpis wydania i HTTPS (KO11) zamykają podmianę G-code, a push C07 (KO12) odcina IDMZ od OT. Ryzyko średnie mają zagrożenia, które wymagają wcześniejszego przejęcia urządzenia w strefie OT.”;
    - nagłówek „Ryzyko szczątkowe i wejście do T16” → „Ryzyko szczątkowe”; punkt 1 → „**Powtórzenie legalnego programu (ZG22).** Podpis wiąże nazwę i treść programu, ale nie maszynę ani czas: urządzenie przejęte w Z1 może ponownie wysłać legalny, podpisany program. Skutek to wadliwy, ale niegroźny wyrób. Podmianę w locie z wnętrza Z1 zatrzymuje KO11, co pokazuje pozycja C eksperymentu [T16](eksperymenty/t16-podmiana-gcode.md).”; punkt 2 → „**Ruch wewnątrz strefy nie jest filtrowany (ZG25).** Zapory dzielą strefy, ale nie urządzenia w jednej strefie; mikrosegmentację opisuje KP06 (T36).”; punkty 3–5 bez zmian.
13. `docs/architektura/sl-t.md`, tabela „Luka”: wiersz FR3 → `| FR3 | 0: brak kontroli integralności | TLS na MQTT (T10), podpis wydania G-code i HTTPS na F04 i C01 (T30) | powtórzenie legalnego, podpisanego programu z wnętrza strefy (brak powiązania z maszyną) |`; wiersz FR4 → `| FR4 | 0: wszystko jawnym tekstem | TLS na MQTT (T10), HTTPS na F04 i C01 (T30), serwer projektów dostępny tylko w Z4 (T09) | projekty i G-code bez szyfrowania w spoczynku na A04 i A05 |`; w „Co z tego wynika” drugi punkt → „Najsłabsze miejsce względem SL-T to uwierzytelnianie Modbus (FR1 w Z2): zamykamy je conduitem, bo protokołu nie zmienimy. Integralność G-code (FR3 w Z1 i Z4) zamyka podpis wydania (T30).”. Tabeli „SL-T stref” nie zmieniaj (porównuje ją test sprawozdania Etapów 1–2).
14. `docs/eksperymenty/t16-podmiana-gcode.md` (sekcja „Technika” bez zmian): akapit „Obrabiarka nie ma jak odrzucić…” mówi, że tak jest w `v0`, a w `v1` (KO11) C01 idzie po HTTPS i obrabiarka sprawdza podpis wydania; wynik pozycji C w tabeli → „podmiana **nieudana** (KO11)”; sekcja pozycji C „Pozycja C — v1, atak z wnętrza strefy (nieudany po KO11)”: w Z1 widać tylko rekordy TLS na 8443, a program bez poprawnego podpisu obrabiarka odrzuca (`program_odrzucony`); „Wnioski”: segmentacja zawęża atak do stref OT, przyczynę usuwa KO11, ryzyko szczątkowe to powtórzenie podpisanego programu (ZG22) i brak filtrowania w strefie (KP06); CI sprawdza pozycje A, B i C (`make test-tampering`, `make test-tampering-v1`).
15. `evidence/etap-4/README.md`: wynik pozycji C → „podmiana **nieudana** (KO11: HTTPS i podpis wydania)”, akapit pod tabelą (B: segmentacja, C: KO11) i „Co z tego wynika” (ślady `program_odrzucony` i `blad_wysylki` jako wejście do T17) według tego wyniku; opisy plików `v1-z1-komorka.pcap` (G-code po HTTPS i próba z wnętrza Z1), `logi-v1.txt` (z `program_odrzucony` albo `blad_wysylki`) i `zrzut-t16-3-wnetrze-v1.txt` (tylko rekordy TLS na 8443); pod listą plików: „Pliki powstają przez `make t16` (zadanie T34).”.
16. `lab/README.md`, sekcja `v1`: tabela stref z `broker-idmz` (A18) .14, `bramka` .15 i `sonda-z5` .66 (profil `atak`) w Z5 oraz `serwer` .31 (HTTPS 443) w Z4; lista kanałów: CAD → obrabiarki (podpisany G-code po HTTPS 8443), obrabiarki i PLC → A14, A14 → A18 (most, C07), bramka → chmura (C09), biuro → internet; w „Co zmienia się względem v0” dwa nowe punkty (KO11: podpis i HTTPS na F04/C01; KO12: z IDMZ żadnego połączenia do OT); akapit o bramce (czyta A18, działa jako `node-red`, `NET_ADMIN` tylko dla skryptu startowego); nowy akapit o `make v1-podpisy` (klucz i podpisy w `lab/v1/secrets/podpis/`, serwer podaje je po HTTPS, CAD wysyła `X-Podpis`, CNC odrzuca bez poprawnego podpisu: HTTP 403, `program_odrzucony`); w sekcji T16 pozycja z wnętrza Z1 nieudana (KO11).
17. `lab/v1/certs/README.md`: lista certyfikatów z sekcji „Kontrakt”, rozszerzenia RFC 5280, `ca/WERSJA`, prawa kluczy (CA 600, serwery 644 ze względu na UID w kontenerach), `--force` i automatyczne odtworzenie przy innej wersji PKI.
18. Sprawdzenie: `make lint unit` zielone (w tym `test_lab_v1.py`, `test_strefy.py`, `test_bezpieczenstwo.py`, `test_sl_t.py`); `bash -n lab/v1/certs/gen-certs.sh lab/v1/gen-secrets.sh scripts/eksperyment_t16.sh scripts/analiza_v1.sh`; `WT_CERTS_KATALOG=$(mktemp -d) bash lab/v1/certs/gen-certs.sh` kończy się `gotowe: PKI w wersji 2`.

### Task 8: Niezmienniki nowego projektu w testach dokumentacji i test PKI
**Commit:** test(T29,T31): niezmienniki IDMZ → OT i integralności G-code oraz test PKI w trybie ścisłym

**Files:**
- Modify: `tests/dokumentacja/test_strefy.py`
- Modify: `tests/dokumentacja/test_bezpieczenstwo.py`
- Create: `tests/pki/test_gen_certs.py`
- Modify: `pyproject.toml`

1. `test_strefy.py`: nowy `test_z_idmz_nie_otwiera_sie_polaczenie_do_ot` — dla każdego kanału z tabeli „Kanały”, którego strefy obejmują Z5 i strefę z Purdue w `POZIOMY_OT`, strefa inicjatora nie jest Z5 (zasada KO12; przed Zadaniem 7 łamał ją C07).
2. `test_bezpieczenstwo.py`: `test_podmiana_gcode_w_c01_jest_w_macierzy` zastąp `test_podmiana_gcode_ma_kontrole_integralnosci`: zagrożenia (`F05`, `T`), (`D1`, `T`) i (`A01, A02`, `S`) istnieją i każde ma `KO11` w kolumnie „Kontrole v1”; zagrożenia (`F05`, `T`) mają techniki `T0830` i `T0843`. W docstringu modułu punkt o C01: „podmiana G-code (C01, D1, podszycie się pod CAD) ma kontrolę integralności KO11”.
3. `tests/pki/test_gen_certs.py` (nowy; `openssl` jest na hoście i w CI): funkcja `generuj(katalog)` uruchamia `bash lab/v1/certs/gen-certs.sh` z `WT_CERTS_KATALOG=<katalog>` (`check=True`); fixture modułowa `pki` tworzy PKI w `tmp_path_factory`. Testy:
   - `test_certyfikat_przechodzi_scisla_weryfikacje(pki)`: serwer TLS na `127.0.0.1:0` w wątku (`ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)` z `cnc-1/cnc-1.crt` i `cnc-1/cnc-1.key`), klient z `ssl.create_default_context(cafile=pki / "ca/ca.crt")` (asercja: `verify_flags` zawiera `ssl.VERIFY_X509_STRICT`) i `server_hostname="10.10.11.11"`; uścisk się udaje, wersja to `TLSv1.2` albo `TLSv1.3`;
   - `test_klucz_ca_tylko_dla_wlasciciela(pki)`: `stat.S_IMODE((pki / "ca/ca.key").stat().st_mode) == 0o600`;
   - `test_ponowne_uruchomienie_nie_zmienia_ca(pki)`: po drugim `generuj(pki)` bajty `ca/ca.crt` są takie same;
   - `test_stare_pki_bez_wersji_jest_tworzone_od_nowa(tmp_path)`: `generuj`, usunięcie `ca/WERSJA`, `generuj` → inne bajty `ca/ca.crt`, a `ca/WERSJA` zawiera `2`.
4. `pyproject.toml`: `testpaths = ["lab/obrazy/sim/tests", "tests/dokumentacja", "tests/pki"]`.
5. `make lint unit` zielone.

### Task 9: CI/CD: bramki jakości, obrazy z cache i skanem, publikacja do GHCR, ruleset
**Commit:** ci(T33): bramki jakości, obrazy z cache i skanem Trivy, publikacja do GHCR z podpisem i ruleset main

**Files:**
- Modify: `.github/workflows/ci.yml`
- Create: `.github/workflows/dowody.yml`
- Modify: `.github/dependabot.yml`
- Create: `.github/rulesets/main.json`
- Create: `.hadolint.yaml`
- Modify: `.pre-commit-config.yaml`
- Modify: `mise.toml`
- Modify: `Makefile`
- Modify: `scripts/doctor.sh`
- Modify: `README.md`
- Modify: `scripts/analiza_v0.sh`
- Modify: `scripts/analiza_v1.sh`
- Modify: `scripts/eksperyment_t16.sh`
- Modify: `lab/v1/gen-secrets.sh`
- Modify: `lab/v1/certs/gen-certs.sh`
- Modify: `lab/obrazy/router/start.sh`
- Modify: `lab/obrazy/atakujacy/brama.sh`
- Modify: `lab/obrazy/bramka/start.sh`
- Modify: `lab/obrazy/sim/Dockerfile`
- Modify: `lab/obrazy/router/Dockerfile`
- Modify: `lab/obrazy/atakujacy/Dockerfile`
- Modify: `lab/obrazy/bramka/Dockerfile`

Skrypty i Dockerfile z listy zmieniają się tylko wtedy, gdy wskażą je nowe lintery (krok 5).

1. `mise.toml`, `[tools]`: `shellcheck = "0.11.0"`, `hadolint = "2.15.1"`, `actionlint = "1.7.12"`, `zizmor = "1.33.1"`, `cosign = "3.1.6"`. `scripts/doctor.sh`: lista narzędzi (blok `<<'EOF'`) dostaje wiersze `shellcheck shellcheck`, `hadolint hadolint`, `actionlint actionlint`, `zizmor zizmor`, `cosign cosign`.
2. `Makefile`:
   - `lint` (po `ruff format --check`): `shellcheck $(SKRYPTY)`, `hadolint lab/obrazy/*/Dockerfile`, `actionlint`, `zizmor --offline .github/workflows`, gdzie `SKRYPTY := scripts/*.sh lab/v1/gen-secrets.sh lab/v1/certs/gen-certs.sh lab/obrazy/router/start.sh lab/obrazy/atakujacy/brama.sh lab/obrazy/bramka/start.sh`;
   - `unit`: `uv run --locked pytest` (usuń akceptowanie kodu 5 i komentarz o braku kodu: pusty zbiór testów ma być błędem);
   - nowe cele (wpisy w `.PHONY` i `help`):

```make
# Skan obrazów labu (job obrazy): pełny raport w reports/trivy/obraz-<nazwa>.json, kod 1 przy podatności
# CRITICAL z dostępną poprawką (spoza .trivyignore.yaml). Najpierw make obrazy.
trivy-obrazy:
	@mkdir -p reports/trivy
	@for obraz in $(OBRAZY); do \
	  ref=$(WT_REJESTR)/$$obraz:$(WT_TAG); \
	  trivy image --quiet --scanners vuln --format json --output reports/trivy/obraz-$$obraz.json "$$ref" || exit 1; \
	  trivy image --quiet --scanners vuln --ignore-unfixed --severity CRITICAL --exit-code 1 \
	    --ignorefile .trivyignore.yaml "$$ref" || exit 1; \
	done

# Publikacja obrazów (job publikacja w CI): bake --push z SBOM i provenance, alias (main albo vX.Y.Z) na ten
# sam digest i podpis cosign keyless (OIDC GitHub Actions). Wymaga docker login do rejestru i cosign z mise.
PUBLIKUJ_REJESTR ?= ghcr.io/l3x1cn/iot-ot-wood-tech-cnc
obrazy-publikuj:
	@test -n "$(PUBLIKUJ_TAG)" || { echo "podaj PUBLIKUJ_TAG, np. make obrazy-publikuj PUBLIKUJ_TAG=sha-abc"; exit 1; }
	WT_REJESTR=$(PUBLIKUJ_REJESTR) WT_TAG=$(PUBLIKUJ_TAG) WT_ATTEST=tak docker buildx bake --push
	@for obraz in $(OBRAZY); do \
	  ref=$(PUBLIKUJ_REJESTR)/$$obraz; \
	  digest=$$(docker buildx imagetools inspect "$$ref:$(PUBLIKUJ_TAG)" --format '{{json .Manifest}}' | jq -r .digest); \
	  test -n "$$digest" || { echo "brak digestu $$ref:$(PUBLIKUJ_TAG)"; exit 1; }; \
	  if [ -n "$(PUBLIKUJ_ALIAS)" ]; then docker buildx imagetools create --tag "$$ref:$(PUBLIKUJ_ALIAS)" "$$ref@$$digest"; fi; \
	  cosign sign --yes "$$ref@$$digest"; \
	done

# Ruleset gałęzi main (.github/rulesets/main.json): tworzy albo aktualizuje przez gh (wymaga praw admina).
GH_REPO ?= l3x1cn/Iot-Ot-Wood-Tech-CNC
gh-ruleset:
	@id=$$(gh api repos/$(GH_REPO)/rulesets --jq '.[] | select(.name == "main") | .id'); \
	if [ -n "$$id" ]; then gh api --method PUT repos/$(GH_REPO)/rulesets/$$id --input .github/rulesets/main.json >/dev/null; \
	else gh api --method POST repos/$(GH_REPO)/rulesets --input .github/rulesets/main.json >/dev/null; fi; \
	echo "ruleset main zastosowany w $(GH_REPO)"
```

3. `.hadolint.yaml`:

```yaml
# hadolint (make lint). Wyjątki z uzasadnieniem:
# DL3008/DL3018: nie przypinamy wersji pakietów apt/apk; obraz bazowy jest przypięty digestem, a pakiety
#   z repozytoriów dystrybucji odświeża przebudowa po podbiciu digestu (Dependabot).
# DL3002: ostatni USER root w obrazie bramki; start.sh ustawia trasy i od razu przechodzi na node-red.
failure-threshold: warning
ignored:
  - DL3008
  - DL3018
  - DL3002
```

4. `.pre-commit-config.yaml`: obok hooka `gitleaks` dwa lokalne hooki w tym samym stylu (`language: unsupported`, polecenie przez `mise exec --`): `ruff-check` (`entry: mise exec -- ruff check --force-exclude`, `types: [python]`) i `ruff-format` (`entry: mise exec -- ruff format --check --force-exclude`, `types: [python]`); komentarz nagłówka wspomina ruff.
5. Uruchom `make lint` i popraw zgłoszenia shellcheck, hadolint, actionlint i zizmor w plikach z listy. Jeśli zgłoszenie jest zamierzone (np. celowe dzielenie słów w `for … in $LISTA`), dopisz wiersz wyżej `# shellcheck disable=SCxxxx` z powodem; dla zizmor popraw konfigurację według podpowiedzi albo dodaj komentarz `# zizmor: ignore[<audyt>]` z powodem.

6. `.github/workflows/ci.yml` — zmiany istniejącego pliku (akcje przypięte po SHA sprawdzonym 2026-11-30, z komentarzem wersji; dalej podbija je Dependabot):
   - nagłówek: komentarz o rulesecie (wymagany check `ci-ok`); `on:` dostaje `tags: ["v*"]` przy `push` oraz `workflow_dispatch:`; po `permissions` blok:

```yaml
concurrency:
  group: ci-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```

   - joby `lint`, `unit`, `secrets`, `config` bez zmian, poza `install_args` joba `lint`: `ruff shellcheck hadolint actionlint zizmor`;
   - nowy job na początku `jobs:` (filtr ścieżek; poza PR wynik zawsze `true`):

```yaml
  zmiany:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      contents: read
      pull-requests: read
    outputs:
      lab: ${{ steps.filtr.outputs.lab || 'true' }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - id: filtr
        if: github.event_name == 'pull_request'
        uses: dorny/paths-filter@ceb8a2b8f2d89434be7ff52d3de7ec3738c5cc9d # v4.0.3
        with:
          filters: |
            lab:
              - 'lab/**'
              - 'tests/security/**'
              - 'tests/pomocnicze/**'
              - 'scripts/**'
              - 'docker-bake.hcl'
              - 'Makefile'
              - 'pyproject.toml'
              - 'uv.lock'
              - 'mise.toml'
              - '.trivyignore.yaml'
              - '.github/workflows/**'
```

   - wspólne kroki budowania (dalej „kroki buildx”), po kroku `jdx/mise-action`: `- uses: docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069 # v4.4.1` i `- uses: crazy-max/ghaction-github-runtime@04d248b84655b509d8c44dc1d6f990c879747487 # v4.0.0` (udostępnia krokom `run` zmienne cache GitHub Actions dla `WT_CACHE=gha`);
   - nowy job `obrazy`: `needs: zmiany`, `if: needs.zmiany.outputs.lab == 'true'`, `timeout-minutes: 30`, `env: { WT_CACHE: gha }`; kroki: checkout, mise z `install_args: trivy`, kroki buildx, `run: make obrazy`, `id: trivy` z `run: make trivy-obrazy`, upload artefaktu `trivy-obrazy` (`reports/trivy/`) z tym samym warunkiem co w jobie `config`;
   - job `e2e` → `e2e-v0`, a `e2e-v1` zostaje; oba dostają `needs: zmiany`, `if: needs.zmiany.outputs.lab == 'true'`, `WT_CACHE: gha` w `env` i kroki buildx po mise; kroki od `make v*-up-atak` do ostatniego `make test-*` zastąp dwoma: `make v0-up-atak` i `make test-v0` (w `e2e-v1`: `make v1-up-atak` i `make test-v1`); kroki „Czekaj na …” usuń (gotowość daje `up --wait`); kroki zrzutu logów, uploadu (`e2e-v0`, `e2e-v1`) i `make v*-down` bez zmian; komentarze jobów opisują, co sprawdza `make test-v0` i `make test-v1`;
   - nowe joby na końcu:

```yaml
  # Jedyny check wymagany w rulesecie: błąd albo anulowanie dowolnego joba = czerwony; pominięte joby
  # (PR tylko z dokumentacją) nie są błędem.
  ci-ok:
    if: ${{ always() }}
    needs: [zmiany, lint, unit, secrets, config, obrazy, e2e-v0, e2e-v1]
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - if: ${{ contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled') }}
        run: exit 1
      - run: echo "wymagane joby przeszły albo zostały pominięte"

  # CD: publikacja przetestowanych obrazów do GHCR (push na main i tag v*), z SBOM, provenance i cosign.
  publikacja:
    needs: [lint, unit, secrets, config, obrazy, e2e-v0, e2e-v1]
    if: github.event_name == 'push' && (github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/v'))
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    permissions:
      contents: read
      packages: write
      id-token: write
    env:
      WT_CACHE: gha
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: jdx/mise-action@236a21c3b91f5db6d4e174b348674a0f0caac06d # v5.2.9
        with:
          version: ${{ env.CI_MISE_VERSION }}
          install_args: cosign
      - uses: docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069 # v4.4.1
      - uses: crazy-max/ghaction-github-runtime@04d248b84655b509d8c44dc1d6f990c879747487 # v4.0.0
      - name: Logowanie do GHCR
        env:
          GHCR_UZYTKOWNIK: ${{ github.actor }}
          GHCR_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_UZYTKOWNIK" --password-stdin
      - name: Publikacja obrazów z SBOM, provenance i podpisem cosign
        env:
          PUBLIKUJ_TAG: sha-${{ github.sha }}
          PUBLIKUJ_ALIAS: ${{ github.ref_type == 'tag' && github.ref_name || 'main' }}
        run: make obrazy-publikuj
```

7. `.github/workflows/dowody.yml` (nowy): `name: Dowody`, wyzwalacz `workflow_dispatch` z wejściem `cel` (`type: choice`, `options: [t16, v0-analiza, v1-analiza]`, `default: t16`), `permissions: contents: read`, `env: CI_MISE_VERSION: "2026.10.25"`; jeden job `dowody` (`ubuntu-24.04`, 30 min, `env` z `UV_PYTHON_DOWNLOADS: never`, `WT_CACHE: gha` i `CEL: ${{ inputs.cel }}`): checkout, mise z `install_args: python uv`, kroki buildx, `run: make "$CEL"` (wartość wejścia tylko przez `env`, nie w `run`), upload artefaktu `dowody-${{ inputs.cel }}` z katalogu `evidence/` przy `!cancelled()`. Komentarz nagłówka: wynik do przejrzenia i commitu w PR; `workflow_dispatch` działa po merge na `main`.
8. `.github/dependabot.yml`: do listy `directories` ekosystemu `docker` dopisz `"/lab/obrazy/bramka"` i grupę `groups: { obrazy-bazowe: { patterns: ["*"] } }`; dopisz ekosystem `docker-compose` z `directories: ["/lab/v0", "/lab/v1"]`, tym samym `schedule` i `cooldown` oraz grupą `obrazy-compose`; w komentarzu nagłówka usuń zdanie o ręcznej synchronizacji `requirements.txt` i dopisz obrazy z plików compose (mosquitto, nginx).
9. `.github/rulesets/main.json` (nowy; stosuje go `make gh-ruleset` w Zadaniu 10):

```json
{
  "name": "main",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "bypass_actors": [],
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": false,
        "required_status_checks": [{ "context": "ci-ok" }]
      }
    }
  ]
}
```

10. `README.md`: w „Jak pracujemy” pierwsze dwa punkty zastąp trzema: (1) zadanie to issue `Txx` z formularza „Zadanie” (cel, kontekst i założenia, zakres, kryteria akceptacji ze sprawdzeniem, dowody, Definition of Done); jeden issue to jeden PR z gałęzi `txx-krotki-opis` z `Closes #N` (szablon PR); (2) `main` chroni ruleset (`.github/rulesets/main.json`, `make gh-ruleset`): tylko przez PR, wymagany check `ci-ok`, bez force-push i usuwania; (3) przed PR `make lint unit gitleaks trivy-config`, przy zmianach w labie `make v0-up-atak test-v0`, `make v1-up-atak test-v1` i `make obrazy trivy-obrazy`; PR tylko z dokumentacją pomija obrazy i e2e. Pozostałe punkty bez zmian. Po „Szybki start” nowa sekcja „Obrazy labu w GHCR”: push na `main` i tag `v*` publikuje przetestowane obrazy `ghcr.io/l3x1cn/iot-ot-wood-tech-cnc/{sim,router,atakujacy,bramka}` (tagi `sha-<commit>` oraz `main` albo `vX.Y.Z`) z SBOM i provenance, podpisane cosign; lab bez budowania:

```bash
make pull WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=main
make v1-up BUDUJ=nie WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=main
cosign verify ghcr.io/l3x1cn/iot-ot-wood-tech-cnc/sim:main \
  --certificate-identity-regexp '^https://github\.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/\.github/workflows/ci\.yml@refs/(heads/main|tags/v.+)$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

11. `make lint unit gitleaks trivy-config` zielone lokalnie (narzędzia: `mise install`).

### Task 10: Domknięcie: backlog, status projektu i ruleset main
**Commit:** docs(T33): backlog i status projektu po korekcie architektury

**Files:**
- Modify: `docs/backlog.md`
- Modify: `README.md`

1. `docs/backlog.md`: po sekcji „Etap 4 · Zagrożenia i incydent” nowa sekcja „Korekta architektury i CI/CD” (jedno zdanie: „Poprawki błędnych założeń z przeglądu: izolacja labu, PKI, KP01, C07, testy i CI/CD.”) z tabelą w formacie pozostałych (Zadanie, Cel, Zależy od, Stan) dla T28–T34: linki `https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues/<numer>` z numerami z Zadania 1, cele i zależności z issues, stan T28–T33 `zamknięte`, T34 `do zrobienia`. W sekcji „Rozszerzenia” wiersze T35 i T36 (`do zrobienia`). W wierszach T17–T27 kolumny „Cel” i „Zależy od” według przepisanych issues.
2. `README.md`, tabela „Status projektu”: po wierszu Etapu 4 wiersz `| Korekta architektury | izolacja labu od hosta, PKI zgodne z RFC 5280, podpis G-code i HTTPS (KO11), C07 jako push (KO12), testy spójności, CI/CD z publikacją obrazów (T28–T33) | zrobione | — |`.
3. Zastosuj ruleset: `make gh-ruleset`; `gh api repos/l3x1cn/Iot-Ot-Wood-Tech-CNC/rulesets --jq '.[].name'` zawiera `main`.
4. `make lint unit` zielone.

## Critical files & anchors

- `lab/v1/compose.yaml` — topologia `v1`; zmieniają ją Zadania 6 i 7, czyta `tests/dokumentacja/test_lab_v1.py`.
- `docs/architektura/strefy-i-conduity.md` — tabele „Strefy”, „Zapory”, „Kanały”, „Nowe i zmienione aktywa”: źródło prawdy dla `test_lab_v1.py` i `test_strefy.py`; zmiana adresu, portu albo kanału w labie idzie razem z tabelą.
- `docs/bezpieczenstwo.md` — KO/KP i macierz ZG sprawdza `test_bezpieczenstwo.py` (kolejne ID, liczby w „Podsumowaniu”, pliki i nazwy testów).
- `lab/obrazy/sim/wtsim/cnc.py` — `Http.setup`, `Http.do_POST`, `SerwerHttp`, `utworz_serwer`: TLS i podpis; zdarzenia z „Kontraktu” czytają testy e2e.
- `.github/workflows/ci.yml` — graf jobów i `ci-ok` (jedyny wymagany check).

## Verification

Katalog roboczy: główny katalog repo; narzędzia przez `mise install` i `uv sync`.

1. Po każdym zadaniu i na końcu: `make lint unit gitleaks trivy-config` → kod 0.
2. Spójność dokumentacji z labem (po Zadaniu 7): `tcp dport 8443` → `8444` w `lab/v1/fw-ot/nftables.nft` daje błąd C01 w `uv run --locked pytest tests/dokumentacja/test_lab_v1.py -q`; po `git checkout -- lab/v1/fw-ot/nftables.nft` test jest zielony.
3. Podpis w symulatorze: `uv run --locked pytest lab/obrazy/sim/tests/test_cnc_http.py -v` → 403 `brak_podpisu`, 403 `zly_podpis`, 200 z podpisem, 200 bez klucza.
4. PKI: `uv run --locked pytest tests/pki -v` → uścisk w ścisłym trybie Pythona przechodzi, `ca.key` 0600.
5. Bez demona Dockera: `docker buildx bake --print` pokazuje cele `sim`, `router`, `atakujacy`, `bramka` z tagami `wood-tech/<obraz>:dev`; `docker compose -f lab/v0/compose.yaml config -q` przechodzi.
6. E2E w CI: `git push -u origin t28-korekta-architektury-i-cicd`, `gh pr create --base main --title "T28–T33: korekta architektury labu i CI/CD" --body-file <plik z listą zmian i Closes #<T28> … #<T33>>`, `gh pr checks --watch` → zielone `zmiany`, `lint`, `unit`, `secrets`, `config`, `obrazy`, `e2e-v0`, `e2e-v1`, `ci-ok`. W `junit-v1.xml` (`gh run download <id> -n e2e-v1`) zaliczone m.in. `test_v1_mosty_bez_adresu_hosta`, `test_v1_host_nieosiagalny_z_labu`, `test_idmz_nie_otwiera_polaczen_do_ot`, `test_a14_wypycha_dane_do_idmz`, `test_cnc_odrzuca_program_bez_podpisu`, `test_cnc_odrzuca_zmieniony_program`, `test_podmiana_z_wnetrza_z1_nie_przechodzi`, `test_bramka_dziala_bez_roota`; w `junit-v0.xml` `test_v0_host_nieosiagalny_z_labu` i `test_podmiana_gcode_w_locie_zmienia_program`. Kroki `make v0-down` i `make v1-down` trwają poniżej 10 s.
7. Filtr ścieżek: szkic PR z gałęzi `ci-test-filtr` ze zmianą w `docs/backlog.md` → `obrazy`, `e2e-v0`, `e2e-v1` pominięte, `ci-ok` zielony; potem `gh pr close --delete-branch`.
8. Ruleset: `gh api repos/l3x1cn/Iot-Ot-Wood-Tech-CNC/rules/branches/main --jq '.[].type'` → `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks`.
9. Gdy lokalnie działa demon Dockera (`docker info`): `make v1-up-atak test-v1 v1-down` i `make v0-up-atak test-v0 v0-down` zielone.
10. Po merge (właściciel repo): job `publikacja` na `main` zielony; po ustawieniu publicznej widoczności pakietów `docker pull ghcr.io/l3x1cn/iot-ot-wood-tech-cnc/sim:main` działa bez logowania, a `cosign verify` z README przechodzi.

## Assumptions & contingencies

- Pakiety GHCR z workflow są prywatne: po pierwszej publikacji właściciel repo raz ustawia widoczność czterech pakietów na publiczną (ustawienia pakietu → Change visibility); do tego czasu maszyna z demo loguje się do `ghcr.io` tokenem z `read:packages`.
- Ruleset nie ma wyjątków, także dla admina; awaryjne obejście: `{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}` w `bypass_actors` i `make gh-ruleset`.
- T34 zostaje otwarte: `workflow_dispatch` działa tylko dla workflow z gałęzi domyślnej, więc `gh workflow run dowody.yml -f cel=t16` jest możliwe po merge.
- Jeśli po Zadaniu 6 w CI nie działa ruch przez kontenery zapór (padają `test_cad_wysyla_gcode_na_obrabiarki` albo healthchecki `cnc-*`, a wcześniej działały): usuń `inhibit_ipv4` z sieci stref OT i biura (`zaklad`, `z1`–`z6`), zostaw na `internet` i `z8-internet`, ogranicz `test_izolacja.py` do mostów internetowych (ping bramy `203.0.113.1`), a w karcie projektu (ryzyko 2) opisz ryzyko pozostałe: usługi hosta osiągalne z mostów stref.
- Jeśli `trivy config` dalej zgłasza DS-0002 dla ścieżek z `.trivyignore.yaml`, użyj `id: AVD-DS-0002`.
- Jeśli `make trivy-obrazy` zgłasza CRITICAL z poprawką w obrazie bazowym: nowy digest (`docker buildx imagetools inspect <obraz>:<tag>`) i przebudowa; gdy poprawki jeszcze nie ma w digeście, wpis `vulnerabilities` w `.trivyignore.yaml` z uzasadnieniem i `expired_at` za 30 dni.
- Jeśli `apk add su-exec` nie działa w obrazie Node-RED: `apk add --no-cache setpriv` i `setpriv --reuid=1000 --regid=1000 --init-groups` zamiast `su-exec node-red`.
- Jeśli BuildKit nie dołącza `lab/obrazy/sim/wtsim` przy wzorcu `!lab/obrazy/sim/wtsim`, zastąp `Dockerfile.dockerignore` listą wykluczeń bez `*`: `.git`, `.venv`, `evidence`, `docs`, `tests`, `reports`, `lab/v0`, `lab/v1`, `**/__pycache__`.

## Aneks: zmiany po rebase na main 2539592 (T17, T18, T19 wdrożone przez zespół)

Plan powstał na `main` 50e2e6b. W trakcie realizacji `main` dostał T17 (logi incydentu), T18 (sprawozdanie Etapu 4) i T19 (dane prądu); issues #19–#21 są zamknięte (ich treść przywrócono do oryginału). Obowiązują poniższe poprawki; w razie konfliktu z treścią zadań wyżej aneks ma pierwszeństwo.

**Zasada migawki.** `evidence/etap-4/*` (T16, T17), `docs/sprawozdania/etap-4.md` i `docs/eksperymenty/t17-logi-incydentu.md` opisują stan sprzed korekty (commit `2539592`: pozycja C „udana”, HTTP 8080, bramka czyta A14). Zostają bez zmian merytorycznych, jak migawka Etapu 3 w Zadaniu 3; dostają tylko notę „stan sprzed korekty T28–T33; odtworzenie: `git switch --detach 2539592 && make t17`”. Skrypty `make t16`/`make t17` nie nadpisują dowodów w tym zadaniu (nie uruchamiamy ich). T34 (#66) dotyczy świeżych dowodów po KO11/KO12 w osobnym podkatalogu `evidence/etap-4/po-korekcie/`; nie wchodzi do tego PR.

- **Zadanie 1 (poprawka po fakcie).** Nie przepisujemy #19–#21. Issue T34 (#66) ma tytuł „Dowody Etapu 4 po korekcie (KO11, KO12)”: ponowne `make t16`/`make t17` w nowym stanie (pozycja C nieudana, `program_odrzucony`), zapis w `evidence/etap-4/po-korekcie/`, rozszerzenie `test_dowody_etap_4.py`, wskaźnik `program_odrzucony` w `scripts/os_czasu_incydentu.py`, kontrola trzech wierszy `WYNIK` z `konsola-t16.txt`; zależy od T30, T31, T33. Komentarz do #18: dowody są w repo, ale sprzed KO11. #22/#23: dane leżą w `edge-ai/dane/` (nie `data/`).
- **Zadanie 3 (dodatek).** Utwórz `evidence/etap-4/macierz-zagrozen.md` (kopia macierzy zagrożeń z `docs/bezpieczenstwo.md` sprzed korekty, w tym samym formacie, który porównuje `test_sprawozdanie_etap_4.py`), dopisz go do tabeli „Pliki” w `evidence/etap-4/README.md` tak, by `test_dowody_etap_4.py` pozostał zielony; dopisz noty migawki w `evidence/etap-4/README.md`, `docs/sprawozdania/etap-4.md`, `docs/eksperymenty/t17-logi-incydentu.md` i sekcji T17 w `lab/README.md`; w tych dokumentach zamień wiszące odwołania do KP01 na „KO11 (po korekcie)”, nie zmieniając opisu stanu historycznego.
- **Zadanie 4 (dodatek).** `pythonpath = ["lab/obrazy/sim", "scripts", "tests"]`. Dodatkowo przepnij na helper `test_sprawozdanie_etap_4.py` i `test_dowody_etap_4.py` (`tabele_pod_kazdym(.., "### Pliki")`; README ma dwie takie sekcje), usuń `len(opis["Co widać"]) > 40` także z `test_dowody_etap_4.py`; `test_macierz_identyczna_z_modelem_zagrozen` porównuje z `evidence/etap-4/macierz-zagrozen.md` zamiast z `docs/bezpieczenstwo.md`. Ruff z nowymi regułami obejmuje też `scripts/*.py` i `tests/skrypty/`: popraw zgłoszenia.
- **Zadanie 6 (dodatek).** `scripts/dane_pradu_t19.py` (`PROJEKTY` → `lab/wspolne/projekty`), `docs/eksperymenty/t19-dane-pradu.md` (ścieżka), `Makefile` cel `t17-os-czasu` (`lab/wspolne/projekty/blat-stolu.nc`), `scripts/logi_incydentu_t17.sh` (jak trzy inne skrypty w kroku 10: `OBRAZ_ROUTER`, `OBRAZ_ATAKUJACY`, `make obrazy` zamiast `--build`, `--wait`, `--no-healthcheck`, ścieżka projektów), opis `t16`/`t17` w `help` Makefile z dopiskiem „(po korekcie T28–T33 pozycja C jest nieudana; dowody sprzed korekty: commit 2539592)”.
- **Zadanie 7 (dodatek i zmiana kroku 15).** Krok 15 zastąp: `evidence/etap-4/README.md` nie zmienia wyników pozycji (migawka); zmiany tylko z aneksu do Zadania 3. W `scripts/logi_incydentu_t17.sh` i `scripts/eksperyment_t16.sh` (nagłówki): po KO11 pozycja C jest nieudana; `logi_incydentu_t17.sh` dostaje `make v1-certs v1-passwd v1-podpisy` i `--port 8443` dla narzędzia, a filtr `tshark` HTTP nie jest zmieniany (pełne dostosowanie to T34). Dopisz w `docs/eksperymenty/t17-logi-incydentu.md` i `lab/README.md` (sekcja T17), że `make t17` odtwarza incydent sprzed KO11 (commit 2539592).
- **Zadanie 8.** `testpaths = ["lab/obrazy/sim/tests", "tests/dokumentacja", "tests/skrypty", "tests/pki"]`.
- **Zadanie 9.** `dowody.yml`: `options: [t16, t17, v0-analiza, v1-analiza]`; `SKRYPTY` obejmuje `scripts/*.sh`, więc dotyczy też `logi_incydentu_t17.sh`.
- **Zadanie 10.** Wiersze T17–T19 w `docs/backlog.md` zostają bez zmian (`zamknięte`); kolumny „Cel” i „Zależy od” przepisujemy tylko dla T20–T27; T34 opisany jak wyżej; w PR `Closes` dla T28–T33.
