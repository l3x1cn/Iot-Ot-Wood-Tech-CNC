#!/usr/bin/env python3
"""T17: oś czasu incydentu podmiany G-code z surowych śladów zebranych przez `make t17`.

Czyta z katalogu dowodów (domyślnie evidence/etap-4/po-korekcie) pliki `t17-*` zapisane przez
scripts/logi_incydentu_t17.sh i składa z nich:
  - t17-os-czasu.md          oś czasu i wskaźniki incydentu (do sprawozdania i do opisu w README),
  - t17-zdarzenia.jsonl      te same zdarzenia jako JSON, jedno na linię (wejście dla dashboardu T27),
  - t17-telemetria-cnc.csv   telemetria obrabiarek z etykietą normalny/atak (dane pod AI w Etapie 5).

Wskaźniki (każdy z innego źródła, żeby detektor nie zależał od jednego logu):
  W1 zatrucie ARP          pcap strefy Z1 i tablice sąsiadów: jeden MAC ogłasza cudzy adres IP,
  W2 obcy nadawca programu obrabiarka przyjmuje POST /program spoza conduitu K1 (nie od stacji CAD),
  W3 rozjazd SHA-256       obrabiarka wczytała program o innym skrócie niż wysłała stacja CAD,
  W4 przeciążenie wrzeciona prąd wrzeciona powyżej progu 20 A (log obrabiarki i telemetria z brokera),
  W5 program odrzucony   obrabiarka odrzuca program bez poprawnego podpisu wydania (KO11, `program_odrzucony`).

Po korekcie architektury (T34) kanał C01 idzie po HTTPS 8443, więc nagranie nie ma żądań POST /program;
zamiast nich `t17-pcap-tls.tsv` z powitaniami TLS (ClientHello) na 8443, a W2 daje też nadawca spoza conduitu
w zdarzeniach `program_odrzucony` i `blad_polaczenia` obrabiarki.

Moduł nie ma zależności spoza biblioteki standardowej (uruchamia się na hoście labu i w testach).
"""

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

PROG_PRZECIAZENIA = 20.0  # [A], ten sam próg co PRAD_PRZECIAZENIE w wtsim.cnc
CAD = "10.10.30.41"  # stacja CAD/CAM: jedyny dozwolony nadawca programu (conduit K1, kanał C01)

WSKAZNIKI = {
    "W1": "zatrucie ARP w strefie Z1",
    "W2": "program od nadawcy spoza conduitu K1",
    "W3": "rozjazd SHA-256 programu (CAD ≠ obrabiarka)",
    "W4": "przeciążenie wrzeciona (prąd > 20 A)",
    "W5": "program odrzucony przez obrabiarkę (KO11: brak lub zły podpis)",
}

KOLUMNY_TELEMETRII = [
    "ts",
    "cnc",
    "pracuje",
    "program",
    "sha256",
    "linia",
    "wrzeciono",
    "obroty_rpm",
    "posuw_mm_min",
    "z_mm",
    "prad_A",
    "temperatura_C",
    "etykieta",
]


@dataclass
class Zdarzenie:
    ts: datetime
    zrodlo: str
    zdarzenie: str
    opis: str
    wskaznik: str = ""
    dane: dict = field(default_factory=dict)

    def jako_json(self) -> dict:
        rekord = asdict(self)
        rekord["ts"] = iso(self.ts)
        return rekord


def czas(wartosc: str | float) -> datetime:
    """Czas z logów labu jako UTC: ISO z %z albo Z, ISO bez strefy (broker, UTC) albo epoka (tshark)."""
    if isinstance(wartosc, (int, float)) or re.fullmatch(r"\d+(\.\d+)?", str(wartosc).strip()):
        return datetime.fromtimestamp(float(wartosc), tz=UTC)
    tekst = str(wartosc).strip().replace("Z", "+0000")
    for wzor in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S"):
        try:
            wynik = datetime.strptime(tekst, wzor)
        except ValueError:
            continue
        return wynik.replace(tzinfo=UTC) if wynik.tzinfo is None else wynik.astimezone(UTC)
    raise ValueError(f"nieznany format czasu: {wartosc!r}")


