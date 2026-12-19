# Modelado de Severidad de la Pérdida (LGD)

## Visión General

Este módulo desarrolla un marco integral de estimación de la **Severidad de la Pérdida (*Loss Given Default* - LGD)** bajo los lineamientos de **IFRS 9** (Fase 3 y descuento de flujos recuperados) y **Basilea (IRB Avanzado CRE32)**.

El objetivo es cuantificar el porcentaje económico de pérdida sobre la exposición no recuperado una vez que se produce el incumplimiento:

$$\text{ECL} = \text{PD} \times \text{LGD} \times \text{EAD}$$

donde:

$$\text{LGD} = 1 - \text{Tasa de Recuperación} = \frac{\text{Pérdida Neta Económica}}{\text{Exposición al Incumplimiento (EAD)}}$$

El flujo de trabajo comprende:
- Análisis Exploratorio de Datos (EDA) sobre la distribución bimodal típica de recuperaciones hipotecarias
- Delimitación formal de la población en default (`event == 1`)
- Protocolo riguroso de prevención de fuga de información (*leakage*)
- Transformaciones no lineales de cobertura del colateral ($\text{LTV}$) y segmentación regulatoria
- Modelado múltiple (Línea base, Benchmark OLS, Champion Fractional Logit, Two-Stage Hurdle y Challenger XGBoost)
- Calibración por deciles de LTV y diagnóstico de residuos
- Validación por subgrupos de destino del crédito y sensibilidad a registros duplicados
- Monitoreo de estabilidad poblacional mediante el Índice de Estabilidad Poblacional (PSI)
- Pruebas de estrés macroeconómico y cálculo de **Downturn LGD**

---

## Dataset

Se utiliza la cartera hipotecaria europea del compendio *Credit Risk Analytics* (Baesens, Roesch y Scheule), compuesta por 2.545 contratos de crédito.

Variables principales:

| Variable | Descripción | Rol en el Flujo |
|---|---|---|
| `LTV` | Ratio Préstamo-Valor (*Loan-to-Value*, cobertura de la garantía) | Predictor primario de recuperación |
| `purpose1` | Indicador binario de destino (1 = Alquiler / Comercial, 0 = Vivienda propia) | Predictor secundario y variable de estratificación |
| `Recovery_rate` | Tasa de recuperación observada | Complemento algebraico ($1 - LGD$); excluida de $X$ |
| `lgd_time` | Severidad realizada ($[0, 1]$) | **Variable Objetivo (*Target*)** |
| `event` | Indicador de evento de default/cura (1 = default, 0 = no evento) | Filtro de población; excluido de $X$ |
| `y_logistic`, `lnrr`, `Y_probit` | Transformaciones del outcome | Derivadas posteriores al workout; excluidas |

Los datos crudos y procesados están excluidos de Git mediante `.gitignore`.

---

## Delimitación de Población y Control de Fuga

### 1. Condicionalidad al Default
Siguiendo las directrices internacionales, **la LGD se estima estrictamente sobre los contratos que entraron en default**:
$$\text{Muestra de Modelado} = \{i : \text{event}_i = 1\} \quad (N = 1.817)$$

Los contratos sin default (`event == 0`, 728 cuentas) no experimentan liquidación de garantías; incluirlos sesga artificialmente a la baja la estimación de la severidad.

### 2. Purga de Fuga Post-Default
Las variables derivadas de las recuperaciones posteriores (`Recovery_rate`, `y_logistic`, `lnrr`, `Y_probit`) fueron eliminadas. El conjunto predictivo se restringe a variables conocidas al momento exacto del default.

---

## Partición de Datos

La muestra en default se dividió mediante una partición estratificada por el destino del préstamo (80/20, estratificada por `purpose1`, semilla fija 42):

| Partición | Observaciones | Proporción Alquiler (`purpose1=1`) | LGD Media |
|---|---:|---:|---:|
| **Entrenamiento (Train)** | 1.453 | 8,88% | 32,10% |
| **Validación (Test)** | 364 | 8,79% | 31,62% |

