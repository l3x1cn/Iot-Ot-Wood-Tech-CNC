# Etap 5: Edge AI

## T21 · Detektor anomalii na ESP32 w QEMU

Dowód, że model anomalii prądu wrzeciona z T20 działa na emulowanym ESP32 i podnosi lokalny alarm bez sieci.
Opis metody i wyników: [docs/eksperymenty/t21-esp32-qemu.md](../../docs/eksperymenty/t21-esp32-qemu.md).
Oba pliki powstają jednym poleceniem (Docker, bez labu):

```bash
make t21   # obraz ESP-IDF ok. 4 GB przy pierwszym uruchomieniu, potem ok. 1 min
```

| Plik | Co widać |
|---|---|
| `t21-uart.log` | log UART emulowanego ESP32: nagłówek z poleceniem QEMU (`-nic none`) i interfejsami kontenera (`lo`), start ESP-IDF, wiersze `SIEC brak`, `ALARM … gpio2=1` w chwili detekcji, `WYNIK` dla każdej z 52 próbek, `CZAS` obliczeń okna i `KONIEC` z podsumowaniem |
| `t21-wyniki.csv` | każda próbka testowa: okna, okna z anomalią, początek anomalii, alarm ESP32, alarm modelu int8 z T20, opóźnienie detekcji, zgodność z T20 |

Wiersze z czasem rozruchu (`I (…)`) i `CZAS` zmieniają się między uruchomieniami (zegar emulatora zależy od
hosta); wiersze `ALARM`, `WYNIK` i `KONIEC` oraz cały `t21-wyniki.csv` są powtarzalne (sprawdza je job `esp32`
w CI).
