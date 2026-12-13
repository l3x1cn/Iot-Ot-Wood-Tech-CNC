"""Dashboard bezpieczeństwa (T27) nie może mieć drogi do OT, a jego widok musi obejmować zdarzenia z kryteriów T27.

Test czyta lab/monitoring/compose.yaml, konfigurację Alloy, plik dashboardu Grafany, lab/v1/compose.yaml
i reguły zapór v1. Pilnuje, żeby:
- dashboard był osobnym projektem compose bez wspólnej sieci z labem v1, a jego podsieć nie leżała w żadnej strefie,
- żadna reguła zapór (fw-ot, fw-it) nie wskazywała podsieci dashboardu, czyli fw-ot nie miał reguły otwierającej
  połączenie ze strefy dashboardu do OT (kryterium T27),
- dashboard nie miał dostępu do API Dockera (docker.sock), a pliki logów hosta czytał tylko do odczytu,
- każda usługa labu v1 pisała logi json-file z etykietami compose, z których Alloy bierze nazwę usługi,
- widok obejmował `program_odrzucony`, odrzucenia zapór i alarmy ESP32 z ostatniej godziny,
- obrazy dashboardu były przypięte skrótem sha256,
- zapory wypisywały licznik odrzuceń w formacie, którego szuka panel,
- dashboard pracy zakładu (T44) był stroną startową, czytał pola, które symulatory naprawdę zapisują w wierszu
  `telemetria`, a lab v1 ten wiersz włączał,
- `make up` stawiał lab v1 razem z dashboardem.
"""

import ipaddress
import json
import re

import pytest
import yaml

from pomocnicze.markdown import KORZEN, tabela

MONITORING = yaml.safe_load((KORZEN / "lab/monitoring/compose.yaml").read_text(encoding="utf-8"))
V1 = yaml.safe_load((KORZEN / "lab/v1/compose.yaml").read_text(encoding="utf-8"))
ALLOY = (KORZEN / "lab/monitoring/alloy/config.alloy").read_text(encoding="utf-8")
DASHBOARD = json.loads((KORZEN / "lab/monitoring/grafana/dashboards/bezpieczenstwo.json").read_text(encoding="utf-8"))
STREFY = tabela(KORZEN / "docs/architektura/strefy-i-conduity.md", "## Strefy")
ROUTER = (KORZEN / "lab/obrazy/router/start.sh").read_text(encoding="utf-8")
KATALOG_DASHBOARDOW = KORZEN / "lab/monitoring/grafana/dashboards"
PRACA = json.loads((KATALOG_DASHBOARDOW / "praca.json").read_text(encoding="utf-8"))
MAKEFILE = (KORZEN / "Makefile").read_text(encoding="utf-8")
SYMULATORY = {
    "cnc": (KORZEN / "lab/obrazy/sim/wtsim/cnc.py").read_text(encoding="utf-8"),
    "plc": (KORZEN / "lab/obrazy/sim/wtsim/plc.py").read_text(encoding="utf-8"),
}
LOGI_DOCKERA = "/var/lib/docker/containers"

SIEC_DASHBOARDU = MONITORING["networks"]["monitoring"]["ipam"]["config"]
PODSIECI_DASHBOARDU = [ipaddress.ip_network(s["subnet"]) for s in SIEC_DASHBOARDU]
ETYKIETY = {"com.docker.compose.service", "com.docker.compose.project"}


def test_osobny_projekt_bez_wspolnej_sieci_z_labem():
    assert MONITORING["name"] != V1["name"]
    assert set(MONITORING["networks"]).isdisjoint(V1["networks"])
    for usluga in MONITORING["services"].values():
        assert "network_mode" not in usluga
        assert set(usluga["networks"]) <= set(MONITORING["networks"])


@pytest.mark.parametrize("strefa", STREFY, ids=lambda s: s["ID"])
def test_podsiec_dashboardu_poza_strefami(strefa):
    siec = ipaddress.ip_network(strefa["Sieć v1"])
    assert all(not siec.overlaps(p) for p in PODSIECI_DASHBOARDU), f"{strefa['ID']} nachodzi na sieć dashboardu"


