# Marco de Modelado de Riesgo de Crédito IFRS 9: PD, LGD, CCF/EAD y ECL

Proyecto de portafolio sobre modelado de riesgo de crédito inspirado en la normativa **IFRS 9**. El repositorio desarrolla los tres parámetros de riesgo y los integra en un motor de **Pérdida Crediticia Esperada** (*Expected Credit Loss*, ECL) con clasificación por etapas, PD de toda la vida, descuento y escenarios prospectivos:

$$\text{ECL} = \sum_{s} w_s \sum_{t=1}^{H} \text{PD}^{\text{marg}}_{t,s} \times \text{LGD}_{s} \times \text{EAD}_t \times \frac{1}{(1+\text{TIE})^{t}}$$

donde:

* **PD (*Probability of Default*)**: probabilidad de incumplimiento; a 12 meses en Etapa 1 y de toda la vida (*lifetime*) en Etapa 2.
* **LGD (*Loss Given Default*)**: porcentaje de la exposición que no se recupera tras el default ($\text{LGD} = 1 - \text{Tasa de Recuperación}$).
* **EAD (*Exposure at Default*)**: exposición al momento del default; en líneas revolventes se estima con el factor de conversión (**CCF / LEQ**).
* **H**: horizonte de la pérdida (1 año en Etapa 1; vida remanente en Etapa 2), **TIE**: tasa de interés efectiva y **$w_s$**: peso del escenario macroeconómico $s$. En Etapa 3 la PD es 1 y la ECL es $\text{LGD} \times \text{EAD}$.

> **Importante:** es una implementación educativa y de portafolio. No constituye una implementación regulatoria completa de IFRS 9 ni afirma cumplir con sus requisitos.

---

## Flujo del proyecto

```mermaid
flowchart LR
    subgraph PD["PD · Probabilidad de incumplimiento"]
        PD1[Give Me Some Credit<br/>150.000 clientes] --> PD2[EDA y calidad de datos]
        PD2 --> PD3[Features sin fuga]
        PD3 --> PD4[Logit champion<br/>XGBoost challenger]
        PD4 --> PD5[Validación y PSI]
    end
    subgraph LGD["LGD · Severidad"]
        L1[Cartera hipotecaria<br/>1.817 defaults] --> L2[Población en default<br/>y control de fuga]
        L2 --> L3[Fractional Logit champion<br/>XGBoost challenger]
        L3 --> L4[Calibración y Downturn LGD]
    end
    subgraph CCF["CCF / EAD · Exposición"]
        C1[Cartera revolvente sintética<br/>15.000 líneas] --> C2[Target LEQ t → T]
        C2 --> C3[Fractional Logit champion<br/>XGBoost challenger]
        C3 --> C4[EAD y sesgo monetario]
    end
    PD5 --> E1
    L4 --> E1
    C4 --> E1
    subgraph ECL["ECL · Provisión IFRS 9"]
        E1[Staging<br/>Etapa 1 / 2 / 3] --> E2[PD 12m o lifetime]
        E2 --> E3[Descuento a TIE]
        E3 --> E4[Escenarios ponderados<br/>optimista · base · pesimista]
        E4 --> E5[ECL y cobertura<br/>por etapa]
    end
```

---

## Estructura del repositorio

```text
IFRS9-Credit-Risk/
├── PD/                 # Probabilidad de Incumplimiento
│   ├── notebooks/      # 01–07: EDA → calidad → features → logit → XGBoost → validación → PSI
│   ├── src/            # Preprocesamiento y pipeline de entrenamiento
│   └── README.md
├── LGD/                # Severidad de la Pérdida
│   ├── notebooks/      # 01–06: EDA → población en default → features → modelos → validación → estrés
│   ├── src/            # Fractional Logit GLM, Two-Stage Hurdle, métricas y PSI
│   ├── metrics.md      # Métricas tal como salen de los notebooks
│   └── README.md
├── CCF/                # Factor de Conversión y Exposición al Incumplimiento
│   ├── notebooks/      # 01–06: requisitos de datos → target LEQ → features → modelos → ECL → monitoreo
│   ├── src/            # Generador de cartera sintética, target LEQ/CCF, modelos y métricas de EAD
│   ├── metrics.md
│   └── README.md
├── ECL/                # Motor de provisiones IFRS 9 (staging, lifetime, descuento, escenarios)
│   ├── src/ecl.py
│   ├── run_ecl_demo.py # Demostración reproducible sobre cartera sintética
│   ├── reports/        # Resumen y gráfico generados por la demostración
│   └── README.md
├── common/metrics.py   # Métricas comunes (AUC, Gini, KS)
├── docs/img/           # Gráficos usados en la documentación
├── tests/              # Pruebas unitarias
└── requirements.txt
```

## Filosofía de modelado

| Módulo | Objetivo | Champion | Challenger | Criterios de evaluación |
|---|---|---|---|---|
| **PD** | Morosidad grave (90+ días) en 2 años (`SeriousDlqin2yrs`) | Regresión logística | XGBoost | AUC, Gini, KS, Brier, deciles de riesgo, PSI |
| **LGD** | Severidad económica ($\text{LGD} \in [0, 1]$) | Fractional Logit GLM | XGBoost | MAE, RMSE, cotas $[0, 1]$, calibración por LTV, Downturn LGD |
| **CCF / EAD** | Disposición de la línea no usada ($\text{LEQ} \in [0, 1]$) | Fractional Logit GLM | XGBoost | MAE de LEQ, sesgo monetario de EAD, impacto en ECL |
| **ECL** | Provisión IFRS 9 | Staging + PD lifetime + escenarios | — | Cobertura ECL/EAD por etapa y por escenario |

