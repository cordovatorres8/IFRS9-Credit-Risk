# Resultados de la demostración ECL (cartera sintética)

Cartera sintética de 5,000 préstamos, semilla 42. Generado con `python ECL/run_ecl_demo.py`.

## Provisión por etapa (ECL ponderada por escenarios)

| Etapa | Operaciones | EAD | ECL | Cobertura (ECL/EAD) |
|---|---:|---:|---:|---:|
| Etapa 1 | 4,119 | 68,669,714 | 519,975 | 0.76% |
| Etapa 2 | 788 | 13,469,203 | 408,500 | 3.03% |
| Etapa 3 | 93 | 1,641,562 | 490,650 | 29.89% |
| Total | 5,000 | 83,780,479 | 1,419,126 | 1.69% |

## Provisión por escenario macroeconómico

| Escenario | Peso | Multiplicador PD | Multiplicador LGD | ECL total | Cobertura |
|---|---:|---:|---:|---:|---:|
| Optimista | 20% | 0.80 | 0.95 | 1,062,448 | 1.27% |
| Base | 50% | 1.00 | 1.00 | 1,273,392 | 1.52% |
| Pesimista | 30% | 1.50 | 1.15 | 1,899,802 | 2.27% |
| **Ponderada** | 100% | — | — | **1,419,126** | **1.69%** |
