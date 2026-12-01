Review scope: changes since 362679f (106 files)

# Przegląd kodu: T28–T33, korekta architektury labu i CI/CD (PR #72)

Gałąź `t28-korekta-architektury-i-cicd`, dostarczona z `docs/plans/2026-11-30-wt-korekta-architektury.md`. CI na PR jest zielone (`e2e-v0`: 11 testów, `e2e-v1`: 31 testów). Przegląd obejmuje audyty bezpieczeństwa, jakości i dokumentacji. Agenci `code-review:*` oparte na modelu z wyczerpanym limitem zawiodły (429), więc audyty bezpieczeństwa i jakości wykonali agenci `security-reviewer` i `reviewer`; weryfikację przeciwną (challenger) wykonał orkiestrator.

Brak zagrożeń CRITICAL i HIGH.

## Verification Summary

**Method:** audyty bezpieczeństwa, jakości i dokumentacji; weryfikacja przeciwna wykonana przez orkiestratora (Cross-Verifier i Challenger niedostępni przez limit zapytań).

| Metric | Count |
|--------|-------|
| Findings verified | 22 |
| False positives removed | 0 |
| Severity adjustments | 0 |
| Cross-analysis findings | 0 |

### Cross-Analysis (Security <-> Quality)
- Nieograniczony odczyt treści w `cnc.py` (SEC-003) i brak trybu „wymagaj podpisu” (SEC-004) to dwie strony tej samej osłabionej kontroli KO11: endpoint chroniony podpisem nadal przyjmuje dane przed weryfikacją i potrafi po cichu przejść w zachowanie `v0`.
- Publikacja obrazów (ARCH-001, ARCH-002, SEC-001, SEC-007) łączy ryzyko łańcucha dostaw z architekturą potoku: podpis cosign nie dowodzi, że obraz przeszedł e2e.

### Challenged Findings
- Rozbieżność z audytem jakości: „hartowanie brokerów i nginx bez `cap_drop`/`read_only`” — odrzucone, plan ogranicza hartowanie do obrazów sim, router i bramka.
- „Pakiet-capture z `NET_ADMIN` w przestrzeni hosta” (`Makefile:265`) — odrzucone: wiersz `NAGRYWARKA` istniał przed zmianą.
- „Cichy fallback PATH, gdy brak mise” (`Makefile:6`) — odrzucone: istniał przed zmianą.

### Rejected by auditors (self-falsification)
- Powtórzenie podpisanego programu (ZG22) — udokumentowane ryzyko szczątkowe i przetestowane.
- Dwuznaczność separatora w `podpis.wiadomosc` — nazwa pochodzi z nagłówka HTTP, bez znaku nowej linii.
- Logika `podpis.sprawdz`/`utworz_klucze` — zamyka się bezpiecznie, klucz prywatny nie jest montowany.
- Obejście ACL mostu mosquitto — zamknięte przez `topic # in 0 kwarantanna/` i testowane.
- Wstrzyknięcia w workflowach — wartości trafiają do `run` tylko przez `env`, brak `pull_request_target`.
- Zatrucie cache GHA z PR — cache PR-owy jest izolowany od `main`.
- Przeterminowane dowody T17/T19 po KO11 — celowa migawka.
- `timeout = 300` a najgorszy czas testu T16 w Z1 (~235 s) — niepotwierdzone.

### Doctrine-gap candidates
- Skrypty mogą pisać do zamrożonych katalogów dowodów — test w `tests/dokumentacja` mógłby to sprawdzać (DOC-002).
- Odwołania „daje Txx” i kolumna „Dalej” nie są sprawdzane względem stanu zadania w `docs/backlog.md`.

### Out of scope (scope check)
None

## Findings

### [MEDIUM] SEC-001: Publikację wyzwala dowolny tag `v*` na dowolnym commicie

