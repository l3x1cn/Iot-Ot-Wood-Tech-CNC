#!/usr/bin/env python3
"""T20: model detekcji anomalii prądu wrzeciona (okna 2 s, cechy Flatten, K-means), kwantyzacja int8, metryki.

Model odtwarza impuls Edge Impulse, który zespół ustawia w Studio (docs/detekcja.md):
  - blok wejściowy *Time series*: 10 Hz, okno 2000 ms (20 odczytów), przesunięcie 500 ms (5 odczytów),
  - blok cech *Flatten*: średnia, minimum, maksimum, odchylenie standardowe prądu w oknie,
  - blok uczący *Anomaly detection (K-means)*: K skupisk, wynik anomalii = odległość do najbliższego
    skupiska minus jego promień (cechy po standaryzacji średnią i odchyleniem z treningu).

Uczenie wyłącznie na pracy normalnej (edge-ai/dane/trening, T19): próbki 01–24 każdego programu uczą
skupiska, próbki 25–30 (walidacja) ustalają próg alarmu. Zbiór testowy (edge-ai/dane/test) służy tylko do metryk.
Alarm: dwa kolejne okna z wynikiem powyżej progu (odporność na pojedyncze okno na granicy skupiska).

Kwantyzacja int8: cechy po standaryzacji i środki skupisk zapisane jako int8 ze stałą skalą SKALA_Q,
odległości liczone w int32, decyzja bez pierwiastka: okno jest anomalią, gdy dla każdego skupiska
d² > próg_k (int32). Tak liczy firmware ESP32 w T21 (edge-ai/model/model_anomalii.h).

Metryki na zbiorze testowym, dla modelu float, modelu int8 i reguły progowej W4 (prąd > 20 A, T17):
  - DR  (detection rate): odsetek próbek z anomalią, w których padł alarm, ogółem i na wariant,
  - FPR (false positive rate): odsetek próbek normalnych z alarmem (oraz odsetek okien normalnych powyżej progu),
  - opóźnienie detekcji: od pierwszego odczytu, w którym obciążenie różni się od legalnego programu (ten sam
    przebieg z tym samym ziarnem, tylko program legalny), do końca okna, w którym padł alarm.

Wynik (domyślnie edge-ai/model/): model_anomalii.json, model_anomalii.h, wyniki-testu.csv. Powtarzalny
(stałe ziarno K-means), więc `make t20` daje te same pliki co w repozytorium.
"""

import argparse
import csv
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path

import dane_pradu_t19 as dp

KORZEN = Path(__file__).resolve().parents[1]
DANE = KORZEN / "edge-ai/dane"
OKNO = 20  # odczytów = 2000 ms przy 10 Hz
KROK = 5  # odczytów = 500 ms
CECHY = ["srednia", "min", "max", "odch_std"]
SKUPISKA = 16
ZIARNO_KMEANS = 20
ITERACJE = 50
WALIDACJA_OD = 25  # próbki treningowe NN >= 25 ustalają próg, nie uczą skupisk
MARGINES = 0.1  # zapas progu ponad najwyższy wynik okna walidacyjnego
OKIEN_DO_ALARMU = 2
SKALA_Q = 1 / 16  # int8: krok 1/16 odchylenia standardowego, zakres ±7,9 odchylenia (poza nim nasycenie)
DT_MS = round(dp.DT * 1000)


def wczytaj(plik: Path) -> list[float]:
    with plik.open(encoding="utf-8") as f:
        czytnik = csv.reader(f)
        next(czytnik)
        return [float(a) for _, a in czytnik]


def okna(prad: list[float]) -> list[list[float]]:
    return [prad[i : i + OKNO] for i in range(0, len(prad) - OKNO + 1, KROK)]


def cechy(okno: list[float]) -> list[float]:
    """Blok Flatten: średnia, minimum, maksimum, odchylenie standardowe (populacyjne)."""
    srednia = sum(okno) / len(okno)
    odch = math.sqrt(sum((v - srednia) ** 2 for v in okno) / len(okno))
    return [srednia, min(okno), max(okno), odch]


def _d2(a: list[float], b: list[float]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b, strict=True))


def _najblizsze(x: list[float], srodki: list[list[float]]) -> int:
    return min(range(len(srodki)), key=lambda k: _d2(x, srodki[k]))


