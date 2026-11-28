# Conciliación de inventario

Convención: `diferencia = cantidad física - cantidad teórica`.

- Negativa: faltante por revisar.
- Positiva: excedente por revisar.
- Cero: coincidencia.

Un conteo conserva esperado, físico, costo unitario vigente, fecha, estado y el último movimiento conocido al momento de contar. La conciliación solo puede ajustar un conteo pendiente sin movimientos posteriores y con stock aún igual al esperado. El ajuste, autorización y movimiento se registran dentro de una misma transacción.

La pantalla de Conciliación es de revisión. Muestra evidencia y movimientos posteriores, pero no permite ajustar inventario mientras no haya autenticación y permisos reales. Una diferencia es evidencia operativa; no atribuye fraude, robo ni responsabilidad personal.

Los datos disponibles para análisis futuro son insumo, fecha, esperado, físico, diferencia absoluta y relativa, valor estimado, costo, movimientos posteriores y resolución. Aún faltan suficientes conteos históricos, turnos, ubicaciones, mermas clasificadas y decisiones de revisión para entrenar modelos responsables.
