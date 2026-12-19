"""Motor de Pérdida Crediticia Esperada (ECL) bajo IFRS 9.

Integra las salidas de los módulos PD, LGD y CCF/EAD en el cálculo de provisiones:

1. Clasificación por etapas (*staging*) según IFRS 9 5.5.3 y 5.5.5:
   - Etapa 1: sin incremento significativo del riesgo de crédito (SICR) -> ECL a 12 meses.
   - Etapa 2: con SICR desde el reconocimiento inicial -> ECL de toda la vida (*lifetime*).
   - Etapa 3: con deterioro crediticio (default) -> ECL lifetime con PD = 1.
2. Estructura temporal de la PD (PD marginal y acumulada) a partir de la PD a 12 meses.
3. Descuento de las pérdidas a la tasa de interés efectiva (TIE / EIR), IFRS 9 B5.5.44.
4. Ponderación por escenarios macroeconómicos prospectivos (*forward-looking*), IFRS 9 5.5.17.

Es una implementación educativa: los umbrales de SICR y los multiplicadores de escenario
son supuestos ilustrativos que en una entidad real se calibran y se aprueban en gobierno.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping

import numpy as np
import pandas as pd

STAGE_1, STAGE_2, STAGE_3 = 1, 2, 3
_PD_CAP = 0.9999


@dataclass(frozen=True)
class Scenario:
    """Escenario macroeconómico con su peso y sus ajustes sobre PD y LGD."""

    weight: float
    pd_multiplier: float = 1.0
    lgd_multiplier: float = 1.0


DEFAULT_SCENARIOS: Dict[str, Scenario] = {
    "Optimista": Scenario(weight=0.20, pd_multiplier=0.80, lgd_multiplier=0.95),
    "Base": Scenario(weight=0.50, pd_multiplier=1.00, lgd_multiplier=1.00),
    "Pesimista": Scenario(weight=0.30, pd_multiplier=1.50, lgd_multiplier=1.15),
}


def assign_stage(
    pd_12m_current,
    pd_12m_origination,
    days_past_due,
    is_default=None,
    relative_threshold: float = 2.0,
    absolute_threshold: float = 0.005,
    backstop_dpd: int = 30,
    default_dpd: int = 90,
) -> np.ndarray:
    """Asigna la etapa IFRS 9 de cada operación.

    - Etapa 3: default observado o mora >= ``default_dpd`` días (presunción refutable de 90 días, B5.5.37).
    - Etapa 2: SICR cuantitativo (la PD actual es al menos ``relative_threshold`` veces la PD de
      originación y además sube al menos ``absolute_threshold`` puntos) o mora >= ``backstop_dpd``
      días (presunción refutable de 30 días, 5.5.11).
    - Etapa 1: resto de la cartera.
    """
    pd_cur = np.asarray(pd_12m_current, dtype=float)
    pd_orig = np.asarray(pd_12m_origination, dtype=float)
    dpd = np.asarray(days_past_due, dtype=float)
    defaulted = np.zeros(pd_cur.shape, dtype=bool) if is_default is None else np.asarray(is_default, dtype=bool)

    ratio = np.divide(pd_cur, pd_orig, out=np.full(pd_cur.shape, np.inf), where=pd_orig > 0)
    sicr_quant = (ratio >= relative_threshold) & ((pd_cur - pd_orig) >= absolute_threshold)
    sicr_backstop = dpd >= backstop_dpd

    stage = np.full(pd_cur.shape, STAGE_1, dtype=int)
    stage[sicr_quant | sicr_backstop] = STAGE_2
    stage[defaulted | (dpd >= default_dpd)] = STAGE_3
    return stage


def pd_term_structure(pd_12m, n_years: int) -> pd.DataFrame:
    """Estructura temporal de PD con riesgo (hazard) anual constante.

    PD acumulada(t) = 1 - (1 - PD_12m)^t ; PD marginal(t) = S(t-1) * PD_12m,
    donde S(t) es la probabilidad de sobrevivir sin default hasta el año t.
    """
    if n_years < 1:
        raise ValueError("n_years debe ser al menos 1")
    p = float(np.clip(pd_12m, 0.0, _PD_CAP))
    years = np.arange(1, n_years + 1)
    survival_prev = (1.0 - p) ** (years - 1)
    marginal = survival_prev * p
    cumulative = 1.0 - (1.0 - p) ** years
    return pd.DataFrame({"year": years, "marginal_pd": marginal, "cumulative_pd": cumulative})


def _ecl_single(
    stage: int,
    pd_12m: float,
    lgd: float,
    ead: float,
    eir: float,
    remaining_years: float,
    amortizing: bool,
) -> float:
    lgd = float(np.clip(lgd, 0.0, 1.0))
    if stage == STAGE_3:
        # Activo con deterioro: la PD es 1 y la pérdida esperada es LGD x EAD.
        return lgd * ead

    maturity = max(int(np.ceil(remaining_years)), 1)
    horizon = 1 if stage == STAGE_1 else maturity
    p = float(np.clip(pd_12m, 0.0, _PD_CAP))

    ecl = 0.0
    for t in range(1, horizon + 1):
        marginal_pd = (1.0 - p) ** (t - 1) * p
        ead_t = ead * (1.0 - (t - 1) / maturity) if amortizing else ead
        discount = (1.0 + eir) ** (-t)
        ecl += marginal_pd * lgd * ead_t * discount
    return ecl


def compute_ecl(
    portfolio: pd.DataFrame,
    pd_col: str = "pd_12m",
    lgd_col: str = "lgd",
    ead_col: str = "ead",
    stage_col: str = "stage",
    eir_col: str = "eir",
    term_col: str = "remaining_years",
    amortizing: bool = True,
) -> pd.Series:
    """ECL por operación según su etapa (12 meses en Etapa 1, lifetime en Etapas 2 y 3)."""
    values = [
        _ecl_single(
            int(row[stage_col]),
            float(row[pd_col]),
            float(row[lgd_col]),
            float(row[ead_col]),
            float(row[eir_col]),
            float(row[term_col]),
            amortizing,
        )
        for _, row in portfolio.iterrows()
    ]
    return pd.Series(values, index=portfolio.index, name="ecl")


def _validate_scenarios(scenarios: Mapping[str, Scenario]) -> None:
    total = sum(s.weight for s in scenarios.values())
    if not np.isclose(total, 1.0):
        raise ValueError(f"Los pesos de los escenarios deben sumar 1 (suman {total:.4f})")
    if any(s.weight < 0 for s in scenarios.values()):
        raise ValueError("Los pesos de los escenarios no pueden ser negativos")


def compute_weighted_ecl(
    portfolio: pd.DataFrame,
    scenarios: Mapping[str, Scenario] = DEFAULT_SCENARIOS,
    pd_col: str = "pd_12m",
    lgd_col: str = "lgd",
    **kwargs,
) -> pd.DataFrame:
    """ECL por escenario y ECL final ponderada por probabilidad (IFRS 9 5.5.17(a)).

    La etapa se mantiene fija entre escenarios (se determina con la PD del escenario base);
    cada escenario escala la PD y la LGD con sus multiplicadores.
    """
    _validate_scenarios(scenarios)
    out = pd.DataFrame(index=portfolio.index)
    weighted = np.zeros(len(portfolio))
    for name, sc in scenarios.items():
        shocked = portfolio.copy()
        shocked[pd_col] = np.clip(portfolio[pd_col] * sc.pd_multiplier, 0.0, _PD_CAP)
        shocked[lgd_col] = np.clip(portfolio[lgd_col] * sc.lgd_multiplier, 0.0, 1.0)
        ecl_s = compute_ecl(shocked, pd_col=pd_col, lgd_col=lgd_col, **kwargs)
        out[f"ecl_{name}"] = ecl_s
        weighted += sc.weight * ecl_s.to_numpy()
    out["ecl_ponderada"] = weighted
    return out


def summarize_by_stage(portfolio: pd.DataFrame, ecl_col: str = "ecl_ponderada", ead_col: str = "ead",
                       stage_col: str = "stage") -> pd.DataFrame:
    """Resumen de exposición, provisión y cobertura (ECL / EAD) por etapa."""
    grouped = portfolio.groupby(stage_col).agg(
        operaciones=(ead_col, "size"),
        ead=(ead_col, "sum"),
        ecl=(ecl_col, "sum"),
    )
    total = pd.DataFrame(
        {"operaciones": [grouped["operaciones"].sum()], "ead": [grouped["ead"].sum()], "ecl": [grouped["ecl"].sum()]},
        index=["Total"],
    )
    grouped.index = [f"Etapa {i}" for i in grouped.index]
    result = pd.concat([grouped, total])
    result["cobertura_pct"] = result["ecl"] / result["ead"] * 100.0
    return result
