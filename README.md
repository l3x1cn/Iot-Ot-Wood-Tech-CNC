# Iot-Ot-Wood-Tech-CNC

Cyber-Ochrona IoT/OT — projekt laboratoryjny, Scenariusz 4: zautomatyzowana fabryka mebli „Wood-Tech CNC”.

Całe środowisko jest symulowane w Dockerze na jednej maszynie wirtualnej z Debianem (8 GB RAM, 4 CPU): obrabiarki CNC, PLC odpylania, węzeł ESP32 z czujnikiem prądu, router, broker MQTT, bramka Node-RED i „chmura”. Pracujemy w dwóch krokach: najpierw stawiamy sieć celowo niebezpieczną (`v0`, stan as-is z opisu scenariusza), szukamy w niej podatności i atakujemy ją, a potem budujemy wersję zabezpieczoną (`v1`) i powtarzamy te same testy.

- Karta projektu (scenariusz, zakres, kryteria oceny): [docs/karta-projektu.md](docs/karta-projektu.md)
- Zadania: [Issues](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/issues), etapy: [Milestones](https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/milestones)
- Backlog (migawka Issues według etapów): [docs/backlog.md](docs/backlog.md)
- Lab (topologia, uruchomienie, Wireshark): [lab/README.md](lab/README.md)
- Architektura (inwentaryzacja aktywów, przepływy danych, Purdue, strefy): [docs/architektura/](docs/architektura/)
- Model zagrożeń (STRIDE, MITRE ATT&CK for ICS, kontrole `v1`): [docs/bezpieczenstwo.md](docs/bezpieczenstwo.md)
- Sprawozdania cząstkowe: [docs/sprawozdania/](docs/sprawozdania/)

## Status projektu

> Po każdym etapie oddajemy prowadzącemu sprawozdanie cząstkowe. Sprawozdania cząstkowe są w [docs/sprawozdania/](docs/sprawozdania/), a na końcu składamy je w jedno [sprawozdanie końcowe](docs/sprawozdanie-koncowe.md).

| Etap | Zakres | Stan | Sprawozdanie cząstkowe |
|---|---|---|---|
| Przygotowanie | szkielet repozytorium, lab `v0` (sieć niebezpieczna) | zrobione | — |
| Etap 1 | inwentaryzacja aktywów (Asset Inventory), Data Flow Diagram | zrobione | [etap-1-2.md](docs/sprawozdania/etap-1-2.md) |
| Etap 2 | model Purdue, strefy i kanały (Zones & Conduits), granice zaufania, SL-T | zrobione | [etap-1-2.md](docs/sprawozdania/etap-1-2.md) |
| Etap 3 | bezpieczeństwo komunikacji: MQTT z TLS, certyfikaty, ACL, Wireshark przed i po | zrobione | [etap-3.md](docs/sprawozdania/etap-3.md) |
| Etap 4 | STRIDE, MITRE ATT&CK for ICS, kontrolowany incydent (Tampering G-code), logi | zrobione | [etap-4.md](docs/sprawozdania/etap-4.md) |
| Korekta architektury | izolacja labu od hosta, PKI zgodne z RFC 5280, podpis G-code i HTTPS (KO11), C07 jako push (KO12), testy spójności, CI/CD z publikacją obrazów (T28–T33), dowody Etapu 4 po korekcie (T34) | zrobione | — |
| Etap 5 | Edge AI: dane prądu wrzeciona, model TinyML, kwantyzacja, alarm lokalny na ESP32 | zrobione | [etap-5.md](docs/sprawozdania/etap-5.md) |
| Obrona | sprawozdanie końcowe, ograniczenia rozwiązania, [scenariusz demo](docs/demo.md) na podpisanych obrazach z GHCR | zrobione | [sprawozdanie-koncowe.md](docs/sprawozdanie-koncowe.md) |
| Rozszerzenia | panel operatora HMI A10 w strefie Z3 (T35), mTLS klientów MQTT (T25); drugi scenariusz ataku i dashboard (T26, T27) | w toku | — |

## Przygotowanie środowiska

Wymagania: Debian z Docker Engine z pluginami compose i buildx (użytkownik w grupie `docker`), [mise](https://mise.jdx.dev/getting-started.html) 2026.11.9 lub nowsze, git, GNU make, tcpdump, openssl.

```bash
mise install                  # narzędzia w wersjach z mise.toml
make doctor                   # narzędzia, Docker bez sudo, compose, buildx, pamięć
uv sync                       # Python 3.13 i zależności w .venv
uvx pre-commit@4.7.0 install  # hooki gitleaks i ruff (check, format --check) przed commitem, raz po klonie
```

## Szybki start

```bash
make v0-up-atak      # sieć niebezpieczna v0 z przejętym komputerem biurowym
make test-v0         # wszystkie testy na labie v0 (raport w reports/)
make v0-mqtt         # telemetria widoczna w brokerze „w chmurze”
make v0-down
```

## Obrazy labu w GHCR

Push na `main` i tag `v*` publikuje obrazy `ghcr.io/l3x1cn/iot-ot-wood-tech-cnc/{sim,router,atakujacy,bramka}` (tagi `sha-<commit>` oraz `main` albo `vX.Y.Z`) z SBOM i provenance, podpisane cosign bez kluczy (keyless, tożsamość workflow GitHub). Obrazy pochodzą z commita, który przeszedł CI: job publikacji startuje dopiero po zaliczeniu testów i skanów, ale buduje obrazy od nowa z tych samych źródeł (ze wspólnym cache'em warstw), a nie wypycha tych, które testował job `obrazy`. Lab bez budowania:

```bash
make pull WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=main
make v1-up BUDUJ=nie WT_REJESTR=ghcr.io/l3x1cn/iot-ot-wood-tech-cnc WT_TAG=main
cosign verify ghcr.io/l3x1cn/iot-ot-wood-tech-cnc/sim:main \
  --certificate-identity-regexp '^https://github\.com/l3x1cn/Iot-Ot-Wood-Tech-CNC/\.github/workflows/ci\.yml@refs/(heads/main|tags/v.+)$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Weryfikacja przyjmuje tylko podpis złożony przez workflow `ci.yml` z `main` albo z tagu `v*` tego repozytorium; obraz podpisany z innej gałęzi, workflow albo forka nie przejdzie.

## Jak pracujemy

- Zadanie to issue `Txx` z formularza „Zadanie” (cel, kontekst i założenia, zakres, kryteria akceptacji ze sprawdzeniem, dowody, Definition of Done). Jeden issue to jeden PR z gałęzi `txx-krotki-opis` z `Closes #N` (szablon PR).
- `main` chroni ruleset (`.github/rulesets/main.json`, `make gh-ruleset`): tylko przez PR, wymagany check `ci-ok`, bez force-push i usuwania.
- Przed PR: `make lint unit gitleaks trivy-config`, przy zmianach w labie `make v0-up-atak test-v0`, `make v1-up-atak test-v1` i `make obrazy trivy-obrazy`; PR tylko z dokumentacją pomija obrazy i e2e.
- Klucze prywatne i hasła nigdy nie trafiają do repozytorium: blokuje je hook gitleaks i job `secrets`.
- PR kończący etap aktualizuje tabelę „Status projektu” i dodaje sprawozdanie cząstkowe według [szablonu](docs/sprawozdania/README.md).
- Dowody (pliki pcap, logi, zrzuty ekranu) trafiają do `evidence/<etap>/` i są linkowane ze sprawozdania.
- Materiały prowadzącego (PDF, dashboard) traktujemy jako punkt odniesienia; numeracja etapów jest zgodna z PDF.
