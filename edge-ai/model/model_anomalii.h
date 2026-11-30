/* Model anomalii prądu wrzeciona (T20), wygenerowany przez `make t20`. Nie edytować ręcznie.
 * Okno 20 odczytów co 100 ms, przesunięcie 5; cechy: srednia, min, max, odch_std.
 * Wejście: x_q[i] = nasycenie do [-128, 127] z floor((cecha[i] - WT_SREDNIE[i]) / WT_ODCHYLENIA[i] / WT_SKALA_Q + 0.5).
 * Okno jest anomalią, gdy dla każdego skupiska k: suma (x_q[i] - WT_SRODKI[k][i])^2 > WT_PROGI_D2[k].
 * Alarm: 2 kolejne okna z anomalią.
 */
#ifndef MODEL_ANOMALII_H
#define MODEL_ANOMALII_H

#include <stdint.h>

#define WT_OKNO 20
#define WT_KROK 5
#define WT_CECHY 4
#define WT_SKUPISKA 16
#define WT_OKIEN_DO_ALARMU 2
#define WT_SKALA_Q 0.0625f

static const float WT_SREDNIE[WT_CECHY] = {4.606234f, 3.691026f, 5.585083f, 0.623987f};
static const float WT_ODCHYLENIA[WT_CECHY] = {2.954961f, 2.799246f, 3.236070f, 0.707505f};
static const int8_t WT_SRODKI[WT_SKUPISKA][WT_CECHY] = {
    {6, 3, 8, 8},
    {-8, -5, -11, -11},
    {-23, -20, -26, -14},
    {-15, -19, -11, 15},
    {4, 6, 0, -9},
    {34, 36, 30, -5},
    {12, 15, 9, -8},
    {25, 17, 29, 12},
    {-1, -3, 0, 4},
    {-1, -19, 28, 63},
    {16, -5, 30, 68},
    {-19, -19, -12, 5},
    {23, 14, 29, 28},
    {-9, -19, 27, 43},
    {11, 6, 9, 1},
    {-6, -4, -5, -3}
};
static const int32_t WT_PROGI_D2[WT_SKUPISKA] = {166, 77, 9, 316, 128, 67, 46, 311, 164, 114, 606, 192, 718, 177, 61, 130};

#endif
