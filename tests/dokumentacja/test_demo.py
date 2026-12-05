"""Scenariusz demo (T24, docs/demo.md) musi dać się wykonać poleceniami z repozytorium, bez budowania obrazów.

Test czyta docs/demo.md, Makefile, workflow demo.yml i README. Pilnuje, żeby:
- każde `make <cel>` z demo.md i z workflow demo.yml istniało w Makefile,
- rejestr obrazów w demo.md i w demo.yml był tym, do którego publikuje CI (PUBLIKUJ_REJESTR),
- lab w demo startował z BUDUJ=nie (w demo.md i w workflow), a workflow sprawdzał podpisy przed pobraniem obrazów,
- tożsamość podpisu w `make demo-weryfikuj` była tą samą, którą podaje README dla `cosign verify`,
- `make pull` pobierał też obrazy dashboardu, a paczka planu B nie trafiała do Gita.
"""

import re

import yaml

from pomocnicze.markdown import KORZEN

DEMO = (KORZEN / "docs/demo.md").read_text(encoding="utf-8")
MAKEFILE = (KORZEN / "Makefile").read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load((KORZEN / ".github/workflows/demo.yml").read_text(encoding="utf-8"))
README = (KORZEN / "README.md").read_text(encoding="utf-8")

CELE = set(re.findall(r"^([a-z0-9][a-z0-9-]*):", MAKEFILE, flags=re.M))
REJESTR = re.search(r"^PUBLIKUJ_REJESTR \?= (\S+)$", MAKEFILE, flags=re.M).group(1)
KROKI = [krok.get("run", "") for krok in WORKFLOW["jobs"]["demo"]["steps"]]


def cele_make(tekst: str) -> set[str]:
    """Cele z wywołań `make a b ZMIENNA=x`: słowa po `make` do pierwszego przypisania zmiennej."""
    cele = set()
    for linia in re.findall(r"\bmake ([^`\n|]+)", tekst):
        for slowo in linia.split():
            if "=" in slowo or not re.fullmatch(r"[a-z][a-z0-9-]*", slowo):
                break
            cele.add(slowo)
    return cele


def test_cele_z_demo_istnieja():
    brak = cele_make(DEMO) - CELE
    assert not brak, f"docs/demo.md: brak celów w Makefile: {sorted(brak)}"


def test_cele_z_workflow_istnieja():
    brak = cele_make("\n".join(KROKI)) - CELE
    assert not brak, f"demo.yml: brak celów w Makefile: {sorted(brak)}"


def test_rejestr_jak_publikacja():
    assert set(re.findall(r"WT_REJESTR=(\S+)", DEMO)) == {REJESTR}
    assert WORKFLOW["env"]["WT_REJESTR"] == REJESTR


def test_bez_budowania():
    for linia in re.findall(r"^make v[01]-up\S* .*$", DEMO, flags=re.M):
        assert "BUDUJ=nie" in linia, linia
    assert "export WT_REJESTR=" in DEMO and "BUDUJ=nie" in DEMO
    assert WORKFLOW["jobs"]["demo"]["env"]["BUDUJ"] == "nie"


def test_workflow_weryfikuje_podpisy_przed_pobraniem():
    assert KROKI.index("make demo-weryfikuj") < KROKI.index("make pull")
    assert "make test-v0" in KROKI and "make test-v1" in KROKI


def test_tozsamosc_podpisu_jak_w_readme():
    tozsamosc = re.search(r"^PUBLIKUJ_TOZSAMOSC := (\S+)\$$", MAKEFILE, flags=re.M).group(1)
    assert f"--certificate-identity-regexp '{tozsamosc}'" in README
    assert "$(PUBLIKUJ_TOZSAMOSC)" in MAKEFILE.split("demo-weryfikuj:")[1].split("\n\n")[0]


def test_pull_obejmuje_dashboard_a_paczka_poza_gitem():
    assert "$(MONITORING) pull" in MAKEFILE.split("\npull:")[1].split("\n\n")[0]
    assert re.search(r"^demo/$", (KORZEN / ".gitignore").read_text(), flags=re.M)
