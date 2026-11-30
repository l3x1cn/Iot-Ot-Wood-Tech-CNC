"""Testy bicia serca symulatorów: plik odświeżany przez pętlę procesu, czytany przez healthcheck."""

import os
import time
from pathlib import Path

import pytest

from wtsim.zdrowie import sprawdz, zglos


@pytest.fixture
def plik(tmp_path: Path) -> Path:
    return tmp_path / "zdrowie"


def test_swiezy_plik_oznacza_zdrowie(plik: Path) -> None:
    zglos(True, plik)

    assert sprawdz(plik, 5)


def test_przeterminowany_plik_oznacza_brak_zdrowia(plik: Path) -> None:
    zglos(True, plik)
    teraz = time.time()
    os.utime(plik, (teraz - 10, teraz - 10))

    assert not sprawdz(plik, 5)


def test_brak_pliku_oznacza_brak_zdrowia(plik: Path) -> None:
    assert not sprawdz(plik, 5)


def test_zgloszenie_niegotowosci_usuwa_plik(plik: Path) -> None:
    zglos(True, plik)

    zglos(False, plik)

    assert not plik.exists()


def test_zgloszenie_niegotowosci_bez_pliku_nie_zglasza_bledu(plik: Path) -> None:
    zglos(False, plik)

    assert not plik.exists()
