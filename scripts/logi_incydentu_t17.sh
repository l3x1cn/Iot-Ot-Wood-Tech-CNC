#!/usr/bin/env bash
# T17: logi incydentu — obserwowalne ślady podmiany G-code w locie (incydent z T16) jako baza pod AI (Etap 5).
#
# Uruchamia w labie v1 pozycję C eksperymentu T16: przejęte urządzenie w strefie komórki Z1
# (`atakujacy-z1`) próbuje podmienić posuw w kanale C01 (zapora fw-ot -> cnc-1, HTTPS 8443). Po KO11 (T30)
# ta pozycja jest nieudana: obrabiarka odrzuca program bez poprawnego podpisu wydania (`program_odrzucony`).
# W trakcie ataku atakujący wysyła też zmieniony program prosto na obrabiarkę (bez podpisu i z fałszywym podpisem).
# Incydent z udaną podmianą (stan sprzed korekty) odtwarza commit 2539592: git switch --detach 2539592 && make t17.
# Przebieg (ok. 5 min): okres normalnej pracy -> atak (90 s) -> powrót do normy po wygaśnięciu ataku.
# Wynik w evidence/etap-4/po-korekcie/t17-* (T34); inny katalog: T17_WYJSCIE=<katalog>.
#
# Zbiera ślady ze wszystkich źródeł, każde z czasem UTC:
#   - obrabiarka cnc-1 i stacja CAD: logi JSON (program_wyslany / program_wczytany / program_odrzucony /
#     blad_polaczenia / blad_wysylki / przeciazenie_wrzeciona),
#   - broker A14: własny log; telemetria wszystkich obrabiarek z brokera A18 w IDMZ (wypycha ją most A14;
#     subskrypcja kontem `bramka`, tylko odczyt),
#   - zapora fw-ot: liczniki reguł forward i tablica sąsiadów (ARP) przed, w trakcie i po ataku,
#   - cnc-1: tablica ARP w tych samych chwilach,
#   - sieć: nagranie strefy Z1 i wyciągi tshark (odpowiedzi ARP, powitania TLS ClientHello na 8443: kto otwiera
#     sesję z obrabiarką; treści programu po KO11 w nagraniu nie widać),
#   - konsola atakującego (czego nie ma w żadnym logu ofiary, ale pomaga ułożyć oś czasu).
# Na końcu scripts/os_czasu_incydentu.py składa z tego oś czasu, zdarzenia JSON i telemetrię CSV z etykietą.
#
# Uruchomienie: make t17 (albo workflow `dowody`, cel t17). Lab v1 musi być wyłączony (make v1-down); skrypt zatrzymuje go na końcu.
set -euo pipefail
cd "$(dirname "$0")/.."

OBRAZ_ROUTER="${WT_REJESTR:-wood-tech}/router:${WT_TAG:-dev}"
OBRAZ_ATAKUJACY="${WT_REJESTR:-wood-tech}/atakujacy:${WT_TAG:-dev}"
OUT="${T17_WYJSCIE:-evidence/etap-4/po-korekcie}"
COMPOSE=(docker compose -f lab/v1/compose.yaml --profile atak)
TSHARK=(docker run --rm --network none -v "$PWD/$OUT:/cap:ro" --entrypoint tshark "$OBRAZ_ATAKUJACY" -n)
LEGALNY=$(sha256sum lab/wspolne/projekty/blat-stolu.nc | cut -d' ' -f1)
NORMA=100    # s normalnej pracy przed atakiem (co najmniej jeden legalny program na cnc-1)
ATAK=90      # s działania narzędzia AiTM
PO=110       # s po ataku (powrót do legalnego programu)
CZAS=$((NORMA + ATAK + PO + 5))

teraz() { date -u +%Y-%m-%dT%H:%M:%S+0000; }

mkdir -p "$OUT"
rm -f "$OUT"/t17-*

