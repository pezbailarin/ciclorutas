# Respaldo y restauración

## Copias y recuperación

Desde la carpeta del proyecto, con el mismo usuario/UID que ejecuta Ciclorutas (normalmente 1000), ejecutar `bash backup.sh`. No requiere detener el servicio ni instalar sqlite3: utiliza Python 3 y la API de backup de SQLite, compatible con WAL. El script coordina una exclusión breve con las escrituras de POI y fotos; las fotografías se enlazan temporalmente cuando es posible y la compresión ocurre fuera del bloqueo. Incluye SQLite y todas las fotos referenciadas, verifica SHA-256 e integridad SQLite, y conserva las siete últimas copias `backups/ciclorutas-backup-*.tar.gz`. Si falta una fotografía referenciada, conserva el POI y registra la ausencia en el manifiesto y en el log, sin abortar la copia. Al restaurar se avisa de la ausencia. Las cachés `cache`, `route_overview`, `route_summary` y `fit_hash` se vacían y compactan únicamente en la copia, fuera del bloqueo de fotos. Los registros de Immich y la papelera se conservan. Las demás copias manuales no se eliminan. Incluye los archivos importados manualmente en `data/imports/`. No incluye los archivos sincronizados ni los de `fit-history/`, `.env`, credenciales ni archivos de Immich originales: respaldarlos por separado. Mantener otra copia fuera de la Raspberry. No se instala ningún cron automáticamente.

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

Conserva por separado el código del proyecto, los FIT de ambos orígenes, `.env` y la configuración privada del sincronizador. Instala el proyecto en el nuevo equipo siguiendo [README](README.md), recupera los FIT con sus nombres originales y la configuración privada, copia el respaldo comprimido a `backups/` y ejecuta `./restore.sh`. Comprueba que Docker muestra el servicio healthy y abre rutas con fotos y anotaciones. GitHub solo conserva el código; no sustituye los respaldos de datos.

Las fichas de bicicletas, fotografías de sus fichas, historial de gastos, asignaciones y asociaciones de sensores se guardan en SQLite y se incluyen en el respaldo.
