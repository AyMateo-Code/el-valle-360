# Estado de ejecución — El Valle 360

Actualizado: 2026-11-28 (hora Bolivia).

## Punto de control Functional Freeze / RC2

- Último SHA publicado de RC2: `7965afd337ae5275747bdccc5d108d8c5cdccb38`.
- RC1 (`61ad25f`) continúa desplegada; RC2 no se aplicó a la base persistente.
- Las migraciones preparadas `006` (sesiones de mesa y conteos ciegos), `007` (catálogo, versiones, modificadores y promociones) y `008` (configuración, calendario y riesgos contextuales) aún requieren la suite completa posterior a `7965afd`, validación en copia de la base y despliegue controlado.
- Verificación remota focalizada sobre `7965afd`: 8/8 aprobadas para catálogo, promociones, mesa pagada aún ocupada, conteo ciego/segundo conteo y contexto local.
- Pendiente crítico para el Functional Freeze: conectar el motor comercial RC2 a un POS común Mesero/Caja (personalizaciones y promociones con consumo efectivo), completar las interfaces CRUD administrativas, y ejecutar/registrar la aceptación integral antes de desplegar.

## Publicación y despliegue

- Último SHA funcional publicado y desplegado: `61ad25f1898fde2b514d51a0409aaf857de3b825`.
- El contenedor del hackathon quedó `running/healthy` tras validar RC1 en una base SQLite desechable.
- La persistencia mantiene las migraciones `001` a `005`; se creó un respaldo SQLite consistente antes del despliegue RC1.

## Módulos terminados y verificados remotamente

- Pedido, comandas por estación e inventario con descuento único.
- Mesas, cuentas y solicitud de cobro.
- Caja: apertura, efectivo/QR/transferencia manual, cambio, idempotencia, liberación de mesa y cierre.
- ADMIN: reportes de ventas/cobros/costos/margen bruto, tablas y gráfico local, filtros por fecha y exportación CSV.
- Caso oficial de 504 Bs, migraciones, Caja, Inteligencia 360 y reportes: 27/27 pruebas remotas aprobadas sobre SQLite desechable.
- Guías de arquitectura, IA, LAN, operación, demo y jurado disponibles en `docs/`.

## Verificaciones pendientes

- Validar visualmente la interfaz ADMIN e Inteligencia 360 desde un navegador con las credenciales de HTTP Basic autorizadas.
- Ejecutar el recorrido completo de los cinco perfiles sobre un entorno desechable desde navegador.
- Completar el CRUD administrativo solicitado para productos, recetas, proveedores y usuarios; no se declara implementado en RC1.
- Antes de etiquetar `v1.0.0-mvp`, validar visualmente los cinco perfiles y decidir si el alcance restante es crítico para la presentación.

## Límites conocidos

- La predicción operativa comunica historial insuficiente en lugar de inventar precisión.
- El escenario sintético es solo de demostración y no escribe sobre la base operativa.
- HTTPS continúa protegido por HTTP Basic; una solicitud sin credenciales recibió `401`, y no se modificó Caddy, Cloudflare, Entradas ni WebMCP.