def iso(chwila: datetime) -> str:
    return chwila.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def czytaj(plik: Path) -> str:
    return plik.read_text(encoding="utf-8", errors="replace") if plik.exists() else ""


def rekordy_json(tekst: str) -> list[dict]:
    """Rekordy JSON symulatorów (po jednym na linię); inne linie (np. komunikaty startowe) pomijamy."""
    wynik = []
    for linia in tekst.splitlines():
        linia = linia.strip()
        if linia.startswith("{"):
            try:
                rekord = json.loads(linia)
            except json.JSONDecodeError:
                continue
            if "ts" in rekord and "zdarzenie" in rekord:
                wynik.append(rekord)
    return wynik


def skrot_z_odpowiedzi(odpowiedz: str) -> str | None:
    """SHA-256 potwierdzony przez obrabiarkę w odpowiedzi na POST /program (pole `odpowiedz` stacji CAD)."""
    try:
        return json.loads(odpowiedz).get("sha256")
    except (json.JSONDecodeError, AttributeError, TypeError):
        trafienie = re.search(r'"sha256":\s*"([0-9a-f]{64})"', odpowiedz or "")
        return trafienie.group(1) if trafienie else None


def legalne_skroty(cad: list[dict], legalny: str | None) -> dict[str, set[str]]:
    """Skróty legalnych programów: wysłane przez stację CAD (jej widok pliku) plus podany skrót odniesienia."""
    wynik: dict[str, set[str]] = {}
    for rekord in cad:
        if rekord["zdarzenie"] == "program_wyslany":
            wynik.setdefault(rekord.get("nazwa", ""), set()).add(rekord.get("sha256"))
    if legalny:
        wynik.setdefault("blat-stolu.nc", set()).add(legalny)
    return wynik


def zdarzenia_cad(cad: list[dict]) -> list[Zdarzenie]:
    wynik = []
    for r in cad:
        if r["zdarzenie"] == "program_wyslany":
            potwierdzony = skrot_z_odpowiedzi(r.get("odpowiedz", ""))
            rozjazd = potwierdzony is not None and potwierdzony != r.get("sha256")
            opis = f"wysłano {r.get('nazwa')} na {r.get('cnc')} (SHA {r.get('sha256', '')[:12]}…)"
            if rozjazd:
                opis += f", obrabiarka potwierdziła INNY SHA {potwierdzony[:12]}…"
            wynik.append(
                Zdarzenie(
                    czas(r["ts"]),
                    "stacja CAD",
                    "program_wyslany",
                    opis,
                    "W3" if rozjazd else "",
                    {
                        "cnc": r.get("cnc"),
                        "nazwa": r.get("nazwa"),
                        "sha256": r.get("sha256"),
                        "potwierdzony": potwierdzony,
                    },
                )
            )
        elif r["zdarzenie"] == "blad_wysylki":
            wynik.append(
                Zdarzenie(czas(r["ts"]), "stacja CAD", "blad_wysylki", f"{r.get('cnc')}: {r.get('blad')}", "", {})
            )
    return wynik


