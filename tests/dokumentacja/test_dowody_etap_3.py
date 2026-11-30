"""Dowody analizy ruchu v0 (T08) i v1 (T13) w evidence/etap-3/ muszą zgadzać się z ich opisem w README.md.

Test czyta tabele „Pliki” z evidence/etap-3/README.md (jedna na każdą analizę). Pilnuje, żeby:
- każdy plik z tabel był w katalogu, a każdy plik z katalogu miał opis (kryteria akceptacji T08 i T13),
- zrzuty, konsola, logi i nagrania zawierały fragmenty, na które powołuje się opis,
- w plikach nie było fragmentów z kolumny „Brak w pliku” (dla v1: czego po zabezpieczeniu już nie widać),
- nagrania były plikami pcap.
"""

import re
from pathlib import Path

import pytest

KATALOG = Path(__file__).resolve().parents[2] / "evidence/etap-3"
PCAP = {b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x0a\x0d\x0d\x0a"}  # pcap (oba porządki bajtów), pcapng


def tabele(plik: Path, naglowek: str) -> list[dict[str, str]]:
    """Wiersze pierwszych tabel Markdown pod każdym nagłówkiem `naglowek` (razem z #)."""
    tekst = plik.read_text(encoding="utf-8")
    poziom = naglowek.split(" ", 1)[0]
    wiersze = []
    for sekcja in tekst.split(f"\n{naglowek}\n")[1:]:
        sekcja = sekcja.split(f"\n{poziom} ", 1)[0]
        linie = []
        for linia in sekcja.splitlines():
            if linia.startswith("|"):
                linie.append(linia)
            elif linie:
                break
        kolumny = [k.strip() for k in linie[0].strip("|").split("|")]
        wiersze += [dict(zip(kolumny, (k.strip() for k in linia.strip("|").split("|")))) for linia in linie[2:]]
    return wiersze


PLIKI = {w["Plik"].strip("`"): w for w in tabele(KATALOG / "README.md", "### Pliki")}


def fragmenty(komorka: str) -> list[str]:
    return re.findall(r"`([^`]+)`", komorka)


def test_kazdy_plik_ma_opis_i_kazdy_opis_ma_plik():
    w_katalogu = {p.name for p in KATALOG.iterdir() if p.name != "README.md"}
    assert set(PLIKI) == w_katalogu


@pytest.mark.parametrize("nazwa", sorted(PLIKI), ids=str)
def test_plik_zawiera_to_co_opisuje_readme(nazwa):
    plik = KATALOG / nazwa
    opis = PLIKI[nazwa]
    assert len(opis["Co widać"]) > 40
    jest, brak = fragmenty(opis["Fragment w pliku"]), fragmenty(opis.get("Brak w pliku", ""))
    if nazwa.endswith(".pcap"):
        tresc = plik.read_bytes()
        assert tresc[:4] in PCAP
        assert len(tresc) > 2_000
    else:
        tresc = plik.read_text(encoding="utf-8").encode()
        assert jest, f"{nazwa}: brak fragmentów w opisie"
    for fragment in jest:
        assert fragment.encode() in tresc, f"{nazwa}: brak „{fragment}”"
    for fragment in brak:
        assert fragment.encode() not in tresc, f"{nazwa}: jest „{fragment}”, a opis mówi, że go nie ma"
