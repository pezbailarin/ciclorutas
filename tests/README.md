# Pruebas de regresión

Desde la carpeta del proyecto, ejecuta `bash test.sh`. Se construye la imagen actual, sin detener el contenedor en servicio, y se ejecuta `unittest` en un contenedor desechable sin red. Solo se montan los tests y el módulo de copias, ambos en lectura. No se utiliza el `.env` dentro del contenedor de pruebas, ni los volúmenes de producción. Las rutas de datos se configuran antes de importar la aplicación; todos los hilos quedan desactivados. Los FIT se generan en directorios temporales con coordenadas y datos ficticios.

`bash test.sh --backup-only` ejecuta las pruebas de respaldo sin dependencias de terceros. La restauración mueve directorios temporales reales pero simula las llamadas a Docker. Se comprueban restauración correcta, cancelación, reversión ante fallo de arranque, conservación de datos, hashes, rutas maliciosas, fotos ausentes, retención y destino externo no montado.

Las pruebas de aplicación comprueban migración de POI, HTTP, FIT, perfil, deduplicación, distancia cero, nombres, anotaciones, POI, fotos, papelera, GPX, trazados, meteorología e importación Immich simulada. No prueban la interfaz en un navegador ni servicios externos reales. La construcción inicial puede necesitar Internet para descargar dependencias verificadas; el contenedor de pruebas no dispone de red.

El código de producción conserva sus directorios y comportamiento por defecto. No utilizar las variables de aislamiento de las pruebas en el servicio normal.

Una ejecución con errores devuelve un código distinto de cero. No publicar una versión hasta revisar los errores. No ejecutar restauraciones reales como parte de una prueba.

Las pruebas de Python incluyen registro de eventos sin datos de rutas, reutilización e invalidación de la lectura FIT y arranque explícito e idempotente de las tareas auxiliares. Con Node.js instalado, `node tests/test_frontend.cjs` comprueba las utilidades de formato, perfil y API pública de los módulos sin navegador. Esta prueba no forma parte del contenedor Python y no simula Leaflet ni el DOM.

`test_comparisons.py` añade casos sintéticos de coincidencia geográfica, recorrido inverso, ausencia de datos y temporizador. `test_app.py` incluye las nuevas API y el aislamiento de la demo. Las pruebas JS incorporan el cursor de comparación.

`test_records.py` añade 13 pruebas de intervalos, interpolación, pausas, huecos, datos ausentes y velocidad corroborada; `test_app.py` añade caché y visibilidad de la API. Con Node.js instalado, ejecuta `node --test tests/test_frontend.cjs tests/test_history.cjs`. Verifica manualmente las siete pestañas y una tarjeta con todos los indicadores, en escritorio y móvil.

Las pruebas incluyen `test_onelap.py`, un caso de respaldo de originales y exclusión de secretos, y casos de autorización de la integración. La conexión con el proveedor es simulada; comprobar una cuenta real y el resultado de la migración en el servidor.

`test_settings.py` comprueba objetivos opcionales, validación, CSRF, persistencia y aislamiento demo. `node --test tests/*.cjs` incluye `test_goals.cjs`: periodos naturales, unidades, progreso, previsión, IDs repetidos, datos ausentes y años bisiestos. En navegador, configurar objetivos, cambiar filtros, recargar, eliminar un objetivo y probar escritorio, móvil y ambos temas.

`test_heatmap.cjs` comprueba resolución, agrupación por actividad, coordenadas negativas, límite de celdas y opacidad; `test_app.py` verifica compatibilidad de las celdas de 100 m y la nueva resolución de 25 m.

`test_heatmap.cjs` añade pruebas de trazados continuos, frecuencia por actividad, proximidad, discontinuidades y presupuesto de subdivisión.


`node --test tests/*.cjs` incluye la auditoría cruzada de resumen, bicicletas, calendario y objetivos, además de `test_import_ui.cjs` (controlador real con DOM y API simulados). `test_app.py` incluye regresiones de identificador inválido de Immich y paginación inesperada. Ejecutar `./test.sh` para integración con Flask/FIT y Docker.

- `test_system.py`: diagnóstico sin secretos, análisis no destructivo, ahorro, protección ante fallo de copia, imágenes inválidas, ediciones concurrentes y restauración selectiva. `test_app.py` verifica también el aislamiento de Sistema en demo y la reutilización del resumen.

`verify_activity_header_browser.py`: prueba opcional sin red del renderizador real de Detalles, con API simulada. Ejecutar `python tests/verify_activity_header_browser.py` en un equipo con Playwright y Chromium (ruta configurable con `CHROMIUM`). No forma parte de `test.sh`, no añade dependencias al contenedor. Comprueba edición/cancelación del nombre, errores y reintentos, asignación de bicicleta, acciones accesibles, anotaciones plegadas y dimensiones en ambos temas y modo táctil. Verificar además con la aplicación completa en el navegador.

