# Configuración e integraciones

Copia `.env.example` a `.env` si todavía no existe. No sobrescribas tu configuración actual. Tras cambiar variables, ejecuta `docker compose up -d`.

| Variable | Uso |
|---|---|
| `CICLORUTAS_UID`, `CICLORUTAS_GID` | Usuario del contenedor; por defecto 1000. |
| `TZ` | Zona horaria; por defecto Europe/Madrid. |
| `CICLORUTAS_WARMUP` | 0 desactiva la preparación anticipada de mapas. |
| `CICLORUTAS_WEATHER` | 0 impide nuevas consultas meteorológicas externas; por defecto 1. |
| `CARTO_API_KEY` | Clave opcional para mapas CARTO, visible en el navegador. |
| `IMMICH_URL`, `IMMICH_API_KEY` | Servidor de fotos y clave de lectura/descarga. |
| `CICLORUTAS_IMMICH_LIGHT_STYLE`, `CICLORUTAS_IMMICH_DARK_STYLE` | Estilos cartográficos personalizados; valor vacío desactiva el correspondiente. |
| `BACKUP_EXTERNAL_MOUNT`, `BACKUP_EXTERNAL_DIR` | Destino externo de copias; véase [Respaldos](RESPALDOS.md). |

## Archivos de configuración

Los archivos pertenecen a dos proyectos distintos y no se deben fusionar:

| Archivo | Finalidad |
|---|---|
| `ciclorutas/.env` | Configuración de Ciclorutas: contenedor, mapas, fotografías, meteorología y copias externas. |
| `onelap-fit-export/config.ini` | Configuración principal del descargador de Onelap: cuenta y contraseña, carpeta de descarga, fecha inicial, fichero de seguimiento y acción posterior opcional. Se utiliza para las descargas habituales. |
| `ciclorutas/config-history.ini` | Configuración independiente para recuperar el historial completo de Onelap. El script `descargar_historial.sh` la crea a partir de `config.ini` si no existe; si existe, la reutiliza. Cambia la carpeta de destino a `fit-history/`, utiliza su propio fichero de seguimiento, elimina el límite de fecha inicial y desactiva la acción posterior. No envía actividades a Endurain. |

`config-history.ini` solo es necesario para la descarga histórica, no para consultar las rutas ya descargadas. Si cambian las credenciales de Onelap, actualiza ambos archivos INI o elimina `config-history.ini` antes de volver a ejecutar el script de historial (se regenerará desde `config.ini`). Conserva `.onelap-history-state.json` para evitar perder el seguimiento de las descargas históricas.

Los tres archivos pueden contener credenciales y deben mantenerse fuera de GitHub, incluso si el repositorio es privado. Guarda una copia privada de la configuración por separado de los respaldos habituales de Ciclorutas. `.env.example` es únicamente una plantilla sin credenciales reales.

## Actividades

La carpeta `fit-history/` admite FIT de cualquier dispositivo compatible. Docker monta además `../onelap-fit-export/fit` en modo solo lectura. Para utilizar otro origen, cambia ese volumen en `compose.yaml`. Los archivos deben ser legibles por el usuario del contenedor. No se modifica el FIT original. Los archivos idénticos se deduplican salvo cuando tienen datos propios que deben conservarse.

Para GEOID, se puede utilizar el proyecto externo [onelap-fit-export](https://github.com/just-nobody/onelap-fit-export). Configura sus credenciales y descargas por separado. Ciclorutas no instala el sincronizador ni programa su ejecución. `bash descargar_historial.sh` reutiliza su configuración para descargar el historial completo a `fit-history/` sin reenviarlo a Endurain; protege `config-history.ini` y `.onelap-history-state.json`. Endurain es independiente y opcional.

## Fotografías

Si Immich está publicado en el puerto 2283 del servidor Docker, utiliza `IMMICH_URL=http://host.docker.internal:2283`, o una dirección alcanzable desde el contenedor. Crea una clave de lectura y descarga de activos. Las fotos con GPS tomadas durante la actividad y a menos de 200 metros del recorrido se importan como copias JPEG. La revisión se realiza cada 15 minutos y se vuelven a comprobar rutas de los últimos siete días. El botón de búsqueda permite revisar todo el historial. Las fotos importadas y eliminadas no se recrean automáticamente. Las originales no se modifican.

## Mapas y meteorología

Los mapas predeterminados son Immich Light y Dark. Requieren WebGL e Internet; si falla la carga inicial se emplea CARTO (si se dispone de clave) o CyclOSM. Consulta [Privacidad](PRIVACIDAD.md) para las limitaciones de los proveedores. Las consultas meteorológicas usan un punto central aproximado y se reintentan después de una hora cuando fallan.

## Diagnóstico

```sh
docker compose ps
docker compose logs --tail=100 ciclorutas
docker compose logs -f ciclorutas
```

Docker conserva hasta tres archivos de registro de aproximadamente 5 MB cada uno. Los sucesos de aplicación incluyen arranque, detección de rutas, errores de lectura, importación de fotos y cambios de papelera. Los mensajes ordinarios no contienen nombres de actividades, coordenadas ni claves. Los registros de errores internos de las dependencias pueden contener detalles adicionales; revísalos antes de compartirlos. Las copias tienen su propio registro si se redirige la salida del cron. Un estado unhealthy no provoca por sí solo un reinicio automático.

## Acceso desde 3.4.0

El usuario administrador es `admin`. Si no se configura `CICLORUTAS_ADMIN_PASSWORD_HASH`, se genera una contraseña aleatoria persistente en `data/.admin-password` (permisos 0600). La clave de sesión se conserva en `data/.session-key`. No compartas ninguno de estos archivos. Para definir una contraseña propia, genera un hash Werkzeug con `docker compose run --rm --no-deps --entrypoint python ciclorutas -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))'` y guárdalo entre comillas simples en `.env` como `CICLORUTAS_ADMIN_PASSWORD_HASH`. Recrea el contenedor. Activa `CICLORUTAS_SECURE_COOKIE=1` solo cuando accedas exclusivamente por HTTPS. La demo `demo / demo` tiene datos temporales independientes por sesión; no usa Immich ni los FIT privados. Sus rutas son ilustrativas y no aptas para navegación.
