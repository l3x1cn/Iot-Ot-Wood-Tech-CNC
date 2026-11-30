"""Sonda TCP: `tcp.py <host> <port> [czas]`; skrypt idzie na stdin kontenera (python3 - <host> <port> <czas>).

Wypisuje jeden wiersz z wynikiem, żeby test rozróżniał przyczyny, a nie tylko „nie połączyło":
POLACZONO, ODRZUCONE (RST), NIEOSIAGALNY (brak trasy), TIMEOUT (pakiety gubi zapora) albo BLAD <errno>.
"""

import errno
import socket
import sys

NIEOSIAGALNE = {errno.EHOSTUNREACH, errno.ENETUNREACH}


def sprawdz(host: str, port: int, czas: float) -> str:
    try:
        with socket.create_connection((host, port), timeout=czas):
            return "POLACZONO"
    except ConnectionRefusedError:
        return "ODRZUCONE"
    except TimeoutError:
        return "TIMEOUT"
    except OSError as blad:
        if blad.errno in NIEOSIAGALNE:
            return "NIEOSIAGALNY"
        return f"BLAD {blad.errno}"


if __name__ == "__main__":
    czas_polaczenia = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
    print(sprawdz(sys.argv[1], int(sys.argv[2]), czas_polaczenia))