**ID:** SEC-001
**Location:** `.github/workflows/ci.yml:13, 240-248` (także `.github/rulesets/main.json`)
**Category:** Security
**CWE:** CWE-345
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Job `publikacja` ma `packages: write` i `id-token: write` i startuje po każdym pushu tagu `v*`. Ruleset obejmuje tylko domyślną gałąź, nie ma reguł dla tagów ani `environment` z wymaganą akceptacją, a job nie sprawdza, czy otagowany commit leży na `main`.

**Impact:**
Każdy z prawem zapisu może otagować niezrecenzowany commit i uzyskać obrazy podpisane tożsamością workflow projektu (`refs/tags/vX`), które regexp z README uznaje za wiarygodne.

**Remediation:**

```yaml
# publikacja: pierwszy krok
- run: git fetch origin main && git merge-base --is-ancestor "$GITHUB_SHA" origin/main
# + ruleset tagów refs/tags/v* (tworzenie, aktualizacja, usuwanie) oraz environment z recenzentem
```

### [MEDIUM] SEC-002: Host może być osiągalny z kontenerów po IPv6 link-local (niepotwierdzone)

**ID:** SEC-002
**Location:** `lab/v1/compose.yaml:44-68`, `lab/v0/compose.yaml:47-55`, `tests/security/test_izolacja.py:32-91`
**Category:** Security
**CWE:** CWE-923
**Effort:** medium
**Status:** ⚠️ Partially Fixed — tylko zastrzeżenie w dokumentacji; konfiguracja sieci bez zmian, wymaga potwierdzenia na hoście

**Problem:**
Sieci mają tylko `inhibit_ipv4`; nic nie wyłącza IPv6 na mostach hosta. Dokument `przeplywy-danych.md:111` mówi, że host wysyła z mostu ICMPv6 z adresu link-local. Kontenery z `NET_RAW` mogą wysyłać surowe ramki IPv6 do `fe80::<most>`. Test izolacji sprawdza tylko IPv4. Nie potwierdzono bez uruchomienia na hoście.

**Impact:**
Jeśli most ma adres link-local, przejęty kontener (T16 i podobne) może sięgnąć usług hosta nasłuchujących na `::`, co łamie obietnicę T28 i zdanie w karcie projektu.

**Remediation:**
Wyłączyć IPv6 na mostach (`net.ipv6.conf.wt*.disable_ipv6=1`) albo reguła hosta `iifname "wt*" drop` na INPUT; dodać do `test_izolacja.py` sprawdzenie `ip -6 addr show dev wt1-z1` (brak `inet6`) i próbę z `atakujacy-z1` do `fe80::` mostu; do czasu potwierdzenia dopisać zastrzeżenie do karty projektu (ryzyko 2).

### [LOW] SEC-003: CNC czyta nieograniczone ciało żądania przed weryfikacją podpisu

**ID:** SEC-003
**Location:** `lab/obrazy/sim/wtsim/cnc.py:151-157, 129`
**Category:** Security
**CWE:** CWE-770
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
`rfile.read(int(Content-Length))` wykonuje się przed `_powod_odrzucenia`; brak limitu rozmiaru i liczby połączeń. Ujemna wartość blokuje do EOF, nienumeryczna kończy się niezłapanym `ValueError`. Kontener ma `mem_limit: 96m`.

**Impact:**
Każdy host osiągający 8443 (CAD, a według ZG25 cała strefa Z1) może bez poświadczeń zatrzymać obrabiarkę przez OOM.

**Remediation:**

```python
dlugosc = int(self.headers.get("Content-Length", "-1"))  # złap ValueError → 400
if not 0 <= dlugosc <= 1_048_576:  # 411/413 przed odczytem
    ...
```

### [LOW] SEC-004: Wymuszenie podpisu i TLS po cichu wyłącza się przy pustych zmiennych

**ID:** SEC-004
**Location:** `lab/obrazy/sim/wtsim/cnc.py:213, 225-231`
**Category:** Security
**CWE:** CWE-636
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Pusta `GCODE_KLUCZ_PUBLICZNY` zostawia `Http.klucz = None` i obrabiarka przyjmuje programy bez podpisu; `HTTP_TLS_CERT` bez `HTTP_TLS_KEY` uruchamia zwykły HTTP. Jedynym śladem jest `tls=False, podpis=False` w logu startowym.

