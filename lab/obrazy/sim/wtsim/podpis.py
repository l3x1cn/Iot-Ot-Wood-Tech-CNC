"""Podpis wydania programów G-code (KO11, T30): Ed25519 nad nazwą i treścią programu.

Podpis powstaje przy wydaniu (`make v1-podpisy`), a obrabiarka w v1 wczytuje tylko program z poprawnym
podpisem. Podpis wiąże nazwę i treść, ale nie maszynę ani czas, więc nie chroni przed powtórzeniem
legalnego programu (ryzyko szczątkowe ZG22).

CLI: `python -m wtsim.podpis klucz <katalog>` oraz `python -m wtsim.podpis podpisz <klucz> <projekty> <wyjscie>`.
"""

import argparse
import base64
import binascii
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

KONTEKST = b"wood-tech-gcode-v1"
KLUCZ = "gcode-wydanie.key"
PUBLICZNY = "gcode-wydanie.pub"


def wiadomosc(nazwa: str, tresc: bytes) -> bytes:
    """Podpisywane bajty: kontekst, nazwa i treść, więc podpis jednego programu nie pasuje do innego."""
    return KONTEKST + b"\n" + nazwa.encode() + b"\n" + tresc


def podpisz(klucz: Ed25519PrivateKey, nazwa: str, tresc: bytes) -> str:
    return base64.b64encode(klucz.sign(wiadomosc(nazwa, tresc))).decode("ascii")


def sprawdz(klucz: Ed25519PublicKey, nazwa: str, tresc: bytes, podpis_b64: str) -> bool:
    try:
        podpis = base64.b64decode(podpis_b64, validate=True)
        klucz.verify(podpis, wiadomosc(nazwa, tresc))
    except (binascii.Error, ValueError, InvalidSignature):
        return False

    return True


def wczytaj_publiczny(sciezka: Path) -> Ed25519PublicKey:
    klucz = serialization.load_pem_public_key(sciezka.read_bytes())
    if not isinstance(klucz, Ed25519PublicKey):
        raise TypeError(f"{sciezka}: oczekiwano klucza publicznego Ed25519, jest {type(klucz).__name__}")

    return klucz


def wczytaj_prywatny(sciezka: Path) -> Ed25519PrivateKey:
    klucz = serialization.load_pem_private_key(sciezka.read_bytes(), password=None)
    if not isinstance(klucz, Ed25519PrivateKey):
        raise TypeError(f"{sciezka}: oczekiwano klucza prywatnego Ed25519, jest {type(klucz).__name__}")

    return klucz


def utworz_klucze(katalog: Path) -> bool:
    """Tworzy parę kluczy wydania. Zwraca `False`, gdy klucz już istnieje (nic nie jest zmieniane)."""
    sciezka_prywatna = katalog / KLUCZ
    if sciezka_prywatna.exists():
        return False

    katalog.mkdir(parents=True, exist_ok=True)
    klucz = Ed25519PrivateKey.generate()
    prywatny = klucz.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    publiczny = klucz.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )

    # Klucz publiczny przed prywatnym: istnienie prywatnego jest znacznikiem gotowej pary (idempotencja).
    sciezka_publiczna = katalog / PUBLICZNY
    sciezka_publiczna.write_bytes(publiczny)
    sciezka_publiczna.chmod(0o644)

    # O_EXCL i prawa 0600 od początku: klucz prywatny nigdy nie jest czytelny dla innych.
    deskryptor = os.open(sciezka_prywatna, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(deskryptor, "wb") as plik:
        plik.write(prywatny)

    return True


def podpisz_katalog(klucz: Path, projekty: Path, wyjscie: Path) -> list[Path]:
    """Podpisuje każdy `*.nc` z katalogu `projekty` do `wyjscie/<nazwa>.sig` (base64)."""
    prywatny = wczytaj_prywatny(klucz)
    wyjscie.mkdir(parents=True, exist_ok=True)
    pliki = []
    for program in sorted(projekty.glob("*.nc")):
        plik = wyjscie / f"{program.name}.sig"
        plik.write_text(podpisz(prywatny, program.name, program.read_bytes()) + "\n", encoding="ascii")
        plik.chmod(0o644)
        pliki.append(plik)

    return pliki


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Podpis wydania programów G-code (Ed25519).")
    podkomendy = parser.add_subparsers(dest="polecenie", required=True)
    klucz = podkomendy.add_parser("klucz", help="tworzy parę kluczy wydania, jeśli jeszcze jej nie ma")
    klucz.add_argument("katalog", type=Path)
    podpisy = podkomendy.add_parser("podpisz", help="podpisuje wszystkie programy *.nc z katalogu")
    podpisy.add_argument("klucz", type=Path)
    podpisy.add_argument("projekty", type=Path)
    podpisy.add_argument("wyjscie", type=Path)
    argumenty = parser.parse_args(argv)

    if argumenty.polecenie == "klucz":
        if utworz_klucze(argumenty.katalog):
            print(f"utworzono klucze wydania w {argumenty.katalog}")
        else:
            print(f"klucz wydania już istnieje w {argumenty.katalog}")
    else:
        pliki = podpisz_katalog(argumenty.klucz, argumenty.projekty, argumenty.wyjscie)
        print(f"podpisano {len(pliki)} programów do {argumenty.wyjscie}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
