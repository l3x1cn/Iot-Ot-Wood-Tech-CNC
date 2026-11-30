"""Lab v1: testy kont i ACL brokerów MQTT A14 i A18 (T11, T31).

Lokalny broker A14 wymaga konta (allow_anonymous false) i wymusza ACL: każde urządzenie publikuje i czyta
tylko swoje tematy. Telemetrię i stan wypycha dalej most A14 → A18 (C07, konto most-a14 tylko zapisuje),
a bramka A15 czyta je z A18 (konto bramka tylko czyta). Mosquitto egzekwuje ACL odczytu przy dostarczaniu
wiadomości (subskrypcja zawsze się udaje), więc ACL sprawdzamy end-to-end: publikujemy jednym kontem i
patrzymy, czy drugie konto dostaje wiadomość.

Odmowy kont sprawdza sonda sondy/mqtt_polaczenie.py z cad-stacji (strefa operacji Z4, ta sama podsieć co
A14), która odróżnia ODMOWĘ (CONNACK z błędem) od awarii. Klienty mosquitto_sub/mosquitto_pub działają w
kontenerze broker-lokalny: z A14 do A18 prowadzi kanał C07 (fw-ot), więc ten kontener sięga obu brokerów.
Pusty wynik subskrypcji znaczy „brak dostępu” tylko wtedy, gdy mosquitto_sub utrzymał połączenie przez całe okno
`-W` (kod wyjścia 27, „Timed out”; brak `error` i `refused` w stderr) i obok kontroli pozytywnej, że ta sama
wiadomość dociera kontem z prawem odczytu.

Uruchomienie: make v1-up-atak, potem make test-v1.
"""

import subprocess
import time
import uuid
from collections.abc import Callable

import pytest

from pomocnicze.lab import Lab, czekaj_az, polacz_mqtt

pytestmark = pytest.mark.acl

A14 = "10.10.30.14"
A18 = "10.10.35.14"
CA = "/mosquitto/certs/ca.crt"  # CA labu zamontowane w kontenerze broker-lokalny
TELEMETRIA = "wood-tech/hala1/+/telemetria"
OKNO_MINELO = 27  # kod wyjścia mosquitto_sub po upływie okna `-W` (połączenie działało do końca)


