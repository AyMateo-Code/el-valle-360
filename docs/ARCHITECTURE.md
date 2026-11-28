# Arquitectura de El Valle 360

## Alcance actual

El Valle 360 es una aplicación única para la operación de un restaurante. El servidor Flask aplica sesiones, CSRF y RBAC; SQLite es la única autoridad de datos. No utiliza servicios de IA externos ni CDN para sus funciones de negocio.

```mermaid
flowchart LR
  A[Mesero] -->|HTTPS/LAN| F[Flask + Waitress]
  K[Cocina] --> F
  B[Barra] --> F
  C[Caja] --> F
  D[Administrador] --> F
  F --> S[RestaurantService]
  F --> I[Intelligence 360]
  S --> DB[(SQLite + WAL)]
  I --> DB
  I --> ML[scikit-learn local]
```

## Capas

- `app.py`: rutas Flask, autenticación, autorización, CSRF y composición de servicios.
- `el_valle/database.py`: conexión SQLite y migraciones numeradas.
- `el_valle/service.py`: reglas transaccionales de pedidos, inventario, cuentas, pagos, conteos y conciliación.
- `el_valle/intelligence.py`: reglas explicables de inventario, demanda base, compras y rentabilidad.
- `el_valle/intelligence_ml.py`: escenario sintético aislado, Isolation Forest y comparación temporal local.
- `templates/` y `static/`: Jinja, CSS y JavaScript nativo sin dependencias de interfaz externas.

## Modelo de datos operativo

```mermaid
erDiagram
  PRODUCTS ||--o{ RECIPES : define
  INGREDIENTS ||--o{ RECIPES : compone
  ACCOUNTS ||--o{ ORDERS : agrupa
  ORDERS ||--o{ ORDER_ITEMS : contiene
  ORDERS ||--o{ TICKETS : genera
  INGREDIENTS ||--o{ INVENTORY_MOVEMENTS : registra
  INGREDIENTS ||--o{ COUNTS : compara
  ACCOUNTS ||--o{ PAYMENTS : cobra
  CASH_SHIFTS ||--o{ PAYMENTS : registra
  RESTAURANT_TABLES ||--o{ ACCOUNTS : atiende
```

## Integridad y operación

La confirmación de pedido abre una transacción SQLite inmediata, valida existencias, registra líneas y comandas, y descuenta ingredientes una sola vez. Cambiar una comanda no vuelve a descontar. Los pagos también son transaccionales e idempotentes; el estado pagado libera la mesa al dejar de existir una cuenta abierta o pendiente. Conteos y conciliaciones mantienen evidencia y bloquean conteos heredados sin snapshot.

## Despliegue

Docker Compose ejecuta Waitress y persiste SQLite en un volumen exclusivo. Caddy actúa como proxy HTTPS de infraestructura compartida y HTTP Basic continúa como protección temporal externa. Ningún componente de Entradas de AI Mateo ni WebMCP forma parte de esta arquitectura.

## Estado verificable

El SHA desplegado documentado es `d230a14`; migraciones `001`–`005` y healthcheck estaban saludables en la última verificación remota. La validación física de una LAN de restaurante continúa pendiente.
