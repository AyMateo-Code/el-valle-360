"""Read-only, auditable reporting queries for El Valle 360.

All monetary fields are returned as strings with two decimals.  Reports use
order-item cost snapshots, so a later supplier-price change never rewrites the
cost or gross-margin history of a sale.  Gross margin is explicitly not net
profit: rent, payroll, tax and fixed expenses are outside this MVP ledger.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP


_MONEY = Decimal("0.01")


def _money(value) -> str:
    return str(Decimal(str(value or 0)).quantize(_MONEY, rounding=ROUND_HALF_UP))


def _date(value: str | None, field: str) -> str | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError as exc:
        raise ValueError(f"{field} debe usar formato AAAA-MM-DD.") from exc


def _period(start_date: str | None = None, end_date: str | None = None):
    start, end = _date(start_date, "Fecha inicial"), _date(end_date, "Fecha final")
    if start and end and start > end:
        raise ValueError("La fecha inicial no puede ser posterior a la fecha final.")
    clauses, params = [], []
    if start:
        clauses.append("substr(created_at, 1, 10) >= ?")
        params.append(start)
    if end:
        clauses.append("substr(created_at, 1, 10) <= ?")
        params.append(end)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", tuple(params)


def _rows(connection, query, params=()):
    return [dict(row) for row in connection.execute(query, params)]


def reporting_snapshot(connection, start_date: str | None = None, end_date: str | None = None) -> dict:
    """Return real operational and financial indicators for an optional period.

    Sales come from confirmed orders. Collections come from non-reversed
    payments.  They intentionally use separate fields because an open account
    is a sale that has not yet become a collection.
    """
    order_where, order_params = _period(start_date, end_date)
    payment_where, payment_params = _period(start_date, end_date)
    if payment_where:
        payment_where = payment_where.replace(" WHERE ", " WHERE reversed_at IS NULL AND ", 1)
    else:
        payment_where = " WHERE reversed_at IS NULL"

    sales = connection.execute(
        f"""SELECT COUNT(*) AS orders, COALESCE(SUM(CAST(total AS REAL)), 0) AS sales,
                   COALESCE(AVG(CAST(total AS REAL)), 0) AS average_ticket
            FROM orders{order_where} AND status = 'confirmado'"""
        if order_where else """SELECT COUNT(*) AS orders, COALESCE(SUM(CAST(total AS REAL)), 0) AS sales,
                   COALESCE(AVG(CAST(total AS REAL)), 0) AS average_ticket
            FROM orders WHERE status = 'confirmado'""",
        order_params,
    ).fetchone()
    cost = connection.execute(
        f"""SELECT COALESCE(SUM(CAST(oi.unit_cost_snapshot AS REAL) * oi.quantity), 0) AS cost
            FROM orders o JOIN order_items oi ON oi.order_id = o.id
            {order_where} {'AND' if order_where else 'WHERE'} o.status = 'confirmado'""",
        order_params,
    ).fetchone()[0]
    collected = connection.execute(
        f"SELECT COALESCE(SUM(CAST(amount AS REAL)), 0) FROM payments{payment_where}", payment_params
    ).fetchone()[0]
    pending = connection.execute(
        """SELECT COUNT(*) AS accounts, COALESCE(SUM(CAST(total AS REAL)), 0) AS amount
           FROM (SELECT a.id, COALESCE(SUM(o.total), 0) total FROM accounts a
                 LEFT JOIN orders o ON o.account_id = a.id
                 WHERE a.status = 'pendiente_cobro' GROUP BY a.id)"""
    ).fetchone()
    tables = connection.execute(
        """SELECT SUM(CASE WHEN a.id IS NULL THEN 1 ELSE 0 END) available,
                  SUM(CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END) occupied
           FROM restaurant_tables t LEFT JOIN accounts a ON a.table_id=t.id
             AND a.status IN ('abierta','pendiente_cobro') WHERE t.active=1"""
    ).fetchone()
    cash = connection.execute(
        """SELECT SUM(CASE WHEN status='abierta' THEN 1 ELSE 0 END) open_shifts,
                  SUM(CASE WHEN status='cerrada' THEN 1 ELSE 0 END) closed_shifts
           FROM cash_shifts"""
    ).fetchone()
    sales_total, recipe_cost = Decimal(str(sales['sales'])), Decimal(str(cost))
    gross_margin = sales_total - recipe_cost
    return {
        "period": {"start_date": _date(start_date, "Fecha inicial"), "end_date": _date(end_date, "Fecha final")},
        "sales": _money(sales_total), "orders": int(sales['orders']),
        "average_ticket": _money(sales['average_ticket']), "collected": _money(collected),
        "pending_accounts": int(pending['accounts']), "pending_amount": _money(pending['amount']),
        "ingredient_cost": _money(recipe_cost), "gross_margin": _money(gross_margin),
        "gross_margin_percent": _money((gross_margin / sales_total * 100) if sales_total else 0),
        "tables": {"available": int(tables['available'] or 0), "occupied": int(tables['occupied'] or 0)},
        "cash_shifts": {"open": int(cash['open_shifts'] or 0), "closed": int(cash['closed_shifts'] or 0)},
        "gross_margin_note": "Margen bruto estimado; no incluye gastos fijos, sueldos, impuestos ni utilidad neta.",
    }


def report_details(connection, start_date: str | None = None, end_date: str | None = None) -> dict:
    """Detailed rows for tables, charts made with local SVG, and CSV export."""
    where, params = _period(start_date, end_date)
    order_filter = where.replace("created_at", "o.created_at")
    payment_filter = where.replace("created_at", "p.created_at")
    movement_filter = where.replace("created_at", "m.created_at")
    count_filter = where.replace("created_at", "c.counted_at")
    shift_filter = where.replace("created_at", "s.opened_at")
    product_rows = _rows(connection, f"""SELECT p.id, p.name, p.category, SUM(oi.quantity) quantity,
        SUM(CAST(oi.unit_sale_price AS REAL) * oi.quantity) sales,
        SUM(CAST(oi.unit_cost_snapshot AS REAL) * oi.quantity) cost
        FROM orders o JOIN order_items oi ON oi.order_id=o.id JOIN products p ON p.id=oi.product_id
        {order_filter} {'AND' if order_filter else 'WHERE'} o.status='confirmado'
        GROUP BY p.id ORDER BY sales DESC, p.name""", params)
    for row in product_rows:
        row['sales'], row['cost'] = _money(row['sales']), _money(row['cost'])
        row['gross_margin'] = _money(Decimal(row['sales']) - Decimal(row['cost']))
    category_rows = _rows(connection, f"""SELECT p.category, SUM(oi.quantity) quantity,
        SUM(CAST(oi.unit_sale_price AS REAL) * oi.quantity) sales
        FROM orders o JOIN order_items oi ON oi.order_id=o.id JOIN products p ON p.id=oi.product_id
        {order_filter} {'AND' if order_filter else 'WHERE'} o.status='confirmado'
        GROUP BY p.category ORDER BY sales DESC""", params)
    payments = _rows(connection, f"""SELECT p.method, COUNT(*) transactions,
        COALESCE(SUM(CAST(p.amount AS REAL)), 0) amount FROM payments p
        {payment_filter} {'AND' if payment_filter else 'WHERE'} p.reversed_at IS NULL
        GROUP BY p.method ORDER BY p.method""", params)
    daily = _rows(connection, f"""SELECT substr(o.created_at,1,10) day, COUNT(*) orders,
        COALESCE(SUM(CAST(o.total AS REAL)),0) sales FROM orders o
        {order_filter} {'AND' if order_filter else 'WHERE'} o.status='confirmado'
        GROUP BY day ORDER BY day""", params)
    waste = _rows(connection, f"""SELECT i.name ingredient, i.unit, -m.quantity_delta quantity,
        CAST(i.unit_cost AS REAL) * -m.quantity_delta impact, m.reason, m.actor, m.created_at
        FROM inventory_movements m JOIN ingredients i ON i.id=m.ingredient_id
        {movement_filter} {'AND' if movement_filter else 'WHERE'} m.movement_type='merma' ORDER BY m.created_at DESC""", params)
    variances = _rows(connection, f"""SELECT c.id, i.name ingredient, c.expected_quantity, c.physical_quantity,
        c.physical_quantity-c.expected_quantity difference, ABS(c.physical_quantity-c.expected_quantity) * CAST(i.unit_cost AS REAL) impact,
        c.status, c.counted_at FROM counts c JOIN ingredients i ON i.id=c.ingredient_id
        {count_filter} ORDER BY c.counted_at DESC""", params)
    closures = _rows(connection, f"""SELECT s.id, s.cashier_username, s.opening_cash, s.opened_at, s.closed_at, s.counted_cash, s.closing_note, s.status
        FROM cash_shifts s {shift_filter} ORDER BY s.opened_at DESC""", params)
    for rows, keys in ((category_rows, ('sales',)), (payments, ('amount',)), (daily, ('sales',)), (waste, ('impact',)), (variances, ('impact',))):
        for row in rows:
            for key in keys:
                row[key] = _money(row[key])
    return {"products": product_rows, "categories": category_rows, "payments": payments, "daily_sales": daily,
            "waste": waste, "variances": variances, "cash_closures": closures}
