from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4


MONEY = Decimal('0.01')


class BusinessError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def money(value):
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


class RestaurantService:
    def __init__(self, connection):
        self.connection = connection

    def update_supplier_price(self, ingredient_id, supplier_id, unit_cost, actor='administrador'):
        cost = Decimal(str(unit_cost))
        if cost <= 0:
            raise BusinessError('El precio unitario debe ser mayor que cero.')
        ingredient = self.connection.execute('SELECT id FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
        if ingredient is None:
            raise BusinessError('Insumo inexistente.')
        with self.connection:
            self.connection.execute('UPDATE ingredients SET unit_cost = ? WHERE id = ?', (str(cost), ingredient_id))
            self.connection.execute(
                'INSERT INTO supplier_prices (ingredient_id, supplier_id, unit_cost, effective_at, note) VALUES (?, ?, ?, ?, ?)',
                (ingredient_id, supplier_id, str(cost), now(), 'Actualización registrada por ' + actor),
            )

    def record_purchase(self, ingredient_id, quantity, unit_cost, supplier_id, invoice_number, actor='compras'):
        amount = int(quantity)
        cost = Decimal(str(unit_cost))
        if amount <= 0 or cost <= 0:
            raise BusinessError('La compra necesita cantidad y costo mayores que cero.')
        if not invoice_number.strip():
            raise BusinessError('La compra necesita número de factura o referencia.')
        ingredient = self.connection.execute('SELECT id FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
        if ingredient is None:
            raise BusinessError('Insumo inexistente.')
        purchase_id = str(uuid4())
        with self.connection:
            self.connection.execute('UPDATE ingredients SET stock_quantity = stock_quantity + ?, unit_cost = ? WHERE id = ?', (amount, str(cost), ingredient_id))
            self.connection.execute(
                'INSERT INTO supplier_prices (ingredient_id, supplier_id, unit_cost, effective_at, note) VALUES (?, ?, ?, ?, ?)',
                (ingredient_id, supplier_id, str(cost), now(), 'Compra ' + invoice_number + ' registrada por ' + actor),
            )
            self.connection.execute(
                '''INSERT INTO inventory_movements
                   (ingredient_id, quantity_delta, movement_type, reference_type, reference_id, reason, actor, created_at)
                   VALUES (?, ?, 'compra', 'compra', ?, ?, ?, ?)''',
                (ingredient_id, amount, purchase_id, invoice_number, actor, now()),
            )
        return {'id': purchase_id, 'ingredient_id': ingredient_id, 'quantity': amount, 'unit_cost': str(cost), 'invoice_number': invoice_number}

    def authorize_sensitive_action(self, action_type, reference_id, available_approvers, authorized_by, reason):
        if not reason.strip():
            raise BusinessError('La autorización necesita un motivo.')
        selected_role = self._selected_role(available_approvers)
        with self.connection:
            cursor = self.connection.execute(
                '''INSERT INTO authorizations
                   (action_type, reference_id, authorized_role, authorized_by, reason, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)''',
                (action_type, reference_id, selected_role, authorized_by, reason, now()),
            )
        return {'id': cursor.lastrowid, 'authorized_role': selected_role, 'authorized_by': authorized_by}

    @staticmethod
    def _selected_role(available_approvers):
        selected_role = next((role for role in ('dueno', 'jefe', 'cajero') if role in available_approvers), None)
        if selected_role is None:
            raise BusinessError('Debe estar disponible dueño, jefe o cajero para autorizar.')
        return selected_role

    def product_cost(self, product_id, include_packaging=False):
        rows = self.connection.execute(
            '''SELECT r.quantity, i.unit_cost
               FROM recipes r JOIN ingredients i ON i.id = r.ingredient_id
               WHERE r.product_id = ?''', (product_id,)
        ).fetchall()
        if not rows:
            raise BusinessError('Producto sin receta.')
        total = sum((Decimal(row['unit_cost']) * row['quantity'] for row in rows), Decimal('0'))
        if include_packaging:
            total += Decimal(self.connection.execute('SELECT unit_cost FROM ingredients WHERE id = ?', ('INS-13',)).fetchone()[0])
        return money(total)

    def menu(self):
        products = self.connection.execute('SELECT * FROM products ORDER BY id').fetchall()
        return [dict(row, current_cost=str(self.product_cost(row['id']))) for row in products]

    def place_order(self, visible_number, service_mode, items, idempotency_key, table_number=None, actor='mesero'):
        if service_mode not in ('mesa', 'para_llevar'):
            raise BusinessError('Modalidad inválida.')
        if not items:
            raise BusinessError('El pedido necesita al menos un producto.')
        existing = self.connection.execute('SELECT id FROM orders WHERE idempotency_key = ?', (idempotency_key,)).fetchone()
        if existing:
            return self.order_summary(existing['id'])
        requirements = {}
        product_rows = []
        for item in items:
            product_id = item['product_id']
            quantity = int(item['quantity'])
            if quantity <= 0:
                raise BusinessError('Las cantidades deben ser positivas.')
            product = self.connection.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()
            if product is None:
                raise BusinessError('Producto inexistente: ' + product_id)
            product_rows.append((product, quantity))
            for recipe in self.connection.execute('SELECT ingredient_id, quantity FROM recipes WHERE product_id = ?', (product_id,)):
                requirements[recipe['ingredient_id']] = requirements.get(recipe['ingredient_id'], 0) + recipe['quantity'] * quantity
            if service_mode == 'para_llevar' and product['category'] == 'plato':
                requirements['INS-13'] = requirements.get('INS-13', 0) + quantity
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            for ingredient_id, required in requirements.items():
                stock = self.connection.execute('SELECT stock_quantity, name FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
                if stock['stock_quantity'] < required:
                    raise BusinessError('Stock insuficiente de ' + stock['name'] + '.')
            order_id = str(uuid4())
            total = sum((Decimal(product['sale_price']) * quantity for product, quantity in product_rows), Decimal('0'))
            self.connection.execute(
                'INSERT INTO orders (id, visible_number, service_mode, table_number, total, idempotency_key, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                (order_id, visible_number, service_mode, table_number, str(money(total)), idempotency_key, now()),
            )
            stations = set()
            for product, quantity in product_rows:
                item_cost = self.product_cost(product['id'], service_mode == 'para_llevar' and product['category'] == 'plato')
                self.connection.execute(
                    'INSERT INTO order_items (order_id, product_id, quantity, unit_sale_price, unit_cost_snapshot, station) VALUES (?, ?, ?, ?, ?, ?)',
                    (order_id, product['id'], quantity, product['sale_price'], str(item_cost), product['station']),
                )
                stations.add(product['station'])
            for station in stations:
                self.connection.execute('INSERT INTO tickets (order_id, station) VALUES (?, ?)', (order_id, station))
            for ingredient_id, required in requirements.items():
                self.connection.execute('UPDATE ingredients SET stock_quantity = stock_quantity - ? WHERE id = ?', (required, ingredient_id))
                self.connection.execute(
                    '''INSERT INTO inventory_movements
                       (ingredient_id, quantity_delta, movement_type, reference_type, reference_id, reason, actor, created_at)
                       VALUES (?, ?, 'consumo_pedido', 'pedido', ?, ?, ?, ?)''',
                    (ingredient_id, -required, order_id, visible_number, actor, now()),
                )
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK')
            raise
        return self.order_summary(order_id)

    def order_summary(self, order_id):
        order = self.connection.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
        lines = self.connection.execute(
            '''SELECT p.name, oi.quantity, oi.station, oi.unit_sale_price, oi.unit_cost_snapshot
               FROM order_items oi JOIN products p ON p.id = oi.product_id WHERE oi.order_id = ?''', (order_id,)
        ).fetchall()
        return {'id': order['id'], 'visible_number': order['visible_number'], 'total': order['total'], 'items': [dict(line) for line in lines]}

    def inventory(self):
        return [dict(row) for row in self.connection.execute('SELECT * FROM ingredients ORDER BY id')]

    def kitchen_tickets(self, station=None):
        query = '''SELECT t.id, t.station, t.status, o.visible_number, o.service_mode, o.table_number,
                          o.created_at, p.name, oi.quantity, oi.status AS item_status
                   FROM tickets t
                   JOIN orders o ON o.id = t.order_id
                   JOIN order_items oi ON oi.order_id = o.id AND oi.station = t.station
                   JOIN products p ON p.id = oi.product_id'''
        arguments = ()
        if station:
            query += ' WHERE t.station = ?'
            arguments = (station,)
        query += ' ORDER BY o.created_at, t.id'
        return [dict(row) for row in self.connection.execute(query, arguments)]

    def update_ticket_status(self, ticket_id, status, actor):
        if status not in ('pendiente', 'en_preparacion', 'listo', 'entregado'):
            raise BusinessError('Estado de comanda inválido.')
        ticket = self.connection.execute('SELECT order_id, station FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
        if ticket is None:
            raise BusinessError('Comanda inexistente.')
        with self.connection:
            self.connection.execute('UPDATE tickets SET status = ? WHERE id = ?', (status, ticket_id))
            self.connection.execute(
                'UPDATE order_items SET status = ? WHERE order_id = ? AND station = ?',
                (status, ticket['order_id'], ticket['station']),
            )

    def record_waste(self, ingredient_id, quantity, reason, actor):
        amount = int(quantity)
        if amount <= 0:
            raise BusinessError('La merma debe ser positiva.')
        ingredient = self.connection.execute('SELECT stock_quantity, name FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
        if ingredient is None:
            raise BusinessError('Insumo inexistente.')
        if ingredient['stock_quantity'] < amount:
            raise BusinessError('No hay inventario suficiente para registrar esta merma.')
        waste_id = str(uuid4())
        with self.connection:
            self.connection.execute('UPDATE ingredients SET stock_quantity = stock_quantity - ? WHERE id = ?', (amount, ingredient_id))
            self.connection.execute(
                '''INSERT INTO inventory_movements
                   (ingredient_id, quantity_delta, movement_type, reference_type, reference_id, reason, actor, created_at)
                   VALUES (?, ?, 'merma', 'merma', ?, ?, ?, ?)''',
                (ingredient_id, -amount, waste_id, reason, actor, now()),
            )
        return {'id': waste_id, 'ingredient_id': ingredient_id, 'quantity': amount, 'reason': reason}

    def ingredient_movements(self, ingredient_id):
        return [dict(row) for row in self.connection.execute(
            'SELECT * FROM inventory_movements WHERE ingredient_id = ? ORDER BY id', (ingredient_id,)
        )]

    def record_count(self, ingredient_id, physical_quantity, counted_by):
        row = self.connection.execute('SELECT stock_quantity FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
        if row is None:
            raise BusinessError('Insumo inexistente.')
        physical = int(physical_quantity)
        if physical < 0:
            raise BusinessError('El conteo físico no puede ser negativo.')
        with self.connection:
            cursor = self.connection.execute(
                'INSERT INTO counts (ingredient_id, expected_quantity, physical_quantity, counted_by, counted_at) VALUES (?, ?, ?, ?, ?)',
                (ingredient_id, row['stock_quantity'], physical, counted_by, now()),
            )
        return self.count_detail(cursor.lastrowid)

    def count_detail(self, count_id):
        row = self.connection.execute(
            '''SELECT c.*, i.name, i.unit, i.unit_cost,
               c.physical_quantity - c.expected_quantity AS difference_quantity
               FROM counts c JOIN ingredients i ON i.id = c.ingredient_id WHERE c.id = ?''', (count_id,)
        ).fetchone()
        result = dict(row)
        result['difference_value'] = str(money(Decimal(result['difference_quantity']) * Decimal(result['unit_cost'])))
        return result

    def reconcile_count(self, count_id, available_approvers, authorized_by, reason):
        if not reason.strip():
            raise BusinessError('La conciliación necesita una explicación.')
        role = self._selected_role(available_approvers)
        count = self.connection.execute('SELECT * FROM counts WHERE id = ?', (count_id,)).fetchone()
        if count is None:
            raise BusinessError('Conteo inexistente.')
        if count['status'] != 'pendiente_revision':
            raise BusinessError('Este conteo ya fue conciliado.')
        current = self.connection.execute('SELECT stock_quantity FROM ingredients WHERE id = ?', (count['ingredient_id'],)).fetchone()[0]
        if current != count['expected_quantity']:
            raise BusinessError('El stock cambió desde el conteo; realiza un nuevo conteo para no corregir datos obsoletos.')
        delta = count['physical_quantity'] - count['expected_quantity']
        with self.connection:
            self.connection.execute(
                '''INSERT INTO authorizations
                   (action_type, reference_id, authorized_role, authorized_by, reason, created_at)
                   VALUES ('ajuste_inventario', ?, ?, ?, ?, ?)''',
                (str(count_id), role, authorized_by, reason, now()),
            )
            self.connection.execute('UPDATE ingredients SET stock_quantity = ? WHERE id = ?', (count['physical_quantity'], count['ingredient_id']))
            self.connection.execute(
                '''INSERT INTO inventory_movements
                   (ingredient_id, quantity_delta, movement_type, reference_type, reference_id, reason, actor, created_at)
                   VALUES (?, ?, 'ajuste_conteo', 'conteo', ?, ?, ?, ?)''',
                (count['ingredient_id'], delta, str(count_id), reason, authorized_by, now()),
            )
            self.connection.execute('UPDATE counts SET status = ?, explanation = ? WHERE id = ?', ('conciliado', reason, count_id))
        return {'count_id': count_id, 'quantity_delta': delta, 'authorized_role': role, 'authorized_by': authorized_by}

    def variance_candidates(self):
        rows = self.connection.execute(
            '''SELECT c.id, i.name, i.unit, c.expected_quantity, c.physical_quantity,
                      c.physical_quantity - c.expected_quantity AS difference_quantity, i.unit_cost
               FROM counts c JOIN ingredients i ON i.id = c.ingredient_id
               WHERE c.status = 'pendiente_revision'
               ORDER BY ABS(c.physical_quantity - c.expected_quantity) * CAST(i.unit_cost AS REAL) DESC'''
        ).fetchall()
        return [dict(row, difference_value=str(money(Decimal(row['difference_quantity']) * Decimal(row['unit_cost'])))) for row in rows]

    def capacity(self, product_id):
        product = self.connection.execute('SELECT name FROM products WHERE id = ?', (product_id,)).fetchone()
        if product is None:
            raise BusinessError('Producto inexistente.')
        candidates = self.connection.execute(
            '''SELECT i.name, i.unit, i.stock_quantity, r.quantity,
                      CAST(i.stock_quantity / r.quantity AS INTEGER) AS portions
               FROM recipes r JOIN ingredients i ON i.id = r.ingredient_id
               WHERE r.product_id = ? ORDER BY portions ASC, i.name ASC''', (product_id,)
        ).fetchall()
        limiting = candidates[0]
        return {
            'product_id': product_id,
            'product_name': product['name'],
            'maximum_individual_portions': limiting['portions'],
            'limiting_ingredient': limiting['name'],
            'components': [dict(row) for row in candidates],
        }
