# Actualización a Ciclorutas 3.6.3

La versión elimina los montajes de `../onelap-fit-export/fit` y `fit-history/`. **Antes de recrear el contenedor debes copiar los originales.** No borres el exportador ni las carpetas antiguas hasta verificar la migración y el nuevo backup.

## Desde 3.6.2

1. Comprueba el cron y detén únicamente las tareas que escriban los FIT externos durante la migración. Si `sync_endurain.sh` u otro servicio depende de ellas, no las elimines definitivamente sin comprobarlo. No cambies el cron de backup de Ciclorutas.
2. Desde `~/docker/ciclorutas`, ejecuta `./backup.sh` con la versión anterior; las copias anteriores no contienen los FIT externos. Conserva los originales aparte. Ejecuta `docker compose stop ciclorutas`.
3. Guarda el ZIP nuevo en `~/docker/`. Ejecuta `cd ~/docker && unzip -o ciclorutas-v3.6.3.zip`.
4. Ejecuta `cd ~/docker/ciclorutas && python3 migrar_actividades.py`. Usa el mismo usuario que ejecuta los backups, sin sudo si corresponde. El script pide escribir MIGRAR y conserva los nombres exactos en `data/fits/` y `data/history/`. Verifica SHA-256, no modifica SQLite, no sobrescribe conflictos ni elimina orígenes. Puede repetirse. Si los orígenes están en otras carpetas, usa `--fits /ruta/fit --history /ruta/historial`. Si falta alguno, comprueba dónde se encuentran los originales. No continúes si hay errores. La migración no instala ni importa las credenciales antiguas.
5. Ejecuta `./test.sh 2>&1 | tee ~/docker/test-ciclorutas-363.log` (con `set -o pipefail` en Bash). Solo si pasa, ejecuta `docker compose up -d --build` y `docker compose ps`.
6. Accede a la web, verifica número de actividades, nombres, anotaciones, POI, bicicletas, fotos, fusiones y récords. Comprueba también demo/demo. En el menú principal → Configuración, introduce las credenciales y comprueba conexión. Guarda y solicita revisión del histórico completo. Espera a que termine y revisa errores. Los archivos válidos que ya existen se conservan; una colisión o FIT corrupto no se sobrescribe automáticamente. Si no hay nuevas actividades, el resultado puede ser cero descargas.
7. Ejecuta `./backup.sh` nuevamente. Comprueba el contenido de la copia nueva con `tar -tzf` y verifica que contiene los archivos internos (`data/fits/`, `data/history/`, cuando existan archivos allí). El formato 2 incluye también los originales manuales y elimina las credenciales de la copia SQLite. Mantiene siete respaldos y el destino externo configurado. No hace falta modificar el cron.
8. Solo tras validar, retira las tareas antiguas del exportador si ningún otro servicio las necesita. Conserva temporalmente una copia independiente de los originales y del exportador. No elimines el proyecto automáticamente ni borres `data/`.

## Instalación nueva y restauración

Instala Docker, prepara Ciclorutas 3.6.3 o superior y restaura una copia completa posterior a la migración con `restore.sh`. Los FIT ya están en la copia. No necesitas el proyecto externo. Si quieres nuevas descargas, vuelve a vincular la cuenta OnelapFit. Recupera por separado `.env` si utilizabas opciones de entorno; si no configuraste un hash admin, consulta la contraseña generada en `data/.admin-password`. Conserva las antiguas copias y sus originales externos cuando proceda.

## Reversión

Si una prueba falla, conserva los datos y los dos orígenes antiguos. Puedes volver al código y compose de 3.6.2 (incluida la corrección de `.dockerignore`) y arrancar con sus montajes externos. Los nuevos originales de 3.6.3 que no existieran fuera de `data/` no se verán en 3.6.2: no los borres. La copia preventiva no sustituye los FIT externos. No restaures una base de datos anterior sobre la instalación activa sin preservar los datos recientes.

## Seguridad y alcance

El cliente usa el protocolo no oficial del exportador MIT incluido. No ha sido probado con una cuenta real en el entorno de desarrollo. Requiere Internet al conectar y HTTPS de confianza para introducir las credenciales. Cifrado con clave local separada del respaldo; la copia portable requiere revinculación. No se cambia Endurain ni Immich. La sincronización consulta 30 días y revisa todo el histórico semanalmente; la primera sincronización es completa. No se hace ninguna descarga desde la cuenta demo.
