# Estado de ejecución — El Valle 360

Actualizado: 2026-11-28 (hora Bolivia).

## Publicación y despliegue

- Último SHA publicado antes de esta integración: `bdecd8e8e80b41fe7dc8f805020d0b904f8c06e2`.
- SHA desplegado: `bdecd8e8e80b41fe7dc8f805020d0b904f8c06e2`.
- El contenedor del hackathon quedó `running/healthy` tras validar Caja en una base SQLite desechable.
- La persistencia recibió las migraciones `001` a `005`; se creó un respaldo consistente antes del despliegue de Caja.

## Módulos terminados y verificados remotamente

- Pedido, comandas por estación e inventario con descuento único.
- Mesas, cuentas y solicitud de cobro.
- Caja: apertura, efectivo/QR/transferencia manual, cambio, idempotencia, liberación de mesa y cierre.
- Caso oficial de 504 Bs conservado en la suite previa.

## Cambios pendientes de publicar

- Corrección de rechazo para pagos a cuentas inexistentes o ya cerradas.
- Cobertura focalizada de Caja.
- Inteligencia 360 administrativa: alertas explicables, demanda base, compras sugeridas, simulador de rentabilidad y escenario sintético aislado con Isolation Forest y regresión local cuando hay historial suficiente.

## Verificaciones pendientes

- Ejecutar la suite completa sobre una SQLite desechable en el servidor para la próxima revisión candidata.
- Validar el acceso ADMIN y la interfaz Inteligencia 360 desde el dominio protegido.
- Desplegar solo si esas pruebas pasan, con respaldo consistente previo de SQLite.

## Límites conocidos

- La predicción operativa comunica historial insuficiente en lugar de inventar precisión.
- El escenario sintético es solo de demostración y no escribe sobre la base operativa.
- HTTP Basic permanece como protección externa temporal; no se modificó Caddy, Cloudflare, Entradas ni WebMCP.
