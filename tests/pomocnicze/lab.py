"""Wspólne narzędzia testów na działającym labie: polecenia w kontenerach przez docker compose, sondy i czekanie."""

import contextlib
import hashlib
import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest

KORZEN = Path(__file__).resolve().parents[2]
PROGRAM = KORZEN / "lab/wspolne/projekty/blat-stolu.nc"
SONDY = KORZEN / "tests/security/sondy"
KLIENCI_MQTT = KORZEN / "lab/v1/certs/klienci"  # certyfikaty klientów MQTT (T25, make v1-certs; klucze poza repo)


class Lab:
    """Działający lab (`v0` albo `v1`): polecenia w kontenerach i logi usług."""

    def __init__(self, wersja: str) -> None:
        self.compose = ["docker", "compose", "-f", str(KORZEN / "lab" / wersja / "compose.yaml"), "--profile", "atak"]

    def exec(
        self, usluga: str, *polecenie: str, timeout: int = 30, wejscie: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Polecenie w kontenerze usługi; `wejscie` trafia na jego stdin (np. skrypt sondy dla `python -`)."""
        return subprocess.run(
            [*self.compose, "exec", "-T", usluga, *polecenie],
            capture_output=True,
            text=True,
            timeout=timeout,
            input=wejscie,
            stdin=None if wejscie is not None else subprocess.DEVNULL,
        )

    def logi(self, usluga: str) -> str:
        return subprocess.run(
            [*self.compose, "logs", "--no-log-prefix", usluga],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        ).stdout

    def uruchomione(self) -> set[str]:
        """Nazwy usług ze stanem `running`."""
        wynik = subprocess.run(
            [*self.compose, "ps", "--status", "running", "--services"],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )

        return set(wynik.stdout.split())


def rekordy(lab: Lab, usluga: str, zdarzenie: str) -> list[dict]:
    """Rekordy JSON z logów usługi (po jednym na linię) o danym zdarzeniu."""
    wynik = []
    for linia in lab.logi(usluga).splitlines():
        if f'"{zdarzenie}"' not in linia:
            continue
        with contextlib.suppress(json.JSONDecodeError):
            rekord = json.loads(linia.strip())
            if isinstance(rekord, dict) and rekord.get("zdarzenie") == zdarzenie:
                wynik.append(rekord)

    return wynik


def czekaj_az[T](warunek: Callable[[], T], *, limit: float, okres: float = 2.0, opis: str) -> T:
    """Pierwszy prawdziwy wynik `warunek` w ciągu `limit` s; inaczej test kończy się błędem z `opis`."""
    koniec = time.monotonic() + limit
    while True:
        wynik = warunek()
        if wynik:
            return wynik
        if time.monotonic() >= koniec:
            pytest.fail(opis)
        time.sleep(okres)


def sonda(nazwa: str) -> str:
    """Treść skryptu sondy z tests/security/sondy (idzie na stdin kontenera)."""
    return (SONDY / f"{nazwa}.py").read_text(encoding="utf-8")


def _ostatni_wiersz(wynik: subprocess.CompletedProcess[str]) -> str:
    wiersze = wynik.stdout.strip().splitlines()
    if wiersze:
        return wiersze[-1]

    return f"BRAK_WYNIKU kod={wynik.returncode} {wynik.stderr.strip()}"


def polacz_tcp(lab: Lab, usluga: str, host: str, port: int, *, python: str = "python3", czas: float = 5.0) -> str:
    """Próba połączenia TCP z kontenera `usluga`: POLACZONO, ODRZUCONE, NIEOSIAGALNY, TIMEOUT albo BLAD <errno>."""
    wynik = lab.exec(usluga, python, "-", host, str(port), str(czas), timeout=int(czas) + 25, wejscie=sonda("tcp"))

    return _ostatni_wiersz(wynik)


def wgraj_certyfikat(
    lab: Lab, usluga: str, konto: str, *, zrodlo: Path = KLIENCI_MQTT, nazwa: str | None = None
) -> tuple[str, str]:
    """Kopiuje certyfikat i klucz klienta `konto` (zrodlo/<konto>/<konto>.crt|.key) do /tmp/mtls w kontenerze.

    Zwraca ścieżki (certyfikat, klucz) w kontenerze. `nazwa` rozróżnia kopie, np. certyfikat z obcego CA.
    Pliki trafiają przez stdin `docker compose exec`, więc klucze nie są montowane na stałe w usługach.
    """
    nazwa = nazwa or konto
    sciezki = []
    for rozszerzenie in ("crt", "key"):
        cel = f"/tmp/mtls/{nazwa}.{rozszerzenie}"
        tresc = (zrodlo / konto / f"{konto}.{rozszerzenie}").read_text(encoding="utf-8")
        wynik = lab.exec(usluga, "sh", "-c", f"mkdir -p /tmp/mtls && cat > {cel}", wejscie=tresc)
        assert wynik.returncode == 0, f"{usluga}: nie udało się zapisać {cel}: {wynik.stderr.strip()}"
        sciezki.append(cel)

    return sciezki[0], sciezki[1]


def polacz_mqtt(
    lab: Lab,
    host: str,
    port: int,
    *,
    tls: bool,
    certyfikat: tuple[str, str] | None = None,
    konto: tuple[str, str] | None = None,
    usluga: str = "cad-stacja",
) -> str:
    """Połączenie MQTT z kontenera `usluga`: OK, ODMOWA, BRAK_CONNACK albo FAIL <błąd> (sondy/mqtt_polaczenie.py).

    `certyfikat` to ścieżki (certyfikat, klucz) klienta w kontenerze (wgraj_certyfikat), `konto` to
    (użytkownik, hasło) — od T25 brokery v1 haseł nie sprawdzają, konto służy testom negatywnym.
    """
    argumenty = [host, str(port), "tak" if tls else "nie", *(certyfikat or ("-", "-")), *(konto or ())]
    wynik = lab.exec(usluga, "python", "-", *argumenty, timeout=45, wejscie=sonda("mqtt_polaczenie"))

    return _ostatni_wiersz(wynik)


def legalny_skrot() -> str:
    """SHA-256 legalnego programu blat-stolu.nc z serwera projektów."""
    return hashlib.sha256(PROGRAM.read_bytes()).hexdigest()


def modbus(lab: Lab, usluga: str, host: str, *argumenty: str) -> subprocess.CompletedProcess[str]:
    """Sonda Modbus z kontenera `usluga` (sondy/modbus.py; pymodbus z obrazu atakującego).

    Argumenty: `czytaj_rejestry`, `czytaj_cewke <n>` albo `zapisz_cewke <n> <0|1>`. Brak połączenia to kod 2
    i `BRAK_POLACZENIA` na stdout; wynik jest w `stdout`.
    """
    return lab.exec(usluga, "python3", "-", host, *argumenty, timeout=30, wejscie=sonda("modbus"))


def uruchom_podmiane(lab: Lab, usluga: str, *, ofiara_a: str, ofiara_b: str, port: int, czas: int) -> None:
    """Startuje narzędzie AiTM (scenariusz T16: F3000 -> F9000) w tle w kontenerze `usluga`.

    Narzędzie samo kończy się po `czas` s. Czeka na jego wiersz startowy w /tmp/podmiana.log, bo bez niego
    test negatywny przechodziłby także wtedy, gdy narzędzie w ogóle nie wystartowało.
    """
    lab.exec(
        usluga,
        "sh",
        "-c",
        f"nohup python3 /usr/local/bin/podmien_gcode.py --ofiara-a {ofiara_a} --ofiara-b {ofiara_b} "
        f"--szukaj F3000 --wstaw F9000 --port {port} --czas {czas} >/tmp/podmiana.log 2>&1 & sleep 3",
    )

    start_log = ""

    def wiersz_startowy() -> bool:
        nonlocal start_log
        start_log = lab.exec(usluga, "cat", "/tmp/podmiana.log").stdout

        return "[podmiana] AiTM na" in start_log

    try:
        czekaj_az(wiersz_startowy, limit=10, okres=1, opis="narzędzie podmiany nie wystartowało")
    except pytest.fail.Exception:
        zatrzymaj_podmiane(lab, usluga)
        pytest.fail(f"narzędzie podmiany nie wystartowało w {usluga}; /tmp/podmiana.log:\n{start_log}")


def przechwycone_polaczenia(lab: Lab, usluga: str) -> list[str]:
    """Wiersze `przechwycono połączenie` z /tmp/podmiana.log: każde to połączenie, które trafiło do proxy narzędzia."""
    log = lab.exec(usluga, "cat", "/tmp/podmiana.log").stdout

    return [wiersz for wiersz in log.splitlines() if "[podmiana] przechwycono połączenie" in wiersz]


def zatrzymaj_podmiane(lab: Lab, usluga: str) -> None:
    """Kończy narzędzie podmiany, czeka (do 10 s) na jego sprzątanie i dopiero potem usuwa tabelę nftables.

    Wzorce `[p]odmien_gcode` nie pasują do własnej powłoki `sh -c`, więc `pkill -f` jej nie zabija, a pętla
    `pgrep` czeka na handler SIGTERM narzędzia (usuwa ARP i tabelę); `nft delete` to zabezpieczenie na wypadek zwłoki.
    """
    lab.exec(
        usluga,
        "sh",
        "-c",
        "pkill -f '[p]odmien_gcode' 2>/dev/null; "
        "i=0; while [ $i -lt 20 ] && pgrep -f '[p]odmien_gcode' >/dev/null; do sleep 0.5; i=$((i+1)); done; "
        "nft delete table ip mitm_podmiana 2>/dev/null; true",
    )
