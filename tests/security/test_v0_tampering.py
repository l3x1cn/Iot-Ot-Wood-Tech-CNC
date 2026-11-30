"""Lab v0: eksperyment T16 — kontrolowana podmiana G-code w locie (Tampering, ZG10).

Z przejętego komputera biurowego (`biuro-pc`) w płaskiej sieci zakładu atakujący wchodzi w rolę
Adversary-in-the-Middle (ATT&CK T0830) między stację CAD a obrabiarkę i podmienia posuw w kanale C01
(jawny HTTP 8080, bez uwierzytelnienia i bez kontroli integralności). Obrabiarka wykonuje zmieniony
program, więc w jej logach `program_wczytany` pojawia się inny skrót SHA-256 niż ten, który stacja CAD
zapisała w `program_wyslany` dla tego samego pliku. To potwierdza słabość 4 z lab/README.md i zagrożenie
ZG10 z docs/bezpieczenstwo.md. W v1 ten sam atak z biura nie przechodzi (test_v1_tampering.py).

Uruchomienie: make v0-up-atak, potem make test-tampering.
"""

import hashlib
import json
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.tampering

KORZEN = Path(__file__).resolve().parents[2]
PROGRAM = KORZEN / "lab/v0/serwer/projekty/blat-stolu.nc"
CAD = "10.10.0.41"
CNC_1 = "10.10.0.11"


def legalny_skrot() -> str:
    return hashlib.sha256(PROGRAM.read_bytes()).hexdigest()


def rekordy_json(tekst: str, zdarzenie: str) -> list[dict]:
    """Rekordy JSON z logów (po jednym na linię) o danym zdarzeniu."""
    wynik = []
    for linia in tekst.splitlines():
        if f'"{zdarzenie}"' in linia:
            try:
                wynik.append(json.loads(linia.strip()))
            except json.JSONDecodeError:
                pass
    return wynik


def uruchom_podmiane(lab, usluga: str, ofiara_a: str, ofiara_b: str, szukaj: str, wstaw: str, czas: int) -> None:
    """Startuje narzędzie AiTM w tle w kontenerze atakującego (само kończy się po `czas` s)."""
    lab.exec(
        usluga,
        "sh",
        "-c",
        f"nohup python3 /usr/local/bin/podmien_gcode.py --ofiara-a {ofiara_a} --ofiara-b {ofiara_b} "
        f"--szukaj {szukaj} --wstaw {wstaw} --czas {czas} >/tmp/podmiana.log 2>&1 & sleep 3",
    )


def zatrzymaj_podmiane(lab, usluga: str) -> None:
    lab.exec(
        usluga, "sh", "-c", "pkill -f podmien_gcode 2>/dev/null; nft delete table ip mitm_podmiana 2>/dev/null; true"
    )


def test_podmiana_gcode_w_locie_zmienia_program(v0):
    """Słabość 4 / ZG10: biuro podmienia posuw w locie, a obrabiarka wykonuje zmieniony program.

    Dowód w logach cnc-1: `program_wczytany` dla blat-stolu.nc z SHA-256 innym niż legalny i z ruchami
    (program się wczytał). Dodatkowo stacja CAD w `program_wyslany` ma legalny SHA, ale potwierdzenie
    obrabiarki (pole `odpowiedz`) niesie SHA podmienionego programu — rozjazd widoczny nawet bez podsłuchu
    sieci (ślad do T17). Atak trwa chwilę, więc czekamy do 90 s na cykl stacji CAD.
    """
    legalny = legalny_skrot()
    uruchom_podmiane(v0, "biuro-pc", CAD, CNC_1, "F3000", "F9000", czas=100)
    try:
        koniec = time.monotonic() + 90
        while time.monotonic() < koniec:
            podmienione = [
                r
                for r in rekordy_json(v0.logi("cnc-1"), "program_wczytany")
                if r.get("nazwa") == "blat-stolu.nc" and r.get("sha256") != legalny and r.get("ruchy", 0) > 0
            ]
            if podmienione:
                skrot_wykonany = podmienione[-1]["sha256"]
                assert len(skrot_wykonany) == 64
                rozjazdy = [
                    w
                    for w in rekordy_json(v0.logi("cad-stacja"), "program_wyslany")
                    if w.get("cnc") == "cnc-1" and w.get("sha256") == legalny and legalny not in w.get("odpowiedz", "")
                ]
                assert rozjazdy, "obrabiarka wykonała zmieniony program, ale logi stacji CAD nie pokazują rozjazdu SHA"
                return
            time.sleep(3)
        pytest.fail("cnc-1 nie wykonała podmienionego programu — podmiana w locie nie zadziałała")
    finally:
        zatrzymaj_podmiane(v0, "biuro-pc")
