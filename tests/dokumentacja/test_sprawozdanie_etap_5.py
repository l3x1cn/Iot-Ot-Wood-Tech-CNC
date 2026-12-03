"""Sprawozdanie Etapu 5 (T22) musi zgadzać się z dokumentami T19–T21, metrykami modelu i dowodami.

Test czyta docs/sprawozdania/etap-5.md. Pilnuje, żeby:
- sprawozdanie miało sekcje szablonu (docs/sprawozdania/README.md),
- tabele podziału zbiorów, metryk modelu i wyniku ESP32 były identyczne z tabelami w
  docs/eksperymenty/t19-dane-pradu.md, docs/detekcja.md i docs/eksperymenty/t21-esp32-qemu.md,
- metryki w tabeli zgadzały się z edge-ai/model/model_anomalii.json (`make t20`),
- wycinki były skopiowane z plików w repozytorium (pierwsza linia bloku to ścieżka pliku),
- linki względne prowadziły do istniejących plików, a README i spis sprawozdań linkowały to sprawozdanie.
"""

import json
import re

import pytest

from pomocnicze.markdown import KORZEN, bloki, sekcja, tabele

SPRAWOZDANIE = KORZEN / "docs/sprawozdania/etap-5.md"
TEKST = SPRAWOZDANIE.read_text(encoding="utf-8")
METRYKI = json.loads((KORZEN / "edge-ai/model/model_anomalii.json").read_text(encoding="utf-8"))["metryki"]
UCIECIE = " …"

DOWODY = sekcja(TEKST, "## Dowody")
WYCINKI = bloki(DOWODY)


def wiersze_tabel(tekst: str) -> list[str]:
    return [linia for linia in tekst.splitlines() if linia.startswith("|")]


def tabela_zrodla(plik: str, naglowek: str, ktora: int = 0) -> list[str]:
    """Wiersze tabeli nr `ktora` pod nagłówkiem dokumentu źródłowego, w postaci tekstu."""
    tresc = sekcja((KORZEN / plik).read_text(encoding="utf-8"), naglowek)
    grupy: list[list[str]] = [[]]
    w_bloku = False
    for linia in tresc.splitlines():
        if linia.startswith("```"):
            w_bloku = not w_bloku
        if linia.startswith("|") and not w_bloku:
            grupy[-1].append(linia)
        elif grupy[-1]:
            grupy.append([])
    return [g for g in grupy if g][ktora]


@pytest.mark.parametrize(
    "naglowek", ["## Cel", "## Co zrobiliśmy", "## Dowody", "## Wnioski", "## Problemy i ograniczenia"]
)
def test_ma_sekcje_szablonu(naglowek):
    assert sekcja(TEKST, naglowek).strip()


@pytest.mark.parametrize(
    ("podsekcja", "plik", "naglowek", "ktora"),
    [
        ("### Zbiory danych", "docs/eksperymenty/t19-dane-pradu.md", "## Podział zbiorów", 0),
        ("### Metryki modelu", "docs/detekcja.md", "## Wynik w skrócie", 0),
        ("### Metryki modelu", "docs/detekcja.md", "## Wynik w skrócie", 1),
        ("### Alarm lokalny na ESP32", "docs/eksperymenty/t21-esp32-qemu.md", "## Wynik w skrócie", 0),
    ],
    ids=["t19-podzial", "t20-metryki", "t20-warianty", "t21-esp32"],
)
def test_tabele_identyczne_z_dokumentami(podsekcja, plik, naglowek, ktora):
    oczekiwane = tabela_zrodla(plik, naglowek, ktora)
    assert "\n".join(oczekiwane) in "\n".join(wiersze_tabel(sekcja(DOWODY, podsekcja)))


def _sekundy(ms: int) -> str:
    return f"{ms / 1000:.1f} s".replace(".", ",")


@pytest.mark.parametrize(
    ("metoda", "klucz"),
    [("model float", "model_float"), ("model int8", "model_int8"), ("reguła W4 (> 20 A)", "regula_w4")],
)
def test_metryki_zgodne_z_modelem(metoda, klucz):
    wiersz = next(w for w in tabele(sekcja(DOWODY, "### Metryki modelu"))[0] if w["Metoda"] == metoda)
    m = METRYKI[klucz]
    assert wiersz["DR (wykryte anomalie)"].startswith(f"{m['wykryte']}/{m['anomalii']} ({round(m['dr'] * 100)} %)")
    assert wiersz["FPR (alarm na normie)"].startswith(f"{m['falszywe']}/{m['normalnych']} ({round(m['fpr'] * 100)} %)")
    assert wiersz["Opóźnienie śr."] == _sekundy(m["opoznienie_sr_ms"])
    assert wiersz["Opóźnienie maks."] == _sekundy(m["opoznienie_max_ms"])


@pytest.mark.parametrize("blok", WYCINKI, ids=lambda b: b.splitlines()[0])
def test_wycinki_pochodza_z_plikow(blok):
    naglowek, *linie = blok.splitlines()
    plik = re.match(r"# (\S+)$", naglowek)
    assert plik, naglowek
    wiersze = (KORZEN / plik[1]).read_text(encoding="utf-8").splitlines()
    assert linie
    for linia in linie:
        if linia.endswith(UCIECIE):
            assert any(w.startswith(linia.removesuffix(UCIECIE)) for w in wiersze), linia
        else:
            assert linia in wiersze, linia


def test_wycinki_z_dowodow_etapu_5():
    pliki = {b.splitlines()[0].removeprefix("# ") for b in WYCINKI}
    assert {"evidence/etap-5/t21-uart.log", "evidence/etap-5/t21-wyniki.csv"} <= pliki


def test_linki_wzgledne_prowadza_do_plikow():
    for cel in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", TEKST):
        if not cel.startswith("http"):
            assert (SPRAWOZDANIE.parent / cel).exists(), cel


@pytest.mark.parametrize(
    ("plik", "link"),
    [("README.md", "(docs/sprawozdania/etap-5.md)"), ("docs/sprawozdania/README.md", "(etap-5.md)")],
)
def test_sprawozdanie_podlinkowane(plik, link):
    assert link in (KORZEN / plik).read_text(encoding="utf-8")
