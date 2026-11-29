#!/usr/bin/env bash
# T10: własne CA i certyfikaty serwerowe TLS dla brokerów MQTT labu v1.
#
# Jednostronny TLS: brokery przedstawiają certyfikat podpisany naszym CA, a klienci (CNC, PLC, CAD)
# weryfikują broker po certyfikacie CA. Wzajemne uwierzytelnianie certyfikatami klientów doda T25.
#
# Klucze prywatne (CA i serwerów) zostają tylko na tej maszynie: katalog jest w .gitignore, a bramka
# `make gitleaks` pilnuje, żeby żaden klucz nie trafił do repozytorium.
#
# Uruchomienie: make v1-certs  (albo bezpośrednio: bash lab/v1/certs/gen-certs.sh [--force]).
# Bez --force skrypt nic nie robi, jeśli CA już istnieje (jest idempotentny, bezpieczny w CI).
set -euo pipefail

KAT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CA_DIR="$KAT/ca"
DNI_SERWER=397   # < 398 dni: limit certyfikatów serwerowych u nowoczesnych klientów TLS

# Certyfikat serwerowy podpisany naszym CA, z SAN (nazwa + adres IP, bo klienci łączą się po IP).
gen_serwer() {
  local nazwa="$1" dns="$2" ip="$3" out="$KAT/$1"
  mkdir -p "$out"
  openssl genrsa -out "$out/$nazwa.key" 2048
  openssl req -new -key "$out/$nazwa.key" -subj "/O=Wood-Tech CNC (lab)/CN=$dns" -out "$out/$nazwa.csr"
  openssl x509 -req -in "$out/$nazwa.csr" -CA "$CA_DIR/ca.crt" -CAkey "$CA_DIR/ca.key" \
    -CAcreateserial -days "$DNI_SERWER" -sha256 \
    -extfile <(printf 'subjectAltName=DNS:%s,IP:%s\nextendedKeyUsage=serverAuth\nkeyUsage=digitalSignature,keyEncipherment\n' "$dns" "$ip") \
    -out "$out/$nazwa.crt"
  rm -f "$out/$nazwa.csr"
  cp "$CA_DIR/ca.crt" "$out/ca.crt"
  # Broker czyta klucz w kontenerze jako użytkownik mosquitto (uid 1883); w labie klucz jest jawny (644).
  chmod 644 "$out/$nazwa.key"
}

if [[ "${1:-}" == "--force" ]]; then
  rm -rf "$CA_DIR" "$KAT/broker-lokalny" "$KAT/chmura-mqtt"
fi

if [[ -f "$CA_DIR/ca.crt" ]]; then
  echo "certy TLS już są ($CA_DIR/ca.crt); aby wygenerować od nowa: bash lab/v1/certs/gen-certs.sh --force"
  exit 0
fi

mkdir -p "$CA_DIR"
# 1. Własne CA labu (klucz prywatny CA nigdy nie opuszcza tej maszyny).
openssl genrsa -out "$CA_DIR/ca.key" 4096
openssl req -x509 -new -nodes -key "$CA_DIR/ca.key" -sha256 -days 3650 \
  -subj "/O=Wood-Tech CNC (lab)/CN=Wood-Tech CNC Lab CA" -out "$CA_DIR/ca.crt"
chmod 644 "$CA_DIR/ca.key"

# 2. Certy serwerowe brokerów. Klienci łączą się po IP, więc IP musi być w SAN.
gen_serwer broker-lokalny broker-lokalny 10.10.30.14
gen_serwer chmura-mqtt   chmura-mqtt   203.0.113.10

echo "gotowe: CA i certy serwerowe w $KAT (broker-lokalny, chmura-mqtt)"