---

## Resultados principales

Las cifras salen de las salidas guardadas en los notebooks de cada módulo (conjunto de prueba, semilla 42).

### 1. PD · Give Me Some Credit

| Modelo | AUC | Gini | KS | Brier |
|---|---:|---:|---:|---:|
| **Regresión logística (champion)** | 0.8628 | 0.7257 | 0.5685 | 0.0494 |
| XGBoost (challenger) | 0.8700 | 0.7401 | 0.5835 | 0.0486 |

La tasa de default observada sube de 0,30% en el decil de menor riesgo a 35,97% en el de mayor riesgo, y la PD promedio predicha sigue de cerca a la tasa observada en cada decil.

<img src="docs/img/pd_calibracion.png" width="520" alt="Curva de calibración de la PD">

### 2. LGD · Cartera hipotecaria en default

| Modelo | MAE | RMSE | $R^2$ |
|---|---:|---:|---:|
| Media histórica | 0.3133 | 0.3590 | -0.001 |
| **Fractional Logit (champion)** | 0.2683 | 0.3281 | 0.164 |
| XGBoost (challenger) | 0.2659 | 0.3302 | 0.153 |

El LTV ordena bien la severidad (LGD media de 19% con LTV < 60% frente a 52% en hipotecas con LTV > 100%), aunque el poder explicativo individual es moderado ($R^2 \approx 0{,}16$), algo habitual en LGD por su distribución bimodal. Una caída de 20% en el valor de las garantías sube la LGD promedio de 31,6% a 38,6% (+693 pbs).

<img src="docs/img/lgd_downturn.png" width="520" alt="Downturn LGD ante caídas del colateral">

### 3. CCF / EAD · Cartera revolvente sintética

| Modelo | MAE de LEQ | $R^2$ de LEQ | Sesgo total de EAD |
|---|---:|---:|---:|
| Factor fijo regulatorio (75% / 50%) | 0.246 | -0.658 | -5,00% |
| Media histórica | 0.189 | -0.006 | +1,11% |
| **Fractional Logit (champion)** | 0.182 | 0.104 | -0,78% |
| XGBoost (challenger) | 0.174 | 0.174 | -0,65% |

El factor fijo subestima la exposición total en 5%; el modelo champion reduce ese sesgo a menos de 1%.

<img src="docs/img/ccf_ead_tramos.png" width="620" alt="EAD por tramo de utilización">

### 4. ECL · Motor de provisiones (demostración sintética)

| Etapa | Operaciones | Cobertura (ECL / EAD) |
|---|---:|---:|
| Etapa 1 (ECL 12 meses) | 4.119 | 0,76% |
| Etapa 2 (ECL lifetime) | 788 | 3,03% |
| Etapa 3 (deterioro) | 93 | 29,89% |
| **Total** | **5.000** | **1,69%** |

La ECL ponderada (optimista 20%, base 50%, pesimista 30%) es 11% mayor que la del escenario base, lo que muestra el efecto de la no linealidad de las pérdidas que pide IFRS 9 5.5.17. Ver [`ECL/README.md`](ECL/README.md).

<img src="ECL/reports/ecl_por_etapa.png" width="720" alt="ECL por etapa y por escenario">

---

## Cómo replicar

### 1. Entorno

```bash
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Datos

Los datos no se suben al repositorio (ver `.gitignore`). Colócalos así antes de correr los notebooks:

| Módulo | Archivo esperado | Origen |
|---|---|---|
| PD | `PD/data/raw/cs-training.csv` | Competencia pública *Give Me Some Credit* de Kaggle |
| LGD | `LGD/data/raw/lgd.csv` | Datos de acompañamiento del libro *Credit Risk Analytics* (Baesens, Roesch y Scheule, 2016) |
| CCF | `CCF/data/raw/revolving_ccf_portfolio.csv` | Cartera sintética: `python CCF/src/generator.py` (desde la raíz) |

### 3. Ejecución

1. Corre los notebooks de cada módulo en orden numérico desde su carpeta `notebooks/` (`jupyter notebook`). Cada notebook guarda en `data/processed/` y `models/` lo que necesita el siguiente.
2. Corre el motor de provisiones: `python ECL/run_ecl_demo.py`.
3. Corre las pruebas: `python -m unittest discover -s tests`

---

## Limitaciones y próximos pasos

- **CCF** usa una cartera sintética, porque los datos públicos no traen saldo, límite y exposición emparejados en el tiempo. Sus cifras ilustran el método, no un portafolio real.
- **PD**: el PSI compara dos particiones aleatorias del mismo dataset, así que mide estabilidad entre muestras, no en el tiempo. Falta un ajuste *point-in-time* con variables macroeconómicas.
- **ECL**: la estructura temporal de la PD asume riesgo anual constante y los multiplicadores de escenario son ilustrativos. El siguiente paso natural es un modelo satélite que vincule la PD con variables macro (PBI, desempleo, tasas) y curvas de PD por segmento.
- **LGD**: usa la LGD realizada del dataset; no descuenta los flujos de recuperación por fecha.

## Descargo de responsabilidad

Este repositorio es un proyecto técnico y educativo inspirado en prácticas de la industria bancaria y en IFRS 9 / Basilea. No debe usarse en producción sin calibración con datos internos de la entidad, tasas efectivas reales y validación independiente.