def zdarzenia_cnc(cnc: list[dict], legalne: dict[str, set[str]], nadawca: str = CAD) -> list[Zdarzenie]:
    wynik = []
    for r in cnc:
        z, zrodlo = r["zdarzenie"], r.get("zrodlo", "cnc")
        if z == "program_wczytany":
            nazwa, skrot = r.get("nazwa"), r.get("sha256", "")
            obcy_skrot = bool(legalne.get(nazwa)) and skrot not in legalne[nazwa]
            obcy_nadawca = r.get("nadawca") != nadawca
            opis = f"wczytano {nazwa} od {r.get('nadawca')} (SHA {skrot[:12]}…, ruchów {r.get('ruchy')})"
            wskazniki = ",".join(w for w, jest in (("W2", obcy_nadawca), ("W3", obcy_skrot)) if jest)
            dane = {"nazwa": nazwa, "sha256": skrot, "nadawca": r.get("nadawca"), "legalny": not obcy_skrot}
            wynik.append(Zdarzenie(czas(r["ts"]), zrodlo, z, opis, wskazniki, dane))
        elif z == "program_odrzucony":
            obcy_nadawca = r.get("nadawca") != nadawca
            opis = (
                f"odrzucono {r.get('nazwa')} od {r.get('nadawca')} (powód {r.get('powod')}, "
                f"SHA {str(r.get('sha256', ''))[:12]}…)"
            )
            wskazniki = "W2,W5" if obcy_nadawca else "W5"
            dane = {
                "nazwa": r.get("nazwa"),
                "sha256": r.get("sha256"),
                "nadawca": r.get("nadawca"),
                "powod": r.get("powod"),
            }
            wynik.append(Zdarzenie(czas(r["ts"]), zrodlo, z, opis, wskazniki, dane))
        elif z == "blad_polaczenia":
            obcy_nadawca = r.get("nadawca") != nadawca
            opis = f"zerwane połączenie od {r.get('nadawca')}: {r.get('blad')}"
            dane = {"nadawca": r.get("nadawca")}
            wynik.append(Zdarzenie(czas(r["ts"]), zrodlo, z, opis, "W2" if obcy_nadawca else "", dane))
        elif z == "przeciazenie_wrzeciona":
            opis = f"przeciążenie wrzeciona: {r.get('prad_A')} A (program {r.get('program')})"
            wynik.append(Zdarzenie(czas(r["ts"]), zrodlo, z, opis, "W4", {"prad_A": r.get("prad_A")}))
        elif z in ("program_zakonczony", "komenda_mqtt", "start"):
            opis = {
                "program_zakonczony": f"koniec programu {r.get('nazwa')} (SHA {str(r.get('sha256'))[:12]}…)",
                "komenda_mqtt": f"komenda MQTT {r.get('komenda')}",
                "start": "start obrabiarki",
            }[z]
            wynik.append(Zdarzenie(czas(r["ts"]), zrodlo, z, opis, "", {}))
    return wynik


def telemetria(tekst: str, legalne: dict[str, set[str]]) -> list[dict]:
    """Wiersze telemetrii z subskrypcji brokera (`czas<TAB>temat<TAB>JSON`) z etykietą normalny/atak.

    Etykieta „atak”: obrabiarka pracuje na programie, którego skrót nie jest legalny (podmieniony w locie).
    Bieg jałowy po podmienionym programie jest „normalny” — prąd nie różni się od zwykłego postoju.
    """
    wiersze = []
    for linia in tekst.splitlines():
        czesci = linia.split("\t", 2)
        if len(czesci) != 3:
            continue
        try:
            stan = json.loads(czesci[2])
            chwila = czas(czesci[0])
        except (json.JSONDecodeError, ValueError):
            continue
        program, skrot = stan.get("program"), stan.get("sha256")
        podmieniony = bool(skrot) and bool(legalne.get(program)) and skrot not in legalne[program]
        wiersz = {k: stan.get(k) for k in KOLUMNY_TELEMETRII if k not in ("ts", "etykieta")}
        wiersz["cnc"] = stan.get("cnc") or czesci[1].split("/")[-2]
        wiersz["ts"] = iso(chwila)
        wiersz["etykieta"] = "atak" if podmieniony and stan.get("pracuje") else "normalny"
        wiersze.append(wiersz)
    return wiersze


def zdarzenia_telemetrii(wiersze: list[dict]) -> list[Zdarzenie]:
    """Przejścia prądu przez próg przeciążenia (wejście i wyjście) dla każdej obrabiarki."""
    wynik, nad = [], {}
    for w in wiersze:
        prad = float(w.get("prad_A") or 0.0)
        cnc = w["cnc"]
        teraz = prad > PROG_PRZECIAZENIA
        if teraz and not nad.get(cnc):
            opis = f"{cnc}: prąd {prad} A > {PROG_PRZECIAZENIA:.0f} A przy posuwie {w.get('posuw_mm_min')} mm/min"
            dane = {"cnc": cnc, "prad_A": prad, "posuw_mm_min": w.get("posuw_mm_min"), "z_mm": w.get("z_mm")}
            wynik.append(Zdarzenie(czas(w["ts"]), "broker A14 (telemetria)", "prad_ponad_prog", opis, "W4", dane))
        elif not teraz and nad.get(cnc):
            wynik.append(
                Zdarzenie(czas(w["ts"]), "broker A14 (telemetria)", "prad_ponizej_progu", f"{cnc}: prąd {prad} A")
            )
        nad[cnc] = teraz
    return wynik


