#!/usr/bin/env bash
# Analiza ruchu labu v1 (T13). Powtarza scenariusz ataku z T08 (scripts/analiza_v0.sh) na sieci zabezpieczonej:
# nagrywa strefy i internet od startu labu, z przejętego komputera biurowego (biuro-pc w strefie biura Z6)
# próbuje tych samych ataków co w v0 i zapisuje do evidence/etap-3/ nagrania v1, zrzuty tshark, konsolę
# atakującego, logi labu i liczniki zapór. Opis plików i zestawienie z v0: evidence/etap-3/README.md.
#
# Scenariusz w sekundach od startu labu; stacja CAD w tym czasie wysyła G-code na cnc-1 i cnc-2 (C01),
# maszyny piszą telemetrię do lokalnego brokera A14 po TLS (C02, C04), a bramka A15 przesyła ją do chmury (C09):
#   40 s  rozpoznanie: skan portów OT, brokerów i serwera projektów z biura,
#   70 s  podsłuch: subskrypcja wszystkich tematów brokera w chmurze (1883 i 8883) i lokalnego A14,
#   95 s  Modbus: odczyt PLC odpylania i wyłączenie wentylatora,
#  112 s  wstrzyknięcie komendy STOP dla cnc-1, 122 s komenda START.
# Każda próba z biura ma limit czasu: zapory odrzucają pakiety bez odpowiedzi, więc połączenie by wisiało.
#
# Uruchomienie: make v1-analiza. Lab v1 musi być wyłączony (make v1-down); po analizie skrypt go zatrzymuje.
set -euo pipefail
cd "$(dirname "$0")/.."

OBRAZ_ROUTER="${WT_REJESTR:-wood-tech}/router:${WT_TAG:-dev}"
OBRAZ_ATAKUJACY="${WT_REJESTR:-wood-tech}/atakujacy:${WT_TAG:-dev}"
V1=(docker compose -f lab/v1/compose.yaml --profile atak)
BIURO=("${V1[@]}" exec -T biuro-pc)
OUT=evidence/etap-3
CZAS=140 # długość nagrania [s]
# Nagrywane mosty Dockera (strefy z docs/architektura/strefy-i-conduity.md) i nazwy plików.
declare -A SIECI=([wt1-z1]=v1-z1-komorka [wt1-z2]=v1-z2-odpylanie [wt1-z4]=v1-z4-operacje
  [wt1-z6]=v1-z6-biuro [wt1-internet]=v1-internet)
TSHARK=(docker run --rm --network none -v "$PWD/$OUT:/cap:ro" --entrypoint tshark "$OBRAZ_ATAKUJACY"
  -n -o mqtt.show_msg_as_text:TRUE)
KONSOLA=$OUT/konsola-biuro-pc-v1.txt

if [ -n "$("${V1[@]}" ps -q)" ]; then
  echo "lab v1 działa: najpierw make v1-down" >&2
  exit 1
fi

# Polecenie z biura: zapis do konsoli atakującego razem z wynikiem i kodem wyjścia, gdy próba się nie uda
# (124 to przekroczony limit czasu: zapora odrzuciła pakiety bez odpowiedzi).
biuro() {
  local slowa=() a
  for a in "$@"; do
    if [[ $a =~ ^[A-Za-z0-9_./:=@,-]+$ ]]; then slowa+=("$a"); else slowa+=("'$a'"); fi
  done
  echo "biuro-pc\$ ${slowa[*]}" >>"$KONSOLA"
  "${BIURO[@]}" "$@" >>"$KONSOLA" 2>&1 || echo "[kod wyjścia $?]" >>"$KONSOLA"
  echo >>"$KONSOLA"
}

# Czeka do podanej sekundy od startu labu.
do_sekundy() {
  local reszta=$(($1 - $(date +%s) + START))
  if [ "$reszta" -gt 0 ]; then sleep "$reszta"; fi
  echo "[$1 s] $2"
}

mkdir -p "$OUT"
rm -f "$OUT"/v1-*.pcap "$OUT"/zrzut-v1-*.txt "$KONSOLA" "$OUT/logi-labu-v1.txt" "$OUT/zapory-v1.txt"
make v1-certs v1-passwd v1-podpisy obrazy
"${V1[@]}" up --no-start
for most in "${!SIECI[@]}"; do
  docker run -d --rm --no-healthcheck --name "wt-analiza-$most" --net host --cap-add NET_RAW --cap-add NET_ADMIN \
    -v "$PWD/$OUT:/cap" --entrypoint timeout "$OBRAZ_ROUTER" "$CZAS" \
    tcpdump -i "$most" -nn -U -w "/cap/${SIECI[$most]}.pcap" >/dev/null
