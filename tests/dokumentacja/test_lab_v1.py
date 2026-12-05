"""Lab v1 musi realizować model stref i kanałów z docs/architektura/strefy-i-conduity.md.

Test czyta lab/v1/compose.yaml, reguły nftables zapór (lab/v1/fw-ot i fw-it) oraz tabele „Strefy”, „Zapory”,
„Kanały” i „Nowe i zmienione aktywa” z dokumentu stref i „Tabela aktywów” z inwentaryzacji. Zmiana adresu, portu
albo reguły w labie bez zmiany tabel (i odwrotnie) daje czerwony test. Pilnuje, żeby:
- każda strefa w symulacji miała sieć compose z podsiecią z tabeli, a compose nie miało innych sieci,
- zapory miały w sieciach stref adresy z tabeli „Zapory” i żadnych innych interfejsów,
- każda usługa labu była aktywem z tabeli albo należała do profilu `atak`, a jej adresy leżały w strefie aktywa,
- w łańcuchu `forward` każda reguła `accept` (poza ruchem powrotnym) była regułą kanału z komentarzem `# Kn · Cnn`,
- reguła wskazywała kanał z tabeli „Kanały” na zaporze jego conduitu, a jej adresy i porty mieściły się w tym kanale,
- każdy kanał bez `*` miał regułę z adresami źródeł i celów oraz portami z tabeli.
Aktywa mapuje na usługi kolumna „W labie”; kanały z `*` w tabeli nie muszą mieć reguły.
"""

import ipaddress
import re
from pathlib import Path

import pytest
import yaml

from pomocnicze.markdown import KORZEN, lista, strony, tabela

ARCH = KORZEN / "docs/architektura"
STREFY_MD = ARCH / "strefy-i-conduity.md"
COMPOSE = KORZEN / "lab/v1/compose.yaml"
ZAPORY_LABU = ("fw-ot", "fw-it")

# `ip saddr <x> ip daddr <y> tcp dport <z> ct state new accept`, gdzie x, y, z to wartość albo zbiór `{ a, b }`.
WARTOSC = r"(\{[^}]*\}|\S+)"
REGULA = re.compile(rf"^\s*ip saddr {WARTOSC} ip daddr {WARTOSC} tcp dport {WARTOSC} ct state new accept\s*$")
KOMENTARZ_KANALU = re.compile(r"^\s*#\s*(K\d+) · (C\d+)")
LANCUCH = re.compile(r"^\s*chain (\w+)")
HAK_FORWARD = re.compile(r"\bhook forward\b")
AKCEPTACJA = re.compile(r"\b(accept|jump|goto)\b")
DEKLARACJA = re.compile(r"^\s*type\b.*\bpolicy \w+;\s*$")
POWROTNY = "ct state established,related accept"


def bez_gwiazdki(identyfikator: str) -> str:
    return identyfikator.rstrip(" *")


def wartosci(tekst: str) -> set[str]:
    """`{ a, b }` albo `a` jako zbiór wartości."""
    return {w.strip() for w in tekst.strip("{} ").split(",")}


def wczytaj_compose() -> dict:
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))


def adresy_uslugi(usluga: dict) -> dict[str, str]:
    """Sieć compose → adres IPv4 usługi (sieci bez adresu, np. z listy `networks`, pomijamy)."""
    sieci = usluga.get("networks", {})
    if not isinstance(sieci, dict):
        return {}
    return {siec: opcje["ipv4_address"] for siec, opcje in sieci.items() if opcje and "ipv4_address" in opcje}


def uslugi_aktywow(*tabele: list[dict[str, str]]) -> dict[str, str]:
    """Aktywo → usługa z kolumny „W labie” (wartość dokładnie `nazwa`); późniejsza tabela ma pierwszeństwo."""
    mapa: dict[str, str] = {}
    for wiersze in tabele:
        for aktywo in wiersze:
            if m := re.fullmatch(r"`([\w-]+)`", aktywo["W labie"]):
                mapa[aktywo["ID"]] = m.group(1)
            else:
                mapa.pop(aktywo["ID"], None)
    return mapa


