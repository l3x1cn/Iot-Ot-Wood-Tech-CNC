"""PKI labu v1 (T10, T29): lab/v1/certs/gen-certs.sh wystawia certyfikaty zgodne z RFC 5280.

Test uruchamia skrypt na katalogu tymczasowym (WT_CERTS_KATALOG) i sprawdza, że klient TLS w trybie ścisłym
(ssl.VERIFY_X509_STRICT, domyślny w Pythonie 3.13) przyjmuje certyfikat serwera cnc-1 po adresie IP z SAN,
klucz CA ma prawa 600, a ponowne uruchomienie nie zmienia CA, ale PKI bez znacznika wersji powstaje od nowa.
Certyfikat serwera, który wygasa w ciągu 30 dni albo ma w SAN inny adres, jest odnawiany przy ponownym uruchomieniu.
T25: certyfikaty klientów MQTT (klienci/<konto>/) przechodzą wzajemne uwierzytelnianie TLS (serwer wymaga certyfikatu
klienta z CA labu), mają CN równy nazwie konta i EKU tylko clientAuth.
"""

import os
import shutil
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


def generuj(katalog: Path, dni_serwer: int | None = None) -> None:
    env = {**os.environ, "WT_CERTS_KATALOG": str(katalog)}
    if dni_serwer is not None:
        env["WT_CERTS_DNI_SERWER"] = str(dni_serwer)
    subprocess.run(["bash", str(SKRYPT)], env=env, check=True)


def wygasa_w_ciagu_30_dni(certyfikat: Path) -> bool:
    kod = subprocess.run(
        ["openssl", "x509", "-noout", "-checkend", str(30 * 24 * 3600), "-in", str(certyfikat)],
        check=False,
        capture_output=True,
    ).returncode
    return kod != 0


def openssl_x509(certyfikat: Path, *opcje: str) -> str:
    return subprocess.run(
        ["openssl", "x509", "-noout", *opcje, "-in", str(certyfikat)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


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


def test_certyfikat_bliski_wygasniecia_jest_odnawiany(tmp_path: Path) -> None:
    generuj(tmp_path, dni_serwer=1)
    crt = tmp_path / "cnc-1/cnc-1.crt"
    przed = crt.read_bytes()
    assert wygasa_w_ciagu_30_dni(crt)

    generuj(tmp_path)

    assert crt.read_bytes() != przed
    assert not wygasa_w_ciagu_30_dni(crt)
    assert (tmp_path / "ca/ca.crt").read_bytes() == (tmp_path / "cnc-1/ca.crt").read_bytes()


def test_certyfikat_z_innym_adresem_w_san_jest_odnawiany(tmp_path: Path) -> None:
    generuj(tmp_path)
    crt = tmp_path / "cnc-1/cnc-1.crt"
    shutil.copy(tmp_path / "cnc-2/cnc-2.crt", crt)  # SAN z adresem 10.10.11.12 zamiast 10.10.11.11
    assert "10.10.11.11" not in openssl_x509(crt, "-ext", "subjectAltName")

    generuj(tmp_path)

    assert f"IP Address:{ADRES_SAN}" in openssl_x509(crt, "-ext", "subjectAltName")


def test_katalog_ca_tylko_dla_wlasciciela_a_serwerow_czytelny(pki: Path) -> None:
    assert stat.S_IMODE((pki / "ca").stat().st_mode) == 0o700
    assert stat.S_IMODE((pki / "cnc-1").stat().st_mode) == 0o755


KLIENCI = ("cnc-1", "cnc-2", "plc-odpylanie", "hmi", "most-a14", "bramka", "chmura-monitor")


def mtls(pki: Path, cert_klienta: Path | None, klucz_klienta: Path | None) -> str | None:
    """Uścisk TLS z serwerem wymagającym certyfikatu klienta z CA labu: CN klienta albo `None` po odmowie."""
    serwer = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    serwer.load_cert_chain(pki / "cnc-1/cnc-1.crt", pki / "cnc-1/cnc-1.key")
    serwer.load_verify_locations(cafile=str(pki / "ca/ca.crt"))
    serwer.verify_mode = ssl.CERT_REQUIRED
    serwer.maximum_version = ssl.TLSVersion.TLSv1_2  # odmowa w trakcie uścisku, a nie po nim (jak w TLS 1.3)
    klient = ssl.create_default_context(cafile=str(pki / "ca/ca.crt"))
    if cert_klienta is not None:
        klient.load_cert_chain(cert_klienta, klucz_klienta)
    wynik: dict[str, str | None] = {"cn": None}

    with socket.create_server(("127.0.0.1", 0)) as gniazdo:
        gniazdo.settimeout(10)

        def obsluz() -> None:
            try:
                polaczenie, _ = gniazdo.accept()
                with polaczenie, serwer.wrap_socket(polaczenie, server_side=True) as tls:
                    podmiot = dict(pole[0] for pole in tls.getpeercert()["subject"])
                    wynik["cn"] = podmiot["commonName"]
                    tls.send(b"x")
            except (OSError, ssl.SSLError):
                pass

        watek = threading.Thread(target=obsluz)
        watek.start()
        try:
            with (
                socket.create_connection(gniazdo.getsockname(), timeout=10) as surowe,
                klient.wrap_socket(surowe, server_hostname=ADRES_SAN) as tls,
            ):
                tls.recv(1)
        except (OSError, ssl.SSLError):
            pass
        finally:
            watek.join(timeout=10)

    return wynik["cn"]


@pytest.mark.parametrize("konto", KLIENCI)
def test_certyfikat_klienta_przechodzi_mtls_z_cn_konta(pki: Path, konto: str) -> None:
    katalog = pki / "klienci" / konto
    assert mtls(pki, katalog / f"{konto}.crt", katalog / f"{konto}.key") == konto
    assert "TLS Web Client Authentication" in openssl_x509(katalog / f"{konto}.crt", "-ext", "extendedKeyUsage")
    assert "Server Authentication" not in openssl_x509(katalog / f"{konto}.crt", "-ext", "extendedKeyUsage")


def test_serwer_mtls_odrzuca_klienta_bez_certyfikatu_i_spoza_ca(pki: Path, tmp_path: Path) -> None:
    assert mtls(pki, None, None) is None
    obce = tmp_path / "obce"
    generuj(obce)  # osobne CA z tymi samymi nazwami kont
    assert mtls(pki, obce / "klienci/cnc-1/cnc-1.crt", obce / "klienci/cnc-1/cnc-1.key") is None
