"""Lab v1: testy TLS/PKI lokalnego brokera MQTT (T10).

Od T10 lokalny broker A14 słucha tylko na 8883 z certyfikatem z własnego CA (jednostronny TLS). Od T11
broker wymaga też konta (allow_anonymous false), więc sonda loguje się kontem urządzenia (fixture
konto_mqtt). Sondę odpalamy w cad-stacji (strefa operacji Z4, ta sama podsieć co broker), więc bez
routingu między strefami: broker przyjmuje połączenie TLS zweryfikowane po naszym CA, a nie przyjmuje
połączenia jawnego.

Uruchomienie: make v1-up-atak, potem make test-pki.
"""

import textwrap

import pytest

pytestmark = pytest.mark.pki

BROKER_LOKALNY = "10.10.30.14"
PORT_TLS = 8883


def _sonda(tls: bool) -> str:
    """Skrypt sondy dla `python -c` (konto z argv): łączy się z brokerem i wypisuje OK po CONNACK."""
    ustaw_tls = "k.tls_set(ca_certs='/certs/ca.crt')" if tls else "pass"
    return textwrap.dedent(f"""
        import paho.mqtt.client as mqtt, time, sys
        stan = {{'ok': False, 'gotowe': False}}
        k = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='sonda')
        {ustaw_tls}
        if len(sys.argv) > 2:
            k.username_pw_set(sys.argv[1], sys.argv[2])
        def on_connect(c, u, f, rc, p):
            stan['ok'] = (rc == 0); stan['gotowe'] = True
        k.on_connect = on_connect
        try:
            k.connect('{BROKER_LOKALNY}', {PORT_TLS}, keepalive=10)
            k.loop_start()
            for _ in range(60):
                if stan['gotowe']:
                    break
                time.sleep(0.1)
            k.loop_stop()
        except Exception as blad:
            print('FAIL', blad)
        else:
            print('OK' if stan['ok'] else 'ODMOWA')
    """)


def test_broker_lokalny_przyjmuje_tls_z_konta(v1, konto_mqtt):
    """Broker A14 przyjmuje połączenie TLS po naszym CA zalogowane kontem urządzenia (telemetria po TLS)."""
    user, haslo = konto_mqtt("cnc-1")
    wynik = v1.exec("cad-stacja", "python", "-c", _sonda(tls=True), user, haslo, timeout=30)
    assert "OK" in wynik.stdout, f"broker nie przyjął połączenia TLS z kontem urządzenia: {wynik.stdout} {wynik.stderr}"


def test_broker_lokalny_odrzuca_jawne_mqtt(v1, konto_mqtt):
    """Na 8883 nie ma już jawnego MQTT: połączenie bez TLS nie kończy się CONNACK (koniec portu 1883)."""
    user, haslo = konto_mqtt("cnc-1")
    wynik = v1.exec("cad-stacja", "python", "-c", _sonda(tls=False), user, haslo, timeout=30)
    assert "OK" not in wynik.stdout, "broker przyjął jawne (nieszyfrowane) połączenie MQTT na 8883"
