"""Sonda Modbus TCP do PLC odpylania: `modbus.py <host> czytaj_rejestry | czytaj_cewke <n> | zapisz_cewke <n> <0|1>`.

Skrypt idzie na stdin kontenera z pymodbus (python3 - <host> …). Port 502, limit 3 s. Wypisuje jeden wynik:
JSON z trzema rejestrami (`czytaj_rejestry`), `True`/`False` (`czytaj_cewke`) albo `OK` (`zapisz_cewke`).
Bez połączenia wypisuje `BRAK_POLACZENIA` i kończy się kodem 2, więc test odróżnia brak drogi do PLC od
błędu odpowiedzi (kod 1).
"""

import json
import sys

from pymodbus.client import ModbusTcpClient

PORT = 502
LIMIT = 3


def wykonaj(klient: ModbusTcpClient, argv: list[str]) -> str | None:
    """Wynik polecenia albo `None` przy błędzie odpowiedzi PLC albo nieznanym poleceniu."""
    polecenie = argv[0]
    if polecenie == "czytaj_rejestry":
        odpowiedz = klient.read_holding_registers(0, count=3)
        if odpowiedz.isError():
            return None
        return json.dumps(odpowiedz.registers)
    if polecenie == "czytaj_cewke":
        numer = int(argv[1])
        odpowiedz = klient.read_coils(0, count=numer + 1)
        if odpowiedz.isError():
            return None
        return str(odpowiedz.bits[numer])
    if polecenie == "zapisz_cewke":
        odpowiedz = klient.write_coil(int(argv[1]), argv[2] == "1")
        if odpowiedz.isError():
            return None
        return "OK"

    return None


def main(argv: list[str]) -> int:
    klient = ModbusTcpClient(argv[0], port=PORT, timeout=LIMIT)
    if not klient.connect():
        print("BRAK_POLACZENIA")
        return 2

    try:
        wynik = wykonaj(klient, argv[1:])
    finally:
        klient.close()
    if wynik is None:
        print(f"BLAD polecenie={argv[1:]}", file=sys.stderr)
        return 1

    print(wynik)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
