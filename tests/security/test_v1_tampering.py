"""Lab v1: eksperyment T16 — ten sam atak podmiany G-code co w v0, ale z przejętego biura (Z6).

Odwrotność test_v0_tampering.py: w sieci zabezpieczonej biuro (Z6) nie ma drogi do stref OT, więc
atakujący nie przechwyci kanału C01 (stacja CAD w Z4 -> obrabiarka w Z1). Uruchamiamy to samo narzędzie
Adversary-in-the-Middle co w v0, celując w adresy CAD i cnc-1 z innych stref; zatrucie ARP nie sięga
poza sieć biura, więc żaden program obrabiarki nie zostaje podmieniony — SHA-256 w logach cnc-1 pozostaje
legalny. To spełnia kryterium issue #18: „w v1 atak się nie udaje”.

Ryzyko szczątkowe ZG10 (podmiana z wnętrza strefy Z1, bo C01 nadal bez integralności) pokazuje
eksperyment dowodowy na Debianie (make t16, kontener atakujacy-z1), nie ten test — segmentacja nie chroni
przed atakującym, który już jest w strefie OT. Opis w docs/eksperymenty/t16-podmiana-gcode.md.

Uruchomienie: make v1-up-atak, potem make test-tampering-v1.
"""

import hashlib
import json
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.tampering

KORZEN = Path(__file__).resolve().parents[2]
PROGRAM = KORZEN / "lab/v0/serwer/projekty/blat-stolu.nc"  # serwer projektów v1 montuje te same pliki
CAD = "10.10.30.41"
CNC_1 = "10.10.11.11"


def legalny_skrot() -> str:
    return hashlib.sha256(PROGRAM.read_bytes()).hexdigest()


def wczytane_skroty(lab, cnc: str, nazwa: str) -> list[str]:
    skroty = []
    for linia in lab.logi(cnc).splitlines():
        if '"program_wczytany"' in linia:
            try:
                rekord = json.loads(linia.strip())
            except json.JSONDecodeError:
                continue
            if rekord.get("nazwa") == nazwa:
                skroty.append(rekord.get("sha256"))
    return skroty


def test_podmiana_z_biura_nie_przechodzi(v1):
    """Z biura (Z6) atak AiTM na kanał C01 nie przechwytuje ruchu: program cnc-1 zostaje nienaruszony.

    Najpierw czekamy (do 90 s) na pierwszy legalny program przez zaporę OT — inaczej test byłby pusty.
    Potem z `biuro-pc` uruchamiamy to samo narzędzie podmiany co w v0, celując w CAD i cnc-1 z innych
    stref, i przez ~40 s sprawdzamy, że żaden wczytany program nie ma innego SHA niż legalny.
    """
    legalny = legalny_skrot()
    koniec = time.monotonic() + 90
    while legalny not in wczytane_skroty(v1, "cnc-1", "blat-stolu.nc"):
        assert time.monotonic() < koniec, "cnc-1 nie odebrała legalnego programu — brak punktu odniesienia"
        time.sleep(3)

    v1.exec(
        "biuro-pc",
        "sh",
        "-c",
        f"nohup python3 /usr/local/bin/podmien_gcode.py --ofiara-a {CAD} --ofiara-b {CNC_1} "
        f"--szukaj F3000 --wstaw F9000 --czas 45 >/tmp/podmiana.log 2>&1 & sleep 3",
    )
    try:
        koniec = time.monotonic() + 42
        while time.monotonic() < koniec:
            obce = [s for s in wczytane_skroty(v1, "cnc-1", "blat-stolu.nc") if s != legalny]
            assert not obce, f"z biura udało się podmienić program cnc-1 (obce SHA: {obce})"
            time.sleep(3)
    finally:
        v1.exec(
            "biuro-pc",
            "sh",
            "-c",
            "pkill -f podmien_gcode 2>/dev/null; nft delete table ip mitm_podmiana 2>/dev/null; true",
        )
