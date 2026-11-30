#!/usr/bin/env bash
# T11: konta urządzeń i hasła dla brokerów MQTT labu v1 (ACL).
#
# Każde urządzenie dostaje własne konto i losowe hasło; broker wymusza ACL (plik lab/v1/mosquitto/acl),
# więc urządzenie publikuje i czyta tylko swoje tematy. Bramka A15 (T12) ma konto tylko do odczytu.
#
# Hasła i pliki haseł zostają lokalnie i NIE trafiają do repo: katalog lab/v1/secrets/ oraz pliki *.env
# są w .gitignore, a bramka `make gitleaks` tego pilnuje. Pliki ACL nie zawierają haseł, więc są w repo.
#
# Uruchomienie: make v1-passwd  (albo bezpośrednio: bash lab/v1/gen-secrets.sh [--force]).
# Bez --force skrypt nic nie robi, jeśli konta już istnieją (idempotentny, bezpieczny w CI).
set -euo pipefail

KAT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # lab/v1
SEC="$KAT/secrets"
OBRAZ="eclipse-mosquitto:2.0.22@sha256:81a6193ae693942a3231cd3ac52875b02b7e3a19da671b2fb4b55cc874c5b279"   # mosquitto_passwd z obrazu brokera
# Konta: urządzenia + bramka na A14, bramka + konsument chmury (klient z internetu) na A09.
KONTA="cnc-1 cnc-2 plc-odpylanie bramka chmura-monitor"

[[ "${1:-}" == "--force" ]] && rm -rf "$SEC"

if [[ -f "$SEC/accounts.env" ]]; then
  echo "konta MQTT już są ($SEC/accounts.env); aby wygenerować od nowa: bash lab/v1/gen-secrets.sh --force"
  exit 0
fi

mkdir -p "$SEC"

# 1. Losowe hasła: zbiorczy accounts.env (dla mosquitto_passwd) i per-usługa <konto>.env (dla compose).
: > "$SEC/accounts.env"
for konto in $KONTA; do
  haslo="$(openssl rand -hex 16)"
  zmienna="$(printf '%s' "$konto" | tr 'a-z-' 'A-Z_')_PASS"
  printf '%s=%s\n' "$zmienna" "$haslo" >> "$SEC/accounts.env"
  printf 'MQTT_USER=%s\nMQTT_PASSWORD=%s\n' "$konto" "$haslo" > "$SEC/$konto.env"
done

# 2. Pliki haseł mosquitto (hash PBKDF2) — mosquitto_passwd z obrazu brokera (brak na hoście).
#    Lokalny broker A14 zna wszystkie konta; broker w chmurze tylko bramkę (A15 to jego jedyny klient, T12).
docker run --rm -i --env-file "$SEC/accounts.env" -v "$SEC:/sec" "$OBRAZ" sh -s <<'EOSH'
set -e
mosquitto_passwd -c -b /sec/passwd cnc-1 "$CNC_1_PASS"
mosquitto_passwd -b /sec/passwd cnc-2 "$CNC_2_PASS"
mosquitto_passwd -b /sec/passwd plc-odpylanie "$PLC_ODPYLANIE_PASS"
mosquitto_passwd -b /sec/passwd bramka "$BRAMKA_PASS"
mosquitto_passwd -c -b /sec/chmura_passwd bramka "$BRAMKA_PASS"
mosquitto_passwd -b /sec/chmura_passwd chmura-monitor "$CHMURA_MONITOR_PASS"
chmod 644 /sec/passwd /sec/chmura_passwd
EOSH

chmod 644 "$SEC"/*.env
echo "gotowe: konta i hasła MQTT w $SEC (passwd, chmura_passwd, <konto>.env)"
