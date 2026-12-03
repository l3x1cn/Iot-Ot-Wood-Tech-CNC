"""Lab v1: legalna ścieżka sterowania z panelu operatora HMI A10 w strefie nadzoru Z3 (T35).

Panel (usługa `hmi`, 10.10.20.10) jest jedynym klientem Modbus PLC odpylania (kanał C05, conduit K3) i jedynym
kontem MQTT z prawem zapisu w tematach komend na lokalnym brokerze A14 (kanał C06, conduit K4, przepływ N01).
Każdy test pozytywny ma obok test negatywny:

* komendy START/STOP: panel zatrzymuje i uruchamia `cnc-1` (wpis `komenda_mqtt` w logu obrabiarki), a z innych
  stref ta sama komenda nie dociera. Z biura (Z6), z IDMZ (Z5) i z obcego urządzenia w komórce (Z1) do A14 nie ma
  połączenia (TIMEOUT na fw-ot, z biura NIEOSIAGALNY, bo fw-it nie ma trasy do OT); obrabiarka `cnc-2` (Z1),
  która ma kanał C02 do A14, łączy się swoim kontem, ale ACL porzuca jej komendę;
* Modbus: panel zapisuje cewkę PLC (wpis `zmiana_cewek` w logu PLC), a z pozostałych stref połączenie z 502 kończy
  się TIMEOUT na fw-ot (z biura NIEOSIAGALNY na fw-it).

Komendę i zapis cewki wydaje operator: `docker compose exec hmi python -m wtsim.hmi komenda|cewka …`.
Przepustnica (cewka 1) i komenda wracają do stanu sprzed testu, żeby nie zmieniać przebiegu innych testów.
Adresujemy po IP: strefy to różne sieci Dockera.

Uruchomienie: make v1-up-atak, potem make test-hmi (albo make test-v1).
"""

import subprocess
import time

import pytest

from pomocnicze.lab import Lab, czekaj_az, polacz_tcp, rekordy, sonda

pytestmark = pytest.mark.hmi

# Adresy ze strefowania v1 (docs/architektura/strefy-i-conduity.md).
PLC = "10.10.12.21"
A14 = "10.10.30.14"
SIEC_OT = "10.10.0.0/16"
FW_OT_Z5 = "10.10.35.253"
TEMAT_CNC_1 = "wood-tech/hala1/cnc-1/komenda"

# Oczekiwany wynik sondy TCP: fw-ot gubi pakiety (TIMEOUT), a fw-it nie ma trasy do stref OT, więc biuro (Z6)
# dostaje od razu ICMP „sieć nieosiągalna” (NIEOSIAGALNY), jak w test_v1_segmentacja.py.
GUBI_FW_OT = "TIMEOUT"
BRAK_TRASY_FW_IT = "NIEOSIAGALNY"

# Źródła spoza Z3, które nie mają kanału do A14 (strefa: usługa, interpreter sondy TCP, oczekiwany wynik).
BEZ_KANALU_DO_A14 = {
    "Z1": ("atakujacy-z1", "python3", GUBI_FW_OT),
    "Z5": ("sonda-z5", "python3", GUBI_FW_OT),
    "Z6": ("biuro-pc", "python3", BRAK_TRASY_FW_IT),
}
# Źródła spoza Z3 dla Modbus: obrabiarka i obce urządzenie w Z1, stacja CAD w Z4, IDMZ, biuro.
BEZ_KANALU_DO_PLC = {
    "Z1 cnc-1": ("cnc-1", "python", GUBI_FW_OT),
    "Z1 atakujacy-z1": ("atakujacy-z1", "python3", GUBI_FW_OT),
    "Z4 cad-stacja": ("cad-stacja", "python", GUBI_FW_OT),
    "Z5 sonda-z5": ("sonda-z5", "python3", GUBI_FW_OT),
    "Z6 biuro-pc": ("biuro-pc", "python3", BRAK_TRASY_FW_IT),
}


