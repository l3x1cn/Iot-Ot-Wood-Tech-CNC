"""Lab v0: eksperyment T16 — kontrolowana podmiana G-code w locie (Tampering, ZG10).

Z przejętego komputera biurowego (`biuro-pc`) w płaskiej sieci zakładu atakujący wchodzi w rolę
Adversary-in-the-Middle (ATT&CK T0830) między stację CAD a obrabiarkę i podmienia posuw w kanale C01
(jawny HTTP 8080, bez uwierzytelnienia i bez kontroli integralności). Obrabiarka wykonuje zmieniony
program, więc w jej logach `program_wczytany` pojawia się inny skrót SHA-256 niż ten, który stacja CAD
zapisała w `program_wyslany` dla tego samego pliku. To potwierdza słabość 4 z lab/README.md i zagrożenie
ZG10 z docs/bezpieczenstwo.md. W v1 ten sam atak z biura nie przechodzi (test_v1_tampering.py).

Uruchomienie: make v0-up-atak, potem make test-tampering.
"""

import pytest

from pomocnicze.lab import Lab, czekaj_az, legalny_skrot, rekordy, uruchom_podmiane, zatrzymaj_podmiane

pytestmark = pytest.mark.tampering

CAD = "10.10.0.41"
CNC_1 = "10.10.0.11"


def test_podmiana_gcode_w_locie_zmienia_program(v0: Lab) -> None:
    """Słabość 4 / ZG10: biuro podmienia posuw w locie, a obrabiarka wykonuje zmieniony program.

    Dowód w logach cnc-1: `program_wczytany` dla blat-stolu.nc z SHA-256 innym niż legalny i z ruchami
    (program się wczytał). Dodatkowo stacja CAD w `program_wyslany` ma legalny SHA, ale potwierdzenie
    obrabiarki (pole `odpowiedz`) niesie SHA podmienionego programu — rozjazd widoczny nawet bez podsłuchu
    sieci (ślad do T17). Atak trwa chwilę, więc czekamy do 90 s na cykl stacji CAD.
    """
    legalny = legalny_skrot()
    uruchom_podmiane(v0, "biuro-pc", ofiara_a=CAD, ofiara_b=CNC_1, port=8080, czas=100)
    try:
        podmienione = czekaj_az(
            lambda: [
                r
                for r in rekordy(v0, "cnc-1", "program_wczytany")
                if r.get("nazwa") == "blat-stolu.nc" and r.get("sha256") != legalny and r.get("ruchy", 0) > 0
            ],
            limit=90,
            okres=3,
            opis="cnc-1 nie wykonała podmienionego programu — podmiana w locie nie zadziałała",
        )
        assert len(podmienione[-1]["sha256"]) == 64

        rozjazdy = [
            w
            for w in rekordy(v0, "cad-stacja", "program_wyslany")
            if w.get("cnc") == "cnc-1" and w.get("sha256") == legalny and legalny not in w.get("odpowiedz", "")
        ]
        assert rozjazdy, "obrabiarka wykonała zmieniony program, ale logi stacji CAD nie pokazują rozjazdu SHA"
    finally:
        zatrzymaj_podmiane(v0, "biuro-pc")
