# Reglas de trabajo — El Valle 360

## Coordinación y alcance

- RC2 se rige adicionalmente por `docs/FUNCTIONAL-REQUIREMENTS-RC2.md`; sus reglas comerciales prevalecen sobre descripciones anteriores incompatibles.

- El desarrollo se organiza en bloques numerados aprobados por el agente coordinador técnico (ChatGPT).
- Codex ejecuta únicamente el alcance del bloque vigente y dirige sus reportes al coordinador.
- Cada bloque declara objetivos, alcance, criterios de aceptación, cambios, pruebas, riesgos y pendientes.
- Antes de modificar código se inspecciona la implementación afectada; no se duplican funciones existentes.
- No se inventan resultados de pruebas ni se declara una función completa sin evidencia.

## Arquitectura e infraestructura

- Mantener separadas presentación, API y lógica de negocio.
- El núcleo usa Flask, SQLite, HTML, CSS y JavaScript nativo; no migrar a React sin decisión explícita.
- El núcleo debe operar en LAN sin internet externo.
- Mantener aislados código, datos, servicios, secretos, copias y despliegue del hackathon.
- No modificar Entradas de AI Mateo, WebMCP ni su infraestructura, datos o configuraciones.
- No exponer secretos, tokens, claves, credenciales ni datos personales.

## Calidad y verificación

- Consultar `PRODUCT.md` y `DESIGN.md` antes de implementar interfaces.
- Consultar `docs/FRONTEND-DESIGN-STANDARD.md` antes de cambios visuales; es la referencia de diseño vigente.
- No realizar pruebas funcionales en localhost; verificarlas solo en el entorno autorizado del hackathon.
- Usar pruebas focalizadas cuando el bloque las autorice y registrar resultados reales.
- Consultar `docs/ROLES-AND-PERMISSIONS.md` antes de modificar autenticación, autorización o interfaces por perfil.
- Cuando se añadan archivos necesarios para ejecución, revisar Dockerfile, .dockerignore y el contenido real de una imagen candidata antes de desplegar.

## Entrega y cambios externos

- No realizar commits, push, despliegues, DNS, Cloudflare ni cambios de Caddy sin autorización explícita.
- Preparar cambios para GitHub sin incluir datos generados, secretos ni credenciales.
- Mantener la documentación actualizada con el estado real y limitaciones del producto.