def zdarzenia_arp_pcap(tekst: str) -> list[Zdarzenie]:
    """Odpowiedzi ARP z nagrania (`epoka<TAB>eth.src<TAB>ip nadawcy<TAB>ip celu`).

    Podejrzane ogłoszenie: adres IP ogłaszany przez inny MAC niż za pierwszym razem w nagraniu (jak arpwatch)
    albo MAC ogłaszający więcej niż jeden adres IP. Zdarzenie powstaje dla pierwszego podejrzanego ogłoszenia
    każdej pary (MAC, IP), więc prawowity właściciel adresu nie jest oznaczany.
    """
    ogloszenia = []
    for linia in tekst.splitlines():
        czesci = linia.split("\t")
        if len(czesci) < 3 or not czesci[0].strip():
            continue
        ogloszenia.append((czas(czesci[0]), czesci[1].lower(), czesci[2], czesci[3] if len(czesci) > 3 else ""))
    mac_dla_ip: dict[str, set[str]] = {}
    ip_dla_mac: dict[str, set[str]] = {}
    pierwszy_mac: dict[str, str] = {}
    for _, mac, ip, _ in ogloszenia:
        pierwszy_mac.setdefault(ip, mac)
        mac_dla_ip.setdefault(ip, set()).add(mac)
        ip_dla_mac.setdefault(mac, set()).add(ip)
    wynik, widziane, licznik = [], set(), {}
    for chwila, mac, ip, cel in ogloszenia:
        if mac == pierwszy_mac[ip] and len(ip_dla_mac[mac]) < 2:
            continue
        licznik[(mac, ip)] = licznik.get((mac, ip), 0) + 1
        if (mac, ip) in widziane:
            continue
        widziane.add((mac, ip))
        inne = sorted(mac_dla_ip[ip] - {mac})
        opis = f"{mac} ogłasza {ip} (do {cel or '?'})"
        if inne:
            opis += f"; ten adres ogłasza też {', '.join(inne)}"
        if len(ip_dla_mac[mac]) > 1:
            opis += f"; ten MAC ogłasza {len(ip_dla_mac[mac])} adresy: {', '.join(sorted(ip_dla_mac[mac]))}"
        wynik.append(Zdarzenie(chwila, "pcap Z1", "arp_konflikt", opis, "W1", {"mac": mac, "ip": ip}))
    for z in wynik:
        z.dane["ogloszen"] = licznik[(z.dane["mac"], z.dane["ip"])]
    return wynik


def zdarzenia_http_pcap(tekst: str, nadawca: str = CAD) -> list[Zdarzenie]:
    """Żądania POST /program w nagraniu Z1 (`epoka<TAB>eth.src<TAB>ip.src<TAB>ip.dst<TAB>uri<TAB>długość`)."""
    wynik = []
    for linia in tekst.splitlines():
        c = linia.split("\t")
        if len(c) < 5 or not c[0].strip():
            continue
        obcy = c[2] != nadawca
        opis = f"POST {c[4]} {c[2]} → {c[3]} (MAC {c[1]}, {c[5] if len(c) > 5 else '?'} B)"
        dane = {"mac": c[1].lower(), "src": c[2], "dst": c[3]}
        wynik.append(Zdarzenie(czas(c[0]), "pcap Z1", "http_post_program", opis, "W2" if obcy else "", dane))
    return wynik


