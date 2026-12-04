#!/usr/bin/env bash
# T10, T29: własne CA i certyfikaty serwerowe TLS labu v1, zgodne z RFC 5280 (Python 3.13 sprawdza je
# w trybie ścisłym: CA z basicConstraints i keyUsage, certyfikaty z SKI i AKI, SAN i EKU serverAuth).
# T25: certyfikaty klientów MQTT (mTLS, EKU clientAuth) w klienci/<konto>/. CN to nazwa konta: brokery A14,
# A18 i A09 biorą ją jako nazwę użytkownika (use_identity_as_username), więc ACL zostają bez zmian.
#
# Klucze prywatne zostają tylko na tej maszynie (.gitignore, bramka gitleaks). Klucz CA ma prawa 600;
# klucze serwerów i klientów 644, bo czytają je procesy w kontenerach z innym UID (mosquitto 1883, sim 10001, nginx).
# Katalog CA ma 700. Katalogi serwerów zostają 755: compose montuje je jako całe katalogi (certs/<nazwa>),
# a proces w kontenerze musi je przejść; pliki z kluczem CA i certyfikatem CA są montowane pojedynczo.
#
# Uruchomienie: make v1-certs (albo bash lab/v1/certs/gen-certs.sh [--force]).
# Idempotentny: tworzy brakujące certyfikaty oraz odnawia certyfikat serwera, który wygasa w ciągu 30 dni
# albo ma w SAN inny adres IP lub nazwę niż na liście SERWERY. Gdy CA ma inną wersję niż WERSJA_PKI (albo nie
# ma znacznika), tworzy całe PKI od nowa. Katalog wyjściowy zmienia WT_CERTS_KATALOG, ważność certyfikatów
# serwerowych w dniach WT_CERTS_DNI_SERWER (oba do testów).
set -euo pipefail

KAT="${WT_CERTS_KATALOG:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
CA_DIR="$KAT/ca"
WERSJA_PKI=2
DNI_SERWER="${WT_CERTS_DNI_SERWER:-397}"   # < 398 dni: limit certyfikatów serwerowych u nowoczesnych klientów TLS
# nazwa:adres IP. SAN zawiera nazwę i adres, bo klienci łączą się po IP albo po nazwie usługi.
ODNOW_SEKUNDY=2592000   # odnawiamy certyfikat serwera, który wygasa w ciągu 30 dni
# Konta klientów MQTT (T25): urządzenia i panel na A14, most A14 → A18 i bramka na A18, bramka i klient chmury na A09.
KLIENCI="cnc-1 cnc-2 plc-odpylanie hmi most-a14 bramka chmura-monitor"
SERWERY="broker-lokalny:10.10.30.14 chmura-mqtt:203.0.113.10 broker-idmz:10.10.35.14 serwer:10.10.30.31 cnc-1:10.10.11.11 cnc-2:10.10.11.12"

nowe_ca() {
  rm -rf "$CA_DIR"
  for wpis in $SERWERY; do rm -rf "${KAT:?}/${wpis%%:*}"; done
  rm -rf "${KAT:?}/klienci"
  mkdir -p "$CA_DIR"
  chmod 700 "$CA_DIR"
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
  chmod 755 "$out"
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

# Certyfikat klienta MQTT (T25): CN = nazwa konta, EKU clientAuth, bez SAN (broker sprawdza łańcuch i bierze CN).
gen_klient() {
  local nazwa="$1" out="$KAT/klienci/$1"
  mkdir -p "$out"
  chmod 755 "$KAT/klienci" "$out"
  openssl genrsa -out "$out/$nazwa.key" 2048
  openssl req -new -key "$out/$nazwa.key" -subj "/O=Wood-Tech CNC (lab)/CN=$nazwa" -out "$out/$nazwa.csr"
  openssl x509 -req -in "$out/$nazwa.csr" -CA "$CA_DIR/ca.crt" -CAkey "$CA_DIR/ca.key" -CAcreateserial \
    -days "$DNI_SERWER" -sha256 -out "$out/$nazwa.crt" -extfile <(printf '%s\n' \
      "basicConstraints = critical, CA:FALSE" \
      "keyUsage = critical, digitalSignature, keyEncipherment" \
      "extendedKeyUsage = clientAuth" \
      "subjectKeyIdentifier = hash" \
      "authorityKeyIdentifier = keyid, issuer")
  rm -f "$out/$nazwa.csr"
  chmod 644 "$out/$nazwa.key"
}

# Certyfikat klienta jest aktualny, gdy istnieje i nie wygasa w ciągu 30 dni.
klient_aktualny() {
  local crt="$KAT/klienci/$1/$1.crt"
  [[ -f "$crt" ]] && openssl x509 -checkend "$ODNOW_SEKUNDY" -noout -in "$crt" >/dev/null
}

# Certyfikat serwera jest aktualny, gdy istnieje, nie wygasa w ciągu 30 dni, a SAN ma nazwę i adres z listy SERWERY.
cert_aktualny() {
  local nazwa="$1" ip="$2" crt="$KAT/$1/$1.crt" san
  [[ -f "$crt" ]] || return 1
  openssl x509 -checkend "$ODNOW_SEKUNDY" -noout -in "$crt" >/dev/null || return 1
  san="$(openssl x509 -noout -ext subjectAltName -in "$crt")" || return 1
  san="$(printf '%s' "$san" | tr -d ' \n'),"   # bez spacji i nowych linii, z przecinkiem na końcu każdej pozycji
  [[ "$san" == *"DNS:$nazwa,"* && "$san" == *"IPAddress:$ip,"* ]]
}

if [[ "${1:-}" == "--force" ]] || [[ "$(cat "$CA_DIR/WERSJA" 2>/dev/null)" != "$WERSJA_PKI" ]]; then
  nowe_ca
fi
for wpis in $SERWERY; do
  nazwa="${wpis%%:*}"
  cert_aktualny "$nazwa" "${wpis#*:}" || gen_serwer "$nazwa" "${wpis#*:}"
done
for nazwa in $KLIENCI; do
  klient_aktualny "$nazwa" || gen_klient "$nazwa"
done
chmod 700 "$CA_DIR"
echo "gotowe: PKI w wersji $WERSJA_PKI w $KAT"
