# El Valle 360

Sistema operativo para una silpanchería/restaurante boliviano. Su valor central es comparar el consumo teórico por receta con el inventario físico para detectar, explicar y prevenir diferencias sin atribuir culpabilidad automáticamente.

## Estado real

El núcleo actual incluye catálogo oficial, recetas, pedidos mesa/para llevar, comandas por Cocina y Barra, movimientos de inventario, compras, mermas, conteos físicos y cambios de precios. La interfaz incorpora una revisión de diferencias; los ajustes de conciliación permanecen bloqueados hasta implementar autenticación y permisos reales.

La aplicación usa datos de demostración reproducibles. No debe utilizarse todavía como sistema de un restaurante real. La interfaz agrupa Inicio, Punto de venta, Cocina y barra, Inventario y Compras y conteos; muestra únicamente datos y operaciones respaldados por el backend.

## Arquitectura y stack

- Python 3.12 como entorno canónico.
- Flask + Waitress en un único proceso de aplicación.
- SQLite local, con datos de demo en `data/el_valle.db` durante desarrollo.
- HTML, CSS, JavaScript nativo y plantillas Jinja, con tokens y componentes servidos localmente desde `static/`.
- scikit-learn reservado para inteligencia local explicable; no se usa una API externa de IA en el núcleo.
- Docker Compose, Caddy y Cloudflare previstos para un despliegue posterior aislado.

## Caso oficial

El escenario contiene 5 productos y 13 insumos. Tras actualizar carne a 0,0560 Bs/g y procesar pedidos 101–103, se esperan: carne 440 g, naranja 500 g, soda 44 unidades y envases 92 unidades; total de pedidos: 504 Bs.

## Estructura

```text
app.py                 Punto de entrada Flask
el_valle/              Esquema SQLite, semilla y reglas de negocio
templates/             Interfaz Jinja
tests/                 Pruebas del caso oficial
data/                  Datos locales generados, excluidos de Git
PRODUCT.md             Alcance y requisitos de producto
DESIGN.md              Dirección visual y arquitectura UX
AGENTS.md              Reglas permanentes de trabajo
```

## Despliegue aislado propuesto

El dominio provisional es `hackathon.aymateo.com`. La publicación deberá usar un proyecto Docker Compose, volumen SQLite, red interna y configuración reversa propios. No se reutilizarán código, datos, bases, secretos ni contenedores de Entradas de AI Mateo o WebMCP. El dominio público actual permanece como placeholder hasta autorización de despliegue.

La preparación incluida usa `Dockerfile`, `compose.yaml` y una superposición opcional `compose.proxy.yaml`. No publica puertos de la aplicación: la futura conexión con Caddy usa una red Docker externa aprobada y un alias interno. La guía de persistencia, protección temporal y rollback está en `docs/DEPLOYMENT.md`.

## Configuración soportada

- `EL_VALLE_MODE`: `demo` (predeterminado) o `production`. Solo `demo` siembra el escenario oficial en una base vacía.
- `EL_VALLE_DATABASE`: ruta SQLite; en contenedor se usa `/data/el_valle.db`.
- `APP_PORT`: puerto interno configurado por Compose/Waitress, con valor previsto `8080`.

`.env.example` contiene valores seguros de demostración. No existen secretos dentro del repositorio.

## Salud y seguridad temporal

`GET /api/health` realiza una comprobación SQLite ligera sin exponer datos ni configuración interna. Antes de habilitar acceso público, Caddy debe proteger todas las rutas mediante HTTP Basic con credenciales configuradas solo en el servidor. La autenticación propia y los permisos siguen pendientes.

## Acceso y roles

La aplicación requiere una sesión persistente con CSRF. ADMIN, WAITER, KITCHEN, BAR y CASHIER reciben interfaces y APIs filtradas por backend. Las cuentas demo solo se crean mediante `scripts/provision_demo_users.py` en un servidor configurado en modo demo; sus contraseñas nunca están versionadas. La especificación está en `docs/ROLES-AND-PERMISSIONS.md`.

## Datos, conectividad y verificación

La operación objetivo usa LAN y no requiere internet externo para sus reglas básicas. No hay APIs externas de IA necesarias. La verificación funcional se realiza exclusivamente en el entorno autorizado del hackathon, no en localhost.

## Seguridad y limitaciones actuales

Todavía no hay autenticación, sesiones ni permisos aplicados. Las herramientas de respaldo y restauración están preparadas, pero no se han ejecutado ni validado contra el entorno persistente. Las autorizaciones actuales son registros de negocio y no sustituyen control de acceso. Los Google Docs oficiales enlazados por los prompts aún no pudieron verificarse directamente con el lector disponible.

## Documentación de diseño

`PRODUCT.md` y `DESIGN.md` describen el producto y la dirección de diseño. `docs/FRONTEND-DESIGN-STANDARD.md` conserva íntegramente el estándar de diseño proporcionado.

## Datos y pruebas

Las migraciones SQL, la adopción segura y las herramientas de backup se documentan en `docs/DATABASE.md`. La diferencia de inventario y sus límites de seguridad están en `docs/INVENTORY-RECONCILIATION.md`; las pruebas aisladas y el smoke test de Docker, en `docs/TESTING.md`.
