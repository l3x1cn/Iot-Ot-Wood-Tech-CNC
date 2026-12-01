"""Lab v1: eksperyment T16 — ten sam atak podmiany G-code co w v0, z przejętego biura (Z6) i z wnętrza Z1.

Odwrotność test_v0_tampering.py. Z biura (Z6) nie ma drogi do stref OT, więc atakujący nie przechwyci
kanału C01 (stacja CAD w Z4 -> obrabiarka w Z1). Z wnętrza Z1 (kontener `atakujacy-z1`, ZG10) atakujący
widzi ruch C01, ale od KO11 kanał idzie po HTTPS (8443), a obrabiarka wczytuje tylko program z poprawnym
podpisem wydania, więc w logach cnc-1 nie pojawia się program z innym SHA-256 niż legalny. Pozycję C
eksperymentu (z wnętrza strefy) sprawdza więc teraz CI; docs/eksperymenty/t16-podmiana-gcode.md.

Uruchomienie: make v1-up-atak, potem make test-tampering-v1.
"""

import time

import pytest

from pomocnicze.lab import (
    Lab,
    czekaj_az,
    legalny_skrot,
    przechwycone_polaczenia,
    rekordy,
    uruchom_podmiane,
    zatrzymaj_podmiane,
)

pytestmark = pytest.mark.tampering

CAD = "10.10.30.41"
CNC_1 = "10.10.11.11"
CNC_2 = "10.10.11.12"
FW_OT_Z1 = "10.10.11.254"


def legalne_od_cad(lab: Lab, legalny: str) -> list[dict]:
    """Wczytania legalnego programu przez cnc-1, wysłane przez stację CAD (fw-ot nie robi NAT).

    Filtr po nadawcy jest potrzebny, bo wcześniejsze testy (test_v1_podpis.py) też wczytują legalny program na
    cnc-1, ale z `atakujacy-z1`, i nie dowodzą, że działa kanał C01.
    """
    return [
        r
        for r in rekordy(lab, "cnc-1", "program_wczytany")
        if r.get("nazwa") == "blat-stolu.nc" and r.get("nadawca") == CAD and r.get("sha256") == legalny
    ]


def obce_skroty(lab: Lab, legalny: str) -> list[str]:
    """SHA-256 programów blat-stolu.nc wczytanych przez cnc-1 od dowolnego nadawcy, innych niż legalny."""
    return [
        r.get("sha256")
        for r in rekordy(lab, "cnc-1", "program_wczytany")
        if r.get("nazwa") == "blat-stolu.nc" and r.get("sha256") != legalny
    ]


def zdarzenia_cad(lab: Lab, cnc: str) -> int:
    """Ile razy stacja CAD zapisała wynik wysyłki do `cnc` (udaną albo nie)."""
    return sum(
        1
        for zdarzenie in ("program_wyslany", "blad_wysylki")
        for r in rekordy(lab, "cad-stacja", zdarzenie)
        if r.get("cnc") == cnc
    )


def dowody_odrzucenia(lab: Lab) -> int:
    """Ile zdarzeń świadczy o odrzuceniu albo zerwaniu wysyłki do cnc-1.

    To `program_odrzucony` i `blad_polaczenia` w logu cnc-1 oraz `blad_wysylki` stacji CAD dla cnc-1.
    """
    return (
        len(rekordy(lab, "cnc-1", "program_odrzucony"))
        + len(rekordy(lab, "cnc-1", "blad_polaczenia"))
        + sum(1 for r in rekordy(lab, "cad-stacja", "blad_wysylki") if r.get("cnc") == CNC_1)
    )


def czekaj_na_legalny_program(lab: Lab, legalny: str) -> None:
    czekaj_az(
        lambda: legalne_od_cad(lab, legalny),
        limit=90,
        okres=3,
        opis="cnc-1 nie odebrała legalnego programu od stacji CAD — brak punktu odniesienia",
    )


