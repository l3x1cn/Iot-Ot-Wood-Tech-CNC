"""Symulator panelu operatora HMI A10 w strefie nadzoru Z3 (T35).

Panel to jedyna legalna ścieżka sterowania w labie `v1`:
- kanał C05 (conduit K3): Modbus TCP do PLC odpylania A03 (port 502), odczyt stanu co `OKRES` s i zapis cewek
  na polecenie operatora; fw-ot przepuszcza Modbus do PLC tylko z adresu panelu;
- kanał C06 (conduit K4): MQTT po TLS do lokalnego brokera A14 kontem `hmi`, podgląd telemetrii i stanu
  odpylania oraz komendy START/STOP dla obrabiarek (przepływ N01). Tylko konto `hmi` ma w ACL zapis
  w tematach komend.

Tryby:
- `python -m wtsim.hmi`: panel w tle. Subskrybuje telemetrię i stan odpylania, co `OKRES` s czyta PLC
  i loguje podgląd, gdy zmieni się stan cewek albo PLC przestanie odpowiadać;
- `python -m wtsim.hmi komenda <cnc> <START|STOP>`: operator wydaje komendę (QoS 1, czeka na PUBACK);
- `python -m wtsim.hmi cewka <0|1> <0|1>`: operator zapisuje cewkę PLC (0 wentylator, 1 przepustnica).
Tryby jednorazowe uruchamia `docker compose exec hmi python -m wtsim.hmi …` (testy e2e i pokaz).
"""

import os
import re
import sys
import threading
import time

from pymodbus.client import ModbusTcpClient

from wtsim import zdrowie
from wtsim.wspolne import klient_mqtt, log

HMI_ID = os.environ.get("HMI_ID", "hmi")
PREFIKS = os.environ.get("MQTT_PREFIKS", "wood-tech/hala1")
PLC_HOST = os.environ.get("PLC_HOST", "plc-odpylanie")
PLC_PORT = int(os.environ.get("PLC_PORT", "502"))
OKRES = float(os.environ.get("OKRES", "5"))
LIMIT = 3.0  # s, limit połączenia i odpowiedzi Modbus
LIMIT_PUBACK = 10.0  # s, ile tryb `komenda` czeka na potwierdzenie brokera

KOMENDY = ("START", "STOP")
CEWKI = {0: "wentylator", 1: "przepustnica"}
MASZYNA = re.compile(r"cnc-\d+")

UZYCIE = (
    "użycie: python -m wtsim.hmi                        panel (podgląd)\n"
    "        python -m wtsim.hmi komenda <cnc-N> <START|STOP>\n"
    "        python -m wtsim.hmi cewka <0|1> <0|1>         0 wentylator, 1 przepustnica"
)


class BladPolecenia(ValueError):
    """Niepoprawne polecenie operatora (kod wyjścia 2, bez łączenia z czymkolwiek)."""


def temat_komendy(cnc: str) -> str:
    return f"{PREFIKS}/{cnc}/komenda"


def sprawdz_komende(cnc: str, komenda: str) -> tuple[str, str]:
    """(maszyna, KOMENDA) po kontroli; panel wysyła tylko START i STOP do obrabiarek `cnc-N`."""
    if not MASZYNA.fullmatch(cnc):
        raise BladPolecenia(f"nieznana maszyna: {cnc!r} (oczekiwano cnc-N)")
    komenda = komenda.strip().upper()
    if komenda not in KOMENDY:
        raise BladPolecenia(f"nieznana komenda: {komenda!r} (START albo STOP)")

    return cnc, komenda


def sprawdz_cewke(numer: str, wartosc: str) -> tuple[int, bool]:
    """(adres cewki, stan) po kontroli; panel zapisuje tylko cewki 0 (wentylator) i 1 (przepustnica)."""
    if numer not in {"0", "1"} or wartosc not in {"0", "1"}:
        raise BladPolecenia(f"cewka {numer!r} = {wartosc!r}: dozwolone cewki 0 i 1, wartości 0 i 1")

    return int(numer), wartosc == "1"


def podglad_plc(klient: ModbusTcpClient) -> dict | None:
    """Stan odpylania odczytany z PLC (cewki 0–1, rejestry 0–2) albo `None`, gdy PLC nie odpowiada."""
    cewki = klient.read_coils(0, count=2)
    rejestry = klient.read_holding_registers(0, count=3)
    if cewki.isError() or rejestry.isError():
        return None
    obroty, podcisnienie, pyl = rejestry.registers

    return {
        "wentylator": bool(cewki.bits[0]),
        "przepustnica": bool(cewki.bits[1]),
        "obroty_rpm": obroty,
        "podcisnienie_Pa": podcisnienie,
        "pyl_mg_m3": pyl / 10,
    }