---

## Ingeniería de Características

Para capturar la no linealidad de los costes de liquidación judicial y la pérdida acelerada en garantías deficitarias:
* $\log(\text{LTV})$: Suaviza la asimetría de los valores elevados de LTV.
* $\sqrt{\text{LTV}}$: Modela el rendimiento decreciente de la cobertura.
* $\text{LTV}^2$: Modela la aceleración cuadrática del quebranto en préstamos *underwater* ($\text{LTV} > 1.0$).
* $\text{LTV} \times \text{purpose1}$: Interacción de riesgo para inmuebles de inversión.
* **Tramos Regulatorios de LTV**: Segmentación ($<60\%$, $60-80\%$, $80-100\%$, $>100\%$) que refleja un incremento monotónico de la severidad promedio desde 19,1% ($<60\%$) hasta 52,4% ($>100\%$) en la muestra de entrenamiento.

> **Variables por modelo:** el Champion Fractional Logit usa solo `LTV` y `purpose1` (parsimonia e interpretabilidad), el benchmark OLS usa `LTV` y XGBoost usa las cinco variables (`LTV`, `purpose1`, `log_LTV`, `LTV_sq`, `LTV_purpose1`).

---

## Estrategia de Modelado

Se evaluaron cinco arquitecturas sobre el conjunto de test independiente:

### 1. Fractional Logit GLM — Modelo Champion
El modelo Fraccional Logit (Papke & Wooldridge, 1996) es seleccionado como **Modelo Champion**:
* Utiliza una familia Quasi-Binomial con función de enlace Logit:
  $$E[\text{LGD} \mid X] = \frac{1}{1 + e^{-X\beta}}$$
* **Garantía Matemática**: Las predicciones están acotadas estrictamente en el intervalo $(0, 1)$, eliminando por diseño la posibilidad de predecir pérdidas negativas o superiores al 100%.
* Coeficientes directamente interpretables en términos de *odds ratios*.

### 2. XGBoost Regressor — Modelo Challenger
Modelo no lineal basado en árboles con aumento de gradiente que sirve como cota de referencia de aprendizaje automático.

### 3. Regresión Lineal OLS — Benchmark Lineal
Referencia clásica de mínimos cuadrados ordinarios.

### 4. Two-Stage Hurdle Model — Especialista Bimodal
Modela en dos etapas la masa en cero (créditos recuperados al 100%) y la severidad condicionada:
* Etapa 1: Clasificador logístico para la probabilidad de pérdida positiva ($\text{LGD} > 2\%$).
* Etapa 2: Regresión para la severidad en préstamos con pérdida efectiva.

---

## Rendimiento en el Conjunto de Test

Cifras tal como aparecen en `notebooks/04_lgd_model.ipynb` (364 contratos de prueba):

| Modelo | Rol | MAE | RMSE | $R^2$ | MedAE | Sesgo (pred. − real) | Fuera de $[0, 1]$ |
|---|---|---:|---:|---:|---:|---:|---:|
| **Baseline (Media)** | Benchmark | 0.3133 | 0.3590 | -0.0011 | 0.2945 | -0.0117 | 0.0% |
| **Regresión Lineal (OLS)** | Benchmark | 0.2693 | 0.3281 | 0.1637 | 0.2199 | -0.0127 | 0.0%* |
| **Fractional Logit** | **Champion** | **0.2683** | **0.3281** | **0.1636** | **0.2179** | **-0.0126** | **0.0% (garantizado)** |
| **Two-Stage Hurdle** | Alternativo | 0.2680 | 0.3280 | 0.1645 | 0.2192 | -0.0151 | 0.0% |
| **XGBoost** | **Challenger** | 0.2659 | 0.3302 | 0.1530 | 0.1968 | -0.0104 | 0.0% |

*\*En esta muestra no hubo predicciones fuera de rango, pero OLS no garantiza dicha cota bajo extrapolación o estrés macroeconómico.*