def zdarzenia_tls_pcap(tekst: str, nadawca: str = CAD) -> list[Zdarzenie]:
    """Powitania TLS (ClientHello) na 8443 w nagraniu Z1 (`epoka<TAB>eth.src<TAB>ip.src<TAB>ip.dst<TAB>port`).

    Po KO11 kanał C01 jest szyfrowany, więc z nagrania widać tylko, kto otwiera sesję TLS do obrabiarki:
    nadawca inny niż stacja CAD (przez zaporę fw-ot) to połączenie spoza conduitu K1 (W2).
    """
    wynik = []
    for linia in tekst.splitlines():
        c = linia.split("\t")
        if len(c) < 4 or not c[0].strip():
            continue
        obcy = c[2] != nadawca
        port = c[4] if len(c) > 4 and c[4] else "?"
        opis = f"TLS ClientHello {c[2]} → {c[3]}:{port} (MAC {c[1]})"
        dane = {"mac": c[1].lower(), "src": c[2], "dst": c[3]}
        wynik.append(Zdarzenie(czas(c[0]), "pcap Z1", "tls_client_hello", opis, "W2" if obcy else "", dane))
    return wynik


def migawki(tekst: str) -> list[tuple[datetime, str, str]]:
    """Sekcje migawek (`## <czas> <etykieta>`) z plików t17-arp.txt i t17-zapora-fw-ot.txt."""
    wynik = []
    for sekcja in re.split(r"^## ", tekst, flags=re.M)[1:]:
        naglowek, _, tresc = sekcja.partition("\n")
        chwila, _, etykieta = naglowek.partition(" ")
        wynik.append((czas(chwila), etykieta.strip(), tresc))
    return wynik


def zdarzenia_arp_tablic(tekst: str) -> list[Zdarzenie]:
    """Tablice sąsiadów fw-ot (`ip neigh`) i cnc-1 (`/proc/net/arp`) w migawkach przed, w trakcie i po ataku.

    Podejrzane: adres IP, którego MAC różni się od pierwszej migawki (jak arpwatch), albo jeden MAC
    przypisany kilku adresom IP w tej samej migawce.
    """
    wynik, odniesienie = [], {}
    for chwila, etykieta, tresc in migawki(tekst):
        for host, blok in re.findall(r"^# (\S+): [^\n]*\n(.*?)(?=^# |\Z)", tresc, flags=re.M | re.S):
            pary = [
                (ip, mac.lower())
                for ip, mac in re.findall(
                    r"^(\d+\.\d+\.\d+\.\d+)\s.*?((?:[0-9a-f]{2}:){5}[0-9a-f]{2})", blok, re.M | re.I
                )
                if mac != "00:00:00:00:00:00"
            ]
            baza = odniesienie.setdefault(host, {})
            zmiany = [f"{ip}: {baza[ip]} → {mac}" for ip, mac in pary if ip in baza and baza[ip] != mac]
            for ip, mac in pary:
                baza.setdefault(ip, mac)
            ip_dla_mac: dict[str, list[str]] = {}
            for ip, mac in pary:
                ip_dla_mac.setdefault(mac, []).append(ip)
            wspolne = [f"{mac} = {', '.join(sorted(ips))}" for mac, ips in ip_dla_mac.items() if len(ips) > 1]
            if zmiany or wspolne:
                opis = f"{etykieta}: " + "; ".join(
                    ([f"zmiana MAC {', '.join(zmiany)}"] if zmiany else [])
                    + ([f"jeden MAC dla kilku IP {', '.join(wspolne)}"] if wspolne else [])
                )
                dane = {"zmiany": zmiany, "wspolne": wspolne}
                wynik.append(Zdarzenie(chwila, host, "arp_tablica", opis, "W1", dane))
            else:
                opis = f"{etykieta}: tablica ARP spójna ({len(pary)} wpisów)"
                wynik.append(Zdarzenie(chwila, host, "arp_tablica", opis))
    return wynik


def liczniki_zapory(tekst: str) -> list[Zdarzenie]:
    """Liczniki reguły `drop` zapory fw-ot w migawkach: ile pakietów odrzuciła w czasie incydentu."""
    wynik, poprzedni = [], None
    for chwila, etykieta, tresc in migawki(tekst):
        trafienie = re.search(r'log prefix "fw-ot drop ".*?counter packets (\d+) bytes (\d+)', tresc)
        if not trafienie:
            continue
        pakiety = int(trafienie.group(1))
        opis = f"{etykieta}: reguła drop {pakiety} pakietów"
        if poprzedni is not None:
            opis += f" (+{pakiety - poprzedni} od poprzedniej migawki)"
        wynik.append(Zdarzenie(chwila, "zapora fw-ot", "licznik_drop", opis, "", {"pakiety": pakiety}))
        poprzedni = pakiety
    return wynik


