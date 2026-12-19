"""Demostración end-to-end del motor ECL de IFRS 9 sobre una cartera sintética.

Uso (desde la raíz del repositorio):
    python ECL/run_ecl_demo.py

Genera en ECL/reports/:
    - ecl_resumen.md        Tabla de EAD, ECL y cobertura por etapa y por escenario.
    - ecl_por_etapa.png     Gráfico de provisión y cobertura por etapa y por escenario.

La cartera es SINTÉTICA (semilla fija) y solo ilustra la mecánica de staging, PD lifetime,
descuento a TIE y ponderación de escenarios. Sus cifras no representan ninguna entidad real.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ECL.src.ecl import (  # noqa: E402
    DEFAULT_SCENARIOS,
    assign_stage,
    compute_weighted_ecl,
    summarize_by_stage,
)

REPORTS = ROOT / "ECL" / "reports"


def generate_portfolio(n: int = 5000, seed: int = 42) -> pd.DataFrame:
    """Cartera sintética de préstamos con PD de originación y PD actual (deriva de riesgo)."""
    rng = np.random.default_rng(seed)
    pd_orig = np.clip(rng.lognormal(mean=np.log(0.02), sigma=0.7, size=n), 0.001, 0.30)
    drift = rng.lognormal(mean=0.0, sigma=0.55, size=n)
    pd_current = np.clip(pd_orig * drift, 0.0005, 0.60)

    dpd = rng.choice([0, 15, 35, 65, 95], size=n, p=[0.86, 0.06, 0.04, 0.02, 0.02])
    ltv = np.clip(rng.normal(0.75, 0.25, size=n), 0.10, 1.80)
    lgd = np.clip(0.08 + 0.30 * ltv + rng.normal(0, 0.08, size=n), 0.02, 0.95)
    ead = np.round(np.exp(rng.normal(np.log(12000), 0.8, size=n)), 2)
    eir = rng.uniform(0.08, 0.30, size=n)
    remaining_years = rng.integers(1, 8, size=n)

    df = pd.DataFrame(
        {
            "pd_origination": pd_orig,
            "pd_12m": pd_current,
            "days_past_due": dpd,
            "lgd": lgd,
            "ead": ead,
            "eir": eir,
            "remaining_years": remaining_years,
        }
    )
    df["stage"] = assign_stage(df["pd_12m"], df["pd_origination"], df["days_past_due"])
    return df


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    portfolio = generate_portfolio()
    ecl = compute_weighted_ecl(portfolio, scenarios=DEFAULT_SCENARIOS)
    portfolio = portfolio.join(ecl)

    by_stage = summarize_by_stage(portfolio)
    by_scenario = pd.DataFrame(
        {
            "peso": [sc.weight for sc in DEFAULT_SCENARIOS.values()] + [1.0],
            "ecl": [portfolio[f"ecl_{name}"].sum() for name in DEFAULT_SCENARIOS] + [portfolio["ecl_ponderada"].sum()],
        },
        index=list(DEFAULT_SCENARIOS) + ["Ponderada"],
    )
    by_scenario["cobertura_pct"] = by_scenario["ecl"] / portfolio["ead"].sum() * 100.0

    # Resumen en Markdown
    lines = [
        "# Resultados de la demostración ECL (cartera sintética)",
        "",
        f"Cartera sintética de {len(portfolio):,} préstamos, semilla 42. Generado con `python ECL/run_ecl_demo.py`.",
        "",
        "## Provisión por etapa (ECL ponderada por escenarios)",
        "",
        "| Etapa | Operaciones | EAD | ECL | Cobertura (ECL/EAD) |",
        "|---|---:|---:|---:|---:|",
    ]
    for idx, row in by_stage.iterrows():
        lines.append(
            f"| {idx} | {int(row['operaciones']):,} | {row['ead']:,.0f} | {row['ecl']:,.0f} | {row['cobertura_pct']:.2f}% |"
        )
    lines += [
        "",
        "## Provisión por escenario macroeconómico",
        "",
        "| Escenario | Peso | Multiplicador PD | Multiplicador LGD | ECL total | Cobertura |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, sc in DEFAULT_SCENARIOS.items():
        row = by_scenario.loc[name]
        lines.append(
            f"| {name} | {sc.weight:.0%} | {sc.pd_multiplier:.2f} | {sc.lgd_multiplier:.2f} | {row['ecl']:,.0f} | {row['cobertura_pct']:.2f}% |"
        )
    row = by_scenario.loc["Ponderada"]
    lines.append(f"| **Ponderada** | 100% | — | — | **{row['ecl']:,.0f}** | **{row['cobertura_pct']:.2f}%** |")
    (REPORTS / "ecl_resumen.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Gráfico
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    stages = by_stage.drop(index="Total")
    colors = ["#2b8a3e", "#e8a317", "#c92a2a"]
    bars = axes[0].bar(stages.index, stages["ecl"] / 1e3, color=colors[: len(stages)])
    for bar, cov in zip(bars, stages["cobertura_pct"]):
        axes[0].annotate(f"cobertura {cov:.1f}%", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                         ha="center", va="bottom", fontsize=10, xytext=(0, 3), textcoords="offset points")
    axes[0].set_title("ECL ponderada por etapa IFRS 9")
    axes[0].set_ylabel("ECL (miles)")
    axes[0].spines[["top", "right"]].set_visible(False)

    sc_colors = ["#4dabf7", "#868e96", "#fa5252", "#1c3d5a"]
    bars = axes[1].bar(by_scenario.index, by_scenario["ecl"] / 1e3, color=sc_colors)
    for bar, w in zip(bars, by_scenario["peso"]):
        label = "resultado" if w == 1.0 else f"peso {w:.0%}"
        axes[1].annotate(label, (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                         ha="center", va="bottom", fontsize=10, xytext=(0, 3), textcoords="offset points")
    axes[1].set_title("ECL total por escenario y ECL ponderada")
    axes[1].set_ylabel("ECL (miles)")
    axes[1].spines[["top", "right"]].set_visible(False)

    fig.suptitle("Demostración ECL IFRS 9 sobre cartera sintética", fontsize=12)
    fig.tight_layout()
    fig.savefig(REPORTS / "ecl_por_etapa.png", dpi=120)
    plt.close(fig)

    print(by_stage.round(2).to_string())
    print()
    print(by_scenario.round(2).to_string())
    print(f"\nReportes guardados en {REPORTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