@pytest.mark.parametrize("zapora", ["fw-ot", "fw-it"])
def test_zapory_nie_maja_regul_dla_dashboardu(zapora):
    reguly = (KORZEN / "lab/v1" / zapora / "nftables.nft").read_text(encoding="utf-8")
    for adres in re.findall(r"\b\d+\.\d+\.\d+\.\d+(?:/\d+)?\b", reguly):
        siec = ipaddress.ip_network(adres, strict=False)
        assert all(not siec.overlaps(p) for p in PODSIECI_DASHBOARDU), f"{zapora}: reguła z adresem dashboardu {adres}"


def test_brak_api_dockera_i_logi_tylko_do_odczytu():
    for nazwa, usluga in MONITORING["services"].items():
        for wolumen in usluga.get("volumes", []):
            assert "docker.sock" not in wolumen, f"{nazwa}: dostęp do API Dockera"
            if LOGI_DOCKERA in wolumen:
                assert wolumen.endswith(f":{LOGI_DOCKERA}:ro"), f"{nazwa}: {wolumen} nie tylko do odczytu"


def test_katalog_logow_dockera_z_makefile():
    """Alloy montuje katalog z WT_LOGI_DOCKERA (Makefile: DockerRootDir), z domyślnym /var/lib/docker/containers."""
    wolumeny = MONITORING["services"]["alloy"]["volumes"]
    assert f"${{WT_LOGI_DOCKERA:-{LOGI_DOCKERA}}}:{LOGI_DOCKERA}:ro" in wolumeny
    assert re.search(r"^WT_LOGI_DOCKERA := .*DockerRootDir.*/containers$", MAKEFILE, re.MULTILINE)
    assert re.search(r"^export WT_LOGI_DOCKERA$", MAKEFILE, re.MULTILINE)


@pytest.mark.parametrize("usluga", sorted(V1["services"]), ids=str)
def test_usluga_labu_ma_logi_z_etykietami(usluga):
    logi = V1["services"][usluga].get("logging", {})
    assert logi.get("driver") == "json-file", f"{usluga}: logi poza json-file nie trafią do dashboardu"
    assert set(logi["options"]["labels"].split(",")) >= ETYKIETY


def test_alloy_bierze_usluge_z_etykiet_compose():
    for etykieta in ETYKIETY:
        assert f'attrs.\\"{etykieta}\\"' in ALLOY


@pytest.mark.parametrize(
    ("fragment", "wymagane"),
    [
        ("Odrzucone programy", ['"program_odrzucony"']),
        ("Odrzucenia zapór", ['"odrzucone_pakiety"', "unwrap przyrost", 'usluga=~"fw-.*"']),
        ("Alarmy detektora", ['usluga="esp32-t21"', "ALARM"]),
    ],
)
def test_widok_obejmuje_zdarzenia_z_ostatniej_godziny(fragment, wymagane):
    (panel,) = [p for p in DASHBOARD["panels"] if p["type"] == "stat" and fragment in p["title"]]
    wyrazenie = panel["targets"][0]["expr"]
    for tekst in wymagane:
        assert tekst in wyrazenie, f"{panel['title']}: brak {tekst}"
    assert "[1h]" in wyrazenie
    assert DASHBOARD["time"] == {"from": "now-1h", "to": "now"}


@pytest.mark.parametrize("usluga", sorted(MONITORING["services"]), ids=str)
def test_obrazy_przypiete(usluga):
    assert re.search(r":[\w.-]+@sha256:[0-9a-f]{64}$", MONITORING["services"][usluga]["image"])


@pytest.mark.parametrize("usluga", sorted(MONITORING["services"]), ids=str)
def test_porty_tylko_na_localhost(usluga):
    for port in MONITORING["services"][usluga].get("ports", []):
        assert port.startswith("127.0.0.1:"), f"{usluga}: port {port} poza localhost"


def test_zapora_wypisuje_licznik_odrzucen():
    assert '"zdarzenie":"odrzucone_pakiety"' in ROUTER
    assert '"przyrost":%s' in ROUTER


