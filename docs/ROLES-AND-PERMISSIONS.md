# Roles y permisos — El Valle 360

Este documento incorpora la especificación de cinco perfiles recibida para BLOQUE 05. Una aplicación y una base SQLite comparten datos; el rol se determina únicamente desde la sesión autenticada.

| Rol | Inicio | Puede | No puede |
| --- | --- | --- | --- |
| ADMIN | Resumen operativo | Supervisar inventario, compras, costos, conciliación y estaciones | Delegar autorización crítica al cliente |
| WAITER | Pedidos | Ver catálogo/precios de venta y registrar pedidos | Ver costos, proveedores, compras o conciliación |
| KITCHEN | Comandas Cocina | Ver y actualizar solo Cocina; registrar merma/conteo | Leer/actualizar Barra, costos, caja o compras |
| BAR | Comandas Barra | Ver y actualizar solo Barra; registrar merma/conteo | Leer/actualizar Cocina, costos, caja o compras |
| CASHIER | Cuentas y cobros | Acceder a su interfaz de caja cuando el módulo exista | Acceder a inventario, recetas, costos o administración |

## Seguridad obligatoria

- Denegación por defecto, sesión persistente, CSRF y verificación de rol en backend.
- No se confía en rol, actor, estación, ID o autorización enviada por navegador.
- Usuarios inactivos no operan; logout revoca la sesión actual.
- ADMIN es el único rol autorizado para conciliación. La antigua jerarquía `dueno/jefe/cajero` se conserva solo como historial previo y no es identidad.
- Cocina y Barra se separan en backend por estación; los costos/márgenes no se devuelven a roles operativos.

## Límites de alcance actuales

Pagos, mesas, cierres, cancelaciones y asignación de pedidos por mesero siguen pendientes y no se simulan. La conciliación no ajusta conteos heredados sin snapshot verificable.
