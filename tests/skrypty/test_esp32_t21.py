"""T21: firmware ESP32 w QEMU (edge-ai/firmware, scripts/esp32_t21.py, evidence/etap-5/).

Pilnuje kryteriów akceptacji issue #23 na dowodach w repozytorium (bez Dockera): alarm przy anomalii i brak alarmu
przy pracy normalnej, uruchomienie bez sieci, zmierzone opóźnienie detekcji, zgodność decyzji ESP32 z modelem int8
z T20 oraz tabel w docs/eksperymenty/t21-esp32-qemu.md z logiem UART. Samo uruchomienie w QEMU robi job esp32 w CI
(`make t21`), który porównuje świeży wynik z evidence/etap-5/t21-wyniki.csv.
"""

import csv
import re
from pathlib import Path

import esp32_t21 as e
import pytest

KORZEN = Path(__file__).resolve().parents[2]
DOWODY = KORZEN / "evidence/etap-5"
LOG = DOWODY / "t21-uart.log"
OPIS = KORZEN / "docs/eksperymenty/t21-esp32-qemu.md"


@pytest.fixture(scope="module")
def wiersze() -> list[dict]:
    return e.zestaw(LOG)


@pytest.fixture(scope="module")
def podsumowanie(wiersze) -> dict:
    return e.podsumuj(wiersze)


def test_naglowek_danych_odpowiada_manifestowi():
    """dane_testowe.h zawiera każdą próbkę testową z manifestu, w jego kolejności i z pełną liczbą odczytów."""
    tekst = e.naglowek_danych()
    probki = e.probki_testowe()
    assert f"#define WT_PROBEK {len(probki)}" in tekst
    assert f"#define WT_ODCZYTOW {sum(int(p['probki']) for p in probki)}" in tekst
    opisy = re.findall(r'\{"(test/[^"]+)", ([01]), (\d+), (\d+)\}', tekst)
    assert [o[0] for o in opisy] == [p["plik"] for p in probki]
    for (_, anomalia, _, odczytow), p in zip(opisy, probki, strict=True):
        assert int(anomalia) == (p["etykieta"] == e.ETYKIETA_ANOMALIA)
        assert int(odczytow) == int(p["probki"])


def test_prad_w_ma_bez_straty_dokladnosci():
    """CSV ma prąd z dokładnością do 1 mA, więc zapis uint16 w mA niczego nie zaokrągla."""
    for p in e.probki_testowe():
        plik = e.DANE / p["plik"]
        with plik.open(encoding="utf-8") as f:
            wartosci = [w["prad_A"] for w in csv.DictReader(f)]
        assert [f"{v / 1000:.3f}" for v in e.prad_ma(plik)] == wartosci, p["plik"]


def test_log_uart_kompletny():
    """Firmware przetworzył wszystkie próbki i doszedł do końca (wiersz KONIEC)."""
    z_logu, podsum = e.wczytaj_log(LOG)
    assert set(z_logu) == {p["plik"] for p in e.probki_testowe()}
    assert "koniec" in podsum and "okien" in podsum


def test_alarm_przy_anomalii_i_brak_przy_normie(podsumowanie):
    """Kryterium #23: przypadek pozytywny (anomalia → alarm) i negatywny (praca normalna → brak alarmu)."""
    assert podsumowanie["wykryte"] == podsumowanie["anomalii"] > 0
    assert podsumowanie["falszywe"] == 0 and podsumowanie["normalnych"] > 0
    _, podsum = e.wczytaj_log(LOG)
    assert podsum["koniec"] == (
        f"KONIEC anomalie_z_alarmem={podsumowanie['wykryte']}/{podsumowanie['anomalii']} "
        f"normalne_z_alarmem={podsumowanie['falszywe']}/{podsumowanie['normalnych']}"
    )


def test_alarm_lokalny_w_logu(wiersze):
    """Każdy alarm ma wiersz ALARM z GPIO w chwili detekcji, a nie dopiero w podsumowaniu."""
    tekst = LOG.read_text(encoding="utf-8")
    for w in wiersze:
        wiersz = f"ALARM plik={w['plik']} t_ms={w['alarm_esp32_ms']} gpio2=1"
        assert (wiersz in tekst) == (w["alarm_esp32_ms"] is not None), w["plik"]


