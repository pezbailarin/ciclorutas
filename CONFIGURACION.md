# Configuración e integraciones

Copia `.env.example` a `.env` si todavía no existe. No sobrescribas tu configuración actual. Tras cambiar variables, ejecuta `docker compose up -d`.

| Variable | Uso |
|---|---|
| `CICLORUTAS_UID`, `CICLORUTAS_GID` | Usuario del contenedor; por defecto 1000. |
| `TZ` | Zona horaria; por defecto Europe/Madrid. |
| `CICLORUTAS_WARMUP` | 0 desactiva la preparación anticipada de mapas. |
| `CICLORUTAS_WEATHER` | 0 impide nuevas consultas meteorológicas externas; por defecto 1. |
| `CARTO_API_KEY` | Clave opcional para mapas CARTO, visible en el navegador. |
| `IMMICH_URL`, `IMMICH_API_KEY` | Migración heredada de servidor de fotos y clave; se recomienda la interfaz. |
| `CICLORUTAS_IMMICH_LIGHT_STYLE`, `CICLORUTAS_IMMICH_DARK_STYLE` | Estilos cartográficos personalizados; valor vacío desactiva el correspondiente. |
| `BACKUP_EXTERNAL_MOUNT`, `BACKUP_EXTERNAL_DIR` | Destino externo de copias; véase [Respaldos](RESPALDOS.md). |

## Archivos de configuración y actividades

`.env` conserva la configuración del contenedor, mapas y respaldos externos, además de las variables heredadas de Immich hasta su migración. No sobrescribas este archivo ni lo publiques. el menú Ciclorutas → Configuración permite vincular opcionalmente OnelapFit internacional, comprobar la conexión y ajustar frecuencia, arranque y sincronización manual. La cuenta y la contraseña se almacenan cifradas con Fernet en SQLite, con clave local `data/.onelap-key` (0600). La contraseña no se muestra ni se devuelve al navegador. No se guarda ningún secreto en Git. La cuenta demo no puede usar la integración. Usa HTTPS de confianza para introducir las credenciales.

El primer análisis consulta todo el histórico; las siguientes consultas ordinarias revisan los últimos 30 días y una vez cada siete días vuelven al histórico completo. Los archivos existentes se conservan; una revisión completa comprueba también su tamaño y CRC. Los errores se reintentan en una comprobación posterior. No hay cron adicional. El sincronizador usa una API no oficial de OnelapFit; los cambios del proveedor pueden exigir adaptar el cliente. No hay envío a Endurain.

Los originales se guardan en `data/fits/` (OnelapFit y originales externos migrados), `data/history/` (histórico migrado) y `data/imports/` (importaciones manuales). Se preserva el nombre de archivo que determina la identidad de las actividades existentes. No se modifica el FIT original. Los archivos idénticos se deduplican salvo cuando tienen datos propios que deben conservarse. La desvinculación no borra archivos. Las copias portables incluyen todos estos directorios, pero no credenciales; vuelve a vincular Onelap tras restaurar.

Si conservas una instalación heredada, verifica que los originales estén en `data/fits/` y `data/history/` antes de retirar `onelap-fit-export` o `fit-history`. Conserva una copia independiente de los originales y consulta el historial de cambios si necesitas recuperar una instalación antigua. Los antiguos INI y cron ya no se necesitan en Ciclorutas, pero pueden seguir siendo necesarios para Endurain u otros servicios. El diagrama de sincronización anterior se conserva como documentación histórica.

## Fotografías

Si Immich está publicado en el puerto 2283 del servidor Docker, utiliza `http://host.docker.internal:2283` en Configuración → Integraciones → Immich, o una dirección alcanzable desde el contenedor. Crea una clave de lectura y descarga de activos. Las fotos con GPS tomadas durante la actividad y a menos de 200 metros del recorrido se importan como copias JPEG. La revisión se realiza cada 15 minutos y se vuelven a comprobar rutas de los últimos siete días. El botón de búsqueda permite revisar todo el historial. Las fotos importadas y eliminadas no se recrean automáticamente. Las originales no se modifican.

## Mapas y meteorología

Los mapas predeterminados son Immich Light y Dark. Requieren WebGL e Internet; si falla la carga inicial se emplea CARTO (si se dispone de clave) o CyclOSM. Consulta [Privacidad](PRIVACIDAD.md) para las limitaciones de los proveedores. Las consultas meteorológicas usan un punto central aproximado y se reintentan después de una hora cuando fallan.

