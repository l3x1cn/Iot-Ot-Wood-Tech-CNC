"""Dowody Etapu 4 (eksperyment T16 i logi incydentu T17) muszą zgadzać się z README.md swojego katalogu.

Dwa katalogi: evidence/etap-4/ (migawka sprzed korekty T28–T33) i evidence/etap-4/po-korekcie/ (T34, po KO11
i KO12). Test czyta tabele „Pliki” z README.md każdego katalogu i pilnuje, żeby:
- każdy plik z tabel był w katalogu, a każdy plik z katalogu miał opis (kryterium akceptacji T17 i T34),
- nagrania były plikami pcap, a pozostałe pliki nie były puste i zawierały fragmenty z kolumny „Fragment w pliku”,
- migawka sprzed korekty się nie zmieniła (skróty SHA-256 z dnia T34),
- przed korektą oś czasu T17 miała wskaźniki W1–W4, a telemetria etykietę `atak`,
- po korekcie trzy wiersze `WYNIK` w konsola-t16.txt zgadzały się z tabelą pozycji, a oś czasu wskazywała
  `program_odrzucony` (W5) bez skutku ataku (W3, W4) i bez etykiety `atak` w telemetrii.
"""

import hashlib
import json
import re

import pytest

from pomocnicze.markdown import KORZEN, tabele_pod_kazdym

