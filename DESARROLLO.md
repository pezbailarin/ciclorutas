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
git add -- .gitignore .dockerignore .env.example activity_storage.py migrar_actividades.py onelap_client.py onelap_service.py LICENSE-onelap.txt requirements.txt app.py fit_data.py gunicorn_conf.py fetch_leaflet.py fetch_maplibre.py backup_tools.py backup.sh restore.sh test.sh descargar_historial.sh README.md MANUAL.md CONFIGURACION.md RESPALDOS.md PRIVACIDAD.md DESARROLLO.md CHANGELOG.md Dockerfile compose.yaml static templates tests flujo-sincronizacion.svg flujo-sincronizacion.png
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

### Integración Mobvoi

Referencia del protocolo: https://github.com/pezbailarin/Ticwatch_analyzer (`retrieve.py`, listado y endpoint de descarga separados). Se ha implementado un cliente propio; no depende del otro proyecto. El usuario confirmó `motion_code=3`, distancia en metros y tiempo en movimiento en milisegundos. La autorización de descarga usa exclusivamente ese código, la distancia entera de al menos 15000 m, el identificador remoto, y el intervalo `start_at`/`end_at`. No usa tiempo en movimiento para detectar solapamientos. Se filtra por fecha local. Los identificadores se registran como SHA-256 de cuenta e ID remoto en `mobvoi_imported`, conservado en los backups. `mobvoi_intervals` es una caché regenerable de intervalos de los originales, excluida del snapshot para evitar redecodificaciones sucesivas. En la primera comprobación puede ser necesario leer originales sin intervalos fiables. Una actividad local sin intervalo comprobable bloquea descargas por prudencia.

`mobvoi_service.py` serializa los trabajos y conserva la prioridad de OnelapFit: si está vinculado, debe terminar correctamente su sincronización previa. Para fechas anteriores a su ventana reciente se realiza una revisión completa. Se comprueba cada candidato de nuevo bajo el bloqueo compartido con importación manual y backup, mantenido durante la descarga y publicación de ese TCX. El lector XML existente valida formato y recorrido; se vuelven a comprobar distancia, intervalo y contenido antes de guardar. No se envían tokens a otros orígenes ni se incluyen en logs. Se conservan las credenciales cifradas existentes. La sincronización diaria (7 días) es opt-in; las consultas parciales y errores se distinguen de la validación de la conexión. La API externa no está documentada oficialmente y necesita una prueba de descarga real con una actividad elegible.

## Planificador

`planned_routes.py` registra un blueprint independiente y tres tablas SQLite (fichas, originales BLOB con SHA-256, revisiones con geometría completa y simplificada). Las etiquetas se almacenan en JSON en la ficha. `planned_gpx.py` valida XML, conserva segmentos y calcula métricas. `planned-routes.js` y su CSS gestionan el catálogo; el mapa compartido incorpora una capa Canvas independiente. El original y la revisión inicial se guardan en una transacción. No se toca el inventario deportivo. Los endpoints de importación aceptan un archivo por petición; la interfaz procesa lotes secuencialmente. El editor permite calcular tramos con BRouter y enviar recorridos a OnelapFit.

## Variantes de recorridos

En el editor de una ruta existente, **Guardar** actualiza esa ruta y **Guardar como nueva ruta** crea una variante con nombre propio sin cambiar la anterior. En Detalles, **Duplicar ruta** copia el recorrido vigente sin entrar al editor. Se copian la descripción, modalidad, etiquetas y favorito; la nueva ruta tiene identificador e historial propios y conserva el GPX original byte a byte. Eliminar una copia no afecta a las demás. La importación normal sigue detectando GPX idénticos.

