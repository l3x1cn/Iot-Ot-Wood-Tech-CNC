"""Lab v1: testy TLS/PKI lokalnego brokera MQTT (T10).

Od T10 lokalny broker A14 słucha tylko na 8883 z certyfikatem z własnego CA (jednostronny TLS). Od T11
broker wymaga też konta (allow_anonymous false), więc sonda loguje się kontem urządzenia (fixture
konto_mqtt). Sondę (sondy/mqtt_polaczenie.py) odpalamy w cad-stacji (strefa operacji Z4, ta sama podsieć co
broker), więc bez routingu między strefami: broker przyjmuje połączenie TLS zweryfikowane po naszym CA, a na
połączenie jawne nie odpowiada CONNACK. Sonda odróżnia wynik OK, ODMOWA, BRAK_CONNACK i FAIL, więc awaria
brokera albo sondy nie przechodzi jako „odrzucenie”.

Uruchomienie: make v1-up-atak, potem make test-v1.
"""

from collections.abc import Callable

import pytest

from pomocnicze.lab import Lab, polacz_mqtt

pytestmark = pytest.mark.pki

BROKER_LOKALNY = "10.10.30.14"
PORT_TLS = 8883


def test_broker_lokalny_przyjmuje_tls_z_konta(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """Broker A14 przyjmuje połączenie TLS po naszym CA zalogowane kontem urządzenia (telemetria po TLS)."""
    wynik = polacz_mqtt(v1, BROKER_LOKALNY, PORT_TLS, tls=True, konto=konto_mqtt("cnc-1"))
    assert wynik == "OK", f"broker nie przyjął połączenia TLS z kontem urządzenia: {wynik}"


def test_broker_lokalny_odrzuca_jawne_mqtt(v1: Lab, konto_mqtt: Callable[[str], tuple[str, str]]) -> None:
    """Na 8883 nie ma już jawnego MQTT: połączenie bez TLS nie kończy się CONNACK (koniec portu 1883)."""
    wynik = polacz_mqtt(v1, BROKER_LOKALNY, PORT_TLS, tls=False, konto=konto_mqtt("cnc-1"))
    assert wynik == "BRAK_CONNACK", f"jawne MQTT na 8883 nie powinno dostać CONNACK: {wynik}"
