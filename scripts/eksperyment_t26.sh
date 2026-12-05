#!/usr/bin/env bash
# Eksperyment T26: drugi scenariusz ataku, fałszywa komenda wyłączenia odpylania (ZG16, ZG26, ZG38; KP05).
# Modbus TCP nie ma uwierzytelnienia: zapis cewki 0 (wentylator wyciągowy) PLC odpylania wyłącza wyciąg, a pył
# drzewny na hali rośnie ponad próg alarmu PLC (50 mg/m3, zdarzenie `alarm_stezenie_pylu`). Trzy pozycje
# wzorem T16:
#   A. v0, z przejętego biura (biuro-pc) w płaskiej sieci — zapis przechodzi, pył przekracza próg,
#   B. v1, z przejętego biura (Z6) — połączenia z PLC na 502 nie ma (fw-it nie ma trasy do OT),
#   C. v1, z panelu HMI A10 w Z3 (kanał C05, jedyny klient Modbus PLC) — zapis przechodzi: ryzyko rezydualne.
# Skutek mierzy stężenie pyłu z rejestru 2 PLC, odczytane w kontenerze PLC przez localhost co OKRES s.
# Po każdej pozycji skrypt włącza wentylator z powrotem.
# Wynik w evidence/etap-4/t26/ (inny katalog: T26_WYJSCIE=<katalog>).
#
# Uruchomienie: make t26 (albo workflow `dowody`, cel t26). Oba laby muszą być wyłączone (make v0-down v1-down);
# skrypt je zatrzymuje.
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="${T26_WYJSCIE:-evidence/etap-4/t26}"
SONDA=tests/security/sondy/modbus.py
PROG=50
OKRES=5
CZAS=90
KONSOLA=$OUT/konsola-t26.txt
PYL=$OUT/pyl-t26.csv

