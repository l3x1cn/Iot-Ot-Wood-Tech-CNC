"""Stacja CAD/CAM: cyklicznie pobiera projekty z serwera plików i wysyła G-code na obrabiarki.

W v0 oba przepływy (serwer → stacja, stacja → CNC) idą jawnym HTTP bez uwierzytelnienia
i bez kontroli integralności. Stacja loguje SHA-256 wysłanego pliku, a CNC loguje SHA-256 odebranego,
więc porównanie logów pokazuje, czy plik zmienił się po drodze.

W v1 (T30) oba przepływy idą po HTTPS z certyfikatami z CA labu (TLS_CA), a stacja pobiera z serwera
podpis wydania programu (PODPISY_URL) i wysyła go w nagłówku X-Podpis; obrabiarka bez poprawnego podpisu
odrzuca program (HTTP 403, błąd wysyłki w logu stacji).
"""

import hashlib
import itertools
import os
import ssl
import time
import urllib.request

from wtsim.wspolne import log

STACJA = "cad-stacja"
SERWER = os.environ.get("SERWER_URL", "http://serwer/projekty")
PODPISY_URL = os.environ.get("PODPISY_URL")
CNC_SCHEMAT = os.environ.get("CNC_SCHEMAT", "http")
CNC_PORT = os.environ.get("CNC_PORT", "8080")
TLS_CA = os.environ.get("TLS_CA")
ZADANIA = [z.split("=") for z in os.environ.get("ZADANIA", "cnc-1=blat-stolu.nc,cnc-2=front-szafki.nc").split(",")]
OKRES = float(os.environ.get("OKRES", "60"))

# Kontekst z CA labu; ścisła weryfikacja łańcucha i nazwy (Python 3.13: VERIFY_X509_STRICT).
KONTEKST_TLS = ssl.create_default_context(cafile=TLS_CA) if TLS_CA else None


def pobierz(adres: str) -> bytes:
    with urllib.request.urlopen(adres, timeout=5, context=KONTEKST_TLS) as odp:
        return odp.read()


def wyslij(cnc: str, plik: str) -> None:
    """Pobiera program z serwera (z podpisem, gdy ustawiono PODPISY_URL) i wysyła go na obrabiarkę."""
    try:
        gcode = pobierz(f"{SERWER}/{plik}")
        skrot = hashlib.sha256(gcode).hexdigest()
        naglowki = {"X-Program": plik}
        if PODPISY_URL:
            naglowki["X-Podpis"] = pobierz(f"{PODPISY_URL}/{plik}.sig").decode().strip()
        zadanie = urllib.request.Request(
            f"{CNC_SCHEMAT}://{cnc}:{CNC_PORT}/program", data=gcode, method="POST", headers=naglowki
        )
        with urllib.request.urlopen(zadanie, timeout=5, context=KONTEKST_TLS) as odp:
            odpowiedz = odp.read().decode()
        podpis = {"podpis": True} if "X-Podpis" in naglowki else {}
        log(STACJA, "program_wyslany", cnc=cnc, nazwa=plik, sha256=skrot, odpowiedz=odpowiedz, **podpis)
    except (OSError, ValueError) as blad:  # ValueError: np. uszkodzony plik .sig (nie UTF-8)
        log(STACJA, "blad_wysylki", cnc=cnc, nazwa=plik, blad=str(blad))


def main() -> None:
    log(STACJA, "start", serwer=SERWER, zadania=ZADANIA, okres_s=OKRES)
    for cnc, plik in itertools.cycle(ZADANIA):
        wyslij(cnc, plik)
        time.sleep(OKRES / len(ZADANIA))


if __name__ == "__main__":
    main()
