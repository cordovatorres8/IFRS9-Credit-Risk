# Modelado de Factor de Conversión Crediticia (CCF / LEQ) y Exposición al Incumplimiento (EAD)

## Visión General

Este módulo desarrolla un marco completo de estimación del **Factor de Conversión Crediticia (*Credit Conversion Factor* - CCF / LEQ)** y la **Exposición al Incumplimiento (*Exposure at Default* - EAD)** bajo los lineamientos de **IFRS 9 (B5.5.30)** y **Basilea (CRE32)**.

En líneas de crédito revolventes (tarjetas de crédito, sobregiros en cuenta corriente y líneas comerciales), los acreditados disponen del derecho contractual a disponer de fondos adicionales antes de incumplir. Por ende, la exposición no puede asumirse estática:

$$\text{EAD}_T = \text{Saldo}_t + \text{CCF} \times (\text{Límite}_t - \text{Saldo}_t)$$

donde la convención estándar de la industria es el **Loan Equivalent Exposure (LEQ)**:

$$\text{LEQ} = \frac{\text{EAD}_T - \text{Saldo}_t}{\text{Límite}_t - \text{Saldo}_t} = \frac{\Delta \text{Disposición}}{\text{Línea No Utilizada}_t}$$

El flujo de trabajo comprende:
- Auditoría regulatoria de brecha sobre datasets públicos genéricos (p. ej. UCI Credit Card)
- Arquitectura de cartera de crédito revolvente emparejada temporalmente ($t \rightarrow T$)
- Formulación matemática del target (LEQ vs CCF sobre saldo) y prevención de división por cero
- Ingeniería de características de comportamiento pre-default (dinámica de uso, pagos y mora)
- Modelado comparativo (Benchmark Regulatorio de Basilea, Media Histórica, Champion Fractional Logit y Challenger XGBoost)
- Evaluación dual estadística y monetaria (MAE/$R^2$ de LEQ junto con el Sesgo Total en Dólares de EAD)
- Integración completa de la Pérdida Crediticia Esperada bajo IFRS 9 ($\text{ECL} = \text{PD} \times \text{LGD} \times \text{EAD}$)
- Monitoreo de estabilidad (PSI) y cuadro de alertas tempranas de aceleración de disposición

---

## Brecha de Datos Públicos y Cartera Revolvente

### 1. Por qué los Datasets Públicos Genéricos (como UCI) no son Aptos
Los datasets públicos habituales presentan historiales de facturación y morosidad de corto plazo, pero **carecen del saldo y límite en la fecha de observación pre-default emparejados con la exposición real al momento del default**. Emplear valores de facturas arbitrarios como proxy de EAD distorsiona gravemente las estimaciones. El Cuaderno 01 documenta formalmente esta auditoría.

### 2. Cartera Revolvente Emparejada Temporalmente
Para resolver esta deficiencia metodológica, el módulo incorpora una cartera revolvente **sintética** (`revolving_ccf_portfolio.csv`, 15.000 facilidades) generada con `CCF/src/generator.py` (semilla 42). Para crearla, desde la raíz del repositorio:

```bash
python CCF/src/generator.py
```

> Al ser una cartera simulada, sus resultados ilustran la metodología (target LEQ, modelos acotados, sesgo monetario e impacto en ECL), no el comportamiento de una cartera real.

Variables de la cartera:

| Variable | Descripción | Rol en el Pipeline |
|---|---|---|
| `account_id` | Identificador único de la facilidad | Trazabilidad |
| `product_type` | Tipo de producto (`Credit Card`, `Overdraft`, `Revolving Line`) | Estratificación y segmentación |
| `credit_limit` | Límite de crédito contractualmente comprometido en $t$ | Cota máxima de línea |
| `balance_obs` | Saldo utilizado en la fecha de observación pre-default $t$ | Componente dispuesto |
| `utilization_obs` | Tasa de utilización en observación ($B_t / L_t$) | Predictor clave de comportamiento |
| `undrawn_obs` | Línea comprometida no dispuesta ($L_t - B_t$) | Denominador / margen disponible |
| `delinquency_bucket` | Estado de morosidad en $t$ (`0 DPD`, `1-29 DPD`, `30-59 DPD`) | Indicador de deterioro |
| `credit_score` | Puntuación crediticia en observación $t$ | Ordenamiento de solvencia |
| `payment_ratio` | Razón de pagos mensuales sobre saldo | Velocidad de amortización |
| `default_flag` | Incumplimiento a 12 meses (8,37% de tasa de default en cartera) | Filtro de población |
| `ead_at_default` | Exposición bruta efectiva en la fecha de default $T$ | **Resultado Realizado** |
| `realized_leq` | Porcentaje de disposición empírica sobre línea no utilizada | **Variable Objetivo (*Target*)** |

