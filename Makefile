# Lab Wood-Tech CNC i kontrole jakości (wzorem secure-k8s-aiops). Te same cele uruchamia CI.
# Narzędzia w wersjach z mise.toml (make doctor sprawdza całość).
MAKEFLAGS += --no-print-directory

# Narzędzia w wersjach z mise.toml mają pierwszeństwo przed systemowymi, także bez aktywacji mise w powłoce.
export PATH := $(shell mise bin-paths 2>/dev/null | tr '\n' ':')$(PATH)

V0 := docker compose -f lab/v0/compose.yaml --profile atak
V1 := docker compose -f lab/v1/compose.yaml --profile atak
# Usługi labu v1 bez przejętego komputera biurowego (biuro-pc ma profil `atak`).
V1_USLUGI := fw-ot fw-it broker-lokalny broker-idmz cnc-1 cnc-2 plc-odpylanie hmi serwer cad-stacja chmura-mqtt bramka

# Obrazy labu (docker-bake.hcl). WT_REJESTR i WT_TAG wybierają nazwy obrazów w compose i skryptach;
# BUDUJ=nie stawia lab z obrazów pobranych przez make pull (np. z GHCR), bez budowania.
WT_REJESTR ?= wood-tech
WT_TAG ?= dev
export WT_REJESTR WT_TAG
BUDUJ ?= tak
# Lista obrazów = cele grupy `default` z docker-bake.hcl (jedno źródło prawdy: nowy cel bake trafia do skanu,
# publikacji i podpisu bez zmiany Makefile). Wyciągana tekstowo, więc działa bez Dockera.
OBRAZY := $(shell sed -n '/^group "default"/,/^}/{/targets/p;}' docker-bake.hcl | grep -Eo '"[a-z0-9-]+"' | tr -d '"')
ifeq ($(strip $(OBRAZY)),)
$(error nie znaleziono celów grupy default w docker-bake.hcl)
endif
# Skrypty powłoki sprawdzane przez shellcheck (make lint).
SKRYPTY := scripts/*.sh lab/v1/certs/gen-certs.sh lab/obrazy/router/start.sh lab/obrazy/atakujacy/brama.sh lab/obrazy/bramka/start.sh
ZBUDUJ := $(if $(filter tak,$(BUDUJ)),obrazy)
# up czeka na healthchecki (cnc, plc, zapory); usługa bez healthchecka jest gotowa, gdy działa.
UP := up -d --wait --wait-timeout 120
CZAS ?= 60

.PHONY: help doctor lint unit gitleaks trivy-config trivy-obrazy obrazy obrazy-publikuj gh-ruleset pull test-security test-segmentacja test-pki test-acl test-bramka test-hmi \
        test-v0 test-v1 test-tampering test-tampering-v1 test-odpylanie test-odpylanie-v1 \
        v0-up v0-up-atak v0-down v0-status v0-logs v0-mqtt v0-capture v0-nagranie v0-przeplywy v0-analiza \
        v1-certs v1-podpisy v1-up v1-up-atak v1-down v1-status v1-logs v1-analiza t16 t17 t17-os-czasu t19 t20 t21 t26 \
        up up-atak down t27-up t27-down t27-status t27-esp32 test-dashboard demo-weryfikuj demo-paczka demo-wczytaj

help:
	@echo "make up            caly lab v1 razem z dashboardem (v1-up i t27-up); widok: http://127.0.0.1:3000"
	@echo "make up-atak       jak make up, plus przejety komputer biurowy (v1-up-atak i t27-up)"
	@echo "make down          zatrzymuje dashboard i lab v1"
	@echo "make doctor        narzedzia z mise.toml, Docker bez sudo, compose, pamiec"
	@echo "make lint          ruff, shellcheck, hadolint, actionlint, zizmor"
	@echo "make unit          testy jednostkowe i dokumentacji (pusty zbior testow to blad)"
	@echo "make gitleaks      sekrety w calej historii HEAD"
	@echo "make trivy-config  bramka Trivy dla Dockerfile i konfiguracji (wyniki w reports/trivy/)"
	@echo "make trivy-obrazy  skan Trivy zbudowanych obrazow labu (najpierw make obrazy; wyniki w reports/trivy/)"
	@echo "make obrazy        buduje obrazy labu z docker-bake.hcl (WT_REJESTR, WT_TAG)"
	@echo "make obrazy-publikuj PUBLIKUJ_TAG=<tag> publikuje obrazy do GHCR z SBOM, provenance i podpisem cosign (robi to CI)"
	@echo "make gh-ruleset    tworzy albo aktualizuje rulesety z .github/rulesets/ (main i tagi v*; wymaga gh i praw admina)"
	@echo "make pull          pobiera obrazy labu z rejestru (np. WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc), potem BUDUJ=nie"
	@echo "make test-security testy bezpieczenstwa na dzialajacym labie v0 (najpierw make v0-up-atak)"
	@echo "make test-v0       wszystkie testy na dzialajacym labie v0 (najpierw make v0-up-atak)"
	@echo "make test-v1       wszystkie testy na dzialajacym labie v1 (najpierw make v1-up-atak)"
	@echo "make test-segmentacja testy segmentacji na dzialajacym labie v1 (najpierw make v1-up-atak)"
	@echo "make test-pki      testy TLS/PKI na dzialajacym labie v1 (najpierw make v1-up-atak)"
	@echo "make test-acl      testy kont i ACL MQTT na dzialajacym labie v1 (najpierw make v1-up-atak)"
	@echo "make test-bramka   testy bramki Node-RED do chmury na dzialajacym labie v1 (najpierw make v1-up-atak)"
	@echo "make test-hmi      T35: panel HMI w Z3 steruje CNC i PLC, inne strefy nie (najpierw make v1-up-atak)"
	@echo "make test-tampering    T16: podmiana G-code w locie udana w v0 (najpierw make v0-up-atak)"
	@echo "make test-tampering-v1 T16: ten sam atak z biura i z wnetrza Z1 nieudany w v1 (najpierw make v1-up-atak)"
	@echo "make test-odpylanie    T26: zapis cewki z biura wylacza odpylanie w v0 (najpierw make v0-up-atak)"
	@echo "make test-odpylanie-v1 T26: z biura brak drogi do PLC, z panelu HMI zapis przechodzi (najpierw make v1-up-atak)"
	@echo "make t26           eksperyment T26: falszywe wylaczenie odpylania w 3 pozycjach, pomiar pylu do evidence/etap-4/t26/ (ok. 6 min)"
	@echo "make t16           eksperyment T16: nagranie 3 pozycji ataku i zrzuty do evidence/etap-4/ (ok. 4 min; po korekcie T28-T33 pozycja C jest nieudana, dowody sprzed korekty: commit 2539592)"
	@echo "make t17           T17: incydent z wnetrza Z1 w v1, slady ze wszystkich zrodel i os czasu w evidence/etap-4/ (ok. 6 min; po korekcie T28-T33 pozycja C jest nieudana, dowody sprzed korekty: commit 2539592)"
	@echo "make t17-os-czasu  T17: os czasu od nowa z plikow t17-* w evidence/etap-4/ (bez labu)"
	@echo "make t19           T19: zbiory pradu wrzeciona do Edge Impulse w edge-ai/dane/ (bez labu, kilka sekund)"
	@echo "make t20           T20: model anomalii pradu, int8, metryki i naglowek C w edge-ai/model/ (bez labu, kilka sekund)"
	@echo "make t21           T21: firmware ESP32 z modelem T20 w QEMU bez sieci, log UART i opoznienia w evidence/etap-5/ (obraz ESP-IDF ok. 4 GB, potem ok. 1 min)"
	@echo "make demo-weryfikuj cosign verify obrazow WT_REJESTR/<obraz>:WT_TAG (T24, docs/demo.md)"
	@echo "make demo-paczka   T24: docker save wszystkich obrazow labu do DEMO_PACZKA (plan B bez sieci)"
	@echo "make demo-wczytaj  T24: docker load z DEMO_PACZKA"
	@echo "make t27-up        T27: dashboard bezpieczenstwa (Grafana, Loki, Alloy) na http://127.0.0.1:3000, logi labu z hosta"
	@echo "make t27-esp32     T27: powtorka logu UART ESP32 z T21 (UART=$(UART)) do dashboardu"
	@echo "make t27-down      T27: zatrzymuje dashboard"
	@echo "make t27-status    czy logi labu v1 docieraja do Loki (wiersze na usluge z ostatnich 5 min)"
	@echo "make test-dashboard T27: testy dashboardu na dzialajacym labie v1 (najpierw make v1-up-atak t27-up)"
	@echo "make v0-up         lab v0 (siec niebezpieczna): router, chmura MQTT, CNC x2, PLC, serwer, stacja CAD"
	@echo "make v0-up-atak    jak v0-up, plus przejety komputer biurowy (biuro-pc)"
	@echo "make v0-status     kontenery i zuzycie pamieci"
	@echo "make v0-logs       logi JSON symulatorow (Ctrl+C konczy)"
	@echo "make v0-mqtt       podglad wszystkich wiadomosci MQTT w chmurze (Ctrl+C konczy)"
	@echo "make v0-capture    zapis ruchu sieci zakladu do evidence/v0-<data>.pcap (CZAS=$(CZAS) s, wymaga sudo)"
	@echo "make v0-nagranie   start labu z nagrywaniem obu sieci od pierwszego pakietu (CZAS=$(CZAS) s, bez sudo)"
	@echo "make v0-przeplywy  polaczenia widoczne w pliku pcap (PCAP=plik.pcap), do porownania z tabela przeplywow"
	@echo "make v0-analiza    nagranie v0 ze scenariuszem ataku z biura i zrzuty tshark do evidence/etap-3/ (ok. 2 min)"
	@echo "make v0-down       zatrzymuje i usuwa kontenery i sieci labu v0"
	@echo "make v1-certs      wlasne CA i certy TLS labu v1 (brokery, serwer, obrabiarki, klienci MQTT; klucze lokalnie)"
	@echo "make v1-podpisy    klucz wydania i podpisy programow G-code labu v1 (KO11; klucz zostaje lokalnie)"
	@echo "make v1-up         lab v1 (siec zabezpieczona): strefy, dwie zapory nftables, lokalny broker"
	@echo "make v1-up-atak    jak v1-up, plus przejety komputer biurowy w strefie biura (biuro-pc)"
	@echo "make v1-status     kontenery i zuzycie pamieci labu v1"
	@echo "make v1-logs       logi JSON symulatorow labu v1 (Ctrl+C konczy)"
	@echo "make v1-analiza    nagranie v1 z tym samym scenariuszem ataku z biura co v0 i zrzuty tshark do evidence/etap-3/ (ok. 3 min)"
	@echo "make v1-down       zatrzymuje i usuwa kontenery i sieci labu v1"

doctor:
	@bash scripts/doctor.sh

# Lint (job lint): ruff (reguły w pyproject.toml), shellcheck, hadolint (.hadolint.yaml), actionlint i zizmor.
# Lokalnie zizmor działa offline; CI uruchamia audyty online (make lint ZIZMOR_OPCJE= z GH_TOKEN).
ZIZMOR_OPCJE ?= --offline
lint:
	ruff check
	ruff format --check
	shellcheck $(SKRYPTY)
	hadolint lab/obrazy/*/Dockerfile
	actionlint
	zizmor $(ZIZMOR_OPCJE) .github/workflows

