"""Local, explainable Intelligence 360 calculations; never mutate restaurant data."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


def _money(value):
    return str(Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def inventory_alerts(connection):
    """Deterministic alerts only; each result describes its observed evidence."""
    alerts = []
    for row in connection.execute('SELECT id, name, unit, stock_quantity, minimum_quantity, unit_cost FROM ingredients'):
        if row['stock_quantity'] <= row['minimum_quantity']:
            gap = row['minimum_quantity'] - row['stock_quantity']
            alerts.append({'kind': 'stock_minimo', 'severity': 'alta', 'subject': row['name'], 'observed': row['stock_quantity'], 'expected': row['minimum_quantity'], 'impact': _money(Decimal(gap) * Decimal(row['unit_cost'])), 'method': 'regla: stock <= mínimo', 'recommendation': 'Revisar consumo y preparar una compra antes de agotarse.'})
    for row in connection.execute("""SELECT c.id, i.name, i.unit_cost, c.expected_quantity, c.physical_quantity
        FROM counts c JOIN ingredients i ON i.id=c.ingredient_id WHERE c.status='pendiente_revision'"""):
        difference = row['physical_quantity'] - row['expected_quantity']
        if difference:
            alerts.append({'kind': 'diferencia_inventario', 'severity': 'alta' if difference < 0 else 'media', 'subject': row['name'], 'observed': row['physical_quantity'], 'expected': row['expected_quantity'], 'impact': _money(abs(Decimal(difference)) * Decimal(row['unit_cost'])), 'method': 'regla: conteo físico vs teórico', 'recommendation': 'Revisar movimientos y realizar un nuevo conteo antes de ajustar.'})
    return alerts


def demand_baseline(connection, horizon_days=1):
    """Daily mean baseline; explicitly reports insufficient history rather than fake ML."""
    rows = connection.execute("""SELECT oi.product_id, p.name, substr(o.created_at,1,10) day, SUM(oi.quantity) quantity
        FROM orders o JOIN order_items oi ON oi.order_id=o.id JOIN products p ON p.id=oi.product_id
        WHERE o.status='confirmado' GROUP BY oi.product_id, day ORDER BY day""").fetchall()
    by_product = defaultdict(list)
    for row in rows: by_product[row['product_id']].append(int(row['quantity']))
    results = []
    for product in connection.execute('SELECT id, name FROM products ORDER BY id'):
        series = by_product[product['id']]
        average = Decimal(sum(series)) / len(series) if series else Decimal('0')
        results.append({'product_id': product['id'], 'product': product['name'], 'horizon_days': horizon_days, 'estimated_quantity': int((average * horizon_days).quantize(Decimal('1'), rounding=ROUND_HALF_UP)), 'history_days': len(series), 'method': 'promedio diario observado' if len(series) >= 7 else 'estimación inicial: historial insuficiente', 'limitations': None if len(series) >= 7 else 'Se requieren al menos 7 días observados para una predicción base.'})
    return results


def purchase_recommendations(connection, horizon_days=1):
    forecasts = {row['product_id']: row['estimated_quantity'] for row in demand_baseline(connection, horizon_days)}
    required = defaultdict(int)
    for row in connection.execute('SELECT product_id, ingredient_id, quantity FROM recipes'):
        required[row['ingredient_id']] += int(row['quantity']) * forecasts.get(row['product_id'], 0)
    result = []
    for item in connection.execute('SELECT id, name, unit, stock_quantity, minimum_quantity, unit_cost FROM ingredients ORDER BY name'):
        suggested = max(0, required[item['id']] + item['minimum_quantity'] - item['stock_quantity'])
        if suggested:
            result.append({'ingredient_id': item['id'], 'ingredient': item['name'], 'unit': item['unit'], 'stock': item['stock_quantity'], 'forecast_consumption': required[item['id']], 'suggested_quantity': suggested, 'estimated_cost': _money(Decimal(suggested) * Decimal(item['unit_cost'])), 'urgency': 'alta' if item['stock_quantity'] <= item['minimum_quantity'] else 'media', 'method': 'receta × demanda base + stock mínimo'})
    return result


def profitability_simulation(connection, product_id, ingredient_id=None, simulated_unit_cost=None, simulated_sale_price=None, target_margin=None):
    product = connection.execute('SELECT name, sale_price FROM products WHERE id=?', (product_id,)).fetchone()
    if product is None: raise ValueError('Producto inexistente.')
    cost = Decimal('0')
    for row in connection.execute('SELECT r.ingredient_id, r.quantity, i.unit_cost FROM recipes r JOIN ingredients i ON i.id=r.ingredient_id WHERE r.product_id=?', (product_id,)):
        unit = Decimal(str(simulated_unit_cost)) if ingredient_id == row['ingredient_id'] and simulated_unit_cost is not None else Decimal(row['unit_cost'])
        cost += unit * row['quantity']
    sale = Decimal(str(simulated_sale_price)) if simulated_sale_price is not None else Decimal(product['sale_price'])
    margin = sale - cost
    answer = {'product': product['name'], 'sale_price': _money(sale), 'recipe_cost': _money(cost), 'gross_margin': _money(margin), 'gross_margin_percent': _money((margin / sale * 100) if sale else 0), 'method': 'simulación local; no modifica recetas ni precios'}
    if target_margin is not None:
        target = Decimal(str(target_margin)) / 100
        answer['sale_price_for_target_margin'] = _money(cost / (1 - target)) if target < 1 else None
    return answer
