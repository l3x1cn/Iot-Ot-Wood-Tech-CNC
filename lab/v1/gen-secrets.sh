#!/usr/bin/env bash
# T11, T31, T35: konta i hasła brokerów MQTT A14, A18 i A09 labu v1 (ACL) oraz konfiguracja mostu A14 → A18.
#
# Każde urządzenie dostaje własne konto i losowe hasło; brokery wymuszają ACL (pliki lab/v1/mosquitto/acl
# i idmz-acl), więc urządzenie publikuje i czyta tylko swoje tematy. Most A14 → A18 (konto most-a14)
# tylko zapisuje telemetrię i stan, a bramka A15 (konto bramka) tylko je czyta na A18.
# Katalogu secrets/podpis (klucz wydania G-code, make v1-podpisy) ten skrypt nie rusza.
#
# Hasła i pliki haseł zostają lokalnie i NIE trafiają do repo: katalog lab/v1/secrets/ oraz pliki *.env
# są w .gitignore, a bramka `make gitleaks` tego pilnuje. Pliki ACL nie zawierają haseł, więc są w repo.
#
# Prawa: katalog secrets ma 700, a accounts.env (hasła wszystkich kont, do niczego niemontowany) 600, żeby inni
# użytkownicy maszyny nie czytali haseł. Pliki montowane do kontenerów (passwd, idmz_passwd, chmura_passwd,
# most-a14.conf) mają 644: demon Dockera (root) montuje je bez przechodzenia przez katalog hosta, a proces
# brokera czyta plik z własnym UID. <konto>.env czyta po stronie hosta docker compose (env_file).
#
# Uruchomienie: make v1-passwd  (albo bezpośrednio: bash lab/v1/gen-secrets.sh [--force]).
# Bez --force skrypt nic nie robi, jeśli wszystkie pliki już istnieją (idempotentny, bezpieczny w CI).
set -euo pipefail

KAT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # lab/v1
SEC="$KAT/secrets"
OBRAZ="eclipse-mosquitto:2.0.23@sha256:6a332cc7a8dbe011cbc076180cbb76b37c6f0f55809682ea08e7980ef0112ad9"   # mosquitto_passwd z obrazu brokera
# Konta: urządzenia i panel HMI (T35) na A14, most A14 → A18 i bramka na A18, bramka + konsument chmury (klient z internetu) na A09.
KONTA="cnc-1 cnc-2 plc-odpylanie hmi most-a14 bramka chmura-monitor"
PLIKI="accounts.env passwd idmz_passwd chmura_passwd most-a14.conf"

# Kompletność: pliki zbiorcze oraz <konto>.env (wymaga ich compose; brak jednego = generowanie od nowa).
wszystkie=tak
for plik in $PLIKI; do
  [[ -f "$SEC/$plik" ]] || wszystkie=nie
done
for konto in $KONTA; do
  [[ -f "$SEC/$konto.env" ]] || wszystkie=nie
done
if [[ "${1:-}" != "--force" && "$wszystkie" == "tak" ]]; then
  # Prawa także dla katalogu utworzonego starszą wersją skryptu.
  chmod 700 "$SEC"
  chmod 600 "$SEC/accounts.env"
  echo "konta MQTT już są ($SEC); aby wygenerować od nowa: bash lab/v1/gen-secrets.sh --force"
  exit 0
fi

mkdir -p "$SEC"
chmod 700 "$SEC"
for plik in $PLIKI; do rm -f "${SEC:?}/$plik"; done
for konto in $KONTA; do rm -f "${SEC:?}/$konto.env"; done

# 1. Losowe hasła: zbiorczy accounts.env (dla mosquitto_passwd) i per-usługa <konto>.env (dla compose).
: > "$SEC/accounts.env"
for konto in $KONTA; do
  haslo="$(openssl rand -hex 16)"
  zmienna="$(printf '%s' "$konto" | tr 'a-z-' 'A-Z_')_PASS"
  printf '%s=%s\n' "$zmienna" "$haslo" >> "$SEC/accounts.env"
  printf 'MQTT_USER=%s\nMQTT_PASSWORD=%s\n' "$konto" "$haslo" > "$SEC/$konto.env"
done

# 2. Pliki haseł mosquitto (hash PBKDF2) — mosquitto_passwd z obrazu brokera (brak na hoście).
#    A14 zna konta urządzeń i panelu HMI; A18 (IDMZ) most A14 (zapis) i bramkę (odczyt); A09 w chmurze bramkę (zapis)
#    i klienta chmury (odczyt).
docker run --rm -i --env-file "$SEC/accounts.env" -v "$SEC:/sec" "$OBRAZ" sh -s <<'EOSH'
set -e
mosquitto_passwd -c -b /sec/passwd cnc-1 "$CNC_1_PASS"
mosquitto_passwd -b /sec/passwd cnc-2 "$CNC_2_PASS"
mosquitto_passwd -b /sec/passwd plc-odpylanie "$PLC_ODPYLANIE_PASS"
mosquitto_passwd -b /sec/passwd hmi "$HMI_PASS"
mosquitto_passwd -c -b /sec/idmz_passwd most-a14 "$MOST_A14_PASS"
mosquitto_passwd -b /sec/idmz_passwd bramka "$BRAMKA_PASS"
mosquitto_passwd -c -b /sec/chmura_passwd bramka "$BRAMKA_PASS"
mosquitto_passwd -b /sec/chmura_passwd chmura-monitor "$CHMURA_MONITOR_PASS"
chmod 644 /sec/passwd /sec/idmz_passwd /sec/chmura_passwd
EOSH

# 3. Konfiguracja mostu A14 → A18 (C07): A14 sam otwiera połączenie i wypycha telemetrię i stan.
haslo_mostu="$(grep '^MOST_A14_PASS=' "$SEC/accounts.env" | cut -d= -f2)"
cat > "$SEC/most-a14.conf" <<EOF
# Wygenerowane przez lab/v1/gen-secrets.sh (zawiera hasło: poza repo).
connection idmz
address 10.10.35.14:8883
bridge_cafile /mosquitto/certs/ca.crt
remote_clientid broker-lokalny-most
remote_username most-a14
remote_password $haslo_mostu
cleansession true
notifications false
try_private false
start_type automatic
topic wood-tech/hala1/+/telemetria out 1
topic wood-tech/hala1/odpylanie/stan out 1
# Mosquitto nie sprawdza ACL dla wiadomości przychodzących mostem (kontekst mostu je pomija), więc
# przejęty A18 mógłby wepchnąć komendę (wood-tech/hala1/<cnc>/komenda) w sesję otwartą przez A14.
# Dlatego wszystko, co przychodzi z A18, trafia pod lokalny prefiks kwarantanna/ i nie pasuje do żadnej
# subskrypcji komend. Uczciwy A18 niczego nie dostarcza: idmz-acl nie daje kontu most-a14 praw odczytu.
topic # in 0 kwarantanna/ ""
EOF

chmod 644 "$SEC"/*.env "$SEC/most-a14.conf"
chmod 600 "$SEC/accounts.env"
echo "gotowe: konta i hasła MQTT w $SEC (passwd, idmz_passwd, chmura_passwd, most-a14.conf, <konto>.env)"
