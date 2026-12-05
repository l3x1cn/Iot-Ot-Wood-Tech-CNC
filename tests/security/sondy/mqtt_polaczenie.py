"""Sonda połączenia MQTT: `mqtt_polaczenie.py <host> <port> <tak|nie> <cert|-> <klucz|-> [<użytkownik> <hasło>]`.

Skrypt idzie na stdin kontenera z paho (cad-stacja: python - …). `tak` włącza TLS z CA labu (/certs/ca.crt),
a certyfikat i klucz klienta (ścieżki w kontenerze, `-` gdy brak) dają wzajemne uwierzytelnianie (T25).
Wypisuje jeden wiersz: OK (CONNACK 0), ODMOWA (CONNACK z kodem błędu: broker odpowiedział i odmówił),
BRAK_CONNACK (broker nie odpowiedział w 6 s, np. jawny MQTT na porcie TLS) albo FAIL <błąd> (nie udało
się nawet nawiązać połączenia), żeby odmowę odróżnić od awarii sondy albo brokera.
"""

import sys
import time

import paho.mqtt.client as mqtt

CA = "/certs/ca.crt"
LIMIT_CONNACK = 6.0


def sprawdz(
    host: str, port: int, tls: bool, cert: str | None, klucz: str | None, uzytkownik: str | None, haslo: str | None
) -> str:
    stan: dict[str, bool] = {}

    def po_connack(_klient: mqtt.Client, _userdata: object, _flagi: object, kod: object, _wlasciwosci: object) -> None:
        stan["ok"] = kod == 0

    klient = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="sonda-polaczenia")
    if tls:
        klient.tls_set(ca_certs=CA, certfile=cert, keyfile=klucz)
    if uzytkownik is not None:
        klient.username_pw_set(uzytkownik, haslo)
    klient.on_connect = po_connack
    try:
        klient.connect(host, port, keepalive=10)
    except (OSError, ValueError) as blad:
        return f"FAIL {blad}"

    klient.loop_start()
    koniec = time.monotonic() + LIMIT_CONNACK
    while "ok" not in stan and time.monotonic() < koniec:
        time.sleep(0.05)
    klient.loop_stop()
    klient.disconnect()
    if "ok" not in stan:
        return "BRAK_CONNACK"

    return "OK" if stan["ok"] else "ODMOWA"


if __name__ == "__main__":
    cert, klucz = (None if wartosc == "-" else wartosc for wartosc in sys.argv[4:6])
    konto = sys.argv[6:8]
    print(
        sprawdz(
            sys.argv[1],
            int(sys.argv[2]),
            sys.argv[3] == "tak",
            cert,
            klucz,
            konto[0] if konto else None,
            konto[1] if len(konto) > 1 else None,
        )
    )
