# Privacidad y dependencias externas

Ciclorutas se aloja localmente, pero no es una aplicación totalmente desconectada.

- **Meteorología:** Open-Meteo recibe la latitud y longitud del punto de referencia central, redondeadas a dos decimales (aprox. 1,1 km entre pasos de latitud y 0,85 km de longitud a latitudes medias), y fecha de consulta UTC. El programa selecciona la hora más cercana de la respuesta. No se envían nombres, fotografías ni FIT. Las consultas siguen activas por defecto. Para impedir nuevas consultas, establecer `CICLORUTAS_WEATHER=0` en `.env` y recrear el contenedor. Los datos previos se conservan. El redondeo no garantiza anonimato ni revoca datos enviados anteriormente. Los FIT y perfiles no cambian de precisión.
- **Mapas:** los proveedores de mapas y capas reciben solicitudes de teselas/estilos asociadas al área y zoom visibles y la IP del cliente. Immich Light/Dark siguen disponibles por defecto; no se ha confirmado autorización general del servidor de Immich para aplicaciones externas. Para desactivar esos estilos, establecer `CICLORUTAS_IMMICH_LIGHT_STYLE=` y `CICLORUTAS_IMMICH_DARK_STYLE=` en `.env` y recrear el contenedor. Se mantienen mapas alternativos. Elegir un proveedor distinto no equivale a navegar sin solicitudes externas.
- **Bibliotecas:** Leaflet y MapLibre se sirven localmente. Los paquetes MapLibre se descargan durante el build desde el registro npm y se contrastan con hashes SHA-512 fijados (coincidentes con los lockfiles publicados por OpenStreetMap). No se ejecutan scripts de instalación npm. Si el hash no coincide, el build falla; no se vuelve al CDN. Referencias: https://git.openstreetmap.org/rails.git/blob/cc0297185f0ca64ce0b5ba06f2797b4d65bbc89b:/yarn.lock y https://git.openstreetmap.org/rails.git/blob/d57114c8653a6d457b9e872a2fb0646dff3a7edf:/yarn.lock.
- **Immich personal:** la integración usa el servidor configurado para importar fotografías. No publica fotos en Open-Meteo ni en los proveedores de mapas. La configuración web se cifra con Fernet y su clave local no se incluye en el backup comprimido; la clave API no se devuelve al navegador.
- **OnelapFit:** integración opcional, API no oficial. El servidor de Ciclorutas se autentica con tu cuenta en el servicio internacional y descarga los FIT mediante URLs firmadas. Las credenciales se cifran localmente con una clave separada de permisos 0600; no se incluyen en respaldos portables ni se envían a la demo. La protección depende también de los permisos del servidor: usa HTTPS y no compartas `data/` ni sus secretos.
- **Acceso:** Ciclorutas exige autenticación propia. Mantenerlo en red de confianza o Tailscale; no publicar directamente en Internet. La clave de CARTO destinada al navegador es visible para sus usuarios.

Estas medidas no constituyen una auditoría completa de seguridad.

Mobvoi: `.mobvoi-config` y `.mobvoi-key` se guardan localmente con permisos 0600 y se excluyen de los backups comprimidos. Las carpetas completas previas a una restauración pueden conservar ambos archivos; deben protegerse igual que el directorio de datos. El diagnóstico no devuelve el token ni descarga TCX. La sincronización solo descarga actividades elegibles de la cuenta vinculada.

**BRouter:** al elegir un perfil automático, el servidor envía los dos extremos exactos del nuevo tramo y el perfil a https://brouter.de/brouter. El proveedor recibe también la IP pública del servidor; no se envían nombres, credenciales ni el recorrido anterior. El modo Manual no realiza esta consulta.

Las salidas habituales se guardan en la base de datos local (incluidas las copias de seguridad). Al calcular una conexión con BRouter se envían sus coordenadas, al igual que las de los puntos de paso utilizados. No se envían sus nombres.

### Envío de recorridos a OnelapFit
Solo se envían tras confirmación el nombre, descripción y geometría del recorrido elegido a la cuenta vinculada. Se guarda localmente una huella de cuenta/región, huella de geometría, estado e identificador remoto para impedir reenvíos accidentales. Estos registros forman parte de la copia SQLite; las credenciales continúan excluidas.

## HTTPS privado

Tailscale Services o Tailscale Serve termina TLS y limita el acceso a la tailnet según sus políticas. El backend escucha en localhost al activar el script. Se mantiene la autenticación propia. Los certificados públicos pueden revelar el nombre DNS del nodo en registros de transparencia de certificados; no se activa Funnel.

Las cookies de un mismo nombre DNS pueden llegar a servicios de otros puertos. Se utiliza un nombre de cookie propio, pero el aislamiento completo requiere un nombre DNS distinto.

## Exploración de recorridos

La comparación geográfica del Planificador utiliza únicamente datos de actividades y GPX almacenados en el servidor propio. No envía recorridos a terceros para calcular coincidencias. Los vínculos con actividades se almacenan en SQLite y forman parte de las copias de seguridad. Las capas cartográficas siguen utilizando los proveedores elegidos por el usuario.

## Relieve 3D

El navegador solicita teselas de elevación directamente por HTTPS a [IGN/CNIG](https://www.ign.es/web/ign/portal/estilos-de-los-servicios-de-teselas-vectoriales) (CC BY 4.0, atribución IGN/CNIG) o [Mapterhorn](https://mapterhorn.com/data-access/) ([atribuciones y licencias de sus fuentes](https://mapterhorn.com/attribution)). Los proveedores y los servidores de cartografía base (OpenTopoMap, OpenStreetMap o Esri) pueden conocer la IP y el área visualizada. No reciben los archivos de actividad, POI, nombres, métricas ni fotos. No se descargan elevaciones en 2D. No se presume disponibilidad permanente ni uso ilimitado; no se añade precarga, descarga masiva ni almacenamiento persistente. Los servicios pueden cambiar sus condiciones.

## Aplicación instalada (PWA)

El Service Worker solo almacena código público JavaScript/CSS con el identificador de publicación vigente y una página genérica de error de conexión. No almacena HTML autenticado, API, actividades, fotografías, GPX, mapas ni credenciales. La autenticación y las escrituras siguen dependiendo del servidor. Se conservan las preferencias y cookies habituales del navegador; instalar la aplicación no cambia el modelo de autenticación. La caché se separa por origen HTTPS y se retira al activar una nueva publicación. No contiene datos personales ni requiere un borrado de recorridos al cerrar sesión.

El buscador del editor envía a Photon el texto introducido y el centro aproximado del mapa (redondeado a dos decimales). No envía actividades, credenciales ni sensores. Las respuestas se conservan temporalmente en memoria. Photon es un proveedor externo; su disponibilidad y tratamiento de consultas son independientes de Ciclorutas.

Al importar o guardar recorridos planificados con alturas ausentes, o al solicitar completar elevaciones, Ciclorutas descarga teselas de terreno del IGN/CNIG (CC BY 4.0) o [Mapterhorn](https://mapterhorn.com/attribution). Los proveedores reciben las referencias de tesela necesarias, no el GPX, nombres ni credenciales.