**Impact:**
Pomyłka w konfiguracji `v1` zmienia KO11 w zachowanie `v0` bez awarii i bez alarmu.

**Remediation:**
Dodać `CNC_WYMAGAJ_PODPISU=1` (ustawione w `v1`): przy braku klucza albo certyfikatu proces kończy się błędem; połówkowo ustawioną parę cert/klucz traktować jako błąd; w teście `v1` sprawdzić `podpis: true` w zdarzeniu `start`.

### [LOW] SEC-005: Wygenerowane hasła i klucze serwerów mają prawa 0644

**ID:** SEC-005
**Location:** `lab/v1/gen-secrets.sh:57, 83`, `lab/v1/certs/gen-certs.sh:61`
**Category:** Security
**CWE:** CWE-732
**Effort:** easy
**Status:** ⚠️ Partially Fixed — accounts.env 600 i katalogi secrets/ca 700; klucze serwerów i katalogi montowane zostają 644/755 ze względu na UID w kontenerach

**Problem:**
`accounts.env` (hasła wszystkich kont, nigdzie niemontowany), `most-a14.conf` (hasło mostu jawnie) i klucze serwerów są czytelne dla wszystkich; katalogi mają domyślne 0755. Klucze 0644 to udokumentowany kompromis UID w kontenerach, `accounts.env` nie jest do niczego potrzebny po utworzeniu kont.

**Impact:**
Na maszynie wielużytkownikowej lokalny użytkownik może odczytać hasła i klucze i podszyć się pod brokery i obrabiarki.

**Remediation:**
`chmod 600 accounts.env`, `chmod 700` katalogu `secrets` i katalogów certyfikatów (montowania plików działają mimo to), lub grupa z `640`.

### [LOW] SEC-006: Check `ci-ok` nie jest powiązany z aplikacją Actions; brak bramki recenzji

**ID:** SEC-006
**Location:** `.github/rulesets/main.json:11-21`
**Category:** Security
**CWE:** CWE-863
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
`required_status_checks` nie podaje `integration_id`, więc status o nazwie `ci-ok` wysłany przez API przez kogoś z zapisem spełni regułę; `required_approving_review_count: 0`.

**Impact:**
Współpracownik z zapisem może wprowadzić niezrecenzowany kod do `main` bez CI (publikacja na `main` uruchamia pełne CI, ale po fakcie). Brak recenzji to decyzja właściciela (udokumentowana), `integration_id` jest do dodania.

**Remediation:**
Dodać `"integration_id": 15368` do wpisu `ci-ok` (aplikacja GitHub Actions); rozważyć jedną wymaganą recenzję i regułę dla tagów (SEC-001).

### [LOW] SEC-007: Narzędzia wydania (cosign, mise) bez pliku blokady w jobie z `id-token: write`

**ID:** SEC-007
**Location:** `.github/workflows/ci.yml:255-263`, `mise.toml`
**Category:** Security
**CWE:** CWE-494
**Effort:** medium

**Problem:**
Przypięte są tylko wersje (`cosign = "3.1.6"`), brak `mise.lock` z sumami; `ghaction-github-runtime` udostępnia token runtime wszystkim kolejnym krokom.

**Impact:**
Podmienione zasoby wydania cosign działałyby z prawami zapisu pakietów i podpisu.

**Remediation:**
Włączyć `lockfile` w `mise.toml` i zatwierdzić `mise.lock` (albo zweryfikować sumę binarki cosign); sprawdzić, czy `ghaction-github-runtime` jest potrzebny w jobie publikacji.

### [MEDIUM] ARCH-001: `publikacja` przebudowuje obrazy zamiast publikować przetestowane

**ID:** ARCH-001
**Location:** `.github/workflows/ci.yml:240-273`, `Makefile:121-136`, `docker-bake.hcl:34-61`
**Category:** Architecture
**Effort:** medium
**Status:** ⚠️ Partially Fixed — minimum: istniejące tagi sha-* nie są przebudowywane, README opisuje precyzyjnie; build-once nie wdrożony

