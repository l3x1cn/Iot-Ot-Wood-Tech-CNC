"""Lab v1: testy bramki Node-RED A15 do chmury (T12, T31).

Bramka w IDMZ (Z5) czyta broker A18 w IDMZ, do którego A14 wypycha dane mostem (C07 jako push, T31), wybiera
i upraszcza pola telemetrii i publikuje wynik do brokera w chmurze A09 (C09 przez fw-it). Do chmury trafiają
tylko wybrane pola i pod nowym tematem wood-tech/chmura/...; surowe tematy OT (wood-tech/hala1/...) nie
wychodzą do chmury, a bramka nie subskrybuje chmury (F07), więc nie ma drogi powrotnej z chmury do OT.
Węzeł Node-RED działa jako zwykły użytkownik (UID 1000); root w obrazie służy tylko skryptowi startowemu.

Sondy odpalamy w kontenerze brokera chmury A09 (strefa internet Z8): subskrybent symuluje klienta
chmury (konto chmura-monitor, tylko odczyt wood-tech/chmura/#). Pełna ścieżka cnc-1→A14→A18→bramka→A09
przechodzi przez obie zapory, więc test wymaga routingu między strefami — przechodzi w CI (job e2e-v1),
nie w sandboksie DinD. Maszyny publikują telemetrię na żywo (symulator), więc sonda łapie bieżącą
wiadomość w oknie -W.

Uruchomienie: make v1-up-atak, potem make test-v1.
"""

import json
import subprocess
from collections.abc import Callable

import pytest

from pomocnicze.lab import Lab

pytestmark = pytest.mark.bramka

CHMURA = "203.0.113.10"  # broker A09 w strefie internet; cert ma SAN na ten adres
CA = "/mosquitto/certs/ca.crt"  # CA labu zamontowane w kontenerze chmury
UID_BRAMKI = "1000"  # użytkownik node-red w obrazie Node-RED
OKNO_MINELO = 27  # kod wyjścia mosquitto_sub po upływie okna `-W` bez wiadomości (połączenie działało do końca)
# Pola, które bramka MA przepuszczać do chmury, i wewnętrzne pola OT, które MA odcinać.
POLA_JAWNE = {"cnc", "program", "pracuje", "prad_A", "temperatura_C"}
POLA_UKRYTE = {"sha256", "linia", "wrzeciono", "obroty_rpm", "posuw_mm_min", "z_mm"}


def _sub(lab: Lab, user: str, pw: str, temat: str, wait: str = "30") -> subprocess.CompletedProcess[str]:
    """mosquitto_sub w kontenerze chmury A09 (klient z internetu): wynik z liniami 'temat payload' w stdout."""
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
    )


def test_dane_docieraja_do_chmury(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """C09: telemetria maszyn (żywy sim) dociera przez A18 i bramkę do chmury pod tematem wood-tech/chmura/..."""
    user, pw = konto_mqtt("chmura-monitor")
    wynik = _sub(v1, user, pw, "wood-tech/chmura/hala1/+/telemetria")
    assert wynik.returncode == 0, f"subskrypcja w chmurze nie odebrała wiadomości: {wynik.stderr.strip()}"
    assert "wood-tech/chmura/hala1/" in wynik.stdout, f"nic nie dotarło przez bramkę do chmury: {wynik.stdout!r}"


def test_bramka_wybiera_pola(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """Bramka przepuszcza tylko wybrane pola; wewnętrzne pola OT (sha256, geometria) nie wychodzą do chmury."""
    user, pw = konto_mqtt("chmura-monitor")
    wynik = _sub(v1, user, pw, "wood-tech/chmura/hala1/+/telemetria")
    assert wynik.returncode == 0, f"subskrypcja w chmurze nie odebrała wiadomości: {wynik.stderr.strip()}"
    _, _, payload = wynik.stdout.strip().partition(" ")
    dane = json.loads(payload)
    assert set(dane) >= POLA_JAWNE, f"brak wybranych pól telemetrii w chmurze: {dane}"
    przeciek = POLA_UKRYTE & set(dane)
    assert not przeciek, f"wewnętrzne pola OT wyciekły do chmury: {przeciek}"
    assert dane.get("zrodlo") == "bramka-a15", f"brak znacznika źródła bramki: {dane}"


def test_surowe_tematy_nie_wychodza_do_chmury(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """Surowe tematy OT (wood-tech/hala1/...) nie docierają do klienta chmury — tylko wynik bramki.

    Pusty wynik liczy się tylko wtedy, gdy subskrypcja przetrwała całe okno: mosquitto_sub kończy wtedy kodem
    27 z komunikatem `Timed out`, a kod 255 bez CONNACK (brak połączenia, odmowa konta) to błąd testu.
    """
    user, pw = konto_mqtt("chmura-monitor")
    wynik = _sub(v1, user, pw, "wood-tech/hala1/#", wait="8")
    diagnostyka = wynik.stderr.lower()
    assert "error" not in diagnostyka, f"subskrypcja w chmurze nie powiodła się: {wynik.stderr.strip()}"
    assert "refused" not in diagnostyka, f"subskrypcja w chmurze odrzucona: {wynik.stderr.strip()}"
    assert wynik.returncode == OKNO_MINELO, f"mosquitto_sub zakończył się kodem {wynik.returncode}: {wynik.stderr!r}"
    assert "timed out" in diagnostyka, f"subskrypcja w chmurze nie przetrwała okna -W: {wynik.stderr.strip()!r}"
    assert wynik.stdout.strip() == "", f"surowy temat OT pojawił się w chmurze: {wynik.stdout!r}"


def test_bramka_dziala_bez_roota(v1: Lab) -> None:
    """Node-RED w kontenerze bramki działa jako UID 1000, nie jako root (su-exec w start.sh).

    Node-RED może zmienić nazwę procesu na `node-red`, a w Node.js 24 wątek główny ma comm `MainThread`, więc
    szukamy po wszystkich trzech nazwach (jak HEALTHCHECK w lab/obrazy/bramka/Dockerfile); `exec` w start.sh
    zastępuje powłokę roota procesem Node-RED, więc w kontenerze nie zostaje drugi proces node.
    """
    skrypt = (
        'for d in /proc/[0-9]*; do case "$(cat "$d/comm" 2>/dev/null)" in '
        'node|node-red|MainThread) stat -c %u "$d";; esac; done'
    )
    wynik = v1.exec("bramka", "sh", "-c", skrypt)
    uid = wynik.stdout.split()
    assert uid, f"w bramce nie działa proces node: {wynik.stdout!r} {wynik.stderr!r}"
    assert set(uid) == {UID_BRAMKI}, f"proces node w bramce nie działa jako UID {UID_BRAMKI}: {wynik.stdout!r}"