## Editor de recorridos
Desde Planificador, Nueva ruta o Editar recorrido permite añadir puntos manualmente, invertir, recortar, cerrar un circuito y cambiar su inicio, con deshacer/rehacer. Los cambios se guardan como revisiones independientes. Se puede editar el nombre desde la cabecera. Exportar GPX devuelve el original sin cambios mientras la geometría no se haya editado (incluido su nombre interno); tras editarla genera un GPX del recorrido vigente. Descargar GPX original conserva siempre los bytes originales. Los puntos manuales no tienen elevación conocida. Selecciona Gravel, Carretera, MTB o Cicloturismo para calcular cada nuevo tramo con BRouter remoto, o Manual para líneas rectas. El recorrido previo se conserva. BRouter puede ajustar los extremos a vías cercanas (hasta 100 m); revisa las conexiones en el mapa. Si falla el servicio, el borrador no cambia. Cancela o pulsa × para salir; los cambios pendientes requieren confirmación.

`brouter_client.py` usa HTTPS con origen fijo, sin redirecciones, una solicitud simultánea y límite de 8 MiB. El endpoint POST `/api/planned-routes/routing` reutiliza autenticación y CSRF. Las pruebas simulan la respuesta GPX; la disponibilidad de perfiles en el servidor público requiere validación real.

### Edición avanzada

- Modificar tramo intermedio: pulsa dos vértices del mismo segmento, añade hasta diez puntos de paso opcionales en orden de marcha y pulsa Calcular tramo. El exterior del intervalo queda intacto.
- Conservar entre dos puntos: recorta ambos extremos, manteniendo los saltos de segmento.
- Guardar punto de salida: escribe un nombre y pulsa el mapa. Se guarda inmediatamente en SQLite, independientemente de Guardar recorrido. Eliminar desde Salidas y unión de rutas.
- Ida y vuelta: selecciona una salida habitual y conecta ambos extremos del recorrido. Unir al final: selecciona otra ruta del catálogo y calcula la conexión entre ambas. La segunda ruta queda intacta.
- Las operaciones geométricas avanzadas se deshacen en un único paso. Si falla un cálculo, no se aplica ningún cambio. BRouter recibe los extremos de cada tramo; puede ajustar los puntos a vías cercanas. Manual no usa la red.


## Salida y ubicación actual

En el editor, selecciona **Establecer salida** y pulsa sobre el mapa. En una ruta nueva fija el primer punto y pasa a Añadir al final. En un circuito exactamente cerrado selecciona un punto del trazado para cambiar su inicio sin alterar su geometría ni sentido. En rutas abiertas añade una conexión al inicio según el perfil elegido. Los marcadores identifican Salida y Fin (o Salida / Fin).

El botón de ubicación, bajo el zoom, solo centra el mapa, sin marcador ni círculo. No modifica la ruta. Para usar la posición como salida, centra el mapa y selecciona Establecer salida. En circuitos cerrados la posición debe estar cerca del trazado. El navegador requiere un contexto seguro (HTTPS o localhost) y permiso de ubicación. No se guarda ni se transmite la posición al servidor al centrar el mapa; al calcular un tramo con BRouter se envían los puntos necesarios. El acceso privado por HTTPS se configura mediante Tailscale Services o Tailscale Serve.

## Envío de recorridos

En la ficha del Planificador, pulsa Enviar a OnelapFit y confirma. Se genera un GPX de navegación con el nombre y geometría vigentes, se valida localmente y mediante la previsualización remota y se envía a la cuenta vinculada. Comprueba el recorrido en la aplicación OnelapFit y transfiérelo al ciclocomputador desde ella. No se toca el GPX original ni las actividades.

El identificador remoto y la huella de la geometría se guardan en SQLite; no se repite un envío idéntico registrado por Ciclorutas. Si cambia el trazado se permite crear otra ruta remota, no sobrescribir la anterior. Si el resultado del guardado es incierto, se bloquea el reenvío del mismo trazado para evitar duplicados; verifica la aplicación OnelapFit. No se consultan rutas subidas por otros medios ni se borra ninguna ruta remota. La exportación manual sigue disponible. No disponible en demo. API no oficial, sujeta a cambios. Referencia MIT: https://github.com/czdanika/onelapfit-sync (protocolo GPX preview/save); referencia complementaria MIT: https://github.com/jeromecornet/magpx (flujo antiguo basado en Mapbox, no incorporado).

## HTTPS

