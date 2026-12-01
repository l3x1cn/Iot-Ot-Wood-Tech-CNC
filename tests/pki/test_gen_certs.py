"""PKI labu v1 (T10, T29): lab/v1/certs/gen-certs.sh wystawia certyfikaty zgodne z RFC 5280.

Test uruchamia skrypt na katalogu tymczasowym (WT_CERTS_KATALOG) i sprawdza, że klient TLS w trybie ścisłym
(ssl.VERIFY_X509_STRICT, domyślny w Pythonie 3.13) przyjmuje certyfikat serwera cnc-1 po adresie IP z SAN,
klucz CA ma prawa 600, a ponowne uruchomienie nie zmienia CA, ale PKI bez znacznika wersji powstaje od nowa.
"""

import os
import socket
import ssl
import stat
import subprocess
import threading
from pathlib import Path

import pytest

from pomocnicze.markdown import KORZEN

SKRYPT = KORZEN / "lab/v1/certs/gen-certs.sh"
ADRES_SAN = "10.10.11.11"  # SAN certyfikatu cnc-1; test łączy się z 127.0.0.1, a nazwę weryfikuje po tym adresie


def generuj(katalog: Path) -> None:
    subprocess.run(
        ["bash", str(SKRYPT)],
        env={**os.environ, "WT_CERTS_KATALOG": str(katalog)},
        check=True,
    )


@pytest.fixture(scope="module")
def pki(tmp_path_factory: pytest.TempPathFactory) -> Path:
    katalog = tmp_path_factory.mktemp("pki")
    generuj(katalog)
    return katalog


def uscisk_dloni(pki: Path) -> str:
    """Łączy klienta ze ścisłą weryfikacją z serwerem TLS na 127.0.0.1 i zwraca wersję protokołu."""
    serwer = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    serwer.load_cert_chain(pki / "cnc-1/cnc-1.crt", pki / "cnc-1/cnc-1.key")
    klient = ssl.create_default_context(cafile=str(pki / "ca/ca.crt"))
    assert klient.verify_flags & ssl.VERIFY_X509_STRICT
    bledy: list[BaseException] = []

    with socket.create_server(("127.0.0.1", 0)) as gniazdo:
        gniazdo.settimeout(10)

        def obsluz() -> None:
            try:
                polaczenie, _ = gniazdo.accept()
                with polaczenie, serwer.wrap_socket(polaczenie, server_side=True) as tls:
                    tls.recv(1)
            except OSError as blad:
                bledy.append(blad)

        watek = threading.Thread(target=obsluz)
        watek.start()
        try:
            with (
                socket.create_connection(gniazdo.getsockname(), timeout=10) as surowe,
                klient.wrap_socket(surowe, server_hostname=ADRES_SAN) as tls,
            ):
                wersja = tls.version()
                tls.send(b"x")
        finally:
            watek.join(timeout=10)

    assert not bledy, bledy
    assert wersja is not None
    return wersja


def test_certyfikat_przechodzi_scisla_weryfikacje(pki: Path) -> None:
    assert uscisk_dloni(pki) in {"TLSv1.2", "TLSv1.3"}


def test_klucz_ca_tylko_dla_wlasciciela(pki: Path) -> None:
    assert stat.S_IMODE((pki / "ca/ca.key").stat().st_mode) == 0o600


def test_ponowne_uruchomienie_nie_zmienia_ca(pki: Path) -> None:
    przed = (pki / "ca/ca.crt").read_bytes()

    generuj(pki)

    assert (pki / "ca/ca.crt").read_bytes() == przed


def test_stare_pki_bez_wersji_jest_tworzone_od_nowa(tmp_path: Path) -> None:
    generuj(tmp_path)
    przed = (tmp_path / "ca/ca.crt").read_bytes()
    (tmp_path / "ca/WERSJA").unlink()

    generuj(tmp_path)

    assert (tmp_path / "ca/ca.crt").read_bytes() != przed
    assert (tmp_path / "ca/WERSJA").read_text(encoding="utf-8").strip() == "2"
