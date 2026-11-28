import tempfile
import unittest
from pathlib import Path

from el_valle.database import MIGRATIONS_DIR, _execute_sql, connect, initialize, migration_status
from el_valle.seed import seed_official_data
from el_valle.service import BusinessError, RestaurantService


class MigrationAndReconciliationTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'test.db'
        self.connection = connect(self.path)

    def tearDown(self):
        self.connection.close()
        self.directory.cleanup()

    def test_new_database_applies_migrations_and_demo_seed_is_repeatable(self):
        initialize(self.connection)
        seed_official_data(self.connection)
        seed_official_data(self.connection)
        self.assertEqual(['001', '002'], [row['version'] for row in migration_status(self.connection)])
        self.assertEqual(13, self.connection.execute('SELECT COUNT(*) FROM ingredients').fetchone()[0])
        self.assertEqual(5, self.connection.execute('SELECT COUNT(*) FROM products').fetchone()[0])

    def test_schema_initialization_never_seeds_business_data(self):
        initialize(self.connection)
        self.assertEqual(0, self.connection.execute('SELECT COUNT(*) FROM ingredients').fetchone()[0])
        self.assertEqual(0, self.connection.execute('SELECT COUNT(*) FROM products').fetchone()[0])

    def test_failed_migration_rolls_back_the_migration_transaction(self):
        with tempfile.TemporaryDirectory() as temporary:
            migrations = Path(temporary)
            (migrations / '001_initial_schema.sql').write_text((MIGRATIONS_DIR / '001_initial_schema.sql').read_text())
            (migrations / '002_invalid.sql').write_text('ALTER TABLE absent_table ADD COLUMN blocked INTEGER;')
            with self.assertRaises(Exception):
                initialize(self.connection, migrations)
        tables = {
            row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        self.assertNotIn('ingredients', tables)
        self.assertNotIn('schema_migrations', tables)

    def test_compatible_legacy_schema_is_verified_before_adoption(self):
        _execute_sql(self.connection, (MIGRATIONS_DIR / '001_initial_schema.sql').read_text())
        initialize(self.connection)
        applied = migration_status(self.connection)
        self.assertEqual('verified_legacy', applied[0]['adoption'])
        self.assertEqual('002', applied[1]['version'])

    def test_count_metrics_and_zero_theoretical_quantity_are_safe(self):
        initialize(self.connection)
        seed_official_data(self.connection)
        service = RestaurantService(self.connection)
        count = service.record_count('INS-01', 2400, 'cajero')
        self.assertEqual('faltante', count['difference_type'])
        self.assertEqual(-100, count['difference_quantity'])
        self.connection.execute("UPDATE ingredients SET stock_quantity = 0 WHERE id = 'INS-02'")
        zero = service.record_count('INS-02', 3, 'cajero')
        self.assertEqual('excedente', zero['difference_type'])
        self.assertIsNone(zero['difference_percent'])

    def test_later_movement_and_double_reconciliation_are_prevented(self):
        initialize(self.connection)
        seed_official_data(self.connection)
        service = RestaurantService(self.connection)
        count = service.record_count('INS-01', 2400, 'cajero')
        service.record_purchase('INS-01', 1, '0.0500', 'PROV-01', 'TEST-001')
        with self.assertRaisesRegex(BusinessError, 'movimientos posteriores'):
            service.reconcile_count(count['id'], ['jefe'], 'jefe demo', 'Verificación')
        fresh = service.record_count('INS-02', 4900, 'cajero')
        service.reconcile_count(fresh['id'], ['jefe'], 'jefe demo', 'Conteo verificado')
        with self.assertRaisesRegex(BusinessError, 'ya fue conciliado'):
            service.reconcile_count(fresh['id'], ['jefe'], 'jefe demo', 'Segundo intento')
