"""Checks for DCF and the separation of operating shocks from debt repayment."""
import unittest

from finance_analysis import discounted_cash_flow, project_scenario


class FinanceScenarioTests(unittest.TestCase):
    def test_constant_cash_flow_dcf_matches_perpetuity(self):
        value, terminal = discounted_cash_flow(100, 0, 0.2, 0.1, 0)
        self.assertAlmostEqual(value, 200)
        self.assertGreater(terminal, 0)
        self.assertLess(terminal, value)
        with self.assertRaises(ValueError):
            discounted_cash_flow(100, 0, 0.2, 0.1, 0.1)

    def test_combined_stress_changes_operations_and_debt_only_changes_coverage(self):
        rates = (0.1, 0.2, 0.1, 0)
        pipeline = {'launch_year': 2027, 'mature_sales': 9, 'probability': 0.5}
        shock = {'exclusivity_year': 2027, 'exposed_revenue': 20, 'exclusivity_loss_pct': 50,
                 'launch_delay': 1, 'price_pressure_pct': 10}
        debt_schedule = {2027: 2}
        base = project_scenario('MRK', 2025, 100, 3, 'base', rates, pipeline, debt_schedule=debt_schedule)
        stress = project_scenario('MRK', 2025, 100, 3, 'stress', rates, pipeline, shock, debt_schedule)
        financed = project_scenario('MRK', 2025, 100, 3, 'stress', rates, pipeline,
                                    dict(shock, debt_due=5), debt_schedule)
        self.assertAlmostEqual(base[1]['pipeline_revenue'], 1.5)
        self.assertEqual(stress[1]['pipeline_revenue'], 0)
        self.assertAlmostEqual(stress[2]['pipeline_revenue'], 1.5)
        self.assertAlmostEqual(stress[1]['product_loss'], 10)
        self.assertAlmostEqual(stress[1]['price_loss'], 11.1)
        self.assertAlmostEqual(stress[1]['fcff'], 19.98)
        self.assertEqual(financed[1]['debt_due'], 7)
        self.assertAlmostEqual(financed[1]['debt_coverage'], 19.98 / 7)
        self.assertLess(stress[0]['enterprise_value'], base[0]['enterprise_value'])
        self.assertEqual(financed[0]['enterprise_value'], stress[0]['enterprise_value'])
