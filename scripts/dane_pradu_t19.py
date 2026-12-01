#!/usr/bin/env python3
"""T19: zbiory prądu wrzeciona do Edge Impulse z modelu symulatora CNC (wtsim.cnc), bez labu.

Generator wykonuje programy G-code tym samym kodem co obrabiarka w labie (`wtsim.cnc.Maszyna`: parser
G-code, model prądu, szum) i próbkuje prąd wrzeciona co 100 ms (10 Hz). W labie telemetria idzie po MQTT
co 1 s, za rzadko na okna cech w Edge Impulse; model prądu jest ten sam, co sprawdza test
tests/skrypty/test_dane_pradu_t19.py na telemetrii z incydentu T17 (evidence/etap-4/t17-telemetria-cnc.csv).

Jedna próbka = jeden przebieg programu z ciszą przed i po (maszyna stoi, wrzeciono wyłączone).
  - trening: tylko legalne programy z serwera projektów (praca normalna),
  - test:    legalne programy na innych ziarnach szumu oraz programy zmienione tak jak w ataku T16.

Wynik (domyślnie edge-ai/dane/):
  - trening/<etykieta>.<nazwa>.csv, test/<etykieta>.<nazwa>.csv  format CSV Edge Impulse:
    kolumna `timestamp` w ms i kolumna `prad_A`; etykieta to część nazwy pliku przed pierwszą kropką;
  - manifest.csv  jedna linia na plik: zbiór, etykieta, wariant, SHA-256 programu, ziarno, prąd maks.

Wynik jest powtarzalny (stałe ziarna), więc `make t19` daje te same pliki co w repozytorium.
"""

import argparse
import contextlib
import csv
import hashlib
import random
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

KORZEN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KORZEN / "lab/obrazy/sim"))

from wtsim import cnc  # noqa: E402  (ścieżka do symulatorów dopiero wyżej)

PROJEKTY = KORZEN / "lab/wspolne/projekty"  # te same pliki serwuje serwer projektów w v0 i v1
DT = 0.1  # [s] krok symulacji i okres próbkowania (10 Hz)
PROG_W4 = cnc.PRAD_PRZECIAZENIE  # 20 A: próg wskaźnika W4 z T17 (reguła progowa, punkt odniesienia dla T20)
CISZA = (2.0, 5.0)  # [s] losowa cisza przed i po programie
ETYKIETA_NORMA = "normalny"
ETYKIETA_ANOMALIA = "anomalia"
KOLUMNY_MANIFESTU = [
    "plik",
    "zbior",
    "etykieta",
    "wariant",
    "program",
    "sha256",
    "ziarno",
    "probki",
    "prad_max_A",
    "w4_powyzej_20A",
]


@dataclass(frozen=True)
class Wariant:
    """Program wykonywany w próbce: legalny plik z serwera projektów albo jego zmiana w stylu ataku T16."""

    nazwa: str
    program: str  # plik w lab/wspolne/projekty
    zamiany: tuple[tuple[str, str], ...] = ()  # (szukaj, wstaw) jak `podmien_gcode.py --szukaj --wstaw`
    opis: str = ""

    def tekst(self) -> str:
        tekst = (PROJEKTY / self.program).read_text(encoding="utf-8")
        for szukaj, wstaw in self.zamiany:
            if szukaj not in tekst:
                raise ValueError(f"{self.nazwa}: w {self.program} nie ma {szukaj!r}")
            tekst = tekst.replace(szukaj, wstaw)
        return tekst


NORMA = [
    Wariant("blat-stolu", "blat-stolu.nc", opis="legalny blat stołu: posuw 3000 mm/min, przejścia Z-6 i Z-12"),
    Wariant("front-szafki", "front-szafki.nc", opis="legalny front szafki: posuw 2500 mm/min, Z-4"),
]
ANOMALIE = [
    Wariant(
        "posuw-t16",
        "blat-stolu.nc",
        (("F3000", "F9000"),),
        "dokładnie atak T16: posuw blatu 3000 → 9000 mm/min, przeciążenie > 20 A",
    ),
    Wariant(
        "posuw-front",
        "front-szafki.nc",
        (("F2500", "F7500"),),
        "ta sama technika na froncie: posuw 2500 → 7500 mm/min, prąd poniżej progu 20 A",
    ),
    Wariant(
        "glebokosc-blat",
        "blat-stolu.nc",
        (("Z-12", "Z-20"),),
        "zmiana głębokości drugiego przejścia blatu 12 → 20 mm, prąd poniżej progu 20 A",
    ),
    Wariant(
        "posuw-subtelny",
        "blat-stolu.nc",
        (("F3000", "F4500"),),
        "ostrożniejszy atakujący: posuw blatu 3000 → 4500 mm/min, prąd poniżej progu 20 A",
    ),
]

# Liczba próbek na wariant i zbiór. Ziarna są rozłączne między zbiorami: test nie powtarza szumu z treningu.
TRENING_NA_PROGRAM = 30
TEST_NORMA_NA_PROGRAM = 10
TEST_NA_ANOMALIE = 8
ZIARNO_TRENING = 1000
ZIARNO_TEST = 5000


