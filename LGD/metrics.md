# LGD — Métricas Reproducibles y Gobernanza de Modelos

Resultados calculados sobre la población en default (`event == 1`, 1.817 observaciones). Partición estratificada por `purpose1` 80/20 (1.453 train / 364 test), semilla fija 42. Las cifras son las que muestran las salidas guardadas de los notebooks `04_lgd_model`, `05_validation` y `06_monitoring`.

## 1. Comparativa de Modelos en Test Set

| Modelo | Tipo | Variables | MAE | RMSE | $R^2$ | Fuera de [0, 1] | Racional |
|---|---|---|---:|---:|---:|---:|---|
| **Baseline** | Media | — | 0.3133 | 0.3590 | -0.0011 | 0.0% | Benchmark no informativo |
| **Linear Regression** | Benchmark OLS | LTV | 0.2693 | 0.3281 | 0.1637 | 0.0%* | Sin garantía de cota |
| **Fractional Logit** | **Champion** | LTV, purpose1 | **0.2683** | **0.3281** | **0.1636** | **0.0% (garantizado)** | Cota $[0, 1]$, interpretable |
| **Two-Stage Hurdle** | Alternativo | LTV, purpose1 | 0.2680 | 0.3280 | 0.1645 | 0.0% | Masa en cero + severidad |
| **XGBoost Regressor** | **Challenger** | 5 variables | 0.2659 | 0.3302 | 0.1530 | 0.0% | No linealidades |

*\*En esta muestra no hubo predicciones fuera de rango, pero OLS no garantiza dicha cota bajo extrapolación o estrés.*

## 2. Calibración por Tramos de LTV (Champion)

| Tramo | Rango LTV | Obs. | LGD real | LGD predicha | Diferencia |
|---|---|---:|---:|---:|---:|
| 1 | 0,01 – 0,31 | 46 | 12,1% | 14,5% | +2,4 pp |
| 2 | 0,31 – 0,44 | 45 | 21,6% | 18,6% | -2,9 pp |
| 3 | 0,44 – 0,60 | 47 | 11,5% | 23,3% | +11,8 pp |
| 4 | 0,60 – 0,75 | 44 | 27,9% | 28,5% | +0,6 pp |
| 5 | 0,76 – 0,87 | 45 | 44,4% | 34,1% | -10,4 pp |
| 6 | 0,87 – 0,98 | 46 | 41,7% | 37,1% | -4,6 pp |
| 7 | 0,99 – 1,16 | 45 | 51,6% | 42,2% | -9,4 pp |
| 8 | 1,16 – 1,96 | 46 | 53,0% | 54,7% | +1,7 pp |

## 3. Monitoreo de Estabilidad (PSI, train vs test)
* **PSI de LTV**: `0.0255` (< 0.10, estable)
* **PSI de LGD predicha**: `0.0500` (< 0.10, estable)

## 4. Pruebas de Estrés y Downturn LGD
* **LGD línea base**: 31,63%
* **Downturn leve (-10% valor colateral)**: 34,69% (+306 pbs)
* **Downturn severo (-20% valor colateral)**: 38,55% (+693 pbs)
* **Crisis extrema (-30% valor colateral)**: 43,47% (+1.185 pbs)
