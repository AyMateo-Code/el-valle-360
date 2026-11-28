import os
import tempfile
import unittest

from el_valle.database import connect, initialize
from el_valle.seed import seed_demo_tables, seed_official_data
from el_valle.service import BusinessError, RestaurantService


class CashierServiceTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db')
        os.close(handle)
        self.connection = connect(self.path)
        initialize(self.connection)
        seed_official_data(self.connection)
        seed_demo_tables(self.connection)
        self.service = RestaurantService(self.connection)

    def tearDown(self):
        self.connection.close()
        os.unlink(self.path)

    def _account_pending_payment(self):
        table_id = self.connection.execute("SELECT id FROM restaurant_tables WHERE label = '1'").fetchone()[0]
        account = self.service.open_account('mesa', 'mesero', table_id)
        self.service.place_order('CAJA-1', 'mesa', [{'product_id': 'PROD-04', 'quantity': 2}], 'cashier-order', table_number='1', account_id=account['id'])
        self.service.request_payment(account['id'], 'mesero')
        return account

    def test_payment_is_idempotent_and_keeps_table_physically_occupied(self):
        account = self._account_pending_payment()
        shift = self.service.open_cash_shift('caja', '10')
        payment = self.service.record_payment(account['id'], shift['id'], 'efectivo', '30', 'payment-key', 'caja')
        replay = self.service.record_payment(account['id'], shift['id'], 'efectivo', '30', 'payment-key', 'caja')
        self.assertEqual('20.00', payment['amount'])
        self.assertEqual('10.00', payment['change_amount'])
        self.assertEqual(payment['id'], replay['id'])
        self.assertEqual(1, self.connection.execute('SELECT COUNT(*) FROM payments').fetchone()[0])
        self.assertEqual('pagada', self.connection.execute('SELECT status FROM accounts WHERE id = ?', (account['id'],)).fetchone()[0])
        table = next(table for table in self.service.tables() if table['id'] == account['table_id'])
        self.assertIsNone(table['account_id'])
        self.assertEqual('pagada_presentes', table['physical_status'])

    def test_unknown_or_paid_account_cannot_create_payment(self):
        shift = self.service.open_cash_shift('caja', '0')
        with self.assertRaisesRegex(BusinessError, 'Cuenta o turno no disponible'):
            self.service.record_payment('missing', shift['id'], 'qr', '0', 'missing-account', 'caja')

    def test_closure_keeps_cash_separate_from_qr(self):
        account = self._account_pending_payment()
        shift = self.service.open_cash_shift('caja', '10')
        self.service.record_payment(account['id'], shift['id'], 'qr', '20', 'qr-payment', 'caja')
        closure = self.service.close_cash_shift(shift['id'], 'caja', '10', 'sin diferencia')
        self.assertEqual('10.00', closure['expected_cash'])
        self.assertEqual('0.00', closure['difference'])