def zdarzenia_brokera(tekst: str) -> list[Zdarzenie]:
    """Połączenia i rozłączenia klientów w logu brokera A14 (`<czas>: <komunikat>`)."""
    wynik = []
    for linia in tekst.splitlines():
        trafienie = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d):\s+(.*)$", linia.strip())
        if not trafienie:
            continue
        komunikat = trafienie.group(2)
        if re.search(r"New client connected|disconnected|Client .* closed|not authori[sz]ed|denied", komunikat, re.I):
            wynik.append(Zdarzenie(czas(trafienie.group(1)), "broker A14 (log)", "polaczenie_mqtt", komunikat))
    return wynik


def zdarzenia_konsoli(tekst: str) -> list[Zdarzenie]:
    """Linie konsoli atakującego (`<czas> <komunikat>`): przebieg ataku, nie wskaźnik po stronie ofiary."""
    wynik = []
    for linia in tekst.splitlines():
        trafienie = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4})\s+(.*)$", linia.strip())
        if trafienie:
            wynik.append(Zdarzenie(czas(trafienie.group(1)), "atakujący (konsola)", "atak", trafienie.group(2)))
    return wynik


def okno_ataku(konsola: list[Zdarzenie]) -> tuple[datetime | None, datetime | None]:
    starty = [z.ts for z in konsola if "start" in z.opis or "AiTM" in z.opis]
    konce = [z.ts for z in konsola if "koniec" in z.opis]
    return (min(starty) if starty else None, max(konce) if konce else None)


def podsumowanie_wskaznikow(zdarzenia: list[Zdarzenie], start: datetime | None) -> list[dict]:
    wynik = []
    for kod, nazwa in WSKAZNIKI.items():
        trafienia = [z for z in zdarzenia if kod in z.wskaznik.split(",")]
        pierwsze = min((z.ts for z in trafienia), default=None)
        zrodla = sorted({z.zrodlo for z in trafienia})
        wynik.append(
            {
                "kod": kod,
                "nazwa": nazwa,
                "liczba": len(trafienia),
                "pierwsze": iso(pierwsze) if pierwsze else "—",
                "po_starcie_s": int((pierwsze - start).total_seconds()) if pierwsze and start else None,
                "zrodla": ", ".join(zrodla) if zrodla else "—",
            }
        )
    return wynik


def zbuduj(katalog: Path, legalny: str | None = None, nadawca: str = CAD) -> dict:
    """Wszystkie zdarzenia, telemetria i podsumowanie z plików t17-* w katalogu."""
    cad = rekordy_json(czytaj(katalog / "t17-logi-cad-stacja.jsonl"))
    cnc = rekordy_json(czytaj(katalog / "t17-logi-cnc-1.jsonl"))
    legalne = legalne_skroty(cad, legalny)
    wiersze = telemetria(czytaj(katalog / "t17-telemetria.tsv"), legalne)
    konsola = zdarzenia_konsoli(czytaj(katalog / "t17-konsola-atakujacego.txt"))
    zdarzenia = (
        zdarzenia_cad(cad)
        + zdarzenia_cnc(cnc, legalne, nadawca)
        + zdarzenia_telemetrii(wiersze)
        + zdarzenia_arp_pcap(czytaj(katalog / "t17-pcap-arp.tsv"))
        + zdarzenia_http_pcap(czytaj(katalog / "t17-pcap-http.tsv"), nadawca)
        + zdarzenia_tls_pcap(czytaj(katalog / "t17-pcap-tls.tsv"), nadawca)
        + zdarzenia_arp_tablic(czytaj(katalog / "t17-arp.txt"))
        + liczniki_zapory(czytaj(katalog / "t17-zapora-fw-ot.txt"))
        + zdarzenia_brokera(czytaj(katalog / "t17-logi-broker.txt"))
        + konsola
    )
    zdarzenia.sort(key=lambda z: z.ts)
    start, koniec = okno_ataku(konsola)
    return {
        "zdarzenia": zdarzenia,
        "telemetria": wiersze,
        "wskazniki": podsumowanie_wskaznikow(zdarzenia, start),
        "okno": (start, koniec),
        "legalne": legalne,
    }


