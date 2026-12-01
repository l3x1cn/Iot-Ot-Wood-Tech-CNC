"""Izolacja labu od hosta (T28): lab nie widzi hosta ani prawdziwego internetu.

Sieci labu to mosty Dockera bez adresu hosta (`com.docker.network.bridge.inhibit_ipv4`): host nie routuje
ruchu labu, a kontener, nawet z `NET_ADMIN` i zmienioną trasą, nie ma dokąd wysłać pakietów poza lab. Bramę
sieci (adres `.1`, na moście hosta) zastępuje interfejs routera albo zapory (`.254`), więc ping do `.1`
musi milczeć, a do `.254` odpowiadać (kontrola pozytywna: brak odpowiedzi z `.1` nie bierze się z awarii
sieci ani braku narzędzia).

Uruchomienie: make v0-up-atak test-v0 albo make v1-up-atak test-v1.
"""

import subprocess

import pytest

from pomocnicze.lab import Lab

pytestmark = pytest.mark.izolacja

MOSTY_V0 = ["wt0-zaklad", "wt0-internet"]
MOSTY_V1 = [f"wt1-z{n}" for n in range(1, 7)] + ["wt1-internet"]
PING_BRAK_ODPOWIEDZI = 1  # iputils: pakiety wysłano, odpowiedzi brak; inny kod (np. 2, 127) to awaria narzędzia
PING_ODPOWIEDZ = 0


def mosty_z_adresem_ipv4(mosty: list[str]) -> list[str]:
    """Mosty hosta, które mają adres IPv4 (`ip -4 -o addr show dev <most>`; brak mostu to błąd testu)."""
    z_adresem: list[str] = []
    for most in mosty:
        wynik = subprocess.run(
            ["ip", "-4", "-o", "addr", "show", "dev", most], capture_output=True, text=True, timeout=10, check=True
        )
        if "inet " in wynik.stdout:
            z_adresem.append(most)

    return z_adresem


def kody_ping(lab: Lab, proby: list[tuple[str, str]], oczekiwane: list[int]) -> list[str]:
    """Rozbieżności między kodem `ping -c 2 -W 2` a oczekiwanym dla par (usługa, adres)."""
    rozbieznosci: list[str] = []
    for (usluga, adres), oczekiwany in zip(proby, oczekiwane, strict=True):
        kod = lab.exec(usluga, "ping", "-c", "2", "-W", "2", adres, timeout=30).returncode
        if kod != oczekiwany:
            rozbieznosci.append(f"{usluga} -> {adres}: kod {kod}, oczekiwano {oczekiwany}")

    return rozbieznosci


def test_v0_mosty_bez_adresu_hosta(v0: Lab) -> None:
    """Mosty sieci v0 nie mają adresu IPv4: host nie jest uczestnikiem sieci labu."""
    assert mosty_z_adresem_ipv4(MOSTY_V0) == []


def test_v1_mosty_bez_adresu_hosta(v1: Lab) -> None:
    """Mosty sieci v1 (Z1–Z6 i internet) nie mają adresu IPv4: host nie jest uczestnikiem sieci labu."""
    assert mosty_z_adresem_ipv4(MOSTY_V1) == []


def test_v0_host_nieosiagalny_z_labu(v0: Lab) -> None:
    """Z `biuro-pc` host (bramy `.1` obu mostów) milczy, a router `.254` odpowiada (kontrola pozytywna)."""
    proby = [("biuro-pc", "10.10.0.1"), ("biuro-pc", "203.0.113.1"), ("biuro-pc", "10.10.0.254")]
    assert kody_ping(v0, proby, [PING_BRAK_ODPOWIEDZI, PING_BRAK_ODPOWIEDZI, PING_ODPOWIEDZ]) == []


def test_v1_host_nieosiagalny_z_labu(v1: Lab) -> None:
    """Z biura i z wnętrza Z1 host (brama `.1`) milczy, a interfejs zapory `.254` odpowiada (kontrola pozytywna)."""
    proby = [
        ("biuro-pc", "10.10.40.1"),
        ("biuro-pc", "10.10.40.254"),
        ("atakujacy-z1", "10.10.11.1"),
        ("atakujacy-z1", "10.10.11.254"),
    ]
    oczekiwane = [PING_BRAK_ODPOWIEDZI, PING_ODPOWIEDZ, PING_BRAK_ODPOWIEDZI, PING_ODPOWIEDZ]
    assert kody_ping(v1, proby, oczekiwane) == []
