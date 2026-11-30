# Przejęty komputer biurowy: zestaw narzędzi do rozpoznania i analizy ruchu w labie.
FROM ubuntu:26.04@sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db
# tshark: dekodery Wiresharka w wierszu poleceń, do zrzutów z nagrań (make v0-analiza).
# dsniff (arpspoof) i nftables (nat redirect): podmiana G-code w locie (AiTM) w T16.
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      iproute2 iputils-ping curl nmap tcpdump tshark mosquitto-clients dsniff nftables \
      python3-scapy python3-pymodbus \
 && rm -rf /var/lib/apt/lists/*
COPY brama.sh /usr/local/bin/brama.sh
COPY podmien_gcode.py /usr/local/bin/podmien_gcode.py
ENTRYPOINT ["/usr/local/bin/brama.sh"]
CMD ["sleep", "infinity"]
