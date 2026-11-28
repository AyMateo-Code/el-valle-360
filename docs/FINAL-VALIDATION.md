# Validación final: evidencia y límites

## Verificado remotamente

- Imagen candidata construida en el servidor.
- Suite general: 23/23 pruebas aprobadas sobre SQLite desechable.
- Rutas ADMIN de Inteligencia: 3/3 pruebas focalizadas aprobadas.
- Caso oficial de 504 Bs preservado.
- Contenedor desplegado: `running` y `healthy`.
- Migraciones persistentes `001` a `005` presentes.
- HTTPS responde y HTTP Basic devuelve 401 sin credenciales.

## No verificado en esta ejecución

- Recorrido visual autenticado en navegador y tamaños 390/768/1280/1440 px.
- Ensayo con cinco perfiles simultáneos desde interfaz de navegador.
- Red LAN física sin WAN.
- Reportes y exportaciones completos de Release Candidate 1.0.

## Criterio de uso

La revisión sirve como demo controlada. No se debe presentar una comprobación pendiente como aprobada, ni usar cuentas demo débiles fuera de acceso aislado. Antes de operación real se requiere revisión de credenciales, copias de seguridad, LAN física y cumplimiento local.
