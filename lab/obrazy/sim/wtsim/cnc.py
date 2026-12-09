"""Symulator obrabiarki CNC.

- przyjmuje program G-code przez HTTP (POST /program); w v0 bez uwierzytelnienia i bez szyfrowania, w v1
  po HTTPS i tylko z podpisem wydania (nagłówek X-Podpis, Ed25519 nad nazwą i treścią);
- wykonuje program: każdy ruch G0/G1 trwa CZAS_RUCHU sekund;
- co sekundę publikuje telemetrię wrzeciona po MQTT (prąd, obroty, posuw, głębokość, temperatura);
- słucha komend START/STOP na temacie MQTT `<prefiks>/<id>/komenda`.

Prąd wrzeciona zależy od obrotów, posuwu i głębokości skrawania. Zmieniony (np. podmieniony w locie)
program daje inny przebieg prądu, co później wykorzystuje detekcja anomalii (Etap 5).
"""

import hashlib
import json
import os
import random
import re
import socket
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from wtsim import podpis, zdrowie
from wtsim.wspolne import klient_mqtt, log, log_telemetrii

CNC_ID = os.environ.get("CNC_ID", "cnc-1")
PREFIKS = os.environ.get("MQTT_PREFIKS", "wood-tech/hala1")
HTTP_PORT = int(os.environ.get("HTTP_PORT", "8080"))
CZAS_RUCHU = float(os.environ.get("CZAS_RUCHU", "1.5"))
PRAD_MAX = 30.0  # zabezpieczenie nadprądowe falownika [A]
PRAD_PRZECIAZENIE = 20.0  # próg ostrzeżenia [A]
MAKS_TRESC = 1_048_576  # limit ciała POST /program [B]; mem_limit kontenera to 96 MB

SLOWO = re.compile(r"([GMSFXYZ])(-?\d+(?:\.\d+)?)", re.IGNORECASE)


class Maszyna:
    def __init__(self) -> None:
        self.blokada = threading.Lock()
        self.ruchy: list[dict] = []
        self.nazwa = None
        self.sha256 = None
        self.indeks = 0
        self.pracuje = False
        self.wrzeciono = False
        self.obroty = 0.0
        self.posuw = 0.0
        self.z = 5.0
        self.temperatura = 24.0
        self.prad = 0.3

    def wczytaj(self, tekst: str, nazwa: str | None) -> dict:
        ruchy, stan = [], {"S": 0.0, "F": 0.0, "Z": 5.0, "wrzeciono": False}
        for numer, linia in enumerate(tekst.splitlines(), start=1):
            linia = linia.split(";", 1)[0].split("(", 1)[0].strip()
            if not linia:
                continue
            slowa = {k.upper(): float(v) for k, v in SLOWO.findall(linia)}
            if "S" in slowa:
                stan["S"] = slowa["S"]
            if "F" in slowa:
                stan["F"] = slowa["F"]
            if slowa.get("M") == 3:
                stan["wrzeciono"] = True
            if slowa.get("M") == 5:
                stan["wrzeciono"] = False
            if "G" in slowa and slowa["G"] in (0, 1):
                if "Z" in slowa:
                    stan["Z"] = slowa["Z"]
                ruchy.append({"linia": numer, "G": int(slowa["G"]), **stan})
        skrot = hashlib.sha256(tekst.encode()).hexdigest()
        with self.blokada:
            self.ruchy, self.nazwa, self.sha256 = ruchy, nazwa, skrot
            self.indeks, self.pracuje = 0, bool(ruchy)
        return {"nazwa": nazwa, "sha256": skrot, "ruchy": len(ruchy)}

    def krok(self, dt: float) -> None:
        with self.blokada:
            if self.pracuje and self.ruchy:
                ruch = self.ruchy[min(int(self.indeks), len(self.ruchy) - 1)]
                self.wrzeciono, self.obroty = ruch["wrzeciono"], ruch["S"]
                self.posuw, self.z = ruch["F"], ruch["Z"]
                skrawa = ruch["G"] == 1 and ruch["Z"] < 0 and self.wrzeciono
                self.indeks += dt / CZAS_RUCHU
                if self.indeks >= len(self.ruchy):
                    self.pracuje, self.wrzeciono, self.obroty = False, False, 0.0
                    log(CNC_ID, "program_zakonczony", nazwa=self.nazwa, sha256=self.sha256)
            else:
                skrawa = False
                self.wrzeciono, self.obroty, self.posuw = False, 0.0, 0.0
            # Model prądu: elektronika + bieg jałowy wrzeciona + obciążenie skrawaniem.
            prad = 0.3
            if self.wrzeciono:
                prad += 1.2 + 0.00008 * self.obroty
            if skrawa:
                prad += 0.00022 * self.posuw * abs(self.z)
            prad *= random.gauss(1.0, 0.04)
            self.prad = round(min(max(prad, 0.0), PRAD_MAX), 3)
            # Temperatura wrzeciona: powolne nagrzewanie proporcjonalne do prądu.
            self.temperatura += dt * (0.02 * self.prad - 0.01 * (self.temperatura - 24.0))

    def stan(self) -> dict:
        with self.blokada:
            return {
                "cnc": CNC_ID,
                "pracuje": self.pracuje,
                "program": self.nazwa,
                "sha256": self.sha256,
                "linia": self.ruchy[min(int(self.indeks), len(self.ruchy) - 1)]["linia"] if self.pracuje else None,
                "wrzeciono": self.wrzeciono,
                "obroty_rpm": self.obroty,
                "posuw_mm_min": self.posuw,
                "z_mm": self.z,
                "prad_A": self.prad,
                "temperatura_C": round(self.temperatura, 2),
            }


