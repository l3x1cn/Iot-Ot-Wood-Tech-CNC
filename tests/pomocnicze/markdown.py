"""Wspólny parser Markdown dla testów dokumentacji: sekcje, tabele, listy, bloki kodu i diagramy."""

import re
from collections.abc import Iterator
from pathlib import Path

KORZEN = Path(__file__).resolve().parents[2]
OGRODZENIE = "```"
NAGLOWEK = re.compile(r"^(#{1,6}) \S")


def _linie(tekst: str) -> Iterator[tuple[int, str, bool]]:
    """Numer, treść i znacznik „w bloku kodu” każdego wiersza (wiersze z ``` należą do bloku)."""
    w_bloku = False
    for numer, linia in enumerate(tekst.splitlines()):
        if linia.startswith(OGRODZENIE):
            w_bloku = not w_bloku
            yield numer, linia, True
        else:
            yield numer, linia, w_bloku


def _linie_poza_blokami(tekst: str) -> Iterator[tuple[int, str]]:
    return ((numer, linia) for numer, linia, w_bloku in _linie(tekst) if not w_bloku)


def _sekcje(tekst: str, naglowek: str) -> list[str]:
    """Treść pod każdym wystąpieniem nagłówka, do następnego nagłówka tego samego albo wyższego poziomu."""
    poziom = len(naglowek) - len(naglowek.lstrip("#"))
    linie = tekst.splitlines()
    naglowki = [(n, linia) for n, linia in _linie_poza_blokami(tekst) if NAGLOWEK.match(linia)]
    wynik = []
    for indeks, (numer, linia) in enumerate(naglowki):
        if linia.rstrip() != naglowek:
            continue
        koniec = len(linie)
        for nastepny, tresc in naglowki[indeks + 1 :]:
            if len(NAGLOWEK.match(tresc).group(1)) <= poziom:
                koniec = nastepny
                break
        wynik.append("\n".join(linie[numer + 1 : koniec]))
    return wynik


def sekcja(tekst: str, naglowek: str) -> str:
    """Tekst pod nagłówkiem z poziomem, np. `"## Strefy"`; brak nagłówka to `KeyError`."""
    sekcje = _sekcje(tekst, naglowek)
    if not sekcje:
        raise KeyError(f"{naglowek!r}: brak nagłówka")
    return sekcje[0]


SEPARATOR = re.compile(r"^:?-+:?$")


def _komorki(wiersz: str) -> list[str]:
    return [k.strip() for k in wiersz.strip().strip("|").split("|")]


def tabele(tekst: str) -> list[list[dict[str, str]]]:
    """Każda tabela z tekstu jako lista wierszy (nazwa kolumny → komórka); kolumny z pierwszego wiersza.

    Grupę wierszy `|` kończy każdy inny wiersz, także ogrodzenie bloku kodu. Drugi wiersz grupy musi być
    separatorem (`|---|:--:|`), a wiersz z inną liczbą komórek niż kolumn to `ValueError`.
    """
    grupy: list[list[str]] = []
    biezaca: list[str] = []
    for _, linia, w_bloku in [*_linie(tekst), (0, "", True)]:
        if linia.startswith("|") and not w_bloku:
            biezaca.append(linia)
        elif biezaca:
            grupy.append(biezaca)
            biezaca = []
    wynik = []
    for grupa in grupy:
        kolumny = _komorki(grupa[0])
        if len(grupa) < 2 or not all(SEPARATOR.match(k) for k in _komorki(grupa[1])):
            raise ValueError(f"tabela {grupa[0]!r}: drugi wiersz nie jest separatorem kolumn (np. |---|---|)")
        wiersze = []
        for wiersz in grupa[2:]:
            komorki = _komorki(wiersz)
            if len(komorki) != len(kolumny):
                raise ValueError(
                    f"tabela {grupa[0]!r}: wiersz {wiersz!r} ma {len(komorki)} komórek, "
                    f"a nagłówek {len(kolumny)} kolumn"
                )
            wiersze.append(dict(zip(kolumny, komorki, strict=True)))
        wynik.append(wiersze)
    return wynik


def tabela(plik: Path, naglowek: str, ktora: int = 0) -> list[dict[str, str]]:
    """Wiersze tabeli nr `ktora` pod nagłówkiem (z poziomem) w pliku."""
    return tabele(sekcja(plik.read_text(encoding="utf-8"), naglowek))[ktora]


def tabele_pod_kazdym(plik: Path, naglowek: str) -> list[dict[str, str]]:
    """Wiersze pierwszej tabeli pod każdym wystąpieniem nagłówka, połączone w jedną listę."""
    wiersze: list[dict[str, str]] = []
    for tresc in _sekcje(plik.read_text(encoding="utf-8"), naglowek):
        wiersze += tabele(tresc)[0]
    return wiersze


def lista(tekst: str) -> list[str]:
    """Elementy listy rozdzielonej przecinkami, bez odwrotnych apostrofów, pustych i `—`."""
    elementy = (i.strip().strip("`") for i in tekst.split(","))
    return [i for i in elementy if i and i != "—"]


def strony(tekst: str) -> tuple[list[str], list[str]]:
    """`"A05 → A01, A02"` → `(["A05"], ["A01", "A02"])`."""
    skad, dokad = tekst.split("→")
    return lista(skad), lista(dokad)


def bloki(tekst: str, jezyk: str = "text") -> list[str]:
    """Treść bloków kodu danego języka, bez ogrodzeń."""
    return re.findall(rf"{OGRODZENIE}{re.escape(jezyk)}\n(.*?)\n{OGRODZENIE}", tekst, flags=re.S)


def diagram(plik: Path) -> str:
    """Pierwszy diagram Mermaid z pliku."""
    return bloki(plik.read_text(encoding="utf-8"), "mermaid")[0]
