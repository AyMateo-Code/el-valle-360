# Preguntas y respuestas para el jurado

## ¿Dónde está la inteligencia artificial?

En Inteligencia 360: reglas explicables para inventario y conteos; Isolation Forest local para señales inusuales del escenario con historial suficiente; y regresión temporal local comparada contra un promedio móvil.

## ¿Cómo aprende?

No envía información a servicios externos. Agrega ventas por día desde SQLite. Para el demo usa un escenario sintético reproducible; para operación, el modelo solo se usa cuando hay suficientes observaciones.

## ¿Qué pasa con poco historial?

No inventa una predicción precisa. Indica historial insuficiente y usa un baseline simple o muestra su limitación.

## ¿Cómo evita descontar inventario dos veces?

El pedido usa una clave de idempotencia y una transacción SQLite. Las actualizaciones de comandas y el cobro no vuelven a consumir ingredientes.

## ¿Cómo detecta una diferencia?

Compara stock teórico con conteo físico, calcula cantidad y valor económico, conserva movimientos/evidencia y recomienda revisión. No atribuye culpabilidad automáticamente.

## ¿Cómo calcula una compra inteligente?

Convierte demanda estimada en ingredientes mediante las recetas, considera stock actual y mínimo, y entrega cantidad/costo sugeridos. No registra compras por sí sola.

## ¿Cómo funciona sin internet?

El núcleo puede operar en una LAN con servidor local, SQLite y recursos locales. Si el cliente pierde conexión con el servidor, no hay modo offline de cliente implementado; se requiere registro manual y conciliación posterior.

## ¿Cómo protege datos?

Sesiones, CSRF, RBAC de backend y separación por estación. La demo pública permanece detrás de HTTP Basic. Las cuentas demo débiles solo son apropiadas dentro de ese aislamiento.

## ¿Qué lo diferencia de un POS convencional?

Conecta venta, receta, inventario físico, merma, conciliación y recomendaciones explicables. El foco no es solo cobrar: es entender por qué cambia el inventario y qué decisión tomar.

## ¿Cuáles son sus límites actuales?

No hay confirmación bancaria, operación de cliente completamente offline, validación física LAN en restaurante ni reportes/CSV completos confirmados para esta revisión. El escenario sintético no se debe interpretar como histórico real.