# Migawka stanu: liczniki zapory, sąsiedzi zapory i tablica ARP obrabiarki, z nagłówkiem czasu.
migawka() {
  {
    echo "## $(teraz) $1"
    echo "# fw-ot: ip neigh (strefa Z1 10.10.11.0/24)"
    "${COMPOSE[@]}" exec -T fw-ot ip neigh show to 10.10.11.0/24 || true
    echo "# cnc-1: /proc/net/arp"
    "${COMPOSE[@]}" exec -T cnc-1 cat /proc/net/arp || true
    echo
  } >>"$OUT/t17-arp.txt"
  {
    echo "## $(teraz) $1"
    "${COMPOSE[@]}" exec -T fw-ot nft list chain inet filter forward || true
    echo
  } >>"$OUT/t17-zapora-fw-ot.txt"
}

skroty_cnc1() {
  "${COMPOSE[@]}" logs --no-log-prefix cnc-1 2>/dev/null | grep program_wczytany | grep -o '"sha256": "[0-9a-f]*"' |
    cut -d'"' -f4
}

make v1-certs v1-podpisy obrazy
"${COMPOSE[@]}" up -d --wait --wait-timeout 120
echo "[T17] czekam na pierwszy legalny program na cnc-1 (przez zaporę OT)"
for _ in $(seq 1 50); do
  skroty_cnc1 | grep -q "$LEGALNY" && break
  sleep 2
done

# Nagranie strefy Z1 przez cały przebieg (tcpdump z obrazu routera w sieci hosta, bez sudo).
docker run -d --rm --no-healthcheck --name wt-t17-z1 --net host --cap-add NET_RAW --cap-add NET_ADMIN -v "$PWD/$OUT:/cap" \
  --entrypoint timeout "$OBRAZ_ROUTER" "$CZAS" tcpdump -i wt1-z1 -nn -U -w /cap/t17-z1-komorka.pcap >/dev/null

# Telemetria z brokera A18 (wypychana tam mostem z A14): subskrypcja kontem `bramka` (w ACL tylko odczyt
# telemetrii), znacznik czasu (%I) to chwila odbioru na A18.
# T25 (mTLS): A18 wpuszcza tylko z certyfikatem klienta z CA labu, więc certyfikat konta `bramka`
# (lab/v1/certs/klienci, poza repo) trafia na czas nagrania do /tmp kontenera broker-idmz.
KLIENT=lab/v1/certs/klienci/bramka
for plik in bramka.crt bramka.key; do
  "${COMPOSE[@]}" exec -T broker-idmz sh -c "mkdir -p /tmp/klient && cat > /tmp/klient/$plik" <"$KLIENT/$plik"
done
"${COMPOSE[@]}" exec -T broker-idmz timeout "$CZAS" mosquitto_sub -h 10.10.35.14 -p 8883 \
  --cafile /mosquitto/certs/ca.crt --cert /tmp/klient/bramka.crt --key /tmp/klient/bramka.key \
  -t 'wood-tech/hala1/+/telemetria' -F '%I\t%t\t%p' >"$OUT/t17-telemetria.tsv" 2>/dev/null </dev/null &
TELEMETRIA=$!

sleep 3
migawka "przed atakiem"
echo "[T17] normalna praca: $NORMA s"
sleep "$NORMA"

MAC=$("${COMPOSE[@]}" exec -T atakujacy-z1 cat /sys/class/net/eth0/address | tr -d '\r')
echo "[T17] atak z wnętrza Z1 (atakujacy-z1 10.10.11.66, MAC $MAC): fw-ot 10.10.11.254 <-> cnc-1 10.10.11.11"
{
  echo "# Konsola atakującego (atakujacy-z1 10.10.11.66, MAC $MAC). Czas UTC na początku linii."
  echo "$(teraz) [atak] start: podmien_gcode.py --ofiara-a 10.10.11.254 --ofiara-b 10.10.11.11 F3000 -> F9000"
} >"$OUT/t17-konsola-atakujacego.txt"
"${COMPOSE[@]}" exec -T atakujacy-z1 sh -c \
  "python3 -u /usr/local/bin/podmien_gcode.py --ofiara-a 10.10.11.254 --ofiara-b 10.10.11.11 --port 8443 \
   --szukaj F3000 --wstaw F9000 --czas $ATAK 2>&1 | while IFS= read -r l; do echo \"\$(date -u +%Y-%m-%dT%H:%M:%S+0000) \$l\"; done" \
  >>"$OUT/t17-konsola-atakujacego.txt" </dev/null &
