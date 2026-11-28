# Operación LAN sin internet externo

## Objetivo

Ejecutar El Valle 360 en una red local del restaurante: un equipo servidor con Docker Compose y SQLite, y tablets/computadoras cliente conectadas a la misma LAN. No usa IA externa, CDN ni pasarela bancaria para registrar pagos manuales.

## Preparación previa

1. Obtener previamente la imagen Docker y el código versionado mientras haya conectividad.
2. Configurar variables de entorno locales, una ruta/volumen SQLite exclusivo y un secreto de sesión fuera de Git.
3. Iniciar Compose en el servidor local; Waitress escucha dentro de la red definida por Compose.
4. Configurar un proxy o acceso LAN aislado conforme a la instalación local; no reutilizar redes, bases ni secretos de otros proyectos.
5. Conectar los dispositivos a la misma LAN y abrir la dirección local del servidor.

## Qué funciona sin WAN

- Pedidos, comandas, inventario, conteos, mermas, caja y SQLite.
- Modelos de Inteligencia 360 y escenario sintético local.
- Recursos CSS y JavaScript incluidos en la aplicación.
- Registro manual de pagos efectivo, QR y transferencia.

## Qué no está implementado

- Operación de un cliente sin conexión al servidor.
- Sincronización posterior automática desde tablets offline.
- Confirmación bancaria de QR o transferencia.

## Validación pendiente

Se verificó la suite en un entorno remoto aislado, no una instalación física con router, tabletas y corte real de WAN. La comprobación física debe validar IP local, reconexión, cobertura Wi-Fi y respaldo eléctrico antes de usar el sistema en un restaurante real.
