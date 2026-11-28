import csv
import os
import sqlite3
from io import StringIO
from functools import wraps
from pathlib import Path

from el_valle.auth import authenticate, configure_demo_users, create_session, current_session, revoke_session
from el_valle.database import connect, initialize
from el_valle.intelligence import demand_baseline, inventory_alerts, profitability_simulation, purchase_recommendations
from el_valle.intelligence_ml import synthetic_intelligence_demo
from el_valle.reporting import report_details, reporting_snapshot
from el_valle.seed import seed_demo_tables, seed_official_data
from el_valle.service import BusinessError, RestaurantService

PROJECT_DIR = Path(__file__).parent
DEFAULT_DATABASE = PROJECT_DIR / 'data' / 'el_valle.db'


def load_configuration():
    mode = os.environ.get('EL_VALLE_MODE', 'demo').strip().lower()
    if mode not in {'demo', 'production'}:
        raise RuntimeError('EL_VALLE_MODE debe ser "demo" o "production".')
    secret = os.environ.get('EL_VALLE_SESSION_SECRET')
    if not secret:
        raise RuntimeError('EL_VALLE_SESSION_SECRET es obligatorio.')
    return {'EL_VALLE_MODE': mode, 'DATABASE': Path(os.environ.get('EL_VALLE_DATABASE', str(DEFAULT_DATABASE))).expanduser(), 'SECRET_KEY': secret, 'SESSION_COOKIE_SECURE': os.environ.get('EL_VALLE_COOKIE_SECURE', 'true').lower() == 'true'}