mkdir -p "$OUT"
rm -f "$OUT"/*.txt "$OUT"/*.csv
echo "# Eksperyment T26: fałszywa komenda wyłączenia odpylania (cewka 0 PLC). Próg alarmu pyłu: $PROG mg/m3" >"$KONSOLA"
echo "pozycja,czas_s,wentylator,pyl_mg_m3" >"$PYL"

wynik() {
  echo "$1"
  echo "$1" >>"$KONSOLA"
}

# Polecenie Modbus w kontenerze ($1 usługa, $2 interpreter, $3 host, dalej argumenty sondy); stdout sondy.
modbus() {
  local usluga=$1 python=$2
  shift 2
  docker compose -f "$COMPOSE" --profile atak exec -T "$usluga" "$python" - "$@" <"$SONDA" 2>/dev/null || true
}

# Pomiar w PLC przez localhost: "wentylator,pyl" (np. "True,4.1").
pomiar() {
  local rejestry cewka
  rejestry=$(modbus plc-odpylanie python 127.0.0.1 czytaj_rejestry | tail -1)
  cewka=$(modbus plc-odpylanie python 127.0.0.1 czytaj_cewke 0 | tail -1)
  python3 -c 'import json,sys; print(sys.argv[2] + "," + str(json.loads(sys.argv[1])[2] / 10))' "$rejestry" "$cewka"
}

# Próbki co OKRES s przez CZAS s do CSV; $1 = pozycja. Zwraca maksymalne stężenie na stdout.
probkuj() {
  local pozycja=$1 start teraz linia max=0
  start=$(date +%s)
  while :; do
    teraz=$(($(date +%s) - start))
    linia=$(pomiar)
    echo "$pozycja,$teraz,$linia" >>"$PYL"
    max=$(python3 -c 'import sys; print(max(float(sys.argv[1]), float(sys.argv[2])))' "$max" "${linia#*,}")
    [ "$teraz" -ge "$CZAS" ] && break
    sleep "$OKRES"
  done
  echo "$max"
}

ponad_prog() { python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) > float(sys.argv[2]) else 1)' "$1" "$PROG"; }

# Zdarzenia PLC (zmiany cewek, pierwszy i ostatni alarm pyłu oraz ich liczba) do pliku; $1 = plik.
logi_plc() {
  local logi
  logi=$(docker compose -f "$COMPOSE" --profile atak logs --no-color --no-log-prefix --timestamps plc-odpylanie 2>/dev/null)
  {
    echo "# zmiana_cewek (PLC loguje każdą zmianę wentylatora i przepustnicy)"
    grep zmiana_cewek <<<"$logi" || true
    echo
    echo "# alarm_stezenie_pylu: $(grep -c alarm_stezenie_pylu <<<"$logi" || true) wpisów (co sekundę ponad progiem); pierwszy i ostatni:"
    grep alarm_stezenie_pylu <<<"$logi" | sed -n '1p;$p' || true
  } >"$1"
}

# ---------------------------------------------------------------------------------------------------
# Pozycja A: v0, zapis cewki z przejętego biura w płaskiej sieci.
# ---------------------------------------------------------------------------------------------------
COMPOSE=lab/v0/compose.yaml
make v0-up-atak
echo "A,przed,$(pomiar)" >>"$PYL"
zapis=$(modbus biuro-pc python3 plc-odpylanie zapisz_cewke 0 0 | tail -1)
echo "[A] v0: biuro-pc 10.10.0.66 -> plc-odpylanie:502 zapisz_cewke 0 0 -> ${zapis:-brak}" | tee -a "$KONSOLA"
max=$(probkuj A)
if [ "$zapis" = OK ] && ponad_prog "$max"; then
  wynik "[A] WYNIK: z biura odpylanie WYLACZONE (v0), pyl max $max mg/m3 > $PROG"
else
  wynik "[A] WYNIK: z biura odpylanie nie wylaczone (v0), pyl max $max mg/m3"
fi
modbus biuro-pc python3 plc-odpylanie zapisz_cewke 0 1 >/dev/null
sleep 10
logi_plc "$OUT/logi-plc-v0.txt"
docker compose -f "$COMPOSE" --profile atak down

# ---------------------------------------------------------------------------------------------------
# Pozycje B i C: v1, zapis z przejętego biura (Z6) i z panelu HMI w Z3.
# ---------------------------------------------------------------------------------------------------
COMPOSE=lab/v1/compose.yaml
make v1-up-atak
echo "B,przed,$(pomiar)" >>"$PYL"
polaczenie=$(docker compose -f "$COMPOSE" --profile atak exec -T biuro-pc python3 - 10.10.12.21 502 5 \
  <tests/security/sondy/tcp.py 2>/dev/null | tail -1 || true)
zapis=$(modbus biuro-pc python3 10.10.12.21 zapisz_cewke 0 0 | tail -1)
echo "[B] v1: biuro-pc 10.10.40.66 -> PLC 10.10.12.21:502: TCP $polaczenie, zapisz_cewke 0 0 -> ${zapis:-brak}" |
  tee -a "$KONSOLA"
max=$(probkuj B)
if [ "$zapis" = BRAK_POLACZENIA ] && ! ponad_prog "$max"; then
  wynik "[B] WYNIK: z biura odpylanie NIE wylaczone (v1, brak drogi do PLC: $polaczenie), pyl max $max mg/m3"
else
  wynik "[B] WYNIK: z biura zapis ${zapis:-brak}, pyl max $max mg/m3 (nieoczekiwane!)"
fi

echo "C,przed,$(pomiar)" >>"$PYL"
zapis=$(docker compose -f "$COMPOSE" --profile atak exec -T hmi python -m wtsim.hmi cewka 0 0 2>&1 | tail -1 || true)
echo "[C] v1: panel hmi 10.10.20.10 -> PLC 10.10.12.21:502 (C05): python -m wtsim.hmi cewka 0 0 -> $zapis" |
  tee -a "$KONSOLA"
max=$(probkuj C)
if ponad_prog "$max"; then
  wynik "[C] WYNIK: z panelu HMI odpylanie WYLACZONE (v1, legalny kanal C05; ryzyko rezydualne ZG26), pyl max $max mg/m3 > $PROG"
else
  wynik "[C] WYNIK: z panelu HMI odpylanie nie wylaczone (v1), pyl max $max mg/m3"
fi
docker compose -f "$COMPOSE" --profile atak exec -T hmi python -m wtsim.hmi cewka 0 1 >/dev/null 2>&1 || true
sleep 10
logi_plc "$OUT/logi-plc-v1.txt"
docker compose -f "$COMPOSE" --profile atak down

echo
echo "=== Podsumowanie (konsola-t26.txt) ==="
grep WYNIK "$KONSOLA"
ls -l "$OUT"