**Problem:**
Joby `obrazy`, `e2e-v0` i `e2e-v1` budują własnymi `bake --load`, a `publikacja` czwarty raz (`bake --push`, z atestacjami). Łączy je tylko cache warstw GHA; nic nie porównuje digestów. `apt-get install` w `atakujacy` i `router` nie jest przypięty. Trivy skanuje tylko obrazy lokalne z joba `obrazy`. Przy atestacjach digest indeksu zmienia się z każdym przebiegiem, a tag `sha-<commit>` jest nadpisywany przy ponownym uruchomieniu.

**Impact:**
Podpisany artefakt może różnić się od przetestowanego i przeskanowanego; README twierdzi „publikuje przetestowane obrazy”.

**Remediation:**
Zbudować raz (job `build`), wypchnąć po digeście i uruchomić e2e oraz Trivy na tym digeście, albo w `publikacja` pobrać i oznaczyć przetestowane obrazy po sprawdzeniu digestu; minimum: nie nadpisywać istniejącego tagu `sha-*` i poprawić brzmienie README.

### [MEDIUM] ARCH-002: Brak `cosign verify` po publikacji; błąd w pętli zostawia stan częściowy

**ID:** ARCH-002
**Location:** `Makefile:129-136`, `.github/workflows/ci.yml:268-273`, `README.md:57-59`
**Category:** Architecture
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
`bake --push` wypycha cztery obrazy, a potem alias i podpis idą obraz po obrazie. Błąd na trzecim zostawia `sim` i `router` z nowym aliasem `main` i podpisem, a `atakujacy` i `bramka` ze starym aliasem. Polecenie weryfikacji z README nie jest nigdy wykonane w CI.

**Impact:**
`make pull WT_TAG=main` może pobrać niespójny zestaw obrazów, a błędny regexp tożsamości w README zostałby niezauważony.

**Remediation:**
Najpierw podpisać i zweryfikować cztery digesty (`cosign verify` z regexpem z README), a aliasy `main`/`vX.Y.Z` przesuwać dopiero po sukcesie wszystkich.

### [MEDIUM] MAINT-001: Testy T16 w `v1` przechodzą niezależnie od tego, czy atakujący cokolwiek przechwycił

**ID:** MAINT-001
**Location:** `tests/security/test_v1_tampering.py:39-46, 67-85, 88-121`
**Category:** Maintainability
**Effort:** medium
**Status:** ✅ Fixed

**Problem:**
Oba testy sprawdzają tylko, że nie ma `program_wczytany` z obcym SHA-256. Po KO11 obrabiarka loguje `program_wczytany` dopiero po weryfikacji podpisu, więc ta lista jest zawsze pusta, także gdy zatrucie ARP lub przekierowanie się udało albo gdy `biuro-pc` ma trasę do Z1. `uruchom_podmiane` sprawdza tylko wiersz startowy, a „kontrola pozytywna” (`zdarzenia_cad > przed`) spełnia zwykły cykl stacji CAD.

**Impact:**
Test pozycji B nie wykryje regresji segmentacji (to robi `test_v1_segmentacja.py`), a test pozycji C dowodzi tylko działania podpisu (to robi `test_v1_podpis.py`); nazwy i docstringi obiecują więcej.

**Remediation:**
Narzędzie powinno logować każde przechwycone połączenie; w pozycji C wymagać co najmniej jednego takiego wpisu w `/tmp/podmiana.log` oraz `blad_wysylki`/`blad_polaczenia`/odrzucenia w logu `cnc-1` w oknie ataku, w pozycji B wymagać braku wpisów.

### [LOW] MAINT-002: `zatrzymaj_podmiane` zabija własną powłokę, więc sprzątanie nft nie wykonuje się