# Testy jednostkowe (job unit). --locked: błąd, gdy uv.lock nie pasuje do pyproject.toml.
# Pusty zbiór testów (kod 5 pytesta) jest błędem.
unit:
	uv run --locked pytest

# Sekrety w całej historii HEAD (job secrets). Ważne od Etapu 3: klucze prywatne CA i certyfikatów nie mogą trafić do repo.
gitleaks:
	gitleaks git --no-banner --redact --verbose --log-opts="--diff-merges=first-parent HEAD" .

# Bramka Trivy (job config): Dockerfile i konfiguracje w repozytorium; kod 1 przy HIGH albo CRITICAL spoza .trivyignore.yaml.
# Pełny raport (wszystkie poziomy) w reports/trivy/config.json.
trivy-config:
	@mkdir -p reports/trivy
	trivy config --quiet --skip-dirs .venv --ignorefile .trivyignore.yaml --format json --output reports/trivy/config.json .
	trivy config --quiet --skip-dirs .venv --ignorefile .trivyignore.yaml --exit-code 1 --severity HIGH,CRITICAL .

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

# Publikacja obrazów (job publikacja w CI): bake --push z SBOM i provenance, podpis cosign keyless (OIDC GitHub
# Actions), weryfikacja podpisów i dopiero potem alias (main albo vX.Y.Z) na ten sam digest. Wymaga docker
# login do rejestru i cosign z mise. Istniejący tag PUBLIKUJ_TAG (sha-<commit>) nie jest nadpisywany: budowane
# są tylko brakujące obrazy, a dla istniejących używamy ich dotychczasowego digestu.
# Kolejność: (1) digesty wszystkich obrazów, (2) podpis wszystkich, (3) cosign verify wszystkich z tożsamością
# jak w README, (4) aliasy. Błąd na dowolnym kroku przerywa recepturę przed przesunięciem aliasów.
# PUBLIKUJ_TAG i PUBLIKUJ_ALIAS trafiają do powłoki tylko przez środowisko i są walidowane (nazwa tagu OCI).
PUBLIKUJ_REJESTR ?= ghcr.io/l3x1cn/iot-ot-wood-tech-cnc
PUBLIKUJ_TOZSAMOSC := ^https://github\.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/\.github/workflows/ci\.yml@refs/(heads/main|tags/v.+)$$
PUBLIKUJ_OIDC := https://token.actions.githubusercontent.com
export PUBLIKUJ_TAG PUBLIKUJ_ALIAS
obrazy-publikuj:
	@set -e; \
	re='^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$$'; \
	test -n "$$PUBLIKUJ_TAG" || { echo "podaj PUBLIKUJ_TAG, np. make obrazy-publikuj PUBLIKUJ_TAG=sha-abc"; exit 1; }; \
	printf '%s\n' "$$PUBLIKUJ_TAG" | grep -Eq "$$re" || { echo "niepoprawny PUBLIKUJ_TAG"; exit 1; }; \
	if [ -n "$$PUBLIKUJ_ALIAS" ]; then \
	  printf '%s\n' "$$PUBLIKUJ_ALIAS" | grep -Eq "$$re" || { echo "niepoprawny PUBLIKUJ_ALIAS"; exit 1; }; \
	fi; \
	brak=""; \
	for obraz in $(OBRAZY); do \
	  if docker buildx imagetools inspect "$(PUBLIKUJ_REJESTR)/$$obraz:$$PUBLIKUJ_TAG" >/dev/null 2>&1; then \
	    echo "$$obraz:$$PUBLIKUJ_TAG już istnieje w rejestrze: nie nadpisuję"; \
	  else brak="$$brak $$obraz"; fi; \
	done; \
	if [ -n "$$brak" ]; then \
	  WT_REJESTR=$(PUBLIKUJ_REJESTR) WT_TAG="$$PUBLIKUJ_TAG" WT_ATTEST=tak docker buildx bake --push $$brak; \
	fi; \
	obrazy_z_digestem=""; \
	for obraz in $(OBRAZY); do \
	  ref=$(PUBLIKUJ_REJESTR)/$$obraz; \
	  digest=$$(docker buildx imagetools inspect "$$ref:$$PUBLIKUJ_TAG" --format '{{.Manifest.Digest}}'); \
	  test -n "$$digest" || { echo "brak digestu $$ref:$$PUBLIKUJ_TAG"; exit 1; }; \
	  obrazy_z_digestem="$$obrazy_z_digestem $$ref@$$digest"; \
	done; \
	for ref in $$obrazy_z_digestem; do cosign sign --yes "$$ref"; done; \
	for ref in $$obrazy_z_digestem; do \
	  cosign verify "$$ref" --certificate-identity-regexp '$(PUBLIKUJ_TOZSAMOSC)' \
	    --certificate-oidc-issuer $(PUBLIKUJ_OIDC) >/dev/null; \
	done; \
	if [ -n "$$PUBLIKUJ_ALIAS" ]; then \
	  for ref in $$obrazy_z_digestem; do \
	    docker buildx imagetools create --tag "$${ref%@*}:$$PUBLIKUJ_ALIAS" "$$ref"; \
	  done; \
	fi

