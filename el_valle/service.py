from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
from uuid import uuid4


MONEY = Decimal('0.01')
PERCENT = Decimal('0.01')


class BusinessError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def money(value):
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def whole_quantity(value, label, allow_zero=False):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise BusinessError(f'{label} debe ser una cantidad entera.')
    if not amount.is_finite() or amount != amount.to_integral_value():
        raise BusinessError(f'{label} debe ser una cantidad entera.')
    amount = int(amount)
    if amount < 0 or (not allow_zero and amount == 0):
        raise BusinessError(f'{label} debe ser ' + ('mayor o igual a cero.' if allow_zero else 'mayor que cero.'))
    return amount


class RestaurantService:
    def __init__(self, connection):
        self.connection = connection

    def update_supplier_price(self, ingredient_id, supplier_id, unit_cost, actor='administrador'):
        try:
            cost = Decimal(str(unit_cost))
        except InvalidOperation:
            raise BusinessError('El precio unitario es inválido.')
        if not cost.is_finite() or cost <= 0:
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
        amount = whole_quantity(quantity, 'La cantidad de compra')
        try:
            cost = Decimal(str(unit_cost))
        except InvalidOperation:
            raise BusinessError('El costo unitario es inválido.')
        if not cost.is_finite() or cost <= 0:
            raise BusinessError('La compra necesita cantidad y costo mayores que cero.')
        if not str(invoice_number).strip():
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
            self._movement(ingredient_id, amount, 'compra', 'compra', purchase_id, invoice_number, actor)
        return {'id': purchase_id, 'ingredient_id': ingredient_id, 'quantity': amount, 'unit_cost': str(cost), 'invoice_number': invoice_number}

    def _movement(self, ingredient_id, delta, movement_type, reference_type, reference_id, reason, actor):
        self.connection.execute(
            '''INSERT INTO inventory_movements
               (ingredient_id, quantity_delta, movement_type, reference_type, reference_id, reason, actor, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (ingredient_id, delta, movement_type, reference_type, reference_id, reason, actor, now()),
        )

    def product_cost(self, product_id, include_packaging=False):
        rows = self.connection.execute(
            '''SELECT r.quantity, i.unit_cost FROM recipes r JOIN ingredients i ON i.id = r.ingredient_id
               WHERE r.product_id = ?''', (product_id,)
        ).fetchall()
        if not rows:
            raise BusinessError('Producto sin receta.')
        total = sum((Decimal(row['unit_cost']) * row['quantity'] for row in rows), Decimal('0'))
        if include_packaging:
            total += Decimal(self.connection.execute('SELECT unit_cost FROM ingredients WHERE id = ?', ('INS-13',)).fetchone()[0])
        return money(total)

    def menu(self, include_costs=True):
        # RC2 only exposes active catalog items whose recipe can be valued.  The
        # check is server-side so inactive drafts cannot be sold by a crafted UI.
        products = self.connection.execute('''SELECT * FROM products
            WHERE active = 1 AND EXISTS (SELECT 1 FROM recipes r WHERE r.product_id = products.id)
            ORDER BY id''').fetchall()
        result = []
        for row in products:
            item = dict(row)
            if include_costs:
                item['current_cost'] = str(self.product_cost(row['id']))
            else:
                item.pop('official_base_cost', None)
            result.append(item)
        return result

    def _order_fingerprint(self, visible_number, service_mode, items, promotions, table_number, account_id, note):
        """A stable server-side representation used only for idempotency.

        Prices and recipes are deliberately absent: those are recalculated from
        the current catalog in the transaction and never accepted from a UI.
        """
        payload = {
            'visible_number': str(visible_number), 'service_mode': service_mode,
            'items': items, 'promotions': promotions or [],
            'table_number': table_number, 'account_id': account_id,
            'note': str(note or ''),
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), default=str).encode()).hexdigest()

    def place_order(self, visible_number, service_mode, items, idempotency_key, table_number=None, actor='mesero', account_id=None, note=None, promotions=None):
        if service_mode not in ('mesa', 'para_llevar'):
            raise BusinessError('Modalidad inválida.')
        promotions = promotions or []
        if not items and not promotions:
            raise BusinessError('El pedido necesita al menos un producto.')
        fingerprint = self._order_fingerprint(visible_number, service_mode, items, promotions, table_number, account_id, note)
        existing = self.connection.execute('SELECT id, request_fingerprint FROM orders WHERE idempotency_key = ?', (idempotency_key,)).fetchone()
        if existing:
            if existing['request_fingerprint'] and existing['request_fingerprint'] != fingerprint:
                raise BusinessError('La clave de idempotencia corresponde a otro pedido.')
            return self.order_summary(existing['id'])

        # CatalogService owns all sellable-line calculations.  Importing here
        # avoids a module cycle because CatalogService uses BusinessError.
        from el_valle.catalog import CatalogService
        catalog = CatalogService(self.connection)
        requirements, lines, promotion_snapshots = {}, [], []

        def add_line(line, promotion_id=None, allocated_total=None):
            product = self.connection.execute('SELECT category FROM products WHERE id=?', (line['product_id'],)).fetchone()
            if product is None:
                raise BusinessError('Producto inexistente.')
            line = dict(line)
            line['promotion_id'] = promotion_id
            line['line_total'] = str(money(allocated_total if allocated_total is not None else line['total']))
            line['product_category'] = product['category']
            for ingredient_id, quantity in line['requirements'].items():
                requirements[ingredient_id] = requirements.get(ingredient_id, 0) + quantity
            if service_mode == 'para_llevar' and product['category'] == 'plato':
                quantity = line['quantity']
                requirements['INS-13'] = requirements.get('INS-13', 0) + quantity
            lines.append(line)

        for item in items:
            if not isinstance(item, dict):
                raise BusinessError('Línea de pedido inválida.')
            add_line(catalog.effective_line(
                item.get('product_id'), item.get('quantity'),
                item.get('modifier_option_ids', item.get('modifier_ids', [])),
                item.get('note', ''),
            ))

        promotion_counts = {}
        for selection in promotions:
            promotion_id = selection.get('promotion_id') if isinstance(selection, dict) else selection
            if not promotion_id:
                raise BusinessError('Promoción inválida.')
            promotion_counts[promotion_id] = promotion_counts.get(promotion_id, 0) + 1
            expanded = catalog.expand_promotion(
                promotion_id, service_mode,
                selection.get('component_options', {}) if isinstance(selection, dict) else {},
            )
            promotion = self.connection.execute('SELECT max_per_order FROM promotions WHERE id=?', (promotion_id,)).fetchone()
            if promotion and promotion['max_per_order'] is not None and promotion_counts[promotion_id] > promotion['max_per_order']:
                raise BusinessError('La promoción supera su límite por pedido.')
            for component in expanded['components']:
                add_line(component, promotion_id, component['allocated_total'])
            promotion_snapshots.append(expanded)

        self.connection.execute('BEGIN IMMEDIATE')
        try:
            # Revalidate every selected promotion inside the write transaction so
            # two concurrent checkouts cannot oversell a global promotion limit.
            for promotion_id, selected_count in promotion_counts.items():
                promotion = self.connection.execute('SELECT max_sales FROM promotions WHERE id=?', (promotion_id,)).fetchone()
                sold = self.connection.execute('SELECT COUNT(*) FROM order_promotions WHERE promotion_id=?', (promotion_id,)).fetchone()[0]
                if promotion is None or (promotion['max_sales'] is not None and sold + selected_count > promotion['max_sales']):
                    raise BusinessError('La promoción ya no está disponible.')
            for ingredient_id, required in requirements.items():
                stock = self.connection.execute('SELECT stock_quantity, name FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
                if stock is None:
                    raise BusinessError('La receta referencia un insumo inexistente.')
                if stock['stock_quantity'] < required:
                    raise BusinessError('Stock insuficiente de ' + stock['name'] + '.')
            order_id = str(uuid4())
            total = sum((Decimal(line['line_total']) for line in lines), Decimal('0'))
            self.connection.execute('INSERT INTO orders (id, visible_number, service_mode, table_number, total, idempotency_key, created_at, account_id, waiter_username, order_note, request_fingerprint) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (order_id, visible_number, service_mode, table_number, str(money(total)), idempotency_key, now(), account_id, actor, note, fingerprint))
            stations = set()
            packaging_cost = Decimal('0')
            if service_mode == 'para_llevar' and any(line['product_category'] == 'plato' for line in lines):
                packaging = self.connection.execute("SELECT unit_cost FROM ingredients WHERE id='INS-13'").fetchone()
                if packaging: packaging_cost = Decimal(packaging['unit_cost'])
            for line in lines:
                unit_price = money(Decimal(line['line_total']) / line['quantity'])
                unit_cost = Decimal(line['recipe_cost']) + (packaging_cost if service_mode == 'para_llevar' and line['product_category'] == 'plato' else Decimal('0'))
                self.connection.execute('''INSERT INTO order_items
                    (order_id, product_id, quantity, unit_sale_price, unit_cost_snapshot, station,
                     product_name_snapshot, line_note, modifiers_snapshot, recipe_snapshot, promotion_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (order_id, line['product_id'], line['quantity'], str(unit_price), str(money(unit_cost)), line['station'],
                     line['name'], line['note'], json.dumps(line['modifier_ids']), json.dumps(line['requirements'], sort_keys=True), line['promotion_id']))
                stations.add(line['station'])
            for promotion in promotion_snapshots:
                self.connection.execute('''INSERT INTO order_promotions
                    (id, order_id, promotion_id, promotion_code_snapshot, name_snapshot,
                     normal_price_snapshot, sale_price_snapshot, components_snapshot, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (str(uuid4()), order_id, promotion['promotion_id'], promotion['code'], promotion['name'],
                     str(money(sum((Decimal(component['total']) for component in promotion['components']), Decimal('0')))),
                     promotion['sale_price'], json.dumps(promotion['components'], sort_keys=True), now()))
            for station in stations:
                self.connection.execute('INSERT INTO tickets (order_id, station) VALUES (?, ?)', (order_id, station))
            for ingredient_id, required in requirements.items():
                self.connection.execute('UPDATE ingredients SET stock_quantity = stock_quantity - ? WHERE id = ?', (required, ingredient_id))
                self._movement(ingredient_id, -required, 'consumo_pedido', 'pedido', order_id, visible_number, actor)
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK')
            raise
        return self.order_summary(order_id)

    def _active_table_session(self, table_id):
        return self.connection.execute("""SELECT * FROM table_sessions
            WHERE table_id = ? AND status != 'liberada' ORDER BY opened_at DESC LIMIT 1""", (table_id,)).fetchone()

    def _table_financial_status(self, table_id):
        return self.connection.execute("""SELECT status FROM accounts WHERE table_id = ?
            AND status IN ('abierta', 'pendiente_cobro') ORDER BY created_at DESC LIMIT 1""", (table_id,)).fetchone()

    def occupy_table(self, table_id, actor):
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            table = self.connection.execute('SELECT id, label FROM restaurant_tables WHERE id=? AND active=1', (table_id,)).fetchone()
            if table is None:
                raise BusinessError('Mesa inexistente o inactiva.')
            existing = self._active_table_session(table_id)
            if existing:
                self.connection.execute('COMMIT')
                return {**dict(existing), 'reused': True}
            session_id = str(uuid4())
            self.connection.execute("""INSERT INTO table_sessions
                (id, table_id, status, opened_by, opened_at) VALUES (?, ?, 'ocupada', ?, ?)""", (session_id, table_id, actor, now()))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'id': session_id, 'table_id': table_id, 'status': 'ocupada', 'reused': False}

    def mark_table_cleaning(self, table_id, actor):
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            session = self._active_table_session(table_id)
            if session is None:
                raise BusinessError('La mesa no tiene una ocupación activa.')
            if self._table_financial_status(table_id):
                raise BusinessError('No puedes marcar limpieza mientras exista una cuenta pendiente.')
            pending = self.connection.execute("""SELECT 1 FROM tickets t JOIN orders o ON o.id=t.order_id
                JOIN accounts a ON a.id=o.account_id WHERE a.table_session_id=?
                AND t.status != 'entregado' LIMIT 1""", (session['id'],)).fetchone()
            if pending:
                raise BusinessError('No puedes marcar limpieza mientras existan comandas sin entregar.')
            self.connection.execute("UPDATE table_sessions SET status='pendiente_limpieza', closing_note=? WHERE id=?", ('Marcada por ' + actor, session['id']))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'table_id': table_id, 'status': 'pendiente_limpieza'}

    def release_table(self, table_id, actor):
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            session = self._active_table_session(table_id)
            if session is None:
                raise BusinessError('La mesa ya está libre.')
            if session['status'] != 'pendiente_limpieza':
                raise BusinessError('La mesa debe estar pendiente de limpieza antes de liberarla.')
            if self._table_financial_status(table_id):
                raise BusinessError('No puedes liberar una mesa con una cuenta pendiente o deuda.')
            self.connection.execute("""UPDATE table_sessions SET status='liberada', closed_at=?,
                closing_note=COALESCE(closing_note || ' · ', '') || ? WHERE id=?""", (now(), 'Liberada por ' + actor, session['id']))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'table_id': table_id, 'status': 'libre'}

    def tables(self):
        rows = self.connection.execute('''SELECT t.id, t.label, t.active, s.id AS table_session_id,
            s.status AS physical_status, a.id AS account_id, a.status AS account_status,
            COALESCE(SUM(o.total), 0) AS account_total
            FROM restaurant_tables t
            LEFT JOIN table_sessions s ON s.table_id=t.id AND s.status != 'liberada'
            LEFT JOIN accounts a ON a.table_id=t.id AND a.status IN ('abierta','pendiente_cobro')
            LEFT JOIN orders o ON o.account_id=a.id
            GROUP BY t.id ORDER BY CAST(t.label AS INTEGER), t.label''').fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item['physical_status'] = item['physical_status'] or 'libre'
            item['financial_status'] = item['account_status'] or ('pagada' if item['physical_status'] == 'pagada_presentes' else None)
            result.append(item)
        return result

    def open_account(self, service_mode, waiter_username, table_id=None):
        if service_mode not in ('mesa', 'para_llevar'): raise BusinessError('Modalidad inválida.')
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            table_session_id = None
            if service_mode == 'mesa':
                table = self.connection.execute('SELECT id, label FROM restaurant_tables WHERE id = ? AND active = 1', (table_id,)).fetchone()
                if table is None: raise BusinessError('Mesa inexistente o inactiva.')
                existing = self.connection.execute("SELECT id, status FROM accounts WHERE table_id = ? AND status IN ('abierta','pendiente_cobro')", (table_id,)).fetchone()
                if existing: self.connection.execute('COMMIT'); return dict(existing, reused=True, table_id=table_id)
                session = self._active_table_session(table_id)
                if session is None:
                    table_session_id = str(uuid4())
                    self.connection.execute("""INSERT INTO table_sessions (id, table_id, status, opened_by, opened_at)
                        VALUES (?, ?, 'ocupada', ?, ?)""", (table_session_id, table_id, waiter_username, now()))
                else:
                    table_session_id = session['id']
                    self.connection.execute("UPDATE table_sessions SET status='ocupada' WHERE id=?", (table_session_id,))
            account_id = str(uuid4())
            self.connection.execute('INSERT INTO accounts (id, table_id, service_mode, waiter_username, created_at, table_session_id) VALUES (?, ?, ?, ?, ?, ?)', (account_id, table_id if service_mode == 'mesa' else None, service_mode, waiter_username, now(), table_session_id))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'id': account_id, 'status': 'abierta', 'reused': False, 'table_id': table_id if service_mode == 'mesa' else None}

    def accounts(self, waiter_username=None):
        where, args = ("WHERE a.waiter_username = ?", (waiter_username,)) if waiter_username else ('', ())
        return [dict(row) for row in self.connection.execute(f'''SELECT a.*, t.label AS table_label, COALESCE(SUM(o.total), 0) AS total
            FROM accounts a LEFT JOIN restaurant_tables t ON t.id = a.table_id LEFT JOIN orders o ON o.account_id = a.id {where}
            GROUP BY a.id ORDER BY a.created_at DESC''', args)]

    def request_payment(self, account_id, waiter_username):
        with self.connection:
            row = self.connection.execute("SELECT id FROM accounts WHERE id = ? AND waiter_username = ? AND status = 'abierta'", (account_id, waiter_username)).fetchone()
            if row is None: raise BusinessError('Cuenta no disponible para solicitar cobro.')
            self.connection.execute("UPDATE accounts SET status = 'pendiente_cobro', payment_requested_at = ? WHERE id = ?", (now(), account_id))

    def open_cash_shift(self, cashier_username, opening_cash):
        amount = money(opening_cash)
        if amount < 0: raise BusinessError('El efectivo inicial no puede ser negativo.')
        shift_id = str(uuid4())
        with self.connection:
            existing = self.connection.execute("SELECT id FROM cash_shifts WHERE cashier_username = ? AND status = 'abierta'", (cashier_username,)).fetchone()
            if existing: return {'id': existing['id'], 'reused': True}
            self.connection.execute('INSERT INTO cash_shifts (id, cashier_username, opening_cash, opened_at) VALUES (?, ?, ?, ?)', (shift_id, cashier_username, str(amount), now()))
        return {'id': shift_id, 'reused': False}

    def pending_accounts(self):
        return [row for row in self.accounts() if row['status'] == 'pendiente_cobro']

    def record_payment(self, account_id, shift_id, method, received_amount, idempotency_key, cashier_username):
        if method not in ('efectivo', 'qr', 'transferencia'): raise BusinessError('Método de pago inválido.')
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            existing = self.connection.execute('SELECT * FROM payments WHERE idempotency_key = ?', (idempotency_key,)).fetchone()
            if existing: self.connection.execute('COMMIT'); return dict(existing)
            # An aggregate without GROUP BY always returns one row, even when the
            # account does not exist.  Keep the account identity in the query so
            # an unknown or already-paid account cannot become a zero-value
            # payment record.
            account = self.connection.execute("""SELECT a.id, COALESCE(SUM(o.total), 0) AS total
                FROM accounts a LEFT JOIN orders o ON o.account_id = a.id
                WHERE a.id = ? AND a.status = 'pendiente_cobro'
                GROUP BY a.id""", (account_id,)).fetchone()
            shift = self.connection.execute("SELECT id FROM cash_shifts WHERE id=? AND cashier_username=? AND status='abierta'", (shift_id, cashier_username)).fetchone()
            if shift is None or account is None: raise BusinessError('Cuenta o turno no disponible.')
            total, received = money(account['total']), money(received_amount)
            if method == 'efectivo' and received < total: raise BusinessError('El efectivo recibido no cubre el total.')
            if method != 'efectivo': received = total
            payment_id, change = str(uuid4()), money(received-total if method == 'efectivo' else 0)
            self.connection.execute('INSERT INTO payments (id, account_id, shift_id, method, amount, received_amount, change_amount, idempotency_key, cashier_username, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (payment_id, account_id, shift_id, method, str(total), str(received), str(change), idempotency_key, cashier_username, now()))
            self.connection.execute("UPDATE accounts SET status='pagada', closed_at=? WHERE id=?", (now(), account_id))
            table_session = self.connection.execute('SELECT table_id, table_session_id FROM accounts WHERE id=?', (account_id,)).fetchone()
            if table_session and table_session['table_session_id']:
                active = self.connection.execute("SELECT 1 FROM accounts WHERE table_session_id=? AND status IN ('abierta','pendiente_cobro') LIMIT 1", (table_session['table_session_id'],)).fetchone()
                if not active:
                    self.connection.execute("UPDATE table_sessions SET status='pagada_presentes' WHERE id=? AND status='ocupada'", (table_session['table_session_id'],))
            self.connection.execute('COMMIT')
        except Exception: self.connection.execute('ROLLBACK'); raise
        return {'id': payment_id, 'amount': str(total), 'change_amount': str(change), 'method': method}

    def close_cash_shift(self, shift_id, cashier_username, counted_cash, note=''):
        counted = money(counted_cash)
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            shift = self.connection.execute("SELECT * FROM cash_shifts WHERE id=? AND cashier_username=? AND status='abierta'", (shift_id, cashier_username)).fetchone()
            if shift is None: raise BusinessError('Turno no disponible para cierre.')
            cash = self.connection.execute("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE shift_id=? AND method='efectivo' AND reversed_at IS NULL", (shift_id,)).fetchone()[0]
            expected = money(Decimal(shift['opening_cash']) + Decimal(cash))
            difference = money(counted - expected)
            self.connection.execute("UPDATE cash_shifts SET status='cerrada', closed_at=?, counted_cash=?, closing_note=? WHERE id=?", (now(), str(counted), str(note).strip(), shift_id))
            self.connection.execute('COMMIT')
        except Exception: self.connection.execute('ROLLBACK'); raise
        return {'id': shift_id, 'expected_cash': str(expected), 'counted_cash': str(counted), 'difference': str(difference)}

    def order_summary(self, order_id):
        order = self.connection.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
        lines = self.connection.execute('''SELECT COALESCE(NULLIF(oi.product_name_snapshot, ''), p.name) AS name,
            oi.quantity, oi.station, oi.unit_sale_price, oi.unit_cost_snapshot, oi.line_note,
            oi.modifiers_snapshot, oi.recipe_snapshot, oi.promotion_id
            FROM order_items oi JOIN products p ON p.id = oi.product_id WHERE oi.order_id = ?''', (order_id,)).fetchall()
        promotions = self.connection.execute('''SELECT promotion_code_snapshot, name_snapshot,
            normal_price_snapshot, sale_price_snapshot FROM order_promotions WHERE order_id=?''', (order_id,)).fetchall()
        return {'id': order['id'], 'visible_number': order['visible_number'], 'total': order['total'],
                'items': [dict(line) for line in lines], 'promotions': [dict(promotion) for promotion in promotions]}

    def inventory(self):
        return [dict(row) for row in self.connection.execute('SELECT * FROM ingredients ORDER BY id')]

    def kitchen_tickets(self, station=None):
        query = '''SELECT t.id, t.station, t.status, o.visible_number, o.service_mode, o.table_number, o.created_at,
                          COALESCE(NULLIF(oi.product_name_snapshot, ''), p.name) AS name, oi.quantity,
                          oi.line_note, oi.modifiers_snapshot, oi.promotion_id, oi.status AS item_status
                   FROM tickets t JOIN orders o ON o.id = t.order_id
                   JOIN order_items oi ON oi.order_id = o.id AND oi.station = t.station JOIN products p ON p.id = oi.product_id'''
        arguments = ()
        if station:
            query += ' WHERE t.station = ?'
            arguments = (station,)
        return [dict(row) for row in self.connection.execute(query + ' ORDER BY o.created_at, t.id', arguments)]

    def update_ticket_status(self, ticket_id, status, actor):
        if status not in ('pendiente', 'en_preparacion', 'listo', 'entregado'):
            raise BusinessError('Estado de comanda inválido.')
        ticket = self.connection.execute('SELECT order_id, station FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
        if ticket is None:
            raise BusinessError('Comanda inexistente.')
        with self.connection:
            self.connection.execute('UPDATE tickets SET status = ? WHERE id = ?', (status, ticket_id))
            self.connection.execute('UPDATE order_items SET status = ? WHERE order_id = ? AND station = ?', (status, ticket['order_id'], ticket['station']))

    def mark_order_delivered(self, order_id, actor):
        """The waiter acknowledges handoff only after every station is ready.

        This changes service status, never inventory or the financial account.
        """
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            order = self.connection.execute('SELECT id FROM orders WHERE id=?', (order_id,)).fetchone()
            if order is None:
                raise BusinessError('Pedido inexistente.')
            if self.connection.execute("SELECT 1 FROM tickets WHERE order_id=? AND status != 'listo'", (order_id,)).fetchone():
                raise BusinessError('El pedido todavía no está listo en todas las estaciones.')
            self.connection.execute("UPDATE tickets SET status='entregado' WHERE order_id=?", (order_id,))
            self.connection.execute("UPDATE order_items SET status='entregado' WHERE order_id=?", (order_id,))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK')
            raise
        return {'id': order_id, 'status': 'entregado', 'actor': actor}

    def record_waste(self, ingredient_id, quantity, reason, actor):
        amount = whole_quantity(quantity, 'La merma')
        ingredient = self.connection.execute('SELECT stock_quantity, name FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
        if ingredient is None:
            raise BusinessError('Insumo inexistente.')
        if ingredient['stock_quantity'] < amount:
            raise BusinessError('No hay inventario suficiente para registrar esta merma.')
        waste_id = str(uuid4())
        with self.connection:
            self.connection.execute('UPDATE ingredients SET stock_quantity = stock_quantity - ? WHERE id = ?', (amount, ingredient_id))
            self._movement(ingredient_id, -amount, 'merma', 'merma', waste_id, reason, actor)
        return {'id': waste_id, 'ingredient_id': ingredient_id, 'quantity': amount, 'reason': reason}

    def ingredient_movements(self, ingredient_id):
        return [dict(row) for row in self.connection.execute('SELECT * FROM inventory_movements WHERE ingredient_id = ? ORDER BY id', (ingredient_id,))]

    def record_count(self, ingredient_id, physical_quantity, counted_by):
        physical = whole_quantity(physical_quantity, 'El conteo físico', allow_zero=True)
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            row = self.connection.execute('SELECT stock_quantity FROM ingredients WHERE id = ?', (ingredient_id,)).fetchone()
            if row is None:
                raise BusinessError('Insumo inexistente.')
            movement_id = self.connection.execute('SELECT COALESCE(MAX(id), 0) FROM inventory_movements WHERE ingredient_id = ?', (ingredient_id,)).fetchone()[0]
            cursor = self.connection.execute('''INSERT INTO counts
                (ingredient_id, expected_quantity, physical_quantity, counted_by, counted_at, expected_movement_id)
                VALUES (?, ?, ?, ?, ?, ?)''', (ingredient_id, row['stock_quantity'], physical, counted_by, now(), movement_id))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK')
            raise
        return self.count_detail(cursor.lastrowid)

    @staticmethod
    def _count_metrics(result):
        difference = result['physical_quantity'] - result['expected_quantity']
        result['difference_quantity'] = difference
        result['absolute_difference_quantity'] = abs(difference)
        result['difference_value'] = str(money(Decimal(difference) * Decimal(result['unit_cost'])))
        result['absolute_difference_value'] = str(money(abs(Decimal(difference) * Decimal(result['unit_cost']))))
        result['difference_percent'] = None if result['expected_quantity'] == 0 else str((Decimal(difference) * Decimal('100') / Decimal(result['expected_quantity'])).quantize(PERCENT, rounding=ROUND_HALF_UP))
        result['difference_type'] = 'coincidencia' if difference == 0 else 'faltante' if difference < 0 else 'excedente'
        return result

    def _count_row(self, count_id):
        return self.connection.execute('''SELECT c.*, i.name, i.unit, i.unit_cost
            FROM counts c JOIN ingredients i ON i.id = c.ingredient_id WHERE c.id = ?''', (count_id,)).fetchone()

    def count_detail(self, count_id):
        row = self._count_row(count_id)
        if row is None:
            raise BusinessError('Conteo inexistente.')
        result = self._count_metrics(dict(row))
        snapshot = result.get('expected_movement_id')
        movements = self.connection.execute('''SELECT * FROM inventory_movements WHERE ingredient_id = ?
            AND (? IS NULL OR id > ?) ORDER BY id''', (result['ingredient_id'], snapshot, snapshot)).fetchall()
        result['later_movements'] = [dict(movement) for movement in movements]
        result['has_later_movements'] = bool(movements)
        return result

    def count_records(self, status=None, difference_type=None, ingredient_id=None):
        clauses, arguments = [], []
        if status:
            clauses.append('c.status = ?'); arguments.append(status)
        if ingredient_id:
            clauses.append('c.ingredient_id = ?'); arguments.append(ingredient_id)
        query = '''SELECT c.*, i.name, i.unit, i.unit_cost FROM counts c JOIN ingredients i ON i.id = c.ingredient_id'''
        if clauses:
            query += ' WHERE ' + ' AND '.join(clauses)
        rows = [self._count_metrics(dict(row)) for row in self.connection.execute(query + ' ORDER BY c.counted_at DESC, c.id DESC', arguments)]
        return [row for row in rows if not difference_type or row['difference_type'] == difference_type]

    def reconcile_count(self, count_id, authorized_by, reason):
        if not str(reason).strip():
            raise BusinessError('La conciliación necesita una explicación.')
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            count = self._count_row(count_id)
            if count is None:
                raise BusinessError('Conteo inexistente.')
            if count['status'] != 'pendiente_revision':
                raise BusinessError('Este conteo ya fue conciliado o resuelto.')
            snapshot = count['expected_movement_id']

            if snapshot is None:
                raise BusinessError(
                    'El conteo no tiene evidencia historica suficiente; '
                    'realiza un nuevo conteo antes de conciliar.'
                )

            later = self.connection.execute(
                'SELECT 1 FROM inventory_movements '
                'WHERE ingredient_id = ? AND id > ? LIMIT 1',
                (count['ingredient_id'], snapshot),
            ).fetchone()

            if later:
                raise BusinessError(
                    'Existen movimientos posteriores al conteo; '
                    'realiza un nuevo conteo antes de conciliar.'
                )
            current = self.connection.execute('SELECT stock_quantity FROM ingredients WHERE id = ?', (count['ingredient_id'],)).fetchone()[0]
            if current != count['expected_quantity']:
                raise BusinessError('El stock cambió desde el conteo; realiza un nuevo conteo para no corregir datos obsoletos.')
            delta = count['physical_quantity'] - count['expected_quantity']
            self.connection.execute('''INSERT INTO authorizations (action_type, reference_id, authorized_role, authorized_by, reason, created_at)
                VALUES ('ajuste_inventario', ?, 'ADMIN', ?, ?, ?)''', (str(count_id), authorized_by, reason, now()))
            self.connection.execute('UPDATE ingredients SET stock_quantity = ? WHERE id = ?', (count['physical_quantity'], count['ingredient_id']))
            self._movement(count['ingredient_id'], delta, 'ajuste_conteo', 'conteo', str(count_id), reason, authorized_by)
            self.connection.execute('''UPDATE counts SET status = 'conciliado', explanation = ?, reviewed_at = ?, reviewed_by = ? WHERE id = ?''', (reason, now(), authorized_by, count_id))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK')
            raise
        return {'count_id': count_id, 'quantity_delta': delta, 'authorized_role': 'ADMIN', 'authorized_by': authorized_by}

    def variance_candidates(self):
        return self.count_records(status='pendiente_revision')

    def create_blind_count_session(self, ingredient_ids, assigned_to, created_by, station=None, parent_session_id=None):
        identifiers = list(dict.fromkeys(ingredient_ids or []))
        if not identifiers:
            raise BusinessError('Selecciona al menos un insumo para el conteo.')
        if not str(assigned_to).strip():
            raise BusinessError('El conteo necesita un responsable.')
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            if parent_session_id:
                parent = self.connection.execute('SELECT * FROM blind_count_sessions WHERE id=?', (parent_session_id,)).fetchone()
                if parent is None or parent['status'] != 'finalizada':
                    raise BusinessError('El segundo conteo requiere una sesión finalizada.')
                if parent['assigned_to'] == assigned_to:
                    raise BusinessError('El segundo conteo necesita un responsable diferente.')
            ingredients = []
            for ingredient_id in identifiers:
                row = self.connection.execute('SELECT id, stock_quantity FROM ingredients WHERE id=?', (ingredient_id,)).fetchone()
                if row is None:
                    raise BusinessError('Insumo inexistente: ' + str(ingredient_id))
                movement_id = self.connection.execute('SELECT COALESCE(MAX(id), 0) FROM inventory_movements WHERE ingredient_id=?', (ingredient_id,)).fetchone()[0]
                ingredients.append((row, movement_id))
            session_id = str(uuid4())
            self.connection.execute("""INSERT INTO blind_count_sessions
                (id, status, assigned_to, created_by, station, parent_session_id, created_at)
                VALUES (?, 'abierta', ?, ?, ?, ?, ?)""", (session_id, assigned_to, created_by, station, parent_session_id, now()))
            self.connection.executemany("""INSERT INTO blind_count_items
                (session_id, ingredient_id, expected_quantity, expected_movement_id)
                VALUES (?, ?, ?, ?)""", [(session_id, row['id'], row['stock_quantity'], movement_id) for row, movement_id in ingredients])
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'id': session_id, 'status': 'abierta', 'assigned_to': assigned_to, 'items': len(ingredients)}

    def blind_count_work(self, session_id, actor):
        session = self.connection.execute("SELECT id, status, assigned_to, station, created_at FROM blind_count_sessions WHERE id=?", (session_id,)).fetchone()
        if session is None or session['assigned_to'] != actor:
            raise BusinessError('Conteo ciego no disponible para este responsable.')
        # Deliberately excludes theoretical stock, movement snapshots and costs.
        items = self.connection.execute('''SELECT b.ingredient_id, i.name, i.unit, b.physical_quantity,
            b.observation, b.submitted_at FROM blind_count_items b JOIN ingredients i ON i.id=b.ingredient_id
            WHERE b.session_id=? ORDER BY i.name''', (session_id,)).fetchall()
        return {'id': session['id'], 'status': session['status'], 'station': session['station'], 'created_at': session['created_at'], 'items': [dict(row) for row in items]}

    def submit_blind_count_item(self, session_id, ingredient_id, physical_quantity, observation, actor):
        amount = whole_quantity(physical_quantity, 'La cantidad física', allow_zero=True)
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            session = self.connection.execute("SELECT * FROM blind_count_sessions WHERE id=? AND status='abierta'", (session_id,)).fetchone()
            if session is None or session['assigned_to'] != actor:
                raise BusinessError('Conteo ciego no disponible para este responsable.')
            item = self.connection.execute('SELECT * FROM blind_count_items WHERE session_id=? AND ingredient_id=?', (session_id, ingredient_id)).fetchone()
            if item is None:
                raise BusinessError('Insumo no asignado a este conteo.')
            if item['submitted_at'] is not None:
                raise BusinessError('Este valor ya fue presentado y no puede modificarse silenciosamente.')
            self.connection.execute('''UPDATE blind_count_items SET physical_quantity=?, observation=?,
                submitted_by=?, submitted_at=? WHERE id=?''', (amount, str(observation or '').strip(), actor, now(), item['id']))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'session_id': session_id, 'ingredient_id': ingredient_id, 'submitted': True}

    def finalize_blind_count_session(self, session_id, actor, note=''):
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            session = self.connection.execute("SELECT * FROM blind_count_sessions WHERE id=? AND status='abierta'", (session_id,)).fetchone()
            if session is None or session['assigned_to'] != actor:
                raise BusinessError('Conteo ciego no disponible para este responsable.')
            items = self.connection.execute('SELECT * FROM blind_count_items WHERE session_id=? ORDER BY id', (session_id,)).fetchall()
            if not items or any(item['submitted_at'] is None for item in items):
                raise BusinessError('Debes presentar todos los insumos antes de finalizar el conteo.')
            for item in items:
                cursor = self.connection.execute('''INSERT INTO counts
                    (ingredient_id, expected_quantity, physical_quantity, counted_by, counted_at, expected_movement_id)
                    VALUES (?, ?, ?, ?, ?, ?)''', (item['ingredient_id'], item['expected_quantity'], item['physical_quantity'], actor, now(), item['expected_movement_id']))
                self.connection.execute('UPDATE blind_count_items SET count_id=? WHERE id=?', (cursor.lastrowid, item['id']))
            self.connection.execute("UPDATE blind_count_sessions SET status='finalizada', finalized_at=?, note=? WHERE id=?", (now(), str(note or '').strip(), session_id))
            self.connection.execute('COMMIT')
        except Exception:
            self.connection.execute('ROLLBACK'); raise
        return {'id': session_id, 'status': 'finalizada', 'items': len(items)}

    def blind_count_results(self, session_id):
        session = self.connection.execute('SELECT * FROM blind_count_sessions WHERE id=?', (session_id,)).fetchone()
        if session is None:
            raise BusinessError('Sesión de conteo inexistente.')
        rows = self.connection.execute('''SELECT b.*, i.name, i.unit, i.unit_cost FROM blind_count_items b
            JOIN ingredients i ON i.id=b.ingredient_id WHERE b.session_id=? ORDER BY i.name''', (session_id,)).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            if item['physical_quantity'] is not None:
                item = self._count_metrics({**item, 'expected_quantity': item['expected_quantity'], 'physical_quantity': item['physical_quantity']})
            later = self.connection.execute('SELECT 1 FROM inventory_movements WHERE ingredient_id=? AND id>? LIMIT 1', (item['ingredient_id'], item['expected_movement_id'])).fetchone()
            item['has_later_movements'] = bool(later)
            results.append(item)
        return {**dict(session), 'items': results}

    def capacity(self, product_id):
        product = self.connection.execute('SELECT name FROM products WHERE id = ?', (product_id,)).fetchone()
        if product is None:
            raise BusinessError('Producto inexistente.')
        candidates = self.connection.execute('''SELECT i.name, i.unit, i.stock_quantity, r.quantity,
            CAST(i.stock_quantity / r.quantity AS INTEGER) AS portions FROM recipes r
            JOIN ingredients i ON i.id = r.ingredient_id WHERE r.product_id = ? ORDER BY portions ASC, i.name ASC''', (product_id,)).fetchall()
        limiting = candidates[0]
        return {'product_id': product_id, 'product_name': product['name'], 'maximum_individual_portions': limiting['portions'], 'limiting_ingredient': limiting['name'], 'components': [dict(row) for row in candidates]}