---

## Partición de Datos

La población de contratos en default (1.255 cuentas) se dividió mediante una partición estratificada por tipo de producto (80/20, estratificada por `product_type`, semilla fija 42):

| Partición | Cuentas | Tarjetas de Crédito | Sobregiros | Líneas Comerciales | LEQ Realizado Promedio |
|---|---:|---:|---:|---:|---:|
| **Entrenamiento (Train)** | 1.004 | 59,8% | 25,4% | 14,8% | 81,85% |
| **Validación (Test)** | 251 | 59,8% | 25,5% | 14,7% | 82,02% |

---

## Ingeniería de Características

Para capturar la aceleración del consumo de crédito antes del default sin incurrir en fuga de datos:
* `utilization_obs`: Nivel de utilización previa de la línea ($B_t / L_t$).
* `log_credit_limit`: Escala logarítmica del límite crediticio.
* `income_to_limit`: Razón de ingresos anuales sobre límite concedido.
* `util_sq`: Término cuadrático que captura el agotamiento de línea.
* `is_delinquent`: Indicador binario de morosidad previa.
* `util_delinq_inter`: Interacción de riesgo entre utilización y mora.
* **Tramos Regulatorios de Utilización**: Segmentos ($<20\%$, $20-50\%$, $50-80\%$, $>80\%$) que demuestran empíricamente la "paradoja de la utilización".

---

## Estrategia de Modelado

Se evaluaron cuatro enfoques bajo criterios de precisión estadística y error monetario de balance:

### 1. Fractional Logit GLM — Modelo Champion
El modelo Fraccional Logit es seleccionado como **Modelo Champion**:
* Garantiza estrictamente que las predicciones de LEQ se mantengan en el rango $[0, 1]$.
* Reduce el sesgo agregado de exposición de la cartera a -0,78% (frente a -5,00% del factor fijo).
* Cumple plenamente con los requisitos de transparencia y auditoría bancaria.

### 2. XGBoost Regressor — Modelo Challenger
Modelo de árboles con aumento de gradiente que captura interacciones complejas de morosidad y saldo.

### 3. Factor Fijo — Benchmark Regulatorio
Factores fijos de referencia (75% para tarjetas de crédito y 50% para las demás líneas), al estilo de los factores estándar regulatorios.

### 4. Media Histórica de LEQ — Benchmark Empírico
Promedio histórico global de disposición observado en el conjunto de entrenamiento (81,85%).

---

## Rendimiento en el Conjunto de Test

Cifras tal como aparecen en `notebooks/04_ccf_model.ipynb` (251 cuentas en default de prueba):

| Modelo | Rol | LEQ MAE | LEQ RMSE | LEQ $R^2$ | Sesgo Total EAD ($) | Sesgo % EAD | Error Monetario MAE ($) |
|---|---|---:|---:|---:|---:|---:|---:|
| **Factor fijo (75% / 50%)** | Benchmark | 0.246 | 0.295 | -0.658 | -89.822 | **-5,00%** (déficit) | 825 |
| **Media histórica de cartera** | Benchmark | 0.189 | 0.230 | -0.006 | +20.016 | +1,11% | 662 |
| **Fractional Logit GLM** | **Champion** | **0.182** | **0.217** | **0.104** | **-13.970** | **-0,78%** | **644** |
| **XGBoost Regressor** | **Challenger** | 0.174 | 0.208 | 0.174 | -11.719 | -0,65% | 630 |

