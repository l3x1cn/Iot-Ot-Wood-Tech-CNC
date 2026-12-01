"""Bicie serca symulatorów: pętla procesu odświeża plik, a healthcheck kontenera sprawdza jego wiek.

Dzięki temu `docker compose up --wait` czeka na faktyczną gotowość (połączenie z brokerem, działająca pętla),
a nie na samo uruchomienie procesu. Healthcheck: `python -m wtsim.zdrowie`.
"""

import os
import sys
import time
from pathlib import Path

PLIK = Path(os.environ.get("ZDROWIE_PLIK", "/tmp/wtsim-zdrowie"))
MAX_WIEK = float(os.environ.get("ZDROWIE_MAX_WIEK", "5"))


def zglos(gotowy: bool, plik: Path = PLIK) -> None:
    """Odświeża plik, gdy proces jest gotowy, a usuwa go, gdy nie jest."""
    if gotowy:
        plik.touch()
    else:
        plik.unlink(missing_ok=True)


def sprawdz(plik: Path = PLIK, max_wiek: float = MAX_WIEK) -> bool:
    """Prawda, gdy plik istnieje i był odświeżony nie dawniej niż `max_wiek` sekund temu."""
    try:
        return time.time() - plik.stat().st_mtime <= max_wiek
    except FileNotFoundError:
        return False


def main() -> None:
    sys.exit(0 if sprawdz() else 1)


if __name__ == "__main__":
    main()
