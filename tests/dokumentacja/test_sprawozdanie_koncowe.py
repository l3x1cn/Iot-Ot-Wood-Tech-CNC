"""Sprawozdanie końcowe (T23) musi zgadzać się z modelem zagrożeń i sprawozdaniami cząstkowymi.

Test czyta docs/sprawozdanie-koncowe.md. Pilnuje, żeby:
- sprawozdanie miało streszczenia wszystkich etapów, sekcję „Zmiany po korekcie architektury” i ograniczenia,
- tabela ryzyk była identyczna z tabelą podsumowania w docs/bezpieczenstwo.md i zgodna z macierzą zagrożeń,
- liczby zagrożeń, technik i kontroli w tekście zgadzały się z tabelami docs/bezpieczenstwo.md,
- każde ograniczenie miało odnośnik do istniejącego zagrożenia (ZG) albo kontroli planowanej (KP), a lista
  obejmowała ograniczenia wymagane w T23 (izolacja Dockera, panel HMI, powtórzenie programu, Modbus),
- każde sprawozdanie cząstkowe było podlinkowane, linki względne prowadziły do plików, a kotwice do nagłówków,
- README i spis sprawozdań linkowały sprawozdanie końcowe.
"""

import re
from collections import Counter

import pytest

from pomocnicze.markdown import KORZEN, sekcja, tabela, tabele

SPRAWOZDANIE = KORZEN / "docs/sprawozdanie-koncowe.md"
TEKST = SPRAWOZDANIE.read_text(encoding="utf-8")
BEZPIECZENSTWO = KORZEN / "docs/bezpieczenstwo.md"

MACIERZ = tabela(BEZPIECZENSTWO, "## Macierz zagrożeń")
TECHNIKI = tabela(BEZPIECZENSTWO, "## Techniki ATT&CK for ICS")
KONTROLE = tabela(BEZPIECZENSTWO, "## Kontrole wdrożone w `v1`")
PLANOWANE = tabela(BEZPIECZENSTWO, "## Kontrole planowane")
ZAGROZENIA = {z["ID"] for z in MACIERZ}
KP = {k["ID"] for k in PLANOWANE}

SPRAWOZDANIA_CZASTKOWE = sorted(p.name for p in (KORZEN / "docs/sprawozdania").glob("etap-*.md"))
OGRANICZENIA = [linia for linia in sekcja(TEKST, "## Ograniczenia").splitlines() if linia.startswith("- ")]
# Ograniczenia wymagane w zakresie T23 (issue #25): słowo kluczowe → zagrożenie albo kontrola, która musi być wskazana.
WYMAGANE = {"Dockera": "ZG28", "HMI": "ZG26", "Powtórzenie": "ZG22", "Modbus": "ZG16"}


def slug(naglowek: str) -> str:
    """Kotwica nagłówka w stylu GitHuba: małe litery, bez interpunkcji, spacje jako `-`."""
    return re.sub(r"[^\w\- ]", "", naglowek.strip().lower()).replace(" ", "-")


@pytest.mark.parametrize(
    "naglowek",
    [
        "## Cel",
        "### Etapy 1–2: inwentaryzacja, przepływy, Purdue i strefy",
        "### Etap 3: bezpieczeństwo komunikacji MQTT",
        "### Etap 4: modelowanie zagrożeń i incydent",
        "### Korekta architektury (T28–T33)",
        "### Etap 5: Edge AI i detekcja anomalii",
        "## Zmiany po korekcie architektury",
        "## Wynik",
        "## Ograniczenia",
        "## Wnioski",
    ],
)
def test_ma_sekcje(naglowek):
    assert sekcja(TEKST, naglowek).strip()


def test_tabela_ryzyk_identyczna_z_modelem_zagrozen():
    (z_modelu, _) = tabele(sekcja(BEZPIECZENSTWO.read_text(encoding="utf-8"), "## Podsumowanie"))
    (w_sprawozdaniu,) = tabele(sekcja(TEKST, "## Wynik"))
    assert w_sprawozdaniu == z_modelu


def test_tabela_ryzyk_zgodna_z_macierza():
    (wiersze,) = tabele(sekcja(TEKST, "## Wynik"))
    for kolumna, wersja in (("v0", "Ryzyko v0"), ("v1", "Ryzyko v1")):
        policzone = Counter(z[wersja] for z in MACIERZ)
        assert {w["Ryzyko"]: int(w[kolumna]) for w in wiersze if int(w[kolumna])} == dict(policzone)


@pytest.mark.parametrize(
    ("wzorzec", "liczba"),
    [
        (r"(\d+) zagrożeń STRIDE", len(MACIERZ)),
        (r"(\d+) technikami MITRE", len(TECHNIKI)),
        (r"(\d+) kontrolami wdrożonymi", len(KONTROLE)),
        (r"(\d+) kontrolami planowanymi", len(PLANOWANE)),
        (r"żadne z (\d+) zagrożeń", len(MACIERZ)),
    ],
)
def test_liczby_zgodne_z_modelem_zagrozen(wzorzec, liczba):
    znalezione = re.findall(wzorzec, TEKST)
    assert znalezione, wzorzec
    assert {int(x) for x in znalezione} == {liczba}


def test_zakres_kontroli_wdrozonych():
    assert f"KO01–KO{len(KONTROLE):02d}" in TEKST


@pytest.mark.parametrize("ograniczenie", OGRANICZENIA, ids=lambda o: o[:40])
def test_ograniczenie_ma_odnosnik_do_zg_albo_kp(ograniczenie):
    odnosniki = set(re.findall(r"\b(?:ZG|KP)\d{2}\b", ograniczenie))
    assert odnosniki, f"ograniczenie bez odnośnika do ZG albo KP: {ograniczenie}"
    assert odnosniki <= ZAGROZENIA | KP, f"nieznane odnośniki: {odnosniki - ZAGROZENIA - KP}"


@pytest.mark.parametrize(("slowo", "odnosnik"), sorted(WYMAGANE.items()), ids=str)
def test_wymagane_ograniczenia(slowo, odnosnik):
    pasujace = [o for o in OGRANICZENIA if slowo in o.split(".")[0]]
    assert pasujace, f"brak ograniczenia „{slowo}”"
    assert any(odnosnik in o for o in pasujace), f"ograniczenie „{slowo}” bez {odnosnik}"


@pytest.mark.parametrize("plik", SPRAWOZDANIA_CZASTKOWE, ids=str)
def test_sprawozdanie_czastkowe_podlinkowane(plik):
    assert f"(sprawozdania/{plik})" in TEKST


def test_linki_wzgledne_prowadza_do_plikow_i_naglowkow():
    for cel, kotwica in re.findall(r"\]\(([^)#]*)(?:#([^)]*))?\)", TEKST):
        if cel.startswith("http"):
            continue
        plik = (SPRAWOZDANIE.parent / cel) if cel else SPRAWOZDANIE
        assert plik.exists(), cel
        if kotwica and plik.suffix == ".md":
            naglowki = re.findall(r"^#+ (.+)$", plik.read_text(encoding="utf-8"), re.MULTILINE)
            assert kotwica in {slug(n) for n in naglowki}, f"{cel}#{kotwica}"


@pytest.mark.parametrize(
    ("plik", "link"),
    [("README.md", "(docs/sprawozdanie-koncowe.md)"), ("docs/sprawozdania/README.md", "(../sprawozdanie-koncowe.md)")],
)
def test_sprawozdanie_podlinkowane(plik, link):
    assert link in (KORZEN / plik).read_text(encoding="utf-8")
