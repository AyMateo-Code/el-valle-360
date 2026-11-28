import os
import tempfile
import unittest

from el_valle.database import connect, initialize
from el_valle.reporting import report_details, reporting_snapshot
from el_valle.seed import seed_demo_tables, seed_official_data
from el_valle.service import RestaurantService


class ReportingTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db'); os.close(handle)
        self.connection = connect(self.path); initialize(self.connection)
        seed_official_data(self.connection); seed_demo_tables(self.connection)
        self.service = RestaurantService(self.connection)

    def tearDown(self):
        self.connection.close(); os.unlink(self.path)

    def test_snapshot_separates_sales_from_collections_and_uses_cost_snapshot(self):
        table = self.connection.execute("SELECT id FROM restaurant_tables WHERE label='1'").fetchone()[0]
        account = self.service.open_account('mesa', 'mesero', table)
        self.service.place_order('REP-1', 'mesa', [{'product_id': 'PROD-01', 'quantity': 1}], 'report-order', table_number='1', account_id=account['id'])
        self.service.request_payment(account['id'], 'mesero')
        shift = self.service.open_cash_shift('caja', '5')
        self.service.record_payment(account['id'], shift['id'], 'efectivo', '30', 'report-payment', 'caja')
        snapshot = reporting_snapshot(self.connection)
        self.assertEqual('28.00', snapshot['sales'])
        self.assertEqual('28.00', snapshot['collected'])
        self.assertEqual('11.40', snapshot['ingredient_cost'])
        self.assertEqual('16.60', snapshot['gross_margin'])
        self.assertEqual(0, snapshot['tables']['occupied'])

    def test_details_are_read_only_and_date_validation_is_safe(self):
        before = self.connection.total_changes
        details = report_details(self.connection)
        self.assertIn('products', details)
        self.assertEqual(before, self.connection.total_changes)
        with self.assertRaisesRegex(ValueError, 'AAAA-MM-DD'):
            reporting_snapshot(self.connection, 'invalid')
