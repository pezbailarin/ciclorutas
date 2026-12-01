# Ciclorutas

Tu archivo personal de rutas en bicicleta. Consulta tus recorridos en un mapa, analiza tus salidas y conserva recuerdos mediante anotaciones y fotografías. Se instala en tu propio servidor y funciona desde el navegador del ordenador o móvil.

## Características

- Historial de actividades, búsqueda, calendario y estadísticas.
- Mapas de rutas individuales, recorridos conjuntos y mapa de calor.
- Perfil de altitud, velocidad y sensores disponibles en el ciclocomputador.
- Puntos de interés, fotografías, anotaciones y exportación GPX.
- Integración opcional con Immich y datos meteorológicos estimados.
- Copias de seguridad y restauración.

## Instalación

Necesitas un equipo Linux con Docker Compose, Python 3 (para las copias) y archivos de actividades FIT, GPX o TCX. Una Raspberry Pi es suficiente. No es obligatorio utilizar un GEOID ni Endurain.

Descarga el proyecto y abre una terminal en su carpeta. Ejecuta:

```sh
mkdir -p data fit-history backups
cp -n .env.example .env
chmod 600 .env
```

Comprueba `id -u` e `id -g`. Si no son 1000, ajusta los dos valores correspondientes en `.env`. La carpeta `data` debe ser escribible por ese usuario. Importa archivos desde Mis rutas, colócalos en `fit-history/`, o configura tu carpeta de sincronización según [Configuración](CONFIGURACION.md).

```sh
docker compose up -d --build
docker compose ps
```

Abre `http://IP-DEL-SERVIDOR:8097` en tu navegador. La primera instalación necesita Internet. Desde 3.4.0 se requiere iniciar sesión. Usuario `admin`; contraseña inicial generada en `data/.admin-password` (consulta con `cat data/.admin-password`). La demo usa `demo / demo`. No publiques directamente en Internet: utiliza HTTPS mediante un proxy de confianza o Tailscale.

## Actualizar

Desde la carpeta de la instalación, ejecuta `./backup.sh` y `docker compose stop`. Extrae el contenido de la carpeta del nuevo ZIP sobre la instalación conservando `.env`, `data/`, `fit-history/` y `backups/` (o actualiza el código con Git si utilizas un repositorio). Ejecuta `docker compose up -d --build` y recarga el navegador.

## Más información

- [Manual de uso](MANUAL.md)
- [Configuración e integraciones](CONFIGURACION.md)
- [Copias de seguridad y recuperación](RESPALDOS.md)
- [Privacidad y seguridad](PRIVACIDAD.md)
- [Desarrollo, pruebas y GitHub](DESARROLLO.md)
- [Historial de cambios](CHANGELOG.md)