**ID:** MAINT-002
**Location:** `tests/pomocnicze/lab.py:158-162`
**Category:** Maintainability
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
`sh -c "pkill -f podmien_gcode …; nft delete table ip mitm_podmiana …"` zawiera `podmien_gcode` we własnych argumentach, więc `pkill -f` zabija też rodzicielską powłokę; `nft delete` nie wykonuje się, a funkcja nie czeka na handler SIGTERM narzędzia.

**Impact:**
Zatrute ARP albo tablica `mitm_podmiana` mogą przetrwać do kolejnego testu.

**Remediation:**
Użyć `pkill -f '[p]odmien_gcode'`, poczekać do 10 s aż `pgrep -f '[p]odmien_gcode'` zwróci pusto, potem `nft delete`.

### [LOW] MAINT-003: Listy obrazów i przypięcia powielone w kilku miejscach

**ID:** MAINT-003
**Location:** `Makefile:19`, `docker-bake.hcl:29-31`, `lab/v1/gen-secrets.sh:18`, `tests/security/test_v1_acl.py` (`obraz_mosquitto`)
**Category:** Maintainability
**Effort:** easy
**Status:** ⚠️ Partially Fixed — OBRAZY z docker-bake.hcl i test zgodności pinów mosquitto; pin w gen-secrets.sh zostaje

**Problem:**
`OBRAZY` w Makefile duplikuje grupę bake; nowy cel bake byłby wypchnięty bez skanu i podpisu. Digest mosquitto jest w czterech miejscach compose i w `gen-secrets.sh`; Dependabot aktualizuje tylko compose, a test kwarantanny czyta wersję z `gen-secrets.sh`.

**Impact:**
Ciche rozjazdy wersji między wdrożonym brokerem a tym, którego używa `mosquitto_passwd` i test.

**Remediation:**
Wyprowadzić `OBRAZY` z `docker buildx bake --list`, a `gen-secrets.sh` i test niech czytają obraz z `lab/v1/compose.yaml` albo dodać test zgodności wszystkich przypięć.

### [LOW] MAINT-004: Testy sparametryzowane z dokumentów po cichu się pomijają przy pustym zbiorze

**ID:** MAINT-004
**Location:** `pyproject.toml:30`, `tests/dokumentacja/test_lab_v1.py:230`, `tests/pomocnicze/markdown.py`
**Category:** Maintainability
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Domyślnie pusty zbiór parametrów oznacza `skip`: zmiana nazwy kolumny albo tabela bez wierszy daje zielony `make unit`. `tabele()` zakłada, że drugi wiersz to separator.

**Impact:**
Testy spójności dokumentacji z labem mogą przestać cokolwiek sprawdzać bez sygnału.

**Remediation:**
Ustawić `empty_parameter_set_mark = "fail_at_collect"` w `[tool.pytest.ini_options]` i sprawdzać wiersz separatora w `tabele()`.

### [LOW] MAINT-005: Certyfikaty serwerów nie są odnawiane; kompletność sekretów pomija pliki kont

**ID:** MAINT-005
**Location:** `lab/v1/certs/gen-certs.sh:16, 59, 67, 76-80`, `lab/v1/gen-secrets.sh`
**Category:** Maintainability
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Certyfikat jest tworzony tylko, gdy brakuje pliku `.crt` (ważność 397 dni): wygasły certyfikat albo zmieniony adres w `SERWERY` nie są odświeżane bez `--force` lub zmiany wersji PKI. `gen-secrets.sh` sprawdza kompletność po `PLIKI`, bez plików `<konto>.env`, które wymaga compose.

**Impact:**
Po ~13 miesiącach lab przestaje działać z niejasnymi błędami TLS; usunięcie jednego `<konto>.env` kończy się komunikatem „już są” i błędem `compose up`.

**Remediation:**
Dodać `openssl x509 -checkend 2592000` (i porównanie SAN) do warunku idempotencji; dołączyć `<konto>.env` do sprawdzenia kompletności.

### [LOW] MAINT-006: Wyjątek Trivy wygasa 2026-12-31 i wywróci CI bez ostrzeżenia

