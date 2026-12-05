# Respaldo y restauración

## Copias y recuperación

Desde la carpeta del proyecto, con el mismo usuario/UID que ejecuta Ciclorutas (normalmente 1000), ejecutar `bash backup.sh`. No requiere detener el servicio ni instalar sqlite3: utiliza Python 3 y la API de backup de SQLite, compatible con WAL. El script comparte un bloqueo con las escrituras de POI, fotos y la publicación de originales desde OnelapFit, Mobvoi o la importación manual; las fotografías se enlazan temporalmente cuando es posible y la compresión ocurre fuera del bloqueo. Incluye SQLite y todas las fotos referenciadas, verifica SHA-256 e integridad SQLite, y conserva las siete últimas copias `backups/ciclorutas-backup-*.tar.gz`. Si falta una fotografía referenciada, conserva el POI y registra la ausencia en el manifiesto y en el log, sin abortar la copia. Al restaurar se avisa de la ausencia. Las cachés `cache`, `route_overview`, `route_summary` y `fit_hash` se vacían y compactan únicamente en la copia, fuera del bloqueo de fotos. Los registros de Immich y la papelera se conservan. Las demás copias manuales no se eliminan. La copia incluye los originales internos de `data/imports/`, `data/fits/` y `data/history/`. No incluye `.env`, credenciales de Onelap (se retiran de la copia SQLite), su clave de cifrado ni los archivos de Immich originales. También conserva el perfil, avatar, preferencias y, si se cambió la contraseña desde la interfaz, su hash de administrador (no la contraseña en texto plano). Protege los respaldos y recuerda la contraseña vigente al hacerlos. Las copias antiguas realizadas antes de internalizar los originales no incluían los FIT externos: conserva los originales antes de restaurar una de ellas. Mantener otra copia fuera de la Raspberry. No se instala ningún cron automáticamente.

Para restaurar, ejecutar `bash restore.sh`, elegir una copia y escribir RESTAURAR. Se verifica antes de detener Ciclorutas; se conserva la carpeta anterior en `backups/data-before-restore-*`, se instala la copia y se arranca el servicio. Comprobar `docker compose ps` y la interfaz. Las carpetas previas a restauraciones no se purgan automáticamente. No ejecutar los scripts con sudo si el UID coincide con el servicio; si se usa otro UID, ejecutar como ese usuario con permisos para Docker y backups. Para una copia manual de `data/`, detener el servicio antes; no mezclar archivos WAL de distintos estados.

Ejemplo opcional de cron diario a las 03:30 (adaptar ruta):

```cron
30 3 * * * /home/usuario/docker/ciclorutas/backup.sh >> /home/usuario/docker/ciclorutas/backups/backup.log 2>&1
```

## Copia externa

Para copiar adicionalmente los respaldos a un disco montado, configurar en `.env` (ejemplo, adaptar a un montaje real):

```ini
BACKUP_EXTERNAL_MOUNT=/media/usuario/disco
BACKUP_EXTERNAL_DIR=/media/usuario/disco/backups/ciclorutas
```

El script de host comprueba el montaje antes de escribir, verifica SHA-256 de la copia externa y conserva siete archivos en esa carpeta dedicada. No utiliza el disco del sistema como alternativa. Si el destino falla, la copia local permanece y el script devuelve error; consultar backup.log. Las advertencias de fotos ausentes quedan en el log y manifiesto. Las copias externas pueden copiarse a backups/ para restaurarlas con restore.sh.


## Recuperar una instalación completa

Conserva por separado el código del proyecto y `.env` (si utilizas configuración personalizada). Instala Ciclorutas en el nuevo equipo siguiendo [README](README.md), copia un respaldo completo que incluya los originales a `backups/` y ejecuta `./restore.sh`. No necesitas onelap-fit-export. Para reanudar la sincronización, vincular Onelap desde Configuración. Si el respaldo contiene un hash de administrador guardado desde Configuración, se restaura esa contraseña; en caso contrario, se usa el hash de `.env` o se genera una contraseña de arranque. Comprueba que Docker muestra el servicio healthy y abre rutas con fotos y anotaciones. GitHub solo conserva el código; no sustituye los respaldos de datos.

Las fichas de bicicletas, fotografías de sus fichas, historial de gastos, asignaciones y asociaciones de sensores se guardan en SQLite y se incluyen en el respaldo.


`backups/.last-success.json` registra la última ejecución completa sin advertencias de fotos ausentes y con copia externa correcta si está configurada. No forma parte del archivo comprimido. Las carpetas completas conservadas por restore.sh pueden contener credenciales originales; no confundirlas con los respaldos comprimidos portables.

Las copias comprimidas tampoco incluyen `data/.immich-config` ni `data/.immich-key`. Será necesario volver a configurar Immich tras restaurar, salvo que permanezcan sus variables heredadas en `.env`. Las carpetas íntegras anteriores a una restauración pueden conservar estos archivos locales; deben protegerse igual que `data/`.

Mobvoi: `.mobvoi-config` y `.mobvoi-key` se guardan localmente con permisos 0600 y se excluyen de los backups comprimidos. Las carpetas completas previas a una restauración pueden conservar ambos archivos; deben protegerse igual que el directorio de datos. El diagnóstico no devuelve el token ni descarga TCX. Los originales TCX importados y el registro de importaciones se incluyen en las copias; la caché regenerable de intervalos se excluye.

## Planificador

El catálogo, papelera, GPX originales y revisiones forman parte de `data/map.sqlite` y se incluyen en su copia consistente. Una restauración recupera estos datos junto con el resto de SQLite. No requiere nuevos directorios ni cambia la retención.

## Restauración de fotografías optimizadas

La restauración ordinaria utiliza `restore.sh` y el respaldo completo previo. Los ZIP de optimización no son compatibles con `restore.sh`. Para comprobar una restauración selectiva:

```sh
python3 restore_photo_backup.py data/photo-optimization-backups/fotos-....zip
```

Crear un respaldo completo, detener el contenedor y repetir el comando con `--apply`. Confirmar la operación. Solo se recuperan imágenes que coincidan con el resultado optimizado; no se recuperan POI eliminados ni se sobrescriben fotos editadas después. El manifiesto registra tipo, identificador y SHA-256. El ahorro indicado corresponde a los bytes de las imágenes, no al tamaño inmediato de SQLite ni al espacio neto mientras se conserve el ZIP.
