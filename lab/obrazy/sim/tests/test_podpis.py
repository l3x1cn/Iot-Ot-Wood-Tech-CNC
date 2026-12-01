"""Testy podpisu wydania programów G-code (Ed25519 nad nazwą i treścią)."""

import base64
import os
import stat
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from wtsim.podpis import (
    KLUCZ,
    PUBLICZNY,
    podpisz,
    podpisz_katalog,
    sprawdz,
    utworz_klucze,
    wczytaj_prywatny,
    wczytaj_publiczny,
)


@pytest.fixture
def klucz() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def test_poprawny_podpis_przechodzi(klucz: Ed25519PrivateKey) -> None:
    p = podpisz(klucz, "a.nc", b"G1 X1")

    assert sprawdz(klucz.public_key(), "a.nc", b"G1 X1", p)


@pytest.mark.parametrize(
    ("nazwa", "tresc"),
    [("a.nc", b"G1 X2"), ("b.nc", b"G1 X1")],
    ids=["zmieniona_tresc", "inna_nazwa"],
)
def test_podpis_nie_pasuje_do_innej_nazwy_ani_tresci(klucz: Ed25519PrivateKey, nazwa: str, tresc: bytes) -> None:
    p = podpisz(klucz, "a.nc", b"G1 X1")

    assert not sprawdz(klucz.public_key(), nazwa, tresc, p)


@pytest.mark.parametrize(
    "podpis_b64",
    ["!!", base64.b64encode(os.urandom(64)).decode()],
    ids=["zly_base64", "losowe_bajty"],
)
def test_nieprawidlowy_podpis_jest_odrzucany(klucz: Ed25519PrivateKey, podpis_b64: str) -> None:
    assert not sprawdz(klucz.public_key(), "a.nc", b"G1 X1", podpis_b64)


def test_podpis_innym_kluczem_jest_odrzucany(klucz: Ed25519PrivateKey) -> None:
    p = podpisz(Ed25519PrivateKey.generate(), "a.nc", b"G1 X1")

    assert not sprawdz(klucz.public_key(), "a.nc", b"G1 X1", p)


def test_utworz_klucze_jest_idempotentne(tmp_path: Path) -> None:
    assert utworz_klucze(tmp_path)
    prywatny = (tmp_path / KLUCZ).read_bytes()
    publiczny = (tmp_path / PUBLICZNY).read_bytes()

    assert not utworz_klucze(tmp_path)

    assert (tmp_path / KLUCZ).read_bytes() == prywatny
    assert (tmp_path / PUBLICZNY).read_bytes() == publiczny


def test_prawa_do_kluczy(tmp_path: Path) -> None:
    utworz_klucze(tmp_path)

    assert stat.S_IMODE((tmp_path / KLUCZ).stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / PUBLICZNY).stat().st_mode) == 0o644


def test_klucze_z_plikow_pasuja_do_siebie(tmp_path: Path) -> None:
    utworz_klucze(tmp_path)
    prywatny = wczytaj_prywatny(tmp_path / KLUCZ)
    publiczny = wczytaj_publiczny(tmp_path / PUBLICZNY)

    assert sprawdz(publiczny, "a.nc", b"G1", podpisz(prywatny, "a.nc", b"G1"))


def test_wczytanie_klucza_publicznego_innego_typu_zglasza_blad(tmp_path: Path) -> None:
    inny = X25519PrivateKey.generate().public_key()
    plik = tmp_path / "x25519.pub"
    plik.write_bytes(inny.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))

    with pytest.raises(TypeError):
        wczytaj_publiczny(plik)


def test_wczytanie_klucza_prywatnego_innego_typu_zglasza_blad(tmp_path: Path) -> None:
    plik = tmp_path / "x25519.key"
    plik.write_bytes(
        X25519PrivateKey.generate().private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )

    with pytest.raises(TypeError):
        wczytaj_prywatny(plik)


def test_podpisz_katalog_podpisuje_kazdy_program(tmp_path: Path) -> None:
    utworz_klucze(tmp_path / "klucze")
    projekty = tmp_path / "projekty"
    projekty.mkdir()
    (projekty / "a.nc").write_bytes(b"G1 X1\n")
    (projekty / "b.nc").write_bytes(b"G1 X2\n")
    (projekty / "notatka.txt").write_bytes(b"nie program")
    wyjscie = tmp_path / "podpisy"

    pliki = podpisz_katalog(tmp_path / "klucze" / KLUCZ, projekty, wyjscie)

    assert [p.name for p in pliki] == ["a.nc.sig", "b.nc.sig"]
    publiczny = wczytaj_publiczny(tmp_path / "klucze" / PUBLICZNY)
    for program in ("a.nc", "b.nc"):
        podpis_b64 = (wyjscie / f"{program}.sig").read_text().strip()
        assert sprawdz(publiczny, program, (projekty / program).read_bytes(), podpis_b64)
