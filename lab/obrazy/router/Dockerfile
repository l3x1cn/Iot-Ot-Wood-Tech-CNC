FROM ubuntu:26.04@sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db
RUN apt-get update \
 && apt-get install -y --no-install-recommends nftables iproute2 tcpdump \
 && rm -rf /var/lib/apt/lists/*
COPY start.sh /usr/local/bin/start.sh
# Zdrowy, gdy reguły zapory są wczytane (start.sh ładuje je przed pętlą oczekiwania).
HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=15 CMD ["nft", "list", "table", "inet", "filter"]
ENTRYPOINT ["/usr/local/bin/start.sh"]