**ID:** MAINT-006
**Location:** `.trivyignore.yaml` (CVE-2026-137199, `expired_at: 2026-12-31`)
**Category:** Maintainability
**Effort:** trivial
**Status:** ✅ Fixed

**Problem:**
Po wygaśnięciu `trivy-obrazy` (a z nim `ci-ok`) zaczerwieni każdy PR i push dotykający labu, a nic nie przypomina o przeglądzie.

**Impact:**
Niespodziewana blokada merge'y w ostatnich dniach roku.

**Remediation:**
Utworzyć zadanie z przypomnieniem albo podbić digest bazowy `nodered/node-red` do wersji z `cross-spawn` ≥ 7.1.0 przed terminem.

### [LOW] MAINT-007: Konwencje bez egzekwowania w ruff; globalna łatka przy imporcie

**ID:** MAINT-007
**Location:** `pyproject.toml:50`, `lab/obrazy/sim/wtsim/cnc.py:145`, `scripts/dane_pradu_t19.py:115`, `lab/obrazy/sim/tests/test_cnc_http.py:57-60`
**Category:** Maintainability
**Effort:** medium
**Status:** ⚠️ Partially Fixed — przeniesiona łatka cnc.log do context managera; reguły ANN nie dodane

**Problem:**
`select` w ruff nie zawiera `ANN`, choć standardy wymagają pełnych adnotacji (np. `do_GET` bez typu zwracanego, większość testów dokumentacji bez adnotacji). `scripts/dane_pradu_t19.py` podmienia `cnc.log` przy imporcie, co wymusiło autouse-fixture w `test_cnc_http.py`.

**Impact:**
Rozjazd z konwencjami i wyciek stanu między testami.

**Remediation:**
Dodać `ANN` do `select` z wyjątkami dla starszych plików; przenieść podmianę `cnc.log` do funkcji wywoływanej z `main()`.

### [LOW] MAINT-008: `zizmor --offline` w `make lint` pomija audyty online

**ID:** MAINT-008
**Location:** `Makefile:90`
**Category:** Maintainability
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Tryb offline pomija m.in. weryfikację przypiętych SHA akcji i znane podatne akcje.

**Impact:**
Mniejsza ochrona łańcucha dostaw CI niż sugeruje bramka.

**Remediation:**
W CI uruchamiać zizmor online z `GH_TOKEN`, lokalnie zostawić `--offline`.

### [MEDIUM] DOC-001: Zapis odrzuceń do logu przypisany do T17, które go nie dostarcza

**ID:** DOC-001
**Location:** `docs/architektura/strefy-i-conduity.md:115` (także `docs/bezpieczenstwo.md:80`, `docs/architektura/sl-t.md:87`)
**Category:** Documentation
**Drift-class:** decision
**Fix-policy:** needs-decision
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Zdania „zapis odrzuceń do logu daje T17” (KO10 i opis zapór) wskazują zamknięte zadanie T17, które ma tylko migawki liczników (`nft list chain`); w repozytorium nie ma NFLOG ani `ulogd`. `sl-t.md:87` (FR6) nadal mówi „logi odrzuconych pakietów na zaporach (T09)”.

**Impact:**
Czytelnik uzna, że logowanie odrzuceń jest dostarczone lub planowane; KO10, FR6 i ZG23/ZG27 wyglądają na lepiej pokryte, a żadne otwarte zadanie tej luki nie śledzi.

**Remediation:**
Wskazać w obu zdaniach otwarte zadanie (nowe albo T27) albo zapisać to jako zaakceptowane ograniczenie; poprawić FR6 w `sl-t.md:87` na „liczniki odrzuconych pakietów na zaporach (T09)”.

### [MEDIUM] DOC-002: Udokumentowane `make t16`/`make t17`/`make v1-analiza` nadpisują zamrożone migawki dowodów

**ID:** DOC-002
**Location:** `lab/README.md:172` (także `docs/eksperymenty/t16-podmiana-gcode.md:79`, `evidence/etap-4/README.md:19-20, 75-76`, `lab/README.md:100`)
**Category:** Documentation
**Drift-class:** decision
**Fix-policy:** needs-decision
**Effort:** easy
**Status:** ✅ Fixed

