# Estado de ejecución — El Valle 360

Actualizado: 2026-11-28 (hora Bolivia).

## Publicación y despliegue

- Último SHA funcional publicado y desplegado: `d230a14272727692a72de5f099732624a42f467c`.
- El contenedor del hackathon quedó `running/healthy` tras validar la revisión candidata en una base SQLite desechable.
- La persistencia recibió las migraciones `001` a `005`; se creó un respaldo consistente antes del despliegue de Caja.

## Módulos terminados y verificados remotamente

- Pedido, comandas por estación e inventario con descuento único.
- Mesas, cuentas y solicitud de cobro.
- Caja: apertura, efectivo/QR/transferencia manual, cambio, idempotencia, liberación de mesa y cierre.
- Caso oficial de 504 Bs, migraciones, Caja e Inteligencia 360: 23/23 pruebas remotas aprobadas sobre SQLite desechable.

## Verificaciones pendientes

- Validar visualmente la interfaz ADMIN e Inteligencia 360 desde un navegador con las credenciales de HTTP Basic autorizadas.
- Ejecutar el recorrido completo de los cinco perfiles sobre un entorno desechable desde navegador.

## Límites conocidos

- La predicción operativa comunica historial insuficiente en lugar de inventar precisión.
- El escenario sintético es solo de demostración y no escribe sobre la base operativa.
- HTTPS continúa protegido por HTTP Basic; una solicitud sin credenciales recibió `401`, y no se modificó Caddy, Cloudflare, Entradas ni WebMCP.
