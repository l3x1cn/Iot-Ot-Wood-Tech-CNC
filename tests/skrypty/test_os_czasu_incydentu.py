"""T17: składanie osi czasu incydentu z surowych śladów (scripts/os_czasu_incydentu.py), bez labu.

Dane wejściowe to małe, ręcznie złożone fragmenty w formatach, które zapisuje scripts/logi_incydentu_t17.sh:
logi JSON symulatorów, telemetria z mosquitto_sub (`%I<TAB>%t<TAB>%p`), wyciągi tshark, migawki ARP i
liczników zapory, log brokera i konsola atakującego.
"""

import csv
import json

import os_czasu_incydentu as oc

LEGALNY = "a" * 64
PODMIENIONY = "b" * 64
CAD = "10.10.30.41"
ATAKUJACY = "10.10.11.66"
MAC_CNC, MAC_FW, MAC_ATAK = "02:42:0a:0a:0b:0b", "02:42:0a:0a:0b:fe", "02:42:0a:0a:0b:42"


def rekord(ts: str, zrodlo: str, zdarzenie: str, **pola) -> str:
    return json.dumps({"ts": ts, "zrodlo": zrodlo, "zdarzenie": zdarzenie, **pola})


def odpowiedz(skrot: str) -> str:
    return json.dumps({"nazwa": "blat-stolu.nc", "sha256": skrot, "ruchy": 13})


def stan(skrot: str, prad: float, pracuje: bool = True, posuw: float = 3000.0) -> str:
    return json.dumps(
        {"cnc": "cnc-1", "pracuje": pracuje, "program": "blat-stolu.nc", "sha256": skrot, "linia": 12,
         "wrzeciono": pracuje, "obroty_rpm": 18000.0, "posuw_mm_min": posuw, "z_mm": -12.0, "prad_A": prad,
         "temperatura_C": 30.0}
    )  # fmt: skip