## Diagnóstico

```sh
docker compose ps
docker compose logs --tail=100 ciclorutas
docker compose logs -f ciclorutas
```

Docker conserva hasta tres archivos de registro de aproximadamente 5 MB cada uno. Los sucesos de aplicación incluyen arranque, detección de rutas, errores de lectura, importación de fotos y cambios de papelera. Los mensajes ordinarios no contienen nombres de actividades, coordenadas ni claves. Los registros de errores internos de las dependencias pueden contener detalles adicionales; revísalos antes de compartirlos. Las copias tienen su propio registro si se redirige la salida del cron. Un estado unhealthy no provoca por sí solo un reinicio automático.

## Acceso

El usuario administrador es `admin`. Si no se configura `CICLORUTAS_ADMIN_PASSWORD_HASH`, se genera una contraseña aleatoria persistente en `data/.admin-password` (permisos 0600). La clave de sesión se conserva en `data/.session-key`. No compartas ninguno de estos archivos. Para definir una contraseña propia, genera un hash Werkzeug con `docker compose run --rm --no-deps --entrypoint python ciclorutas -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))'` y guárdalo entre comillas simples en `.env` como `CICLORUTAS_ADMIN_PASSWORD_HASH`. Recrea el contenedor. Activa `CICLORUTAS_SECURE_COOKIE=1` solo cuando accedas exclusivamente por HTTPS. La demo `demo / demo` tiene datos temporales independientes por sesión; no usa Immich ni los FIT privados. Sus rutas son ilustrativas y no aptas para navegación.


## Perfil y apariencia

En Configuración → Perfil, el administrador puede editar nombre, fecha de nacimiento, altura, peso y frecuencias cardíacas opcionales; el avatar se cambia pulsando la imagen y se elimina con la papelera situada a su lado. En Seguridad de la cuenta, pulsa Cambiar contraseña para abrir los campos. Se guardan en la tabla `user_settings` de SQLite, incluida en los respaldos. La contraseña actual debe verificarse y la nueva tener al menos 10 caracteres. Tras cambiarla desde la interfaz, su hash almacenado en SQLite pasa a tener prioridad sobre `CICLORUTAS_ADMIN_PASSWORD_HASH` o `data/.admin-password`; las otras sesiones de administrador dejan de ser válidas. No se almacena la nueva contraseña en texto plano. Una restauración con ese hash requiere la contraseña vigente al hacer la copia. Si se restaura una copia anterior al cambio, se aplican las credenciales de arranque de aquella instalación.

La pestaña Apariencia guarda preferencias en el servidor para el administrador y localmente, con claves separadas, para la demo. Las opciones se aplican a la vista principal; se mantiene el acceso rápido al tema y la cartografía. La demo conserva `demo/demo`, su perfil fijo y no tiene acceso a vinculaciones ni a datos privados. No es necesario detener ni cambiar `onelap-fit-export` o Endurain; Ciclorutas ya no depende de ellos.


## Seguridad y mantenimiento

La demo está desactivada si no hay una preferencia guardada. Por seguridad, mantenla desactivada si no la necesitas. Actívala desde Configuración → Sistema. Se permiten dos sesiones simultáneas (incluidas las reservas antes de cargar los ejemplos); caducan tras 30 minutos sin actividad autenticada. Se limpian al siguiente acceso relevante o al desactivar la demo. Reiniciar el proceso también invalida las sesiones demo. No exponer la demo públicamente sin necesidad: los ejemplos consumen RAM, CPU y espacio temporal y el límite no sustituye un límite de tráfico del proxy.

Si existe un hash de administrador en SQLite o en el entorno, el arranque elimina `data/.admin-password`. Sin hash configurado, conserva la contraseña inicial hasta que se cambie desde Perfil. No borres manualmente el archivo mientras siga siendo tu única credencial. La eliminación lógica no garantiza el borrado físico del SSD ni de copias antiguas. Los respaldos comprimidos no incluyen ese archivo, `.session-key`, `.env` ni las credenciales de Onelap; sí incluyen el hash del administrador cuando se guarda en SQLite. Las carpetas completas de seguridad creadas por restore.sh son otra cosa: conservan íntegramente el estado previo, incluidos secretos; protégelas y revisa las antiguas manualmente.

