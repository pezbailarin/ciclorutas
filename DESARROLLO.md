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