def kmeans(punkty: list[list[float]], k: int, ziarno: int) -> list[list[float]]:
    """K-means z inicjalizacją k-means++ i stałym ziarnem (powtarzalny wynik)."""
    los = random.Random(ziarno)
    srodki = [punkty[los.randrange(len(punkty))]]
    while len(srodki) < k:
        odl = [min(_d2(p, s) for s in srodki) for p in punkty]
        cel, suma = los.random() * sum(odl), 0.0
        for p, d in zip(punkty, odl, strict=True):
            suma += d
            if suma >= cel:
                srodki.append(p)
                break
    for _ in range(ITERACJE):
        grupy: list[list[list[float]]] = [[] for _ in srodki]
        for p in punkty:
            grupy[_najblizsze(p, srodki)].append(p)
        nowe = [[sum(c) / len(g) for c in zip(*g, strict=True)] if g else s for s, g in zip(srodki, grupy, strict=True)]
        if nowe == srodki:
            break
        srodki = nowe
    return srodki


@dataclass
class Model:
    srednie: list[float]
    odchylenia: list[float]
    srodki: list[list[float]]
    promienie: list[float]
    prog: float

    def standaryzuj(self, f: list[float]) -> list[float]:
        return [(v - m) / s for v, m, s in zip(f, self.srednie, self.odchylenia, strict=True)]

    def wynik(self, f: list[float]) -> float:
        """Wynik anomalii jak w Edge Impulse K-means: odległość do najbliższego skupiska minus jego promień."""
        x = self.standaryzuj(f)
        return min(math.sqrt(_d2(x, s)) - r for s, r in zip(self.srodki, self.promienie, strict=True))

    def anomalia(self, f: list[float]) -> bool:
        return self.wynik(f) > self.prog

    # --- int8 ---
    @staticmethod
    def q8(v: float) -> int:
        return max(-128, min(127, math.floor(v / SKALA_Q + 0.5)))

    def srodki_q(self) -> list[list[int]]:
        return [[self.q8(v) for v in s] for s in self.srodki]

    def progi_q(self) -> list[int]:
        """Próg d² w jednostkach int8² na skupisko: anomalia, gdy d²_k > próg_k dla każdego k."""
        return [math.floor(((r + self.prog) / SKALA_Q) ** 2) for r in self.promienie]

    def anomalia_q(self, f: list[float]) -> bool:
        x = [self.q8(v) for v in self.standaryzuj(f)]
        return all(
            sum((a - b) ** 2 for a, b in zip(x, s, strict=True)) > p
            for s, p in zip(self.srodki_q(), self.progi_q(), strict=True)
        )


def pliki_treningowe() -> tuple[list[Path], list[Path]]:
    """(uczenie, walidacja): podział treningu T19 po numerze próbki, wyłącznie praca normalna."""
    uczenie, walidacja = [], []
    for plik in sorted((DANE / "trening").glob("*.csv")):
        nr = int(plik.stem.rsplit("-", 1)[1])
        (walidacja if nr >= WALIDACJA_OD else uczenie).append(plik)
    return uczenie, walidacja


def ucz() -> Model:
    uczenie, walidacja = pliki_treningowe()
    surowe = [cechy(o) for p in uczenie for o in okna(wczytaj(p))]
    kolumny = list(zip(*surowe, strict=True))
    srednie = [sum(c) / len(c) for c in kolumny]
    odchylenia = [math.sqrt(sum((v - m) ** 2 for v in c) / len(c)) for c, m in zip(kolumny, srednie, strict=True)]
    model = Model(srednie, odchylenia, [], [], 0.0)
    punkty = [model.standaryzuj(f) for f in surowe]
    model.srodki = kmeans(punkty, SKUPISKA, ZIARNO_KMEANS)
    model.promienie = [0.0] * SKUPISKA
    for p in punkty:
        k = _najblizsze(p, model.srodki)
        model.promienie[k] = max(model.promienie[k], math.sqrt(_d2(p, model.srodki[k])))
    najwyzszy = max(model.wynik(cechy(o)) for p in walidacja for o in okna(wczytaj(p)))
    model.prog = math.ceil((max(najwyzszy, 0.0) + MARGINES) * 100) / 100
    return model


def pierwszy_alarm(flagi: list[bool]) -> int | None:
    """Indeks okna, w którym padł alarm (OKIEN_DO_ALARMU kolejnych okien z anomalią), albo None."""
    seria = 0
    for i, f in enumerate(flagi):
        seria = seria + 1 if f else 0
        if seria >= OKIEN_DO_ALARMU:
            return i
    return None


def poczatek_anomalii(wiersz: dict) -> int | None:
    """Pierwszy odczyt, w którym próbka różni się od tego samego przebiegu z legalnym programem (ms)."""
    if wiersz["etykieta"] != dp.ETYKIETA_ANOMALIA:
        return None
    wariant = next(w for w in dp.ANOMALIE if w.nazwa == wiersz["wariant"])
    ziarno = int(wiersz["ziarno"])
    zmieniony = dp.przebieg(wariant.tekst(), ziarno)
    legalny = dp.przebieg((dp.PROJEKTY / wariant.program).read_text(encoding="utf-8"), ziarno)
    for z, legal in zip(zmieniony, legalny, strict=False):  # anomalia może zmienić długość programu
        if z["prad_A"] != legal["prad_A"]:
            return z["timestamp"]
    raise ValueError(f"{wiersz['plik']}: przebieg nie różni się od legalnego")