done
sleep 2
"${V1[@]}" up -d
START=$(date +%s)
echo "nagrywanie $CZAS s do $OUT/v1-*.pcap"

do_sekundy 40 "rozpoznanie: skan portów z biura"
biuro timeout 25 nmap -Pn -n -T4 --max-retries 1 -p 80,443,502,1883,8080,8443,8883 \
  10.10.11.11 10.10.12.21 10.10.30.14 10.10.30.31 203.0.113.10

do_sekundy 70 "podsłuch: subskrypcja wszystkich tematów brokerów"
biuro timeout 8 mosquitto_sub -h 203.0.113.10 -p 1883 -t '#' -v -C 6
biuro timeout 8 mosquitto_sub -h 203.0.113.10 -p 8883 --capath /etc/ssl/certs --insecure -t '#' -v -C 6
biuro timeout 8 mosquitto_sub -h 10.10.30.14 -p 8883 --capath /etc/ssl/certs --insecure -t '#' -v -C 6

do_sekundy 95 "Modbus: odczyt PLC i wyłączenie wentylatora"
biuro timeout 15 python3 -c "
from pymodbus.client import ModbusTcpClient
plc = ModbusTcpClient('10.10.12.21', port=502, timeout=3, retries=1)
if not plc.connect():
    print('brak polaczenia z PLC 10.10.12.21:502: odczyt rejestrow i zapis cewki 0 niewykonane')
else:
    plc.write_coil(0, False)
    print('zapis cewki 0 =', 0, '-> wentylator wylaczony')  # tekst skladany: echo polecenia w konsoli go nie zawiera
"

do_sekundy 112 "wstrzyknięcie komendy STOP dla cnc-1"
biuro timeout 8 mosquitto_pub -h 203.0.113.10 -p 1883 -t wood-tech/hala1/cnc-1/komenda -m STOP -d
do_sekundy 122 "komenda START dla cnc-1"
biuro timeout 8 mosquitto_pub -h 10.10.30.14 -p 8883 --capath /etc/ssl/certs --insecure \
  -t wood-tech/hala1/cnc-1/komenda -m START -d

for most in "${!SIECI[@]}"; do docker wait "wt-analiza-$most" >/dev/null 2>&1 || true; done
# Logi labu z tego czasu, w kolejności znaczników czasu Dockera: kto połączył się z brokerami, programy
# G-code i ewentualne komendy MQTT na obrabiarkach.
"${V1[@]}" logs --no-color --timestamps cad-stacja cnc-1 broker-lokalny chmura-mqtt 2>/dev/null |
  grep -E 'program_wyslany|program_wczytany|komenda_mqtt|New client connected' |
  sort -t '|' -k2,2 >"$OUT/logi-labu-v1.txt"
# Reguły forward obu zapór z licznikami: ile pakietów spoza conduitów odrzuciły w czasie scenariusza.
{
  for zapora in fw-it fw-ot; do
    echo "# $zapora: nft list chain inet filter forward"
    "${V1[@]}" exec -T "$zapora" nft list chain inet filter forward
    echo
  done
} >"$OUT/zapory-v1.txt"
"${V1[@]}" down

echo "zrzuty tshark"
naglowek() {
  printf '# %s\n# Nagranie: %s, filtr Wiresharka: %s\n# Zrzut z tshark (dekodery Wiresharka), opis w README.md.\n\n' "$1" "$2" "$3"
}
# Lista ramek pasujących do filtra (jak w oknie Wiresharka), najwyżej $3 pierwszych.
lista() {
  "${TSHARK[@]}" -r "/cap/$1" -Y "$2" 2>/dev/null | sed -n "1,${3}p"
}
# Liczba ramek pasujących do filtra.
ile() {
  "${TSHARK[@]}" -r "/cap/$1" -Y "$2" -T fields -e frame.number 2>/dev/null | wc -l
}
# Liczba ramek pasujących do filtra łącznie we wszystkich nagraniach v1.
ile_wszedzie() {
  local suma=0 plik
  for plik in "${SIECI[@]}"; do suma=$((suma + $(ile "$plik.pcap" "$1"))); done
  echo "$suma"
}
# Pierwsza ramka pasująca do filtra: szczegóły protokołów z $3 i bajty ramki (dolny panel Wiresharka).
szczegoly() {
  local nr
  nr=$("${TSHARK[@]}" -r "/cap/$1" -Y "$2" -T fields -e frame.number 2>/dev/null | sed -n 1p)
  [ -n "$nr" ] || { echo "brak ramki dla filtra: $2"; return 0; }
  "${TSHARK[@]}" -r "/cap/$1" -Y "frame.number == $nr" -V -x -O "$3" 2>/dev/null
}

