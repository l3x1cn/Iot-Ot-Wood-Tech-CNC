"""Testy HTTP symulatora CNC i stacji CAD: podpis wydania programu (KO11), TLS i zachowanie v0 bez klucza."""

import datetime
import functools
import hashlib
import ipaddress
import json
import socket
import ssl
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.x509.oid import NameOID

from wtsim import cad, cnc, wspolne
from wtsim.cnc import Http, Maszyna, SerwerHttp, utworz_serwer
from wtsim.podpis import podpisz

NAZWA = "blat.nc"
PROGRAM = b"M3 S18000\nG1 Z-6 F3000\nG0 Z5\nM5\n"

Uruchom = Callable[[Ed25519PublicKey | None], str]


class StatycznyBezLogow(SimpleHTTPRequestHandler):
    """Serwer plików z katalogu (rola serwera projektów A04), bez logów na stderr."""

    def log_message(self, *_args: object) -> None:
        pass


def uruchom_w_watku(serwer: HTTPServer) -> None:
    threading.Thread(target=serwer.serve_forever, daemon=True).start()


def rekordy(wyjscie: str) -> list[dict]:
    """Rekordy JSON z przechwyconego stdout (jedna linia = jeden rekord)."""
    return [json.loads(linia) for linia in wyjscie.splitlines() if linia.startswith("{")]


@pytest.fixture
def klucz() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


@pytest.fixture(autouse=True)
def maszyna_i_log(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cnc, "MASZYNA", Maszyna())
    # scripts/dane_pradu_t19.py wycisza cnc.log przy imporcie (testy skryptów w tym samym procesie).
    monkeypatch.setattr(cnc, "log", wspolne.log)


@pytest.fixture
def uruchom() -> Iterator[Uruchom]:
    """Fabryka: startuje serwer na wolnym porcie z podanym kluczem publicznym i zwraca jego adres."""
    serwery: list[SerwerHttp] = []

    def start(klucz_publiczny: Ed25519PublicKey | None) -> str:
        obsluga = type("Obsluga", (Http,), {"klucz": klucz_publiczny})
        serwer = SerwerHttp(("127.0.0.1", 0), obsluga)
        uruchom_w_watku(serwer)
        serwery.append(serwer)
        return f"http://127.0.0.1:{serwer.server_address[1]}/program"

    yield start

    for serwer in serwery:
        serwer.shutdown()
        serwer.server_close()


def wyslij(
    adres: str, tresc: bytes, podpis: str | None = None, kontekst: ssl.SSLContext | None = None
) -> tuple[int, dict]:
    naglowki = {"X-Program": NAZWA}
    if podpis is not None:
        naglowki["X-Podpis"] = podpis
    zadanie = urllib.request.Request(adres, data=tresc, method="POST", headers=naglowki)
    try:
        with urllib.request.urlopen(zadanie, timeout=5, context=kontekst) as odp:
            return odp.status, json.loads(odp.read())
    except urllib.error.HTTPError as blad:
        return blad.code, json.loads(blad.read())


def test_program_bez_podpisu_jest_odrzucany(
    uruchom: Uruchom, klucz: Ed25519PrivateKey, capsys: pytest.CaptureFixture[str]
) -> None:
    adres = uruchom(klucz.public_key())

    kod, odpowiedz = wyslij(adres, PROGRAM)

    assert kod == 403
    assert odpowiedz == {"blad": "podpis", "powod": "brak_podpisu"}
    assert cnc.MASZYNA.nazwa is None
    odrzucone = [r for r in rekordy(capsys.readouterr().out) if r["zdarzenie"] == "program_odrzucony"]
    assert len(odrzucone) == 1
    assert odrzucone[0]["powod"] == "brak_podpisu"
    assert odrzucone[0]["nazwa"] == NAZWA
    assert odrzucone[0]["nadawca"] == "127.0.0.1"
    assert odrzucone[0]["sha256"] == hashlib.sha256(PROGRAM).hexdigest()


def test_program_z_podpisem_innej_tresci_jest_odrzucany(
    uruchom: Uruchom, klucz: Ed25519PrivateKey, capsys: pytest.CaptureFixture[str]
) -> None:
    adres = uruchom(klucz.public_key())
    podpis = podpisz(klucz, NAZWA, b"G1 X1\n")

    kod, odpowiedz = wyslij(adres, PROGRAM, podpis)

    assert kod == 403
    assert odpowiedz == {"blad": "podpis", "powod": "zly_podpis"}
    assert cnc.MASZYNA.nazwa is None
    odrzucone = [r for r in rekordy(capsys.readouterr().out) if r["zdarzenie"] == "program_odrzucony"]
    assert len(odrzucone) == 1
    assert odrzucone[0]["powod"] == "zly_podpis"


def test_program_z_poprawnym_podpisem_jest_wczytany(
    uruchom: Uruchom, klucz: Ed25519PrivateKey, capsys: pytest.CaptureFixture[str]
) -> None:
    adres = uruchom(klucz.public_key())

    kod, odpowiedz = wyslij(adres, PROGRAM, podpisz(klucz, NAZWA, PROGRAM))

    skrot = hashlib.sha256(PROGRAM).hexdigest()
    assert kod == 200
    assert odpowiedz["sha256"] == skrot
    assert cnc.MASZYNA.sha256 == skrot
    wczytane = [r for r in rekordy(capsys.readouterr().out) if r["zdarzenie"] == "program_wczytany"]
    assert len(wczytane) == 1
    assert wczytane[0]["podpis"] == "ok"
    assert wczytane[0]["sha256"] == skrot


