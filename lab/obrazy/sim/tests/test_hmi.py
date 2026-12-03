"""Testy jednostkowe panelu HMI A10 (T35): kontrola poleceń operatora i Modbus na serwerze PLC (localhost)."""

import asyncio
import socket
import threading
import time
from collections.abc import Iterator

import pytest
from pymodbus.client import ModbusTcpClient
from pymodbus.server import ModbusTcpServer

from wtsim import hmi
from wtsim.plc import CEWKI, REJESTRY, urzadzenie

# Pętla zdarzeń serwera PLC z fixture `plc` (pamięć serwera czytamy na jego własnej pętli).
PETLE: dict[int, asyncio.AbstractEventLoop] = {}


def wolny_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def plc(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModbusTcpServer]:
    """Serwer PLC z wtsim.plc na własnej pętli w osobnym wątku; panel łączy się z nim jak z A03."""
    port = wolny_port()
    petla = asyncio.new_event_loop()
    gotowy = threading.Event()
    serwery: list[ModbusTcpServer] = []

    async def uruchom() -> None:
        # Serwer pymodbus trzeba utworzyć na pętli, na której działa.
        serwer = ModbusTcpServer(urzadzenie(), address=("127.0.0.1", port))
        serwery.append(serwer)
        gotowy.set()
        await serwer.serve_forever()

    watek = threading.Thread(target=petla.run_until_complete, args=(uruchom(),), daemon=True)
    watek.start()
    assert gotowy.wait(timeout=5), "serwer PLC nie wystartował"
    (serwer,) = serwery
    PETLE[id(serwer)] = petla
    monkeypatch.setattr(hmi, "PLC_HOST", "127.0.0.1")
    monkeypatch.setattr(hmi, "PLC_PORT", port)
    klient = ModbusTcpClient("127.0.0.1", port=port, timeout=3)
    for _ in range(50):
        if klient.connect():
            break
        time.sleep(0.05)
    klient.close()
    try:
        yield serwer
    finally:
        asyncio.run_coroutine_threadsafe(serwer.shutdown(), petla).result(timeout=5)
        watek.join(timeout=5)
        PETLE.pop(id(serwer), None)


@pytest.mark.parametrize(("cnc", "komenda"), [("cnc-1", "stop"), ("cnc-2", " START ")])
def test_komenda_operatora_poprawna(cnc: str, komenda: str) -> None:
    assert hmi.sprawdz_komende(cnc, komenda) == (cnc, komenda.strip().upper())


@pytest.mark.parametrize(
    ("cnc", "komenda"),
    [("cnc-1", "RESET"), ("cnc-1", ""), ("plc-odpylanie", "STOP"), ("cnc-1/../cnc-2", "STOP"), ("+", "STOP")],
)
def test_komenda_spoza_listy_odrzucona(cnc: str, komenda: str) -> None:
    """Panel nie wysyła komend spoza START/STOP ani do tematów innych niż `cnc-N` (żadnych znaków `+`, `#`, `/`)."""
    with pytest.raises(hmi.BladPolecenia):
        hmi.sprawdz_komende(cnc, komenda)


def test_temat_komendy() -> None:
    assert hmi.temat_komendy("cnc-1") == "wood-tech/hala1/cnc-1/komenda"


@pytest.mark.parametrize(("numer", "wartosc"), [("2", "1"), ("0", "2"), ("-1", "0"), ("x", "1")])
def test_cewka_spoza_mapy_odrzucona(numer: str, wartosc: str) -> None:
    with pytest.raises(hmi.BladPolecenia):
        hmi.sprawdz_cewke(numer, wartosc)


@pytest.mark.parametrize(
    "argv", [["komenda", "cnc-1"], ["komenda", "cnc-1", "RESET"], ["cewka", "5", "1"], ["restart"]], ids=str
)
def test_bledne_polecenie_kod_2_bez_polaczenia(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    """Błędne polecenie kończy się kodem 2 i instrukcją użycia, zanim panel połączy się z brokerem albo PLC."""
    assert hmi.main(argv) == 2
    assert "użycie" in capsys.readouterr().err


def test_zapis_cewki_zmienia_pamiec_plc(plc: ModbusTcpServer) -> None:
    """Operator zamyka przepustnicę i otwiera ją z powrotem; proces PLC widzi to w swojej pamięci."""
    assert hmi.main(["cewka", "1", "0"]) == 0
    assert pamiec_plc(plc)[:2] == [True, False]
    assert hmi.main(["cewka", "1", "1"]) == 0
    assert pamiec_plc(plc)[:2] == [True, True]


def test_podglad_plc_czyta_cewki_i_rejestry(plc: ModbusTcpServer) -> None:
    wykonaj(plc, plc.context.async_setValues(0, REJESTRY, 0, [2900, 1514, 52]))
    klient = ModbusTcpClient(hmi.PLC_HOST, port=hmi.PLC_PORT, timeout=3)
    assert klient.connect()
    try:
        stan = hmi.podglad_plc(klient)
    finally:
        klient.close()

    assert stan == {
        "wentylator": True,
        "przepustnica": True,
        "obroty_rpm": 2900,
        "podcisnienie_Pa": 1514,
        "pyl_mg_m3": 5.2,
    }


def test_brak_plc_kod_2(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Bez drogi do PLC (w `v1` z każdej strefy poza Z3) zapis kończy się kodem 2 i `BRAK_POLACZENIA`."""
    monkeypatch.setattr(hmi, "PLC_HOST", "127.0.0.1")
    monkeypatch.setattr(hmi, "PLC_PORT", wolny_port())
    monkeypatch.setattr(hmi, "LIMIT", 0.5)

    assert hmi.main(["cewka", "0", "0"]) == 2
    assert "BRAK_POLACZENIA" in capsys.readouterr().out


# --- pomocnicze: pamięć serwera PLC działającego w wątku fixture `plc` ---------------------------------------


def wykonaj(serwer: ModbusTcpServer, korutyna):
    """Korutyna na pętli serwera (pamięć PLC nie jest bezpieczna między pętlami)."""
    return asyncio.run_coroutine_threadsafe(korutyna, PETLE[id(serwer)]).result(timeout=5)


def pamiec_plc(serwer: ModbusTcpServer) -> list[bool]:
    return list(wykonaj(serwer, serwer.context.async_getValues(0, CEWKI, 0, 2)))
