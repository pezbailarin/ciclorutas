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

## Archivos de configuración y actividades

`.env` conserva la configuración del contenedor, Immich, mapas y respaldos externos. No sobrescribas este archivo ni lo publiques. Desde 3.6.3, el menú Ciclorutas → Configuración permite vincular opcionalmente OnelapFit internacional, comprobar la conexión y ajustar frecuencia, arranque y sincronización manual. La cuenta y la contraseña se almacenan cifradas con Fernet en SQLite, con clave local `data/.onelap-key` (0600). La contraseña no se muestra ni se devuelve al navegador. No se guarda ningún secreto en Git. La cuenta demo no puede usar la integración. Usa HTTPS de confianza para introducir las credenciales.

El primer análisis consulta todo el histórico; las siguientes consultas ordinarias revisan los últimos 30 días y una vez cada siete días vuelven al histórico completo. Los archivos existentes se conservan; una revisión completa comprueba también su tamaño y CRC. Los errores se reintentan en una comprobación posterior. No hay cron adicional. El sincronizador usa una API no oficial de OnelapFit; los cambios del proveedor pueden exigir adaptar el cliente. No hay envío a Endurain.

Los originales se guardan en `data/fits/` (OnelapFit y originales externos migrados), `data/history/` (histórico migrado) y `data/imports/` (importaciones manuales). Se preserva el nombre de archivo que determina la identidad de las actividades existentes. No se modifica el FIT original. Los archivos idénticos se deduplican salvo cuando tienen datos propios que deben conservarse. La desvinculación no borra archivos. Las copias portables incluyen todos estos directorios, pero no credenciales; vuelve a vincular Onelap tras restaurar.

Si vienes de 3.6.2, consulta [la migración](MIGRACION-3.6.3.md) antes de retirar `onelap-fit-export` o `fit-history`. Los antiguos INI y cron ya no se necesitan en Ciclorutas, pero pueden seguir siendo necesarios para Endurain u otros servicios. El diagrama de sincronización anterior se conserva como documentación histórica.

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


## Perfil y apariencia desde 3.6.3.1

En Configuración → Perfil, el administrador puede editar nombre, fecha de nacimiento, altura, peso y frecuencias cardíacas opcionales; el avatar se cambia pulsando la imagen. Se guardan en la tabla `user_settings` de SQLite, incluida en los respaldos. La contraseña actual debe verificarse y la nueva tener al menos 10 caracteres. Tras cambiarla desde la interfaz, su hash almacenado en SQLite pasa a tener prioridad sobre `CICLORUTAS_ADMIN_PASSWORD_HASH` o `data/.admin-password`; las otras sesiones de administrador dejan de ser válidas. No se almacena la nueva contraseña en texto plano. Una restauración con ese hash requiere la contraseña vigente al hacer la copia. Si se restaura una copia anterior al cambio, se aplican las credenciales de arranque de aquella instalación.

La pestaña Apariencia guarda preferencias en el servidor para el administrador y localmente, con claves separadas, para la demo. Las opciones se aplican a la vista principal; se mantiene el acceso rápido al tema y la cartografía. La demo conserva `demo/demo`, su perfil fijo y no tiene acceso a vinculaciones ni a datos privados. No es necesario detener ni cambiar `onelap-fit-export` o Endurain; Ciclorutas ya no depende de ellos.
