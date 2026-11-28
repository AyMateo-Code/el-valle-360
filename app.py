import os
import sqlite3
from functools import wraps
from pathlib import Path

from el_valle.auth import authenticate, configure_demo_users, create_session, current_session, revoke_session
from el_valle.database import connect, initialize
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
    from flask import Flask, g, jsonify, redirect, render_template, request, session, url_for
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
