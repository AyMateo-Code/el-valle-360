import unittest

from el_valle.intelligence_ml import (
    isolation_forest_anomalies,
    synthetic_intelligence_demo,
    synthetic_scenario,
    temporal_demand_forecast,
)


class IntelligenceMlTest(unittest.TestCase):
    def test_synthetic_scenario_is_reproducible_and_isolated(self):
        first = synthetic_scenario(days=90, seed=360)
        second = synthetic_scenario(days=90, seed=360)
        self.assertTrue(first['synthetic'])
        self.assertEqual(first, second)
        self.assertEqual(450, len(first['sales']))
        self.assertTrue(all(row['synthetic'] for row in first['sales']))

    def test_limited_history_reports_its_forecast_limit(self):
        result = temporal_demand_forecast([
            {'date': '2026-01-01', 'quantity': 4},
            {'date': '2026-01-02', 'quantity': 6},
        ], horizon_days=1)
        self.assertFalse(result['sufficient_history'])
        self.assertEqual('promedio móvil de 7 días', result['method'])
        self.assertIn('requieren', result['reason'])

    def test_demo_executes_local_forecast_and_anomaly_analysis(self):
        result = synthetic_intelligence_demo(days=90, seed=360)
        self.assertEqual(7, len(result['demand_forecast']['predictions']))
        self.assertTrue(result['inventory_anomalies']['sufficient_history'])
        self.assertEqual('Isolation Forest local', result['inventory_anomalies']['method'])
        self.assertGreaterEqual(len(result['inventory_anomalies']['anomalies']), 1)

    def test_anomaly_detector_explains_insufficient_data(self):
        result = isolation_forest_anomalies([{'quantity': 1}], min_samples=24)
        self.assertFalse(result['sufficient_history'])
        self.assertEqual('reglas explicables', result['method'])