def test_bez_klucza_program_bez_podpisu_jest_wczytany(uruchom: Uruchom, capsys: pytest.CaptureFixture[str]) -> None:
    adres = uruchom(None)

    kod, _ = wyslij(adres, PROGRAM)

    assert kod == 200
    assert cnc.MASZYNA.sha256 == hashlib.sha256(PROGRAM).hexdigest()
    wczytane = [r for r in rekordy(capsys.readouterr().out) if r["zdarzenie"] == "program_wczytany"]
    assert len(wczytane) == 1
    assert "podpis" not in wczytane[0]


@pytest.fixture
def certyfikat(tmp_path: Path) -> tuple[Path, Path]:
    """Samopodpisany certyfikat z SAN IP:127.0.0.1, który jest też własnym zaufanym CA (tryb ścisły TLS)."""
    klucz = ec.generate_private_key(ec.SECP256R1())
    nazwa = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "cnc-test")])
    teraz = datetime.datetime.now(datetime.UTC)
    certyfikat = (
        x509.CertificateBuilder()
        .subject_name(nazwa)
        .issuer_name(nazwa)
        .public_key(klucz.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(teraz - datetime.timedelta(minutes=1))
        .not_valid_after(teraz + datetime.timedelta(hours=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(klucz.public_key()), critical=False)
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address("127.0.0.1"))]), critical=False
        )
        .sign(klucz, hashes.SHA256())
    )
    sciezka_cert, sciezka_klucz = tmp_path / "cnc.crt", tmp_path / "cnc.key"
    sciezka_cert.write_bytes(certyfikat.public_bytes(serialization.Encoding.PEM))
    sciezka_klucz.write_bytes(
        klucz.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )

    return sciezka_cert, sciezka_klucz


def test_https_dziala_mimo_milczacego_polaczenia_tcp(certyfikat: tuple[Path, Path]) -> None:
    sciezka_cert, sciezka_klucz = certyfikat
    serwer = utworz_serwer(0, str(sciezka_cert), str(sciezka_klucz))
    uruchom_w_watku(serwer)
    port = serwer.server_address[1]
    kontekst = ssl.create_default_context(cafile=str(sciezka_cert))

    # Klient, który nic nie wysyła, nie może blokować przyjmowania kolejnych połączeń (uścisk w wątku obsługi).
    with socket.create_connection(("127.0.0.1", port), timeout=5):
        kod, odpowiedz = wyslij(f"https://127.0.0.1:{port}/program", PROGRAM, kontekst=kontekst)

    serwer.shutdown()
    serwer.server_close()
    assert kod == 200
    assert odpowiedz["sha256"] == hashlib.sha256(PROGRAM).hexdigest()


@pytest.fixture
def stacja(
    tmp_path: Path, klucz: Ed25519PrivateKey, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[bytes], None]]:
    """Stacja CAD wobec lokalnego serwera projektów i obrabiarki z kluczem; argument to treść pliku .sig."""
    (tmp_path / "projekty").mkdir()
    (tmp_path / "podpisy").mkdir()
    (tmp_path / "projekty" / NAZWA).write_bytes(PROGRAM)
    statyczny = HTTPServer(("127.0.0.1", 0), functools.partial(StatycznyBezLogow, directory=str(tmp_path)))
    obrabiarka = SerwerHttp(("127.0.0.1", 0), type("Obsluga", (Http,), {"klucz": klucz.public_key()}))
    uruchom_w_watku(statyczny)
    uruchom_w_watku(obrabiarka)
    monkeypatch.setattr(cad, "SERWER", f"http://127.0.0.1:{statyczny.server_address[1]}/projekty")
    monkeypatch.setattr(cad, "PODPISY_URL", f"http://127.0.0.1:{statyczny.server_address[1]}/podpisy")
    monkeypatch.setattr(cad, "CNC_PORT", str(obrabiarka.server_address[1]))

    def zapisz_podpis(tresc: bytes) -> None:
        (tmp_path / "podpisy" / f"{NAZWA}.sig").write_bytes(tresc)

    yield zapisz_podpis

    for serwer in (statyczny, obrabiarka):
        serwer.shutdown()
        serwer.server_close()


def test_cad_wysyla_program_z_podpisem(
    stacja: Callable[[bytes], None], klucz: Ed25519PrivateKey, capsys: pytest.CaptureFixture[str]
) -> None:
    stacja(podpisz(klucz, NAZWA, PROGRAM).encode() + b"\n")

    cad.wyslij("127.0.0.1", NAZWA)

    wyslane = [r for r in rekordy(capsys.readouterr().out) if r["zdarzenie"] == "program_wyslany"]
    assert len(wyslane) == 1
    assert wyslane[0]["podpis"] is True
    assert wyslane[0]["sha256"] == cnc.MASZYNA.sha256 == hashlib.sha256(PROGRAM).hexdigest()


@pytest.mark.parametrize(
    "podpis",
    [b"!!\n", b"\xff\xfe", podpisz(Ed25519PrivateKey.generate(), NAZWA, PROGRAM).encode()],
    ids=["zly_base64", "nie_utf8", "podpis_innego_klucza"],
)
def test_cad_zglasza_blad_wysylki_przy_zlym_podpisie(
    stacja: Callable[[bytes], None], podpis: bytes, capsys: pytest.CaptureFixture[str]
) -> None:
    stacja(podpis)

    cad.wyslij("127.0.0.1", NAZWA)

    zdarzenia = [r["zdarzenie"] for r in rekordy(capsys.readouterr().out)]
    assert "blad_wysylki" in zdarzenia
    assert "program_wyslany" not in zdarzenia
    assert cnc.MASZYNA.nazwa is None
