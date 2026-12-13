"""Wiersz `telemetria` w logu symulatora (T44): okres z LOG_TELEMETRII_S, domyślnie wyłączony."""

import json

import pytest

from wtsim import wspolne

STAN = {"cnc": "cnc-1", "sha256": "ab" * 32, "prad_A": 5.5, "obroty_rpm": 18000.0}


def wiersze(capsys: pytest.CaptureFixture[str]) -> list[dict]:
    return [json.loads(linia) for linia in capsys.readouterr().out.splitlines()]


def test_domyslnie_bez_wierszy_telemetrii(monkeypatch, capsys):
    monkeypatch.setattr(wspolne, "LOG_TELEMETRII_S", 0)
    for sekunda in range(10):
        wspolne.log_telemetrii("cnc-1", sekunda, STAN)
    assert wiersze(capsys) == []


def test_wiersz_co_okres_bez_pominietych_pol(monkeypatch, capsys):
    monkeypatch.setattr(wspolne, "LOG_TELEMETRII_S", 2)
    for sekunda in range(1, 11):
        wspolne.log_telemetrii("cnc-1", sekunda, STAN, pomin=("cnc", "sha256"))
    zapisane = wiersze(capsys)
    assert len(zapisane) == 5
    for wiersz in zapisane:
        assert wiersz["zrodlo"] == "cnc-1"
        assert wiersz["zdarzenie"] == "telemetria"
        assert wiersz["prad_A"] == 5.5
        assert "sha256" not in wiersz
        assert "cnc" not in wiersz
