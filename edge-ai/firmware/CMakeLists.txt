# T21: firmware ESP32 (ESP-IDF) z modelem anomalii prądu wrzeciona z T20. Budowanie i uruchomienie w QEMU: make t21.
cmake_minimum_required(VERSION 3.22)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
# Tylko komponenty potrzebne do logu UART i GPIO: bez Wi-Fi, LWIP i Bluetooth (alarm działa bez sieci).
idf_build_set_property(MINIMAL_BUILD ON)
project(detektor_anomalii)
