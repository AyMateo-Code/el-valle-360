import os
import tempfile
import unittest

from el_valle.database import connect, initialize
from el_valle.seed import seed_official_data
from el_valle.service import RestaurantService


class OfficialCaseTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix='.db')
        os.close(handle)
        self.connection = connect(self.path)
        initialize(self.connection)
        seed_official_data(self.connection)
        self.service = RestaurantService(self.connection)

    def tearDown(self):
        self.connection.close()
        os.unlink(self.path)

    def test_official_case_matches_inventory_cost_and_routing(self):
        self.service.update_supplier_price('INS-01', 'PROV-01', '0.0560')
        self.assertEqual(str(self.service.product_cost('PROD-01')), '12.52')
        self.assertEqual(str(self.service.product_cost('PROD-02')), '17.00')
        self.assertEqual(str(self.service.product_cost('PROD-03')), '10.43')
        first = self.service.place_order('PED-101', 'mesa', [
            {'product_id': 'PROD-01', 'quantity': 6}, {'product_id': 'PROD-04', 'quantity': 4},
        ], 'official-101', table_number='3')
        second = self.service.place_order('PED-102', 'para_llevar', [
            {'product_id': 'PROD-01', 'quantity': 4}, {'product_id': 'PROD-03', 'quantity': 4}, {'product_id': 'PROD-05', 'quantity': 2},
        ], 'official-102')
        third = self.service.place_order('PED-103', 'mesa', [
            {'product_id': 'PROD-03', 'quantity': 2}, {'product_id': 'PROD-04', 'quantity': 2}, {'product_id': 'PROD-05', 'quantity': 2},
        ], 'official-103', table_number='1')
        self.assertEqual(first['total'], '208.00')
        self.assertEqual(second['total'], '216.00')
        self.assertEqual(third['total'], '80.00')
        stocks = {row['id']: row['stock_quantity'] for row in self.service.inventory()}
        self.assertEqual(stocks['INS-01'], 440)
        self.assertEqual(stocks['INS-11'], 500)
        self.assertEqual(stocks['INS-12'], 44)
        self.assertEqual(stocks['INS-13'], 92)
        tickets = self.connection.execute('SELECT station, COUNT(*) AS amount FROM tickets GROUP BY station').fetchall()
        self.assertEqual({row['station']: row['amount'] for row in tickets}, {'Barra': 3, 'Cocina': 3})

    def test_repeating_idempotency_key_does_not_consume_stock_again(self):
        payload = [{'product_id': 'PROD-04', 'quantity': 1}]
        self.service.place_order('PED-X', 'mesa', payload, 'same-key')
        self.service.place_order('PED-X', 'mesa', payload, 'same-key')
        orange = self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id = 'INS-11'").fetchone()[0]
        self.assertEqual(orange, 3000)

    def test_physical_count_keeps_variance_for_review(self):
        self.service.update_supplier_price('INS-01', 'PROV-01', '0.0560')
        count = self.service.record_count('INS-01', 2000, 'jefe-cocina')
        self.assertEqual(count['difference_quantity'], -500)
        self.assertEqual(count['difference_value'], '-28.00')
        self.assertEqual(len(self.service.variance_candidates()), 1)

    def test_waste_and_capacity_are_traceable(self):
        capacity = self.service.capacity('PROD-04')
        self.assertEqual(capacity['maximum_individual_portions'], 7)
        self.assertEqual(capacity['limiting_ingredient'], 'Naranja fresca')
        self.service.record_waste('INS-04', 3, 'Rotura accidental', 'cocina')
        stock = self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id = 'INS-04'").fetchone()[0]
        self.assertEqual(stock, 57)
        movements = self.service.ingredient_movements('INS-04')
        self.assertEqual(movements[0]['movement_type'], 'merma')

    def test_sensitive_actions_follow_owner_manager_cashier_priority(self):
        first = self.service.authorize_sensitive_action(
            'ajuste_inventario', 'count-1', ['cajero', 'jefe'], 'Carla', 'Se verificó el conteo dos veces.'
        )
        self.assertEqual(first['authorized_role'], 'jefe')
        second = self.service.authorize_sensitive_action(
            'cierre_con_pendientes', 'shift-1', ['cajero'], 'Luis', 'El dueño y jefe están ausentes.'
        )
        self.assertEqual(second['authorized_role'], 'cajero')

    def test_purchase_replenishes_stock_and_leaves_audit_trail(self):
        purchase = self.service.record_purchase('INS-01', 1000, '0.0600', 'PROV-02', 'FAC-884', 'Ana')
        self.assertEqual(purchase['quantity'], 1000)
        meat = self.connection.execute("SELECT stock_quantity, unit_cost FROM ingredients WHERE id = 'INS-01'").fetchone()
        self.assertEqual((meat['stock_quantity'], meat['unit_cost']), (3500, '0.0600'))
        movement = self.service.ingredient_movements('INS-01')[-1]
        self.assertEqual((movement['movement_type'], movement['reason']), ('compra', 'FAC-884'))

    def test_count_adjustment_requires_priority_authorization(self):
        count = self.service.record_count('INS-01', 2400, 'cocina')
        result = self.service.reconcile_count(
            count['id'], ['cajero', 'jefe'], 'Marta', 'Se pesó nuevamente la carne con el jefe presente.'
        )
        self.assertEqual((result['quantity_delta'], result['authorized_role']), (-100, 'jefe'))
        stock = self.connection.execute("SELECT stock_quantity FROM ingredients WHERE id = 'INS-01'").fetchone()[0]
        status = self.connection.execute('SELECT status FROM counts WHERE id = ?', (count['id'],)).fetchone()[0]
        self.assertEqual((stock, status), (2400, 'conciliado'))
