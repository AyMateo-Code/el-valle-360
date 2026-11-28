import os
import tempfile
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from el_valle.catalog import CatalogService
from el_valle.database import connect, initialize
from el_valle.seed import seed_official_data
from el_valle.service import BusinessError


class CatalogServiceTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db'); os.close(handle)
        self.connection = connect(self.path); initialize(self.connection); seed_official_data(self.connection)
        self.catalog = CatalogService(self.connection)

    def tearDown(self): self.connection.close(); os.unlink(self.path)

    def test_active_product_requires_recipe_and_versions_recipe(self):
        with self.assertRaisesRegex(BusinessError, 'receta'):
            self.catalog.create_product({'name': 'Sin receta', 'station': 'Cocina', 'category': 'plato', 'sale_price': '20', 'active': True}, 'admin')
        product = self.catalog.create_product({'name': 'Producto prueba', 'station': 'Cocina', 'category': 'plato', 'sale_price': '20', 'active': True, 'recipe': [{'ingredient_id': 'INS-04', 'quantity': 1}]}, 'admin')
        self.assertTrue(product['recipe_valid'])
        self.catalog.replace_recipe(product['id'], [{'ingredient_id': 'INS-04', 'quantity': 2}], 'admin', 'Prueba')
        self.assertEqual(2, self.connection.execute('SELECT COUNT(*) FROM recipe_versions WHERE product_id=?', (product['id'],)).fetchone()[0])

    def test_modifiers_change_effective_recipe_and_keep_lines_distinct(self):
        group = self.catalog.create_modifier_group({'name': 'Extras prueba', 'selection_mode': 'multiple'})
        extra = self.catalog.create_modifier_option(group['id'], {'name': 'Huevo extra', 'option_type': 'addition', 'price_adjustment': '1.50', 'ingredient_adjustments': [{'ingredient_id': 'INS-04', 'quantity_delta': 1}]})
        self.catalog.update_product('PROD-01', {'modifier_group_ids': [group['id']]}, 'admin')
        base = self.catalog.effective_line('PROD-01', 1)
        modified = self.catalog.effective_line('PROD-01', 1, [extra['id']], 'bien cocido')
        self.assertEqual('28.00', base['total'])
        self.assertEqual('29.50', modified['total'])
        self.assertEqual(base['requirements']['INS-04'] + 1, modified['requirements']['INS-04'])
        self.assertNotEqual(base['modifier_ids'], modified['modifier_ids'])

    def test_promotion_respects_la_paz_window_and_expands_components(self):
        promo = self.catalog.create_promotion({'name': 'Prueba', 'sale_price': '30', 'starts_at': '2026-11-01T00:00:00-04:00', 'ends_at': '2026-11-30T23:59:59-04:00', 'status': 'published', 'items': [{'product_id': 'PROD-01', 'quantity': 1}, {'product_id': 'PROD-04', 'quantity': 1}]}, 'admin')
        before = datetime(2026, 10, 31, 23, tzinfo=ZoneInfo('America/La_Paz'))
        active = datetime(2026, 11, 10, 12, tzinfo=ZoneInfo('America/La_Paz'))
        self.assertEqual([], self.catalog.available_promotions('mesa', before))
        expanded = self.catalog.expand_promotion(promo['id'], 'mesa', moment=active)
        self.assertEqual(2, len(expanded['components']))
        self.assertEqual('30.00', expanded['sale_price'])
        self.assertEqual('30.00', str(sum((__import__('decimal').Decimal(line['allocated_total']) for line in expanded['components']), __import__('decimal').Decimal('0'))))