MASZYNA = Maszyna()


class Http(BaseHTTPRequestHandler):
    # Klucz publiczny wydania: gdy ustawiony, obrabiarka wczytuje tylko program z poprawnym podpisem (v1).
    klucz: Ed25519PublicKey | None = None
    timeout = 10

    def setup(self) -> None:
        if isinstance(self.request, ssl.SSLSocket):
            self.request.settimeout(self.timeout)
            self.request.do_handshake()
        super().setup()

    def _odpowiedz(self, kod: int, dane: dict) -> None:
        tresc = json.dumps(dane, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(tresc)))
        self.end_headers()
        self.wfile.write(tresc)

    def do_GET(self):
        if self.path == "/status":
            self._odpowiedz(200, MASZYNA.stan())
        else:
            self._odpowiedz(404, {"blad": "nie ma"})

    def do_POST(self) -> None:
        if self.path != "/program":
            self._odpowiedz(404, {"blad": "nie ma"})
            return
        surowe = self._tresc()
        if surowe is None:
            return
        nazwa = self.headers.get("X-Program")
        if self.klucz is not None:
            powod = self._powod_odrzucenia(self.klucz, nazwa, surowe)
            if powod:
                log(
                    CNC_ID,
                    "program_odrzucony",
                    nadawca=self.client_address[0],
                    nazwa=nazwa,
                    sha256=hashlib.sha256(surowe).hexdigest(),
                    powod=powod,
                )
                self._odpowiedz(403, {"blad": "podpis", "powod": powod})
                return
        wynik = MASZYNA.wczytaj(surowe.decode(errors="replace"), nazwa)
        weryfikacja = {"podpis": "ok"} if self.klucz is not None else {}
        log(CNC_ID, "program_wczytany", nadawca=self.client_address[0], **wynik, **weryfikacja)
        self._odpowiedz(200, wynik)

    def _tresc(self) -> bytes | None:
        """Ciało żądania albo `None` po odpowiedzi 400/411/413; długość jest sprawdzana przed odczytem."""
        kod, dlugosc = ocen_dlugosc(self.headers.get("Content-Length"))
        if kod is not None:
            self._odpowiedz(kod, {"blad": "content_length"})
            return None

        return self.rfile.read(dlugosc)

    def _powod_odrzucenia(self, klucz: Ed25519PublicKey, nazwa: str | None, surowe: bytes) -> str | None:
        """Powód odrzucenia programu przy wymaganym podpisie albo `None`, gdy podpis jest poprawny."""
        podpis_b64 = self.headers.get("X-Podpis")
        if podpis_b64 is None:
            return "brak_podpisu"
        if nazwa is None or not podpis.sprawdz(klucz, nazwa, surowe, podpis_b64):
            return "zly_podpis"

        return None

    def log_message(self, *_args: object) -> None:  # logi HTTP idą przez log() w do_POST
        pass


