# CCF / EAD — Métricas Reproducibles y Gobernanza

Resultados calculados sobre una cartera revolvente **sintética** de 15.000 facilidades (generada con `CCF/src/generator.py`, semilla 42), con 1.255 defaults en un horizonte de 12 meses. Partición estratificada por tipo de producto 80/20 (1.004 train / 251 test), semilla 42. Las cifras son las que muestran las salidas guardadas de los notebooks `04_ccf_model`, `05_validation` y `06_monitoring`.

## 1. Comparativa de Modelos: Precisión Estadística y Exposición Monetaria

| Modelo | Rol | LEQ MAE | LEQ RMSE | $R^2$ LEQ | Sesgo Total EAD ($) | Sesgo % EAD | Error Monetario EAD MAE ($) |
|---|---|---:|---:|---:|---:|---:|---:|
| **Factor fijo (75% / 50%)** | Benchmark | 0.246 | 0.295 | -0.658 | -89.822 | -5,00% | 825 |
| **Media histórica de cartera** | Benchmark | 0.189 | 0.230 | -0.006 | +20.016 | +1,11% | 662 |
| **Fractional Logit GLM** | **Champion** | **0.182** | **0.217** | **0.104** | **-13.970** | **-0,78%** | **644** |
| **XGBoost Regressor** | **Challenger** | 0.174 | 0.208 | 0.174 | -11.719 | -0,65% | 630 |

> **Hallazgo**: el factor fijo subestima la exposición total en 5%. El modelo Champion reduce el sesgo agregado a -0,78% y el error monetario individual en 22% frente al factor fijo.

## 2. Calibración por Tramos de Utilización Pre-Default ($U_t$)

| Tramo de Utilización | Cuentas | EAD Real Promedio ($) | EAD Modelo Champion ($) | EAD Factor Fijo ($) |
|---|---:|---:|---:|---:|
| **Baja (< 20%)** | 13 | 5.115 | 4.626 | 5.233 |
| **Media (20% - 50%)** | 90 | 6.958 | 6.884 | 6.883 |
| **Alta (50% - 80%)** | 121 | 7.401 | 7.438 | 7.201 |
| **Casi agotada (> 80%)** | 27 | 7.694 | 7.496 | 7.333 |

## 3. Impacto en Provisiones (ECL = PD × LGD × EAD)
* **Exposición con factor fijo**: $1.756.849 · **con modelo Champion**: $1.782.019 (+$25.169)
* **ECL con factor fijo**: $213.364
* **ECL con modelo Champion**: $216.490
* **Diferencia**: +$3.126 (+1,47%)

## 4. Monitoreo de Estabilidad (PSI, train vs test)
* **PSI de utilización pre-default**: `0.0836` (< 0.10, estable)
