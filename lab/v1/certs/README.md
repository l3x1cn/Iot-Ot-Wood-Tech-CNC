# Certyfikaty TLS labu v1 (T10, T29)

Własne CA labu i certyfikaty serwerowe: brokerów MQTT (A14, A18, A09), serwera projektów (F04) oraz
obrabiarek (C01). Realizuje jednostronny TLS z tabeli conduitów
([docs/architektura/strefy-i-conduity.md](../../../docs/architektura/strefy-i-conduity.md)): serwer
przedstawia certyfikat podpisany naszym CA, a klient (CNC, PLC, CAD, bramka) weryfikuje go po CA.
Wzajemne uwierzytelnianie certyfikatami klientów (mTLS) to osobne zadanie T25.

## Generowanie

```bash
make v1-certs          # albo: bash lab/v1/certs/gen-certs.sh [--force]
```

Skrypt jest idempotentny: tworzy tylko brakujące certyfikaty, więc `make v1-up` i CI mogą go wołać
bez skutków ubocznych (ponowne uruchomienie nie zmienia CA). `--force` tworzy całe PKI od nowa.
Gdy CA ma inną wersję PKI niż skrypt (`ca/WERSJA`, obecnie `2`) albo nie ma znacznika wersji
(PKI z T10), skrypt sam odtwarza całe PKI. Katalog wyjściowy zmienia zmienna `WT_CERTS_KATALOG`
(używają jej testy `tests/pki`).

Po wygenerowaniu:

```
ca/ca.crt, ca/ca.key, ca/WERSJA      własne CA labu i wersja PKI
<nazwa>/{<nazwa>.crt,<nazwa>.key,ca.crt}   certyfikat serwerowy i kopia CA, dla nazw:
  broker-lokalny   A14, SAN: DNS:broker-lokalny, IP:10.10.30.14
  chmura-mqtt      A09, SAN: DNS:chmura-mqtt,    IP:203.0.113.10
  broker-idmz      A18, SAN: DNS:broker-idmz,    IP:10.10.35.14
  serwer           A04, SAN: DNS:serwer,         IP:10.10.30.31
  cnc-1            A01, SAN: DNS:cnc-1,          IP:10.10.11.11
  cnc-2            A02, SAN: DNS:cnc-2,          IP:10.10.11.12
```

## Zgodność z RFC 5280

Python 3.13 tworzy konteksty TLS z `VERIFY_X509_STRICT`, więc łańcuch musi spełniać RFC 5280:

- CA: `basicConstraints` (krytyczne, `CA:TRUE`, `pathlen:0`), `keyUsage` (krytyczne, `keyCertSign`,
  `cRLSign`) i `subjectKeyIdentifier`;
- certyfikaty serwerowe: `basicConstraints CA:FALSE`, `keyUsage` (`digitalSignature`, `keyEncipherment`),
  `extendedKeyUsage serverAuth`, SAN z nazwą i adresem IP, `subjectKeyIdentifier` i
  `authorityKeyIdentifier`; ważność 397 dni.

## Klucze prywatne nie trafiają do repozytorium

Wszystkie wygenerowane pliki są w [`.gitignore`](.gitignore); klucze łapie też reguła `*.key`
z głównego `.gitignore` i bramka `make gitleaks`. W repozytorium zostają tylko `gen-certs.sh`,
`.gitignore` i ten plik. Klucz CA ma prawa `600` (czyta go tylko właściciel). Klucze serwerów mają
`644`, bo czytają je procesy w kontenerach z innym UID (`mosquitto` 1883, `sim` 10001, `nginx`);
to akceptowalne dla symulacji, gdzie CA i klucze są efemeryczne.