class SerwerHttp(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(
        self, request: socket.socket | tuple[bytes, socket.socket], client_address: tuple[str, int]
    ) -> None:
        """Nieudany uścisk TLS albo zerwane połączenie to zdarzenie w logu, a nie ślad stosu."""
        log(CNC_ID, "blad_polaczenia", nadawca=client_address[0], blad=repr(sys.exc_info()[1]))


def ocen_dlugosc(naglowek: str | None) -> tuple[int | None, int]:
    """(kod HTTP błędu albo `None`, długość): 411 bez nagłówka, 400 gdy nie jest liczbą, 413 powyżej limitu."""
    if naglowek is None:
        return 411, 0
    if not (naglowek.isascii() and naglowek.isdigit()):
        return 400, 0
    dlugosc = int(naglowek)
    if dlugosc > MAKS_TRESC:
        return 413, dlugosc

    return None, dlugosc


def sprawdz_konfiguracje(
    wymagaj_podpisu: str | None, klucz_publiczny: str | None, cert: str | None, klucz_tls: str | None
) -> None:
    """Przy `CNC_WYMAGAJ_PODPISU=1` brak (też pusty) klucza publicznego, certyfikatu lub klucza TLS to błąd.

    Połówkowo ustawiona para cert/klucz też jest błędem, bo inaczej obrabiarka po cichu przeszłaby na zwykły HTTP.
    """
    if wymagaj_podpisu != "1":
        return
    brakuje = [
        nazwa
        for nazwa, wartosc in (
            ("GCODE_KLUCZ_PUBLICZNY", klucz_publiczny),
            ("HTTP_TLS_CERT", cert),
            ("HTTP_TLS_KEY", klucz_tls),
        )
        if not wartosc
    ]
    if brakuje:
        raise ValueError(f"CNC_WYMAGAJ_PODPISU=1, a brakuje zmiennych: {', '.join(brakuje)}")


def na_komende(_klient, _userdata, wiadomosc) -> None:
    komenda = wiadomosc.payload.decode(errors="replace").strip().upper()
    log(CNC_ID, "komenda_mqtt", temat=wiadomosc.topic, komenda=komenda)
    with MASZYNA.blokada:
        if komenda == "STOP":
            MASZYNA.pracuje = False
        elif komenda == "START" and MASZYNA.ruchy:
            MASZYNA.indeks, MASZYNA.pracuje = 0, True


def utworz_serwer(port: int, cert: str | None = None, klucz_tls: str | None = None) -> SerwerHttp:
    """Serwer HTTP na `port`; przy podanym certyfikacie i kluczu po TLS (min. 1.2)."""
    serwer = SerwerHttp(("0.0.0.0", port), Http)
    if cert and klucz_tls:
        kontekst = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        kontekst.minimum_version = ssl.TLSVersion.TLSv1_2
        kontekst.load_cert_chain(cert, klucz_tls)
        # Uścisk dłoni robi wątek obsługi (Http.setup), więc klient, który nic nie wysyła, nie blokuje accept.
        serwer.socket = kontekst.wrap_socket(serwer.socket, server_side=True, do_handshake_on_connect=False)

    return serwer


def main() -> None:
    klucz_publiczny = os.environ.get("GCODE_KLUCZ_PUBLICZNY")
    cert, klucz_tls = os.environ.get("HTTP_TLS_CERT"), os.environ.get("HTTP_TLS_KEY")
    try:
        sprawdz_konfiguracje(os.environ.get("CNC_WYMAGAJ_PODPISU"), klucz_publiczny, cert, klucz_tls)
    except ValueError as blad:
        log(CNC_ID, "blad_konfiguracji", blad=str(blad))
        raise SystemExit(1) from blad
    klient = klient_mqtt(CNC_ID, on_message=na_komende, subskrypcje=(f"{PREFIKS}/{CNC_ID}/komenda",))
    if klucz_publiczny:
        Http.klucz = podpis.wczytaj_publiczny(Path(klucz_publiczny))
    serwer = utworz_serwer(HTTP_PORT, cert, klucz_tls)
    threading.Thread(target=serwer.serve_forever, daemon=True).start()
    log(CNC_ID, "start", http_port=HTTP_PORT, tls=bool(cert and klucz_tls), podpis=Http.klucz is not None)
    dt, licznik, przeciazenie = 0.1, 0, False
    while True:
        MASZYNA.krok(dt)
        licznik += 1
        if licznik % 10 == 0:
            stan = MASZYNA.stan()
            klient.publish(f"{PREFIKS}/{CNC_ID}/telemetria", json.dumps(stan), qos=0)
            log_telemetrii(CNC_ID, licznik // 10, stan, pomin=("cnc", "sha256"))
            zdrowie.zglos(klient.is_connected())
            if stan["prad_A"] > PRAD_PRZECIAZENIE and not przeciazenie:
                log(CNC_ID, "przeciazenie_wrzeciona", prad_A=stan["prad_A"], program=stan["program"])
            przeciazenie = stan["prad_A"] > PRAD_PRZECIAZENIE
        time.sleep(dt)


if __name__ == "__main__":
    main()