def lancuchy_forward(zapora: str) -> dict[str, list[str]]:
    """Łańcuchy zapory z hakiem `forward` (po treści, nie po nazwie): nazwa → niepuste wiersze ciała."""
    plik = KORZEN / "lab/v1" / zapora / "nftables.nft"
    lancuchy: dict[str, list[str]] = {}
    biezacy = None
    for linia in plik.read_text(encoding="utf-8").splitlines():
        if m := LANCUCH.match(linia):
            biezacy = lancuchy.setdefault(m.group(1), [])
        elif biezacy is not None and linia.strip() == "}":
            biezacy = None
        elif biezacy is not None and linia.strip():
            biezacy.append(linia)
    haczyki = {
        n: w for n, w in lancuchy.items() if any(HAK_FORWARD.search(x) for x in w if not x.lstrip().startswith("#"))
    }
    return haczyki


def linie_forward(zapora: str) -> list[str]:
    """Wiersze ciał wszystkich łańcuchów z hakiem `forward`."""
    return [linia for wiersze in lancuchy_forward(zapora).values() for linia in wiersze]


def reguly(zapora: str) -> list[tuple[str | None, str | None, set[str], set[str], set[str]]]:
    """Reguły kanałów z `forward` jako (conduit, kanał, źródła, cele, porty); kanał z ostatniego `# Kn · Cnn`."""
    conduit = kanal = None
    wynik = []
    for linia in linie_forward(zapora):
        if m := KOMENTARZ_KANALU.match(linia):
            conduit, kanal = m.groups()
        elif m := REGULA.match(linia):
            wynik.append((conduit, kanal, *(wartosci(g) for g in m.groups())))
    return wynik


def akceptacje_poza_kanalami(zapora: str) -> list[str]:
    """Wiersze z `accept`, `jump` albo `goto` w łańcuchach `forward`, które nie są regułą kanału, ruchem powrotnym
    ani deklaracją łańcucha (`type … policy …;`)."""
    return [
        linia.strip()
        for linia in linie_forward(zapora)
        if not linia.lstrip().startswith("#")
        and AKCEPTACJA.search(linia)
        and linia.strip() != POWROTNY
        and not REGULA.match(linia)
        and not DEKLARACJA.match(linia)
    ]


COMPOSE_V1 = wczytaj_compose()
SIECI = COMPOSE_V1["networks"]
USLUGI = COMPOSE_V1["services"]

STREFY = {s["ID"]: s for s in tabela(STREFY_MD, "## Strefy")}
NOWE = tabela(STREFY_MD, "## Nowe i zmienione aktywa")
ZAPORY = {z["Zapora"]: z for z in tabela(STREFY_MD, "## Zapory")}
CONDUITY = {k["ID"]: k for k in tabela(STREFY_MD, "## Conduity")}
KANALY = {bez_gwiazdki(k["ID"]): (k, "*" not in k["ID"]) for k in tabela(STREFY_MD, "## Kanały")}
KANALY_BEZ_GWIAZDKI = sorted(k for k, (_, bez) in KANALY.items() if bez)

USLUGA_AKTYWA = uslugi_aktywow(tabela(ARCH / "inwentaryzacja-aktywow.md", "## Tabela aktywów"), NOWE)
STREFA_AKTYWA = {a: s for s, wiersz in STREFY.items() for a in lista(wiersz["Aktywa"])}
STREFY_W_SYMULACJI = {s: w for s, w in STREFY.items() if "*" not in w["Strefa"]}


def sieci_strefy(strefa: str) -> list[str]:
    return [siec for siec in SIECI if siec.startswith(f"z{strefa.removeprefix('Z')}-")]


def adresy_aktywow(aktywa: list[str]) -> set[str]:
    return {adres for a in aktywa for adres in adresy_uslugi(USLUGI[USLUGA_AKTYWA[a]]).values()}


@pytest.mark.parametrize("strefa", sorted(STREFY), ids=str)
def test_kazda_strefa_ma_siec_z_podsiecia(strefa: str) -> None:
    sieci = sieci_strefy(strefa)
    if strefa not in STREFY_W_SYMULACJI:
        assert not sieci, f"{strefa} jest poza symulacją, a compose ma sieć {sieci}"
        return
    assert len(sieci) == 1, f"{strefa}: sieci compose o przedrostku z{strefa[1:]}-: {sieci}"
    podsiec = SIECI[sieci[0]]["ipam"]["config"][0]["subnet"]
    assert podsiec == STREFY[strefa]["Sieć v1"]


