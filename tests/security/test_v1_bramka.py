"""Lab v1: testy bramki Node-RED A15 do chmury (T12).

Bramka w IDMZ (Z5) czyta lokalny broker A14 (C07), wybiera i upraszcza pola telemetrii i publikuje
wynik do brokera w chmurze A09 (C09 przez fw-it). Do chmury trafiają tylko wybrane pola i pod nowym
tematem wood-tech/chmura/...; surowe tematy OT (wood-tech/hala1/...) nie wychodzą do chmury, a bramka
nie subskrybuje chmury (F07), więc nie ma drogi powrotnej z chmury do OT.

Sondy odpalamy w kontenerze brokera chmury A09 (strefa internet Z8): subskrybent symuluje klienta
chmury (konto chmura-monitor, tylko odczyt wood-tech/chmura/#). Pełna ścieżka cnc-1→A14→bramka→A09
przechodzi przez obie zapory, więc test wymaga routingu między strefami — przechodzi w CI (job e2e-v1),
nie w sandboksie DinD. Maszyny publikują telemetrię na żywo (symulator), więc sonda łapie bieżącą
wiadomość w oknie -W.

Uruchomienie: make v1-up-atak, potem make test-bramka.
"""

import json

import pytest

pytestmark = pytest.mark.bramka

CHMURA = "203.0.113.10"  # broker A09 w strefie internet; cert ma SAN na ten adres
CA = "/mosquitto/certs/ca.crt"  # CA labu zamontowane w kontenerze chmury
# Pola, które bramka MA przepuszczać do chmury, i wewnętrzne pola OT, które MA odcinać.
POLA_JAWNE = {"cnc", "program", "pracuje", "prad_A", "temperatura_C"}
POLA_UKRYTE = {"sha256", "linia", "wrzeciono", "obroty_rpm", "posuw_mm_min", "z_mm"}


def _sub(lab, user, pw, temat, wait="30"):
    """mosquitto_sub w kontenerze chmury A09 (klient z internetu): zwraca złapane linie 'temat payload'."""
    return lab.exec(
        "chmura-mqtt",
        "mosquitto_sub",
        "-h",
        CHMURA,
        "-p",
        "8883",
        "--cafile",
        CA,
        "-u",
        user,
        "-P",
        pw,
        "-t",
        temat,
        "-C",
        "1",
        "-W",
        wait,
        "-v",
        timeout=int(wait) + 10,
    ).stdout


def test_dane_docieraja_do_chmury(v1, konto_mqtt):
    """C09: telemetria maszyn (żywy sim) dociera przez bramkę do chmury pod tematem wood-tech/chmura/..."""
    user, pw = konto_mqtt("chmura-monitor")
    out = _sub(v1, user, pw, "wood-tech/chmura/hala1/+/telemetria")
    assert "wood-tech/chmura/hala1/" in out, f"nic nie dotarło przez bramkę do chmury: {out!r}"


def test_bramka_wybiera_pola(v1, konto_mqtt):
    """Bramka przepuszcza tylko wybrane pola; wewnętrzne pola OT (sha256, geometria) nie wychodzą do chmury."""
    user, pw = konto_mqtt("chmura-monitor")
    out = _sub(v1, user, pw, "wood-tech/chmura/hala1/+/telemetria")
    _, _, payload = out.strip().partition(" ")
    dane = json.loads(payload)
    assert set(dane) >= POLA_JAWNE, f"brak wybranych pól telemetrii w chmurze: {dane}"
    przeciek = POLA_UKRYTE & set(dane)
    assert not przeciek, f"wewnętrzne pola OT wyciekły do chmury: {przeciek}"
    assert dane.get("zrodlo") == "bramka-a15", f"brak znacznika źródła bramki: {dane}"


def test_surowe_tematy_nie_wychodza_do_chmury(v1, konto_mqtt):
    """Surowe tematy OT (wood-tech/hala1/...) nie docierają do klienta chmury — tylko wynik bramki."""
    user, pw = konto_mqtt("chmura-monitor")
    out = _sub(v1, user, pw, "wood-tech/hala1/#", wait="8")
    assert out.strip() == "", f"surowy temat OT pojawił się w chmurze: {out!r}"