def koniec_okna_ms(indeks: int) -> int:
    return (indeks * KROK + OKNO - 1) * DT_MS


def ocen(model: Model) -> list[dict]:
    """Wynik każdej próbki testowej: alarm i jego czas dla modelu float, int8 i reguły W4."""
    with (DANE / "manifest.csv").open(encoding="utf-8") as f:
        test = [w for w in csv.DictReader(f) if w["zbior"] == "test"]
    wyniki = []
    for w in test:
        prad = wczytaj(DANE / w["plik"])
        f_okien = [cechy(o) for o in okna(prad)]
        flagi = [model.anomalia(f) for f in f_okien]
        flagi_q = [model.anomalia_q(f) for f in f_okien]
        alarm, alarm_q = pierwszy_alarm(flagi), pierwszy_alarm(flagi_q)
        w4 = next((i * DT_MS for i, a in enumerate(prad) if a > dp.PROG_W4), None)
        wyniki.append(
            {
                "plik": w["plik"],
                "etykieta": w["etykieta"],
                "wariant": w["wariant"],
                "okna": len(f_okien),
                "okna_powyzej_progu": sum(flagi),
                "wynik_max": f"{max(model.wynik(f) for f in f_okien):.3f}",
                "poczatek_anomalii_ms": poczatek_anomalii(w),
                "alarm_ms": None if alarm is None else koniec_okna_ms(alarm),
                "alarm_int8_ms": None if alarm_q is None else koniec_okna_ms(alarm_q),
                "w4_ms": w4,
            }
        )
    return wyniki


def podsumuj(wyniki: list[dict], kolumna: str) -> dict:
    """DR, FPR i opóźnienia (ms) dla jednej metody (kolumna z czasem alarmu)."""
    anomalie = [w for w in wyniki if w["etykieta"] == dp.ETYKIETA_ANOMALIA]
    normalne = [w for w in wyniki if w["etykieta"] == dp.ETYKIETA_NORMA]
    wykryte = [w for w in anomalie if w[kolumna] is not None]
    opoznienia = sorted(w[kolumna] - w["poczatek_anomalii_ms"] for w in wykryte)
    na_wariant = {}
    for wariant in dp.ANOMALIE:
        grupa = [w for w in anomalie if w["wariant"] == wariant.nazwa]
        trafione = [w for w in grupa if w[kolumna] is not None]
        op = [w[kolumna] - w["poczatek_anomalii_ms"] for w in trafione]
        na_wariant[wariant.nazwa] = {
            "wykryte": len(trafione),
            "z": len(grupa),
            "opoznienie_sr_ms": round(sum(op) / len(op)) if op else None,
        }
    return {
        "dr": len(wykryte) / len(anomalie),
        "wykryte": len(wykryte),
        "anomalii": len(anomalie),
        "fpr": sum(w[kolumna] is not None for w in normalne) / len(normalne),
        "falszywe": sum(w[kolumna] is not None for w in normalne),
        "normalnych": len(normalne),
        "opoznienie_sr_ms": round(sum(opoznienia) / len(opoznienia)) if opoznienia else None,
        "opoznienie_max_ms": max(opoznienia) if opoznienia else None,
        "na_wariant": na_wariant,
    }


def metryki(wyniki: list[dict]) -> dict:
    normalne = [w for w in wyniki if w["etykieta"] == dp.ETYKIETA_NORMA]
    return {
        "model_float": podsumuj(wyniki, "alarm_ms"),
        "model_int8": podsumuj(wyniki, "alarm_int8_ms"),
        "regula_w4": podsumuj(wyniki, "w4_ms"),
        "fpr_okien": sum(w["okna_powyzej_progu"] for w in normalne) / sum(w["okna"] for w in normalne),
    }