def test_strona_startowa_to_istniejacy_dashboard_pracy():
    sciezka = MONITORING["services"]["grafana"]["environment"]["GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH"]
    assert sciezka == "/var/lib/grafana-dashboards/praca.json"
    assert "./grafana/dashboards:/var/lib/grafana-dashboards:ro" in MONITORING["services"]["grafana"]["volumes"]
    assert PRACA["uid"] != DASHBOARD["uid"]


@pytest.mark.parametrize("dashboard", [DASHBOARD, PRACA], ids=lambda d: d["uid"])
def test_dashboardy_maja_odnosnik_do_siebie_i_zero_zamiast_braku_danych(dashboard):
    assert "wood-tech" in dashboard["tags"]
    assert any(o["type"] == "dashboards" and o["tags"] == ["wood-tech"] for o in dashboard["links"])
    identyfikatory = [p["id"] for p in dashboard["panels"]]
    assert len(identyfikatory) == len(set(identyfikatory))
    for panel in dashboard["panels"]:
        assert panel["datasource"] == {"type": "loki", "uid": "loki"}
        if panel["type"] == "stat":
            assert panel["fieldConfig"]["defaults"]["noValue"] == "0", f"{panel['title']}: pusty zamiast zera"


@pytest.mark.parametrize(
    ("pole", "symulator", "usluga"),
    [
        ("prad_A", "cnc", 'usluga=~"cnc-.*"'),
        ("temperatura_C", "cnc", 'usluga=~"cnc-.*"'),
        ("obroty_rpm", "cnc", 'usluga=~"cnc-.*"'),
        ("posuw_mm_min", "cnc", 'usluga=~"cnc-.*"'),
        ("pyl_mg_m3", "plc", 'usluga="plc-odpylanie"'),
        ("obroty_rpm", "plc", 'usluga="plc-odpylanie"'),
        ("podcisnienie_Pa", "plc", 'usluga="plc-odpylanie"'),
    ],
)
def test_dashboard_pracy_czyta_pola_telemetrii_symulatorow(pole, symulator, usluga):
    """Każde pole ma panel z odczytem z wiersza `telemetria`, a symulator to pole naprawdę wypisuje."""
    wyrazenia = [c["expr"] for p in PRACA["panels"] for c in p["targets"]]
    pasujace = [w for w in wyrazenia if f"unwrap {pole}" in w and usluga in w]
    assert pasujace, f"brak panelu z polem {pole} dla {usluga}"
    for wyrazenie in pasujace:
        assert 'zdarzenie="telemetria"' in wyrazenie
    assert f'"{pole}"' in SYMULATORY[symulator]
    assert "log_telemetrii(" in SYMULATORY[symulator]


def test_dashboard_pracy_pokazuje_mqtt_i_aktywnosc_uslug():
    tytuly = " | ".join(p["title"] for p in PRACA["panels"])
    for fragment in ("Brokery MQTT", "Telemetria urządzeń", "Aktywność usług", "Usługi labu z logami"):
        assert fragment in tytuly
    (brokery,) = [p for p in PRACA["panels"] if p["title"].startswith("Brokery MQTT")]
    assert 'usluga=~"broker-.*|chmura-mqtt"' in brokery["targets"][0]["expr"]


@pytest.mark.parametrize("usluga", ["cnc-1", "cnc-2", "plc-odpylanie"])
def test_lab_v1_zapisuje_telemetrie_w_logu(usluga):
    assert int(V1["services"][usluga]["environment"]["LOG_TELEMETRII_S"]) > 0


def test_make_up_stawia_lab_i_dashboard():
    (cele,) = re.findall(r"^up: (.+)$", MAKEFILE, re.MULTILINE)
    assert cele.split()[:2] == ["v1-up", "t27-up"]
    (cele_atak,) = re.findall(r"^up-atak: (.+)$", MAKEFILE, re.MULTILINE)
    assert cele_atak.split()[:2] == ["v1-up-atak", "t27-up"]
    (cele_down,) = re.findall(r"^down: (.+)$", MAKEFILE, re.MULTILINE)
    assert set(cele_down.split()) == {"t27-down", "v1-down"}
