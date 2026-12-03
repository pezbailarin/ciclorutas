# Arquitectura y desarrollo

La interfaz conserva Leaflet y los recursos locales verificados. Los scripts clásicos se cargan en orden desde `templates/index.html`, con versión en URL. Cada módulo encapsula su estado en un cierre y exporta únicamente su API al espacio `Ciclorutas`. `app.js` sigue coordinando el mapa, listado, detalles, POI y eventos; su división adicional requiere pruebas de navegador. 

- `ui.js`: DOM, iconos y confirmaciones.
- `map-assets.js`: carga local de MapLibre y su adaptador.
- `api.js`: comunicación HTTP.
- `format.js`: presentación y ordenación.
- `profile-data.js`: decodificación del perfil compacto.
- `weather-view.js`: presentación meteorológica.
- `tooltips.js`: tooltips delegados.
- `settings.js`, `onelap_service.py`, `onelap_client.py`: configuración y sincronización opcional OnelapFit. El cliente adapta código MIT (ver `LICENSE-onelap.txt`); el servicio cifra las credenciales con Fernet y coordina las descargas mediante bloqueo de proceso y archivo.
- `activity_storage.py`, `migrar_actividades.py`: conservación de nombres y verificación SHA-256 de originales migrados.
- `history.js`: récords, evolución mensual, clasificaciones, filtros e indicadores.
- `records.py`: intervalos GPS sobre los registros originales y velocidad máxima corroborada. Utiliza la tabla `cache` con clave `records:<id>` y sello de actividad; se invalida con fusiones, separación y borrado. La API calcula como máximo una actividad sin caché por petición.

`app.py` conserva las rutas Flask, SQLite y los servicios. `fit_data.py` comparte los campos FIT usados por resumen, perfil, GPX y meteorología, con una caché de un archivo y límite de 30.000 mensajes retenidos; no sustituye las cachés persistentes. Las lecturas intercaladas de distintos FIT pueden provocar nuevas decodificaciones. Los FIT grandes no se retienen. 

`gunicorn_conf.py` inicia las tareas auxiliares después de cargar el worker. Mantener un único worker (cuatro hilos HTTP), como en el Dockerfile; no se ha implementado coordinación entre procesos. Importar `app` no inicia hilos. `CICLORUTAS_BACKGROUND=0` desactiva las tareas; `CICLORUTAS_WARMUP=0` desactiva el precalentamiento. 

Ejecutar `bash test.sh` antes de publicar. Véase `tests/README.md`. Comprobar manualmente mapas, perfil, cambio de tema, POI, tooltips y móvil: las pruebas HTTP no sustituyen al navegador.

## Publicación en GitHub

Utiliza un repositorio privado. Antes de subir nada, revisa el contenido y los archivos ignorados; `.gitignore` no protege archivos que Git ya rastrea. No publiques bases de datos, fotografías, FIT, copias ni credenciales.

Instala Git y GitHub CLI (`gh`) en el equipo y autentícate con `gh auth login`. Desde la carpeta del proyecto:

```sh
git init -b main
git add -- .gitignore .dockerignore .env.example activity_storage.py migrar_actividades.py onelap_client.py onelap_service.py LICENSE-onelap.txt MIGRACION-3.6.3.md requirements.txt app.py fit_data.py gunicorn_conf.py fetch_leaflet.py fetch_maplibre.py backup_tools.py backup.sh restore.sh test.sh descargar_historial.sh README.md MANUAL.md CONFIGURACION.md RESPALDOS.md PRIVACIDAD.md DESARROLLO.md CHANGELOG.md Dockerfile compose.yaml static templates tests flujo-sincronizacion.svg flujo-sincronizacion.png
git diff --cached --stat
git diff --cached
```

Revisa los archivos antes de confirmar; si alguno contiene secretos, retíralo del índice y corrige el archivo. No utilices `git add -f`. Una vez revisado:

```sh
git commit -m "Publicación inicial de Ciclorutas"
gh repo create ciclorutas --private --source=. --remote=origin --push
```