KATALOG = KORZEN / "evidence/etap-4"
PO_KOREKCIE = KATALOG / "po-korekcie"
KATALOGI = {"przed-korekta": KATALOG, "po-korekcie": PO_KOREKCIE}
PCAP = {b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x0a\x0d\x0d\x0a"}  # pcap (oba porządki bajtów), pcapng
# Pozycja B z T16: atak z biura nie ma drogi do OT, więc nagranie strefy biura jest prawie puste — to jest dowód.
MIN_PCAP = {"v1-z6-biuro.pcap": 100}
ATAKUJACY = "10.10.11.66"

# Migawka sprzed korekty (commit 2539592 i macierz z T18). Zmiana skrótu = nadpisane dowody sprzed korekty.
SKROTY_PRZED_KOREKTA = {
    "konsola-t16.txt": "0277ee66120a42bea413b2b90006d50316b8dede71fa6b0e0ee112e89afbf772",
    "logi-v0.txt": "61294420abbf6fc4e9ddbb47c0f2a9a1aa64ac7848848401ababafbbd9a40cbb",
    "logi-v1.txt": "94964f7d0c56c9c9806460a5f52557f9fa46dc1bd829ebc9bcad8c8e290306f8",
    "macierz-zagrozen.md": "9c89cc136d1ed8e6e0837b1ad7c2a3bae75adc59aee2f2736e08ecfebde78b43",
    "t17-arp.txt": "55c9be7943891df09255910f23796b3bb01d28162a2b1e9cf4dbe7625cec53c6",
    "t17-konsola-atakujacego.txt": "10993f87b86d6c04e0f4543fd06f1fc8594dd268311db048f844ac16bb15c703",
    "t17-logi-broker.txt": "d9157ba49215b594677802fa243457a2fd778d55557cf291cb9dacdc97cd8153",
    "t17-logi-cad-stacja.jsonl": "a64ed5aca49dc600d91dd7d7ffe63aea979852c03ea15098a428da2007d47cef",
    "t17-logi-cnc-1.jsonl": "3e4328b3990c2b7da5aa6c40d967a2e83ed415f0576ee33cfb2692f43b5362f0",
    "t17-os-czasu.md": "50e611eb696583227720224b6bc789bd77e9d9ba028af4302998db8649bad97f",
    "t17-pcap-arp.tsv": "1b3bf227e736fc49c11276940394f542b8f151b37b7e334f2c0a8196bc331b09",
    "t17-pcap-http.tsv": "bd6c6bdb2a85758973a0d774264c4bd2d91ca088deeac510bfacdc2d064c1772",
    "t17-telemetria-cnc.csv": "c659284d743ebf693feeee3529711a96f3bcdfceaf6f8c549dc20462c648e6a2",
    "t17-telemetria.tsv": "13c65e48e2673969bd7fcecb7a020ba4e312aad964655afc35eb3bdca7a3eb64",
    "t17-z1-komorka.pcap": "0395ce2f8fc0d3fe5d34cd9dc46e1f1c8fe92e16642ec3e4b711687097c79c78",
    "t17-zapora-fw-ot.txt": "31007badbc02a7758ed79f57da275c6e1b597bfe15e06a997e96600ce44f45a0",
    "t17-zdarzenia.jsonl": "4fbb821969a616ae67cb8fdea4914a15e8d7b6a932dbd3fbfcf21901df2abc16",
    "v0-zaklad.pcap": "52e98e723410952abab132da2553ab827c6484852bdb07b234c02d6a302dd6d9",
    "v1-z1-komorka.pcap": "8f03926abd26d4a16fff9e45d2b514e096260c1efd634df49cc17a5bdef2efa5",
    "v1-z6-biuro.pcap": "dd1042728a54e253223b6e2c6ec2892656ea7d50b941d13539b567fc1abb622f",
    "zapory-v1.txt": "7a91182a8fae582feae7091d04168f0a0e37a0c9862345b21c69bdbc36ed79e8",
    "zrzut-t16-1-podmiana-v0.txt": "ca8930a2b9262ad7847dd9a3f5893071ba0e083461e21005b70e376d0cf24977",
    "zrzut-t16-2-biuro-v1.txt": "fec44f9aa8535d301c20932b3af2b5074e9edf3e3d14b967ef9184148ef7007d",
    "zrzut-t16-3-wnetrze-v1.txt": "7bc8b1ac834578c80535838f60c4b192567f4a37b4e1c934df75a726d7f04ed6",
}


def pliki(katalog):
    return {w["Plik"].strip("`"): w for w in tabele_pod_kazdym(katalog / "README.md", "### Pliki")}


PLIKI = {etykieta: pliki(katalog) for etykieta, katalog in KATALOGI.items()}


def zdarzenia(katalog) -> list[dict]:
    return [json.loads(linia) for linia in (katalog / "t17-zdarzenia.jsonl").read_text().splitlines()]


def etykiety(katalog) -> list[str]:
    return [linia.rsplit(",", 1)[-1] for linia in (katalog / "t17-telemetria-cnc.csv").read_text().splitlines()]


@pytest.mark.parametrize("etykieta", sorted(KATALOGI))
def test_kazdy_plik_ma_opis_i_kazdy_opis_ma_plik(etykieta):
    w_katalogu = {p.name for p in KATALOGI[etykieta].iterdir() if p.is_file() and p.name != "README.md"}
    assert set(PLIKI[etykieta]) == w_katalogu


@pytest.mark.parametrize(
    ("etykieta", "nazwa"),
    [(etykieta, nazwa) for etykieta in sorted(KATALOGI) for nazwa in sorted(PLIKI[etykieta])],
    ids=lambda x: x,
)
def test_plik_zawiera_to_co_opisuje_readme(etykieta, nazwa):
    plik = KATALOGI[etykieta] / nazwa
    opis = PLIKI[etykieta][nazwa]
    if nazwa.endswith(".pcap"):
        tresc = plik.read_bytes()
        assert tresc[:4] in PCAP
        assert len(tresc) > MIN_PCAP.get(nazwa, 2_000)
        return
    tresc = plik.read_text(encoding="utf-8")
    assert tresc.strip(), f"{nazwa}: pusty plik"
    for fragment in re.findall(r"`([^`]+)`", opis.get("Fragment w pliku", "")):
        assert fragment in tresc, f"{nazwa}: brak „{fragment}”"


def test_dowody_sprzed_korekty_bez_zmian():
    w_katalogu = {p.name for p in KATALOG.iterdir() if p.is_file() and p.name != "README.md"}
    assert w_katalogu == set(SKROTY_PRZED_KOREKTA)
    zmienione = [
        nazwa
        for nazwa, skrot in SKROTY_PRZED_KOREKTA.items()
        if hashlib.sha256((KATALOG / nazwa).read_bytes()).hexdigest() != skrot
    ]
    assert not zmienione, f"zmienione dowody sprzed korekty (nowe wyniki idą do po-korekcie/): {zmienione}"


def test_os_czasu_t17_ma_wszystkie_wskazniki():
    lista = zdarzenia(KATALOG)
    wskazniki = {kod for z in lista for kod in z["wskaznik"].split(",") if kod}
    assert wskazniki == {"W1", "W2", "W3", "W4"}
    assert [z["ts"] for z in lista] == sorted(z["ts"] for z in lista)


def test_telemetria_t17_ma_norme_i_atak():
    lista = etykiety(KATALOG)
    assert lista[0] == "etykieta"
    assert lista.count("atak") > 0
    assert lista.count("normalny") > lista.count("atak")


def test_po_korekcie_wyniki_t16_zgodne_z_tabela_pozycji():
    tabela = tabele_pod_kazdym(PO_KOREKCIE / "README.md", "### Trzy pozycje atakującego")
    oczekiwane = {w["Pozycja"]: "NIEUDANA" if "**nieudana**" in w["Wynik"] else "UDANA" for w in tabela}
    assert oczekiwane == {"A": "UDANA", "B": "NIEUDANA", "C": "NIEUDANA"}
    wiersze = [linia for linia in (PO_KOREKCIE / "konsola-t16.txt").read_text().splitlines() if "WYNIK" in linia]
    assert len(wiersze) == 3, wiersze
    wyniki = {}
    for linia in wiersze:
        trafienie = re.match(r"^\[([ABC])\] WYNIK: .*?\b(NIEUDANA|UDANA)\b", linia)
        assert trafienie, linia
        wyniki[trafienie.group(1)] = trafienie.group(2)
    assert wyniki == oczekiwane


def test_po_korekcie_obrabiarka_odrzuca_program_atakujacego():
    # Kontener przy starcie wypisuje też linię tekstu (`brama: trasa domyslna …`), więc czytamy tylko rekordy JSON.
    linie = (PO_KOREKCIE / "t17-logi-cnc-1.jsonl").read_text().splitlines()
    rekordy = [json.loads(linia) for linia in linie if linia.startswith("{")]
    odrzucone = [r for r in rekordy if r.get("zdarzenie") == "program_odrzucony" and r.get("nadawca") == ATAKUJACY]
    assert {r["powod"] for r in odrzucone} == {"brak_podpisu", "zly_podpis"}
    wczytane = [r for r in rekordy if r.get("zdarzenie") == "program_wczytany"]
    assert wczytane and all(r.get("podpis") == "ok" and r.get("nadawca") != ATAKUJACY for r in wczytane)
    logi_v1 = (PO_KOREKCIE / "logi-v1.txt").read_text()
    assert ATAKUJACY in logi_v1 and "program_odrzucony" in logi_v1


def test_po_korekcie_os_czasu_wskazuje_program_odrzucony_bez_skutku_ataku():
    lista = zdarzenia(PO_KOREKCIE)
    wskazniki = {kod for z in lista for kod in z["wskaznik"].split(",") if kod}
    assert wskazniki == {"W1", "W2", "W5"}
    assert any(z["zdarzenie"] == "program_odrzucony" and "W5" in z["wskaznik"] for z in lista)
    assert [z["ts"] for z in lista] == sorted(z["ts"] for z in lista)
    os_czasu = (PO_KOREKCIE / "t17-os-czasu.md").read_text(encoding="utf-8")
    assert re.search(r"^\| W5 \| [^|]+ \| [1-9]\d* \|", os_czasu, re.M), "oś czasu: W5 bez zdarzeń"


def test_po_korekcie_telemetria_bez_etykiety_atak():
    lista = etykiety(PO_KOREKCIE)
    assert lista[0] == "etykieta"
    assert len(lista) > 1 and set(lista[1:]) == {"normalny"}
