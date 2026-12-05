"""Lab v1: wzajemne uwierzytelnianie TLS na brokerach MQTT A14, A18 i A09 (T25, KP02 → KO).

Brokery wymagają certyfikatu klienta z CA labu (require_certificate) i biorą CN certyfikatu jako nazwę konta
w ACL (use_identity_as_username); haseł nie ma. Dla każdego brokera mosquitto_pub w jego własnym kontenerze
łączy się z nim po adresie z SAN certyfikatu serwera:
- bez certyfikatu klienta (także z nazwą i hasłem konta) połączenia nie ma (test negatywny),
- z certyfikatem o tym samym CN, ale z innego CA (gen-certs.sh na katalogu tymczasowym), połączenia nie ma,
- z certyfikatem konta z CA labu, które ma w ACL prawo zapisu, publikacja przechodzi (kontrola pozytywna:
  odmowa wyżej nie bierze się z martwego brokera).
Że certyfikat cnc-1 nie publikuje w tematach cnc-2, sprawdza test_v1_acl.py::test_publikacja_tylko_wlasnych_tematow.

Uruchomienie: make v1-up-atak, potem make test-v1.
"""

import os
import subprocess
from pathlib import Path

import pytest

from pomocnicze.lab import KORZEN, Lab, wgraj_certyfikat

pytestmark = pytest.mark.pki

CA = "/mosquitto/certs/ca.crt"  # CA labu zamontowane w każdym kontenerze brokera
# usługa brokera, jego adres z SAN, konto z prawem zapisu i dozwolony temat
BROKERY = {
    "A14": ("broker-lokalny", "10.10.30.14", "cnc-1", "wood-tech/hala1/cnc-1/telemetria"),
    "A18": ("broker-idmz", "10.10.35.14", "most-a14", "wood-tech/hala1/cnc-1/telemetria"),
    "A09": ("chmura-mqtt", "203.0.113.10", "bramka", "wood-tech/chmura/hala1/cnc-1/telemetria"),
}


@pytest.fixture(scope="module")
def obce_pki(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """PKI spoza labu: to samo gen-certs.sh na katalogu tymczasowym daje inne CA i certyfikaty o tych samych CN."""
    katalog = tmp_path_factory.mktemp("obce-pki")
    subprocess.run(
        ["bash", str(KORZEN / "lab/v1/certs/gen-certs.sh")],
        env={**os.environ, "WT_CERTS_KATALOG": str(katalog)},
        check=True,
        capture_output=True,
    )
    return katalog / "klienci"


def publikuj(lab: Lab, usluga: str, adres: str, temat: str, *opcje: str) -> subprocess.CompletedProcess[str]:
    """mosquitto_pub (QoS 1) w kontenerze brokera, z dodatkowymi opcjami uwierzytelniania."""
    return lab.exec(
        usluga,
        "mosquitto_pub",
        "-h",
        adres,
        "-p",
        "8883",
        "--cafile",
        CA,
        *opcje,
        "-t",
        temat,
        "-q",
        "1",
        "-m",
        "mtls-test",
        timeout=30,
    )


@pytest.mark.parametrize("broker", sorted(BROKERY))
def test_broker_wymaga_certyfikatu_klienta_z_ca_labu(v1: Lab, obce_pki: Path, broker: str) -> None:
    usluga, adres, konto, temat = BROKERY[broker]

    cert, klucz = wgraj_certyfikat(v1, usluga, konto)
    dobry = publikuj(v1, usluga, adres, temat, "--cert", cert, "--key", klucz)
    assert dobry.returncode == 0, f"{broker}: certyfikat konta {konto} z CA labu odrzucony: {dobry.stderr.strip()}"

    bez_certyfikatu = publikuj(v1, usluga, adres, temat)
    assert bez_certyfikatu.returncode != 0, f"{broker}: połączenie bez certyfikatu klienta przeszło"

    samo_haslo = publikuj(v1, usluga, adres, temat, "-u", konto, "-P", "dowolne-haslo")
    assert samo_haslo.returncode != 0, f"{broker}: konto z hasłem bez certyfikatu przeszło"

    obcy_cert, obcy_klucz = wgraj_certyfikat(v1, usluga, konto, zrodlo=obce_pki, nazwa=f"obcy-{konto}")
    obcy = publikuj(v1, usluga, adres, temat, "--cert", obcy_cert, "--key", obcy_klucz)
    assert obcy.returncode != 0, f"{broker}: certyfikat {konto} spoza CA labu przeszedł"
