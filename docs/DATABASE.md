# Base de datos y migraciones

El esquema se crea mediante migraciones SQL numeradas en `el_valle/migrations/`. `schema_migrations` guarda versión, checksum, fecha y si una versión fue aplicada o adoptada desde un esquema heredado verificado.

## Adopción

Una base anterior solo adopta `001` si contiene todas las tablas y columnas requeridas, con claves foráneas activas. Si no coincide, la inicialización se detiene sin marcar migraciones ni modificar datos. Después aplica las migraciones posteriores dentro de una transacción `BEGIN IMMEDIATE`.

## Cantidades y costos

Las cantidades de inventario son enteros en gramos, mililitros o unidades. Los costos se guardan como texto decimal y los valores monetarios se redondean a dos decimales con `ROUND_HALF_UP` únicamente al presentar resultados.

## Respaldo y restauración

`scripts/backup_sqlite.py` usa la API de backup SQLite, verifica `PRAGMA integrity_check`, evita sobrescrituras y aplica permisos restrictivos. `scripts/restore_sqlite.py` exige `--service-stopped` y `--confirm-restore`, crea un respaldo pre-restauración y valida origen y destino. No existe una ruta web para estas operaciones.