### Tailscale y HTTPS

Ejecuta `./setup-https.sh` en el host, como usuario habitual con Docker y sudo disponibles. Tailscale debe estar conectado, con MagicDNS y HTTPS habilitados. El script comprueba el puerto 10000 en Serve, Funnel y sockets locales, pide confirmación, modifica únicamente `CICLORUTAS_BIND` y `CICLORUTAS_SECURE_COOKIE` en `.env`, recrea Ciclorutas y configura Serve privado. No usa Funnel ni reset. Verifica salud, certificado y cookies por HTTPS. La URL utiliza el DNS real del nodo y el puerto 10000. No publica el backend HTTP fuera de localhost. Docker y las políticas de red de la tailnet deben estar actualizados; comprobar acceso desde otro dispositivo y ausencia de acceso directo por LAN. La autenticación de Ciclorutas sigue siendo obligatoria.

`./setup-https.sh --verify` verifica el estado; `./setup-https.sh --rollback` retira solo el Serve identificado como propio y recupera las dos variables anteriores (puede reabrir HTTP en LAN). Si hay un error intermedio se conserva `.env.https-state` para permitir revertir; no borrar este archivo mientras se use la configuración. No se guarda una copia de las credenciales. Si el puerto está ocupado, el script se detiene sin sobrescribirlo. No ejecutar dos configuraciones de Tailscale simultáneamente. Sin ejecutar el script se conserva la configuración HTTP previa por compatibilidad. Un proxy distinto puede usar la misma publicación local y cookies seguras, pero debe configurarse manualmente. No se aplica HSTS global al nombre compartido con otros servicios.

La cookie se llama `ciclorutas_session` para evitar colisiones con otras aplicaciones. Habrá que iniciar sesión de nuevo. Los navegadores no aíslan cookies por puerto: los otros servicios HTTPS del mismo nombre DNS pueden recibirla. Solo utilizar esta topología si esos servicios son de confianza; para aislamiento completo, usar un nombre DNS independiente. No confiar en Tailscale como sustituto de la autenticación.

La limitación de autenticación usa la IP de la conexión, no `X-Forwarded-For`, `Forwarded` ni `X-Real-IP`. Detrás de un proxy puede agrupar a varios usuarios en la misma IP y provocar bloqueos compartidos. No se habilita ProxyFix sin conocer y aislar la topología real. El límite es en memoria, por proceso, y se reinicia al reiniciar el servicio. Se separan los intentos demo y administrador. Si se publica externamente, añadir protección de tráfico en el perímetro y validar explícitamente qué proxy puede suministrar la identidad del cliente.

La CSP en modo Report-Only no bloquea recursos ni envía informes a terceros. Consultar la consola del navegador durante el uso de cada mapa, fotos, importación y exportación. La política candidata admite HTTPS externo, estilos y scripts inline y workers blob; no es una política estricta contra XSS. No pasar a modo obligatorio hasta validar los orígenes y recursos en los dispositivos reales.

Sistema muestra la edad de la última ejecución completa sin fotos ausentes y con copia externa correcta cuando se haya configurado. Tras actualizar, ejecutar backup.sh para generar el primer registro. El umbral es 36 horas. No es una comprobación continua de integridad; las copias antiguas visibles no se consideran confirmadas retroactivamente.

### Immich

En Configuración → Integraciones → Immich → Configuración de la conexión, introduce una URL base HTTP(S) alcanzable desde el contenedor (sin `/api`, sin parámetros ni credenciales incrustadas), una clave API de lectura y descarga, y activa la integración. La prueba comprueba el permiso de búsqueda; no descarga imágenes ni guarda cambios. La búsqueda real verifica los permisos de descarga. Guardar no requiere reiniciar Docker. No se siguen redirecciones HTTP; utiliza la URL final del servidor.

Si existían `IMMICH_URL` e `IMMICH_API_KEY`, se migran al primer arranque a `data/.immich-config` (Fernet) con `data/.immich-key`, ambos 0600. Se conserva la configuración guardada aun cuando cambien las variables de entorno. Tras confirmar conexión, persistencia y funcionamiento, elimina exclusivamente esas dos variables de tu `.env` y recrea el contenedor para retirar también los valores antiguos de su entorno. No borres las variables de estilo cartográfico. No se modifica automáticamente `.env`. Si hay una búsqueda en curso, espera a que termine antes de cambiar los ajustes. Usa HTTPS de confianza al introducir secretos desde el navegador. Si cambias de servidor, introduce una nueva clave; no se reutiliza la anterior.


