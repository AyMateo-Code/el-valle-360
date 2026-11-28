import os
import sqlite3
from pathlib import Path

from el_valle.database import connect, initialize
from el_valle.seed import seed_official_data
from el_valle.service import BusinessError, RestaurantService


PROJECT_DIR = Path(__file__).parent
DEFAULT_DATABASE = PROJECT_DIR / 'data' / 'el_valle.db'


def load_configuration():
    mode = os.environ.get('EL_VALLE_MODE', 'demo').strip().lower()
    if mode not in {'demo', 'production'}:
        raise RuntimeError('EL_VALLE_MODE debe ser "demo" o "production".')
    database = Path(os.environ.get('EL_VALLE_DATABASE', str(DEFAULT_DATABASE))).expanduser()
    return {
        'EL_VALLE_MODE': mode,
        'DATABASE': database,
        'ALLOW_SENSITIVE_WRITES': os.environ.get('EL_VALLE_ALLOW_SENSITIVE_WRITES', '').strip().lower() == 'true',
    }


def create_app():
    from flask import Flask, g, jsonify, render_template, request

    application = Flask(__name__)
    application.config.from_mapping(load_configuration())
    connection = connect(application.config['DATABASE'])
    initialize(connection)
    if application.config['EL_VALLE_MODE'] == 'demo':
        seed_official_data(connection)
    connection.close()

    def service():
        if 'database' not in g:
            g.database = connect(application.config['DATABASE'])
        return RestaurantService(g.database)

    @application.teardown_appcontext
    def close_database(_error):
        connection = g.pop('database', None)
        if connection is not None:
            connection.close()

    @application.get('/api/health')
    def health():
        try:
            service().connection.execute('SELECT 1').fetchone()
        except (OSError, sqlite3.Error):
            return jsonify({'status': 'unavailable'}), 503
        return jsonify({'status': 'ok'}), 200

    @application.get('/')
    def home():
        return render_template('index.html', menu=service().menu(), inventory=service().inventory())

    @application.get('/api/inventory')
    def inventory():
        return jsonify(service().inventory())

    @application.get('/api/variances')
    def variances():
        return jsonify(service().variance_candidates())

    @application.get('/api/counts')
    def counts():
        allowed_statuses = {'pendiente_revision', 'revisado', 'conciliado', 'rechazado'}
        allowed_types = {'faltante', 'excedente', 'coincidencia'}
        status = request.args.get('status')
        difference_type = request.args.get('difference_type')
        if status and status not in allowed_statuses:
            return jsonify({'error': 'Estado de conteo inválido.'}), 400
        if difference_type and difference_type not in allowed_types:
            return jsonify({'error': 'Tipo de diferencia inválido.'}), 400
        return jsonify(service().count_records(status, difference_type, request.args.get('ingredient_id')))

    @application.get('/api/counts/<int:count_id>')
    def count_detail(count_id):
        try:
            return jsonify(service().count_detail(count_id))
        except BusinessError as error:
            return jsonify({'error': str(error)}), 404

    @application.get('/api/tickets')
    def tickets():
        return jsonify(service().kitchen_tickets(request.args.get('station')))

    @application.get('/api/capacity/<product_id>')
    def capacity(product_id):
        try:
            return jsonify(service().capacity(product_id))
        except BusinessError as error:
            return jsonify({'error': str(error)}), 404

    @application.get('/api/inventory/<ingredient_id>/movements')
    def movements(ingredient_id):
        return jsonify(service().ingredient_movements(ingredient_id))

    @application.post('/api/orders')
    def order():
        payload = request.get_json(force=True)
        try:
            result = service().place_order(
                payload['visible_number'], payload['service_mode'], payload['items'], payload['idempotency_key'],
                payload.get('table_number'), payload.get('actor', 'mesero'),
            )
        except (BusinessError, KeyError, ValueError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify(result), 201

    @application.post('/api/supplier-prices')
    def supplier_price():
        payload = request.get_json(force=True)
        try:
            service().update_supplier_price(
                payload['ingredient_id'], payload['supplier_id'], payload['unit_cost'],
                payload.get('actor', 'administrador'),
            )
        except (BusinessError, KeyError, ValueError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify({'ok': True, 'ingredient_id': payload['ingredient_id']}), 201

    @application.post('/api/purchases')
    def purchase():
        payload = request.get_json(force=True)
        try:
            result = service().record_purchase(
                payload['ingredient_id'], payload['quantity'], payload['unit_cost'],
                payload['supplier_id'], payload['invoice_number'], payload.get('actor', 'compras'),
            )
        except (BusinessError, KeyError, ValueError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify(result), 201

    @application.post('/api/counts')
    def count():
        payload = request.get_json(force=True)
        try:
            result = service().record_count(payload['ingredient_id'], payload['physical_quantity'], payload.get('counted_by', 'cajero'))
        except (BusinessError, KeyError, ValueError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify(result), 201

    @application.post('/api/counts/<int:count_id>/reconcile')
    def reconcile_count(count_id):
        if not application.config['ALLOW_SENSITIVE_WRITES']:
            return jsonify({'error': 'La conciliación está bloqueada hasta contar con autenticación y permisos reales.'}), 403
        payload = request.get_json(force=True)
        try:
            result = service().reconcile_count(
                count_id, payload['available_approvers'], payload['authorized_by'], payload['reason'],
            )
        except (BusinessError, KeyError, TypeError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify(result), 201

    @application.post('/api/waste')
    def waste():
        payload = request.get_json(force=True)
        try:
            result = service().record_waste(
                payload['ingredient_id'], payload['quantity'], payload['reason'], payload.get('actor', 'cocina')
            )
        except (BusinessError, KeyError, ValueError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify(result), 201

    @application.patch('/api/tickets/<int:ticket_id>')
    def update_ticket(ticket_id):
        payload = request.get_json(force=True)
        try:
            service().update_ticket_status(ticket_id, payload['status'], payload.get('actor', 'cocina'))
        except (BusinessError, KeyError) as error:
            return jsonify({'error': str(error)}), 400
        return '', 204

    @application.post('/api/authorizations')
    def authorize():
        if not application.config['ALLOW_SENSITIVE_WRITES']:
            return jsonify({'error': 'Las autorizaciones están bloqueadas hasta contar con autenticación y permisos reales.'}), 403
        payload = request.get_json(force=True)
        try:
            result = service().authorize_sensitive_action(
                payload['action_type'], payload['reference_id'], payload['available_approvers'],
                payload['authorized_by'], payload['reason'],
            )
        except (BusinessError, KeyError, TypeError) as error:
            return jsonify({'error': str(error)}), 400
        return jsonify(result), 201

    return application


if __name__ == '__main__':
    create_app().run(host='0.0.0.0', port=5000, debug=False)