def test_compose_nie_ma_sieci_poza_strefami() -> None:
    znane = {siec for s in STREFY_W_SYMULACJI for siec in sieci_strefy(s)}
    assert set(SIECI) == znane


@pytest.mark.parametrize("zapora", ZAPORY_LABU, ids=str)
def test_adresy_zapor_zgodne_z_tabela(zapora: str) -> None:
    oczekiwane = {
        strefa: adres
        for strefa, adres in re.findall(r"(Z\d+) \(([\d.]+)\)", ZAPORY[zapora]["Interfejsy"])
        if strefa in STREFY_W_SYMULACJI
    }
    w_labie = {}
    for siec, adres in adresy_uslugi(USLUGI[zapora]).items():
        (strefa,) = [s for s in STREFY_W_SYMULACJI if siec in sieci_strefy(s)]
        w_labie[strefa] = adres
    assert w_labie == oczekiwane


@pytest.mark.parametrize("usluga", sorted(USLUGI), ids=str)
def test_usluga_jest_aktywem_albo_ma_profil_atak(usluga: str) -> None:
    assert usluga in USLUGA_AKTYWA.values() or "atak" in USLUGI[usluga].get("profiles", []), (
        f"{usluga} nie jest aktywem w kolumnie „W labie” i nie ma profilu atak"
    )


@pytest.mark.parametrize("aktywo", sorted(USLUGA_AKTYWA), ids=str)
def test_aktywo_z_tabeli_ma_usluge_w_compose(aktywo: str) -> None:
    assert USLUGA_AKTYWA[aktywo] in USLUGI, f"{aktywo}: brak usługi {USLUGA_AKTYWA[aktywo]} w compose"


@pytest.mark.parametrize("aktywo", sorted(a for a in USLUGA_AKTYWA if a in STREFA_AKTYWA), ids=str)
def test_adres_uslugi_w_podsieci_strefy(aktywo: str) -> None:
    adresy = adresy_uslugi(USLUGI[USLUGA_AKTYWA[aktywo]])
    assert adresy, f"{aktywo}: usługa nie ma adresu IPv4"
    podsiec = ipaddress.ip_network(STREFY[STREFA_AKTYWA[aktywo]]["Sieć v1"])
    for adres in adresy.values():
        assert ipaddress.ip_address(adres) in podsiec, f"{aktywo}: {adres} poza {podsiec}"


@pytest.mark.parametrize("zapora", ZAPORY_LABU, ids=str)
def test_forward_ma_tylko_reguly_kanalow(zapora: str) -> None:
    obce = akceptacje_poza_kanalami(zapora)
    assert not obce, f"{zapora}: reguła accept poza kanałem (brak `# Kn · Cnn` albo inny kształt): {obce}"


@pytest.mark.parametrize("zapora", ZAPORY_LABU, ids=str)
def test_forward_ma_polityke_drop(zapora: str) -> None:
    lancuchy = lancuchy_forward(zapora)
    assert len(lancuchy) == 1, f"{zapora}: łańcuchy z hakiem forward: {sorted(lancuchy)} (ma być dokładnie jeden)"
    (wiersze,) = lancuchy.values()
    (deklaracja,) = [w for w in wiersze if HAK_FORWARD.search(w) and not w.lstrip().startswith("#")]
    assert "policy drop;" in deklaracja, f"{zapora}: {deklaracja.strip()}"


