# Despliegue aislado — El Valle 360

## Estado

Este documento prepara un despliegue futuro. No autoriza ni describe una ejecución automática contra el servidor actual.

## Topología propuesta

- Directorio remoto propuesto: `/opt/el-valle-360`.
- Proyecto Compose independiente: `el-valle-360`.
- Servicio único: `app`, ejecutado por Waitress como usuario no privilegiado.
- Volumen exclusivo: `el_valle_360_data` para `/data` y SQLite.
- Red interna exclusiva: `app_internal`.
- Integración posterior y explícita con la red Docker externa `proxy` mediante `compose.proxy.yaml`.
- Caddy conserva una única ruta HTTPS al alias `el-valle-360-app`; no se publican puertos de la aplicación al host.

## Datos y modos

`EL_VALLE_MODE=demo` siembra el caso oficial únicamente cuando la base configurada está vacía. `EL_VALLE_MODE=production` crea esquema, pero no siembra demostración. La base persistente siempre vive en el volumen, nunca dentro de la imagen.

## Protección temporal

Antes de exponer el servicio, Caddy debe aplicar `basic_auth` a todo el sitio, incluidas APIs. El ejemplo está en `docs/caddy/el-valle-360.Caddyfile.example`; los valores reales se configuran solo en el servidor y no se versionan. La protección se retira únicamente después de implementar autenticación y permisos propios.

## Healthcheck

`GET /api/health` comprueba una consulta SQLite mínima y devuelve solo `{"status":"ok"}` o `{"status":"unavailable"}` con HTTP 503. No expone rutas, datos, credenciales ni versiones.

## Procedimiento futuro de despliegue

1. Crear un acceso de solo lectura al repositorio privado, independiente de otros proyectos.
2. Obtener una revisión Git aprobada en el directorio aislado.
3. Crear el archivo de entorno remoto fuera de Git y elegir explícitamente `demo` o `production`.
4. Construir e iniciar Compose sin publicar puertos del host.
5. Confirmar el healthcheck dentro del contenedor/red aislada.
6. Añadir la superposición `compose.proxy.yaml` solo si la red proxy y el alias fueron revisados.
7. Aplicar el bloque Caddy protegido, validar HTTPS y luego validar persistencia.

## Respaldo y restauración

- Usar la API de backup de SQLite o `VACUUM INTO`/`.backup` desde un proceso controlado; no copiar directamente el archivo principal activo como único respaldo.
- Guardar copias cifradas fuera del volumen, con fecha, revisión de aplicación y verificación de restauración en una base aislada.
- Antes de actualizar la imagen, realizar un respaldo consistente y conservar la imagen/revisión anterior.
- Restaurar deteniendo únicamente el contenedor de El Valle 360, reemplazando la base del volumen con una copia verificada y reiniciando ese mismo servicio. No tocar volúmenes de otros proyectos.

## Rollback

1. Mantener la imagen y revisión Git anteriores identificadas.
2. Si una actualización falla, detener solo `el-valle-360_app`.
3. Volver a la revisión anterior y recrear únicamente ese servicio con el mismo volumen.
4. Si la incompatibilidad afecta datos, restaurar el respaldo consistente verificado.
5. Validar healthcheck, autenticación temporal y persistencia antes de reabrir acceso.

## Migraciones y pruebas candidatas

Antes de desplegar una revisión con migraciones, respaldar SQLite mediante `scripts/backup_sqlite.py`, validar una copia de la base persistente y ejecutar pruebas contra una base desechable. La aplicación adopta una base heredada solo tras verificar el esquema; una discrepancia debe detener el despliegue. Para validar recursos de una imagen candidata sin tocar el servicio se usa `python scripts/check_image_assets.py --image IMAGEN` en el servidor.

## Matriz de verificación pendiente

HTTPS, autenticación temporal, healthcheck, interfaz, estáticos, APIs, persistencia, pedidos, comandas, inventario, caso oficial, LAN sin WAN e independencia frente a otros servicios. Ningún resultado está declarado como ejecutado en este documento.
