#!/bin/sh
# Router labu: usuwa trasę domyślną Dockera (lab nie wychodzi do prawdziwego internetu),
# ładuje reguły nftables z /etc/router/nftables.nft i czeka na zatrzymanie.
set -e
ip route del default 2>/dev/null || true
nft -f /etc/router/nftables.nft
echo "router: ip_forward=$(cat /proc/sys/net/ipv4/ip_forward)"
ip -br addr
nft list ruleset

# T27: co OKRES_LICZNIKA s licznik reguły `counter ... drop` z łańcucha forward (odrzucenia zapory) jako wiersz JSON
# na stdout, gdy przybyło odrzuconych pakietów. Logi kontenera zbiera dashboard na hoście (lab/monitoring), więc
# zapora nie otwiera żadnego połączenia. Router v0 nie ma takiej reguły i nic nie wypisuje.
OKRES_LICZNIKA="${OKRES_LICZNIKA:-15}"
ZAPORA="$(cat /etc/hostname)"
licznik() {
  nft list chain inet filter forward 2>/dev/null |
    sed -n 's/.*counter packets \([0-9][0-9]*\) bytes [0-9][0-9]* drop.*/\1/p' | head -n 1
}
poprzednio=0
trap 'exit 0' TERM INT
while :; do
  sleep "$OKRES_LICZNIKA" & wait $!
  teraz="$(licznik)"
  [ -n "$teraz" ] || continue
  if [ "$teraz" -gt "$poprzednio" ]; then
    printf '{"ts":"%s","zrodlo":"%s","zdarzenie":"odrzucone_pakiety","pakiety":%s,"przyrost":%s}\n' \
      "$(date +%Y-%m-%dT%H:%M:%S%z)" "$ZAPORA" "$teraz" "$((teraz - poprzednio))"
  fi
  poprzednio="$teraz"
done
