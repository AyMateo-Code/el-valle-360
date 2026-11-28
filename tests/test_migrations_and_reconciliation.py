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

    def test_legacy_count_without_snapshot_cannot_be_reconciled(self):
        _execute_sql(
            self.connection,
            (MIGRATIONS_DIR / '001_initial_schema.sql').read_text(),
        )
        seed_official_data(self.connection)

        cursor = self.connection.execute(
            """INSERT INTO counts
               (ingredient_id, expected_quantity, physical_quantity,
                counted_by, counted_at)
               VALUES (?, ?, ?, ?, ?)""",
            ('INS-01', 2500, 0, 'legacy', '2026-01-01T00:00:00'),
        )
        count_id = cursor.lastrowid
        self.connection.commit()

        initialize(self.connection)
        service = RestaurantService(self.connection)

        before = service.count_detail(count_id)

        self.assertIsNone(before['expected_movement_id'])
        self.assertEqual('pendiente_revision', before['status'])

        movements_before = self.connection.execute(
            'SELECT COUNT(*) FROM inventory_movements'
        ).fetchone()[0]

        authorizations_before = self.connection.execute(
            'SELECT COUNT(*) FROM authorizations'
        ).fetchone()[0]

        with self.assertRaisesRegex(BusinessError, 'nuevo conteo'):
            service.reconcile_count(
                count_id,
                ['jefe'],
                'jefe demo',
                'Intento de conciliacion heredada',
            )

        after = service.count_detail(count_id)

        self.assertEqual('pendiente_revision', after['status'])
        self.assertIsNone(after['expected_movement_id'])

        stock = self.connection.execute(
            "SELECT stock_quantity FROM ingredients WHERE id = 'INS-01'"
        ).fetchone()[0]

        self.assertEqual(2500, stock)

        self.assertEqual(
            movements_before,
            self.connection.execute(
                'SELECT COUNT(*) FROM inventory_movements'
            ).fetchone()[0],
        )

        self.assertEqual(
            authorizations_before,
            self.connection.execute(
                'SELECT COUNT(*) FROM authorizations'
            ).fetchone()[0],
        )

    def test_new_count_with_zero_snapshot_can_be_reconciled(self):
        initialize(self.connection)
        seed_official_data(self.connection)

        service = RestaurantService(self.connection)

        count = service.record_count(
            'INS-01', 2400, 'cajero'
        )

        self.assertEqual(0, count['expected_movement_id'])

        result = service.reconcile_count(
            count['id'],
            ['jefe'],
            'jefe demo',
            'Conteo nuevo con evidencia valida',
        )

        self.assertEqual(-100, result['quantity_delta'])

        resolved = service.count_detail(count['id'])

        self.assertEqual('conciliado', resolved['status'])

        stock = self.connection.execute(
            "SELECT stock_quantity FROM ingredients WHERE id = 'INS-01'"
        ).fetchone()[0]

        self.assertEqual(2400, stock)