`test_frontend.cjs` comprueba la animación vectorial con eventos simulados de Leaflet, la agrupación por fotograma, el redimensionamiento solo por cambio de tamaño y la retirada segura de capas. La fluidez y alineación de cartografía real requieren validación en navegador.

`test_frontend.cjs` comprueba con dobles de Leaflet que el contorno y los segmentos coloreados se insertan en el mismo Canvas y en el orden correcto. La animación real requiere validación visual.

`test_mobvoi_service.py` comprueba umbral, solapamiento, identificadores, datos incompletos, exclusión de descargas durante diagnóstico, validación e importación TCX sintéticos, caché y prioridad de OnelapFit. `test_app.py` incluye los nuevos endpoints y persistencia de validación. La prueba real de descarga y la interfaz requieren validación en la Raspberry.

Prueba de interfaz opcional: `python tests/verify_settings_browser.py` (Playwright, Chromium y Jinja2; API simulada, sin conexión externa).

`test_planned_routes.py` prueba GPX, almacenamiento y restauración; `test_planned_routes.cjs` prueba filtros y ordenación; `test_app.py` incluye un caso de API y aislamiento deportivo. La validación visual y Docker queda pendiente en el dispositivo.

`test_https_setup.py` comprueba conflictos de puertos, identificación del Serve privado y preservación de variables de entorno. `test_settings.py` comprueba el nombre y los atributos de la cookie. Docker y Tailscale reales requieren validación en el host.

Exploración: `test_planner_exploration.py` verifica cobertura ponderada, sentido inverso, trayectos paralelos, cruces, saltos, vértices y límites. `test_planner_exploration.cjs` verifica combinación de intervalos y geometría. `test_app.py` incluye integración de API, vínculos y aislamiento deportivo. La prueba de backup del catálogo comprueba también los vínculos.

`test_terrain_3d.cjs` comprueba la geometría, los proveedores, el estilo y la destrucción/cancelación del visualizador con dobles de MapLibre. La comprobación de WebGL, terreno y gestos reales debe realizarse en navegador.

`test_pwa.cjs` verifica el Service Worker con red, caché y clientes simulados: lista permitida, aislamiento de peticiones privadas, error genérico, limpieza de caché y actualización explícita. `test_pwa.py` comprueba manifest, iconos, acceso público a los recursos PWA y protección de páginas/API. En dispositivos reales, instalar desde HTTPS, comprobar icono y modo independiente, cerrar/reabrir, validar sesión, probar falta de conexión y publicar una actualización con otra ventana abierta. La instalación y la interfaz de cada navegador requieren validación manual.

Prueba de navegador opcional `python tests/verify_pwa_browser.py` con Playwright y Chromium: servidor HTTP de prueba en localhost, ciclo real del Service Worker y actualización con dos ventanas. No instala dependencias en Docker ni utiliza datos reales.

El preflight `python3 tests/check_docker_context.py` comprueba los archivos fuente de `COPY` y la lista explícita de inclusión de archivos raíz; `test.sh` lo ejecuta antes de construir. `test_docker_context.py` reproduce el caso de archivo excluido y de archivo ausente. Docker sigue validando los directorios y el contexto completo.

`test_map_pinch.cjs` comprueba el zoom fraccionario de escritorio y la restauración de `zoomSnap`. `verify_planned_editor_browser.py` es una prueba opcional con Playwright/Chromium, DOM real y Leaflet, almacenamiento y API simulados: perfil, buscador, puntos de paso, deshacer/rehacer, favoritos y cierre del editor, en escritorio y móvil. No instala dependencias en el contenedor. Ejecutar `python tests/verify_planned_editor_browser.py` con Playwright y Chromium. Definir `CHROMIUM_PATH` cuando proceda. El gesto físico de Safari y las consultas reales a los proveedores requieren comprobación en el dispositivo.

`python tests/verify_visual_browser.py`: comprueba formularios, checkboxes e iconos de cierre en Chromium, sin aceleración gráfica, en cinco resoluciones y ambos temas. Requiere Playwright y Jinja2 fuera del contenedor.

`python tests/verify_statistics_browser.py`: prueba opcional del módulo de estadísticas en Chromium sin aceleración gráfica, con API simulada. Comprueba siete pestañas, ambos temas, escritorio y móvil, gráficas, ordenación, caché por actividad y presentación conjunta de resultados. Requiere Playwright y Jinja2 fuera del contenedor.
