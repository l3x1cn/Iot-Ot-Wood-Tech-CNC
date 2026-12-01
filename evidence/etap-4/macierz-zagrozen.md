# Migawka macierzy zagrożeń z Etapu 4

Kopia macierzy z [docs/bezpieczenstwo.md](../../docs/bezpieczenstwo.md) z dnia oddania sprawozdania Etapu 4
(commit `2539592`, przed korektą architektury T28–T33). Sprawozdanie [Etapu 4](../../docs/sprawozdania/etap-4.md)
porównuje się z tą migawką, a nie z bieżącym modelem zagrożeń, bo korekta zmienia oceny ryzyka (KO11, KO12).
W kolumnie „Dalej” KP01 oznacza kontrolę integralności G-code, którą korekta wdrożyła jako KO11 (po korekcie);
bieżąca macierz jest w `docs/bezpieczenstwo.md`.

## Macierz zagrożeń

| ID | Element | STRIDE | Zagrożenie | ATT&CK for ICS | Ryzyko v0 | Kontrole v1 | Ryzyko v1 | Dalej |
|---|---|---|---|---|---|---|---|---|
| ZG01 | F01 | I | podsłuch telemetrii obrabiarek w sieci zakładu i w internecie | T0842, T0801 | średnie | KO05, KO01, KO08 | niskie | — |
| ZG02 | F01 | T | zmiana telemetrii w drodze: fałszywe dane w podglądzie i w zbiorze dla modelu AI | T0830, T0856, T0832 | wysokie | KO05, KO06, KO07 | niskie | — |
| ZG03 | F01 | D | zablokowanie raportów: zerwane połączenie albo zalany broker | T0804, T0815 | średnie | KO01, KO09 | niskie | — |
| ZG04 | F02 | T | wstrzyknięta albo zmieniona komenda START/STOP; niespodziewany START zagraża operatorowi | T0830, T0855, T0831 | wysokie | KO05, KO07, KO08 | niskie | — |
| ZG05 | F02 | D | zablokowana komenda STOP, operator nie zatrzyma maszyny zdalnie | T0803, T0813 | średnie | KO07, KO09 | niskie | — |
| ZG06 | F03 | T | fałszywy stan odpylania ukrywa wzrost stężenia pyłu | T0830, T0856, T0832 | wysokie | KO05, KO06, KO07 | niskie | — |
| ZG07 | F03 | I | podsłuch stanu odpylania | T0842, T0801 | niskie | KO05 | niskie | — |
| ZG08 | F04 | T | podmiana programu przy pobieraniu z serwera projektów (jawny HTTP 80) | T0830, T0831 | wysokie | KO01, KO04 | średnie | T16, KP01 |
| ZG09 | F04 | I | podsłuch G-code i projektów pobieranych z serwera | T0842, T0882 | wysokie | KO01, KO04 | średnie | KP01 |
| ZG10 | F05 | T | podmiana G-code w locie w kanale C01 (jawny HTTP 8080): wadliwe wyroby, przeciążone wrzeciono; w `v1` z przejętego urządzenia w Z4 albo Z1 | T0830, T0843, T0831, T0879 | wysokie | KO02, KO01 | średnie | T16, KP01, KP04 |
| ZG11 | F05 | I | podsłuch G-code w kanale C01 | T0842, T0882 | wysokie | KO02, KO01 | średnie | KP01 |
| ZG12 | F05 | D | blokada wysyłki programów, przestój obrabiarek | T0814, T0828 | średnie | KO01, KO02 | niskie | — |
| ZG13 | F06 | I | odczyt danych zakładu w brokerze w chmurze przez dowolnego klienta | T0883, T0882 | średnie | KO06, KO08 | niskie | — |
| ZG14 | F07 | T | komenda z internetu przez broker w chmurze trafia na obrabiarkę | T0883, T0855, T0831 | wysokie | KO01, KO08 | niskie | — |
| ZG15 | F08 | T | fałszywe pomiary prądu ukrywają przeciążenie wrzeciona | T0856, T0832 | średnie | KO05, KO06 | średnie | T21, KP02, KP04 |
| ZG16 | F09 | T | zapis cewki wyłącza wentylator albo zamyka przepustnicę: pył powyżej progu alarmu | T0855, T0836, T0831, T0880 | wysokie | KO03 | średnie | T26, KP05 |
| ZG17 | F09 | D | zalanie PLC połączeniami Modbus, panel traci sterowanie odpylaniem | T0814, T0813 | wysokie | KO03 | niskie | — |
| ZG18 | F10 | T | złośliwy załącznik albo strona przejmuje komputer biurowy | T0865, T0817 | wysokie | KO01 | średnie | poza zakresem OT: biuro ma SL-T 1 (T06), OT chroni granica (T05) |
| ZG19 | F11 | T | zmieniony harmonogram produkcji z przejętego biura | T0828 | niskie | KO01 | niskie | — |
| ZG20 | F12 | T | plan zleceń przenosi plik na stację CAD przez granicę IT i OT | T0867, T0828 | średnie | KO01 | niskie | — |
| ZG21 | F13 | I | podsłuch projektów zapisywanych na serwerze | T0842, T0882 | średnie | KO04 | niskie | — |
| ZG22 | A01, A02 | S | dowolny host podszywa się pod stację CAD i wgrywa program (API 8080 bez uwierzytelnienia) | T0843, T0831 | wysokie | KO02 | średnie | T16, KP01 |
| ZG23 | A01, A02 | R | brak śladu, kto wgrał program i kto wydał komendę | — | średnie | KO10 | średnie | T17, KP03 |
| ZG24 | A01, A02 | D | zalanie API obrabiarki albo seria komend STOP | T0814, T0855, T0813 | wysokie | KO01, KO02, KO07 | niskie | — |
| ZG25 | A01, A02 | E | przejęta obrabiarka atakuje drugą w tej samej strefie, ruch wewnątrz Z1 nie jest filtrowany | T0866, T0843 | wysokie | KO01 | średnie | T16, KP01 |
| ZG26 | A03 | S | dowolny klient Modbus udaje panel HMI | T0848, T0855 | wysokie | KO03 | średnie | T26, KP05 |
| ZG27 | A03 | R | zapis cewki PLC nie zostawia śladu, kto go wykonał | — | średnie | KO10 | średnie | T17, KP03 |
| ZG28 | A08 | E | płaska sieć: każde urządzenie dociera do każdego, skan i ruch boczny z biura | T0846, T0886 | wysokie | KO01 | niskie | — |
| ZG29 | A08 | S | ARP spoofing z biura w tej samej sieci L2 co maszyny | T0830 | wysokie | KO01 | niskie | — |
| ZG30 | A09 | S | anonimowy klient brokera w chmurze publikuje w imieniu obrabiarki | T0883, T0856 | wysokie | KO05, KO06 | niskie | — |
| ZG31 | A09 | E | przejęty broker w chmurze steruje zakładem | T0883, T0855 | wysokie | KO08 | niskie | — |
| ZG32 | A09 | D | niedostępność brokera w chmurze | T0815 | średnie | KO09 | niskie | — |
| ZG33 | A14 | S | skradzione hasło urządzenia pozwala publikować w jego imieniu | T0859, T0856 | — | KO06, KO07 | średnie | T25, KP02 |
| ZG34 | A15 | E | przejęta bramka w IDMZ jako przyczółek do OT | T0886, T0866 | — | KO07, KO01 | niskie | — |
| ZG35 | A12 | S | obcy telefon w Wi-Fi hali ze wspólnym hasłem jest w sieci maszyn | T0860 | wysokie | KO01 | średnie | strefa Z7 poza symulacją, opis w T05 |
| ZG36 | D1 | T | zmieniony plik `.nc` na serwerze projektów trafia na maszyny | T0873, T0843 | wysokie | KO04 | średnie | T16, KP01 |
| ZG37 | D1 | I | kradzież projektów CAD (własność intelektualna) | T0811, T0882 | wysokie | KO04 | niskie | — |
| ZG38 | D2 | T | zmiana cewek i rejestrów PLC odpylania | T0836, T0855 | wysokie | KO03 | średnie | T26, KP05 |
| ZG39 | E1 | S | obcy klient udaje odbiorcę danych w chmurze i czyta albo publikuje | T0883, T0859 | wysokie | KO06, KO08 | niskie | — |
| ZG40 | E1 | R | wyparcie się komendy wysłanej z chmury | — | średnie | KO08 | niskie | — |