Si Git solicita nombre y correo, configura tu identidad con `git config user.name` y `git config user.email`. Para futuras actualizaciones, revisa y añade los cambios, confirma con `git commit` y ejecuta `git push`. Etiqueta las publicaciones estables con `git tag` y `git push origin --tags`. Nunca subas credenciales ni datos de producción.

La lectura de GPX y TCX se adapta al modelo de registros compartido mediante `activity_xml.py`. Los originales importados se guardan bajo `data/imports/` y se incluyen en el respaldo verificado.

### Integración Mobvoi (3.8.3)

Referencia del protocolo: https://github.com/pezbailarin/Ticwatch_analyzer (`retrieve.py`, listado y endpoint de descarga separados). Se ha implementado un cliente propio; no depende del otro proyecto. El usuario confirmó `motion_code=3`, distancia en metros y tiempo en movimiento en milisegundos. La autorización de descarga usa exclusivamente ese código, la distancia entera de al menos 15000 m, el identificador remoto, y el intervalo `start_at`/`end_at`. No usa tiempo en movimiento para detectar solapamientos. Se filtra por fecha local. Los identificadores se registran como SHA-256 de cuenta e ID remoto en `mobvoi_imported`, conservado en los backups. `mobvoi_intervals` es una caché regenerable de intervalos de los originales, excluida del snapshot para evitar redecodificaciones sucesivas. En la primera comprobación puede ser necesario leer originales sin intervalos fiables. Una actividad local sin intervalo comprobable bloquea descargas por prudencia.

`mobvoi_service.py` serializa los trabajos y conserva la prioridad de OnelapFit: si está vinculado, debe terminar correctamente su sincronización previa. Para fechas anteriores a su ventana reciente se realiza una revisión completa. Se comprueba cada candidato de nuevo bajo el bloqueo compartido con importación manual y backup, mantenido durante la descarga y publicación de ese TCX. El lector XML existente valida formato y recorrido; se vuelven a comprobar distancia, intervalo y contenido antes de guardar. No se envían tokens a otros orígenes ni se incluyen en logs. Se conservan las credenciales cifradas de 3.8.2.8. La sincronización diaria (7 días) es opt-in; las consultas parciales y errores se distinguen de la validación de la conexión. La API externa no está documentada oficialmente y necesita una prueba de descarga real con una actividad elegible.

## Planificador (3.9.0)

`planned_routes.py` registra un blueprint independiente y tres tablas SQLite (fichas, originales BLOB con SHA-256, revisiones con geometría completa y simplificada). Las etiquetas se almacenan en JSON en la ficha. `planned_gpx.py` valida XML, conserva segmentos y calcula métricas. `planned-routes.js` y su CSS gestionan el catálogo; el mapa compartido incorpora una capa Canvas independiente. El original y la revisión inicial se guardan en una transacción. No se toca el inventario deportivo. Los endpoints de importación aceptan un archivo por petición; la interfaz procesa lotes secuencialmente. El editor, BRouter y envío remoto quedan pendientes.

## Editor de recorridos (3.9.1.1)
Desde Planificador, Nueva ruta o Editar recorrido permite añadir puntos manualmente, invertir, recortar, cerrar un circuito y cambiar su inicio, con deshacer/rehacer. Los cambios se guardan como revisiones independientes. Se puede editar el nombre desde la cabecera. Exportar GPX devuelve el original sin cambios mientras la geometría no se haya editado (incluido su nombre interno); tras editarla genera un GPX del recorrido vigente. Descargar GPX original conserva siempre los bytes originales. Los puntos manuales no tienen elevación conocida. Selecciona Gravel, Carretera, MTB o Cicloturismo para calcular cada nuevo tramo con BRouter remoto, o Manual para líneas rectas. El recorrido previo se conserva. BRouter puede ajustar los extremos a vías cercanas (hasta 100 m); revisa las conexiones en el mapa. Si falla el servicio, el borrador no cambia. Cancela o pulsa × para salir; los cambios pendientes requieren confirmación.

`brouter_client.py` usa HTTPS con origen fijo, sin redirecciones, una solicitud simultánea y límite de 8 MiB. El endpoint POST `/api/planned-routes/routing` reutiliza autenticación y CSRF. Las pruebas simulan la respuesta GPX; la disponibilidad de perfiles en el servidor público requiere validación real.
