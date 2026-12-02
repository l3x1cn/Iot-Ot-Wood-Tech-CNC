#!/usr/bin/env python3
"""T21: dane dla firmware ESP32 i ocena logu UART z QEMU (detektor anomalii prądu wrzeciona).

Dwa polecenia (sama biblioteka standardowa, więc `dane` działa też w Pythonie ESP-IDF przy budowaniu firmware):

  dane    --wyjscie dane_testowe.h
          Próbki testowe T19 (edge-ai/dane/test, w kolejności z manifest.csv) jako nagłówek C: prąd w mA (uint16)
          i opis każdej próbki. Firmware odtwarza je tak, jak czujnik podawałby odczyty co 100 ms.

  wyniki  LOG_UART [--wyjscie t21-wyniki.csv]
          Wiersze WYNIK z logu UART firmware zestawione z T20 (edge-ai/model/wyniki-testu.csv): alarm ESP32,
          alarm modelu int8 w Pythonie, początek anomalii i opóźnienie detekcji. Kod 1, gdy log jest niepełny.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

KORZEN = Path(__file__).resolve().parents[1]
DANE = KORZEN / "edge-ai/dane"
WYNIKI_T20 = KORZEN / "edge-ai/model/wyniki-testu.csv"
DT_MS = 100
ETYKIETA_ANOMALIA = "anomalia"

KOLUMNY = [
    "plik",
    "etykieta",
    "wariant",
    "okna",
    "okna_anomalii",
    "poczatek_anomalii_ms",
    "alarm_esp32_ms",
    "alarm_int8_t20_ms",
    "opoznienie_ms",
    "zgodny_z_t20",
]
WZOR_WYNIK = re.compile(
    r"^WYNIK plik=(?P<plik>\S+) etykieta=(?P<etykieta>\S+) okna=(?P<okna>\d+) "
    r"okna_anomalii=(?P<okna_anomalii>\d+) alarm_ms=(?P<alarm>\d+|-)\s*$"
)
WZOR_CZAS = re.compile(r"^CZAS okien=(\d+) obliczenia_okna_sr_us=(\d+) obliczenia_okna_max_us=(\d+)")


def probki_testowe() -> list[dict]:
    """Wiersze manifestu T19 ze zbioru testowego, w kolejności pliku."""
    with (DANE / "manifest.csv").open(encoding="utf-8") as f:
        return [w for w in csv.DictReader(f) if w["zbior"] == "test"]


def prad_ma(plik: Path) -> list[int]:
    """Prąd w mA z CSV Edge Impulse (timestamp ms, prad_A); sprawdza stały krok 100 ms."""
    with plik.open(encoding="utf-8") as f:
        wiersze = list(csv.DictReader(f))
    for i, w in enumerate(wiersze):
        if int(w["timestamp"]) != i * DT_MS:
            raise ValueError(f"{plik.name}: odczyt {i} ma znacznik {w['timestamp']}, oczekiwano {i * DT_MS}")
    wartosci = [round(float(w["prad_A"]) * 1000) for w in wiersze]
    if not all(0 <= v <= 0xFFFF for v in wartosci):
        raise ValueError(f"{plik.name}: prąd poza zakresem uint16 mA")
    return wartosci


def naglowek_danych() -> str:
    probki = probki_testowe()
    prad: list[int] = []
    opisy = []
    for w in probki:
        wartosci = prad_ma(DANE / w["plik"])
        if len(wartosci) != int(w["probki"]):
            raise ValueError(f"{w['plik']}: {len(wartosci)} odczytów, manifest podaje {w['probki']}")
        anomalia = 1 if w["etykieta"] == ETYKIETA_ANOMALIA else 0
        opisy.append(f'    {{"{w["plik"]}", {anomalia}, {len(prad)}, {len(wartosci)}}},')
        prad.extend(wartosci)
    wiersze_pradu = [", ".join(str(v) for v in prad[i : i + 16]) + "," for i in range(0, len(prad), 16)]
    return "\n".join(
        [
            "/* Próbki testowe T19 dla firmware T21, wygenerowane przez scripts/esp32_t21.py dane. Nie edytować. */",
            "#ifndef DANE_TESTOWE_H",
            "#define DANE_TESTOWE_H",
            "",
            "#include <stdint.h>",
            "",
            f"#define WT_PROBEK {len(probki)}",
            f"#define WT_ODCZYTOW {len(prad)}",
            "",
            "typedef struct {",
            "    const char *plik;",
            "    uint8_t anomalia;",
            "    uint32_t poczatek;",
            "    uint16_t odczytow;",
            "} wt_probka_t;",
            "",
            "static const uint16_t WT_PRAD_MA[WT_ODCZYTOW] = {",
            *(f"    {w}" for w in wiersze_pradu),
            "};",
            "",
            "static const wt_probka_t WT_PROBKI[WT_PROBEK] = {",
            *opisy,
            "};",
            "",
            "#endif",
            "",
        ]
    )


def _ms(tekst: str) -> int | None:
    return None if tekst in ("", "-") else int(tekst)


def wczytaj_log(log: Path) -> tuple[dict[str, dict], dict]:
    """Wiersze WYNIK (po pliku próbki) i podsumowanie (CZAS, KONIEC, SIEC) z logu UART."""
    wyniki: dict[str, dict] = {}
    podsumowanie: dict = {}
    for linia in log.read_text(encoding="utf-8", errors="replace").splitlines():
        linia = linia.strip()
        if m := WZOR_WYNIK.match(linia):
            wyniki[m["plik"]] = {
                "etykieta": m["etykieta"],
                "okna": int(m["okna"]),
                "okna_anomalii": int(m["okna_anomalii"]),
                "alarm_ms": _ms(m["alarm"]),
            }
        elif m := WZOR_CZAS.match(linia):
            podsumowanie["okien"], podsumowanie["sr_us"], podsumowanie["max_us"] = map(int, m.groups())
        elif linia.startswith(("KONIEC ", "SIEC ")):
            podsumowanie[linia.split(" ", 1)[0].lower()] = linia
    return wyniki, podsumowanie


def zestaw(log: Path) -> list[dict]:
    """Wynik ESP32 każdej próbki testowej zestawiony z T20. ValueError, gdy w logu brakuje próbki."""
    z_logu, _ = wczytaj_log(log)
    with WYNIKI_T20.open(encoding="utf-8") as f:
        t20 = {w["plik"]: w for w in csv.DictReader(f)}
    wiersze = []
    for p in probki_testowe():
        if p["plik"] not in z_logu:
            raise ValueError(f"{log}: brak wiersza WYNIK dla {p['plik']}")
        e, t = z_logu[p["plik"]], t20[p["plik"]]
        poczatek, alarm, alarm_t20 = _ms(t["poczatek_anomalii_ms"]), e["alarm_ms"], _ms(t["alarm_int8_ms"])
        wiersze.append(
            {
                "plik": p["plik"],
                "etykieta": p["etykieta"],
                "wariant": p["wariant"],
                "okna": e["okna"],
                "okna_anomalii": e["okna_anomalii"],
                "poczatek_anomalii_ms": poczatek,
                "alarm_esp32_ms": alarm,
                "alarm_int8_t20_ms": alarm_t20,
                "opoznienie_ms": None if alarm is None or poczatek is None else alarm - poczatek,
                "zgodny_z_t20": "tak" if alarm == alarm_t20 else "nie",
            }
        )
    return wiersze


def podsumuj(wiersze: list[dict]) -> dict:
    anomalie = [w for w in wiersze if w["etykieta"] == ETYKIETA_ANOMALIA]
    normalne = [w for w in wiersze if w["etykieta"] != ETYKIETA_ANOMALIA]
    opoznienia = [w["opoznienie_ms"] for w in anomalie if w["opoznienie_ms"] is not None]
    return {
        "wykryte": sum(w["alarm_esp32_ms"] is not None for w in anomalie),
        "anomalii": len(anomalie),
        "falszywe": sum(w["alarm_esp32_ms"] is not None for w in normalne),
        "normalnych": len(normalne),
        "opoznienie_sr_ms": round(sum(opoznienia) / len(opoznienia)) if opoznienia else None,
        "opoznienie_min_ms": min(opoznienia, default=None),
        "opoznienie_max_ms": max(opoznienia, default=None),
        "zgodne_z_t20": sum(w["zgodny_z_t20"] == "tak" for w in wiersze),
        "probek": len(wiersze),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pod = parser.add_subparsers(dest="polecenie", required=True)
    p_dane = pod.add_parser("dane", help="nagłówek C z próbkami testowymi T19")
    p_dane.add_argument("--wyjscie", type=Path, required=True)
    p_wyn = pod.add_parser("wyniki", help="ocena logu UART z QEMU")
    p_wyn.add_argument("log", type=Path)
    p_wyn.add_argument("--wyjscie", type=Path, help="CSV z wynikiem każdej próbki")
    args = parser.parse_args()

    if args.polecenie == "dane":
        args.wyjscie.parent.mkdir(parents=True, exist_ok=True)
        args.wyjscie.write_text(naglowek_danych(), encoding="utf-8")
        return

    try:
        wiersze = zestaw(args.log)
    except ValueError as e:
        sys.exit(f"niepełny log UART: {e}")
    if args.wyjscie:
        with args.wyjscie.open("w", newline="", encoding="utf-8") as f:
            pisarz = csv.DictWriter(f, KOLUMNY, lineterminator="\n")
            pisarz.writeheader()
            pisarz.writerows({k: ("" if v is None else v) for k, v in w.items()} for w in wiersze)
    s = podsumuj(wiersze)
    print(
        f"ESP32 w QEMU: anomalie z alarmem {s['wykryte']}/{s['anomalii']}, normalne z alarmem "
        f"{s['falszywe']}/{s['normalnych']}, opóźnienie śr. {s['opoznienie_sr_ms']} ms "
        f"(min. {s['opoznienie_min_ms']}, maks. {s['opoznienie_max_ms']}), zgodne z T20 int8 "
        f"{s['zgodne_z_t20']}/{s['probek']}"
    )


if __name__ == "__main__":
    main()
