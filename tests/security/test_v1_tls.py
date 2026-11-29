"""Lab v1: testy TLS/PKI lokalnego brokera MQTT (T10).

Od T10 lokalny broker A14 słucha tylko na 8883 z certyfikatem serwerowym z własnego CA (jednostronny
TLS). Sprawdzamy to z kontenera w tej samej strefie operacji (cad-stacja, Z4), więc bez routingu między
strefami: broker przyjmuje połączenie TLS zweryfikowane po naszym CA, a nie przyjmuje połączenia jawnego.

Uruchomienie: make v1-up-atak, potem make test-pki.
"""

import textwrap

import pytest

pytestmark = pytest.mark.pki

BROKER_LOKALNY = "10.10.30.14"
PORT_TLS = 8883


def _sonda(tls: bool) -> str:
    """Skrypt sondy dla `python -c`: klient paho łączy się z brokerem i wypisuje OK po CONNACK."""
    ustaw_tls = "k.tls_set(ca_certs='/certs/ca.crt')" if tls else "pass"
    return textwrap.dedent(f"""
        import paho.mqtt.client as mqtt, time
        stan = {{'ok': False}}
        k = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='sonda')
        {ustaw_tls}
        def on_connect(c, u, f, rc, p):
            stan['ok'] = (rc == 0)
        k.on_connect = on_connect
        try:
            k.connect('{BROKER_LOKALNY}', {PORT_TLS}, keepalive=10)
            k.loop_start()
            for _ in range(50):
                if stan['ok']:
                    break
                time.sleep(0.1)
            k.loop_stop()
        except Exception as blad:
            print('FAIL', blad)
        else:
            print('OK' if stan['ok'] else 'FAIL')
    """)


def test_broker_lokalny_przyjmuje_tls_z_naszego_ca(v1):
    """Broker A14 przyjmuje połączenie TLS zweryfikowane po naszym CA — kanał telemetrii działa po TLS."""
    wynik = v1.exec("cad-stacja", "python", "-c", _sonda(tls=True), timeout=30)
    assert "OK" in wynik.stdout, f"broker nie przyjął połączenia TLS po naszym CA: {wynik.stdout} {wynik.stderr}"


def test_broker_lokalny_odrzuca_jawne_mqtt(v1):
    """Na 8883 nie ma już jawnego MQTT: połączenie bez TLS nie kończy się CONNACK (koniec portu 1883)."""
    wynik = v1.exec("cad-stacja", "python", "-c", _sonda(tls=False), timeout=30)
    assert "OK" not in wynik.stdout, "broker przyjął jawne (nieszyfrowane) połączenie MQTT na 8883"