def test_dziala_bez_sieci():
    """Kryterium #23: QEMU bez karty sieciowej, kontener bez sieci, firmware bez Wi-Fi i TCP/IP."""
    tekst = LOG.read_text(encoding="utf-8")
    polecenie = next(linia for linia in tekst.splitlines() if linia.startswith("# polecenie: "))
    assert " -nic none " in polecenie and "open_eth" not in polecenie
    assert "# interfejsy kontenera: lo \n" in tekst
    assert "\nSIEC brak: firmware bez Wi-Fi i stosu TCP/IP" in tekst
    # Sterownik Wi-Fi, esp_netif i lwIP logują przy starcie (np. „I (…) wifi:”); tabela partycji ma tylko nazwę
    # domyślnej partycji NVS („WiFi data”), która nie oznacza uruchomionego radia.
    assert not re.search(r"\bwifi:|esp_netif|lwip", tekst, re.IGNORECASE)


def test_decyzje_esp32_zgodne_z_t20(wiersze):
    """Firmware liczy jak model int8 z T20: alarm w tej samej chwili w każdej próbce."""
    rozne = [w["plik"] for w in wiersze if w["zgodny_z_t20"] != "tak"]
    assert not rozne


def test_opoznienie_zmierzone(wiersze):
    """Kryterium #23: opóźnienie detekcji zmierzone dla każdej wykrytej anomalii i nigdy ujemne."""
    for w in wiersze:
        if w["etykieta"] == e.ETYKIETA_ANOMALIA:
            assert w["opoznienie_ms"] is not None and w["opoznienie_ms"] >= 0, w["plik"]


def test_csv_wynikow_zgodny_z_logiem(tmp_path):
    """evidence/etap-5/t21-wyniki.csv to wynik `scripts/esp32_t21.py wyniki` na logu z repozytorium."""
    with (DOWODY / "t21-wyniki.csv").open(encoding="utf-8") as f:
        z_repo = list(csv.DictReader(f))
    oczekiwane = [{k: ("" if v is None else str(v)) for k, v in w.items()} for w in e.zestaw(LOG)]
    assert z_repo == oczekiwane


def _s(ms: float | None) -> str:
    return "—" if ms is None else f"{ms / 1000:.1f} s".replace(".", ",")


def test_tabele_w_opisie(wiersze, podsumowanie):
    """Tabele w docs/eksperymenty/t21-esp32-qemu.md zgadzają się z logiem UART."""
    tekst = OPIS.read_text(encoding="utf-8")
    s = podsumowanie
    assert (
        f"| ESP32 w QEMU (int8) | {s['wykryte']}/{s['anomalii']} | {s['falszywe']}/{s['normalnych']} | "
        f"{_s(s['opoznienie_sr_ms'])} | {_s(s['opoznienie_min_ms'])} | {_s(s['opoznienie_max_ms'])} | "
        f"{s['zgodne_z_t20']}/{s['probek']} |"
    ) in tekst
    for wariant in sorted({w["wariant"] for w in wiersze}, key=[w["wariant"] for w in wiersze].index):
        grupa = [w for w in wiersze if w["wariant"] == wariant]
        z_alarmem = sum(w["alarm_esp32_ms"] is not None for w in grupa)
        op = [w["opoznienie_ms"] for w in grupa if w["opoznienie_ms"] is not None]
        sr = sum(op) / len(op) if op else None
        wiersz = f"| `{wariant}` | {grupa[0]['etykieta']} | {z_alarmem}/{len(grupa)} | {_s(sr)} |"
        assert wiersz in tekst, wiersz
    _, podsum = e.wczytaj_log(LOG)
    assert f"{podsum['sr_us']} µs" in tekst


def test_wersja_obrazu_esp_idf_w_opisie():
    """Opis podaje tę samą przypiętą wersję obrazu ESP-IDF co skrypt (z digestem)."""
    skrypt = (KORZEN / "scripts/esp32_t21.sh").read_text(encoding="utf-8")
    obraz = re.search(r"(espressif/idf:v[\d.]+)@(sha256:[0-9a-f]{64})", skrypt)
    assert obraz, "obraz espressif/idf w skrypcie musi mieć wersję i digest"
    tekst = OPIS.read_text(encoding="utf-8")
    assert obraz[1] in tekst and obraz[2] in tekst
    assert obraz[1].split(":v")[1] in LOG.read_text(encoding="utf-8").splitlines()[0]
