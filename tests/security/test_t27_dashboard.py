"""T27: dashboard bezpieczeństwa (lab/monitoring) na działającym labie v1.

Dashboard (Loki, Alloy, Grafana) to osobny projekt compose poza strefami labu: Alloy czyta pliki logów kontenerów
z hosta, więc zdarzenia trafiają do Loki bez żadnego połączenia ze strefami OT. Test wywołuje trzy rodzaje zdarzeń
i sprawdza, że zapytania paneli dashboardu (te same wyrażenia LogQL co w pliku dashboardu) je zwracają:

* `program_odrzucony`: `atakujacy-z1` wysyła na cnc-1 program bez podpisu (KO11),
* odrzucenia zapory: `atakujacy-z1` próbuje połączyć się z PLC na 502 i fw-ot gubi pakiety (licznik reguły drop,
  który zapora wypisuje co 15 s),
* alarm detektora: powtórka logu UART ESP32 z T21 (`make t27-esp32`).

Do tego: z kontenera Grafany nie ma drogi do stref OT, a ze strefy OT do dashboardu.

Uruchomienie: make v1-up-atak t27-up, potem make test-dashboard (albo make test-v1).
"""

import json
import subprocess
import time
import urllib.parse
import urllib.request

import pytest

from pomocnicze.lab import KORZEN, PROGRAM, Lab, czekaj_az, polacz_tcp

pytestmark = pytest.mark.dashboard

LOKI = "http://127.0.0.1:3100"
DASHBOARD = KORZEN / "lab/monitoring/grafana/dashboards/bezpieczenstwo.json"
PRACA = KORZEN / "lab/monitoring/grafana/dashboards/praca.json"
MONITORING = ["docker", "compose", "-f", str(KORZEN / "lab/monitoring/compose.yaml")]
LOKI_W_SIECI = "192.168.250.10"
CNC_1 = "10.10.11.11"
PLC = "10.10.12.21"
A14 = "10.10.30.14"


def zapytania_paneli() -> dict[str, str]:
    """Tytuł panelu stat → wyrażenie LogQL (z pliku dashboardu, więc test sprawdza to, co widzi operator)."""
    panele = json.loads(DASHBOARD.read_text(encoding="utf-8"))["panels"]
    return {p["title"]: p["targets"][0]["expr"] for p in panele if p["type"] == "stat"}


def wartosc(wyrazenie: str) -> float:
    """Suma wyników zapytania instant w Loki (0, gdy brak serii)."""
    adres = f"{LOKI}/loki/api/v1/query?" + urllib.parse.urlencode({"query": wyrazenie})
    with urllib.request.urlopen(adres, timeout=10) as odpowiedz:
        dane = json.load(odpowiedz)
    assert dane["status"] == "success", dane
    return sum(float(seria["value"][1]) for seria in dane["data"]["result"])


def panel(fragment: str) -> str:
    (wyrazenie,) = [w for tytul, w in zapytania_paneli().items() if fragment in tytul]
    return wyrazenie


@pytest.fixture(scope="module")
def loki() -> None:
    try:
        with urllib.request.urlopen(f"{LOKI}/ready", timeout=5) as odpowiedz:
            gotowe = odpowiedz.status == 200
    except OSError:
        gotowe = False
    if not gotowe:
        pytest.fail("dashboard nie działa: najpierw make t27-up")


def test_dashboard_pokazuje_program_odrzucony(v1: Lab, loki: None) -> None:
    wyrazenie = panel("Odrzucone programy")
    przed = wartosc(wyrazenie)
    wysylka = v1.exec(
        "atakujacy-z1",
        "curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}", "-m", "10", "-X", "POST",
        "-H", "X-Program: blat-stolu.nc", "--data-binary", "@-", f"https://{CNC_1}:8443/program",
        wejscie=PROGRAM.read_text(encoding="utf-8"),
    )  # fmt: skip
    assert wysylka.stdout.strip() == "403", f"cnc-1 nie odrzucił programu bez podpisu: {wysylka.stdout!r}"
    czekaj_az(
        lambda: wartosc(wyrazenie) > przed,
        limit=60,
        okres=3,
        opis="panel „Odrzucone programy” nie pokazał nowego program_odrzucony",
    )


def test_dashboard_pokazuje_odrzucenia_zapory(v1: Lab, loki: None) -> None:
    wyrazenie = panel("Odrzucenia zapór")
    przed = wartosc(wyrazenie)
    assert polacz_tcp(v1, "atakujacy-z1", PLC, 502) == "TIMEOUT"
    czekaj_az(
        lambda: wartosc(wyrazenie) > przed,
        limit=60,
        okres=3,
        opis="panel „Odrzucenia zapór” nie pokazał odrzuconych pakietów fw-ot",
    )


