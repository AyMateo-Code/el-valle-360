import os
import tempfile
import unittest
from pathlib import Path

from app import create_app
from el_valle.auth import provision_demo_users
from el_valle.database import connect


class AuthenticationRbacTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.database = Path(self.directory.name) / 'auth.db'
        os.environ['EL_VALLE_SESSION_SECRET'] = 'test-only-secret-not-for-deployment'
        self.app = create_app({'TESTING': True, 'DATABASE': self.database, 'EL_VALLE_MODE': 'demo', 'SESSION_COOKIE_SECURE': False})
        connection = connect(self.database); self.passwords = provision_demo_users(connection); connection.commit(); connection.close()

    def tearDown(self): self.directory.cleanup()

    def login(self, username):
        client = self.app.test_client()
        response = client.post('/login', data={'username': username, 'password': self.passwords.get(username, '')})
        self.assertEqual(302, response.status_code)
        return client

    def test_login_roles_and_sensitive_filtering(self):
        waiter = self.login('mesero_demo')
        self.assertEqual(200, waiter.get('/api/menu').status_code)
        self.assertNotIn('current_cost', waiter.get('/api/menu').get_json()[0])
        self.assertEqual(403, waiter.get('/api/inventory').status_code)
        kitchen = self.login('cocina_demo')
        self.assertEqual(403, kitchen.get('/api/tickets?station=Barra').status_code)
        self.assertEqual(200, kitchen.get('/api/tickets?station=Cocina').status_code)

    def test_csrf_logout_and_inactive_user(self):
        client = self.login('admin_demo')
        token = client.get('/api/session').get_json()['csrf_token']
        self.assertEqual(403, client.post('/api/purchases', json={}).status_code)
        self.assertEqual(302, client.post('/logout', data={'csrf_token': token}).status_code)
        self.assertEqual(401, client.get('/api/session').status_code)
        connection = connect(self.database); connection.execute("UPDATE users SET active = 0 WHERE username = 'caja_demo'"); connection.commit(); connection.close()
        rejected = self.app.test_client().post('/login', data={'username': 'caja_demo', 'password': self.passwords['caja_demo']})
        self.assertEqual(401, rejected.status_code)

    def test_admin_intelligence_endpoints_are_read_only_and_role_limited(self):
        admin = self.app.test_client()
        self.assertEqual(302, admin.post('/login', data={'username': 'admin', 'password': '123'}).status_code)
        self.assertEqual(200, admin.get('/api/intelligence/alerts').status_code)
        demand = admin.get('/api/intelligence/demand?horizon=7')
        self.assertEqual(200, demand.status_code)
        self.assertFalse(demand.get_json()['writes_data'])
        self.assertEqual(200, admin.get('/api/intelligence/purchases?horizon=30').status_code)
        simulation = admin.get('/api/intelligence/profitability?product_id=PROD-01&ingredient_id=INS-01&simulated_unit_cost=0.06&target_margin=60')
        self.assertEqual(200, simulation.status_code)
        self.assertFalse(simulation.get_json()['writes_data'])
        demo = admin.get('/api/intelligence/synthetic-demo?days=90').get_json()
        self.assertTrue(demo['scenario']['synthetic'])
        self.assertEqual(7, len(demo['demand_forecast']['predictions']))
        self.assertEqual(403, self.login('mesero_demo').get('/api/intelligence/alerts').status_code)

    def test_admin_reports_are_filtered_and_exportable(self):
        admin = self.app.test_client()
        self.assertEqual(302, admin.post('/login', data={'username': 'admin', 'password': '123'}).status_code)
        summary = admin.get('/api/reports/summary?start_date=2026-01-01&end_date=2026-12-31')
        self.assertEqual(200, summary.status_code)
        self.assertIn('gross_margin_note', summary.get_json())
        self.assertEqual(200, admin.get('/api/reports/details').status_code)
        csv_export = admin.get('/api/reports/export.csv')
        self.assertEqual(200, csv_export.status_code)
        self.assertIn('text/csv', csv_export.content_type)
        self.assertIn('El Valle 360', csv_export.get_data(as_text=True))
        self.assertEqual(400, admin.get('/api/reports/summary?start_date=not-a-date').status_code)
        self.assertEqual(403, self.login('mesero_demo').get('/api/reports/summary').status_code)

    def test_rc2_catalog_context_and_blind_count_permissions(self):
        admin = self.app.test_client()
        self.assertEqual(302, admin.post('/login', data={'username': 'admin', 'password': '123'}).status_code)
        token = admin.get('/api/session').get_json()['csrf_token']
        created = admin.post('/api/products', json={'name': 'Prueba API', 'station': 'Cocina', 'category': 'plato', 'sale_price': '19', 'active': True, 'recipe': [{'ingredient_id': 'INS-04', 'quantity': 1}]}, headers={'X-CSRF-Token': token})
        self.assertEqual(201, created.status_code)
        self.assertEqual(200, admin.get('/api/products').status_code)
        blind = admin.post('/api/inventory/counts', json={'ingredient_ids': ['INS-01'], 'assigned_to': 'cocina'}, headers={'X-CSRF-Token': token})
        self.assertEqual(201, blind.status_code)
        session_id = blind.get_json()['id']
        kitchen = self.login('cocina_demo')
        work = kitchen.get(f'/api/inventory/counts/{session_id}')
        self.assertEqual(403, work.status_code)  # assignment uses username, not the role label
        self.assertEqual(403, self.login('mesero_demo').get('/api/products').status_code)
