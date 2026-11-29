"""Lab v1: testy kont i ACL brokera MQTT A14 (T11).

Od T11 lokalny broker wymaga konta (allow_anonymous false) i wymusza ACL: każde urządzenie publikuje
i czyta tylko swoje tematy, a bramka A15 (T12) tylko czyta. Mosquitto egzekwuje ACL odczytu przy
dostarczaniu wiadomości (subskrypcja zawsze się udaje), więc ACL sprawdzamy end-to-end: publikujemy
jednym kontem i patrzymy, czy drugie konto dostaje wiadomość.

Sondy odpalamy w cad-stacji (strefa operacji Z4, ta sama podsieć co broker), więc bez routingu między
strefami. Hasła kont czytamy z wygenerowanych plików sekretu (fixture konto_mqtt).

Uruchomienie: make v1-up-atak, potem make test-acl.
"""

import textwrap

import pytest

pytestmark = pytest.mark.acl

BROKER = "10.10.30.14"

# Sonda połączenia: łączy się po TLS (opcjonalnie z kontem z argv) i wypisuje OK po CONNACK albo ODMOWA.
_POLACZENIE = textwrap.dedent("""
    import paho.mqtt.client as mqtt, time, sys
    user = sys.argv[1] if len(sys.argv) > 1 else ''
    pw = sys.argv[2] if len(sys.argv) > 2 else ''
    stan = {'ok': False, 'gotowe': False}
    k = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='konto-sonda')
    k.tls_set(ca_certs='/certs/ca.crt')
    if user:
        k.username_pw_set(user, pw)
    def on_con(c, u, f, rc, p):
        stan['ok'] = (rc == 0); stan['gotowe'] = True
    k.on_connect = on_con
    try:
        k.connect('10.10.30.14', 8883, 10); k.loop_start()
        for _ in range(60):
            if stan['gotowe']: break
            time.sleep(0.05)
        k.loop_stop()
    except Exception as e:
        print('FAIL', e)
    else:
        print('OK' if stan['ok'] else 'ODMOWA')
""")

# Sonda dostarczenia: subskrybent (argv 1-2) i wydawca (argv 3-4) na temacie (argv 5). Po CONNACK wydawcy
# publikuje raz; wypisuje RECEIVED, jeśli subskrybent dostał wiadomość, inaczej BLOCKED (ACL zapisu/odczytu).
_DOSTARCZENIE = textwrap.dedent("""
    import paho.mqtt.client as mqtt, time, sys, os
    su, sp, pu, pp, temat = sys.argv[1:6]
    got = {'v': False}; subd = {'v': False}; pcon = {'v': False}
    marker = f'ACL-PROBE-{os.getpid()}-{time.time_ns()}'.encode()
    s = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='sub')
    s.tls_set(ca_certs='/certs/ca.crt'); s.username_pw_set(su, sp)
    def on_msg(c, u, m):
        if m.payload == marker: got['v'] = True
    def on_sub(c, u, mid, rc, p): subd['v'] = True
    def on_con_s(c, u, f, rc, p): c.subscribe(temat, qos=1)
    s.on_message = on_msg; s.on_subscribe = on_sub; s.on_connect = on_con_s
    s.connect('10.10.30.14', 8883, 20); s.loop_start()
    for _ in range(100):
        if subd['v']: break
        time.sleep(0.05)
    p = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='pub')
    p.tls_set(ca_certs='/certs/ca.crt'); p.username_pw_set(pu, pp)
    def on_con_p(c, u, f, rc, p2): pcon['v'] = (rc == 0)
    p.on_connect = on_con_p
    p.connect('10.10.30.14', 8883, 20); p.loop_start()
    for _ in range(100):
        if pcon['v']: break
        time.sleep(0.05)
    p.publish(temat, marker, qos=1).wait_for_publish(5)
    for _ in range(60):
        if got['v']: break
        time.sleep(0.05)
    s.loop_stop(); p.loop_stop()
    print('RECEIVED' if got['v'] else 'BLOCKED')
""")


def _dostarcz(lab, sub, pub, temat):
    su, sp = sub
    pu, pp = pub
    return lab.exec("cad-stacja", "python", "-c", _DOSTARCZENIE, su, sp, pu, pp, temat, timeout=40).stdout


def test_broker_odrzuca_anonimowe(v1):
    """allow_anonymous false: połączenie bez konta (po TLS) jest odrzucane."""
    wynik = v1.exec("cad-stacja", "python", "-c", _POLACZENIE, timeout=30)
    assert "OK" not in wynik.stdout, f"broker przyjął połączenie anonimowe: {wynik.stdout} {wynik.stderr}"


def test_broker_odrzuca_zle_haslo(v1, konto_mqtt):
    """Konto urządzenia z błędnym hasłem jest odrzucane."""
    user, _ = konto_mqtt("cnc-1")
    wynik = v1.exec("cad-stacja", "python", "-c", _POLACZENIE, user, "zle-haslo", timeout=30)
    assert "OK" not in wynik.stdout, f"broker przyjął konto z błędnym hasłem: {wynik.stdout} {wynik.stderr}"


def test_publikacja_tylko_wlasnych_tematow(v1, konto_mqtt):
    """ACL zapisu: cnc-1 publikuje własną telemetrię, ale nie telemetrię cnc-2."""
    cnc1, bramka = konto_mqtt("cnc-1"), konto_mqtt("bramka")
    wlasny = _dostarcz(v1, bramka, cnc1, "wood-tech/hala1/cnc-1/telemetria")
    obcy = _dostarcz(v1, bramka, cnc1, "wood-tech/hala1/cnc-2/telemetria")
    assert "RECEIVED" in wlasny, f"cnc-1 nie opublikował własnej telemetrii: {wlasny}"
    assert "BLOCKED" in obcy, f"cnc-1 opublikował telemetrię cnc-2 — ACL zapisu nie działa: {obcy}"


def test_odczyt_tylko_wlasnych_tematow(v1, konto_mqtt):
    """ACL odczytu: telemetrię cnc-2 czyta bramka, ale nie czyta jej cnc-1."""
    cnc1, cnc2, bramka = konto_mqtt("cnc-1"), konto_mqtt("cnc-2"), konto_mqtt("bramka")
    do_bramki = _dostarcz(v1, bramka, cnc2, "wood-tech/hala1/cnc-2/telemetria")
    do_cnc1 = _dostarcz(v1, cnc1, cnc2, "wood-tech/hala1/cnc-2/telemetria")
    assert "RECEIVED" in do_bramki, f"bramka nie odebrała telemetrii cnc-2: {do_bramki}"
    assert "BLOCKED" in do_cnc1, f"cnc-1 odczytał telemetrię cnc-2 — ACL odczytu nie działa: {do_cnc1}"