def test_dashboard_pokazuje_alarmy_esp32(v1: Lab, loki: None) -> None:
    wyrazenie = panel("Alarmy detektora")
    przed = wartosc(wyrazenie)
    powtorka = subprocess.run(["make", "t27-esp32"], cwd=KORZEN, capture_output=True, text=True, timeout=120)
    assert powtorka.returncode == 0, powtorka.stdout + powtorka.stderr
    alarmy = sum(
        1 for w in (KORZEN / "evidence/etap-5/t21-uart.log").read_text().splitlines() if w.startswith("ALARM ")
    )
    czekaj_az(
        lambda: wartosc(wyrazenie) >= przed + alarmy,
        limit=60,
        okres=3,
        opis=f"panel „Alarmy detektora” nie pokazał {alarmy} alarmów z logu UART T21",
    )


def test_dashboard_nie_ma_drogi_do_ot(v1: Lab, loki: None) -> None:
    """Z kontenera Grafany połączenie z A14 i PLC się nie udaje (sieć monitoring nie ma trasy do stref labu)."""
    for host, port in ((A14, 8883), (PLC, 502)):
        wynik = subprocess.run(
            [*MONITORING, "exec", "-T", "grafana", "wget", "-q", "-T", "5", "-O", "/dev/null", f"http://{host}:{port}"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert wynik.returncode != 0, f"Grafana połączyła się z {host}:{port}"
    kontrola = subprocess.run(
        [*MONITORING, "exec", "-T", "grafana", "wget", "-q", "-O", "/dev/null", "http://loki:3100/ready"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert kontrola.returncode == 0, f"Grafana nie widzi Loki w swojej sieci (kontrola): {kontrola.stderr}"


def test_ot_nie_ma_drogi_do_dashboardu(v1: Lab, loki: None) -> None:
    """Z obrabiarki w Z1 Loki dashboardu jest nieosiągalny: zdarzenia nie płyną siecią z OT."""
    wynik = polacz_tcp(v1, "cnc-1", LOKI_W_SIECI, 3100, python="python")
    assert wynik in {"TIMEOUT", "NIEOSIAGALNY"}, f"z cnc-1 jest droga do Loki: {wynik}"


def serie(wyrazenie: str) -> dict[str, float]:
    """Wynik zapytania instant w Loki: usługa (albo pusty napis) → wartość."""
    adres = f"{LOKI}/loki/api/v1/query?" + urllib.parse.urlencode({"query": wyrazenie})
    with urllib.request.urlopen(adres, timeout=10) as odpowiedz:
        dane = json.load(odpowiedz)
    assert dane["status"] == "success", dane
    return {seria["metric"].get("usluga", ""): float(seria["value"][1]) for seria in dane["data"]["result"]}


def test_dashboard_pracy_ma_dane_w_zwyklej_pracy(v1: Lab, loki: None) -> None:
    """T44: bez żadnego ataku panele dashboardu pracy mają dane: prąd obu obrabiarek, pył i aktywne usługi."""
    panele = {p["title"]: p for p in json.loads(PRACA.read_text(encoding="utf-8"))["panels"]}

    def wyrazenie(tytul: str) -> str:
        return panele[tytul]["targets"][0]["expr"]

    prad: dict[str, float] = {}
    for _ in range(30):
        prad = serie(wyrazenie("Prąd wrzeciona teraz"))
        if set(prad) == {"cnc-1", "cnc-2"}:
            break
        time.sleep(2)
    assert set(prad) == {"cnc-1", "cnc-2"}, f"brak telemetrii obrabiarek w Loki: {prad}"
    assert all(wartosc > 0 for wartosc in prad.values())

    assert wartosc(wyrazenie("Stężenie pyłu teraz")) > 0
    assert wartosc(wyrazenie("Usługi labu z logami (5 min)")) >= 5
    aktywne = serie(wyrazenie("Aktywność usług (wiersze logów, 5 min)"))
    assert {"cnc-1", "cnc-2", "plc-odpylanie", "cad-stacja"} <= set(aktywne)
    na_minute = serie('sum by (usluga) (count_over_time({projekt="wt-v1"} |= "\\"telemetria\\"" [1m]))')
    assert {"cnc-1", "cnc-2", "plc-odpylanie"} <= set(na_minute)
    # Dashboard jest stroną startową Grafany i ma oba widoki.
    with urllib.request.urlopen("http://127.0.0.1:3000/api/search?type=dash-db", timeout=10) as odpowiedz:
        uidy = {d["uid"] for d in json.load(odpowiedz)}
    assert {"wt-praca", "wt-bezpieczenstwo"} <= uidy
