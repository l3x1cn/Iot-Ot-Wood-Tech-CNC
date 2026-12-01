"""T20: model detekcji anomalii prądu wrzeciona (scripts/model_anomalii_t20.py, edge-ai/model/).

Pilnuje: zgodności plików w repozytorium z `make t20`, uczenia wyłącznie na normie z treningu T19, przewagi
modelu nad regułą progową W4, zgodności modelu int8 z float i nagłówka C z Pythonem oraz kryterium
akceptacji issue #22 (metryki w docs/detekcja.md).
"""

import json
import shutil
import subprocess
from pathlib import Path

import dane_pradu_t19 as dp
import model_anomalii_t20 as ma
import pytest

KORZEN = Path(__file__).resolve().parents[2]
MODEL = KORZEN / "edge-ai/model"
OPIS = KORZEN / "docs/detekcja.md"
METODY = [("model_float", "model float"), ("model_int8", "model int8"), ("regula_w4", "reguła W4 (> 20 A)")]


@pytest.fixture(scope="module")
def opis() -> dict:
    return json.loads((MODEL / "model_anomalii.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def model() -> ma.Model:
    return ma.ucz()


def test_repozytorium_zgodne_z_generatorem(tmp_path):
    """`make t20` daje dokładnie pliki z repozytorium. Inaczej: uruchom `make t20` i zaktualizuj docs/detekcja.md."""
    ma.zapisz(tmp_path)
    for nazwa in ("model_anomalii.json", "model_anomalii.h", "wyniki-testu.csv"):
        assert (tmp_path / nazwa).read_bytes() == (MODEL / nazwa).read_bytes(), nazwa


def test_uczenie_tylko_na_normie_z_treningu():
    """Skupiska i próg pochodzą wyłącznie z treningu T19 (praca normalna); test nie bierze udziału w uczeniu."""
    uczenie, walidacja = ma.pliki_treningowe()
    assert uczenie and walidacja and not set(uczenie) & set(walidacja)
    for plik in (*uczenie, *walidacja):
        assert plik.parent == ma.DANE / "trening"
        assert plik.name.split(".", 1)[0] == dp.ETYKIETA_NORMA
    assert len(walidacja) == 2 * (dp.TRENING_NA_PROGRAM - ma.WALIDACJA_OD + 1)


def test_model_lepszy_od_reguly_w4(opis):
    """Model wykrywa wszystko, co W4, i więcej, bez fałszywych alarmów na normie, i alarmuje wcześniej przy T16."""
    m = opis["metryki"]
    for nazwa in ("model_float", "model_int8"):
        assert m[nazwa]["dr"] > m["regula_w4"]["dr"], nazwa
        assert m[nazwa]["fpr"] <= 0.05, nazwa
        t16 = m[nazwa]["na_wariant"]["posuw-t16"]
        assert t16["wykryte"] == t16["z"], nazwa
        assert t16["opoznienie_sr_ms"] < m["regula_w4"]["na_wariant"]["posuw-t16"]["opoznienie_sr_ms"], nazwa
    assert m["fpr_okien"] <= 0.01


def test_opoznienie_liczone_od_poczatku_anomalii():
    """Początek anomalii to pierwszy odczyt różny od legalnego przebiegu; alarm nigdy go nie wyprzedza."""
    wyniki = ma.ocen(ma.ucz())
    for w in wyniki:
        if w["etykieta"] == dp.ETYKIETA_NORMA:
            assert w["poczatek_anomalii_ms"] is None
            continue
        for kolumna in ("alarm_ms", "alarm_int8_ms", "w4_ms"):
            if w[kolumna] is not None:
                assert w[kolumna] >= w["poczatek_anomalii_ms"], (w["plik"], kolumna)


def okna_testowe() -> list[list[float]]:
    return [ma.cechy(o) for p in sorted((ma.DANE / "test").glob("*.csv")) for o in ma.okna(ma.wczytaj(p))]


def test_int8_zgodny_z_float(model):
    """Kwantyzacja int8 zmienia decyzję na co najwyżej 2 % okien testowych."""
    cechy = okna_testowe()
    rozne = sum(model.anomalia(f) != model.anomalia_q(f) for f in cechy)
    assert rozne / len(cechy) <= 0.02, f"{rozne} z {len(cechy)} okien"


PROGRAM_C = r"""
#include <math.h>
#include <stdio.h>
#include "model_anomalii.h"

int main(void) {
    float c[WT_CECHY];
    while (scanf("%f %f %f %f", &c[0], &c[1], &c[2], &c[3]) == 4) {
        int8_t x[WT_CECHY];
        for (int i = 0; i < WT_CECHY; i++) {
            float q = floorf((c[i] - WT_SREDNIE[i]) / WT_ODCHYLENIA[i] / WT_SKALA_Q + 0.5f);
            x[i] = (int8_t)(q > 127.0f ? 127 : (q < -128.0f ? -128 : q));
        }
        int anomalia = 1;
        for (int k = 0; k < WT_SKUPISKA; k++) {
            int32_t d2 = 0;
            for (int i = 0; i < WT_CECHY; i++) {
                int32_t r = (int32_t)x[i] - WT_SRODKI[k][i];
                d2 += r * r;
            }
            if (d2 <= WT_PROGI_D2[k]) { anomalia = 0; break; }
        }
        printf("%d\n", anomalia);
    }
    return 0;
}
"""


def test_naglowek_c_daje_te_same_decyzje(model, tmp_path):
    """model_anomalii.h (T21) skompilowany w C daje te same decyzje int8 co Python (dopuszczalne 0,5 % okien)."""
    kompilator = shutil.which("cc") or shutil.which("gcc")
    if not kompilator:
        pytest.skip("brak kompilatora C")
    (tmp_path / "t.c").write_text(PROGRAM_C, encoding="utf-8")
    subprocess.run(
        [
            kompilator,
            "-std=c99",
            "-Wall",
            "-Werror",
            "-I",
            str(MODEL),
            "-o",
            str(tmp_path / "t"),
            str(tmp_path / "t.c"),
            "-lm",
        ],
        check=True,
    )
    cechy = okna_testowe()
    wejscie = "\n".join(" ".join(f"{v:.6f}" for v in f) for f in cechy)
    wynik = subprocess.run([str(tmp_path / "t")], input=wejscie, capture_output=True, text=True, check=True)
    z_c = [w == "1" for w in wynik.stdout.split()]
    assert len(z_c) == len(cechy)
    rozne = sum(a != model.anomalia_q(f) for a, f in zip(z_c, cechy, strict=True))
    assert rozne / len(cechy) <= 0.005, f"{rozne} z {len(cechy)} okien"
    assert any(z_c) and not all(z_c)


def _s(ms: int | None) -> str:
    return "—" if ms is None else f"{ms / 1000:.1f} s".replace(".", ",")


def _proc(x: float) -> str:
    return f"{round(100 * x)} %"


def test_metryki_w_docs_detekcja(opis):
    """Kryterium akceptacji #22: metryki DR, FPR i opóźnienia w docs/detekcja.md, zgodne z make t20."""
    tekst = OPIS.read_text(encoding="utf-8")
    m = opis["metryki"]
    for klucz, nazwa in METODY:
        v = m[klucz]
        wiersz = (
            f"| {nazwa} | {v['wykryte']}/{v['anomalii']} ({_proc(v['dr'])}) | {v['falszywe']}/{v['normalnych']} "
            f"({_proc(v['fpr'])}) | {_s(v['opoznienie_sr_ms'])} | {_s(v['opoznienie_max_ms'])} |"
        )
        assert wiersz in tekst, wiersz
    for wariant in dp.ANOMALIE:
        komorki = []
        for klucz, _ in METODY:
            v = m[klucz]["na_wariant"][wariant.nazwa]
            komorki.append(f"{v['wykryte']}/{v['z']} | {_s(v['opoznienie_sr_ms'])}")
        wiersz = f"| `{wariant.nazwa}` | " + " | ".join(komorki) + " |"
        assert wiersz in tekst, wiersz
    assert f"| Próg | {opis['prog']:.2f}".replace(".", ",") in tekst
    assert f"{opis['skupiska']} skupisk" in tekst
    assert f"zajmują {opis['rozmiar_int8_B']} B" in tekst
