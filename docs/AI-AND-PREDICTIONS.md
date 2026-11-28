# Inteligencia 360 y predicciones

## Principio

Inteligencia 360 asiste decisiones; no compra, cambia precios, ajusta inventario ni atribuye responsabilidades automáticamente. Sus APIs son de lectura y la simulación no persiste cambios.

## Métodos implementados

| Necesidad | Método | Datos | Límite comunicado |
| --- | --- | --- | --- |
| Stock crítico | Regla `stock <= mínimo` | Existencias y mínimo | No explica la causa del consumo |
| Diferencia física | Regla físico vs. teórico | Conteos y costo unitario | Requiere revisión humana |
| Demanda operativa | Promedio diario observado | Pedidos confirmados | Con poco historial informa insuficiencia |
| Compra recomendada | Receta × demanda + mínimo | Recetas, stock y costo | No registra compras |
| Rentabilidad | Costo de receta y precio | Recetas y precios vigentes | Margen bruto, no utilidad neta |
| Anomalías demo | Isolation Forest local | Escenario sintético | Señala rareza, no una causa |
| Predicción demo | Regresión lineal vs. baseline | Serie diaria sintética | Validación temporal, sin fuga futura |

## Predicción y validación

Cuando hay al menos 28 observaciones diarias, el modelo local separa los últimos días para validación temporal, compara MAE de regresión lineal (tendencia y día de semana) contra un promedio móvil y conserva el método con mejor resultado. Con menos historial utiliza baseline o muestra la limitación. No se publican porcentajes de precisión inventados.

## Escenario sintético

`synthetic_intelligence_demo()` genera 90 días reproducibles por semilla, en memoria: ventas por día de semana, variación de costos, mermas y diferencias físicas. Sus respuestas siempre se etiquetan como **DEMO — DATOS SINTÉTICOS** y no escriben en SQLite operacional ni modifican el caso oficial de 504 Bs.

```mermaid
flowchart TD
  O[Datos operativos] --> R[Reglas explicables]
  O --> D[Demanda base]
  D --> C[Compra sugerida]
  R --> A[Alertas para revisión]
  X[Demo sintética aislada] --> F[Isolation Forest]
  X --> P[Regresión y baseline]
  A --> H[Decisión humana]
  C --> H
  F --> H
  P --> H
```

## Límites

No integra clima, feriados, reservas, proveedores externos ni confirmación bancaria. El escenario demo no sustituye histórico real. Una alerta no demuestra robo, fraude ni culpabilidad.
