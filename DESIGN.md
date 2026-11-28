# El Valle 360 — Dirección de diseño preliminar

## Dirección

**Modo predominante: Operate.** El producto debe sentirse como una herramienta profesional de operación diaria para una silpanchería boliviana: denso cuando aporta velocidad, sobrio, legible y orientado a decisiones. No es una landing page ni un dashboard decorativo.

## Identidad y sistema visual propuesto

La base propuesta combina cercanía gastronómica con control operativo: verde bosque para estabilidad, terracota para acciones y alertas de negocio, crema para contexto cálido, carbón para lectura y ocre como acento limitado.

| Token propuesto | Valor | Uso inicial |
| --- | --- | --- |
| `--color-forest` | `#223C32` | Navegación, estados estables, encabezados oscuros |
| `--color-terracotta` | `#B95132` | Acción primaria y alertas operativas |
| `--color-cream` | `#F5F2E9` | Fondo de aplicación |
| `--color-charcoal` | `#252923` | Texto principal |
| `--color-ochre` | `#C49A50` | Atención secundaria, nunca como único indicador |

La paleta es preliminar. Antes de aplicarla se debe verificar el contraste de cada par texto/fondo contra WCAG 2.2 AA; estados de error, éxito, advertencia y foco no deben depender solo del color.

## Tipografía y geometría

- Fuente: pila local del sistema (`system-ui`, sans-serif); sin descarga de fuentes ni CDN.
- Espaciado: escala de 4 px u 8 px; no usar espacios grandes sin función operativa.
- Radios: 6–10 px para controles y paneles; evitar apariencia de tarjetas flotantes excesivas.
- Sombras: sutiles, solo para separación funcional; no glassmorphism ni neón.
- Iconografía: SVG local o símbolos acompañados por texto cuando el significado no sea universal. Validar licencia antes de incorporar una biblioteca.

## Componentes y estados

- **Navegación:** Punto de venta, Cocina, Barra, Inventario y Administración.
- **Tablas:** encabezado fijo cuando corresponda, cifras alineadas a la derecha, unidades visibles y filas táctiles amplias.
- **Formularios:** etiquetas visibles, unidad junto a cantidad y validación cerca del campo.
- **Botones:** una acción primaria por contexto; decisiones sensibles requieren confirmación y motivo.
- **Modales:** solo para ajuste, descuento, cancelación posterior a preparación o cierre con pendientes.
- **Alertas:** esperado, físico, diferencia, valor, evidencia y siguiente comprobación; nunca una acusación.
- **Estados:** conexión LAN, sin conexión, carga, vacío, error y éxito explícitos en texto.

## Arquitectura UX futura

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