def markdown(wynik: dict, mac: str | None = None) -> str:
    start, koniec = wynik["okno"]
    wiersze = wynik["telemetria"]
    ataki = [w for w in wiersze if w["etykieta"] == "atak"]
    odrzucone = [z for z in wynik["zdarzenia"] if z.zdarzenie == "program_odrzucony"]
    prad_max = max((float(w["prad_A"] or 0) for w in wiersze), default=0.0)
    linie = [
        "# T17 · Oś czasu incydentu: podmiana G-code w locie z wnętrza strefy Z1 (lab v1)",
        "",
        "Plik wygenerowany przez `scripts/os_czasu_incydentu.py` z surowych śladów `t17-*` (`make t17`). Czas UTC.",
        "",
        f"- Okno ataku (konsola atakującego): {iso(start) if start else '—'} → {iso(koniec) if koniec else '—'}",
        f"- MAC atakującego (`atakujacy-z1` 10.10.11.66): {mac or '—'}",
        f"- Telemetria: {len(wiersze)} próbek, w tym {len(ataki)} z etykietą `atak`; maks. prąd wrzeciona {prad_max} A",
        f"- Programy odrzucone przez obrabiarkę (`program_odrzucony`, KO11): {len(odrzucone)}",
        "",
        "## Wskaźniki incydentu",
        "",
        "| Kod | Wskaźnik | Zdarzeń | Pierwsze | s od startu ataku | Źródła |",
        "|---|---|---|---|---|---|",
    ]
    for w in wynik["wskazniki"]:
        po = "—" if w["po_starcie_s"] is None else str(w["po_starcie_s"])
        linie.append(f"| {w['kod']} | {w['nazwa']} | {w['liczba']} | {w['pierwsze']} | {po} | {w['zrodla']} |")
    linie += ["", "## Oś czasu", "", "| Czas (UTC) | Źródło | Zdarzenie | Opis | Wskaźnik |", "|---|---|---|---|---|"]
    for z in wynik["zdarzenia"]:
        opis = z.opis.replace("|", "\\|")
        linie.append(f"| {iso(z.ts)} | {z.zrodlo} | `{z.zdarzenie}` | {opis} | {z.wskaznik or ''} |")
    return "\n".join(linie) + "\n"


def zapisz(katalog: Path, wynik: dict, mac: str | None = None) -> None:
    (katalog / "t17-os-czasu.md").write_text(markdown(wynik, mac), encoding="utf-8")
    with (katalog / "t17-zdarzenia.jsonl").open("w", encoding="utf-8") as plik:
        for z in wynik["zdarzenia"]:
            plik.write(json.dumps(z.jako_json(), ensure_ascii=False) + "\n")
    with (katalog / "t17-telemetria-cnc.csv").open("w", encoding="utf-8", newline="") as plik:
        pisarz = csv.DictWriter(plik, fieldnames=KOLUMNY_TELEMETRII)
        pisarz.writeheader()
        pisarz.writerows(wynik["telemetria"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Oś czasu incydentu T17 z plików t17-* w katalogu dowodów")
    parser.add_argument("katalog", nargs="?", default="evidence/etap-4/po-korekcie", type=Path)
    parser.add_argument("--legalny", help="SHA-256 legalnego blat-stolu.nc (odniesienie)")
    parser.add_argument("--atakujacy-mac", help="MAC atakującego (tylko do opisu w osi czasu)")
    parser.add_argument("--nadawca", default=CAD, help="jedyny dozwolony nadawca programu (stacja CAD)")
    args = parser.parse_args()
    wynik = zbuduj(args.katalog, args.legalny, args.nadawca)
    zapisz(args.katalog, wynik, args.atakujacy_mac)
    for w in wynik["wskazniki"]:
        print(f"{w['kod']} {w['nazwa']}: {w['liczba']} zdarzeń, pierwsze {w['pierwsze']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