def wyslij_komende(cnc: str, komenda: str) -> int:
    """Komenda operatora przez A14 (C06): QoS 1, kod 0 po PUBACK brokera."""
    temat = temat_komendy(cnc)
    klient = klient_mqtt(f"{HMI_ID}-operator-{os.getpid()}")
    try:
        # connect() otwiera tylko gniazdo; publikacja przed CONNACK kończy się w paho kodem NO_CONN.
        koniec = time.monotonic() + LIMIT_PUBACK
        while not klient.is_connected() and time.monotonic() < koniec:
            time.sleep(0.05)
        if not klient.is_connected():
            log(HMI_ID, "komenda_bez_polaczenia", cnc=cnc, komenda=komenda, temat=temat)
            return 1
        info = klient.publish(temat, komenda, qos=1)
        info.wait_for_publish(timeout=LIMIT_PUBACK)
        if not info.is_published():
            log(HMI_ID, "komenda_bez_potwierdzenia", cnc=cnc, komenda=komenda, temat=temat)
            return 1
    finally:
        klient.disconnect()
        klient.loop_stop()
    log(HMI_ID, "komenda_wyslana", cnc=cnc, komenda=komenda, temat=temat)

    return 0


def zapisz_cewke(numer: int, stan: bool) -> int:
    """Zapis cewki PLC po Modbus (C05). Kod 2 i `BRAK_POLACZENIA`, gdy do PLC nie ma drogi."""
    klient = ModbusTcpClient(PLC_HOST, port=PLC_PORT, timeout=LIMIT)
    if not klient.connect():
        log(HMI_ID, "modbus_brak_polaczenia", plc=f"{PLC_HOST}:{PLC_PORT}")
        print("BRAK_POLACZENIA", flush=True)
        return 2
    try:
        odpowiedz = klient.write_coil(numer, stan)
    finally:
        klient.close()
    if odpowiedz.isError():
        log(HMI_ID, "cewka_blad", cewka=numer, nazwa=CEWKI[numer], stan=stan, odpowiedz=str(odpowiedz))
        return 1
    log(HMI_ID, "cewka_zapisana", cewka=numer, nazwa=CEWKI[numer], stan=stan)

    return 0


def panel() -> None:
    """Panel w tle: podgląd MQTT (telemetria, stan odpylania) i cykliczny odczyt PLC po Modbus."""
    ostatnie: dict[str, str] = {}
    blokada = threading.Lock()

    def na_wiadomosc(_klient, _userdata, wiadomosc) -> None:
        with blokada:
            pierwsza = wiadomosc.topic not in ostatnie
            ostatnie[wiadomosc.topic] = wiadomosc.payload.decode(errors="replace")
        if pierwsza:
            log(HMI_ID, "podglad_mqtt", temat=wiadomosc.topic)

    klient = klient_mqtt(
        HMI_ID,
        on_message=na_wiadomosc,
        subskrypcje=(f"{PREFIKS}/+/telemetria", f"{PREFIKS}/odpylanie/stan"),
    )
    log(HMI_ID, "start", plc=f"{PLC_HOST}:{PLC_PORT}", okres_s=OKRES)
    plc = ModbusTcpClient(PLC_HOST, port=PLC_PORT, timeout=LIMIT)
    poprzedni: tuple[bool, bool] | None = None
    dostepny = True
    while True:
        stan = podglad_plc(plc) if plc.connect() else None
        if stan is None:
            plc.close()
            if dostepny:
                log(HMI_ID, "modbus_brak_polaczenia", plc=f"{PLC_HOST}:{PLC_PORT}")
            dostepny = False
        else:
            cewki = (stan["wentylator"], stan["przepustnica"])
            if cewki != poprzedni or not dostepny:
                log(HMI_ID, "podglad_odpylania", **stan)
                poprzedni = cewki
            dostepny = True
        zdrowie.zglos(klient.is_connected())
        time.sleep(OKRES)


def main(argv: list[str]) -> int:
    try:
        if not argv:
            panel()
            return 0
        if argv[0] == "komenda" and len(argv) == 3:
            return wyslij_komende(*sprawdz_komende(argv[1], argv[2]))
        if argv[0] == "cewka" and len(argv) == 3:
            return zapisz_cewke(*sprawdz_cewke(argv[1], argv[2]))
        raise BladPolecenia(f"nieznane polecenie: {' '.join(argv)}")
    except BladPolecenia as blad:
        print(f"{blad}\n{UZYCIE}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
