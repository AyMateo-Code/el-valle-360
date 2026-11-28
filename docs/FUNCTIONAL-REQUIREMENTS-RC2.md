# Requisitos funcionales RC2

Este documento convierte los requisitos RC2 recibidos en criterios de implementación y prueba. Cuando contradice una regla anterior, prevalece RC2.

| Grupo | Regla verificable | Estado inicial RC2 |
| --- | --- | --- |
| RF-01 | Mesa/para llevar es el identificador operativo; pedido técnico permanece único y trazable. | Pendiente |
| RF-02 | Pago y ocupación física de mesa son estados independientes; liberar requiere cierre válido. | Pendiente |
| RF-03 | Modificadores por línea conservan precio, receta efectiva, observación y snapshot. | Pendiente |
| RF-04 | ADMIN administra productos, recetas versionadas y disponibilidad sin cambiar código. | Pendiente |
| RF-05 | Promociones expanden componentes reales, validan vigencia/stock y descuentan una sola vez. | Pendiente |
| RF-06 | Conteo ciego nunca devuelve teórico, costos ni diferencias al responsable. | Pendiente |
| RF-07 | Inteligencia 360 separa reglas deterministas de ML y documenta ausencia de evidencia externa. | Parcial |

## Reglas comerciales no negociables

1. Cobrar una cuenta no libera la mesa. La secuencia es cuenta pagada → clientes presentes → limpieza → liberación autorizada.
2. Una mesa ocupada puede abrir una nueva cuenta después de pagar una anterior; no puede tener dos cuentas financieras incompatibles abiertas.
3. Los precios, recetas, promociones y costos históricos son snapshots: cambios nuevos no reescriben ventas previas.
4. Promociones, adicionales y exclusiones consumen sus recetas efectivas en una transacción; una repetición idempotente nunca duplica consumo.
5. Observaciones libres no cambian automáticamente precio ni inventario.
6. El conteo ciego se protege en el backend, no por ocultamiento visual.
7. Diferencias físico–teórico, stock mínimo y márgenes son cálculos deterministas; Isolation Forest y predicción temporal se etiquetan explícitamente como ML solo cuando corresponda.
8. Eventos, calendario y riesgos externos deben incluir fuente/fecha o comunicar falta de evidencia; los datos sintéticos se identifican permanentemente como tales.

## Aceptación RC2

- PA-01 a PA-04: identificación y ocupación de Mesa 03, dos pedidos en una cuenta, pago sin liberación y rechazo de liberación con deuda.
- PA-05 a PA-09: líneas personalizadas independientes, adicional con impacto real, producto activo con receta y receta histórica inmutable.
- PA-10 a PA-17: vigencia, stock, ruteo, consumo, idempotencia, precio histórico y redondeo de promociones.
- PA-18 a PA-19: respuesta ciega sin datos sensibles y conservación del conteo presentado.
- PA-20 a PA-22: límite de historial, evidencia/ausencia externa y operación esencial LAN sin WAN.

La matriz detallada de implementación, API, interfaz y prueba se actualizará al cerrar la candidata RC2. Nada en este documento convierte ejemplos ilustrativos en precios, promociones, eventos o proveedores oficiales.
