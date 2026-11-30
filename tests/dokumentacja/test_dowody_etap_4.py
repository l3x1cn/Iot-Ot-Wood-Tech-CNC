"""Dowody Etapu 4 w evidence/etap-4/ (eksperyment T16 i logi incydentu T17) muszą zgadzać się z README.md.

Test czyta tabele „Pliki” z evidence/etap-4/README.md (T16 i T17). Pilnuje, żeby:
- każdy plik z tabel był w katalogu, a każdy plik z katalogu miał opis (kryterium akceptacji T17),
- nagrania były plikami pcap, a pozostałe pliki nie były puste,
- pliki T17 zawierały fragmenty, na które powołuje się opis,
- oś czasu T17 miała wszystkie cztery wskaźniki incydentu (W1–W4).
"""

import json
import re
from pathlib import Path

import pytest

KATALOG = Path(__file__).resolve().parents[2] / "evidence/etap-4"
PCAP = {b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x0a\x0d\x0d\x0a"}  # pcap (oba porządki bajtów), pcapng
# Pozycja B z T16: atak z biura nie ma drogi do OT, więc nagranie strefy biura jest prawie puste — to jest dowód.
MIN_PCAP = {"v1-z6-biuro.pcap": 100}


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


def test_kazdy_plik_ma_opis_i_kazdy_opis_ma_plik():
    w_katalogu = {p.name for p in KATALOG.iterdir() if p.name != "README.md"}
    assert set(PLIKI) == w_katalogu


@pytest.mark.parametrize("nazwa", sorted(PLIKI), ids=str)
def test_plik_zawiera_to_co_opisuje_readme(nazwa):
    plik = KATALOG / nazwa
    opis = PLIKI[nazwa]
    assert len(opis["Co widać"]) > 40
    if nazwa.endswith(".pcap"):
        tresc = plik.read_bytes()
        assert tresc[:4] in PCAP
        assert len(tresc) > MIN_PCAP.get(nazwa, 2_000)
        return
    tresc = plik.read_text(encoding="utf-8")
    assert tresc.strip(), f"{nazwa}: pusty plik"
    for fragment in re.findall(r"`([^`]+)`", opis.get("Fragment w pliku", "")):
        assert fragment in tresc, f"{nazwa}: brak „{fragment}”"


def test_os_czasu_t17_ma_wszystkie_wskazniki():
    zdarzenia = [json.loads(linia) for linia in (KATALOG / "t17-zdarzenia.jsonl").read_text().splitlines()]
    wskazniki = {kod for z in zdarzenia for kod in z["wskaznik"].split(",") if kod}
    assert wskazniki == {"W1", "W2", "W3", "W4"}
    assert [z["ts"] for z in zdarzenia] == sorted(z["ts"] for z in zdarzenia)


def test_telemetria_t17_ma_norme_i_atak():
    etykiety = [linia.rsplit(",", 1)[-1] for linia in (KATALOG / "t17-telemetria-cnc.csv").read_text().splitlines()]
    assert etykiety[0] == "etykieta"
    assert etykiety.count("atak") > 0
    assert etykiety.count("normalny") > etykiety.count("atak")
