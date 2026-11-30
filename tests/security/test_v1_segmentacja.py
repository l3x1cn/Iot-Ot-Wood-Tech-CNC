"""Lab v1: testy segmentacji sieci zabezpieczonej (stan to-be).

Trzy grupy testów:

* funkcjonalne — dozwolone kanały (conduity z T05) działają: maszyny piszą telemetrię do lokalnego
  brokera A14 w strefie operacji, stacja CAD wysyła podpisany G-code po HTTPS na obrabiarki przez zaporę OT,
  a A14 wypycha telemetrię i stan mostem do brokera A18 w IDMZ (C07, T31);
* segmentacja — odwrotność celowych słabości v0: z przejętego komputera biurowego (biuro-pc w strefie
  biura Z6) nie ma już drogi do stref OT ani do brokera w chmurze. Sonda TCP rozróżnia wynik: zapora
  gubiąca pakiety daje TIMEOUT, brak trasy NIEOSIAGALNY, a ODRZUCONE znaczyłoby, że pakiet dotarł do hosta;
* IDMZ → OT (KO12) — z IDMZ nie otwiera się żadne połączenie do stref OT.

Adresujemy po IP: biuro i strefy OT są w różnych sieciach Dockera, więc DNS labu ich nie rozwiązuje.

Uruchomienie: make v1-up-atak, potem make test-v1.
"""

import pytest

from pomocnicze.lab import Lab, czekaj_az, polacz_tcp, rekordy

pytestmark = pytest.mark.segmentacja

# Adresy ze strefowania v1 (docs/architektura/strefy-i-conduity.md).
CAD = "10.10.30.41"  # nadawca programów widoczny w logach obrabiarek (fw-ot nie robi NAT)
CNC_1 = "10.10.11.11"
PLC = "10.10.12.21"
BROKER_LOKALNY = "10.10.30.14"
SERWER = "10.10.30.31"
BROKER_IDMZ = "10.10.35.14"
CHMURA = "203.0.113.10"

# Trasy kontenerów testowych w IDMZ przez fw-ot (adres zapory w Z5): sonda-z5 do całego OT, bramka do Z4.
SIEC_OT = "10.10.0.0/16"
SIEC_Z4 = "10.10.30.0/24"
FW_OT_Z5 = "10.10.35.253"

BRAK_DROGI = {"TIMEOUT", "NIEOSIAGALNY"}
LIMIT_NC = 5  # s, `nc -w`: zapora gubiąca pakiety kończy próbę dopiero po tym czasie, odmowa (RST) od razu


def biuro_nie_dochodzi(v1: Lab, host: str, port: int) -> None:
    wynik = polacz_tcp(v1, "biuro-pc", host, port)
    assert wynik in BRAK_DROGI, f"z biura jest droga do {host}:{port}: {wynik}"


def polacz_nc(lab: Lab, usluga: str, host: str, port: int) -> tuple[int, int]:
    """`nc -z -w 5` (busybox) w kontenerze bez python3: (kod nc, czas próby w s). Timeout to kod ≠ 0 po ~5 s."""
    skrypt = 'start=$(date +%s); nc -z -w 5 "$1" "$2" >/dev/null 2>&1; echo "$? $(( $(date +%s) - start ))"'
    wynik = lab.exec(usluga, "sh", "-c", skrypt, "sh", host, str(port), timeout=30)
    pola = wynik.stdout.split()
    if len(pola) != 2:
        pytest.fail(f"sonda nc w {usluga} nie zwróciła wyniku: {wynik.stdout!r} {wynik.stderr!r}")

    return int(pola[0]), int(pola[1])


# --- Funkcjonalne: dozwolone kanały działają ---------------------------------------------------


def test_zapory_maja_polityke_drop(v1: Lab) -> None:
    """Obie zapory mają w forward politykę drop: domyślnie nic nie przechodzi, tylko jawne kanały."""
    for zapora in ("fw-ot", "fw-it"):
        reguly = v1.exec(zapora, "nft", "list", "chain", "inet", "filter", "forward")
        assert reguly.returncode == 0, reguly.stderr
        assert "policy drop" in reguly.stdout, f"{zapora}: forward powinien mieć policy drop"


def test_telemetria_na_lokalnym_brokerze(v1: Lab) -> None:
    """Kanały C02/C04: obrabiarki i PLC publikują do lokalnego brokera A14, nie wprost do chmury."""
    logi = v1.logi("broker-lokalny")
    for klient in ("cnc-1", "cnc-2", "plc-odpylanie"):
        assert f"as {klient}" in logi, f"{klient} nie połączył się z lokalnym brokerem A14"


def test_telemetria_nie_idzie_do_chmury(v1: Lab) -> None:
    """W v1 maszyny nie łączą się już z brokerem w chmurze — robi to dopiero bramka z IDMZ (T12)."""
    logi = v1.logi("chmura-mqtt")
    for klient in ("cnc-1", "cnc-2", "plc-odpylanie"):
        assert f"as {klient}" not in logi, f"{klient} nie powinien łączyć się z chmurą w v1"


def test_cad_wysyla_gcode_na_obrabiarki(v1: Lab) -> None:
    """Kanał C01: stacja CAD wysyła podpisany G-code po HTTPS na obrabiarki przez zaporę OT (jedyne źródło na 8443).

    Liczy się tylko program od stacji CAD (nadawca 10.10.30.41): wpisy od innych nadawców (np. z testów
    podpisu, które wysyłają program z `atakujacy-z1`) nie dowodzą, że kanał C01 działa. Stacja CAD wysyła
    cyklicznie (co OKRES/2 s), a serwer HTTPS obrabiarki startuje chwilę po połączeniu z brokerem, więc
    czekamy na pierwszy wczytany program (do 90 s) zamiast próbkować raz.
    """

    def od_cad(cnc: str) -> list[dict]:
        return [r for r in rekordy(v1, cnc, "program_wczytany") if r.get("nadawca") == CAD]

    czekaj_az(
        lambda: od_cad("cnc-1") or od_cad("cnc-2"),
        limit=90,
        okres=3,
        opis="żadna obrabiarka nie odebrała programu od stacji CAD (10.10.30.41) przez zaporę OT",
    )