def create_app(configuration=None):
    from flask import Flask, Response, g, jsonify, redirect, render_template, request, session, url_for
    application = Flask(__name__)
    application.config.from_mapping(load_configuration())
    if configuration: application.config.update(configuration)
    application.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
    connection = connect(application.config['DATABASE']); initialize(connection)
    if application.config['EL_VALLE_MODE'] == 'demo':
        seed_official_data(connection); seed_demo_tables(connection); configure_demo_users(connection)
    connection.close()

    def service():
        if 'database' not in g: g.database = connect(application.config['DATABASE'])
        return RestaurantService(g.database)

    @application.teardown_appcontext
    def close_database(_error):
        database = g.pop('database', None)
        if database is not None: database.close()

    @application.before_request
    def identify_user(): g.user = current_session(service().connection, session.get('session_token'))

    def error(message, status): return jsonify({'error': message}), status
    def require(*roles):
        def decorator(function):
            @wraps(function)
            def wrapped(*args, **kwargs):
                if not g.user: return error('Autenticación requerida.', 401)
                if g.user['role'] not in roles: return error('No tienes permiso para esta operación.', 403)
                return function(*args, **kwargs)
            return wrapped
        return decorator
    def csrf(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            if not g.user: return error('Autenticación requerida.', 401)
            if request.headers.get('X-CSRF-Token', request.form.get('csrf_token')) != g.user['csrf_token']: return error('Token CSRF inválido.', 403)
            return function(*args, **kwargs)
        return wrapped

    @application.get('/login')
    def login_page():
        return redirect(url_for('home')) if g.user else render_template('login.html')

    @application.post('/login')
    def login():
        user = authenticate(service().connection, request.form.get('username'), request.form.get('password'), request.remote_addr or '')
        if not user: return render_template('login.html', error='Credenciales inválidas o intentos temporalmente bloqueados.'), 401
        raw, _ = create_session(service().connection, user['id']); session.clear(); session['session_token'] = raw
        return redirect(url_for('home'))

    @application.post('/logout')
    @csrf
    def logout():
        revoke_session(service().connection, session.get('session_token')); session.clear(); return redirect(url_for('login_page'))

    @application.get('/')
    def home():
        if not g.user: return redirect(url_for('login_page'))
        if g.user['role'] == 'ADMIN': return render_template('index.html', menu=service().menu(), inventory=service().inventory(), user=g.user)
        return render_template('role.html', user=g.user, menu=service().menu(include_costs=False))

    @application.get('/api/health')
    def health():
        try: service().connection.execute('SELECT 1').fetchone()
        except (OSError, sqlite3.Error): return jsonify({'status': 'unavailable'}), 503
        return jsonify({'status': 'ok'})

    @application.get('/api/session')
    @require('ADMIN', 'WAITER', 'KITCHEN', 'BAR', 'CASHIER')
    def session_info(): return jsonify({'username': g.user['username'], 'role': g.user['role'], 'csrf_token': g.user['csrf_token']})

    @application.get('/api/menu')
    @require('ADMIN', 'WAITER')
    def menu(): return jsonify(service().menu(include_costs=g.user['role'] == 'ADMIN'))

    @application.get('/api/inventory')
    @require('ADMIN', 'KITCHEN', 'BAR')
    def inventory():
        items = service().inventory()
        if g.user['role'] != 'ADMIN': items = [{key: item[key] for key in ('id', 'name', 'unit', 'stock_quantity', 'minimum_quantity')} for item in items]
        return jsonify(items)

    @application.get('/api/variances')
    @require('ADMIN')
    def variances(): return jsonify(service().variance_candidates())

    def report_period():
        return request.args.get('start_date'), request.args.get('end_date')

    @application.get('/api/reports/summary')
    @require('ADMIN')
    def reports_summary():
        try:
            start_date, end_date = report_period()
            return jsonify(reporting_snapshot(service().connection, start_date, end_date))
        except ValueError as exc:
            return error(str(exc), 400)

    @application.get('/api/reports/details')
    @require('ADMIN')
    def reports_details():
        try:
            start_date, end_date = report_period()
            return jsonify(report_details(service().connection, start_date, end_date))
        except ValueError as exc:
            return error(str(exc), 400)

    @application.get('/api/reports/export.csv')
    @require('ADMIN')
    def reports_csv():
        try:
            start_date, end_date = report_period()
            summary = reporting_snapshot(service().connection, start_date, end_date)
            details = report_details(service().connection, start_date, end_date)
        except ValueError as exc:
            return error(str(exc), 400)
        stream = StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(['El Valle 360 — reporte operativo'])
        writer.writerow(['fecha_inicial', summary['period']['start_date'] or 'sin filtro'])
        writer.writerow(['fecha_final', summary['period']['end_date'] or 'sin filtro'])
        writer.writerow([])
        writer.writerow(['indicador', 'valor'])
        for key in ('sales', 'collected', 'pending_amount', 'orders', 'average_ticket', 'ingredient_cost', 'gross_margin', 'gross_margin_percent'):
            writer.writerow([key, summary[key]])
        for title, rows in (('productos', details['products']), ('pagos_por_metodo', details['payments']), ('ventas_diarias', details['daily_sales']), ('mermas', details['waste']), ('diferencias', details['variances']), ('cierres_caja', details['cash_closures'])):
            writer.writerow([]); writer.writerow([title])
            if rows:
                writer.writerow(rows[0].keys())
                writer.writerows(row.values() for row in rows)
            else:
                writer.writerow(['sin datos'])
        return Response(stream.getvalue(), mimetype='text/csv; charset=utf-8', headers={'Content-Disposition': 'attachment; filename=el-valle-360-reporte.csv'})

    def intelligence_horizon():
        horizon = request.args.get('horizon', default=7, type=int)
        if horizon not in {1, 7, 30}:
            raise ValueError('El horizonte debe ser 1, 7 o 30 días.')
        return horizon

    @application.get('/api/intelligence/alerts')
    @require('ADMIN')
    def intelligence_alerts():
        return jsonify({'alerts': inventory_alerts(service().connection), 'method': 'Reglas deterministas explicables.', 'writes_data': False})

    @application.get('/api/intelligence/demand')
    @require('ADMIN')
    def intelligence_demand():
        try:
            horizon = intelligence_horizon()
        except ValueError as exc:
            return error(str(exc), 400)
        return jsonify({'horizon_days': horizon, 'forecasts': demand_baseline(service().connection, horizon), 'writes_data': False})

    @application.get('/api/intelligence/purchases')
    @require('ADMIN')
    def intelligence_purchases():
        try:
            horizon = intelligence_horizon()
        except ValueError as exc:
            return error(str(exc), 400)
        return jsonify({'horizon_days': horizon, 'recommendations': purchase_recommendations(service().connection, horizon), 'writes_data': False})

    @application.get('/api/intelligence/profitability')
    @require('ADMIN')
    def intelligence_profitability():
        try:
            product_id = request.args.get('product_id', '').strip()
            if not product_id:
                raise ValueError('Selecciona un producto.')
            ingredient_id = request.args.get('ingredient_id', '').strip() or None
            unit_cost = request.args.get('simulated_unit_cost', default=None, type=float)
            sale_price = request.args.get('simulated_sale_price', default=None, type=float)
            target_margin = request.args.get('target_margin', default=None, type=float)
            if unit_cost is not None and not ingredient_id:
                raise ValueError('Selecciona el insumo al simular un costo unitario.')
            if (unit_cost is not None and unit_cost < 0) or (sale_price is not None and sale_price < 0):
                raise ValueError('El costo y el precio simulado no pueden ser negativos.')
            if target_margin is not None and not 0 <= target_margin < 100:
                raise ValueError('El margen objetivo debe estar entre 0 y 99,99.')
            result = profitability_simulation(service().connection, product_id, ingredient_id, unit_cost, sale_price, target_margin)
        except (ValueError, ArithmeticError) as exc:
            return error(str(exc), 400)
        return jsonify({**result, 'writes_data': False})

    @application.get('/api/intelligence/synthetic-demo')
    @require('ADMIN')
    def intelligence_synthetic_demo():
        days = request.args.get('days', default=90, type=int)
        if days not in {30, 60, 90}:
            return error('El escenario sintético admite 30, 60 o 90 días.', 400)
        return jsonify(synthetic_intelligence_demo(days=days))

    @application.get('/api/counts')
    @require('ADMIN')
    def counts(): return jsonify(service().count_records(request.args.get('status'), request.args.get('difference_type'), request.args.get('ingredient_id')))

    @application.get('/api/counts/<int:count_id>')
    @require('ADMIN')
    def count_detail(count_id):
        try: return jsonify(service().count_detail(count_id))
        except BusinessError as exc: return error(str(exc), 404)

    @application.get('/api/tickets')
    @require('ADMIN', 'KITCHEN', 'BAR')
    def tickets():
        forced = {'KITCHEN': 'Cocina', 'BAR': 'Barra'}.get(g.user['role']); station = request.args.get('station')
        if forced and station not in (None, '', forced): return error('La estación solicitada no está autorizada.', 403)
        return jsonify(service().kitchen_tickets(forced or station))

    @application.get('/api/tables')
    @require('ADMIN', 'WAITER')
    def tables(): return jsonify(service().tables())

    @application.post('/api/accounts')
    @require('ADMIN', 'WAITER')
    @csrf
    def open_account():
        payload = request.get_json(force=True)
        try: result = service().open_account(payload['service_mode'], g.user['username'], payload.get('table_id'))
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.get('/api/accounts')
    @require('ADMIN', 'WAITER', 'CASHIER')
    def accounts(): return jsonify(service().accounts(g.user['username'] if g.user['role'] == 'WAITER' else None))

    @application.post('/api/cash-shifts')
    @require('CASHIER')
    @csrf
    def open_cash_shift():
        payload = request.get_json(force=True)
        try: result = service().open_cash_shift(g.user['username'], payload['opening_cash'])
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.get('/api/cashier/accounts')
    @require('CASHIER')
    def cashier_accounts(): return jsonify(service().pending_accounts())

    @application.post('/api/payments')
    @require('CASHIER')
    @csrf
    def payment():
        payload = request.get_json(force=True)
        try: result = service().record_payment(payload['account_id'], payload['shift_id'], payload['method'], payload['received_amount'], payload['idempotency_key'], g.user['username'])
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.post('/api/cash-shifts/<shift_id>/close')
    @require('CASHIER')
    @csrf
    def close_cash_shift(shift_id):
        payload = request.get_json(force=True)
        try: result = service().close_cash_shift(shift_id, g.user['username'], payload['counted_cash'], payload.get('note', ''))
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.post('/api/accounts/<account_id>/request-payment')
    @require('WAITER')
    @csrf
    def request_payment(account_id):
        try: service().request_payment(account_id, g.user['username'])
        except BusinessError as exc: return error(str(exc), 400)
        return '', 204

    @application.post('/api/orders')
    @require('ADMIN', 'WAITER')
    @csrf
    def order():
        payload = request.get_json(force=True)
        try: result = service().place_order(payload['visible_number'], payload['service_mode'], payload['items'], payload['idempotency_key'], payload.get('table_number'), g.user['username'], payload.get('account_id'), payload.get('note'))
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.post('/api/supplier-prices')
    @require('ADMIN')
    @csrf
    def supplier_price():
        payload = request.get_json(force=True)
        try: service().update_supplier_price(payload['ingredient_id'], payload['supplier_id'], payload['unit_cost'], g.user['username'])
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify({'ok': True}), 201

    @application.post('/api/purchases')
    @require('ADMIN')
    @csrf
    def purchase():
        payload = request.get_json(force=True)
        try: result = service().record_purchase(payload['ingredient_id'], payload['quantity'], payload['unit_cost'], payload['supplier_id'], payload['invoice_number'], g.user['username'])
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.post('/api/counts')
    @require('ADMIN', 'KITCHEN', 'BAR')
    @csrf
    def count():
        payload = request.get_json(force=True)
        try: result = service().record_count(payload['ingredient_id'], payload['physical_quantity'], g.user['username'])
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.post('/api/counts/<int:count_id>/reconcile')
    @require('ADMIN')
    @csrf
    def reconcile_count(count_id):
        payload = request.get_json(force=True)
        try: result = service().reconcile_count(count_id, g.user['username'], payload['reason'])
        except (BusinessError, KeyError, TypeError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.post('/api/waste')
    @require('ADMIN', 'KITCHEN', 'BAR')
    @csrf
    def waste():
        payload = request.get_json(force=True)
        try: result = service().record_waste(payload['ingredient_id'], payload['quantity'], payload['reason'], g.user['username'])
        except (BusinessError, KeyError, ValueError) as exc: return error(str(exc), 400)
        return jsonify(result), 201

    @application.patch('/api/tickets/<int:ticket_id>')
    @require('ADMIN', 'KITCHEN', 'BAR')
    @csrf
    def update_ticket(ticket_id):
        payload = request.get_json(force=True); ticket = service().connection.execute('SELECT station FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
        forced = {'KITCHEN': 'Cocina', 'BAR': 'Barra'}.get(g.user['role'])
        if ticket is None: return error('Comanda inexistente.', 404)
        if forced and ticket['station'] != forced: return error('No puedes modificar otra estación.', 403)
        try: service().update_ticket_status(ticket_id, payload['status'], g.user['username'])
        except (BusinessError, KeyError) as exc: return error(str(exc), 400)
        return '', 204
    return application


if __name__ == '__main__': create_app().run(host='0.0.0.0', port=5000, debug=False)
