# Contenido para presentación al jurado

| Diapositiva | Mensaje | Evidencia/visual sugerida |
| --- | --- | --- |
| 1. El Valle 360 | Sistema operativo para restaurantes bolivianos | Nombre y frase de cierre |
| 2. Problema | Mesas, cocina, caja e inventario desconectados | Diagrama del flujo manual |
| 3. Solución | Una base operativa compartida | Arquitectura simplificada |
| 4. Cinco perfiles | Cada persona ve solo lo que necesita | ADMIN, mesero, cocina, barra, caja |
| 5. Pedido integrado | Un pedido crea comandas y descuenta una vez | Flujo mesa → estaciones |
| 6. Control de pérdidas | Teórico vs. físico con evidencia | Ejemplo de conteo y diferencia |
| 7. Caja | Cobros, cambio, cierre y mesa disponible | Flujo cuenta → pago |
| 8. Inteligencia 360 | Reglas y modelos locales, no chatbot | Centro de alertas |
| 9. Predicción | Baseline cuando falta historial; regresión cuando alcanza | Limitaciones visibles |
| 10. Compras y margen | Recetas, stock y simulación | Lista sugerida + simulador |
| 11. LAN | Núcleo local sin API externa | Docker + SQLite + Waitress |
| 12. Caso oficial | 504 Bs e inventario esperado | Resultados de prueba |
| 13. Validación | 23/23 + 3/3 pruebas remotas | Tabla de evidencia |
| 14. Diferenciador | Decisiones explicables, sin acusaciones automáticas | Principios de seguridad |
| 15. Cierre | De la mesa a la decisión | Frase final |

## Diagrama operativo

```mermaid
sequenceDiagram
  participant M as Mesero
  participant S as Sistema
  participant K as Cocina
  participant B as Barra
  participant C as Caja
  M->>S: Confirma pedido mixto
  S->>S: Valida y descuenta receta una vez
  S->>K: Comanda alimentos
  S->>B: Comanda bebidas
  K->>S: Marca listo
  B->>S: Marca listo
  M->>S: Solicita cobro
  C->>S: Registra pago
  S->>S: Cuenta pagada y mesa disponible
```

Usar únicamente capturas reales obtenidas con el entorno autorizado. No incluir credenciales, ni asegurar que una función pendiente ya está validada.
