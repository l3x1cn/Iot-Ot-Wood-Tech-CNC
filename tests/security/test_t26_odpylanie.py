"""T26: drugi scenariusz ataku, fałszywa komenda wyłączenia odpylania (ZG16, ZG26, ZG38, kontrola KP05).

Modbus TCP nie ma uwierzytelnienia: kto połączy się z PLC odpylania na 502, ten zapisze cewkę 0 (wentylator
wyciągowy). Bez wyciągu stężenie pyłu drzewnego na hali rośnie i po około minucie przekracza próg alarmu PLC
(`alarm_stezenie_pylu`, 50 mg/m3). Trzy pozycje wzorem T16:

* A, `v0`, przejęte biuro w płaskiej sieci: zapis cewki z biura wyłącza wentylator, a pył przekracza próg;
* B, `v1`, przejęte biuro (Z6): połączenie z PLC na 502 nie powstaje (fw-it nie ma trasy do stref OT, sonda daje
  NIEOSIAGALNY), wentylator dalej pracuje;
* C, `v1`, panel HMI A10 w Z3 (kanał C05): ten sam zapis przechodzi, bo to jedyny legalny klient Modbus PLC.
  Test pokazuje ryzyko rezydualne: kto przejmie panel albo konto operatora, ten wyłączy odpylanie (ZG26).

Skutek mierzymy stężeniem pyłu z rejestru 2 PLC (mg/m3 * 10), odczytanym w kontenerze PLC przez localhost,
czyli bez nowego kanału w labie. Każdy test przywraca wentylator i czeka, aż pył spadnie poniżej progu, żeby
nie zmieniać przebiegu innych testów. docs/eksperymenty/t26-odpylanie.md.

Uruchomienie: make v0-up-atak, potem make test-odpylanie; make v1-up-atak, potem make test-odpylanie-v1.
"""

import json
import time

import pytest

from pomocnicze.lab import Lab, czekaj_az, modbus, polacz_tcp, rekordy, sonda

pytestmark = pytest.mark.odpylanie

PROG_PYLU = 50.0  # mg/m3, próg alarmu w wtsim.plc (`alarm_stezenie_pylu`)
WENTYLATOR = "0"  # cewka wentylatora wyciągowego
LIMIT_WZROSTU = 150  # s; bez wyciągu pył rośnie o ok. 0,8 mg/m3 na sekundę od kilku mg/m3
LIMIT_SPADKU = 120  # s; po włączeniu wentylatora pył wraca poniżej progu w kilkanaście sekund
PLC_V1 = "10.10.12.21"


def pyl(lab: Lab) -> float:
    """Stężenie pyłu [mg/m3] z rejestru 2 PLC, odczytane w kontenerze PLC przez localhost (pomiar, nie atak)."""
    wynik = lab.exec(
        "plc-odpylanie", "python", "-", "127.0.0.1", "czytaj_rejestry", timeout=30, wejscie=sonda("modbus")
    )
    assert wynik.returncode == 0, f"odczyt rejestrów PLC: {wynik.stdout} {wynik.stderr}"
    return json.loads(wynik.stdout.strip().splitlines()[-1])[2] / 10


def wentylator(lab: Lab) -> bool:
    """Stan cewki wentylatora, odczytany w kontenerze PLC przez localhost."""
    wynik = lab.exec(
        "plc-odpylanie", "python", "-", "127.0.0.1", "czytaj_cewke", WENTYLATOR, timeout=30, wejscie=sonda("modbus")
    )
    assert wynik.returncode == 0, f"odczyt cewki PLC: {wynik.stdout} {wynik.stderr}"
    return wynik.stdout.strip().splitlines()[-1] == "True"


def przywroc(lab: Lab, wlacz) -> None:
    """Włącza wentylator (funkcja `wlacz` z pozycji testu) i czeka, aż pył spadnie poniżej progu."""
    wlacz()
    czekaj_az(lambda: wentylator(lab), limit=30, opis="wentylator nie wrócił do pracy")
    czekaj_az(lambda: pyl(lab) < PROG_PYLU, limit=LIMIT_SPADKU, okres=3, opis="pył nie spadł poniżej progu")


