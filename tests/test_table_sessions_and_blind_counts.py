import os
import tempfile
import unittest

from el_valle.database import connect, initialize
from el_valle.seed import seed_demo_tables, seed_official_data
from el_valle.service import BusinessError, RestaurantService


class TableSessionsAndBlindCountsTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db'); os.close(handle)
        self.connection = connect(self.path); initialize(self.connection)
        seed_official_data(self.connection); seed_demo_tables(self.connection)
        self.service = RestaurantService(self.connection)
        self.table_id = self.connection.execute("SELECT id FROM restaurant_tables WHERE label='3'").fetchone()[0]

    def tearDown(self):
        self.connection.close(); os.unlink(self.path)

    def test_paid_table_stays_occupied_until_cleaned_and_released(self):
        self.service.occupy_table(self.table_id, 'mesero')
        account = self.service.open_account('mesa', 'mesero', self.table_id)
        self.service.place_order('PED-0101', 'mesa', [{'product_id': 'PROD-04', 'quantity': 1}], 'session-order', table_number='03', account_id=account['id'])
        self.service.request_payment(account['id'], 'mesero')
        shift = self.service.open_cash_shift('caja', '0')
        self.service.record_payment(account['id'], shift['id'], 'efectivo', '10', 'session-payment', 'caja')
        table = next(row for row in self.service.tables() if row['id'] == self.table_id)
        self.assertEqual('pagada_presentes', table['physical_status'])
        with self.assertRaisesRegex(BusinessError, 'pendiente de limpieza'):
            self.service.release_table(self.table_id, 'mesero')
        self.connection.execute("UPDATE tickets SET status='entregado'"); self.connection.commit()
        self.service.mark_table_cleaning(self.table_id, 'mesero')
        self.service.release_table(self.table_id, 'mesero')
        self.assertEqual('libre', next(row for row in self.service.tables() if row['id'] == self.table_id)['physical_status'])

    def test_blind_worker_payload_never_contains_theoretical_stock_or_cost(self):
        session = self.service.create_blind_count_session(['INS-01'], 'cocina', 'admin', station='Cocina')
        work = self.service.blind_count_work(session['id'], 'cocina')
        serialized = repr(work)
        self.assertNotIn('expected_quantity', serialized)
        self.assertNotIn('unit_cost', serialized)
        self.service.submit_blind_count_item(session['id'], 'INS-01', 2400, 'Peso verificado', 'cocina')
        with self.assertRaisesRegex(BusinessError, 'no puede modificarse'):
            self.service.submit_blind_count_item(session['id'], 'INS-01', 2300, '', 'cocina')
        self.service.finalize_blind_count_session(session['id'], 'cocina')
        result = self.service.blind_count_results(session['id'])
        self.assertEqual(-100, result['items'][0]['difference_quantity'])

    def test_second_blind_count_requires_an_independent_counter(self):
        first = self.service.create_blind_count_session(['INS-01'], 'cocina', 'admin')
        self.service.submit_blind_count_item(first['id'], 'INS-01', 2400, '', 'cocina')
        self.service.finalize_blind_count_session(first['id'], 'cocina')
        with self.assertRaisesRegex(BusinessError, 'responsable diferente'):
            self.service.create_blind_count_session(['INS-01'], 'cocina', 'admin', parent_session_id=first['id'])
        second = self.service.create_blind_count_session(['INS-01'], 'barra', 'admin', parent_session_id=first['id'])
        self.assertEqual(first['id'], self.connection.execute('SELECT parent_session_id FROM blind_count_sessions WHERE id=?', (second['id'],)).fetchone()[0])
