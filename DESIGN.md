# El Valle 360 — Sistema de diseño implementado

## Dirección

**Modo predominante: Operate.** El producto debe sentirse como una herramienta profesional de operación diaria para una silpanchería boliviana: denso cuando aporta velocidad, sobrio, legible y orientado a decisiones. No es una landing page ni un dashboard decorativo.

## Identidad y sistema visual

La base propuesta combina cercanía gastronómica con control operativo: verde bosque para estabilidad, terracota para acciones y alertas de negocio, crema para contexto cálido, carbón para lectura y ocre como acento limitado.

| Token propuesto | Valor | Uso inicial |
| --- | --- | --- |
| `--color-forest` | `#223C32` | Navegación, estados estables, encabezados oscuros |
| `--color-terracotta` | `#B95132` | Acción primaria y alertas operativas |
| `--color-cream` | `#F5F2E9` | Fondo de aplicación |
| `--color-charcoal` | `#252923` | Texto principal |
| `--color-ochre` | `#C49A50` | Atención secundaria, nunca como único indicador |

La implementación usa superficies blancas y bordes neutros para concentrar el color en navegación, acciones y estados. Éxito, advertencia, error e información incluyen etiqueta o texto además de color. La comprobación visual final de contraste en navegadores y dispositivos queda pendiente del despliegue siguiente.

## Tokens, tipografía y geometría

- Fuente: pila local del sistema (`Inter`, `system-ui`, sans-serif) y una pila monoespaciada local para cifras técnicas; sin descargas ni CDN.
- Espaciado: escala de 4 px u 8 px; no usar espacios grandes sin función operativa.
- Radios: 6–14 px para controles y paneles, centralizados junto a espaciado, color, sombra, altura de control, capa y duración en `static/css/tokens.css`.
- Sombras: sutiles, solo para separación funcional; no glassmorphism ni neón.
- Iconografía: SVG local o símbolos acompañados por texto cuando el significado no sea universal. Validar licencia antes de incorporar una biblioteca.

## Componentes y estados

- **Navegación:** Inicio, Punto de venta, Cocina y barra, Inventario y Compras y conteos. Solo se muestran vistas respaldadas por APIs actuales.
- **Tablas:** encabezado fijo cuando corresponda, cifras alineadas a la derecha, unidades visibles y filas táctiles amplias.
- **Formularios:** etiquetas visibles, unidad junto a cantidad y validación cerca del campo.
- **Botones:** una acción primaria por contexto; decisiones sensibles requieren confirmación y motivo.
- **Confirmaciones:** el pedido bloquea el envío durante la solicitud y conserva la idempotencia del backend. Las decisiones sensibles futuras deben solicitar confirmación y motivo.
- **Alertas:** esperado, físico, diferencia, valor, evidencia y siguiente comprobación; nunca una acusación.
- **Estados:** conexión LAN, sin conexión, carga, vacío, error y éxito explícitos en texto.

## Arquitectura UX futura

### Base implementada en BLOQUE 03

- `templates/base.html` provee estructura, recursos locales y enlace de salto.
- `templates/index.html` reúne regiones semánticas, navegación y JSON serializado por Jinja.
- `static/js/app.js` consume las APIs existentes con DOM nativo y no introduce HTML no confiable de APIs mediante `innerHTML`.
- Inicio muestra solo información comprobable: insumos, existencias bajo mínimo y conteos pendientes.
- Punto de venta incorpora catálogo, carrito, cantidades, total y prevención de doble envío.
- Cocina y barra agrupan comandas reales por estación, muestran sus líneas y avanzan únicamente los estados admitidos.
- Inventario permite búsqueda local sobre los datos de la API con cifras tabulares.
- Compras, conteos, merma y costos conservan las operaciones existentes en una zona de control explícita.
- Conciliación muestra el flujo teórico → físico → diferencia → revisión → autorización, con detalle de evidencia y acciones de ajuste bloqueadas explícitamente hasta contar con identidad real.

### Punto de venta

Mesas y pedidos para llevar, catálogo, cantidades, total en Bs, disponibilidad y prevención de doble toque. Correcciones y pagos se separan de la confirmación inicial.

### Cocina y Barra

Pantallas independientes por estación: folio, hora, mesa/modalidad, cantidades grandes, notas, prioridad y transición pendiente → preparación → listo → entregado.

### Inventario

Existencias, mínimo, capacidad estimada, movimientos, compras, mermas, conteos y diferencia físico/teórico. Priorizar por impacto económico y repetición, no por acusación.

### Administración e inteligencia

Costos, precios, conciliaciones, autorizaciones, auditoría y cierres. Las recomendaciones futuras de anomalías, demanda, compra e impacto de precio deben revelar datos fuente, supuestos, rango y acción humana posible.

## Responsive, accesibilidad y movimiento

- Diseñar primero para tablet táctil y escalar a escritorio, con objetivos táctiles adecuados.
- Mantener teclado, foco visible, semántica HTML y mensajes accesibles.
- Usar texto y forma además de color para estados.
- La implementación incluye enlace de salto, foco visible, controles etiquetados, nombres accesibles, regiones de estado, objetivos táctiles y variantes desde 320 px hasta escritorio.
- Respetar `prefers-reduced-motion`; las microinteracciones CSS solo comunicarán guardado, cambio de estado o error.
- Números: separador y unidad coherentes; bolivianos con dos decimales donde aplique.

## Protocolo anti AI slop

No usar bento grids decorativos, tarjetas anidadas, degradados genéricos, badges redundantes, estadísticas inventadas, espacios vacíos, animaciones repetitivas, sombras exageradas ni iconos decorativos. La diferenciación visual proviene del flujo de restaurante, estados y decisiones reales.

## Recursos externos y licencias

La interfaz debe funcionar sin internet externo. No se incorporarán fuentes, imágenes, iconos, scripts ni estilos críticos desde CDN. Cualquier futuro recurso visual debe registrar licencia, atribución y disponibilidad local.

## Metodología de trabajo

Discovery → Design Direction → UX Architecture → Implementation → Design Engineering → Visual Critique → Technical Audit → Polish → Verification. La verificación visual y funcional se hará únicamente en el entorno desplegado autorizado.

## Estándar maestro

`docs/FRONTEND-DESIGN-STANDARD.md` está disponible e incorporado íntegramente, sin modificaciones, desde el archivo original proporcionado. Sus principios prevalecen antes de cualquier cambio visual; esta dirección preliminar debe revisarse contra ese estándar en el BLOQUE 03.

## Referencias aplicadas en BLOQUE 03

- Vercel Web Interface Guidelines: foco visible, etiquetas, áreas táctiles, estados de carga, números tabulares y movimiento reducido.
- Patrones de POS y KDS de Toast y Lightspeed: separar pedido de estación, priorizar comandas legibles y mantener acciones frecuentes directas.
- Patrones de inventario restaurantero: conectar receta, compra, merma y conteo físico, sin presentar inferencias como hechos.
- El estándar maestro, Taste, Anthropic Frontend Design, Impeccable y Emil Kowalski se usaron como criterios de claridad, jerarquía y microinteracciones CSS. No se instaló ninguna skill ni dependencia.

## Limitaciones actuales

La implementación necesita validación funcional y visual en `https://hackathon.aymateo.com` después de publicar y desplegar el SHA. No se exponen como funciones existentes pagos, mesas, predicción, IA, conciliación UI ni roles efectivos.