NARZEDZIE=$!

sleep 20
migawka "w trakcie ataku"
# Przechwycenie TLS nic nie daje, więc atakujący wysyła zmieniony program prosto na obrabiarkę (zna treść, nie ma
# klucza wydania). Obrabiarka odrzuca oba żądania (`program_odrzucony`: brak_podpisu, zly_podpis).
FALSZYWY="X-Podpis: $(head -c 64 /dev/zero | base64 -w0)"
for opis in "bez podpisu" "z fałszywym podpisem"; do
  naglowek=()
  [ "$opis" = "bez podpisu" ] || naglowek=(-H "$FALSZYWY")
  kod=$(sed 's/F3000/F9000/' lab/wspolne/projekty/blat-stolu.nc |
    "${COMPOSE[@]}" exec -T atakujacy-z1 curl -sk -o /dev/null -w '%{http_code}' -m 10 -X POST \
      -H 'X-Program: blat-stolu.nc' "${naglowek[@]}" --data-binary @- https://10.10.11.11:8443/program) || true
  echo "$(teraz) [wstrzykniecie] POST https://10.10.11.11:8443/program (F9000, $opis) -> HTTP ${kod:-brak}" \
    >>"$OUT/t17-konsola-atakujacego.txt"
  sleep 5
done
wait "$NARZEDZIE" || true
echo "$(teraz) [atak] koniec" >>"$OUT/t17-konsola-atakujacego.txt"
sleep 5
migawka "po ataku"
echo "[T17] powrót do normy: $PO s"
wait "$TELEMETRIA" || true
docker wait wt-t17-z1 >/dev/null 2>&1 || true

# Logi ofiar i infrastruktury (JSON symulatorów po jednym rekordzie na linię; broker z własnym czasem).
"${COMPOSE[@]}" logs --no-log-prefix --no-color cnc-1 >"$OUT/t17-logi-cnc-1.jsonl" 2>/dev/null
"${COMPOSE[@]}" logs --no-log-prefix --no-color cad-stacja >"$OUT/t17-logi-cad-stacja.jsonl" 2>/dev/null
"${COMPOSE[@]}" logs --no-log-prefix --no-color broker-lokalny >"$OUT/t17-logi-broker.txt" 2>/dev/null

# Wyciągi z nagrania: odpowiedzi ARP (kto ogłasza który adres) i powitania TLS na 8443 (kto otwiera sesję
# z obrabiarką). Po KO11 C01 jest szyfrowany, więc filtr HTTP `POST /program` nic by nie znalazł.
"${TSHARK[@]}" -r /cap/t17-z1-komorka.pcap -Y 'arp.opcode == 2' -T fields -E separator=/t \
  -e frame.time_epoch -e eth.src -e arp.src.proto_ipv4 -e arp.dst.proto_ipv4 >"$OUT/t17-pcap-arp.tsv" 2>/dev/null || true
"${TSHARK[@]}" -r /cap/t17-z1-komorka.pcap -d tcp.port==8443,tls -Y 'tls.handshake.type == 1 && tcp.dstport == 8443' \
  -T fields -E separator=/t -e frame.time_epoch -e eth.src -e ip.src -e ip.dst -e tcp.dstport \
  >"$OUT/t17-pcap-tls.tsv" 2>/dev/null || true

"${COMPOSE[@]}" down

python3 scripts/os_czasu_incydentu.py "$OUT" --legalny "$LEGALNY" --atakujacy-mac "$MAC"
ls -l "$OUT"/t17-*