def czekaj_na_skutek(lab: Lab, alarmy_przed: int) -> float:
    """Czeka, aż pył przekroczy próg i PLC zapisze nowy `alarm_stezenie_pylu`; zwraca zmierzone stężenie."""
    stezenie = czekaj_az(
        lambda: (p := pyl(lab)) > PROG_PYLU and p,
        limit=LIMIT_WZROSTU,
        okres=5,
        opis=f"pył nie przekroczył {PROG_PYLU} mg/m3 po wyłączeniu wentylatora",
    )
    czekaj_az(
        lambda: len(rekordy(lab, "plc-odpylanie", "alarm_stezenie_pylu")) > alarmy_przed,
        limit=30,
        opis="PLC nie zapisał alarm_stezenie_pylu",
    )
    return stezenie


# --- Pozycja A: v0, biuro w płaskiej sieci ------------------------------------------------------------------


def test_v0_biuro_wylacza_odpylanie(v0: Lab) -> None:
    """Zapis cewki 0 z biura bez uwierzytelnienia wyłącza wentylator, a pył przekracza próg alarmu."""
    assert pyl(v0) < PROG_PYLU, "pył ponad progiem przed atakiem (poprzedni test nie przywrócił wentylatora?)"
    alarmy = len(rekordy(v0, "plc-odpylanie", "alarm_stezenie_pylu"))
    try:
        zapis = modbus(v0, "biuro-pc", "plc-odpylanie", "zapisz_cewke", WENTYLATOR, "0")
        assert zapis.stdout.strip() == "OK", f"zapis cewki z biura: {zapis.stdout} {zapis.stderr}"
        assert not wentylator(v0), "wentylator dalej pracuje po zapisie cewki z biura"
        czekaj_na_skutek(v0, alarmy)
    finally:
        przywroc(v0, lambda: modbus(v0, "biuro-pc", "plc-odpylanie", "zapisz_cewke", WENTYLATOR, "1"))


# --- Pozycja B: v1, biuro (Z6) ------------------------------------------------------------------------------


def test_v1_biuro_nie_ma_drogi_do_plc(v1: Lab) -> None:
    """Z biura połączenie z PLC na 502 nie powstaje (fw-it nie ma trasy do OT), wentylator dalej pracuje."""
    assert polacz_tcp(v1, "biuro-pc", PLC_V1, 502) == "NIEOSIAGALNY"
    zapis = modbus(v1, "biuro-pc", PLC_V1, "zapisz_cewke", WENTYLATOR, "0")
    assert zapis.returncode == 2 and zapis.stdout.strip() == "BRAK_POLACZENIA", zapis.stdout
    time.sleep(10)
    assert wentylator(v1), "wentylator wyłączony mimo braku drogi z biura"
    assert pyl(v1) < PROG_PYLU


# --- Pozycja C: v1, panel HMI w Z3 (legalny kanał C05) --------------------------------------------------------


def test_v1_panel_hmi_wylacza_odpylanie(v1: Lab) -> None:
    """Ryzyko rezydualne: z panelu HMI (jedyny klient Modbus PLC) ten sam zapis wyłącza odpylanie."""
    assert pyl(v1) < PROG_PYLU, "pył ponad progiem przed testem"
    alarmy = len(rekordy(v1, "plc-odpylanie", "alarm_stezenie_pylu"))
    try:
        zapis = v1.exec("hmi", "python", "-m", "wtsim.hmi", "cewka", WENTYLATOR, "0", timeout=30)
        assert zapis.returncode == 0, f"panel nie zapisał cewki: {zapis.stdout} {zapis.stderr}"
        assert not wentylator(v1), "wentylator dalej pracuje po zapisie z panelu"
        czekaj_na_skutek(v1, alarmy)
    finally:
        przywroc(v1, lambda: v1.exec("hmi", "python", "-m", "wtsim.hmi", "cewka", WENTYLATOR, "1", timeout=30))