# Rulesety repozytorium (.github/rulesets/*.json: main i tagi): tworzy albo aktualizuje przez gh każdy z nich,
# nazwa z pola "name" pliku (wymaga praw admina). Ruleset tagów v* zabrania tworzenia, przesuwania i usuwania
# tagów wszystkim poza rolą admina (bypass); tag wydania zakłada więc właściciel, a job publikacja i tak
# publikuje tylko commit osiągalny z main.
GH_REPO ?= l3x1cn/Iot-Ot-Wood-Tech-CNC
gh-ruleset:
	@set -e; \
	for plik in .github/rulesets/*.json; do \
	  nazwa=$$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["name"])' "$$plik"); \
	  id=$$(gh api repos/$(GH_REPO)/rulesets --paginate --jq ".[] | select(.name == \"$$nazwa\") | .id"); \
	  if [ -n "$$id" ]; then gh api --method PUT repos/$(GH_REPO)/rulesets/$$id --input "$$plik" >/dev/null; \
	  else gh api --method POST repos/$(GH_REPO)/rulesets --input "$$plik" >/dev/null; fi; \
	  echo "ruleset $$nazwa zastosowany w $(GH_REPO)"; \
	done

# Obrazy labu z docker-bake.hcl (sim, router, atakujacy, bramka) do lokalnego demona Dockera.
obrazy:
	docker buildx bake --load

# Pobranie obrazów labu z rejestru, np. make pull WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=main;
# potem lab startuje bez budowania: make v1-up BUDUJ=nie z tymi samymi zmiennymi.
pull:
	$(V0) pull
	$(V1) pull
	$(MONITORING) pull

# T24: scenariusz demo na obronę (docs/demo.md). Obrazy z rejestru zamiast budowania: weryfikacja podpisów cosign
# (tożsamość jak przy publikacji: ci.yml z main albo tagu v*), paczka na plan B bez sieci i jej wczytanie.
DEMO_PACZKA ?= demo/obrazy-$(WT_TAG).tar
demo-weryfikuj:
	@for obraz in $(OBRAZY); do \
	  cosign verify "$(WT_REJESTR)/$$obraz:$(WT_TAG)" --certificate-identity-regexp '$(PUBLIKUJ_TOZSAMOSC)' \
	    --certificate-oidc-issuer $(PUBLIKUJ_OIDC) >/dev/null || { echo "podpis $$obraz:$(WT_TAG) NIE przechodzi"; exit 1; }; \
	  echo "podpis $$obraz:$(WT_TAG): OK"; \
	done

demo-paczka:
	@mkdir -p $(dir $(DEMO_PACZKA))
	docker save -o $(DEMO_PACZKA) $$( { $(V0) config --images; $(V1) config --images; $(MONITORING) config --images; } | sort -u)
	@ls -lh $(DEMO_PACZKA)

demo-wczytaj:
	docker load -i $(DEMO_PACZKA)

# Wszystkie testy na działającym labie (joby e2e-v0 i e2e-v1); markery v0/v1 nadaje tests/security/conftest.py.
test-v0:
	@mkdir -p reports
	uv run --locked pytest tests/security -m v0 -v --junitxml=reports/junit-v0.xml

test-v1:
	@mkdir -p reports
	uv run --locked pytest tests/security -m v1 -v --junitxml=reports/junit-v1.xml

# Testy na działającym labie (podzbiór make test-v0): tests/security, marker security; raport JUnit w reports/.
test-security:
	@mkdir -p reports
	uv run --locked pytest tests/security -m security -v --junitxml=reports/junit-security.xml

# Testy segmentacji labu v1 (podzbiór make test-v1): tests/security, marker segmentacja; najpierw make v1-up-atak.
test-segmentacja:
	@mkdir -p reports
	uv run --locked pytest tests/security -m segmentacja -v --junitxml=reports/junit-segmentacja.xml

# Testy TLS/PKI labu v1 (podzbiór make test-v1): tests/security, marker pki; najpierw make v1-up-atak.
test-pki:
	@mkdir -p reports
	uv run --locked pytest tests/security -m pki -v --junitxml=reports/junit-pki.xml

# Testy kont i ACL MQTT labu v1 (podzbiór make test-v1): tests/security, marker acl; najpierw make v1-up-atak.
test-acl:
	@mkdir -p reports
	uv run --locked pytest tests/security -m acl -v --junitxml=reports/junit-acl.xml

# Testy bramki Node-RED do chmury labu v1 (podzbiór make test-v1): tests/security, marker bramka; najpierw make v1-up-atak.
test-bramka:
	@mkdir -p reports
	uv run --locked pytest tests/security -m bramka -v --junitxml=reports/junit-bramka.xml

# T27: dashboard bezpieczeństwa (lab/monitoring). Osobny projekt compose poza strefami labu: Alloy czyta pliki
# logów kontenerów z hosta i wypycha je do Loki, Grafana pokazuje widok z ostatniej godziny na 127.0.0.1:3000.
MONITORING := docker compose -f lab/monitoring/compose.yaml
UART ?= evidence/etap-5/t21-uart.log
# Katalog logów kontenerów na hoście: z docker info, bo przy innym data-root albo Dockerze rootless nie jest to
# /var/lib/docker/containers, a wtedy Alloy czytałby pusty katalog i dashboard nie miałby danych.
ifndef WT_LOGI_DOCKERA
WT_LOGI_DOCKERA := $(shell docker info --format '{{.DockerRootDir}}' 2>/dev/null | grep . || echo /var/lib/docker)/containers
endif
export WT_LOGI_DOCKERA
t27-up:
	$(MONITORING) up -d --wait --wait-timeout 120
	@for i in $$(seq 60); do curl -fs http://127.0.0.1:3100/ready >/dev/null && break; sleep 2; done; \
	  curl -fs http://127.0.0.1:3100/ready >/dev/null || { echo "Loki nie jest gotowe"; exit 1; }
	@echo "dashboard: http://127.0.0.1:3000 (Praca zakladu, Bezpieczenstwo zakladu)"

# Czy logi labu v1 docierają do Loki: wiersze na usługę z ostatnich 5 min. Czeka do 60 s na pierwsze wiersze
# (Alloy zaczyna czytać pliki kilka sekund po starcie); brak wierszy to błąd z podpowiedzią, gdzie szukać.
t27-status:
	@python3 scripts/stan_dashboardu.py

# Cały lab v1 razem z dashboardem jednym poleceniem (T44).
up: v1-up t27-up t27-status

up-atak: v1-up-atak t27-up t27-status

down: t27-down v1-down

t27-down:
	$(MONITORING) down

# ESP32 z T21 nie ma sieci (alarm jest lokalny), więc jego log UART trafia do dashboardu z hosta: krótki kontener
# bez sieci wypisuje log z make t21 na stdout z etykietą usługi esp32-t21, a Alloy go odczytuje.
t27-esp32:
	@test -f "$(UART)" || { echo "brak $(UART): najpierw make t21"; exit 1; }
	docker rm -f wt-t27-esp32 >/dev/null 2>&1 || true
	docker run --name wt-t27-esp32 --network none --read-only \
	  --label com.docker.compose.project=wt-t21 --label com.docker.compose.service=esp32-t21 \
	  --log-driver json-file --log-opt labels=com.docker.compose.service,com.docker.compose.project \
	  -v "$(abspath $(UART)):/uart.log:ro" --entrypoint cat $(WT_REJESTR)/atakujacy:$(WT_TAG) /uart.log >/dev/null
	@sleep 10
	docker rm wt-t27-esp32 >/dev/null

# T27: testy dashboardu (podzbiór make test-v1): tests/security, marker dashboard; najpierw make v1-up-atak t27-up.
test-dashboard:
	@mkdir -p reports
	uv run --locked pytest tests/security -m dashboard -v --junitxml=reports/junit-dashboard.xml

# T35: panel operatora HMI A10 w Z3 (podzbiór make test-v1): tests/security, marker hmi; najpierw make v1-up-atak.
test-hmi:
	@mkdir -p reports
	uv run --locked pytest tests/security -m hmi -v --junitxml=reports/junit-hmi.xml

# Eksperyment T16: podmiana G-code w locie udana w labie v0 (podzbiór make test-v0); najpierw make v0-up-atak.
test-tampering:
	@mkdir -p reports
	uv run --locked pytest tests/security -m "tampering and v0" -v --junitxml=reports/junit-tampering.xml

# Eksperyment T16: ten sam atak z biura i z wnętrza Z1 nieudany w labie v1 (podzbiór make test-v1); najpierw make v1-up-atak.
test-tampering-v1:
	@mkdir -p reports
	uv run --locked pytest tests/security -m "tampering and v1" -v --junitxml=reports/junit-tampering-v1.xml

# Eksperyment T26: wyłączenie odpylania z biura w v0 (podzbiór make test-v0); najpierw make v0-up-atak.
test-odpylanie:
	@mkdir -p reports
	uv run --locked pytest tests/security -m "odpylanie and v0" -v --junitxml=reports/junit-odpylanie.xml

# Eksperyment T26 w v1: biuro bez drogi do PLC, panel HMI z zapisem (podzbiór make test-v1); najpierw make v1-up-atak.
test-odpylanie-v1:
	@mkdir -p reports
	uv run --locked pytest tests/security -m "odpylanie and v1" -v --junitxml=reports/junit-odpylanie-v1.xml

v0-up: $(ZBUDUJ)
	$(V0) $(UP) cnc-1 cnc-2 plc-odpylanie serwer cad-stacja

v0-up-atak: $(ZBUDUJ)
	$(V0) $(UP)

v0-down:
	$(V0) down

# Certyfikaty TLS labu v1 (T10, T29, T25): wlasne CA, certy serwerowe (brokery, serwer, obrabiarki) i klientow MQTT
# (mTLS: urzadzenia, panel HMI, most A14, bramka, klient chmury), generowane skryptem.
# Idempotentne; klucze prywatne zostaja lokalnie (.gitignore, bramka gitleaks). v1-up* wolaja je same (prereq).
v1-certs:
	@bash lab/v1/certs/gen-certs.sh

# Podpis wydania programów G-code (T30, KO11): klucz Ed25519 i podpisy w lab/v1/secrets/podpis (poza repo).
# Idempotentne: klucz powstaje raz, podpisy Ed25519 są deterministyczne. v1-up* wołają je same.
PODPIS := lab/v1/secrets/podpis
v1-podpisy:
	PYTHONPATH=lab/obrazy/sim uv run --locked python -m wtsim.podpis klucz $(PODPIS)
	PYTHONPATH=lab/obrazy/sim uv run --locked python -m wtsim.podpis podpisz $(PODPIS)/gcode-wydanie.key lab/wspolne/projekty $(PODPIS)/podpisy

v1-up: v1-certs v1-podpisy $(ZBUDUJ)
	$(V1) $(UP) $(V1_USLUGI)

v1-up-atak: v1-certs v1-podpisy $(ZBUDUJ)
	$(V1) $(UP)

v1-down:
	$(V1) down

# Analiza ruchu v1 (T13): ten sam scenariusz ataku z przejętego komputera biurowego co v0-analiza, na sieci
# zabezpieczonej. Nagrywa strefy Z1, Z2, Z4, Z6 i internet, zrzuty tshark, konsola atakującego, logi labu
# i liczniki zapór. Wynik w evidence/etap-3/. Lab musi być wyłączony (make v1-down); skrypt zatrzymuje go na końcu.
v1-analiza:
	@bash scripts/analiza_v1.sh

v1-status:
	$(V1) ps
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $$($(V1) ps -q)

v1-logs:
	$(V1) logs -f cnc-1 cnc-2 plc-odpylanie cad-stacja

v0-status:
	$(V0) ps
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $$($(V0) ps -q)

v0-logs:
	$(V0) logs -f cnc-1 cnc-2 plc-odpylanie cad-stacja

v0-mqtt:
	$(V0) exec chmura-mqtt mosquitto_sub -h localhost -t '#' -v

v0-capture:
	@mkdir -p evidence
	sudo timeout $(CZAS) tcpdump -i wt0-zaklad -w evidence/v0-$$(date +%Y%m%d-%H%M%S).pcap || true

# Start labu z nagrywaniem od pierwszego pakietu, na obu sieciach (wt0-zaklad i wt0-internet), bez sudo
# i bez tcpdump na hoście: tcpdump z obrazu routera w sieci hosta. Lab musi być wyłączony (make v0-down).
# Wynik: evidence/v0-<data>-zaklad.pcap i evidence/v0-<data>-internet.pcap.
NAGRYWARKA = docker run -d --rm --no-healthcheck --net host --cap-add NET_RAW --cap-add NET_ADMIN -v "$(CURDIR)/evidence:/cap" \
	--entrypoint timeout
v0-nagranie: $(ZBUDUJ)
	@mkdir -p evidence
	$(V0) up --no-start cnc-1 cnc-2 plc-odpylanie serwer cad-stacja
	@t=$$(date +%Y%m%d-%H%M%S); \
	for siec in zaklad internet; do \
	  $(NAGRYWARKA) --name wt-nagranie-$$siec $(WT_REJESTR)/router:$(WT_TAG) $(CZAS) \
	    tcpdump -i wt0-$$siec -nn -U -w /cap/v0-$$t-$$siec.pcap >/dev/null; \
	done; \
	sleep 2; $(V0) up -d cnc-1 cnc-2 plc-odpylanie serwer cad-stacja; \
	echo "nagrywanie $(CZAS) s do evidence/v0-$$t-zaklad.pcap i evidence/v0-$$t-internet.pcap"; \
	docker wait wt-nagranie-zaklad wt-nagranie-internet >/dev/null

# Połączenia widoczne w nagraniu: początki połączeń TCP i datagramy UDP, każde raz.
# Porównujemy je z tabelą przepływów w docs/architektura/przeplywy-danych.md. tcpdump z obrazu routera.
v0-przeplywy:
	@test -n "$(PCAP)" || { echo "podaj plik: make v0-przeplywy PCAP=evidence/v0-<data>-zaklad.pcap"; exit 1; }
	@docker run --rm -v "$(CURDIR):/repo:ro" -w /repo --entrypoint tcpdump $(WT_REJESTR)/router:$(WT_TAG) \
	  -nn -q -r $(PCAP) 'tcp[tcpflags] == tcp-syn or udp' 2>/dev/null | python3 scripts/przeplywy.py

# Analiza ruchu v0 (T08): start labu z biurem i nagrywaniem obu sieci, scenariusz z przejętego komputera
# biurowego (podsłuch MQTT, zapis cewki PLC, wstrzyknięcie STOP/START dla cnc-1), zrzuty tshark w obrazie
# atakującego. Wynik w evidence/etap-3/. Lab musi być wyłączony (make v0-down); skrypt zatrzymuje go na końcu.
v0-analiza:
	@bash scripts/analiza_v0.sh

# Eksperyment T16 (Tampering G-code): trzy pozycje atakującego — podmiana w locie z biura w v0 (udana),
# ten sam atak z biura w v1 (nieudany, segmentacja) i podmiana z wnętrza strefy Z1 w v1 (nieudana po KO11:
# HTTPS i podpis wydania). Nagrywa sieci, zrzuca tshark, logi labu i liczniki zapór do evidence/etap-4/po-korekcie/
# (T34; migawka sprzed korekty w evidence/etap-4/ zostaje). Oba laby muszą być wyłączone (make v0-down v1-down);
# skrypt zatrzymuje je na końcu.
t16:
	@bash scripts/eksperyment_t16.sh

# Eksperyment T26: fałszywa komenda wyłączenia odpylania (cewka 0 PLC) z biura v0, z biura v1 i z panelu HMI v1.
# Wynik: evidence/etap-4/t26/. Oba laby muszą być wyłączone (make v0-down v1-down); skrypt je zatrzymuje.
t26:
	@bash scripts/eksperyment_t26.sh

# Logi incydentu T17: incydent z T16 (podmiana G-code z wnętrza strefy Z1, lab v1) z okresem normalnej pracy
# przed i po ataku. Ślady obrabiarki, stacji CAD, brokera A14 (log i telemetria), zapory fw-ot, tablic ARP
# i nagrania strefy Z1, a z nich oś czasu i telemetria z etykietą pod AI (Etap 5).
# Wynik: evidence/etap-4/po-korekcie/t17-* (T34).
# Lab v1 musi być wyłączony (make v1-down); skrypt zatrzymuje go na końcu.
t17:
	@bash scripts/logi_incydentu_t17.sh

# Oś czasu T17 od nowa z zebranych plików (bez labu), np. po zmianie reguł wskaźników.
# Domyślnie dowody po korekcie; migawka sprzed korekty: make t17-os-czasu T17_WYJSCIE=evidence/etap-4.
T17_WYJSCIE ?= evidence/etap-4/po-korekcie
t17-os-czasu:
	python3 scripts/os_czasu_incydentu.py $(T17_WYJSCIE) \
	  --legalny $$(sha256sum lab/wspolne/projekty/blat-stolu.nc | cut -d' ' -f1)

# Zbiory prądu wrzeciona T19 do Edge Impulse (Etap 5): trening tylko z pracy normalnej, test z normą i anomaliami
# w stylu ataku T16. Model prądu z wtsim.cnc, próbkowanie 10 Hz, stałe ziarna. Wynik: edge-ai/dane/.
t19:
	uv run --locked python scripts/dane_pradu_t19.py

# T20: model detekcji anomalii z edge-ai/dane (K-means na cechach okien, jak impuls Edge Impulse), int8, metryki.
t20:
	uv run --locked python scripts/model_anomalii_t20.py

# T21: firmware edge-ai/firmware (ESP-IDF w przypiętym obrazie espressif/idf) na emulowanym ESP32 w QEMU, bez sieci.
# Odtwarza próbki testowe T19, alarm lokalny w logu UART. Wynik: $(T21_WYJSCIE)/t21-uart.log i t21-wyniki.csv.
T21_WYJSCIE ?= evidence/etap-5
t21:
	WT_WYJSCIE=$(abspath $(T21_WYJSCIE)) bash scripts/esp32_t21.sh
