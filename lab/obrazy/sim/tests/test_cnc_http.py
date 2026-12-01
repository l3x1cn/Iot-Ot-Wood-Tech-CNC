"""Testy HTTP symulatora CNC i stacji CAD: podpis wydania programu (KO11), TLS i zachowanie v0 bez klucza."""

import datetime
import functools
import hashlib
import http.client
import ipaddress
import json
import socket
import ssl
import threading
import urllib.error
import urllib.parse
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

from wtsim import cad, cnc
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
def swieza_maszyna(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cnc, "MASZYNA", Maszyna())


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


def zadanie_bez_tresci(adres: str, naglowki: dict[str, str]) -> tuple[int, dict]:
    """POST /program tylko z nagłówkami (bez ciała): serwer musi odpowiedzieć, nie czekając na treść."""
    sklad = urllib.parse.urlsplit(adres)
    polaczenie = http.client.HTTPConnection(sklad.hostname, sklad.port, timeout=5)
    try:
        polaczenie.putrequest("POST", sklad.path)
        for nazwa, wartosc in {"X-Program": NAZWA, **naglowki}.items():
            polaczenie.putheader(nazwa, wartosc)
        polaczenie.endheaders()
        odpowiedz = polaczenie.getresponse()

        return odpowiedz.status, json.loads(odpowiedz.read())
    finally:
        polaczenie.close()


@pytest.mark.parametrize(
    ("naglowki", "kod"),
    [
        ({}, 411),
        ({"Content-Length": "abc"}, 400),
        ({"Content-Length": "-1"}, 400),
        ({"Content-Length": "1_0"}, 400),
        ({"Content-Length": "1.5"}, 400),
        ({"Content-Length": ""}, 400),
        ({"Content-Length": str(cnc.MAKS_TRESC + 1)}, 413),
        ({"Content-Length": "99999999999999999999"}, 413),
    ],
    ids=["brak", "nie_liczba", "ujemna", "podkreslnik", "ulamek", "pusta", "powyzej_limitu", "ogromna"],
)
def test_nieprawidlowa_dlugosc_tresci_jest_odrzucana_przed_odczytem(
    uruchom: Uruchom, naglowki: dict[str, str], kod: int
) -> None:
    adres = uruchom(None)

    status, odpowiedz = zadanie_bez_tresci(adres, naglowki)

    assert status == kod
    assert odpowiedz == {"blad": "content_length"}
    assert cnc.MASZYNA.nazwa is None


@pytest.mark.parametrize(
    ("naglowek", "oczekiwane"),
    [
        (None, (411, 0)),
        ("0", (None, 0)),
        ("35", (None, 35)),
        (str(cnc.MAKS_TRESC), (None, cnc.MAKS_TRESC)),
        (str(cnc.MAKS_TRESC + 1), (413, cnc.MAKS_TRESC + 1)),
        ("-5", (400, 0)),
        ("0x10", (400, 0)),
        (" 5", (400, 0)),
        ("٣", (400, 0)),  # cyfra arabsko-indyjska: isdigit() prawdziwe, ale nagłówek HTTP jest ASCII
    ],
    ids=["brak", "zero", "typowa", "dokladnie_limit", "limit_plus_1", "ujemna", "hex", "spacja", "nie_ascii"],
)
def test_ocena_dlugosci_tresci(naglowek: str | None, oczekiwane: tuple[int | None, int]) -> None:
    assert cnc.ocen_dlugosc(naglowek) == oczekiwane


def test_tresc_o_dokladnie_limicie_jest_czytana(uruchom: Uruchom) -> None:
    adres = uruchom(None)
    tresc = b"G0 X1\n".ljust(cnc.MAKS_TRESC, b" ")

    kod, odpowiedz = wyslij(adres, tresc)

    assert len(tresc) == cnc.MAKS_TRESC
    assert kod == 200
    assert odpowiedz["nazwa"] == NAZWA


@pytest.mark.parametrize(
    ("wymagaj", "klucz_publiczny", "cert", "klucz_tls"),
    [
        ("1", "/certs/gcode.pub", "/certs/cnc.crt", "/certs/cnc.key"),
        (None, None, None, None),
        ("", None, None, None),
        ("0", "", "/certs/cnc.crt", None),
    ],
    ids=["komplet", "tryb_v0", "puste_wymaganie", "wymaganie_wylaczone"],
)
def test_konfiguracja_dozwolona(
    wymagaj: str | None, klucz_publiczny: str | None, cert: str | None, klucz_tls: str | None
) -> None:
    cnc.sprawdz_konfiguracje(wymagaj, klucz_publiczny, cert, klucz_tls)


@pytest.mark.parametrize(
    ("klucz_publiczny", "cert", "klucz_tls", "brakuje"),
    [
        (None, "/c.crt", "/c.key", ["GCODE_KLUCZ_PUBLICZNY"]),
        ("", "/c.crt", "/c.key", ["GCODE_KLUCZ_PUBLICZNY"]),
        ("/k.pub", None, "/c.key", ["HTTP_TLS_CERT"]),
        ("/k.pub", "/c.crt", None, ["HTTP_TLS_KEY"]),
        ("/k.pub", "/c.crt", "", ["HTTP_TLS_KEY"]),
        ("/k.pub", "", "", ["HTTP_TLS_CERT", "HTTP_TLS_KEY"]),
        (None, None, None, ["GCODE_KLUCZ_PUBLICZNY", "HTTP_TLS_CERT", "HTTP_TLS_KEY"]),
    ],
    ids=["brak_klucza", "pusty_klucz", "brak_certyfikatu", "polowka_pary", "pusty_klucz_tls", "puste_tls", "nic"],
)
def test_konfiguracja_z_wymuszonym_podpisem_wymaga_klucza_i_tls(
    klucz_publiczny: str | None, cert: str | None, klucz_tls: str | None, brakuje: list[str]
) -> None:
    with pytest.raises(ValueError, match="CNC_WYMAGAJ_PODPISU=1") as blad:
        cnc.sprawdz_konfiguracje("1", klucz_publiczny, cert, klucz_tls)

    assert str(blad.value).endswith(", ".join(brakuje))


def test_main_konczy_sie_bledem_przy_brakujacej_konfiguracji(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CNC_WYMAGAJ_PODPISU", "1")
    for nazwa in ("GCODE_KLUCZ_PUBLICZNY", "HTTP_TLS_CERT", "HTTP_TLS_KEY"):
        monkeypatch.delenv(nazwa, raising=False)

    with pytest.raises(SystemExit) as wyjscie:
        cnc.main()

    assert wyjscie.value.code == 1
    bledy = [r for r in rekordy(capsys.readouterr().out) if r["zdarzenie"] == "blad_konfiguracji"]
    assert len(bledy) == 1
    assert "GCODE_KLUCZ_PUBLICZNY" in bledy[0]["blad"]
