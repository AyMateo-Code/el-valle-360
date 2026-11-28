# El Valle 360 — Producto

## Propósito y problema

Las reglas comerciales vigentes de RC2 están en `docs/FUNCTIONAL-REQUIREMENTS-RC2.md`: la ocupación de mesa es independiente del pago, los pedidos admiten personalizaciones y promociones con recetas efectivas, y los conteos ciegos se protegen desde backend.

El Valle 360 es un sistema operativo para una silpanchería/restaurante boliviano. Su diferenciador es comparar consumo teórico por receta con inventario físico para detectar, explicar y prevenir diferencias sin acusar a personas sin evidencia.

## Propuesta de valor

- Un pedido confirmado descuenta insumos una vez y genera comandas para Cocina o Barra.
- El negocio visualiza compras, mermas, conteos y diferencias en cantidades y bolivianos.
- Las decisiones sensibles quedan justificadas y autorizadas según la jerarquía definida.
- Las recomendaciones futuras asistirán a la decisión humana; no comprarán, cambiarán precios ni ajustarán stock automáticamente.

## Usuarios y operación

| Perfil | Necesidad principal | Estado |
| --- | --- | --- |
| Dueño | Revisar diferencias, costos, autorizaciones y decisiones | Requisito verificado |
| Jefe o administrador | Operar inventario, conciliaciones y supervisión | Requisito verificado |
| Cajero | Registrar pedidos, cobros y actuar como respaldo autorizado | Requisito verificado parcialmente |
| Personal de cocina | Recibir comandas y registrar merma | Requisito verificado parcialmente |
| Personal de barra | Recibir bebidas y actualizar preparación | Requisito verificado parcialmente |

La operación objetivo es una red LAN con un servidor como única autoridad de escritura. Una caída de internet externo no debe detener el servicio local. Si cae la LAN, la contingencia prevista es registro manual numerado y conciliación posterior; todavía no está implementada.

## Objetivo del hackathon

Demostrar el caso oficial reproducible: actualizar el precio de carne, ingresar tres pedidos, separar comandas, descontar recetas y envases, y evidenciar inventario teórico versus físico. El alcance posterior incluye alertas priorizadas, compra recomendada y efecto de precios.

## Funcionalidades existentes

- Catálogo oficial: 5 productos, 13 insumos y recetas.
- Pedidos para mesa o para llevar con idempotencia y validación de stock.
- Comandas separadas por estación y estados de preparación.
- Movimientos por consumo, compra, merma y ajuste conciliado.
- Historial de precio de proveedor y costos de receta.
- Conteo físico, diferencia económica y revisión de conciliación; el ajuste permanece bloqueado hasta disponer de permisos reales.
- Prioridad de autorización: dueño, jefe, cajero.
- Interfaz inicial de operación y pruebas del caso oficial.

## Pendientes y prioridades MVP

1. Mesas, cuentas, correcciones/cancelaciones y pagos.
2. Roles y permisos aplicados en servidor.
3. Cierre, caja, auditoría y respaldo reproducible.
4. Alertas explicables, predicción de demanda, compra recomendada e impacto de precio.
5. Verificación de operación LAN y contingencia sin LAN.

## Flujos principales

1. Mesero/Caja confirma pedido → se valida stock → se consumen recetas → se crean comandas.
2. Cocina/Barra cambia el estado de sus líneas sin volver a descontar inventario.
3. Personal registra compra, merma o conteo físico → administración revisa diferencia → autoridad correspondiente concilia con motivo.
4. Administración consulta costo, margen de reposición y, posteriormente, recomendaciones.

## Restricciones verificadas

- Python, Flask, SQLite, Jinja y JavaScript nativo.
- Sin dependencias obligatorias de IA externa ni CDN para el núcleo.
- Los datos históricos no se descuentan nuevamente del inventario inicial.
- Las diferencias son evidencias para revisar, no acusaciones.

## Caso oficial de evaluación

Pedidos 101–103: 504 Bs en total. Tras actualizar carne a 0,0560 Bs/g, el escenario esperado deja carne 440 g, naranja 500 g, soda 44 unidades y envases 92 unidades. Costos esperados: clásico 12,52 Bs, especial 17,00 Bs y trancapecho 10,43 Bs.

## Principios de experiencia

- Velocidad y claridad por encima de decoración.
- Confirmaciones visibles y prevención de doble registro.
- Datos numéricos, estados y responsabilidades legibles a distancia.
- Acciones sensibles separadas de la operación rápida.
- Interfaz en español, apta para uso táctil prolongado.

## Diferenciadores

Inventario teórico versus físico con trazabilidad, control manual de insumos críticos y recomendaciones explicables que requieren revisión humana.

## Fuentes pendientes

Los tres Google Docs oficiales enlazados por los prompts todavía no pudieron verificarse directamente con el lector disponible. Este documento diferencia requisitos respaldados por los prompts locales de futuras decisiones del coordinador.