def naglowek_c(model: Model) -> str:
    """Model int8 dla firmware ESP32 (T21): standaryzacja, środki skupisk, progi d²."""

    def tablica(wartosci) -> str:
        return ", ".join(str(v) for v in wartosci)

    srodki = ",\n".join(f"    {{{tablica(s)}}}" for s in model.srodki_q())
    return f"""/* Model anomalii prądu wrzeciona (T20), wygenerowany przez `make t20`. Nie edytować ręcznie.
 * Okno {OKNO} odczytów co {DT_MS} ms, przesunięcie {KROK}; cechy: {", ".join(CECHY)}.
 * Wejście: x_q[i] = nasycenie do [-128, 127] z floor((cecha[i] - WT_SREDNIE[i]) / WT_ODCHYLENIA[i] / WT_SKALA_Q + 0.5).
 * Okno jest anomalią, gdy dla każdego skupiska k: suma (x_q[i] - WT_SRODKI[k][i])^2 > WT_PROGI_D2[k].
 * Alarm: {OKIEN_DO_ALARMU} kolejne okna z anomalią.
 */
#ifndef MODEL_ANOMALII_H
#define MODEL_ANOMALII_H

#include <stdint.h>

#define WT_OKNO {OKNO}
#define WT_KROK {KROK}
#define WT_CECHY {len(CECHY)}
#define WT_SKUPISKA {SKUPISKA}
#define WT_OKIEN_DO_ALARMU {OKIEN_DO_ALARMU}
#define WT_SKALA_Q {SKALA_Q!r}f

static const float WT_SREDNIE[WT_CECHY] = {{{tablica(f"{v:.6f}f" for v in model.srednie)}}};
static const float WT_ODCHYLENIA[WT_CECHY] = {{{tablica(f"{v:.6f}f" for v in model.odchylenia)}}};
static const int8_t WT_SRODKI[WT_SKUPISKA][WT_CECHY] = {{
{srodki}
}};
static const int32_t WT_PROGI_D2[WT_SKUPISKA] = {{{tablica(model.progi_q())}}};

#endif
"""


KOLUMNY_WYNIKOW = [
    "plik",
    "etykieta",
    "wariant",
    "okna",
    "okna_powyzej_progu",
    "wynik_max",
    "poczatek_anomalii_ms",
    "alarm_ms",
    "alarm_int8_ms",
    "w4_ms",
]


def zapisz(wyjscie: Path) -> dict:
    """Uczy model, liczy metryki i zapisuje pliki do katalogu `wyjscie`. Zwraca opis modelu z metrykami."""
    wyjscie.mkdir(parents=True, exist_ok=True)
    model = ucz()
    wyniki = ocen(model)
    uczenie, walidacja = pliki_treningowe()
    opis = {
        "impuls": {"czestotliwosc_hz": round(1 / dp.DT), "okno_ms": OKNO * DT_MS, "przesuniecie_ms": KROK * DT_MS},
        "cechy": CECHY,
        "skupiska": SKUPISKA,
        "probki_uczace": len(uczenie),
        "probki_walidacyjne": len(walidacja),
        "prog": model.prog,
        "okien_do_alarmu": OKIEN_DO_ALARMU,
        "standaryzacja": {
            "srednie": [round(v, 6) for v in model.srednie],
            "odchylenia": [round(v, 6) for v in model.odchylenia],
        },
        "srodki": [[round(v, 6) for v in s] for s in model.srodki],
        "promienie": [round(v, 6) for v in model.promienie],
        "int8": {"skala": SKALA_Q, "srodki": model.srodki_q(), "progi_d2": model.progi_q()},
        "rozmiar_int8_B": SKUPISKA * len(CECHY) + 4 * SKUPISKA + 2 * 4 * len(CECHY),
        "metryki": metryki(wyniki),
    }
    (wyjscie / "model_anomalii.json").write_text(
        json.dumps(opis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (wyjscie / "model_anomalii.h").write_text(naglowek_c(model), encoding="utf-8")
    with (wyjscie / "wyniki-testu.csv").open("w", newline="", encoding="utf-8") as f:
        pisarz = csv.DictWriter(f, KOLUMNY_WYNIKOW, lineterminator="\n")
        pisarz.writeheader()
        pisarz.writerows({k: ("" if v is None else v) for k, v in w.items()} for w in wyniki)
    return opis


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--wyjscie", type=Path, default=KORZEN / "edge-ai/model", help="katalog wynikowy")
    args = parser.parse_args()
    opis = zapisz(args.wyjscie)
    print(f"próg wyniku anomalii {opis['prog']}, model int8 {opis['rozmiar_int8_B']} B")
    for nazwa, m in opis["metryki"].items():
        if isinstance(m, dict):
            print(
                f"{nazwa:12} DR {m['wykryte']}/{m['anomalii']}  FPR {m['falszywe']}/{m['normalnych']}  "
                f"opóźnienie śr. {m['opoznienie_sr_ms']} ms, maks. {m['opoznienie_max_ms']} ms"
            )
    print(f"zapisano model_anomalii.json, model_anomalii.h i wyniki-testu.csv w {args.wyjscie}")


if __name__ == "__main__":
    main()
