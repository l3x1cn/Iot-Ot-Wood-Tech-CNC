# Edge AI (Etap 5)

Detekcja anomalii prądu wrzeciona obrabiarki CNC na urządzeniu brzegowym, bez chmury.

| Katalog | Zadanie | Zawartość |
|---|---|---|
| [dane/](dane/) | [T19](../docs/eksperymenty/t19-dane-pradu.md) | zbiory treningowy i testowy w formacie CSV Edge Impulse, `manifest.csv` (`make t19`) |
| [model/](model/) | [T20](../docs/detekcja.md) | model anomalii (float i int8), nagłówek C dla ESP32, wyniki testu i metryki (`make t20`) |
| [firmware/](firmware/) | [T21](../docs/eksperymenty/t21-esp32-qemu.md) | firmware ESP32 (ESP-IDF) z modelem int8, uruchamiany w QEMU bez sieci (`make t21`) |
