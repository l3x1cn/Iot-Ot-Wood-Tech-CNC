# Próbki testowe T19 (edge-ai/dane/test, kolejność z manifest.csv) wkompilowane w firmware jako dane_testowe.h.
# Generator: scripts/esp32_t21.py (sama biblioteka standardowa, działa w Pythonie ESP-IDF).
get_filename_component(KORZEN "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)

idf_component_register(
    SRCS "main.c"
    INCLUDE_DIRS "." "${KORZEN}/edge-ai/model" "${CMAKE_CURRENT_BINARY_DIR}"
    PRIV_REQUIRES esp_driver_gpio esp_timer)

if(NOT CMAKE_BUILD_EARLY_EXPANSION)
    set(DANE_H "${CMAKE_CURRENT_BINARY_DIR}/dane_testowe.h")
    file(GLOB PROBKI "${KORZEN}/edge-ai/dane/test/*.csv")
    add_custom_command(
        OUTPUT "${DANE_H}"
        COMMAND "${python}" "${KORZEN}/scripts/esp32_t21.py" dane --wyjscie "${DANE_H}"
        DEPENDS "${KORZEN}/scripts/esp32_t21.py" "${KORZEN}/edge-ai/dane/manifest.csv" ${PROBKI}
        VERBATIM)
    add_custom_target(dane_testowe DEPENDS "${DANE_H}")
    add_dependencies(${COMPONENT_LIB} dane_testowe)
endif()