@pytest.mark.parametrize("zapora", ZAPORY_LABU, ids=str)
def test_reguly_zapor_maja_kanal(zapora: str) -> None:
    znalezione = reguly(zapora)
    assert znalezione, f"{zapora}: nie znaleziono żadnej reguły kanału"
    for conduit, kanal, saddr, daddr, porty in znalezione:
        assert kanal in KANALY, f"{zapora}: reguła bez kanału z tabeli (komentarz `# Kn · Cnn`): {kanal}"
        opis = KANALY[kanal][0]
        assert opis["Conduit"] == conduit, f"{kanal}: komentarz wskazuje {conduit}"
        assert CONDUITY[conduit]["Zapora"] == zapora, f"{kanal} należy do conduitu na zaporze innej niż {zapora}"
        dozwolone = {int(p) for p in re.findall(r"(\d+)/tcp", opis["Protokół i port"])}
        assert {int(p) for p in porty} <= dozwolone, f"{kanal}: porty {porty} spoza {dozwolone}"
        skad, dokad = strony(opis["Źródło → cel"])
        for adresy, strony_kanalu in ((saddr, skad), (daddr, dokad)):
            podsieci = [ipaddress.ip_network(STREFY[STREFA_AKTYWA[e]]["Sieć v1"]) for e in strony_kanalu]
            for adres in adresy:
                siec = ipaddress.ip_network(adres, strict=False)
                assert any(siec.subnet_of(p) for p in podsieci), f"{kanal}: {adres} poza strefami {strony_kanalu}"


@pytest.mark.parametrize("kanal", KANALY_BEZ_GWIAZDKI, ids=str)
def test_kanal_bez_gwiazdki_ma_regule(kanal: str) -> None:
    opis = KANALY[kanal][0]
    zapora = CONDUITY[opis["Conduit"]]["Zapora"]
    skad, dokad = strony(opis["Źródło → cel"])
    oczekiwane = (
        adresy_aktywow(skad),
        adresy_aktywow(dokad),
        {int(port) for port in re.findall(r"(\d+)/tcp", opis["Protokół i port"])},
    )
    reguly_kanalu = [r for r in reguly(zapora) if r[1] == kanal]
    assert reguly_kanalu, f"{kanal}: brak reguły na {zapora}"
    w_labie = (
        set().union(*(r[2] for r in reguly_kanalu)),
        set().union(*(r[3] for r in reguly_kanalu)),
        {int(p) for r in reguly_kanalu for p in r[4]},
    )
    assert w_labie == oczekiwane


BROKERY_MQTT = ("mosquitto.conf", "idmz.conf", "chmura.conf")


@pytest.mark.parametrize("konfiguracja", BROKERY_MQTT, ids=str)
def test_brokery_wymagaja_certyfikatu_klienta(konfiguracja: str) -> None:
    """T25 (KO13): każdy broker v1 wymaga certyfikatu klienta, bierze CN jako konto i nie ma pliku haseł."""
    linie = (KORZEN / "lab/v1/mosquitto" / konfiguracja).read_text(encoding="utf-8").splitlines()
    ustawienia = {linia.split()[0]: linia.split()[1:] for linia in linie if linia.strip() and not linia.startswith("#")}
    assert ustawienia.get("require_certificate") == ["true"]
    assert ustawienia.get("use_identity_as_username") == ["true"]
    assert ustawienia.get("allow_anonymous") == ["false"]
    assert "password_file" not in ustawienia


def test_klienci_mqtt_loguja_sie_certyfikatem_swojego_konta() -> None:
    """T25: usługa v1 z MQTT_HOST ma certyfikat klienta z katalogu swojego konta i żadnych haseł (env_file)."""
    compose = yaml.safe_load((KORZEN / "lab/v1/compose.yaml").read_text(encoding="utf-8"))
    klienci = {}
    for nazwa, usluga in compose["services"].items():
        assert "env_file" not in usluga, f"{nazwa}: env_file z hasłem (od T25 tylko certyfikaty)"
        srodowisko = usluga.get("environment") or {}
        if "MQTT_CERT" not in srodowisko:
            continue
        konto = Path(srodowisko["MQTT_CERT"]).stem
        assert srodowisko["MQTT_KEY"] == f"/certs/klient/{konto}.key"
        assert f"./certs/klienci/{konto}:/certs/klient:ro" in usluga["volumes"], f"{nazwa}: brak certyfikatu {konto}"
        klienci[nazwa] = konto
    assert klienci == {"cnc-1": "cnc-1", "cnc-2": "cnc-2", "plc-odpylanie": "plc-odpylanie", "hmi": "hmi"}
    acl = (KORZEN / "lab/v1/mosquitto/acl").read_text(encoding="utf-8")
    assert {f"user {konto}" for konto in klienci.values()} <= set(acl.splitlines())
