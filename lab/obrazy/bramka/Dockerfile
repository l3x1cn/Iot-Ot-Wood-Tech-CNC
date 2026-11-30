# Bramka Node-RED A15 (IDMZ, T31): obraz Node-RED z su-exec. start.sh jako root ustawia trasy przez zapory
# labu, a Node-RED uruchamia jako node-red (UID 1000), więc w kontenerze nie działa proces roota.
FROM nodered/node-red:4.0.9@sha256:0b295b3a14c512548567ca99db631bc37b23bfc79fd009ee8248a610fafdb4b5
USER root
RUN apk add --no-cache su-exec
COPY --chmod=0755 start.sh /usr/local/bin/start-bramka.sh
# Obraz bazowy ma HEALTHCHECK przez HTTP na uiPort (node /healthcheck.js), a settings.js bramki wyłącza
# HTTP (httpAdminRoot i httpNodeRoot = false: Node-RED nie otwiera portu), więc ten test nigdy by nie
# przeszedł i `compose up --wait` kończyłby się błędem. Uruchamiałby też node jako root w kontenerze.
HEALTHCHECK NONE
ENTRYPOINT ["/usr/local/bin/start-bramka.sh"]
