#!/bin/sh
# Bramka Node-RED A15 (IDMZ): jako root ustawia trasy przez zapory labu (BRAMA: trasa domyślna,
# TRASY: pary "sieć=brama" oddzielone spacjami), potem jako node-red kopiuje konfigurację z /config
# (montowanej tylko do odczytu z lab/v1/bramka) i uruchamia Node-RED.
set -eu
if [ -n "${BRAMA:-}" ]; then
  ip route replace default via "$BRAMA"
fi
for trasa in ${TRASY:-}; do
  ip route replace "${trasa%%=*}" via "${trasa#*=}"
done
su-exec node-red mkdir -p /data/certs
su-exec node-red cp /config/flows.json /config/flows_cred.json /config/settings.js /data/
su-exec node-red cp /certs/ca.crt /data/certs/ca.crt
exec su-exec node-red node-red --userDir /data --settings /data/settings.js
