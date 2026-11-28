"""Transactional catalog, modifier and promotion rules for RC2.

This module deliberately has no Flask dependencies.  The caller must pass only
trusted actor identity; all sellable-line prices and recipe requirements are
calculated here rather than accepted from a browser.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from uuid import uuid4

from el_valle.service import BusinessError


BOB = Decimal('0.01')
LA_PAZ = ZoneInfo('America/La_Paz')


def _now(): return datetime.now(timezone.utc).isoformat()
def _id(prefix): return f'{prefix}-{uuid4().hex[:12].upper()}'
def _money(value):
    try: result = Decimal(str(value)).quantize(BOB, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError): raise BusinessError('Importe inválido.')
    if not result.is_finite() or result < 0: raise BusinessError('Importe inválido.')
    return result
def _quantity(value, label='Cantidad', zero=False):
    try: value = Decimal(str(value))
    except (InvalidOperation, ValueError): raise BusinessError(f'{label} inválida.')
    if not value.is_finite() or value != value.to_integral_value() or value < 0 or (not zero and value == 0):
        raise BusinessError(f'{label} debe ser un entero ' + ('no negativo.' if zero else 'positivo.'))
    return int(value)
def _dt(value):
    if isinstance(value, datetime): parsed = value
    else:
        try: parsed = datetime.fromisoformat(str(value))
        except ValueError: raise BusinessError('Fecha/hora inválida; usa ISO 8601.')
    return parsed.replace(tzinfo=LA_PAZ) if parsed.tzinfo is None else parsed.astimezone(LA_PAZ)


class CatalogService:
    def __init__(self, connection): self.connection = connection

    def _product(self, product_id, sellable=False):
        row = self.connection.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone()
        if row is None: raise BusinessError('Producto inexistente.')
        if sellable and not row['active']: raise BusinessError('El producto está inactivo.')
        return row

    def _recipe(self, product_id):
        rows = self.connection.execute('SELECT ingredient_id, quantity FROM recipes WHERE product_id=?', (product_id,)).fetchall()
        if not rows: raise BusinessError('El producto no tiene una receta válida.')
        return {row['ingredient_id']: int(row['quantity']) for row in rows}

    def _recipe_cost(self, recipe):
        total = Decimal('0')
        for ingredient_id, quantity in recipe.items():
            row = self.connection.execute('SELECT unit_cost FROM ingredients WHERE id=?', (ingredient_id,)).fetchone()
            if row is None: raise BusinessError('La receta referencia un insumo inexistente.')
            total += Decimal(str(row['unit_cost'])) * quantity
        return _money(total)

    def products(self, include_inactive=True):
        query = 'SELECT * FROM products' + ('' if include_inactive else ' WHERE active=1') + ' ORDER BY name'
        answer = []
        for row in self.connection.execute(query):
            item = dict(row)
            try:
                recipe = self._recipe(item['id']); cost = self._recipe_cost(recipe)
                item.update(recipe_valid=True, current_recipe_cost=str(cost), gross_margin=str(_money(Decimal(item['sale_price']) - cost)))
            except BusinessError:
                item.update(recipe_valid=False, current_recipe_cost=None, gross_margin=None)
            answer.append(item)
        return answer

    def modifier_groups(self):
        """Administrative catalog view, including only public configuration.

        It intentionally contains no recipe cost or inventory information, so it
        is also safe to reuse later in the POS configurator.
        """
        groups = []
        for group in self.connection.execute('SELECT * FROM modifier_groups ORDER BY name'):
            item = dict(group)
            item['options'] = [dict(option) for option in self.connection.execute(
                'SELECT * FROM modifier_options WHERE group_id=? ORDER BY name', (group['id'],)
            )]
            item['product_ids'] = [row['product_id'] for row in self.connection.execute(
                'SELECT product_id FROM product_modifier_groups WHERE group_id=? ORDER BY display_order', (group['id'],)
            )]
            groups.append(item)
        return groups

    def create_product(self, payload, actor):
        name = str(payload.get('name', '')).strip()
        if not name: raise BusinessError('El nombre es obligatorio.')
        station = payload.get('station')
        category = payload.get('category')
        if station not in ('Cocina', 'Barra') or category not in ('plato', 'bebida'):
            raise BusinessError('Categoría o estación inválida.')
        recipe = self._validated_recipe(payload.get('recipe', []))
        active = bool(payload.get('active', False))
        if active and not recipe: raise BusinessError('Un producto activo requiere receta.')
        product_id, moment = _id('PROD'), _now()
        with self.connection:
            self.connection.execute('''INSERT INTO products(id,name,station,category,sale_price,official_base_cost,description,active,available_takeaway,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)''', (product_id, name, station, category, str(_money(payload.get('sale_price'))), '0', str(payload.get('description', '')).strip(), int(active), int(bool(payload.get('available_takeaway', True))), moment, moment))
            if recipe: self._replace_recipe(product_id, recipe, actor, str(payload.get('reason', 'Creación de producto')))
            self._set_product_groups(product_id, payload.get('modifier_group_ids', []))
        return self.products()[next(i for i, item in enumerate(self.products()) if item['id'] == product_id)]

    def update_product(self, product_id, payload, actor):
        product = self._product(product_id)
        allowed = {'name': product['name'], 'description': product['description'] or '', 'station': product['station'], 'category': product['category'], 'sale_price': product['sale_price'], 'active': product['active'], 'available_takeaway': product['available_takeaway']}
        allowed.update({key: payload[key] for key in allowed if key in payload})
        if not str(allowed['name']).strip() or allowed['station'] not in ('Cocina', 'Barra') or allowed['category'] not in ('plato', 'bebida'): raise BusinessError('Datos de producto inválidos.')
        if bool(allowed['active']) and not self._recipe(product_id): raise BusinessError('Un producto activo requiere receta.')
        with self.connection:
            self.connection.execute('''UPDATE products SET name=?,description=?,station=?,category=?,sale_price=?,active=?,available_takeaway=?,updated_at=? WHERE id=?''', (str(allowed['name']).strip(), str(allowed['description']).strip(), allowed['station'], allowed['category'], str(_money(allowed['sale_price'])), int(bool(allowed['active'])), int(bool(allowed['available_takeaway'])), _now(), product_id))
            if 'modifier_group_ids' in payload: self._set_product_groups(product_id, payload['modifier_group_ids'])
        return next(item for item in self.products() if item['id'] == product_id)

    def replace_recipe(self, product_id, recipe, actor, reason='Edición de receta'):
        self._product(product_id); recipe = self._validated_recipe(recipe)
        if not recipe: raise BusinessError('La receta requiere al menos un insumo.')
        with self.connection: self._replace_recipe(product_id, recipe, actor, reason)
        return {'product_id': product_id, 'recipe': recipe, 'cost': str(self._recipe_cost(recipe))}

    def _validated_recipe(self, entries):
        result = {}
        for item in entries:
            ingredient_id = item.get('ingredient_id')
            if not self.connection.execute('SELECT id FROM ingredients WHERE id=?', (ingredient_id,)).fetchone(): raise BusinessError('La receta referencia un insumo inexistente.')
            result[ingredient_id] = result.get(ingredient_id, 0) + _quantity(item.get('quantity'), 'Cantidad de receta')
        return result

    def _replace_recipe(self, product_id, recipe, actor, reason):
        version = self.connection.execute('SELECT COALESCE(MAX(version_number),0)+1 FROM recipe_versions WHERE product_id=?', (product_id,)).fetchone()[0]
        version_id = _id('RV')
        self.connection.execute('INSERT INTO recipe_versions(id,product_id,version_number,reason,actor,created_at) VALUES(?,?,?,?,?,?)', (version_id, product_id, version, reason, actor, _now()))
        self.connection.executemany('INSERT INTO recipe_version_items(recipe_version_id,ingredient_id,quantity) VALUES(?,?,?)', [(version_id, ingredient_id, qty) for ingredient_id, qty in recipe.items()])
        self.connection.execute('DELETE FROM recipes WHERE product_id=?', (product_id,))
        self.connection.executemany('INSERT INTO recipes(product_id,ingredient_id,quantity) VALUES(?,?,?)', [(product_id, ingredient_id, qty) for ingredient_id, qty in recipe.items()])

    def create_modifier_group(self, payload):
        mode = payload.get('selection_mode', 'multiple')
        maximum = payload.get('max_selections')
        if mode not in ('single', 'multiple'): raise BusinessError('Modo de selección inválido.')
        if maximum is not None: maximum = _quantity(maximum, 'Máximo', zero=True)
        minimum = _quantity(payload.get('min_selections', 0), 'Mínimo', zero=True)
        if maximum is not None and minimum > maximum: raise BusinessError('Los límites de selección son incompatibles.')
        group_id, moment = _id('MG'), _now()
        with self.connection: self.connection.execute('INSERT INTO modifier_groups VALUES(?,?,?,?,?,?,?,?,?)', (group_id, str(payload.get('name','')).strip(), mode, int(bool(payload.get('required'))), minimum, maximum, 1, moment, moment))
        return {'id': group_id}

    def create_modifier_option(self, group_id, payload):
        if not self.connection.execute('SELECT id FROM modifier_groups WHERE id=?', (group_id,)).fetchone(): raise BusinessError('Grupo inexistente.')
        option_type = payload.get('option_type', 'selection')
        if option_type not in ('selection','addition','exclusion','instruction'): raise BusinessError('Tipo de opción inválido.')
        adjustment = _money(payload.get('price_adjustment', 0)); adjustments = payload.get('ingredient_adjustments', [])
        option_id = _id('MO')
        with self.connection:
            self.connection.execute('INSERT INTO modifier_options VALUES(?,?,?,?,?,?,?,?)', (option_id, group_id, str(payload.get('name','')).strip(), option_type, str(adjustment), str(payload.get('operational_instruction','')).strip(), 1, _now()))
            for item in adjustments:
                ingredient_id, delta = item.get('ingredient_id'), int(item.get('quantity_delta', 0))
                if delta == 0 or not self.connection.execute('SELECT id FROM ingredients WHERE id=?', (ingredient_id,)).fetchone(): raise BusinessError('Ajuste de ingrediente inválido.')
                self.connection.execute('INSERT INTO modifier_ingredient_adjustments VALUES(?,?,?)', (option_id, ingredient_id, delta))
        return {'id': option_id}

    def _set_product_groups(self, product_id, group_ids):
        self.connection.execute('DELETE FROM product_modifier_groups WHERE product_id=?', (product_id,))
        for index, group_id in enumerate(group_ids):
            if not self.connection.execute('SELECT id FROM modifier_groups WHERE id=? AND active=1', (group_id,)).fetchone(): raise BusinessError('Grupo de personalización inexistente o inactivo.')
            self.connection.execute('INSERT INTO product_modifier_groups VALUES(?,?,?)', (product_id, group_id, index))

    def effective_line(self, product_id, quantity, option_ids=(), note=''):
        product = self._product(product_id, sellable=True); quantity = _quantity(quantity)
        recipe, selected = self._recipe(product_id), list(option_ids)
        permitted = {row['id']: dict(row) for row in self.connection.execute('''SELECT g.* FROM product_modifier_groups pg JOIN modifier_groups g ON g.id=pg.group_id WHERE pg.product_id=? AND g.active=1''', (product_id,))}
        selections = {}
        option_rows = []
        for option_id in selected:
            row = self.connection.execute('SELECT * FROM modifier_options WHERE id=? AND active=1', (option_id,)).fetchone()
            if row is None or row['group_id'] not in permitted: raise BusinessError('Personalización no permitida para este producto.')
            selections.setdefault(row['group_id'], []).append(row); option_rows.append(row)
        for group_id, group in permitted.items():
            count = len(selections.get(group_id, [])); maximum = group['max_selections']
            if (group['required'] and count == 0) or count < group['min_selections'] or (maximum is not None and count > maximum) or (group['selection_mode'] == 'single' and count > 1): raise BusinessError('La selección de personalizaciones no cumple las reglas del producto.')
        adjustment = sum((Decimal(row['price_adjustment']) for row in option_rows), Decimal('0'))
        for row in option_rows:
            for change in self.connection.execute('SELECT ingredient_id,quantity_delta FROM modifier_ingredient_adjustments WHERE option_id=?', (row['id'],)):
                recipe[change['ingredient_id']] = recipe.get(change['ingredient_id'], 0) + int(change['quantity_delta'])
        if any(amount < 0 for amount in recipe.values()): raise BusinessError('La personalización produciría una receta negativa.')
        recipe = {key: value * quantity for key, value in recipe.items() if value}
        price = _money((Decimal(product['sale_price']) + adjustment) * quantity)
        return {'kind': 'product', 'product_id': product_id, 'name': product['name'], 'station': product['station'], 'quantity': quantity, 'unit_sale_price': str(_money(Decimal(product['sale_price']) + adjustment)), 'total': str(price), 'requirements': recipe, 'modifier_ids': [row['id'] for row in option_rows], 'note': str(note).strip(), 'recipe_cost': str(self._recipe_cost({key: value // quantity for key, value in recipe.items()}))}

    def create_promotion(self, payload, actor):
        starts, ends = _dt(payload.get('starts_at')), _dt(payload.get('ends_at'))
        if ends < starts: raise BusinessError('La vigencia es inválida.')
        mode = payload.get('allowed_mode', 'ambas')
        if mode not in ('mesa','para_llevar','ambas'): raise BusinessError('Modalidad promocional inválida.')
        promo_id, code, moment = _id('PROM'), _id('PROM'), _now()
        items = self._promotion_items(payload.get('items', []))
        with self.connection:
            self.connection.execute('INSERT INTO promotions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (promo_id, code, str(payload.get('name','')).strip(), str(payload.get('description','')).strip(), str(_money(payload.get('sale_price'))), starts.isoformat(), ends.isoformat(), payload.get('status','draft'), mode, payload.get('max_sales'), payload.get('max_per_order'), actor, moment, moment))
            self.connection.executemany('INSERT INTO promotion_items VALUES(?,?,?)', [(promo_id, product_id, qty) for product_id, qty in items.items()])
        return {'id': promo_id, 'code': code}

    def _promotion_items(self, entries):
        result = {}
        for item in entries:
            product_id = item.get('product_id'); self._product(product_id, sellable=True)
            result[product_id] = result.get(product_id, 0) + _quantity(item.get('quantity'), 'Cantidad promocional')
        if not result: raise BusinessError('La promoción requiere productos.')
        return result

    def promotion_status(self, promotion, moment=None):
        moment = (moment or datetime.now(LA_PAZ)).astimezone(LA_PAZ)
        if promotion['status'] in ('draft','paused','archived'): return promotion['status']
        if moment < _dt(promotion['starts_at']): return 'programada'
        if moment > _dt(promotion['ends_at']): return 'finalizada'
        if promotion['max_sales'] is not None:
            sold = self.connection.execute('SELECT COUNT(*) FROM order_promotions WHERE promotion_id=?', (promotion['id'],)).fetchone()[0]
            if sold >= promotion['max_sales']: return 'agotada'
        return 'vigente'

    def available_promotions(self, service_mode, moment=None):
        rows = []
        for row in self.connection.execute('SELECT * FROM promotions ORDER BY starts_at,name'):
            status = self.promotion_status(row, moment)
            if status != 'vigente' or row['allowed_mode'] not in ('ambas', service_mode): continue
            items = [dict(item) for item in self.connection.execute('''SELECT pi.product_id,pi.quantity,p.name,p.sale_price FROM promotion_items pi JOIN products p ON p.id=pi.product_id WHERE pi.promotion_id=? AND p.active=1''', (row['id'],))]
            expected = self.connection.execute('SELECT COUNT(*) FROM promotion_items WHERE promotion_id=?', (row['id'],)).fetchone()[0]
            if len(items) != expected: continue
            normal = sum((Decimal(item['sale_price']) * item['quantity'] for item in items), Decimal('0'))
            rows.append({'id': row['id'], 'code': row['code'], 'name': row['name'], 'sale_price': row['sale_price'], 'normal_price': str(_money(normal)), 'savings': str(_money(normal - Decimal(row['sale_price']))), 'items': items, 'status': status})
        return rows

    def expand_promotion(self, promotion_id, service_mode, component_options=None, moment=None):
        promo = self.connection.execute('SELECT * FROM promotions WHERE id=?', (promotion_id,)).fetchone()
        if promo is None or self.promotion_status(promo, moment) != 'vigente' or promo['allowed_mode'] not in ('ambas', service_mode): raise BusinessError('Promoción no disponible.')
        options = component_options or {}
        lines, normal = [], Decimal('0')
        for item in self.connection.execute('SELECT product_id,quantity FROM promotion_items WHERE promotion_id=?', (promotion_id,)):
            for position in range(item['quantity']):
                line = self.effective_line(item['product_id'], 1, options.get(f'{item["product_id"]}:{position}', []))
                lines.append(line); normal += Decimal(line['total'])
        promotional = _money(promo['sale_price'])
        allocated, running = [], Decimal('0')
        for index, line in enumerate(lines):
            part = promotional - running if index == len(lines)-1 else _money(promotional * Decimal(line['total']) / normal) if normal else _money(promotional / len(lines))
            running += part; allocated.append({**line, 'promotion_id': promotion_id, 'allocated_total': str(part)})
        return {'promotion_id': promotion_id, 'code': promo['code'], 'name': promo['name'], 'sale_price': str(promotional), 'components': allocated}
