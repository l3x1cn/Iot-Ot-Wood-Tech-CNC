#!/usr/bin/env bash
# T21: firmware detektora anomalii (edge-ai/firmware) zbudowany w przypiętym obrazie ESP-IDF i uruchomiony na
# emulowanym ESP32 w QEMU, bez sieci: kontener z --network none, QEMU z -nic none, firmware bez Wi-Fi i TCP/IP.
# Wynik: evidence/etap-5/t21-uart.log (log UART) i t21-wyniki.csv (alarm i opóźnienie każdej próbki, zestawione z T20).
#
# Obraz espressif/idf zawiera ESP-IDF, kompilator Xtensa i qemu-system-xtensa (fork Espressif z maszyną esp32).
# Wersję zmieniamy razem z docs/esp32-qemu.md (test pilnuje zgodności).
set -euo pipefail

OBRAZ="${WT_OBRAZ_IDF:-espressif/idf:v6.1.1@sha256:2b4f966c37eaedc19542b0637a5f850b2eff9478d8e858192aa0073d92c2dc91}"
KORZEN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WYJSCIE="${WT_WYJSCIE:-$KORZEN/evidence/etap-5}"
LIMIT_S="${WT_LIMIT_QEMU:-600}"
mkdir -p "$WYJSCIE"

# Polecenie QEMU (zapisywane w nagłówku logu jako dowód uruchomienia bez karty sieciowej).
QEMU="qemu-system-xtensa -nographic -machine esp32 -nic none -drive file=/tmp/build/flash.bin,if=mtd,format=raw -global driver=timer.esp32.timg,property=wdt_disable,value=true -serial file:/tmp/build/uart.log -monitor none"

echo "T21: budowanie firmware i uruchomienie w QEMU (obraz $OBRAZ, limit ${LIMIT_S} s)"
docker run --rm --network none \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -e IDF_COMPONENT_MANAGER=0 \
  -e QEMU="$QEMU" -e LIMIT_S="$LIMIT_S" \
  -v "$KORZEN:/repo:ro" -v "$WYJSCIE:/wyjscie" \
  "$OBRAZ" bash -c '
    set -euo pipefail
    idf.py -C /repo/edge-ai/firmware -B /tmp/build -D SDKCONFIG=/tmp/build/sdkconfig build >/tmp/build.log 2>&1 \
      || { tail -50 /tmp/build.log; exit 1; }
    (cd /tmp/build && esptool --chip esp32 merge-bin --pad-to-size 4MB -o flash.bin @flash_args >/dev/null)
    {
      echo "# T21: log UART emulowanego ESP32 ($(idf.py --version), $(qemu-system-xtensa --version | head -1))"
      echo "# polecenie: $QEMU"
      echo "# kontener: docker run --network none (brak interfejsów sieciowych poza lo)"
      echo "# interfejsy kontenera: $(ls /sys/class/net | tr "\n" " ")"
    } > /tmp/naglowek.txt
    : > /tmp/build/uart.log
    # shellcheck disable=SC2086
    $QEMU &
    PID=$!
    for _ in $(seq "$LIMIT_S"); do
      grep -q "^KONIEC " /tmp/build/uart.log && break
      kill -0 "$PID" 2>/dev/null || break
      sleep 1
    done
    kill "$PID" 2>/dev/null || true
    wait "$PID" 2>/dev/null || true
    tr -d "\r" < /tmp/build/uart.log | cat /tmp/naglowek.txt - > /wyjscie/t21-uart.log
    grep -q "^KONIEC " /wyjscie/t21-uart.log || { echo "brak wiersza KONIEC w logu UART (limit ${LIMIT_S} s)"; tail -20 /wyjscie/t21-uart.log; exit 1; }
  '
python3 "$KORZEN/scripts/esp32_t21.py" wyniki "$WYJSCIE/t21-uart.log" --wyjscie "$WYJSCIE/t21-wyniki.csv"
echo "zapisano $WYJSCIE/t21-uart.log i t21-wyniki.csv"
