# Certyfikaty TLS brokerów MQTT (lab v1, T10)

Własne CA labu i certyfikaty serwerowe dla brokerów MQTT. Realizuje jednostronny TLS z tabeli
conduitów ([docs/architektura/strefy-i-conduity.md](../../../docs/architektura/strefy-i-conduity.md)):
broker przedstawia certyfikat podpisany naszym CA, a klient (CNC, PLC, CAD) weryfikuje go po CA.
Wzajemne uwierzytelnianie certyfikatami klientów (mTLS) to osobne zadanie T25.

## Generowanie

```bash
make v1-certs          # albo: bash lab/v1/certs/gen-certs.sh
```

Skrypt jest idempotentny — bez `--force` nic nie robi, gdy CA już istnieje (dlatego `make v1-up`
i CI mogą go wołać bez skutków ubocznych). Pełne odtworzenie: `bash lab/v1/certs/gen-certs.sh --force`.

Po wygenerowaniu:

```
ca/ca.crt, ca/ca.key                 własne CA labu
broker-lokalny/{ca.crt,*.crt,*.key}  cert A14 (SAN: broker-lokalny, 10.10.30.14) — montuje compose
chmura-mqtt/{ca.crt,*.crt,*.key}     cert A09 (SAN: chmura-mqtt, 203.0.113.10)
```

## Klucze prywatne nie trafiają do repozytorium

Wszystkie wygenerowane pliki są w [`.gitignore`](.gitignore); klucze łapie też reguła `*.key`
z głównego `.gitignore` i bramka `make gitleaks`. W repozytorium zostają tylko `gen-certs.sh`,
`.gitignore` i ten plik. W labie klucze mają prawa `644`, bo brokera w kontenerze czyta inny
użytkownik (`mosquitto`, uid 1883) — to akceptowalne dla symulacji, gdzie CA i klucze są efemeryczne.