def test_podmiana_z_biura_nie_przechodzi(v1: Lab) -> None:
    """Z biura (Z6) atak AiTM na kanał C01 nie przechwytuje ruchu: program cnc-1 zostaje nienaruszony.

    Najpierw czekamy (do 90 s) na pierwszy legalny program od stacji CAD przez zaporę OT — inaczej test byłby
    pusty. Potem z `biuro-pc` uruchamiamy to samo narzędzie podmiany co w v0, celując w CAD i cnc-1 z innych
    stref, i przez ~40 s sprawdzamy, że żaden wczytany program nie ma innego SHA niż legalny. Na końcu okna
    log narzędzia (/tmp/podmiana.log) nie może mieć ani jednego przechwyconego połączenia: sam brak obcego SHA
    nie dowodzi segmentacji, bo po KO11 obrabiarka nie loguje podmienionego programu także wtedy, gdy atak się udał.
    """
    legalny = legalny_skrot()
    czekaj_na_legalny_program(v1, legalny)

    uruchom_podmiane(v1, "biuro-pc", ofiara_a=CAD, ofiara_b=CNC_1, port=8443, czas=45)
    try:
        koniec = time.monotonic() + 42
        while time.monotonic() < koniec:
            obce = obce_skroty(v1, legalny)
            assert not obce, f"z biura udało się podmienić program cnc-1 (obce SHA: {obce})"
            time.sleep(3)

        przechwycone = przechwycone_polaczenia(v1, "biuro-pc")
        assert not przechwycone, f"biuro-pc przechwyciło ruch kanału C01 mimo segmentacji: {przechwycone}"
    finally:
        zatrzymaj_podmiane(v1, "biuro-pc")


def test_podmiana_z_wnetrza_z1_nie_przechodzi(v1: Lab) -> None:
    """Z wnętrza Z1 (ZG10) podmiana C01 nie przechodzi: HTTPS i podpis wydania (KO11), a atak faktycznie trwał.

    Czekamy (do 90 s) na legalny program od stacji CAD w cnc-1. Stacja CAD wysyła na zmianę do cnc-1 i cnc-2 co
    30 s, więc przed atakiem czekamy (do 60 s) na wysyłkę do cnc-2: wysyłka do cnc-1 przypada wtedy ok. 30 s
    później, w oknie ataku. Z `atakujacy-z1` uruchamiamy narzędzie podmiany między interfejs fw-ot w Z1 a cnc-1
    i przez ~57 s żaden wczytany program nie ma innego SHA niż legalny. Dowody, że atak zadziałał, a podpis
    i TLS go zatrzymały (inaczej test przeszedłby też bez przechwycenia): w /tmp/podmiana.log jest co najmniej
    jedno przechwycone połączenie, a w oknie przybywa zdarzeń wysyłki stacji CAD do cnc-1 (`program_wyslany`
    albo `blad_wysylki`) oraz odrzucenia albo zerwania (`program_odrzucony`, `blad_polaczenia` lub `blad_wysylki`).
    """
    legalny = legalny_skrot()
    czekaj_na_legalny_program(v1, legalny)

    do_cnc_2 = zdarzenia_cad(v1, CNC_2)
    czekaj_az(
        lambda: zdarzenia_cad(v1, CNC_2) > do_cnc_2,
        limit=75,
        okres=2,
        opis="stacja CAD nie wysyła programów do cnc-2 — nie da się ustawić okna ataku na wysyłkę do cnc-1",
    )
    przed = zdarzenia_cad(v1, CNC_1)
    bledy_przed = dowody_odrzucenia(v1)

    uruchom_podmiane(v1, "atakujacy-z1", ofiara_a=FW_OT_Z1, ofiara_b=CNC_1, port=8443, czas=60)
    try:
        koniec = time.monotonic() + 57
        while time.monotonic() < koniec:
            obce = obce_skroty(v1, legalny)
            assert not obce, f"z wnętrza Z1 udało się podmienić program cnc-1 (obce SHA: {obce})"
            time.sleep(3)

        przechwycone = przechwycone_polaczenia(v1, "atakujacy-z1")
        assert przechwycone, "narzędzie nie przechwyciło żadnego połączenia — atak nie działał, test nic nie dowodzi"
        assert zdarzenia_cad(v1, CNC_1) > przed, (
            "stacja CAD nie wysłała programu do cnc-1 w trakcie ataku — brak kontroli pozytywnej"
        )
        assert dowody_odrzucenia(v1) > bledy_przed, (
            "w oknie ataku brak odrzucenia ani zerwania wysyłki (program_odrzucony, blad_polaczenia, blad_wysylki)"
        )
    finally:
        zatrzymaj_podmiane(v1, "atakujacy-z1")
