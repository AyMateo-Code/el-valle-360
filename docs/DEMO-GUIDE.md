# Guion de demostración reproducible

## Preparación

- Usar una base demo o desechable; nunca ensayar escrituras sobre el volumen persistente.
- Confirmar que la aplicación esté saludable y que haya conexión LAN al servidor.
- Mantener HTTP Basic activo y abrir una sesión por perfil en dispositivos o ventanas separadas.
- Para Inteligencia 360, usar el botón de escenario sintético: no modifica inventario real.

## Demostración de siete minutos

1. **0:00–0:40 — Problema.** Mostrar inventario y explicar la diferencia entre teórico y físico.
2. **0:40–1:40 — Operación.** Mesero abre Mesa 1, registra un Silpancho y una Soda; explica que se descuenta una vez.
3. **1:40–2:25 — Estaciones.** Cocina ve el Silpancho; Barra recibe la Soda; ambas cambian estado a listo.
4. **2:25–3:10 — Caja.** Mesero solicita cobro. Caja abre turno, cobra, muestra cambio y la mesa vuelve disponible.
5. **3:10–4:00 — Control.** ADMIN registra un conteo físico distinto y revisa evidencia, sin culpar ni ajustar automáticamente.
6. **4:00–5:35 — Inteligencia.** Abrir Inteligencia 360: alerta, compra sugerida, simulador de margen y demo sintética. Indicar método y limitaciones.
7. **5:35–7:00 — Cierre.** Explicar modelo local, permisos, offline LAN y el caso oficial de 504 Bs.

## Versión de tres minutos

Un pedido mixto → comandas separadas → cobro → diferencia física → Inteligencia 360 sintética → caso 504 Bs. Evitar configurar datos durante la exposición.

## Reiniciar una demostración

Crear o restaurar una base demo desechable con las semillas oficiales; no limpiar el volumen persistente. El escenario de IA se reinicia simplemente al solicitarlo, porque se genera en memoria con semilla reproducible.

## Si falla internet externo

La operación LAN puede continuar si el servidor y los dispositivos siguen conectados a la misma red. No prometer funcionamiento cuando el cliente queda desconectado del servidor: esa contingencia todavía requiere registro manual y conciliación posterior.
