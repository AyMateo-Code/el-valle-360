# Pruebas y entorno desechable

Las pruebas unitarias usan SQLite temporal. No deben ejecutarse contra el volumen demo persistente.

Para una imagen candidata en el servidor, construirla con una etiqueta temporal y ejecutar:

```bash
python scripts/check_image_assets.py --image el-valle-360-app:candidate-SHA
```

El script crea un contenedor efímero sin puertos, sin red externa y sin el volumen `el_valle_360_data`. Comprueba Waitress, health, página y recursos locales.

Para futuras pruebas de escritura en navegador se propone un proyecto Compose `el-valle-360-test`, con volumen y red propios, base demo nueva y acceso temporal protegido. No debe conectarse al volumen persistente ni publicarse mediante Caddy hasta contar con un bloque de infraestructura autorizado.
