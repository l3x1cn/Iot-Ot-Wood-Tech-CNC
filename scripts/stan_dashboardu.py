"""Czy logi labu v1 docierają do dashboardu (make t27-status, wołane też przez make up).

Pyta Loki (127.0.0.1:3100) o liczbę wierszy logów na usługę labu v1 z ostatnich 5 minut i wypisuje tabelę.
Czeka do LIMIT_S sekund na pierwsze wiersze, bo Alloy zaczyna czytać pliki logów kilka sekund po starcie.
Kod 1, gdy Loki nie odpowiada albo nie ma żadnego wiersza z labu: wtedy panele Grafany są puste.
"""

import json
import sys
import time
import urllib.parse
import urllib.request

LOKI = "http://127.0.0.1:3100"
ZAPYTANIE = 'sum by (usluga) (count_over_time({projekt="wt-v1"}[5m]))'
LIMIT_S = 60


def wiersze_na_usluge() -> dict[str, int]:
    adres = f"{LOKI}/loki/api/v1/query?" + urllib.parse.urlencode({"query": ZAPYTANIE})
    with urllib.request.urlopen(adres, timeout=10) as odpowiedz:
        dane = json.load(odpowiedz)
    return {seria["metric"].get("usluga", "?"): int(float(seria["value"][1])) for seria in dane["data"]["result"]}


def main() -> int:
    koniec = time.monotonic() + LIMIT_S
    while True:
        try:
            uslugi = wiersze_na_usluge()
        except (OSError, ValueError) as blad:
            print(f"Loki nie odpowiada na {LOKI}: {blad}. Najpierw make t27-up.")
            return 1
        if uslugi or time.monotonic() > koniec:
            break
        time.sleep(3)
    if not uslugi:
        print("Loki działa, ale nie ma w nim żadnego wiersza logów labu v1 z ostatnich 5 min, więc panele są puste.")
        print("Sprawdź: czy lab v1 działa (make v1-status), czy Alloy widzi logi kontenerów")
        print("(docker info --format '{{.DockerRootDir}}' powinno wskazywać katalog z WT_LOGI_DOCKERA)")
        print("i co pisze Alloy: docker compose -f lab/monitoring/compose.yaml logs alloy.")
        return 1
    print("logi labu v1 w Loki (wiersze z ostatnich 5 min):")
    for usluga, liczba in sorted(uslugi.items()):
        print(f"  {usluga:<16}{liczba:>7}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