def slady(katalog):
    """Minimalny komplet plików t17-* jednego incydentu: legalny program, podmiana, powrót do normy."""
    pliki = {
        "t17-logi-cad-stacja.jsonl": [
            "start brama",
            rekord(
                "2026-11-30T17:00:05+0000",
                "cad-stacja",
                "program_wyslany",
                cnc="10.10.11.11",
                nazwa="blat-stolu.nc",
                sha256=LEGALNY,
                odpowiedz=odpowiedz(LEGALNY),
            ),
            rekord(
                "2026-11-30T17:02:05+0000",
                "cad-stacja",
                "program_wyslany",
                cnc="10.10.11.11",
                nazwa="blat-stolu.nc",
                sha256=LEGALNY,
                odpowiedz=odpowiedz(PODMIENIONY),
            ),
        ],
        "t17-logi-cnc-1.jsonl": [
            rekord(
                "2026-11-30T17:00:05+0000",
                "cnc-1",
                "program_wczytany",
                nadawca=CAD,
                nazwa="blat-stolu.nc",
                sha256=LEGALNY,
                ruchy=13,
            ),
            rekord(
                "2026-11-30T17:02:05+0000",
                "cnc-1",
                "program_wczytany",
                nadawca=ATAKUJACY,
                nazwa="blat-stolu.nc",
                sha256=PODMIENIONY,
                ruchy=13,
            ),
            rekord("2026-11-30T17:02:20+0000", "cnc-1", "przeciazenie_wrzeciona", prad_A=26.1, program="blat-stolu.nc"),
            rekord(
                "2026-11-30T17:02:25+0000", "cnc-1", "program_zakonczony", nazwa="blat-stolu.nc", sha256=PODMIENIONY
            ),
        ],
        "t17-telemetria.tsv": [
            f"2026-11-30T17:00:10+0000\twood-tech/hala1/cnc-1/telemetria\t{stan(LEGALNY, 8.5)}",
            f"2026-11-30T17:02:19+0000\twood-tech/hala1/cnc-1/telemetria\t{stan(PODMIENIONY, 12.0, posuw=9000)}",
            f"2026-11-30T17:02:20+0000\twood-tech/hala1/cnc-1/telemetria\t{stan(PODMIENIONY, 26.1, posuw=9000)}",
            f"2026-11-30T17:02:30+0000\twood-tech/hala1/cnc-1/telemetria\t{stan(PODMIENIONY, 0.3, pracuje=False)}",
            "linia bez tabulatorów",
        ],
        "t17-pcap-arp.tsv": [
            f"1796058000.1\t{MAC_CNC}\t10.10.11.11\t10.10.11.254",
            f"1796058100.2\t{MAC_ATAK}\t10.10.11.11\t10.10.11.254",
            f"1796058100.3\t{MAC_ATAK}\t10.10.11.254\t10.10.11.11",
            f"1796058102.3\t{MAC_ATAK}\t10.10.11.11\t10.10.11.254",
        ],
        "t17-pcap-http.tsv": [
            f"1796058005.0\t{MAC_FW}\t{CAD}\t10.10.11.11\t/program\t320",
            f"1796058125.0\t{MAC_ATAK}\t{ATAKUJACY}\t10.10.11.11\t/program\t320",
        ],
        "t17-arp.txt": [
            "## 2026-11-30T17:00:03+0000 przed atakiem",
            "# fw-ot: ip neigh (strefa Z1 10.10.11.0/24)",
            f"10.10.11.11 dev eth0 lladdr {MAC_CNC} REACHABLE",
            "# cnc-1: /proc/net/arp",
            "IP address       HW type     Flags       HW address            Mask     Device",
            f"10.10.11.254     0x1         0x2         {MAC_FW}     *        eth0",
            "",
            "## 2026-11-30T17:02:03+0000 w trakcie ataku",
            "# fw-ot: ip neigh (strefa Z1 10.10.11.0/24)",
            f"10.10.11.11 dev eth0 lladdr {MAC_ATAK} REACHABLE",
            "# cnc-1: /proc/net/arp",
            "IP address       HW type     Flags       HW address            Mask     Device",
            f"10.10.11.254     0x1         0x2         {MAC_ATAK}     *        eth0",
            f"10.10.11.66      0x1         0x2         {MAC_ATAK}     *        eth0",
        ],
        "t17-zapora-fw-ot.txt": [
            "## 2026-11-30T17:00:03+0000 przed atakiem",
            '    log prefix "fw-ot drop " flags all counter packets 4 bytes 240 drop',
            "## 2026-11-30T17:03:40+0000 po ataku",
            '    log prefix "fw-ot drop " flags all counter packets 4 bytes 240 drop',
        ],
        "t17-logi-broker.txt": [
            "2026-11-30T17:00:01: New client connected from 10.10.30.14:40000 as auto-1 (p2, c1, k60, u'bramka').",
            "2026-11-30T17:00:02: Opening ipv4 listen socket on port 8883.",
        ],
        "t17-konsola-atakujacego.txt": [
            "# Konsola atakującego",
            "2026-11-30T17:01:40+0000 [atak] start: podmien_gcode.py",
            "2026-11-30T17:01:41+0000 [podmiana] AiTM na eth0: 10.10.11.254 <-> 10.10.11.11",
            "2026-11-30T17:02:05+0000 [podmiana] 10.10.11.254 -> 10.10.11.11: F3000 -> F9000 (żądanie nr 1)",
            "2026-11-30T17:03:10+0000 [atak] koniec",
        ],
    }
    for nazwa, linie in pliki.items():
        (katalog / nazwa).write_text("\n".join(linie) + "\n", encoding="utf-8")
    return katalog


def slady_po_korekcie(katalog):
    """Incydent po KO11 (T34): przechwycenie TLS zrywa wysyłkę, a program wysłany wprost obrabiarka odrzuca."""
    pliki = {
        "t17-logi-cad-stacja.jsonl": [
            rekord(
                "2026-12-03T17:00:05+0000",
                "cad-stacja",
                "program_wyslany",
                cnc="cnc-1",
                nazwa="blat-stolu.nc",
                sha256=LEGALNY,
                odpowiedz=odpowiedz(LEGALNY),
                podpis=True,
            ),
            rekord(
                "2026-12-03T17:02:05+0000",
                "cad-stacja",
                "blad_wysylki",
                cnc="cnc-1",
                nazwa="blat-stolu.nc",
                blad="timed out",
            ),
        ],
        "t17-logi-cnc-1.jsonl": [
            rekord(
                "2026-12-03T17:00:05+0000",
                "cnc-1",
                "program_wczytany",
                nadawca=CAD,
                nazwa="blat-stolu.nc",
                sha256=LEGALNY,
                ruchy=13,
                podpis="ok",
            ),
            rekord("2026-12-03T17:02:05+0000", "cnc-1", "blad_polaczenia", nadawca=ATAKUJACY, blad="TimeoutError()"),
            rekord("2026-12-03T17:02:30+0000", "cnc-1", "blad_polaczenia", nadawca=CAD, blad="ConnectionResetError()"),
            rekord(
                "2026-12-03T17:02:01+0000",
                "cnc-1",
                "program_odrzucony",
                nadawca=ATAKUJACY,
                nazwa="blat-stolu.nc",
                sha256=PODMIENIONY,
                powod="brak_podpisu",
            ),
            rekord(
                "2026-12-03T17:02:06+0000",
                "cnc-1",
                "program_odrzucony",
                nadawca=ATAKUJACY,
                nazwa="blat-stolu.nc",
                sha256=PODMIENIONY,
                powod="zly_podpis",
            ),
        ],
        "t17-telemetria.tsv": [
            f"2026-12-03T17:00:10+0000\twood-tech/hala1/cnc-1/telemetria\t{stan(LEGALNY, 8.5)}",
            f"2026-12-03T17:02:10+0000\twood-tech/hala1/cnc-1/telemetria\t{stan(LEGALNY, 0.3, pracuje=False)}",
        ],
        "t17-pcap-tls.tsv": [
            f"1796317205.0\t{MAC_FW}\t{CAD}\t10.10.11.11\t8443",
            f"1796317321.0\t{MAC_ATAK}\t{ATAKUJACY}\t10.10.11.11\t8443",
            "",
        ],
        "t17-konsola-atakujacego.txt": [
            "2026-12-03T17:01:40+0000 [atak] start: podmien_gcode.py",
            "2026-12-03T17:02:01+0000 [wstrzykniecie] POST https://10.10.11.11:8443/program (bez podpisu) -> HTTP 403",
            "2026-12-03T17:03:10+0000 [atak] koniec",
        ],
    }
    for nazwa, linie in pliki.items():
        (katalog / nazwa).write_text("\n".join(linie) + "\n", encoding="utf-8")
    return katalog