`https_setup.py` es una herramienta del host, no una dependencia del contenedor. Compose permite configurar `CICLORUTAS_BIND`. Gunicorn no confía en cabeceras de proxy para esquema ni IP; se mantienen enlaces relativos y cookies Secure. No se introduce ProxyFix. Las pruebas del script simulan conflictos y restauración de variables.

## Prevención de credenciales en Git

El repositorio excluye `IMMICH_KEY`, archivos `.env` reales, claves y datos locales. Como protección adicional, ejecuta `python3 git_guard.py` antes de confirmar cambios. Para activar el hook local incluido, comprueba primero `git config --get core.hooksPath` y si existe un hook propio en `.git/hooks/pre-commit`. Si no hay ninguno, ejecuta `git config --local core.hooksPath .githooks`. No se activa automáticamente para no reemplazar configuraciones existentes.

El hook inspecciona el índice de Git, bloquea nombres de archivos privados y patrones de secretos conocidos sin mostrar sus valores; revisa blobs de texto de hasta 2 MiB. No es un escáner exhaustivo, no detecta todos los tokens y no sustituye la revisión de GitHub, la rotación de claves o la protección de ramas. Los datos expresamente autorizados de la demo tienen excepciones limitadas por nombre.

## Cartografía con relieve

`terrain-3d.js` inicializa un MapLibre independiente bajo demanda, reutilizando la distribución local verificada. El mapa Leaflet permanece en su contenedor; se suspende su capa vectorial mientras se usa el relieve y se recupera al salir. El visor recibe geometrías y POI en memoria y no modifica los datos originales. Las instancias 3D se destruyen al salir y los callbacks antiguos se invalidan por identificador de sesión. El DEM usa IGN/CNIG (Terrain RGB) o Mapterhorn (Terrarium), sin proxy ni caché persistente del servidor.

## PWA y actualizaciones

`/manifest.webmanifest` y `/sw.js` son recursos públicos independientes de la sesión. Flask inyecta el identificador de publicación y una lista de código público permitido en el Service Worker. La caché de código usa URLs exactas con la versión vigente y verifica el encabezado `X-Ciclorutas-Release` antes de almacenar una respuesta. Solo se solicita ese código sin credenciales. La navegación a acceso y portada siempre consulta la red; el único HTML persistido es el error estático de conexión. Las API, POST, fotos, mapas y demás peticiones no se interceptan. No se usa IndexedDB.

`static/js/pwa.js` gestiona instalación y actualizaciones. El nuevo worker espera a que se cierren las ventanas o a una actualización explícita desde una única ventana; no hay recarga automática de las demás. El código de la PWA es independiente de Leaflet y MapLibre. La comprobación de diálogos y editor reduce el riesgo de perder cambios; se solicita confirmación porque no todas las operaciones asíncronas se pueden detectar. Las pruebas simuladas no sustituyen las pruebas reales en Chrome y Safari.

El buscador del editor utiliza `geocoder.py` y el endpoint autenticado `/api/planned-routes/search`. La selección reutiliza las operaciones de extensión del editor. El trazado uniforme comparte un renderizador SVG entre contorno y línea, y los gestos de escritorio se gestionan exclusivamente sobre los mapas.

### Sincronización de catálogos

Los listados de actividades, POI y recorridos planificados admiten validadores HTTP ETag débiles sobre el JSON real. El cliente conserva el validador junto a la instantánea en memoria y solicita una respuesta 304 cuando sigue siendo válida. Las ediciones locales invalidan la comparación; la actualización manual sigue solicitando el listado completo. No se usa almacenamiento persistente para datos privados. El servidor sigue preparando el catálogo para verificar su contenido.

## Portabilidad GPX

El espacio de nombres `https://github.com/pezbailarin/ciclorutas/gpx/1` contiene `summary` y `metadata` (JSON), `record` (índice y campos del registro), `message` (índice, tipo y campos de mensajes sin coordenadas), y `category` en POI. Las fechas utilizan ISO 8601. Los registros mantienen unidades internas FIT; las posiciones son semicircunferencias. No se exportan fotografías.