def test_a14_wypycha_dane_do_idmz(v1: Lab) -> None:
    """Kanał C07 jako push: lokalny broker A14 sam łączy się z A18 w IDMZ (most `broker-lokalny-most`)."""
    czekaj_az(
        lambda: "as broker-lokalny-most" in v1.logi("broker-idmz"),
        limit=60,
        okres=3,
        opis="A14 nie połączył się z brokerem A18 w IDMZ (brak 'as broker-lokalny-most' w logach broker-idmz)",
    )


# --- Segmentacja: z biura nie ma drogi do OT ani do chmury (odwrotność słabości v0) -------------


def test_segmentacja_api_cnc_niedostepne_z_biura(v1: Lab) -> None:
    """Odwrotność słabości 1/4: interfejs CNC (HTTPS 8443; w v0 HTTP 8080) nie jest osiągalny z biura."""
    for port in (8443, 8080):
        biuro_nie_dochodzi(v1, CNC_1, port)


def test_segmentacja_serwer_projektow_niedostepny_z_biura(v1: Lab) -> None:
    """Odwrotność słabości 1/4: serwer projektów (własność intelektualna) jest poza zasięgiem biura."""
    for port in (443, 80):
        biuro_nie_dochodzi(v1, SERWER, port)


def test_segmentacja_modbus_plc_niedostepny_z_biura(v1: Lab) -> None:
    """Odwrotność słabości 1/5: Modbus PLC odpylania nie jest już osiągalny z biura."""
    biuro_nie_dochodzi(v1, PLC, 502)


def test_segmentacja_lokalny_broker_niedostepny_z_biura(v1: Lab) -> None:
    """Brokery A14 (strefa operacji) i A18 (IDMZ) nie przyjmują połączeń z biura (TLS, port 8883)."""
    for broker in (BROKER_LOKALNY, BROKER_IDMZ):
        biuro_nie_dochodzi(v1, broker, 8883)


def test_segmentacja_broker_w_chmurze_niedostepny_z_biura(v1: Lab) -> None:
    """Kanał do chmury (C09) jest tylko dla bramki z IDMZ — biuro nie publikuje wprost do brokera w chmurze."""
    for port in (8883, 1883):
        biuro_nie_dochodzi(v1, CHMURA, port)


def test_biuro_ma_internet_przez_k8(v1: Lab) -> None:
    """Kontrola pozytywna: kanał C11 (K8) przepuszcza ruch biura do internetu; na 443 nic nie słucha, więc RST."""
    assert polacz_tcp(v1, "biuro-pc", CHMURA, 443) == "ODRZUCONE"


# --- IDMZ → OT: z IDMZ nie otwiera się żadne połączenie (KO12) -------------------------------------


def test_idmz_nie_otwiera_polaczen_do_ot(v1: Lab) -> None:
    """Kontenery w IDMZ z trasą do OT przez fw-ot nie otwierają połączeń do stref OT; własna strefa działa.

    Trasa przez fw-ot kieruje ruch na zaporę (bez niej pakiety poszłyby domyślną trasą na fw-it i wynik nie
    mówiłby nic o regułach fw-ot). Sprawdzamy dwa źródła: kontener testowy `sonda-z5` (wszystkie cele OT) i
    bramkę A15, czyli dawne źródło połączenia C07 (A14:8883; reguły zapory sprawdza też test_lab_v1.py).
    Bramka nie ma python3, więc próbuje `nc -z -w 5`: timeout to kod ≠ 0 po ok. 5 s, a odmowa kończy się
    od razu. Kontrola pozytywna: broker A18 w tej samej strefie.
    """
    trasa = v1.exec("sonda-z5", "ip", "route", "replace", SIEC_OT, "via", FW_OT_Z5)
    assert trasa.returncode == 0, trasa.stderr
    trasa_bramki = v1.exec("bramka", "ip", "route", "replace", SIEC_Z4, "via", FW_OT_Z5)
    assert trasa_bramki.returncode == 0, trasa_bramki.stderr
    try:
        wyniki = {
            f"{host}:{port}": polacz_tcp(v1, "sonda-z5", host, port)
            for host, port in [(BROKER_LOKALNY, 8883), (SERWER, 443), (CNC_1, 8443), (PLC, 502)]
        }
        kontrola = polacz_tcp(v1, "sonda-z5", BROKER_IDMZ, 8883)
        z_bramki = polacz_nc(v1, "bramka", BROKER_LOKALNY, 8883)
        kontrola_bramki = polacz_nc(v1, "bramka", BROKER_IDMZ, 8883)
    finally:
        v1.exec("sonda-z5", "ip", "route", "del", SIEC_OT)
        v1.exec("bramka", "ip", "route", "del", SIEC_Z4)

    assert wyniki == dict.fromkeys(wyniki, "TIMEOUT"), f"z IDMZ otwiera się połączenie do OT: {wyniki}"
    assert kontrola == "POLACZONO", f"sonda-z5 nie łączy się z brokerem A18 w swojej strefie: {kontrola}"
    assert z_bramki[0] != 0 and z_bramki[1] >= LIMIT_NC - 1, f"bramka nie dostała timeoutu do A14:8883: {z_bramki}"
    assert kontrola_bramki[0] == 0, f"bramka nie łączy się z brokerem A18 w swojej strefie: {kontrola_bramki}"