> **Hallazgo clave**: el factor fijo subestima la exposición en default en 5%. El modelo Champion **Fractional Logit** reduce el sesgo agregado a menos de 1% y el error monetario individual en 22% frente al factor fijo. El $R^2$ de LEQ es bajo (0,10), lo esperable cuando la disposición individual tiene mucho ruido; el valor del modelo está en el sesgo agregado.

![EAD por tramo de utilización](../docs/img/ccf_ead_tramos.png)

---

## Integración de Provisiones IFRS 9 (ECL)

Integrando la EAD estimada con la PD y la LGD (`notebooks/05_validation.ipynb`):

$$\text{ECL} = \text{PD} \times \text{LGD} \times \text{EAD}$$

| Métrica | Factor fijo | Modelo Champion CCF | Diferencia |
|---|---:|---:|---:|
| **Exposición total test (EAD)** | $1.756.849 | $1.782.019 | +$25.169 (+1,43%) |
| **Provisión total (ECL)** | $213.364 | $216.490 | +$3.126 (+1,47%) |

El CCF modelado eleva la provisión al reconocer que los deudores en dificultades disponen de más línea antes del default. El cálculo completo por etapas, con PD lifetime, descuento y escenarios, está en el módulo [`ECL`](../ECL/README.md).

---

## Monitoreo de Estabilidad (PSI) y Alertas Tempranas

| Variable monitoreada | PSI (train vs test) | Interpretación |
|---|---:|---|
| **Utilización pre-default ($U_t$)** | 0.0836 | Estable ($\text{PSI} < 0.10$), cerca del límite de alerta |

### Indicador Operacional de Alerta Temprana
`notebooks/06_monitoring.ipynb` clasifica las cuentas según la disposición predicha de la línea no usada:
* **Disposición normal** ($<40\%$): 0% de las cuentas.
* **Monitoreo reforzado** ($40-70\%$): 13,9% de las cuentas.
* **Acción urgente** ($>70\%$): 86,1% de las cuentas.

Como la muestra es de cuentas que ya entraron en default (LEQ promedio de 82%), casi todas caen en el tramo más alto. Para usar el semáforo como alerta temprana hay que aplicarlo a la cartera vigente y calibrar los cortes con su distribución.

---

## Cuadernos del Módulo

| Cuaderno | Enfoque | Contenido Principal |
|---|---|---|
| [`01_data_requirements.ipynb`](notebooks/01_data_requirements.ipynb) | Requisitos de Datos | Auditoría de brecha de datasets públicos (UCI "NO-GO") y arquitectura temporal de cartera |
| [`02_target_construction.ipynb`](notebooks/02_target_construction.ipynb) | Construcción del Target | Derivación matemática de LEQ, manejo de divisiones por cero y dinámica de disposición |
| [`03_feature_engineering.ipynb`](notebooks/03_feature_engineering.ipynb) | Ingeniería de Features | Variables de comportamiento pre-default, tramos de uso y partición estratificada 80/20 |
| [`04_ccf_model.ipynb`](notebooks/04_ccf_model.ipynb) | Modelado | Factor Fijo Basilea, Media Histórica, Champion Fractional Logit y Challenger XGBoost |
| [`05_validation.ipynb`](notebooks/05_validation.ipynb) | Validación e Integración ECL | Calibración por tramos de uso y simulación integral de provisiones $\text{PD} \times \text{LGD} \times \text{EAD}$ |
| [`06_monitoring.ipynb`](notebooks/06_monitoring.ipynb) | Monitoreo y Alertas | PSI de estabilidad y sistema de alertas operacionales de velocidad de disposición |

---

## Conclusiones Clave

1. Los factores fijos regulatorios ignoran el comportamiento de aceleración de deuda del deudor moroso, subestimando la exposición final en líneas revolventes activas.
2. El modelo Fractional Logit asegura predicciones acotadas en $[0, 1]$ y reduce el sesgo agregado de cartera a menos de 1%.
3. Con un CCF modelado la provisión IFRS 9 sube 1,5% frente al factor fijo en esta cartera sintética.
4. Los resultados provienen de datos simulados; con una cartera real el siguiente paso es recalibrar los modelos y los cortes del semáforo.
