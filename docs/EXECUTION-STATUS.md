# Estado de ejecución — El Valle 360

Actualizado: 2026-11-28 (hora Bolivia).

## Punto de control RC2 desplegado / RC3 visual

- Último SHA publicado y desplegado: `9d4777b582493216abcec662c87006b6a4de84b8`.
- RC2 fue validado en el servidor sobre SQLite desechable: 38/38 pruebas aprobadas.
- Antes del despliegue se creó un respaldo SQLite consistente y las migraciones `006` a `009` se validaron en una copia; la persistencia activa registra `001` a `009`.
- El motor de pedido ya aplica personalizaciones y promociones desde backend, con snapshots, consumo único, idempotencia y comandas por estación; el pago sigue sin liberar físicamente la mesa.
- El contenedor `el-valle-360-app-1` respondió `healthy` y `/api/health` devolvió `{"status":"ok"}`. HTTPS continúa protegido por HTTP Basic; no se modificó Caddy ni Cloudflare.
- RC3 está en curso: las referencias visuales sustituyen la presentación, no las reglas comerciales ni los datos reales.

## Publicación y despliegue

- Último SHA funcional publicado y desplegado: `9d4777b582493216abcec662c87006b6a4de84b8`.
- El contenedor del hackathon quedó `running/healthy` tras validar RC2 en una base SQLite desechable.
- La persistencia mantiene las migraciones `001` a `009`; se creó un respaldo SQLite consistente antes del despliegue RC2.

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