> **Racional de selección Champion**: Fractional Logit iguala la exactitud de OLS y del modelo en dos etapas con solo dos variables, garantiza predicciones dentro de $[0, 1]$ y es directamente interpretable. XGBoost reduce un poco el MAE, pero no el RMSE, por lo que la ganancia no compensa la pérdida de transparencia.

---

## Calibración por Deciles de LTV

Cifras de `notebooks/05_validation.ipynb` (8 tramos por cuantiles de LTV en la muestra de prueba):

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

El modelo ordena bien el riesgo de extremo a extremo (de ~14% a ~55%), pero con desviaciones de hasta 12 puntos en tramos intermedios: con unas 45 observaciones por tramo y una LGD bimodal, el ruido muestral es alto. A nivel cartera el sesgo es pequeño (-1,3 pp). En una aplicación real conviene agregar variables (antigüedad, región, tipo de garantía, costo de cobranza) y revisar la calibración por segmento.

---

## Pruebas de Estrés y Downturn LGD

Se simulan caídas del valor de las garantías (LTV estresado = LTV / (1 − caída)) y se recalcula la LGD con el modelo Champion sobre la muestra de prueba (`notebooks/06_monitoring.ipynb`):

| Escenario | Caída del colateral | LTV medio estresado | Hipotecas con LTV > 100% | LGD promedio | Incremento |
|---|---:|---:|---:|---:|---:|
| **Línea base** | 0% | 0,74 | 23,4% | 31,63% | — |
| **Downturn leve** | -10% | 0,83 | 35,2% | 34,69% | +306 pbs |
| **Downturn severo** | -20% | 0,93 | 46,4% | 38,55% | +693 pbs |
| **Crisis extrema** | -30% | 1,06 | 56,3% | 43,47% | +1.185 pbs |

![Downturn LGD](../docs/img/lgd_downturn.png)

El PSI entre entrenamiento y prueba es de 0,025 para el LTV y de 0,050 para la LGD predicha (ambos estables, < 0,10). Como en el módulo PD, se trata de dos particiones aleatorias de la misma cartera, no de una comparación en el tiempo.

---

## Cuadernos del Módulo

| Cuaderno | Enfoque | Contenido Principal |
|---|---|---|
| [`01_eda.ipynb`](notebooks/01_eda.ipynb) | Exploración | Verificación de identidad $1 - RR$, distribución bimodal de LGD, dispersión LTV vs LGD |
| [`02_target_definition.ipynb`](notebooks/02_target_definition.ipynb) | Target y Población | Filtrado a `event == 1`, protocolo antifuga y partición estratificada 80/20 |
| [`03_feature_engineering.ipynb`](notebooks/03_feature_engineering.ipynb) | Ingeniería de Features | $\log(\text{LTV})$, $\text{LTV}^2$, interacciones y tramos regulatorios de LTV |
| [`04_lgd_model.ipynb`](notebooks/04_lgd_model.ipynb) | Modelado | Baseline, OLS, Fractional Logit (Champion), Two-Stage, XGBoost (Challenger) |
| [`05_validation.ipynb`](notebooks/05_validation.ipynb) | Validación | Calibración por decil, residuos, análisis por segmento y prueba con duplicados |
| [`06_monitoring.ipynb`](notebooks/06_monitoring.ipynb) | Monitoreo y Estrés | PSI de estabilidad y pruebas de estrés macroeconómico para Downturn LGD |

---

## Conclusiones Clave

1. La delimitación muestral a créditos fallidos (`event == 1`) es obligatoria para estimar la severidad real de cobro.
2. El modelo Fractional Logit elimina el riesgo de predecir valores fuera de $[0, 1]$ manteniendo la simplicidad requerida en riesgo de crédito.
3. La cobertura de la garantía inmobiliaria (LTV) explica la mayor parte de la variación de la pérdida.
4. Ante un choque de -20% en las tasaciones inmobiliarias, la LGD promedio sube en unos +690 puntos básicos, una referencia útil para el ajuste prospectivo de la provisión.
5. La calibración por tramos es desigual en la zona media de LTV; es el principal punto a mejorar del módulo.
