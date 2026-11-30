"""Sprawozdanie Etapu 3 (T14) musi zgadzać się z dowodami i plikami ACL, które pokazuje.

Test czyta docs/sprawozdania/etap-3.md. Pilnuje, żeby:
- sprawozdanie miało dowód z Wiresharka przed i po oraz plik ACL (kryterium akceptacji T14),
- wycinki zrzutów były skopiowane z plików w evidence/etap-3/ (pierwsza linia bloku to nazwa zrzutu),
- pliki ACL w sprawozdaniu były identyczne z migawkami evidence/etap-3/acl-a14.txt i acl-chmura.txt,
- linki względne w sprawozdaniu prowadziły do istniejących plików.
"""

import re

import pytest

from pomocnicze.markdown import KORZEN, bloki, sekcja

SPRAWOZDANIE = KORZEN / "docs/sprawozdania/etap-3.md"
DOWODY = KORZEN / "evidence/etap-3"
TEKST = SPRAWOZDANIE.read_text(encoding="utf-8")
UCIECIE = " …"


WYCINKI = [
    b
    for n in ("### Wireshark przed zabezpieczeniem (`v0`)", "### Wireshark po zabezpieczeniu (`v1`)")
    for b in bloki(sekcja(TEKST, n))
]


def test_ma_dowod_z_wiresharka_przed_i_po_oraz_plik_acl():
    assert bloki(sekcja(TEKST, "### Wireshark przed zabezpieczeniem (`v0`)"))
    assert bloki(sekcja(TEKST, "### Wireshark po zabezpieczeniu (`v1`)"))
    assert len(bloki(sekcja(TEKST, "### Plik ACL"))) == 2


@pytest.mark.parametrize("blok", WYCINKI, ids=lambda b: b.splitlines()[0])
def test_wycinki_pochodza_ze_zrzutow(blok):
    naglowek, *linie = blok.splitlines()
    plik = re.match(r"# (\S+\.txt) \((\S+\.pcap)\)$", naglowek)
    assert plik, naglowek
    zrzut = (DOWODY / plik[1]).read_text(encoding="utf-8")
    assert f"# Nagranie: {plik[2]}," in zrzut
    wiersze = zrzut.splitlines()
    for linia in linie:
        if linia.endswith(UCIECIE):
            assert any(w.startswith(linia.removesuffix(UCIECIE)) for w in wiersze), linia
        else:
            assert linia in wiersze, linia


def test_pliki_acl_zgodne_z_dowodami():
    """Pliki ACL w sprawozdaniu to migawka z Etapu 3 (evidence/etap-3), a nie bieżący lab, który się zmienia."""
    acl, chmura = bloki(sekcja(TEKST, "### Plik ACL"))
    assert acl == (DOWODY / "acl-a14.txt").read_text(encoding="utf-8").rstrip("\n")
    assert chmura == (DOWODY / "acl-chmura.txt").read_text(encoding="utf-8").rstrip("\n")


def test_linki_wzgledne_prowadza_do_plikow():
    for cel in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", TEKST):
        if not cel.startswith("http"):
            assert (SPRAWOZDANIE.parent / cel).exists(), cel
