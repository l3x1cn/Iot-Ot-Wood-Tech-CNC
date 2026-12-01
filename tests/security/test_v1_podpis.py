"""Lab v1: podpis wydania G-code i HTTPS na obrabiarkach (KO11, T30).

Obrabiarka w v1 wczytuje tylko program z poprawnym podpisem wydania (nagłówek X-Podpis, Ed25519 nad nazwą i
treścią programu) i słucha wyłącznie po HTTPS (8443). Atakujący w tej samej strefie Z1 (`atakujacy-z1`,
10.10.11.66) dociera do `cnc-1` bez zapory, więc kontrolę integralności sprawdzamy bezpośrednio na obrabiarce:
program bez podpisu i program zmieniony po podpisaniu dostają HTTP 403 oraz wpis `program_odrzucony` w logu;
legalny, podpisany program jest wczytywany (kontrola pozytywna, a zarazem pokazanie ryzyka szczątkowego:
podpis nie wiąże programu z maszyną ani czasem, więc legalny program można powtórzyć).

Podpisy powstają przez make v1-podpisy (lab/v1/secrets/podpis, poza repo), a fixture podpis_programu czyta
podpis legalnego blat-stolu.nc.

Uruchomienie: make v1-up-atak, potem make test-v1.
"""

import pytest

from pomocnicze.lab import PROGRAM, Lab, czekaj_az, legalny_skrot, rekordy

pytestmark = pytest.mark.podpis

ATAKUJACY = "10.10.11.66"
CNC_1 = "10.10.11.11"
PROGRAM_URL = f"https://{CNC_1}:8443/program"


def wyslij_program(lab: Lab, tresc: bytes, podpis: str | None = None) -> tuple[int, str]:
    """POST programu blat-stolu.nc na cnc-1 z `atakujacy-z1`: (kod wyjścia curl, kod HTTP). Treść idzie przez stdin."""
    polecenie = ["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}", "-m", "10", "-X", "POST"]
    polecenie += ["-H", "X-Program: blat-stolu.nc"]
    if podpis is not None:
        polecenie += ["-H", f"X-Podpis: {podpis}"]
    polecenie += ["--data-binary", "@-", PROGRAM_URL]
    wynik = lab.exec("atakujacy-z1", *polecenie, wejscie=tresc.decode(), timeout=30)

    return wynik.returncode, wynik.stdout.strip()


def odrzucenia_od_atakujacego(lab: Lab, powod: str) -> list[dict]:
    return [
        r
        for r in rekordy(lab, "cnc-1", "program_odrzucony")
        if r.get("nadawca") == ATAKUJACY and r.get("powod") == powod
    ]


def test_cnc_odrzuca_program_bez_podpisu(v1: Lab) -> None:
    """Program bez nagłówka X-Podpis: HTTP 403 i `program_odrzucony` (powód `brak_podpisu`) z adresem nadawcy."""
    przed = len(odrzucenia_od_atakujacego(v1, "brak_podpisu"))

    kod_curl, kod_http = wyslij_program(v1, PROGRAM.read_bytes())

    assert (kod_curl, kod_http) == (0, "403"), f"obrabiarka nie odrzuciła programu bez podpisu: {kod_curl} {kod_http}"
    czekaj_az(
        lambda: len(odrzucenia_od_atakujacego(v1, "brak_podpisu")) > przed,
        limit=10,
        opis="brak wpisu program_odrzucony (nadawca 10.10.11.66, powód brak_podpisu) w logach cnc-1",
    )


def test_cnc_odrzuca_zmieniony_program(v1: Lab, podpis_programu: str) -> None:
    """Legalny podpis nie pasuje do programu ze zmienionym posuwem: HTTP 403 i powód `zly_podpis`."""
    legalny = PROGRAM.read_bytes()
    zmieniony = legalny.replace(b"F3000", b"F9000")
    assert zmieniony != legalny, "program testowy nie zawiera F3000: test nie zmieniłby treści"
    przed = len(odrzucenia_od_atakujacego(v1, "zly_podpis"))

    kod_curl, kod_http = wyslij_program(v1, zmieniony, podpis_programu)

    assert (kod_curl, kod_http) == (0, "403"), f"obrabiarka przyjęła zmieniony program: {kod_curl} {kod_http}"
    czekaj_az(
        lambda: len(odrzucenia_od_atakujacego(v1, "zly_podpis")) > przed,
        limit=10,
        opis="brak wpisu program_odrzucony (nadawca 10.10.11.66, powód zly_podpis) w logach cnc-1",
    )


def test_cnc_przyjmuje_program_z_poprawnym_podpisem(v1: Lab, podpis_programu: str) -> None:
    """Kontrola pozytywna: legalny program z podpisem wydania jest wczytywany (też z wnętrza Z1: ryzyko powtórzenia)."""
    legalny = legalny_skrot()

    def wczytane() -> list[dict]:
        return [
            r
            for r in rekordy(v1, "cnc-1", "program_wczytany")
            if r.get("nadawca") == ATAKUJACY and r.get("sha256") == legalny
        ]

    przed = len(wczytane())

    kod_curl, kod_http = wyslij_program(v1, PROGRAM.read_bytes(), podpis_programu)

    assert (kod_curl, kod_http) == (0, "200"), f"obrabiarka odrzuciła legalny podpisany program: {kod_curl} {kod_http}"
    czekaj_az(
        lambda: len(wczytane()) > przed,
        limit=10,
        opis="brak wpisu program_wczytany (nadawca 10.10.11.66, legalny SHA-256) w logach cnc-1",
    )


def test_cnc_wymaga_tls(v1: Lab) -> None:
    """Port 8443 obrabiarki to tylko HTTPS: jawny HTTP nie dostaje odpowiedzi, a HTTPS działa (kontrola)."""
    https = v1.exec(
        "atakujacy-z1",
        "curl",
        "-sk",
        "-o",
        "/dev/null",
        "-w",
        "%{http_code}",
        "-m",
        "5",
        f"https://{CNC_1}:8443/status",
    )
    assert https.stdout.strip() == "200", f"HTTPS na 8443 nie działa (kontrola pozytywna): {https.stdout!r}"

    http = v1.exec(
        "atakujacy-z1", "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-m", "5", f"http://{CNC_1}:8443/status"
    )
    assert http.stdout.strip() == "000", f"jawny HTTP na 8443 dostał odpowiedź: {http.stdout!r}"
    assert http.returncode != 0, "curl po jawnym HTTP na 8443 zakończył się sukcesem"


@pytest.mark.parametrize("cnc", ["cnc-1", "cnc-2"], ids=str)
def test_cnc_startuje_z_wymuszonym_podpisem_i_tls(v1: Lab, cnc: str) -> None:
    """Zdarzenie `start` obrabiarki ma `podpis: true` i `tls: true`: konfiguracja v1 nie przeszła cicho na v0."""
    starty = rekordy(v1, cnc, "start")

    assert starty, f"brak zdarzenia start w logach {cnc}"
    assert all(s.get("podpis") is True and s.get("tls") is True for s in starty), starty
