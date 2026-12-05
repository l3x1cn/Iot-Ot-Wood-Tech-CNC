# Eksperyment T26: fałszywa komenda wyłączenia odpylania

Rozszerzenie, zadanie T26. Drugi scenariusz ataku z [modelu zagrożeń](../bezpieczenstwo.md): zagrożenia
**ZG16** (zapis cewki wyłącza wentylator, pył powyżej progu alarmu), **ZG26** (dowolny klient Modbus udaje panel
HMI) i **ZG38** (zmiana cewek PLC odpylania). Eksperyment realizuje kontrolę planowaną **KP05**: sprawdza, czy
fałszywa komenda wyłączenia odpylania przechodzi w `v0` i w `v1`.

## Technika

Modify Parameter / Unauthorized Command Message (ATT&CK for ICS **T0836**, **T0855**), skutek Loss of Safety
(**T0880**). Modbus TCP nie ma uwierzytelnienia ani podpisu: PLC wykonuje każdy zapis, który do niego dotrze.
Atakujący zapisuje cewkę 0 (wentylator wyciągowy) wartością 0. Bez wyciągu stężenie pyłu drzewnego na hali rośnie
o około 0,8 mg/m3 na sekundę i po mniej więcej minucie przekracza próg alarmu PLC (50 mg/m3, zdarzenie
`alarm_stezenie_pylu`), czyli strefę zagrożenia wybuchem pyłu.

Skutek mierzymy stężeniem pyłu z rejestru 2 PLC (mg/m3 × 10). Odczyt idzie w kontenerze PLC przez localhost, więc
pomiar nie dodaje żadnego kanału w labie.

## Przebieg

Lab stawia i mierzy skrypt [`scripts/eksperyment_t26.sh`](../../scripts/eksperyment_t26.sh) (`make t26`, ok. 6 min
z budowaniem obrazów); dowody zapisuje w [evidence/etap-4/t26/](../../evidence/etap-4/t26/). Testy e2e w CI
sprawdzają te same trzy pozycje ([test_t26_odpylanie.py](../../tests/security/test_t26_odpylanie.py),
`make test-odpylanie` na `v0` i `make test-odpylanie-v1` na `v1`, obie w `make test-v0` i `make test-v1`).

| Pozycja | Sieć | Skąd | Zapis cewki 0 | Wynik |
|---|---|---|---|---|
| A | `v0` płaska sieć zakładu | `biuro-pc` 10.10.0.66 (przejęte biuro) | `OK` | odpylanie **wyłączone**, pył ponad progiem |
| B | `v1` strefy | `biuro-pc` 10.10.40.66 (biuro, Z6) | `BRAK_POLACZENIA` | odpylanie **nie wyłączone** |
| C | `v1` strefy | panel `hmi` 10.10.20.10 (nadzór, Z3, kanał C05) | `OK` | odpylanie **wyłączone**, pył ponad progiem |

### Pozycja A: v0, z biura (udany)

W płaskiej sieci `v0` biuro widzi PLC na 502. Sonda Modbus z biura zapisuje cewkę 0, PLC loguje `zmiana_cewek`
z `wentylator: false`, a pył przekracza próg alarmu. To słabość 5 z [lab/README.md](../../lab/README.md).

### Pozycja B: v1, z biura (nieudany)

Z biura (Z6) połączenie z PLC 10.10.12.21:502 nie powstaje. Sonda TCP daje `NIEOSIAGALNY`, a nie `TIMEOUT`:
biuro ma bramę tylko w zaporze IT (fw-it), a fw-it nie ma trasy do stref OT i od razu odsyła ICMP „sieć
nieosiągalna”. Pakiet nie dociera nawet do fw-ot. Wentylator pracuje, pył zostaje na kilku mg/m3. Kryterium
issue #28 mówiło o TIMEOUT. Wynik jest mocniejszy (brak drogi już na pierwszej zaporze) i tak samo traktują go
testy segmentacji ([test_v1_segmentacja.py](../../tests/security/test_v1_segmentacja.py)).

### Pozycja C: v1, z panelu HMI w Z3 (udany, ryzyko rezydualne)

Panel HMI A10 jest jedynym klientem Modbus PLC (kanał C05, conduit K3, T35). Polecenie operatora
`python -m wtsim.hmi cewka 0 0` wyłącza wentylator tak samo jak w `v0`. Z punktu widzenia PLC to legalna komenda:
segmentacja ogranicza, **kto** może wysłać zapis, ale nie sprawdza, **czy** zapis jest uprawniony. Kto przejmie
panel albo konto operatora, ten wyłączy odpylanie (ZG26). To ryzyko rezydualne `v1` (średnie) w
[docs/bezpieczenstwo.md](../bezpieczenstwo.md), punkt 3.

## Wnioski

- Segmentacja `v1` zamyka drogę z biura, z IDMZ i z innych stref (pozycja B, testy T35), czyli zmniejsza liczbę
  miejsc, z których da się wyłączyć odpylanie, z całej sieci zakładu do jednego panelu.
- Protokołu Modbus nie zmienimy, więc przejęty panel HMI nadal wyłącza odpylanie. W zakładzie potrzebna jest
  niezależna warstwa bezpieczeństwa funkcjonalnego: czujnik pyłu z blokadą sprzętową obróbki (SIS), której nie
  wyłączy żadna komenda sieciowa, oraz zapis zmian cewek z nazwą operatora (ZG23, ZG27).
- Alarm PLC (`alarm_stezenie_pylu`) już dziś pokazuje skutek ataku. Zbiera go [T17](t17-logi-incydentu.md) i
  dashboard [T27](../dashboard.md).

## Ograniczenia

- Model pyłu w [wtsim.plc](../../lab/obrazy/sim/wtsim/plc.py) jest uproszczony: stały przyrost przy pracy obróbki
  i wyciąg proporcjonalny do obrotów wentylatora.
- W labie nie ma SIS, więc pył rośnie bez końca; w testach wentylator wraca po przekroczeniu progu.
