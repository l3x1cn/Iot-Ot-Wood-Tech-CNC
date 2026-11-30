"""T19: zbiory prądu wrzeciona do Edge Impulse (scripts/dane_pradu_t19.py, edge-ai/dane/).

Pilnuje kryterium akceptacji issue #21 (w zbiorze treningowym nie ma danych z ataku), zgodności plików
w repozytorium z generatorem i zgodności modelu prądu z telemetrią labu z incydentu T17.
"""

import csv
import hashlib
from collections import defaultdict
from pathlib import Path
from statistics import mean

import dane_pradu_t19 as dp
import pytest

KORZEN = Path(__file__).resolve().parents[2]
DANE = KORZEN / "edge-ai/dane"
LAB_T17 = KORZEN / "evidence/etap-4/t17-telemetria-cnc.csv"
OPIS = KORZEN / "docs/eksperymenty/t19-dane-pradu.md"
LEGALNE = {hashlib.sha256(p.read_bytes()).hexdigest() for p in dp.PROJEKTY.glob("*.nc")}


def manifest() -> list[dict[str, str]]:
    with (DANE / "manifest.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def prad(plik: Path) -> list[tuple[int, float]]:
    with plik.open(encoding="utf-8") as f:
        czytnik = csv.reader(f)
        assert next(czytnik) == ["timestamp", "prad_A"], f"{plik.name}: nagłówek CSV Edge Impulse"
        return [(int(t), float(a)) for t, a in czytnik]


def test_repozytorium_zgodne_z_generatorem(tmp_path):
    """`make t19` daje dokładnie pliki z repozytorium (stałe ziarna). Inaczej: uruchom `make t19` i dodaj wynik."""
    dp.generuj(tmp_path)
    nowe = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.csv")}
    w_repo = {p.relative_to(DANE).as_posix() for p in DANE.rglob("*.csv")}
    assert nowe == w_repo
    rozne = [n for n in sorted(nowe) if (tmp_path / n).read_bytes() != (DANE / n).read_bytes()]
    assert not rozne, f"pliki różne od wyniku generatora: {rozne[:5]}"


def test_trening_bez_danych_z_ataku():
    """Kryterium akceptacji #21: trening tylko z legalnych programów, bez anomalii i bez przeciążenia."""
    pliki = sorted((DANE / "trening").glob("*.csv"))
    assert pliki
    for plik in pliki:
        assert plik.name.split(".", 1)[0] == dp.ETYKIETA_NORMA, f"{plik.name}: etykieta inna niż normalny"
        assert max(a for _, a in prad(plik)) <= dp.PROG_W4, f"{plik.name}: prąd powyżej progu W4"
    trening = [m for m in manifest() if m["zbior"] == "trening"]
    assert {m["plik"] for m in trening} == {f"trening/{p.name}" for p in pliki}
    for m in trening:
        assert m["etykieta"] == dp.ETYKIETA_NORMA
        assert m["sha256"] in LEGALNE, f"{m['plik']}: program inny niż legalny plik z serwera projektów"
        assert m["wariant"] in {w.nazwa for w in dp.NORMA}


def test_test_ma_norme_i_wszystkie_anomalie():
    test = [m for m in manifest() if m["zbior"] == "test"]
    assert {m["etykieta"] for m in test} == {dp.ETYKIETA_NORMA, dp.ETYKIETA_ANOMALIA}
    anomalie = [m for m in test if m["etykieta"] == dp.ETYKIETA_ANOMALIA]
    assert {m["wariant"] for m in anomalie} == {w.nazwa for w in dp.ANOMALIE}
    assert all(m["sha256"] not in LEGALNE for m in anomalie), "anomalia z legalnym programem"
    assert all(m["sha256"] in LEGALNE for m in test if m["etykieta"] == dp.ETYKIETA_NORMA)
    # Atak T16 przekracza próg W4, pozostałe warianty nie: reguła progowa jest punktem odniesienia dla T20.
    for m in anomalie:
        assert (m["w4_powyzej_20A"] == "tak") == (m["wariant"] == "posuw-t16"), m["plik"]


def test_zbiory_rozlaczne():
    """Test nie powtarza przebiegów z treningu (inne ziarna szumu i ciszy)."""
    ziarna = defaultdict(set)
    for m in manifest():
        ziarna[m["zbior"]].add(m["ziarno"])
    assert not ziarna["trening"] & ziarna["test"]


def test_format_csv_edge_impulse():
    for m in manifest():
        probki = prad(DANE / m["plik"])
        assert len(probki) == int(m["probki"]) >= 200, m["plik"]
        assert [t for t, _ in probki] == [i * 100 for i in range(len(probki))], f"{m['plik']}: krok 100 ms"
        assert f"{max(a for _, a in probki):.3f}" == m["prad_max_A"]


def test_model_pradu_zgodny_z_labem_t17():
    """Średni prąd w każdym stanie maszyny z generatora zgadza się z telemetrią cnc-1 z labu (T17, 1 Hz)."""
    if not LAB_T17.exists():
        pytest.skip("brak telemetrii T17")
    lab = defaultdict(list)
    with LAB_T17.open(encoding="utf-8") as f:
        for w in csv.DictReader(f):
            if w["cnc"] == "cnc-1":
                lab[(w["wrzeciono"] == "True", float(w["posuw_mm_min"]), float(w["z_mm"]))].append(float(w["prad_A"]))
    gen = defaultdict(list)
    for wariant in (*dp.NORMA, *dp.ANOMALIE):
        for stan in dp.przebieg(wariant.tekst(), ziarno=1):
            gen[(stan["wrzeciono"], stan["posuw_mm_min"], stan["z_mm"])].append(stan["prad_A"])
    porownane = 0
    for stan, wartosci in lab.items():
        if len(wartosci) < 3 or stan not in gen:
            continue
        porownane += 1
        assert mean(gen[stan]) == pytest.approx(mean(wartosci), rel=0.05, abs=0.1), stan
    assert porownane >= 6, "za mało wspólnych stanów maszyny z labem"


def test_opis_zbiorow():
    """docs/eksperymenty/t19-dane-pradu.md opisuje każdy wariant i liczności zbiorów z manifestu."""
    tekst = OPIS.read_text(encoding="utf-8")
    for wariant in (*dp.NORMA, *dp.ANOMALIE):
        assert f"`{wariant.nazwa}`" in tekst, wariant.nazwa
    liczby = defaultdict(int)
    for m in manifest():
        liczby[(m["zbior"], m["etykieta"], m["wariant"])] += 1
    for (zbior, _, wariant), ile in liczby.items():
        assert f"| {zbior} | `{wariant}` | {ile} |" in tekst, (zbior, wariant, ile)


def test_wariant_t16_to_program_z_eksperymentu():
    """`posuw-t16` to ten sam podmieniony program co w T16 (SHA-256 z opisu eksperymentu)."""
    opis_t16 = (KORZEN / "docs/eksperymenty/t16-podmiana-gcode.md").read_text(encoding="utf-8")
    skroty = {m["sha256"] for m in manifest() if m["wariant"] == "posuw-t16"}
    assert len(skroty) == 1
    assert skroty.pop() in opis_t16
