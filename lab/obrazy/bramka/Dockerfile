# Bramka Node-RED A15 (IDMZ, T31): obraz Node-RED z su-exec. start.sh jako root ustawia trasy przez zapory
# labu, a Node-RED uruchamia jako node-red (UID 1000), więc w kontenerze nie działa proces roota.
FROM nodered/node-red:4.1.18-22@sha256:8a6be131ef9adc4283bbac0c03429db071c52154c11db011773c6cfe26608f98
USER root
RUN apk add --no-cache su-exec
COPY --chmod=0755 start.sh /usr/local/bin/start-bramka.sh
# Obraz bazowy ma HEALTHCHECK przez HTTP na uiPort (node /healthcheck.js), a settings.js bramki wyłącza
# HTTP (httpAdminRoot i httpNodeRoot = false: Node-RED nie otwiera portu), więc ten test nigdy by nie
# przeszedł. Własny test sprawdza, że proces Node-RED żyje (comm `node`, po starcie serwera `node-red`),
# samą powłoką, bez uruchamiania node (healthcheck działa jako root, a w kontenerze każdy node ma być UID 1000).
# Okno startu i liczba prób (20 s + 24 x 5 s) wystarczają na wolny runner CI.
HEALTHCHECK --interval=5s --timeout=3s --start-period=20s --retries=24 \
  CMD ["/bin/sh", "-c", "for d in /proc/[0-9]*; do case \"$(cat \"$d/comm\" 2>/dev/null)\" in node|node-red) exit 0;; esac; done; exit 1"]
ENTRYPOINT ["/usr/local/bin/start-bramka.sh"]