def subskrybuj(lab: Lab, host: str, konto: tuple[str, str], temat: str, okno: int = 8) -> subprocess.Popen[str]:
    """mosquitto_sub w kontenerze broker-lokalny uruchomiony w tle; kończy się sam po `okno` s (`-W`)."""
    uzytkownik, haslo = konto
    return subprocess.Popen(
        [
            *lab.compose,
            "exec",
            "-T",
            "broker-lokalny",
            "mosquitto_sub",
            "-h",
            host,
            "-p",
            "8883",
            "--cafile",
            CA,
            "-u",
            uzytkownik,
            "-P",
            haslo,
            "-t",
            temat,
            "-v",
            "-W",
            str(okno),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def zbierz(proces: subprocess.Popen[str], okno: int = 8) -> str:
    """Wyjście subskrypcji, która przetrwała całe okno `-W`; pusty wynik nie może pochodzić z awarii klienta.

    mosquitto_sub kończy po upływie okna kodem 27 i komunikatem `Timed out`; kod 255 bez CONNACK (brak
    połączenia, odmowa konta) i każdy inny kod to błąd testu, nie „brak dostępu do tematu”.
    """
    try:
        wyjscie, bledy = proces.communicate(timeout=okno + 30)
    except subprocess.TimeoutExpired:
        proces.kill()
        pytest.fail("mosquitto_sub nie zakończył się po upływie okna")
    diagnostyka = bledy.lower()
    assert "error" not in diagnostyka, f"subskrypcja nie powiodła się: {bledy.strip()}"
    assert "refused" not in diagnostyka, f"subskrypcja odrzucona: {bledy.strip()}"
    assert proces.returncode == OKNO_MINELO, f"mosquitto_sub zakończył się kodem {proces.returncode}: {bledy.strip()}"
    assert "timed out" in diagnostyka, f"mosquitto_sub nie przetrwał okna -W: {bledy.strip()!r}"

    return wyjscie


def opublikuj(lab: Lab, host: str, konto: tuple[str, str], temat: str, tresc: str) -> subprocess.CompletedProcess[str]:
    """mosquitto_pub (QoS 1) w kontenerze broker-lokalny."""
    uzytkownik, haslo = konto

    return lab.exec(
        "broker-lokalny",
        "mosquitto_pub",
        "-h",
        host,
        "-p",
        "8883",
        "--cafile",
        CA,
        "-u",
        uzytkownik,
        "-P",
        haslo,
        "-t",
        temat,
        "-q",
        "1",
        "-m",
        tresc,
    )


def czekaj_na_most(lab: Lab) -> None:
    """Most A14 → A18 musi działać: wiadomość opublikowana przy rozłączonym moście przepada (cleansession)."""
    czekaj_az(
        lambda: "as broker-lokalny-most" in lab.logi("broker-idmz"),
        limit=60,
        okres=3,
        opis="most A14 → A18 nie działa (brak 'as broker-lokalny-most' w logach broker-idmz)",
    )


def test_broker_odrzuca_anonimowe(v1: Lab) -> None:
    """allow_anonymous false: połączenie bez konta (po TLS) dostaje CONNACK z odmową."""
    assert polacz_mqtt(v1, A14, 8883, tls=True) == "ODMOWA"


def test_broker_odrzuca_zle_haslo(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """Konto urządzenia z błędnym hasłem dostaje CONNACK z odmową."""
    uzytkownik, _ = konto_mqtt("cnc-1")
    assert polacz_mqtt(v1, A14, 8883, tls=True, konto=(uzytkownik, "zle-haslo")) == "ODMOWA"


def test_publikacja_tylko_wlasnych_tematow(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """ACL zapisu: cnc-1 publikuje na A14 własną telemetrię (dociera do A18 mostem), ale nie telemetrię cnc-2."""
    czekaj_na_most(v1)
    wlasny, obcy = f"ACL-WLASNY-{uuid.uuid4()}", f"ACL-OBCY-{uuid.uuid4()}"
    nasluch = subskrybuj(v1, A18, konto_mqtt("bramka"), TELEMETRIA, okno=10)
    time.sleep(2)
    wlasna_publikacja = opublikuj(v1, A14, konto_mqtt("cnc-1"), "wood-tech/hala1/cnc-1/telemetria", wlasny)
    opublikuj(v1, A14, konto_mqtt("cnc-1"), "wood-tech/hala1/cnc-2/telemetria", obcy)
    wyjscie = zbierz(nasluch, okno=10)

    assert wlasna_publikacja.returncode == 0, wlasna_publikacja.stderr
    assert wlasny in wyjscie, f"cnc-1 nie opublikował własnej telemetrii (kontrola pozytywna): {wyjscie!r}"
    assert obcy not in wyjscie, f"cnc-1 opublikował telemetrię cnc-2 — ACL zapisu nie działa: {wyjscie!r}"


def test_odczyt_tylko_wlasnych_tematow(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """ACL odczytu: telemetrię cnc-2 czyta na A18 bramka, ale nie czyta jej cnc-1 na A14 ani most-a14 na A18."""
    czekaj_na_most(v1)
    temat = "wood-tech/hala1/cnc-2/telemetria"
    cnc_na_a14 = subskrybuj(v1, A14, konto_mqtt("cnc-1"), temat)
    most_na_a18 = subskrybuj(v1, A18, konto_mqtt("most-a14"), temat)
    bramka_na_a18 = subskrybuj(v1, A18, konto_mqtt("bramka"), temat)
    wyjscia = [zbierz(proces) for proces in (cnc_na_a14, most_na_a18, bramka_na_a18)]

    assert wyjscia[2].strip(), "bramka nie odebrała telemetrii cnc-2 z A18 (kontrola pozytywna)"
    assert wyjscia[0].strip() == "", f"cnc-1 odczytał telemetrię cnc-2 na A14 — ACL odczytu nie działa: {wyjscia[0]!r}"
    assert wyjscia[1].strip() == "", f"most-a14 odczytał telemetrię z A18 — ACL odczytu nie działa: {wyjscia[1]!r}"
