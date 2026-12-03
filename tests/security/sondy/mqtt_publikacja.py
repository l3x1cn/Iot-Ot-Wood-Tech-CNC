"""Sonda publikacji MQTT: `mqtt_publikacja.py <host> <port> <temat> <treść>`.

Skrypt idzie na stdin kontenera symulatora z paho (np. cnc-2: python - …) i publikuje kontem tego urządzenia
(MQTT_USER/MQTT_PASSWORD ze środowiska kontenera) po TLS z CA labu (/certs/ca.crt), QoS 1. Wypisuje jeden wiersz:
OK (broker potwierdził publikację PUBACK), ODMOWA (CONNACK z błędem), BRAK_PUBACK albo FAIL <błąd>.

OK nie znaczy, że wiadomość dotarła: mosquitto przy MQTT 3.1.1 potwierdza także publikację odrzuconą przez ACL
i po cichu ją porzuca. Test sprawdza więc skutek u odbiorcy (log obrabiarki), a OK służy za dowód, że konto
połączyło się i wysłało komendę.
"""

import os
import sys
import time

import paho.mqtt.client as mqtt

CA = "/certs/ca.crt"
LIMIT = 10.0


def opublikuj(host: str, port: int, temat: str, tresc: str) -> str:
    stan: dict[str, bool] = {}

    def po_connack(_klient: mqtt.Client, _userdata: object, _flagi: object, kod: object, _wlasciwosci: object) -> None:
        stan["ok"] = kod == 0

    klient = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sonda-publikacji-{os.getpid()}")
    klient.tls_set(ca_certs=CA)
    klient.username_pw_set(os.environ.get("MQTT_USER"), os.environ.get("MQTT_PASSWORD"))
    klient.on_connect = po_connack
    try:
        klient.connect(host, port, keepalive=10)
    except (OSError, ValueError) as blad:
        return f"FAIL {blad}"

    klient.loop_start()
    try:
        koniec = time.monotonic() + LIMIT
        while "ok" not in stan and time.monotonic() < koniec:
            time.sleep(0.05)
        if not stan.get("ok"):
            return "ODMOWA" if "ok" in stan else "FAIL brak CONNACK"
        info = klient.publish(temat, tresc, qos=1)
        info.wait_for_publish(timeout=LIMIT)

        return "OK" if info.is_published() else "BRAK_PUBACK"
    finally:
        klient.disconnect()
        klient.loop_stop()


if __name__ == "__main__":
    print(opublikuj(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]))
