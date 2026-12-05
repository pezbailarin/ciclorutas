# Ciclorutas

**Tus salidas en bicicleta, tus estadísticas y tus próximos recorridos, en tu propio servidor.**

Ciclorutas es una aplicación web autohospedada para organizar, analizar y planificar rutas en bicicleta. Está pensada especialmente para usuarios de ciclocomputadores compatibles con OnelapFit que desean automatizar la gestión de sus actividades y preparar nuevos recorridos desde una única aplicación.

No es obligatorio utilizar OnelapFit: también puedes importar tus actividades directamente mediante archivos FIT, GPX y TCX. Ciclorutas funciona de forma independiente, sin necesidad de Endurain ni de sincronizadores externos.

Se instala con Docker en un servidor propio. Puedes utilizarla desde el navegador o instalarla como aplicación (PWA) en el móvil, la tableta o el ordenador mediante HTTPS. Ciclorutas requiere conexión al servidor.

![Recorrido gravel sobre relieve 3D del IGN, con perfil de altura y ficha del recorrido](docs/screenshots/relieve-3d.webp)

*Visualización tridimensional de un recorrido planificado, con cartografía topográfica, relieve real del IGN y perfil de elevación.*

![Vista de actividades de Ciclorutas](docs/screenshots/actividades.webp)

## Integración con OnelapFit

La integración nativa con OnelapFit permite automatizar la gestión de tus salidas:

- Descargar el histórico de actividades y sincronizar automáticamente las nuevas salidas.
- Conservar los archivos originales en tu servidor.
- Consultar y analizar los datos registrados por el ciclocomputador.
- Crear o modificar recorridos y enviarlos directamente a tu cuenta de OnelapFit para transferirlos al ciclocomputador desde su aplicación móvil.

Una vez vinculada la cuenta, no necesitas exportar e importar manualmente cada actividad. La integración utiliza una API no oficial de OnelapFit internacional, por lo que su disponibilidad depende del servicio externo.

## Características

### Actividades y análisis deportivo

- Historial de salidas, búsqueda, filtros y calendario.
- Cartografía interactiva 2D y relieve real 3D, perfiles de altura y mapa de calor.
- Análisis de distancia, desnivel, velocidad, frecuencia cardíaca, cadencia y potencia, según los datos disponibles.
- Estadísticas históricas, récords personales, zonas deportivas y objetivos.
- Comparación de actividades y gestión de registros duplicados.
- Gestión de bicicletas, kilometraje, mantenimiento y gastos.

![Gestión de bicicletas](docs/screenshots/bicicletas.webp)

### Planificador de recorridos

- Catálogo independiente de rutas con favoritos, etiquetas y modalidades.
- Visualización 3D del terreno antes de salir.
- Importación y exportación GPX, conservando el archivo original.
- Creación y edición de recorridos mediante BRouter, con perfiles gravel, carretera, MTB y cicloturismo, además de trazado manual.
- Modificación de tramos sin recalcular el resto de la ruta.
- Búsqueda geográfica de lugares y direcciones, con incorporación de puntos de paso al recorrido.
- Ubicaciones favoritas, cierre de rutas, ida y vuelta por el mismo camino, recorte, inversión y combinación de recorridos.
- Recuperación de elevaciones ausentes y cálculo de desniveles sin alterar el trazado.
- Duplicación y creación de variantes sin alterar el recorrido de partida.
- Envío de recorridos a OnelapFit.
- Exploración de caminos aparentemente nuevos, superposición con el mapa de calor y comparación de recorridos previstos y realizados.

![Editor de recorridos](docs/screenshots/planificador.webp)

Las rutas del Planificador no se contabilizan en las estadísticas de las actividades realizadas.

### Fotografías, integraciones y datos personales

- Anotaciones, puntos de interés y fotografías asociados a las rutas.
- Integración opcional con Immich para incorporar fotografías de las salidas automáticamente.
- Integración complementaria con Mobvoi para recuperar actividades de ciclismo que no estén ya registradas.
- Información meteorológica estimada, temas claro y oscuro e interfaz adaptable.
- Autenticación propia, credenciales de integraciones cifradas y copias de seguridad de los datos y archivos originales.

## Instalación

### Requisitos

Un equipo Linux con Docker, Docker Compose y Python 3 para las herramientas de mantenimiento. Se necesita conexión a Internet para la instalación y los servicios externos. Una Raspberry Pi es suficiente.

### Puesta en marcha

Descarga el repositorio y ejecuta:

```sh
git clone https://github.com/pezbailarin/ciclorutas.git
cd ciclorutas
mkdir -p data backups
cp -n .env.example .env
chmod 600 .env
```

Consulta `id -u` e `id -g`. Si no son 1000, ajusta `CICLORUTAS_UID` y `CICLORUTAS_GID` en `.env`. La carpeta `data/` debe ser escribible por el usuario configurado.

```sh
docker compose up -d --build
docker compose ps
```

Abre `http://IP-DEL-SERVIDOR:8097` desde tu red local. El usuario inicial es `admin` y la contraseña se genera automáticamente:

```sh
cat data/.admin-password
```

### Acceso seguro mediante HTTPS

Si utilizas Tailscale, puedes configurar el acceso HTTPS privado sin abrir puertos en el router ni instalar un proxy adicional. Con Tailscale conectado y MagicDNS y HTTPS habilitados, ejecuta en el servidor:

```sh
./setup-https.sh
```

El asistente configura Tailscale Serve y muestra la dirección de acceso. También es posible utilizar Tailscale Services con un nombre DNS propio o utilizar otro proxy inverso de confianza; consulta la documentación de configuración.

No publiques directamente el puerto HTTP en Internet. Utiliza HTTPS antes de introducir credenciales de integraciones. La geolocalización del navegador requiere un contexto seguro y permiso del usuario.

### Configuración inicial

Desde el menú Configuración puedes vincular OnelapFit y ajustar la sincronización automática, conectar Immich o Mobvoi y personalizar tu perfil. Si no utilizas ninguna integración, importa tus archivos desde la interfaz de actividades.

La cuenta de demostración es opcional, está desactivada por defecto y utiliza datos aislados de los del administrador.

## Documentación

- [Manual de uso](MANUAL.md)
- [Configuración e integraciones](CONFIGURACION.md)
- [Copias de seguridad y recuperación](RESPALDOS.md)
- [Privacidad y seguridad](PRIVACIDAD.md)
- [Historial de cambios](CHANGELOG.md)

