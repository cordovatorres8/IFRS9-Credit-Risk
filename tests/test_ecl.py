import unittest

import numpy as np
import pandas as pd

from ECL.src.ecl import (
    Scenario,
    assign_stage,
    compute_ecl,
    compute_weighted_ecl,
    pd_term_structure,
    summarize_by_stage,
)


class TestStaging(unittest.TestCase):
    def test_stage_rules(self):
        stage = assign_stage(
            pd_12m_current=[0.010, 0.050, 0.012, 0.010, 0.020],
            pd_12m_origination=[0.010, 0.010, 0.010, 0.010, 0.010],
            days_past_due=[0, 0, 35, 95, 0],
            is_default=[False, False, False, False, True],
        )
        # sin cambio -> E1; PD x5 -> E2; 35 días -> E2 (backstop); 95 días -> E3; default -> E3
        np.testing.assert_array_equal(stage, [1, 2, 2, 3, 3])

    def test_relative_increase_needs_absolute_increase(self):
        # La PD se duplica pero solo sube 0.1 puntos: no es SICR con el umbral absoluto de 0.5 puntos.
        stage = assign_stage([0.002], [0.001], [0])
        self.assertEqual(stage[0], 1)


class TestTermStructure(unittest.TestCase):
    def test_first_year_equals_12m_pd(self):
        ts = pd_term_structure(0.05, 5)
        self.assertAlmostEqual(ts.loc[0, "marginal_pd"], 0.05)
        self.assertAlmostEqual(ts["marginal_pd"].sum(), ts["cumulative_pd"].iloc[-1])
        self.assertTrue((np.diff(ts["cumulative_pd"]) > 0).all())


class TestEcl(unittest.TestCase):
    def setUp(self):
        self.portfolio = pd.DataFrame(
            {
                "pd_12m": [0.02, 0.02, 0.02],
                "lgd": [0.40, 0.40, 0.40],
                "ead": [1000.0, 1000.0, 1000.0],
                "eir": [0.10, 0.10, 0.10],
                "remaining_years": [5, 5, 5],
                "stage": [1, 2, 3],
            }
        )

    def test_stage_horizons(self):
        ecl = compute_ecl(self.portfolio, amortizing=False)
        expected_stage1 = 0.02 * 0.40 * 1000 / 1.10
        self.assertAlmostEqual(ecl.iloc[0], expected_stage1)
        self.assertGreater(ecl.iloc[1], ecl.iloc[0])  # lifetime > 12 meses
        self.assertAlmostEqual(ecl.iloc[2], 400.0)  # deterioro: LGD x EAD

    def test_weighted_ecl_between_scenarios(self):
        scenarios = {
            "Bueno": Scenario(weight=0.5, pd_multiplier=0.5),
            "Malo": Scenario(weight=0.5, pd_multiplier=2.0),
        }
        out = compute_weighted_ecl(self.portfolio, scenarios=scenarios)
        total = out.sum()
        self.assertLess(total["ecl_Bueno"], total["ecl_ponderada"])
        self.assertLess(total["ecl_ponderada"], total["ecl_Malo"])

    def test_weights_must_sum_to_one(self):
        with self.assertRaises(ValueError):
            compute_weighted_ecl(self.portfolio, scenarios={"A": Scenario(weight=0.7)})

    def test_summary_coverage(self):
        df = self.portfolio.assign(ecl_ponderada=compute_ecl(self.portfolio))
        summary = summarize_by_stage(df)
        self.assertAlmostEqual(summary.loc["Etapa 3", "cobertura_pct"], 40.0)
        self.assertEqual(summary.loc["Total", "operaciones"], 3)


if __name__ == "__main__":
    unittest.main()