def operator(v1: Lab, *polecenie: str) -> subprocess.CompletedProcess[str]:
    """Polecenie operatora na panelu (`python -m wtsim.hmi komenda|cewka …`)."""
    return v1.exec("hmi", "python", "-m", "wtsim.hmi", *polecenie, timeout=60)


def komendy_cnc_1(v1: Lab) -> list[dict]:
    return [r for r in rekordy(v1, "cnc-1", "komenda_mqtt") if r.get("temat") == TEMAT_CNC_1]


def czekaj_na_komende(v1: Lab, przed: int, komenda: str) -> None:
    czekaj_az(
        lambda: [r for r in komendy_cnc_1(v1)[przed:] if r.get("komenda") == komenda],
        limit=20,
        okres=1,
        opis=f"cnc-1 nie odebrał komendy {komenda} z panelu HMI (brak `komenda_mqtt` w logu)",
    )


def zmiany_przepustnicy(v1: Lab) -> list[bool]:
    return [r["przepustnica"] for r in rekordy(v1, "plc-odpylanie", "zmiana_cewek") if "przepustnica" in r]


def czekaj_na_przepustnice(v1: Lab, przed: int, stan: bool) -> None:
    czekaj_az(
        lambda: stan in zmiany_przepustnicy(v1)[przed:],
        limit=15,
        okres=1,
        opis=f"PLC nie zmienił przepustnicy na {stan} po zapisie z panelu HMI (brak `zmiana_cewek`)",
    )


@pytest.fixture
def trasa_z5_przez_fw_ot(v1: Lab):
    """sonda-z5 kieruje ruch do OT na fw-ot; bez tej trasy pakiety poszłyby na fw-it i nic nie mówiły o fw-ot."""
    trasa = v1.exec("sonda-z5", "ip", "route", "replace", SIEC_OT, "via", FW_OT_Z5)
    assert trasa.returncode == 0, trasa.stderr
    try:
        yield
    finally:
        v1.exec("sonda-z5", "ip", "route", "del", SIEC_OT)


# --- Panel działa: połączenie z A14 i odczyt PLC -------------------------------------------------------------


def test_panel_polaczony_z_a14_i_czyta_plc(v1: Lab) -> None:
    """Kanały C06 i C05 w tle: panel łączy się z A14 kontem `hmi` i czyta stan PLC po Modbus."""
    czekaj_az(
        lambda: "as hmi" in v1.logi("broker-lokalny"),
        limit=60,
        okres=3,
        opis="panel HMI nie połączył się z lokalnym brokerem A14 (brak 'as hmi' w logach)",
    )
    podglad = czekaj_az(
        lambda: rekordy(v1, "hmi", "podglad_odpylania"),
        limit=30,
        okres=2,
        opis="panel HMI nie odczytał PLC po Modbus (brak `podglad_odpylania` w logu panelu)",
    )
    assert {"wentylator", "przepustnica", "pyl_mg_m3"} <= podglad[-1].keys()


# --- Komendy START/STOP (C06, N01) ---------------------------------------------------------------------------


def test_hmi_zatrzymuje_i_uruchamia_cnc_1(v1: Lab) -> None:
    """Test pozytywny: STOP i START z panelu docierają do cnc-1 przez A14 (wpis `komenda_mqtt`)."""
    for komenda in ("STOP", "START"):
        przed = len(komendy_cnc_1(v1))
        wynik = operator(v1, "komenda", "cnc-1", komenda)
        assert wynik.returncode == 0, f"panel nie wysłał {komenda}: {wynik.stdout} {wynik.stderr}"
        assert '"komenda_wyslana"' in wynik.stdout, wynik.stdout
        czekaj_na_komende(v1, przed, komenda)


