import os
import tempfile
import unittest

from el_valle.context_intelligence import (
    configure_restaurant, contextual_demand, contextual_purchase_recommendations,
    create_event, create_source, list_events, synthetic_contextual_demo,
)
from el_valle.database import connect, initialize
from el_valle.seed import seed_official_data


class ContextIntelligenceTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db'); os.close(handle)
        self.connection = connect(self.path); initialize(self.connection); seed_official_data(self.connection)

    def tearDown(self):
        self.connection.close(); os.unlink(self.path)

    def test_manual_events_are_traceable_and_context_never_adjusts_baseline(self):
        config = configure_restaurant(self.connection, {'city': 'Cochabamba', 'country': 'Bolivia', 'timezone': 'America/La_Paz'}, 'admin')
        self.assertEqual('America/La_Paz', config['timezone'])
        source = create_source(self.connection, 'Registro manual', 'manual')
        event = create_event(self.connection, {'title': 'Riesgo documentado', 'event_type': 'riesgo_abastecimiento', 'starts_at': '2030-01-02', 'ends_at': '2030-01-03', 'source_id': source['id'], 'ingredient_ids': ['INS-03'], 'uncertainty': 'alta'}, 'admin')
        self.assertEqual('INS-03', event['ingredients'][0]['id'])
        demand = contextual_demand(self.connection, 7, '2030-01-01')
        self.assertEqual(1, len(demand['context_events']))
        self.assertFalse(demand['writes_data'])
        recommendations = contextual_purchase_recommendations(self.connection, 7, '2030-01-01')
        self.assertFalse(recommendations['writes_data'])
        self.assertEqual(event['id'], list_events(self.connection, '2030-01-01', '2030-01-07', risks_only=True)[0]['id'])

    def test_invalid_dates_and_synthetic_data_are_explicit(self):
        with self.assertRaisesRegex(ValueError, 'AAAA-MM-DD'):
            contextual_demand(self.connection, 7, 'not-a-date')
        demo = synthetic_contextual_demo()
        self.assertTrue(demo['synthetic'])
        self.assertIn('SINTÉTICOS', demo['label'])
        self.assertTrue(all(event['synthetic'] for event in demo['events']))
