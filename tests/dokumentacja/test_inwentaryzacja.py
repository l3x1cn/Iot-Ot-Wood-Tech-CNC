"""Inwentaryzacja aktywów (T03) musi nadążać za labem v0.

Test czyta lab/v0/compose.yaml i tabelę w docs/architektura/inwentaryzacja-aktywow.md. Pilnuje, żeby:
- każdy kontener labu był w tabeli z adresem z compose,
- każde aktywo miało poziom Purdue, właściciela (IT/OT) i krytyczność ze skali,
- każde aktywo miało opis funkcji i danych.
Compose czytamy przez PyYAML (adresy IPv4 z map `networks` usług).
"""

import re

import pytest
import yaml

from pomocnicze.markdown import KORZEN, tabela

COMPOSE = KORZEN / "lab/v0/compose.yaml"
DOKUMENT = KORZEN / "docs/architektura/inwentaryzacja-aktywow.md"

KOLUMNY = ["ID", "Aktywo", "W labie", "Purdue", "Adres v0", "Protokoły i porty", "Właściciel", "Krytyczność"]
WLASCICIELE = {"IT", "OT"}
KRYTYCZNOSC = {"Krytyczna", "Wysoka", "Średnia", "Niska"}


def wczytaj_compose() -> tuple[dict[str, set[str]], set[str]]:
    """Zwraca {usługa: adresy IPv4} i nazwy sieci z compose."""
    compose = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    uslugi: dict[str, set[str]] = {}
    for nazwa, usluga in compose["services"].items():
        sieci = usluga.get("networks", {})
        mapa = sieci if isinstance(sieci, dict) else {}
        uslugi[nazwa] = {opcje["ipv4_address"] for opcje in mapa.values() if opcje and "ipv4_address" in opcje}
    return uslugi, set(compose["networks"])


USLUGI, SIECI = wczytaj_compose()
AKTYWA = tabela(DOKUMENT, "## Tabela aktywów")


def test_tabela_ma_wymagane_kolumny():
    assert list(AKTYWA[0]) == KOLUMNY


def test_identyfikatory_sa_unikalne():
    identyfikatory = [a["ID"] for a in AKTYWA]
    assert len(identyfikatory) == len(set(identyfikatory))
    assert all(re.fullmatch(r"A\d{2}", i) for i in identyfikatory)


def test_kazdy_kontener_labu_jest_w_tabeli():
    w_tabeli = {m.group(1) for a in AKTYWA if (m := re.fullmatch(r"`([\w-]+)`", a["W labie"]))}
    assert w_tabeli == set(USLUGI)


@pytest.mark.parametrize("aktywo", AKTYWA, ids=lambda a: a["ID"])
def test_odpowiednik_w_labie(aktywo):
    w_labie = aktywo["W labie"]
    if m := re.fullmatch(r"`([\w-]+)`", w_labie):
        for adres in USLUGI[m.group(1)]:
            assert adres in aktywo["Adres v0"], f"{aktywo['ID']}: brak adresu {adres} z compose"
    elif m := re.fullmatch(r"sieć `([\w-]+)`", w_labie):
        assert m.group(1) in SIECI
    else:
        assert w_labie == "poza symulacją"


@pytest.mark.parametrize("aktywo", AKTYWA, ids=lambda a: a["ID"])
def test_aktywo_ma_purdue_wlasciciela_i_krytycznosc(aktywo):
    assert re.match(r"L[0-5](\.5)?\b", aktywo["Purdue"]), aktywo["Purdue"]
    assert aktywo["Właściciel"] in WLASCICIELE
    assert aktywo["Krytyczność"] in KRYTYCZNOSC


def test_kazde_aktywo_ma_opis_funkcji_i_danych():
    opisane = set()
    for wiersz in tabela(DOKUMENT, "## Funkcja i przetwarzane dane"):
        assert wiersz["Funkcja"] and wiersz["Przetwarzane dane"] and wiersz["Uzasadnienie krytyczności"]
        opisane |= {i.strip() for i in wiersz["ID"].split(",")}
    assert opisane == {a["ID"] for a in AKTYWA}