@pytest.mark.parametrize("strefa", sorted(BEZ_KANALU_DO_A14), ids=str)
def test_komenda_z_innej_strefy_nie_ma_drogi_do_a14(v1: Lab, strefa: str, trasa_z5_przez_fw_ot: None) -> None:
    """Test negatywny (sieć): z Z1 (obce urządzenie) i Z5 połączenie z A14:8883 kończy się TIMEOUT na fw-ot, z Z6
    fw-it nie ma trasy do OT (NIEOSIAGALNY)."""
    usluga, python, oczekiwany = BEZ_KANALU_DO_A14[strefa]
    assert polacz_tcp(v1, usluga, A14, 8883, python=python) == oczekiwany


def test_komenda_z_konta_obrabiarki_odrzucona(v1: Lab) -> None:
    """Test negatywny (ACL): cnc-2 w Z1 łączy się z A14 swoim kontem i wysyła STOP do cnc-1, ale komenda nie dociera.

    Broker potwierdza publikację (PUBACK) i porzuca ją przez ACL, więc patrzymy na skutek: w logu cnc-1 nie ma
    nowego wpisu `komenda_mqtt`. Kontrola pozytywna: zaraz potem ta sama komenda z panelu dociera, więc brak
    wpisu nie bierze się z martwej subskrypcji obrabiarki.
    """
    przed = len(komendy_cnc_1(v1))
    wynik = v1.exec(
        "cnc-2", "python", "-", A14, "8883", TEMAT_CNC_1, "STOP", timeout=45, wejscie=sonda("mqtt_publikacja")
    )
    assert wynik.stdout.strip().endswith("OK"), f"cnc-2 nie wysłał komendy (sonda): {wynik.stdout} {wynik.stderr}"
    time.sleep(5)
    assert komendy_cnc_1(v1)[przed:] == [], "komenda z konta cnc-2 dotarła do cnc-1 — ACL komend nie działa"

    kontrola = len(komendy_cnc_1(v1))
    for komenda in ("STOP", "START"):
        assert operator(v1, "komenda", "cnc-1", komenda).returncode == 0
    czekaj_na_komende(v1, kontrola, "START")


# --- Modbus do PLC odpylania (C05) ---------------------------------------------------------------------------


def test_hmi_zapisuje_cewke_plc(v1: Lab) -> None:
    """Test pozytywny: panel zamyka i otwiera przepustnicę (cewka 1); PLC loguje obie zmiany (`zmiana_cewek`)."""
    przed = len(zmiany_przepustnicy(v1))
    try:
        zamknij = operator(v1, "cewka", "1", "0")
        assert zamknij.returncode == 0, f"panel nie zapisał cewki: {zamknij.stdout} {zamknij.stderr}"
        czekaj_na_przepustnice(v1, przed, False)
    finally:
        otworz = operator(v1, "cewka", "1", "1")
    assert otworz.returncode == 0, f"panel nie otworzył przepustnicy: {otworz.stdout} {otworz.stderr}"
    czekaj_na_przepustnice(v1, przed, True)


def test_tylko_panel_laczy_sie_z_modbus(v1: Lab) -> None:
    """Kontrola pozytywna dla testu niżej: z panelu w Z3 połączenie TCP z PLC:502 się udaje."""
    assert polacz_tcp(v1, "hmi", PLC, 502, python="python") == "POLACZONO"


@pytest.mark.parametrize("zrodlo", sorted(BEZ_KANALU_DO_PLC), ids=str)
def test_modbus_z_innej_strefy_timeout(v1: Lab, zrodlo: str, trasa_z5_przez_fw_ot: None) -> None:
    """Test negatywny: z Z1, Z4 i Z5 połączenie z PLC:502 kończy się TIMEOUT (fw-ot gubi pakiety), z Z6
    NIEOSIAGALNY (fw-it nie ma trasy do OT)."""
    usluga, python, oczekiwany = BEZ_KANALU_DO_PLC[zrodlo]
    assert polacz_tcp(v1, usluga, PLC, 502, python=python) == oczekiwany
