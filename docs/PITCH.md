# Pitch — El Valle 360 (3 minutos)

## Guion

En un restaurante, vender no basta: hay que saber qué ingrediente se usó, qué quedó físicamente, cuánto se cobró y qué se debería comprar mañana. Hoy muchos locales hacen ese control con papel, memoria y sistemas que no conectan mesa, cocina, caja e inventario.

El Valle 360 es un sistema operativo para restaurantes bolivianos. El mesero toma un pedido; el sistema valida stock, descuenta la receta una única vez y divide automáticamente las comandas entre Cocina y Barra. Cuando el cliente paga, Caja registra efectivo, QR o transferencia manual, calcula cambio y libera la mesa.

Pero nuestro diferenciador está en el control: comparamos consumo teórico por receta con un conteo físico. Si falta carne, el sistema no acusa a nadie: muestra la diferencia, el impacto económico y la evidencia que se debe revisar.

Inteligencia 360 convierte esos datos en acciones. Usa reglas explicables para stock y conteos; con datos suficientes usa modelos locales, incluyendo Isolation Forest para valores inusuales y regresión temporal comparada contra un baseline. También propone compras desde recetas, stock mínimo y demanda, y permite simular cómo sube el costo de un ingrediente antes de cambiar precios.

Todo ocurre localmente: Flask, SQLite y modelos sin APIs externas. Es un MVP pensado para que un restaurante pueda operar incluso sin internet externo mientras su LAN esté disponible.

El caso oficial demuestra 504 Bs de ventas con inventario, costos y comandas verificables. El Valle 360 no reemplaza el criterio humano: le da al dueño una sola fuente de verdad para decidir mejor.

## Mensaje de cierre

**De la mesa al inventario, y del inventario a una decisión explicable.**
