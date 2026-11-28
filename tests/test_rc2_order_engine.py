import os
import tempfile
import unittest

from el_valle.catalog import CatalogService
from el_valle.database import connect, initialize
from el_valle.seed import seed_official_data
from el_valle.service import BusinessError, RestaurantService


class Rc2OrderEngineTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db'); os.close(handle)
        self.connection = connect(self.path); initialize(self.connection); seed_official_data(self.connection)
        self.catalog, self.service = CatalogService(self.connection), RestaurantService(self.connection)
        group = self.catalog.create_modifier_group({'name': 'Extras de prueba', 'selection_mode': 'multiple'})
        self.extra = self.catalog.create_modifier_option(group['id'], {
            'name': 'Huevo extra', 'option_type': 'addition', 'price_adjustment': '1.50',
            'ingredient_adjustments': [{'ingredient_id': 'INS-04', 'quantity_delta': 1}],
        })
        self.catalog.update_product('PROD-01', {'modifier_group_ids': [group['id']]}, 'admin')
        self.promotion = self.catalog.create_promotion({
            'name': 'Bebida demo', 'sale_price': '10', 'starts_at': '2020-01-01T00:00:00-04:00',
            'ends_at': '2030-12-31T23:59:59-04:00', 'status': 'published',
            'items': [{'product_id': 'PROD-04', 'quantity': 1}],
        }, 'admin')

    def tearDown(self):
        self.connection.close(); os.unlink(self.path)

    def test_atomic_order_preserves_individual_customization_and_promotion_snapshots(self):
        before_egg = self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id='INS-04'").fetchone()[0]
        result = self.service.place_order('RC2-001', 'mesa', [
            {'product_id': 'PROD-01', 'quantity': 1, 'modifier_option_ids': [self.extra['id']], 'note': 'bien cocido'},
        ], 'rc2-order-1', table_number='03', promotions=[{'promotion_id': self.promotion['id']}])
        self.assertEqual('39.50', result['total'])
        lines = self.connection.execute('SELECT * FROM order_items ORDER BY id').fetchall()
        self.assertEqual(2, len(lines))
        self.assertEqual('bien cocido', lines[0]['line_note'])
        self.assertIn(self.extra['id'], lines[0]['modifiers_snapshot'])
        self.assertEqual(self.promotion['id'], lines[1]['promotion_id'])
        self.assertEqual(1, self.connection.execute('SELECT COUNT(*) FROM order_promotions').fetchone()[0])
        self.assertEqual(before_egg - 2, self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id='INS-04'").fetchone()[0])
        self.assertEqual({'Cocina', 'Barra'}, {row['station'] for row in self.connection.execute('SELECT station FROM tickets')})
        kitchen = self.service.kitchen_tickets('Cocina')
        self.assertEqual('bien cocido', kitchen[0]['line_note'])

    def test_idempotency_rejects_different_payload_and_delivery_never_consumes_again(self):
        payload = [{'product_id': 'PROD-04', 'quantity': 1}]
        result = self.service.place_order('RC2-002', 'mesa', payload, 'rc2-order-2')
        stock = self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id='INS-11'").fetchone()[0]
        self.service.place_order('RC2-002', 'mesa', payload, 'rc2-order-2')
        self.assertEqual(stock, self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id='INS-11'").fetchone()[0])
        with self.assertRaisesRegex(BusinessError, 'idempotencia'):
            self.service.place_order('RC2-002', 'mesa', [{'product_id': 'PROD-04', 'quantity': 2}], 'rc2-order-2')
        for ticket in self.connection.execute('SELECT id FROM tickets WHERE order_id=?', (result['id'],)):
            self.service.update_ticket_status(ticket['id'], 'listo', 'barra')
        self.service.mark_order_delivered(result['id'], 'mesero')
        self.assertEqual(stock, self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id='INS-11'").fetchone()[0])
