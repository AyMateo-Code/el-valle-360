# Guía de uso por perfil

## Acceso

La demo usa login propio, sesión y permisos. El acceso público sigue protegido además por HTTP Basic; sus credenciales externas no se documentan ni se almacenan en Git. Las cuentas demo se administran solo en el entorno demo aislado.

## Mesero

1. Abrir o reutilizar la cuenta de una mesa, o seleccionar para llevar.
2. Agregar productos, cantidades y observación.
3. Confirmar una sola vez; el sistema crea comandas por estación y descuenta ingredientes.
4. Consultar avance y solicitar cobro cuando corresponda.

## Cocina y barra

Cada estación recibe únicamente sus comandas. Cambiar pendiente → preparación → listo actualiza el pedido compartido; no consume inventario otra vez. Cocina y barra pueden registrar merma y conteo dentro de sus permisos.

## Caja

1. Abrir turno con efectivo inicial.
2. Elegir una cuenta pendiente y registrar efectivo, QR o transferencia manual.
3. Para efectivo, ingresar el importe recibido y revisar cambio.
4. Imprimir comprobante interno si se necesita.
5. Cerrar turno con efectivo contado y una observación.

QR y transferencia se registran como declaraciones operativas; no existe integración bancaria.

## Administración

ADMIN administra compras, costos, conteos, conciliación y el panel Inteligencia 360. La conciliación requiere motivo y evidencia; no debe usarse para conteos heredados sin snapshot. El simulador de rentabilidad es hipotético y no cambia catálogo, costos ni recetas.

## Operación segura

No compartir sesiones. Confirmar productos y mesa antes de enviar. Ante diferencia física, registrar conteo, revisar movimientos y repetir evidencia antes de conciliar. Ante caída de LAN, usar registro manual numerado: el cliente desconectado no puede escribir en el sistema hasta recuperar conexión con el servidor.
