"""Model zagrożeń (T15) musi pokrywać DFD i aktywa krytyczne, a kontrole v1 muszą istnieć w labie i w testach.

Test czyta tabele z docs/bezpieczenstwo.md oraz z dokumentów architektury (T03–T05). Pilnuje kryteriów T15:
- każdy przepływ z DFD i każde aktywo o krytyczności „Krytyczna” ma co najmniej jedno zagrożenie,
- kategorie STRIDE pasują do typu elementu (STRIDE-per-element),
- każda technika ATT&CK for ICS z macierzy jest w tabeli technik, a tabela nie ma technik nieużytych,
- każde zagrożenie ma kontrolę wdrożoną w v1, a kontrola wskazuje istniejące pliki labu i istniejące testy,
- ryzyko w v1 inne niż niskie ma wskazane dalsze zadanie, a podmiana G-code w kanale C01 prowadzi do T16,
oraz zgodności podsumowania z macierzą.
"""

import ast
import re
from collections import Counter
from pathlib import Path

import pytest

KORZEN = Path(__file__).resolve().parents[2]
DOK = KORZEN / "docs/bezpieczenstwo.md"
ARCH = KORZEN / "docs/architektura"
TESTY = KORZEN / "tests/security"

RYZYKA = {"wysokie", "średnie", "niskie"}
TAKTYKI = {
    "Initial Access", "Execution", "Persistence", "Privilege Escalation", "Evasion", "Discovery",
    "Lateral Movement", "Collection", "Command and Control", "Inhibit Response Function",
    "Impair Process Control", "Impact",
}  # fmt: skip
STRIDE_ELEMENTU = {"F": set("TID"), "A": set("STRIDE"), "D": set("TRID"), "E": set("SR")}
MAGAZYNY = {"D1", "D2"}  # magazyny danych z diagramu DFD (T04)


def tabele(plik: Path, naglowek: str) -> list[list[dict[str, str]]]:
    """Wszystkie tabele Markdown pod nagłówkiem `## <naglowek>`."""
    tekst = plik.read_text(encoding="utf-8")
    sekcja = tekst.split(f"\n## {naglowek}\n", 1)[1].split("\n## ", 1)[0]
    wynik, biezaca = [], []
    for linia in sekcja.splitlines() + [""]:
        if linia.startswith("|"):
            biezaca.append(linia)
        elif biezaca:
            kolumny = [k.strip() for k in biezaca[0].strip("|").split("|")]
            wynik.append([dict(zip(kolumny, (k.strip() for k in w.strip("|").split("|")))) for w in biezaca[2:]])
            biezaca = []
    return wynik


def tabela(plik: Path, naglowek: str, ktora: int = 0) -> list[dict[str, str]]:
    return tabele(plik, naglowek)[ktora]


def lista(tekst: str) -> list[str]:
    return [i.strip().strip("`") for i in tekst.split(",") if i.strip() and i.strip() != "—"]


INWENTARZ = {a["ID"]: a for a in tabela(ARCH / "inwentaryzacja-aktywow.md", "Tabela aktywów")}
NOWE = {a["ID"] for a in tabela(ARCH / "strefy-i-conduity.md", "Nowe i zmienione aktywa")}
ENCJE = {e["ID"] for e in tabela(ARCH / "przeplywy-danych.md", "Encje zewnętrzne")}
PRZEPLYWY = {p["ID"].rstrip(" *") for p in tabela(ARCH / "przeplywy-danych.md", "Tabela przepływów")}
KRYTYCZNE = {i for i, a in INWENTARZ.items() if a["Krytyczność"] == "Krytyczna"}
ELEMENTY = PRZEPLYWY | INWENTARZ.keys() | NOWE | ENCJE | MAGAZYNY

TECHNIKI = {t["ID"]: t for t in tabela(DOK, "Techniki ATT&CK for ICS")}
KONTROLE = {k["ID"]: k for k in tabela(DOK, "Kontrole wdrożone w `v1`")}
PLANOWANE = {k["ID"]: k for k in tabela(DOK, "Kontrole planowane")}
MACIERZ = tabela(DOK, "Macierz zagrożeń")
PODSUMOWANIE_RYZYKA, PODSUMOWANIE_STRIDE = tabele(DOK, "Podsumowanie")


def nazwy_testow_bezpieczenstwa() -> set[str]:
    """Nazwy testów z tests/security jako `plik.py::test_...`."""
    nazwy = set()
    for plik in TESTY.glob("test_*.py"):
        drzewo = ast.parse(plik.read_text(encoding="utf-8"))
        nazwy |= {f"{plik.name}::{f.name}" for f in drzewo.body if isinstance(f, ast.FunctionDef)}
    return nazwy


def test_identyfikatory_zagrozen_sa_kolejne():
    assert [z["ID"] for z in MACIERZ] == [f"ZG{n:02d}" for n in range(1, len(MACIERZ) + 1)]