def kody(zdarzenia, zrodlo=None, zdarzenie=None):
    return [
        z.wskaznik
        for z in zdarzenia
        if (zrodlo is None or z.zrodlo == zrodlo) and (zdarzenie is None or z.zdarzenie == zdarzenie)
    ]


def test_czas_z_kazdego_zrodla_jest_utc():
    assert oc.iso(oc.czas("2026-11-30T18:00:00+0100")) == "2026-11-30T17:00:00Z"
    assert oc.iso(oc.czas("2026-11-30T17:00:00")) == "2026-11-30T17:00:00Z"
    assert oc.iso(oc.czas("1796058000.25")) == oc.iso(oc.czas(1796058000))


def test_rozjazd_sha_widzi_stacja_cad_i_obrabiarka(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    assert kody(wynik["zdarzenia"], "stacja CAD") == ["", "W3"]
    assert kody(wynik["zdarzenia"], "cnc-1", "program_wczytany") == ["", "W2,W3"]


def test_arp_bez_konfliktu_nie_daje_wskaznika():
    tekst = f"1796058000.1\t{MAC_CNC}\t10.10.11.11\t10.10.11.254\n1796058030.1\t{MAC_FW}\t10.10.11.254\t10.10.11.11\n"
    assert oc.zdarzenia_arp_pcap(tekst) == []


def test_arp_jeden_mac_dla_dwoch_adresow_bez_wczesniejszego_wlasciciela():
    tekst = (
        f"1796058000.1\t{MAC_ATAK}\t10.10.11.11\t10.10.11.254\n1796058000.2\t{MAC_ATAK}\t10.10.11.254\t10.10.11.11\n"
    )
    assert [z.wskaznik for z in oc.zdarzenia_arp_pcap(tekst)] == ["W1", "W1"]


def test_obcy_nadawca_w_logu_obrabiarki_i_w_nagraniu(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    assert kody(wynik["zdarzenia"], "pcap Z1", "http_post_program") == ["", "W2"]


def test_zatrucie_arp_z_nagrania_i_z_tablic(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    arp = [z for z in wynik["zdarzenia"] if z.zdarzenie == "arp_konflikt"]
    assert {(z.dane["mac"], z.dane["ip"]) for z in arp} == {
        (MAC_ATAK, "10.10.11.11"),
        (MAC_ATAK, "10.10.11.254"),
    }
    assert next(z for z in arp if z.dane == {**z.dane, "mac": MAC_ATAK, "ip": "10.10.11.11"}).dane["ogloszen"] == 2
    tablice = [z for z in wynik["zdarzenia"] if z.zdarzenie == "arp_tablica"]
    assert [z.wskaznik for z in tablice] == ["", "", "W1", "W1"]
    assert "10.10.11.254" in tablice[3].opis and MAC_ATAK in tablice[3].opis


def test_przeciazenie_z_logu_i_z_telemetrii(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    progi = [z for z in wynik["zdarzenia"] if z.zdarzenie in ("prad_ponad_prog", "prad_ponizej_progu")]
    assert [(z.zdarzenie, z.wskaznik) for z in progi] == [("prad_ponad_prog", "W4"), ("prad_ponizej_progu", "")]
    assert "W4" in kody(wynik["zdarzenia"], "cnc-1", "przeciazenie_wrzeciona")


def test_etykiety_telemetrii_tylko_praca_na_podmienionym_programie(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    assert [w["etykieta"] for w in wynik["telemetria"]] == ["normalny", "atak", "atak", "normalny"]


def test_wskazniki_i_czas_od_startu_ataku(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    wskazniki = {w["kod"]: w for w in wynik["wskazniki"]}
    assert set(wskazniki) == {"W1", "W2", "W3", "W4", "W5"}
    assert all(wskazniki[kod]["liczba"] > 0 for kod in ("W1", "W2", "W3", "W4"))
    assert wskazniki["W5"]["liczba"] == 0  # przed KO11 obrabiarka nie sprawdza podpisu
    assert wskazniki["W3"]["po_starcie_s"] == 25  # 17:01:40 start ataku, 17:02:05 pierwszy rozjazd SHA
    assert wynik["okno"][0] < wynik["okno"][1]


def test_zapora_i_broker_daja_kontekst_bez_wskaznikow(tmp_path):
    wynik = oc.zbuduj(slady(tmp_path), LEGALNY)
    zapora = [z for z in wynik["zdarzenia"] if z.zrodlo == "zapora fw-ot"]
    assert [z.dane["pakiety"] for z in zapora] == [4, 4] and "(+0 " in zapora[1].opis
    assert [z.zdarzenie for z in wynik["zdarzenia"] if z.zrodlo == "broker A14 (log)"] == ["polaczenie_mqtt"]


def test_zapis_osi_czasu_zdarzen_i_csv(tmp_path):
    katalog = slady(tmp_path)
    wynik = oc.zbuduj(katalog, LEGALNY)
    oc.zapisz(katalog, wynik, MAC_ATAK)
    os_czasu = (katalog / "t17-os-czasu.md").read_text(encoding="utf-8")
    assert "## Wskaźniki incydentu" in os_czasu and "## Oś czasu" in os_czasu and MAC_ATAK in os_czasu
    zdarzenia = [json.loads(linia) for linia in (katalog / "t17-zdarzenia.jsonl").read_text().splitlines()]
    assert len(zdarzenia) == len(wynik["zdarzenia"])
    assert [z["ts"] for z in zdarzenia] == sorted(z["ts"] for z in zdarzenia)
    with (katalog / "t17-telemetria-cnc.csv").open(encoding="utf-8") as plik:
        wiersze = list(csv.DictReader(plik))
    assert list(wiersze[0]) == oc.KOLUMNY_TELEMETRII
    assert [w["etykieta"] for w in wiersze].count("atak") == 2


def test_brak_plikow_daje_pusta_os_czasu(tmp_path):
    wynik = oc.zbuduj(tmp_path)
    assert wynik["zdarzenia"] == [] and wynik["telemetria"] == []
    assert all(w["liczba"] == 0 for w in wynik["wskazniki"])


def test_po_korekcie_odrzucony_program_to_w5_i_obcy_nadawca(tmp_path):
    wynik = oc.zbuduj(slady_po_korekcie(tmp_path), LEGALNY)
    assert kody(wynik["zdarzenia"], "cnc-1", "program_odrzucony") == ["W2,W5", "W2,W5"]
    assert [z.dane["powod"] for z in wynik["zdarzenia"] if z.zdarzenie == "program_odrzucony"] == [
        "brak_podpisu",
        "zly_podpis",
    ]
    assert kody(wynik["zdarzenia"], "cnc-1", "blad_polaczenia") == ["W2", ""]
    assert kody(wynik["zdarzenia"], "pcap Z1", "tls_client_hello") == ["", "W2"]
    assert kody(wynik["zdarzenia"], "stacja CAD", "blad_wysylki") == [""]


def test_po_korekcie_brak_skutku_ataku(tmp_path):
    katalog = slady_po_korekcie(tmp_path)
    wynik = oc.zbuduj(katalog, LEGALNY)
    liczby = {w["kod"]: w["liczba"] for w in wynik["wskazniki"]}
    assert liczby["W3"] == liczby["W4"] == 0
    assert liczby["W5"] == 2
    assert {w["etykieta"] for w in wynik["telemetria"]} == {"normalny"}
    oc.zapisz(katalog, wynik, MAC_ATAK)
    assert "(`program_odrzucony`, KO11): 2" in (katalog / "t17-os-czasu.md").read_text(encoding="utf-8")