**Problem:**
Skrypty (`eksperyment_t16.sh`, `logi_incydentu_t17.sh`, `analiza_v1.sh`) piszą do `evidence/etap-4` i `evidence/etap-3` i najpierw usuwają pliki migawek, a README opisują te katalogi jako zamrożone. Ostrzeżenie jest tylko w sekcji T17 i w `help` Makefile; w opisie T16 brak noty o migawce przy tabeli wyników (pozycja C „nieudana”, a dowód mówi „UDANA”).

**Impact:**
Wykonanie udokumentowanego polecenia kasuje migawkę, którą cytuje `docs/sprawozdania/etap-4.md`, i psuje testy sprawozdania.

**Remediation:**
Do czasu T34 dopisać ostrzeżenie do `lab/README.md:100,172` i sekcji „Odtworzenie” w dokumencie T16 oraz notę o migawce przy tabeli wyników; alternatywnie zmienić `OUT=` w skryptach (zakres T34).

### [MEDIUM] DOC-003: KO11 opisane jako „podpis/HMAC stacji CAD”

**ID:** DOC-003
**Location:** `evidence/etap-4/README.md:63`
**Category:** Documentation
**Drift-class:** decision
**Fix-policy:** needs-decision
**Effort:** trivial
**Status:** ✅ Fixed

**Problem:**
Po zamianie KP01 na „KO11 (po korekcie)” zostały opis KP01 „podpis/HMAC stacji CAD”; KO11 to podpis wydania Ed25519 (`podpis.py`, `make v1-podpisy`), stacja CAD tylko przekazuje `.sig` z serwera i nie ma klucza podpisującego.

**Impact:**
Linia przeczy KO11 w `docs/bezpieczenstwo.md:81` i ZG36 i sugeruje, że przejęcie stacji CAD pozwala podpisywać programy.

**Remediation:**
„(w tamtym stanie KP01: podpis/HMAC stacji CAD i kanał szyfrowany; wdrożona jako KO11: podpis wydania Ed25519 i HTTPS)”.

### [LOW] DOC-004: README pomija nowe hooki ruff i sprawdzenie buildx

**ID:** DOC-004
**Location:** `README.md:36-38`
**Category:** Documentation
**Drift-class:** mechanical
**Fix-policy:** auto
**Effort:** trivial
**Status:** ✅ Fixed

**Problem:**
Linia 38 mówi „hook gitleaks przed commitem”, a `.pre-commit-config.yaml` uruchamia też `ruff check` i `ruff format`; linia 36 nie wymienia buildx wśród sprawdzeń `make doctor`.

**Impact:**
Drobne zaskoczenie przy nieudanym commicie.

**Remediation:**
Linia 38: „hooki gitleaks i ruff (check, format --check) przed commitem, raz po klonie”; linia 36: „… compose, buildx, pamięć”.

### [LOW] DOC-005: „Dokładne odtworzenie” Etapu 3 wskazuje commit z późniejszą zmianą labu

**ID:** DOC-005
**Location:** `evidence/etap-3/README.md:3`
**Category:** Documentation
**Drift-class:** decision
**Fix-policy:** needs-decision
**Effort:** trivial
**Status:** ✅ Fixed

**Problem:**
Nota obiecuje `git switch --detach 50e2e6b && make v1-analiza`; `50e2e6b` to merge T16, który dodał `atakujacy-z1` (profil `atak`) do `lab/v1/compose.yaml`, więc odtworzenie uruchamia dodatkowy kontener w Z1. Dowody Etapu 3 powstały w `78a591a` (T13), a sprawozdanie w `80636df` (T14).

**Impact:**
Odtworzenie nie jest dokładne (dodatkowy host w nagraniach Z1).

**Remediation:**
Wskazać `80636df` (lub `78a591a`) albo usunąć słowo „dokładne”.