@pytest.mark.parametrize("zagrozenie", MACIERZ, ids=lambda z: z["ID"])
def test_zagrozenie_jest_kompletne(zagrozenie):
    elementy = lista(zagrozenie["Element"])
    assert elementy and set(elementy) <= ELEMENTY, f"nieznany element: {elementy}"
    typy = {e[0] for e in elementy}
    assert len(typy) == 1, "jeden wiersz to elementy jednego typu"
    assert zagrozenie["STRIDE"] in STRIDE_ELEMENTU[typy.pop()], "kategoria STRIDE nie pasuje do typu elementu"
    assert set(lista(zagrozenie["ATT&CK for ICS"])) <= TECHNIKI.keys()
    assert zagrozenie["Ryzyko v0"] in RYZYKA | {"—"}
    if zagrozenie["Ryzyko v0"] == "—":
        assert set(elementy) <= NOWE, "ryzyko „—” tylko dla aktywów nowych w v1"
    assert zagrozenie["Ryzyko v1"] in RYZYKA
    kontrole = lista(zagrozenie["Kontrole v1"])
    assert kontrole and set(kontrole) <= KONTROLE.keys(), "każde zagrożenie ma kontrolę wdrożoną w v1"
    dalej = zagrozenie["Dalej"]
    assert set(re.findall(r"KP\d{2}", dalej)) <= PLANOWANE.keys()
    if zagrozenie["Ryzyko v1"] != "niskie":
        assert re.search(r"\b(T\d{2}|KP\d{2})\b", dalej), "ryzyko szczątkowe bez dalszego zadania"


def test_kazdy_przeplyw_z_dfd_ma_zagrozenie():
    pokryte = {e for z in MACIERZ for e in lista(z["Element"])}
    assert PRZEPLYWY <= pokryte, f"brak zagrożeń dla {sorted(PRZEPLYWY - pokryte)}"


def test_kazde_aktywo_krytyczne_i_magazyn_ma_zagrozenie():
    pokryte = {e for z in MACIERZ for e in lista(z["Element"])}
    assert KRYTYCZNE | MAGAZYNY <= pokryte, f"brak zagrożeń dla {sorted((KRYTYCZNE | MAGAZYNY) - pokryte)}"


def test_tabela_technik_jest_poprawna_i_uzyta():
    uzyte = {t for z in MACIERZ for t in lista(z["ATT&CK for ICS"])}
    assert set(TECHNIKI) == uzyte
    for identyfikator, t in TECHNIKI.items():
        assert re.fullmatch(r"T08\d\d", identyfikator)
        assert t["Taktyka"] in TAKTYKI, f"{identyfikator}: nieznana taktyka {t['Taktyka']}"
    assert list(TECHNIKI) == sorted(TECHNIKI)


@pytest.mark.parametrize("kontrola", sorted(KONTROLE), ids=str)
def test_kontrola_v1_ma_pliki_i_dowody(kontrola):
    k = KONTROLE[kontrola]
    assert re.fullmatch(r"T\d{2}(, T\d{2})*", k["Zadanie"])
    for plik in lista(k["Plik"]):
        assert (KORZEN / plik).is_file(), f"{kontrola}: brak pliku {plik}"
    dowody = lista(k["Dowód"])
    assert dowody
    istniejace_testy = nazwy_testow_bezpieczenstwa()
    for dowod in dowody:
        if "::" in dowod:
            assert dowod in istniejace_testy, f"{kontrola}: brak testu {dowod}"
        else:
            assert (KORZEN / dowod).is_file(), f"{kontrola}: brak dowodu {dowod}"


def test_kazda_kontrola_jest_uzyta():
    wdrozone = {k for z in MACIERZ for k in lista(z["Kontrole v1"])}
    planowane = {k for z in MACIERZ for k in re.findall(r"KP\d{2}", z["Dalej"])}
    assert wdrozone == KONTROLE.keys()
    assert planowane == PLANOWANE.keys()


def test_podmiana_gcode_w_c01_prowadzi_do_t16():
    """Ryzyko szczątkowe z T13: G-code idzie jawnym HTTP w kanale C01 (przepływ F05)."""
    gcode = [z for z in MACIERZ if lista(z["Element"]) == ["F05"] and z["STRIDE"] == "T"]
    assert gcode, "brak zagrożenia Tampering dla F05"
    assert all("T16" in z["Dalej"] and z["Ryzyko v1"] != "niskie" for z in gcode)
    assert all({"T0830", "T0843"} <= set(lista(z["ATT&CK for ICS"])) for z in gcode)


def test_podsumowanie_zgadza_sie_z_macierza():
    for wiersz in PODSUMOWANIE_RYZYKA:
        for wersja in ("v0", "v1"):
            ile = sum(z[f"Ryzyko {wersja}"] == wiersz["Ryzyko"] for z in MACIERZ)
            assert int(wiersz[wersja]) == ile, f"{wiersz['Ryzyko']} w {wersja}: w macierzy {ile}"
    stride = Counter(z["STRIDE"] for z in MACIERZ)
    assert {w["STRIDE"]: int(w["Zagrożenia"]) for w in PODSUMOWANIE_STRIDE} == {k: stride[k] for k in "STRIDE"}
