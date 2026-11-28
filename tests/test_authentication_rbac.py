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
