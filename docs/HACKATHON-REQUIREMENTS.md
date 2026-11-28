# Matriz de requisitos del hackatón

Los documentos oficiales de Google enviados originalmente no pudieron verificarse directamente en esta ejecución. Esta matriz refleja requisitos presentes en prompts y código del proyecto; no sustituye una lectura oficial posterior.

| Requisito | Estado | Evidencia |
| --- | --- | --- |
| Pedido e inventario por receta | Implementado | `RestaurantService.place_order`, pruebas oficiales |
| Caso oficial 504 Bs | Implementado y probado | `tests/test_official_case.py` |
| Cocina y barra separadas | Implementado | tickets por estación y RBAC |
| Conteo físico y diferencia | Implementado | conteos, variances y conciliación |
| Compra/costo con historial | Implementado | compras y precios de proveedor |
| Caja y cierre | Implementado | migración 005 y pruebas Caja |
| IA explicable | Implementado | `intelligence.py` y UI ADMIN |
| Isolation Forest | Implementado para demo | `intelligence_ml.py` |
| Predicción con pocos datos | Parcial y honesta | baseline/limitaciones; histórico operativo limitado |
| Compras inteligentes | Implementado | receta × demanda + mínimo |
| Simulación de margen | Implementado | API/UI de rentabilidad |
| Operación LAN | Preparada; física pendiente | Compose y recursos locales |
| Cliente completamente offline | Pendiente | no se afirma soporte |
| Reportes/CSV completos | Pendiente de confirmar | no se declara implementado en esta revisión |

La evidencia de release y pendientes concretos se mantiene en `docs/EXECUTION-STATUS.md`.