def _bez_logow(*_args, **_pola) -> None:
    """Generator nie potrzebuje logów JSON symulatora (np. `program_zakonczony`)."""


@contextlib.contextmanager
def bez_logow_symulatora() -> Iterator[None]:
    """Wycisza `cnc.log` na czas przebiegu i przywraca go po wyjściu, więc import modułu nie zmienia symulatora."""
    oryginal = cnc.log
    cnc.log = _bez_logow
    try:
        yield
    finally:
        cnc.log = oryginal


def przebieg(tekst: str, ziarno: int) -> list[dict]:
    """Jeden przebieg programu na świeżej maszynie: cisza, program do końca, cisza. Próbka co DT sekund."""
    random.seed(ziarno)  # model prądu w wtsim.cnc szumi przez moduł random
    los = random.Random(ziarno + 1)
    przed, po = (round(los.uniform(*CISZA) / DT) for _ in range(2))
    maszyna = cnc.Maszyna()
    wiersze = []

    def probka() -> None:
        maszyna.krok(DT)
        stan = maszyna.stan()
        stan["timestamp"] = len(wiersze) * round(DT * 1000)
        wiersze.append(stan)

    with bez_logow_symulatora():
        for _ in range(przed):
            probka()
        maszyna.wczytaj(tekst, "generator")
        while maszyna.pracuje:
            probka()
        for _ in range(po):
            probka()
    return wiersze


def zapisz_csv(plik: Path, wiersze: list[dict]) -> None:
    with plik.open("w", newline="", encoding="utf-8") as f:
        pisarz = csv.writer(f, lineterminator="\n")
        pisarz.writerow(["timestamp", "prad_A"])
        pisarz.writerows([w["timestamp"], f"{w['prad_A']:.3f}"] for w in wiersze)


def plan() -> list[tuple[str, str, Wariant, int, str]]:
    """(zbiór, etykieta, wariant, ziarno, nazwa pliku) dla wszystkich próbek."""
    pozycje = []
    for zbior, etykieta, warianty, ile, ziarno in (
        ("trening", ETYKIETA_NORMA, NORMA, TRENING_NA_PROGRAM, ZIARNO_TRENING),
        ("test", ETYKIETA_NORMA, NORMA, TEST_NORMA_NA_PROGRAM, ZIARNO_TEST),
        ("test", ETYKIETA_ANOMALIA, ANOMALIE, TEST_NA_ANOMALIE, ZIARNO_TEST + 1000),
    ):
        for w_nr, wariant in enumerate(warianty):
            for nr in range(1, ile + 1):
                pozycje.append(
                    (zbior, etykieta, wariant, ziarno + 100 * w_nr + nr, f"{etykieta}.{wariant.nazwa}-{nr:02d}.csv")
                )
    return pozycje


def generuj(wyjscie: Path) -> list[dict]:
    """Zapisuje oba zbiory i manifest do katalogu `wyjscie`. Zwraca wiersze manifestu."""
    for zbior in ("trening", "test"):
        katalog = wyjscie / zbior
        katalog.mkdir(parents=True, exist_ok=True)
        for stary in katalog.glob("*.csv"):
            stary.unlink()
    manifest = []
    for zbior, etykieta, wariant, ziarno, nazwa in plan():
        tekst = wariant.tekst()
        wiersze = przebieg(tekst, ziarno)
        zapisz_csv(wyjscie / zbior / nazwa, wiersze)
        prad_max = max(w["prad_A"] for w in wiersze)
        manifest.append(
            {
                "plik": f"{zbior}/{nazwa}",
                "zbior": zbior,
                "etykieta": etykieta,
                "wariant": wariant.nazwa,
                "program": wariant.program,
                "sha256": hashlib.sha256(tekst.encode()).hexdigest(),
                "ziarno": ziarno,
                "probki": len(wiersze),
                "prad_max_A": f"{prad_max:.3f}",
                "w4_powyzej_20A": "tak" if prad_max > PROG_W4 else "nie",
            }
        )
    with (wyjscie / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        pisarz = csv.DictWriter(f, KOLUMNY_MANIFESTU, lineterminator="\n")
        pisarz.writeheader()
        pisarz.writerows(manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--wyjscie", type=Path, default=KORZEN / "edge-ai/dane", help="katalog wynikowy")
    args = parser.parse_args()
    manifest = generuj(args.wyjscie)
    for zbior in ("trening", "test"):
        for etykieta in (ETYKIETA_NORMA, ETYKIETA_ANOMALIA):
            wiersze = [m for m in manifest if m["zbior"] == zbior and m["etykieta"] == etykieta]
            if wiersze:
                w4 = sum(m["w4_powyzej_20A"] == "tak" for m in wiersze)
                print(f"{zbior:8} {etykieta:9} {len(wiersze):3} próbek, W4 (> 20 A) w {w4}")
    print(f"zapisano {len(manifest)} plików CSV i manifest.csv w {args.wyjscie}")


if __name__ == "__main__":
    main()