### Mobvoi

En Configuración → Integraciones → Mobvoi → Configurar, conserva las credenciales ya guardadas o introduce ACCOUNT_ID y WW_TOKEN y pulsa Guardar credenciales. Comprobar listado consulta el intervalo elegido sin descargar TCX. Las credenciales validadas muestran Conectado incluso si el listado es parcial. Solo aparecen actividades de ciclismo, con distancia en kilómetros, tiempo en movimiento y motivo de descarte. Verde indica que se puede importar; gris, que no cumple los requisitos; rojo, un fallo.

Sincronizar ahora utiliza el intervalo seleccionado y sincroniza primero OnelapFit si está vinculado. Solo descarga ciclismo de 15 km o más, sin solapamiento temporal con ningún original existente y sin importación previa. Si los datos son insuficientes para descartar un solapamiento, no descarga. La sincronización diaria es opcional, desactivada inicialmente; al habilitarla y guardar, revisa los últimos siete días. El primer intento puede empezar tras unos segundos. Los TCX se conservan en data/imports y se respaldan junto a los otros originales. No modifica Ticwatch_analyzer ni fusiona actividades. Las incorporaciones posteriores de OnelapFit se gestionan con el sistema de duplicados existente.

Las consultas están limitadas a 100 páginas y unos 65 segundos de listado, con reducción de tamaño de página si la respuesta supera 2 MiB. Una consulta parcial no certifica que se haya revisado todo el intervalo. El estado de la conexión es independiente del resultado. Para introducir credenciales usa una conexión de confianza, preferiblemente HTTPS. El token y la clave local quedan fuera de las copias comprimidas; las carpetas completas previas a una restauración pueden conservarlos.

### Relieve 3D

No requiere configuración ni claves nuevas. IGN/CNIG proporciona el relieve de España en Terrain RGB (teselas de 512 px, zoom 5–15); Mapterhorn proporciona cobertura internacional en Terrarium. La elección es aproximada por área y se recurre a Mapterhorn si falla IGN. Consulta [Privacidad](PRIVACIDAD.md). El modo oscuro usa una variante oscurecida del mapa claro.

## Aplicación instalable

Utiliza el mismo origen HTTPS privado de Tailscale Services (443) o Tailscale Serve (por ejemplo, puerto 10000) en todos los dispositivos donde quieras instalar Ciclorutas. El manifest y el Service Worker se sirven desde la raíz de ese origen. No hace falta configurar puertos, variables ni contenedores adicionales. El acceso HTTP convencional continúa disponible según la configuración existente, pero la instalación requiere un contexto seguro (HTTPS o localhost para desarrollo). No se utiliza Funnel.

### Alternativa privada: Tailscale Services

Si ya dispones de un servicio privado, puedes utilizar un nombre DNS independiente y HTTPS en el puerto 443. Mantén el backend publicado exclusivamente en localhost y las cookies seguras. En el panel de administración de Tailscale, crea y autoriza el servicio, asigna el host y limita su acceso mediante las políticas de la tailnet. Por ejemplo, para un servicio previamente creado llamado `svc:ciclorutas`, el proxy local se anuncia con `sudo tailscale serve --service=svc:ciclorutas --https=443 http://127.0.0.1:8097` (ajusta el puerto interno a tu instalación). Aprueba el anuncio cuando corresponda y comprueba el origen HTTPS asignado. No ejecutes este comando si ya funciona el servicio. No es necesario retirar Serve ni modificar otros servicios Funnel. El asistente existente continúa dedicado a Serve.

### Búsqueda geográfica

El editor consulta el servidor público Photon (https://photon.komoot.io/) mediante el backend, con prioridad aproximada al centro del mapa. No requiere clave ni contenedor adicional. Las búsquedas se realizan al pulsar Buscar o Intro, con caché temporal en memoria y límite de frecuencia compartido. El servicio externo puede limitar peticiones o estar temporalmente indisponible; esto no impide editar manualmente ni usar BRouter. Datos © OpenStreetMap contributors (ODbL).
