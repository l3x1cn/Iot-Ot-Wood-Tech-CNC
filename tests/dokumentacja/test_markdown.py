"""Przypadki brzegowe wspólnego parsera Markdown (tests/pomocnicze/markdown.py)."""

import pytest

from pomocnicze.markdown import sekcja, tabele

TABELA_W_DWOCH_CZESCIACH = """\
| a | b |
|---|---|
| 1 | 2 |
```text
| x | y |
```
| c | d |
|---|---|
| 3 | 4 |
"""


def test_ogrodzenie_konczy_tabele_i_wiersze_w_bloku_nie_naleza_do_tabel() -> None:
    assert tabele(TABELA_W_DWOCH_CZESCIACH) == [[{"a": "1", "b": "2"}], [{"c": "3", "d": "4"}]]


def test_zla_liczba_komorek_daje_czytelny_blad() -> None:
    tekst = "| a | b |\n|---|---|\n| 1 | 2 | 3 |\n"
    with pytest.raises(ValueError, match=r"ma 3 komórek, a nagłówek 2 kolumn"):
        tabele(tekst)


@pytest.mark.parametrize(
    "tekst",
    ["| a | b |\n| 1 | 2 |\n| 3 | 4 |\n", "| a | b |\n", "| a | b |\n|---|--x|\n| 1 | 2 |\n"],
    ids=["bez_separatora", "sam_naglowek", "zly_separator"],
)
def test_brak_separatora_daje_czytelny_blad(tekst: str) -> None:
    with pytest.raises(ValueError, match="nie jest separatorem"):
        tabele(tekst)


def test_separator_z_wyrownaniem_jest_poprawny() -> None:
    assert tabele("| a | b |\n|:---|---:|\n| 1 | 2 |\n") == [[{"a": "1", "b": "2"}]]


def test_naglowek_w_bloku_kodu_nie_konczy_sekcji() -> None:
    tekst = "## A\n\ntekst\n```text\n## B\n```\nkoniec\n## C\ninne\n"
    assert sekcja(tekst, "## A") == "\ntekst\n```text\n## B\n```\nkoniec"


def test_brak_naglowka_to_key_error() -> None:
    with pytest.raises(KeyError, match="brak nagłówka"):
        sekcja("## A\n", "## B")
