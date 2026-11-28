from decimal import Decimal


INGREDIENTS = [
    ('INS-01', 'Carne de res', 'g', 2500, 1500, '0.0480'),
    ('INS-02', 'Arroz blanco', 'g', 5000, 2000, '0.0080'),
    ('INS-03', 'Papa blanca', 'g', 6000, 2500, '0.0060'),
    ('INS-04', 'Huevo fresco', 'unid', 60, 24, '0.9000'),
    ('INS-05', 'Pan molido', 'g', 2000, 800, '0.0140'),
    ('INS-06', 'Pan marraqueta', 'unid', 30, 12, '1.2000'),
    ('INS-07', 'Tomate fresco', 'g', 2500, 1000, '0.0080'),
    ('INS-08', 'Cebolla roja', 'g', 2000, 800, '0.0070'),
    ('INS-09', 'Locoto fresco', 'g', 600, 200, '0.0150'),
    ('INS-10', 'Aceite vegetal', 'ml', 4000, 1500, '0.0160'),
    ('INS-11', 'Naranja fresca', 'g', 3500, 2000, '0.0072'),
    ('INS-12', 'Soda personal', 'unid', 48, 20, '4.5000'),
    ('INS-13', 'Envase desechable', 'unid', 100, 30, '0.8000'),
]

PRODUCTS = [
    ('PROD-01', 'Silpancho Clásico Cochabambino', 'Cocina', 'plato', '28.00', '11.40'),
    ('PROD-02', 'Silpancho Especial', 'Cocina', 'plato', '35.00', '15.40'),
    ('PROD-03', 'Trancapecho', 'Cocina', 'plato', '22.00', '9.55'),
    ('PROD-04', 'Jugo de Naranja Natural', 'Barra', 'bebida', '10.00', '3.60'),
    ('PROD-05', 'Soda Personal 500 ml', 'Barra', 'bebida', '8.00', '4.50'),
]

RECIPES = {
    'PROD-01': [('INS-01', 140), ('INS-02', 120), ('INS-03', 180), ('INS-04', 1), ('INS-05', 30), ('INS-07', 50), ('INS-08', 30), ('INS-09', 10), ('INS-10', 35)],
    'PROD-02': [('INS-01', 200), ('INS-02', 120), ('INS-03', 180), ('INS-04', 2), ('INS-05', 40), ('INS-07', 50), ('INS-08', 30), ('INS-09', 10), ('INS-10', 40)],
    'PROD-03': [('INS-06', 1), ('INS-01', 110), ('INS-02', 60), ('INS-03', 80), ('INS-04', 1), ('INS-05', 25), ('INS-07', 30), ('INS-08', 20), ('INS-09', 5), ('INS-10', 25)],
    'PROD-04': [('INS-11', 500)],
    'PROD-05': [('INS-12', 1)],
}


def seed_official_data(connection):
    if connection.execute('SELECT COUNT(*) FROM products').fetchone()[0]:
        return
    connection.executemany(
        'INSERT INTO ingredients VALUES (?, ?, ?, ?, ?, ?)', INGREDIENTS
    )
    # RC2 extends products with catalog-management columns.  Keep the official
    # seed explicit so a fresh database remains compatible with every later
    # migration and never depends on physical column order.
    connection.executemany(
        '''INSERT INTO products
           (id, name, station, category, sale_price, official_base_cost)
           VALUES (?, ?, ?, ?, ?, ?)''', PRODUCTS
    )
    for product_id, components in RECIPES.items():
        connection.executemany(
            'INSERT INTO recipes VALUES (?, ?, ?)',
            [(product_id, ingredient_id, quantity) for ingredient_id, quantity in components],
        )
    connection.executemany(
        'INSERT INTO supplier_prices (ingredient_id, supplier_id, unit_cost, effective_at, note) VALUES (?, ?, ?, ?, ?)',
        [('INS-01', 'PROV-01', '0.0460', '2026-11-06', 'Inicio de mes'), ('INS-01', 'PROV-01', '0.0480', '2026-11-13', 'Precio inicial del escenario')],
    )


def seed_demo_tables(connection):
    connection.executemany('INSERT OR IGNORE INTO restaurant_tables (label) VALUES (?)', [(str(number),) for number in range(1, 13)])
    connection.commit()