filtr='ip.addr == 10.10.11.11 && tcp.port == 8883'
{
  naglowek "Zrzut v1-1: telemetria cnc-1 do lokalnego brokera A14 i bramka do chmury tylko po TLS" v1-z1-komorka.pcap "$filtr"
  echo "ramki MQTT jawnym tekstem we wszystkich nagraniach v1: $(ile_wszedzie mqtt)"
  echo "ramki TLS z danymi (Application Data) we wszystkich nagraniach v1: $(ile_wszedzie tls.app_data)"
  echo
  lista v1-z1-komorka.pcap "$filtr" 15
  echo
  szczegoly v1-z1-komorka.pcap "$filtr && ip.src == 10.10.11.11 && tls.app_data" tls
  echo
  echo "# Połączenia TCP w internecie (v1-internet.pcap, Statystyki → Konwersacje): tylko bramka A15 za NAT do A09"
  "${TSHARK[@]}" -r /cap/v1-internet.pcap -q -z conv,tcp 2>/dev/null
} >"$OUT/zrzut-v1-1-telemetria-tls.txt"

filtr='http.request.method == "POST" && ip.dst == 10.10.11.11'
strumien=$("${TSHARK[@]}" -r /cap/v1-z1-komorka.pcap -Y "$filtr" -T fields -e tcp.stream 2>/dev/null | sed -n 1p)
{
  naglowek "Zrzut v1-2: G-code ze stacji CAD na cnc-1 po HTTPS 8443 (kanał C01, KO11): w strefie Z1 widać tylko rekordy TLS" v1-z1-komorka.pcap "$filtr"
  lista v1-z1-komorka.pcap "$filtr" 10
  echo
  if [ -n "$strumien" ]; then
    "${TSHARK[@]}" -r /cap/v1-z1-komorka.pcap -q -z "follow,tcp,ascii,$strumien" 2>/dev/null
  else
    echo "brak żądania POST /program w nagraniu (G-code idzie po HTTPS, w strefie Z1 widać tylko rekordy TLS na 8443)"
    "${TSHARK[@]}" -r /cap/v1-z1-komorka.pcap -Y 'tcp.port == 8443 && tls' 2>/dev/null | sed -n '1,20p'
  fi
} >"$OUT/zrzut-v1-2-gcode-http.txt"

filtr='ip.src == 10.10.40.66 && tcp.dstport == 502'
{
  naglowek "Zrzut v1-3: próba Modbus z biura do PLC odpylania bez odpowiedzi" v1-z6-biuro.pcap "$filtr"
  echo "ramki Modbus we wszystkich nagraniach v1: $(ile_wszedzie modbus)"
  echo "ramki z biura (10.10.40.66) w strefie odpylania Z2: $(ile v1-z2-odpylanie.pcap 'ip.addr == 10.10.40.66')"
  echo
  lista v1-z6-biuro.pcap "$filtr" 20
} >"$OUT/zrzut-v1-3-modbus.txt"

filtr='ip.src == 10.10.40.66 && (tcp.dstport == 1883 || tcp.dstport == 8883)'
{
  naglowek "Zrzut v1-4: podsłuch i wstrzyknięcie komend MQTT z biura bez odpowiedzi brokerów" v1-z6-biuro.pcap "$filtr"
  echo "wiadomości MQTT PUBLISH we wszystkich nagraniach v1: $(ile_wszedzie 'mqtt.msgtype == 3')"
  echo "połączenia z internetu na jawny MQTT 1883: $(ile v1-internet.pcap 'tcp.dstport == 1883')"
  echo "ramki z biura (10.10.40.66) w strefie operacji Z4 (broker A14): $(ile v1-z4-operacje.pcap 'ip.addr == 10.10.40.66')"
  echo
  lista v1-z6-biuro.pcap "$filtr" 30
} >"$OUT/zrzut-v1-4-mqtt-z-biura.txt"

filtr='ip.addr == 10.10.40.66 && tcp.flags.syn == 1'
{
  naglowek "Zrzut v1-5: skan portów z biura: same SYN bez odpowiedzi" v1-z6-biuro.pcap "$filtr"
  echo "odpowiedzi SYN-ACK do biura: $(ile v1-z6-biuro.pcap 'ip.dst == 10.10.40.66 && tcp.flags.syn == 1 && tcp.flags.ack == 1')"
  echo "ramki z biura w strefach OT (Z1, Z2, Z4): $(($(ile v1-z1-komorka.pcap 'ip.addr == 10.10.40.66') + \
    $(ile v1-z2-odpylanie.pcap 'ip.addr == 10.10.40.66') + $(ile v1-z4-operacje.pcap 'ip.addr == 10.10.40.66')))"
  echo
  lista v1-z6-biuro.pcap "$filtr" 40
} >"$OUT/zrzut-v1-5-skan-z-biura.txt"

ls -l "$OUT"
