"""Sprawozdanie Etapu 4 (T18) musi zgadzać się z macierzą zagrożeń, osią czasu incydentu i dowodami.

Test czyta docs/sprawozdania/etap-4.md. Pilnuje, żeby:
- sprawozdanie miało macierz zagrożeń i logi incydentu (kryterium akceptacji T18),
- macierz była identyczna z docs/bezpieczenstwo.md (T15), a liczby w podsumowaniu ryzyka z nią zgodne,
- tabela wskaźników była identyczna z evidence/etap-4/t17-os-czasu.md (T17),
- wycinki były skopiowane z plików w evidence/etap-4/ (pierwsza linia bloku to nazwa pliku),
- linki względne prowadziły do istniejących plików.
"""

import re
from collections import Counter
from pathlib import Path

import pytest

KORZEN = Path(__file__).resolve().parents[2]
SPRAWOZDANIE = KORZEN / "docs/sprawozdania/etap-4.md"
DOWODY = KORZEN / "evidence/etap-4"
TEKST = SPRAWOZDANIE.read_text(encoding="utf-8")
UCIECIE = " …"


def sekcja(tekst: str, naglowek: str) -> str:
    poziom = naglowek.split(" ", 1)[0]
    return tekst.split(f"\n{naglowek}\n", 1)[1].split(f"\n{poziom} ", 1)[0]


def wiersze_tabel(tekst: str) -> list[str]:
    return [linia for linia in tekst.splitlines() if linia.startswith("|")]


def bloki(tekst: str) -> list[str]:
    return re.findall(r"```text\n(.*?)\n```", tekst, flags=re.S)


MACIERZ = sekcja(TEKST, "### Macierz zagrożeń")
LOGI = sekcja(TEKST, "### Logi incydentu")
WYCINKI = [
    b for n in ("### Eksperyment: podmiana G-code w locie", "### Logi incydentu") for b in bloki(sekcja(TEKST, n))
]


def test_ma_macierz_zagrozen_i_logi():
    assert any(w.startswith("| ZG") for w in wiersze_tabel(MACIERZ))
    assert len(bloki(LOGI)) >= 4


def test_macierz_identyczna_z_modelem_zagrozen():
    zrodlo = (KORZEN / "docs/bezpieczenstwo.md").read_text(encoding="utf-8")
    oczekiwana = wiersze_tabel(sekcja(zrodlo, "## Macierz zagrożeń"))
    assert wiersze_tabel(MACIERZ)[: len(oczekiwana)] == oczekiwana


def test_podsumowanie_ryzyka_zgodne_z_macierza():
    naglowek, _, *zagrozenia = wiersze_tabel(MACIERZ)
    kolumny = [k.strip() for k in naglowek.strip("|").split("|")]
    wiersze = [dict(zip(kolumny, (k.strip() for k in w.strip("|").split("|")))) for w in zagrozenia]
    wiersze = [w for w in wiersze if w["ID"].startswith("ZG")]
    v0, v1 = Counter(w["Ryzyko v0"] for w in wiersze), Counter(w["Ryzyko v1"] for w in wiersze)
    podsumowanie = re.findall(r"^\| (wysokie|średnie|niskie|—) \| (\d+) \| (\d+) \|$", MACIERZ, flags=re.M)
    assert podsumowanie
    for ryzyko, ile_v0, ile_v1 in podsumowanie:
        assert (v0[ryzyko], v1[ryzyko]) == (int(ile_v0), int(ile_v1)), ryzyko


def test_wskazniki_identyczne_z_osia_czasu():
    os_czasu = (DOWODY / "t17-os-czasu.md").read_text(encoding="utf-8")
    oczekiwane = wiersze_tabel(sekcja(os_czasu, "## Wskaźniki incydentu"))
    assert oczekiwane
    assert "\n".join(oczekiwane) in LOGI


@pytest.mark.parametrize("blok", WYCINKI, ids=lambda b: b.splitlines()[0])
def test_wycinki_pochodza_z_dowodow(blok):
    naglowek, *linie = blok.splitlines()
    plik = re.match(r"# (\S+)$", naglowek)
    assert plik, naglowek
    wiersze = (DOWODY / plik[1]).read_text(encoding="utf-8").splitlines()
    assert linie
    for linia in linie:
        if linia.endswith(UCIECIE):
            assert any(w.startswith(linia.removesuffix(UCIECIE)) for w in wiersze), linia
        else:
            assert linia in wiersze, linia


def test_linki_wzgledne_prowadza_do_plikow():
    for cel in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", TEKST):
        if not cel.startswith("http"):
            assert (SPRAWOZDANIE.parent / cel).exists(), cel
