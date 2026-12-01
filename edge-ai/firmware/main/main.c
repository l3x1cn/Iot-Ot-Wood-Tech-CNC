/* T21: detektor anomalii prądu wrzeciona na ESP32 (ESP-IDF), model int8 z T20 (edge-ai/model/model_anomalii.h).
 *
 * Firmware odtwarza próbki testowe T19 (dane_testowe.h, generowane przy budowaniu z edge-ai/dane/test) tak, jak
 * czujnik prądu podawałby odczyty co 100 ms: okno 20 odczytów, przesunięcie 5, cechy Flatten (średnia, min, maks,
 * odchylenie), decyzja int8 i alarm po 2 kolejnych oknach z anomalią. Alarm jest lokalny: wiersz ALARM w logu UART
 * i stan wysoki na GPIO2 (dioda na płytce). Firmware nie zawiera Wi-Fi ani stosu TCP/IP (MINIMAL_BUILD), więc
 * działa bez sieci; QEMU uruchamiamy dodatkowo z -nic none (scripts/esp32_t21.sh).
 *
 * Czas w logu to czas próbki (znacznik odczytu w ms), żeby opóźnienie detekcji dało się porównać z T20 bez
 * odtwarzania 25 minut danych w czasie rzeczywistym. Czas obliczeń jednego okna mierzy esp_timer.
 */
#include <inttypes.h>
#include <math.h>
#include <stdio.h>

#include "dane_testowe.h"
#include "driver/gpio.h"
#include "esp_chip_info.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "model_anomalii.h"

#define WT_GPIO_ALARM GPIO_NUM_2
#define WT_DT_MS 100

/* Cechy okna jak blok Flatten w T20: średnia, minimum, maksimum, odchylenie standardowe populacyjne.
 * Liczone w double, tak jak skrypt T20 w Pythonie, żeby decyzje int8 zgadzały się co do okna. */
static void cechy(const uint16_t *prad_ma, double c[WT_CECHY]) {
    double suma = 0.0, min = prad_ma[0] / 1000.0, max = min;
    for (int i = 0; i < WT_OKNO; i++) {
        double v = prad_ma[i] / 1000.0;
        suma += v;
        min = v < min ? v : min;
        max = v > max ? v : max;
    }
    double srednia = suma / WT_OKNO, kw = 0.0;
    for (int i = 0; i < WT_OKNO; i++) {
        double r = prad_ma[i] / 1000.0 - srednia;
        kw += r * r;
    }
    c[0] = srednia;
    c[1] = min;
    c[2] = max;
    c[3] = sqrt(kw / WT_OKNO);
}

/* Decyzja modelu int8: anomalia, gdy okno jest dalej niż próg od każdego skupiska (d² w int32). */
static int anomalia_int8(const double c[WT_CECHY]) {
    int8_t x[WT_CECHY];
    for (int i = 0; i < WT_CECHY; i++) {
        double q = floor((c[i] - WT_SREDNIE[i]) / WT_ODCHYLENIA[i] / WT_SKALA_Q + 0.5);
        x[i] = (int8_t)(q > 127.0 ? 127 : (q < -128.0 ? -128 : q));
    }
    for (int k = 0; k < WT_SKUPISKA; k++) {
        int32_t d2 = 0;
        for (int i = 0; i < WT_CECHY; i++) {
            int32_t r = (int32_t)x[i] - WT_SRODKI[k][i];
            d2 += r * r;
        }
        if (d2 <= WT_PROGI_D2[k]) {
            return 0;
        }
    }
    return 1;
}

void app_main(void) {
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    gpio_reset_pin(WT_GPIO_ALARM);
    gpio_set_direction(WT_GPIO_ALARM, GPIO_MODE_OUTPUT);
    gpio_set_level(WT_GPIO_ALARM, 0);

    printf("START detektor anomalii pradu wrzeciona (T21), ESP32 rdzenie=%d rewizja=%d\n", chip.cores,
           chip.revision);
    printf("MODEL okno=%d krok=%d cechy=%d skupiska=%d okien_do_alarmu=%d parametry_int8=%u B\n", WT_OKNO, WT_KROK,
           WT_CECHY, WT_SKUPISKA, WT_OKIEN_DO_ALARMU,
           (unsigned)(sizeof(WT_SRODKI) + sizeof(WT_PROGI_D2) + sizeof(WT_SREDNIE) + sizeof(WT_ODCHYLENIA)));
    printf("SIEC brak: firmware bez Wi-Fi i stosu TCP/IP, alarm lokalny (UART, GPIO%d)\n", WT_GPIO_ALARM);
    printf("DANE probek=%d odczytow=%d co %d ms\n", WT_PROBEK, WT_ODCZYTOW, WT_DT_MS);

    int alarmy[2] = {0, 0}, liczba[2] = {0, 0};
    uint32_t okien_razem = 0;
    int64_t czas_razem_us = 0, czas_max_us = 0;
    for (int p = 0; p < WT_PROBEK; p++) {
        const wt_probka_t *pr = &WT_PROBKI[p];
        const uint16_t *prad = &WT_PRAD_MA[pr->poczatek];
        int seria = 0, okna = 0, okna_anomalii = 0;
        int32_t alarm_ms = -1;
        gpio_set_level(WT_GPIO_ALARM, 0);
        for (int start = 0; start + WT_OKNO <= pr->odczytow; start += WT_KROK, okna++) {
            int64_t t0 = esp_timer_get_time();
            double c[WT_CECHY];
            cechy(&prad[start], c);
            int a = anomalia_int8(c);
            int64_t dt = esp_timer_get_time() - t0;
            czas_razem_us += dt;
            czas_max_us = dt > czas_max_us ? dt : czas_max_us;
            okna_anomalii += a;
            seria = a ? seria + 1 : 0;
            if (seria >= WT_OKIEN_DO_ALARMU && alarm_ms < 0) {
                alarm_ms = (start + WT_OKNO - 1) * WT_DT_MS;
                gpio_set_level(WT_GPIO_ALARM, 1);
                printf("ALARM plik=%s t_ms=%" PRId32 " gpio%d=1\n", pr->plik, alarm_ms, WT_GPIO_ALARM);
            }
        }
        okien_razem += okna;
        int norma = pr->anomalia ? 0 : 1;
        liczba[norma]++;
        alarmy[norma] += alarm_ms >= 0;
        if (alarm_ms >= 0) {
            printf("WYNIK plik=%s etykieta=%s okna=%d okna_anomalii=%d alarm_ms=%" PRId32 "\n", pr->plik,
                   pr->anomalia ? "anomalia" : "normalny", okna, okna_anomalii, alarm_ms);
        } else {
            printf("WYNIK plik=%s etykieta=%s okna=%d okna_anomalii=%d alarm_ms=-\n", pr->plik,
                   pr->anomalia ? "anomalia" : "normalny", okna, okna_anomalii);
        }
        vTaskDelay(1); /* oddanie procesora między próbkami (zadanie bezczynności, log UART) */
    }
    gpio_set_level(WT_GPIO_ALARM, 0);
    printf("CZAS okien=%" PRIu32 " obliczenia_okna_sr_us=%" PRId64 " obliczenia_okna_max_us=%" PRId64 "\n",
           okien_razem, czas_razem_us / (okien_razem ? okien_razem : 1), czas_max_us);
    printf("KONIEC anomalie_z_alarmem=%d/%d normalne_z_alarmem=%d/%d\n", alarmy[0], liczba[0], alarmy[1], liczba[1]);
    fflush(stdout);
    for (;;) {
        vTaskDelay(portMAX_DELAY);
    }
}
