# Motor de Pérdida Crediticia Esperada (ECL) bajo IFRS 9

Este módulo une las salidas de los módulos **PD**, **LGD** y **CCF/EAD** en la provisión IFRS 9. Agrega las piezas que separan un cálculo IFRS 9 de un simple $\text{PD} \times \text{LGD} \times \text{EAD}$:

| Pieza | Referencia IFRS 9 | Implementación |
|---|---|---|
| Clasificación por etapas (*staging*) | 5.5.3, 5.5.5, 5.5.11, B5.5.37 | `assign_stage` |
| PD de toda la vida (*lifetime*) | 5.5.3, B5.5.22 | `pd_term_structure` |
| Descuento a la tasa de interés efectiva | B5.5.44 | `compute_ecl` |
| Escenarios prospectivos ponderados | 5.5.17(a), B5.5.42 | `compute_weighted_ecl` |
| Cobertura por etapa | Revelación habitual (IFRS 7) | `summarize_by_stage` |

## 1. Staging

| Etapa | Regla en este ejemplo | Horizonte de la ECL |
|---|---|---|
| **Etapa 1** | Sin incremento significativo del riesgo (SICR) | 12 meses |
| **Etapa 2** | La PD a 12 meses es al menos **2 veces** la de originación **y** sube al menos **0,5 puntos**, o la operación tiene **30+ días** de atraso (presunción refutable) | Vida remanente |
| **Etapa 3** | Default observado o **90+ días** de atraso (presunción refutable) | Vida remanente con PD = 1 |

La regla combina un umbral relativo y uno absoluto para no mover a Etapa 2 operaciones de muy bajo riesgo cuya PD se duplica desde niveles mínimos (por ejemplo, de 0,1% a 0,2%).

## 2. PD lifetime

Con un riesgo anual constante igual a la PD a 12 meses:

$$\text{PD}^{\text{acum}}(t) = 1 - (1 - \text{PD}_{12m})^{t} \qquad \text{PD}^{\text{marg}}(t) = (1 - \text{PD}_{12m})^{t-1} \cdot \text{PD}_{12m}$$

Es el supuesto más simple; en la práctica se reemplaza por curvas de PD por segmento (matrices de transición o modelos de supervivencia).

## 3. ECL por operación

$$\text{ECL} = \sum_{t=1}^{H} \text{PD}^{\text{marg}}(t) \times \text{LGD} \times \text{EAD}_t \times (1 + \text{TIE})^{-t}$$

* $H = 1$ en Etapa 1 y $H$ = años remanentes en Etapa 2.
* $\text{EAD}_t$ se amortiza linealmente (opción `amortizing=True`) o se mantiene constante, como en líneas revolventes.
* En Etapa 3: $\text{ECL} = \text{LGD} \times \text{EAD}$.

## 4. Escenarios prospectivos

| Escenario | Peso | Multiplicador de PD | Multiplicador de LGD |
|---|---:|---:|---:|
| Optimista | 20% | 0,80 | 0,95 |
| Base | 50% | 1,00 | 1,00 |
| Pesimista | 30% | 1,50 | 1,15 |

$$\text{ECL}_{\text{final}} = \sum_s w_s \cdot \text{ECL}_s$$

Como la pérdida no es lineal en la PD, la ECL ponderada no es igual a la ECL del escenario base: en la demostración resulta 11% mayor. Los multiplicadores son ilustrativos; en una entidad se obtienen de modelos satélite que relacionan la PD y la LGD con variables macroeconómicas.

## 5. Demostración

```bash
python ECL/run_ecl_demo.py
```

Genera una cartera **sintética** de 5.000 préstamos (semilla 42), asigna etapas, calcula la ECL por escenario y guarda:

* [`reports/ecl_resumen.md`](reports/ecl_resumen.md): EAD, ECL y cobertura por etapa y por escenario.
* [`reports/ecl_por_etapa.png`](reports/ecl_por_etapa.png): gráfico de la provisión.

![ECL por etapa y escenario](reports/ecl_por_etapa.png)

## 6. Uso con los otros módulos

```python
import pandas as pd
from ECL.src.ecl import assign_stage, compute_weighted_ecl, summarize_by_stage

cartera = pd.DataFrame({
    "pd_origination": ...,   # PD a 12 meses al originar (módulo PD)
    "pd_12m": ...,           # PD a 12 meses actual (módulo PD)
    "days_past_due": ...,
    "lgd": ...,              # LGD predicha (módulo LGD)
    "ead": ...,              # EAD = saldo + LEQ × línea no usada (módulo CCF)
    "eir": ...,              # tasa de interés efectiva anual
    "remaining_years": ...,
})
cartera["stage"] = assign_stage(cartera["pd_12m"], cartera["pd_origination"], cartera["days_past_due"])
cartera = cartera.join(compute_weighted_ecl(cartera))
print(summarize_by_stage(cartera))
```

## Limitaciones

* Umbrales de SICR y pesos de escenarios ilustrativos, sin calibrar.
* Riesgo anual constante para la PD lifetime.
* La etapa se fija con el escenario base y no cambia entre escenarios.
* No modela pagos anticipados, curas (regreso de Etapa 2 o 3 a Etapa 1) ni periodos de prueba.
