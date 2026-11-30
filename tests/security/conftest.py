"""Fixtures testów na działającym labie; narzędzia (Lab, sondy, czekanie) są w tests/pomocnicze/lab.py."""

import subprocess
from collections.abc import Callable

import pytest

from pomocnicze.lab import KORZEN, Lab


def _uruchomiony_lab(wersja: str, polecenie: str) -> Lab:
    lab = Lab(wersja)
    try:
        uruchomione = lab.uruchomione()
    except subprocess.CalledProcessError as blad:
        pytest.fail(f"lab {wersja}: docker compose ps nie działa ({blad.stderr.strip()}); najpierw {polecenie}")
    if "biuro-pc" not in uruchomione:
        pytest.fail(f"lab {wersja} nie działa: najpierw {polecenie}")

    return lab


@pytest.fixture(scope="session")
def v0() -> Lab:
    return _uruchomiony_lab("v0", "make v0-up-atak")


@pytest.fixture(scope="session")
def v1() -> Lab:
    return _uruchomiony_lab("v1", "make v1-up-atak")


@pytest.fixture
def konto_mqtt() -> Callable[[str], tuple[str, str]]:
    """Czyta konto MQTT (użytkownik, hasło) z wygenerowanego pliku sekretu labu v1 (lab/v1/secrets, poza repo)."""

    def czytaj(nazwa: str) -> tuple[str, str]:
        plik = KORZEN / "lab" / "v1" / "secrets" / f"{nazwa}.env"
        dane = {}
        for linia in plik.read_text().splitlines():
            klucz, _, wartosc = linia.partition("=")
            dane[klucz.strip()] = wartosc.strip()
        return dane["MQTT_USER"], dane["MQTT_PASSWORD"]

    return czytaj


@pytest.fixture
def podpis_programu() -> str:
    """Podpis wydania legalnego programu blat-stolu.nc (make v1-podpisy; lab/v1/secrets/podpis, poza repo)."""
    plik = KORZEN / "lab/v1/secrets/podpis/podpisy/blat-stolu.nc.sig"

    return "".join(plik.read_text(encoding="utf-8").split())


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Marker `v0`/`v1` według użytej fixture, żeby `make test-v0` i `make test-v1` wybierały testy bez list plików."""
    for item in items:
        fixtury = getattr(item, "fixturenames", ())
        for wersja in ("v0", "v1"):
            if wersja in fixtury:
                item.add_marker(getattr(pytest.mark, wersja))
