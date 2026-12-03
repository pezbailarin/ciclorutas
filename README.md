# Ciclorutas

Tu archivo personal de rutas en bicicleta. Consulta tus recorridos en un mapa, analiza tus salidas y conserva recuerdos mediante anotaciones y fotografías. Se instala en tu propio servidor y funciona desde el navegador del ordenador o móvil.

## Características

- Historial de actividades, búsqueda, calendario y estadísticas.
- Mapas de rutas individuales, recorridos conjuntos y mapa de calor.
- Perfil de altitud, velocidad y sensores disponibles en el ciclocomputador.
- Puntos de interés, fotografías, anotaciones y exportación GPX.
- Sincronización nativa opcional con OnelapFit y originales internos.
- Integración opcional con Immich y datos meteorológicos estimados.
- Copias de seguridad y restauración.

## Instalación

Necesitas un equipo Linux con Docker Compose, Python 3 (para las copias) y archivos de actividades FIT, GPX o TCX. Una Raspberry Pi es suficiente. No es obligatorio utilizar un GEOID ni Endurain.

Descarga el proyecto y abre una terminal en su carpeta. Ejecuta:

```sh
mkdir -p data backups
cp -n .env.example .env
chmod 600 .env
```

Comprueba `id -u` e `id -g`. Si no son 1000, ajusta los dos valores correspondientes en `.env`. La carpeta `data` debe ser escribible por ese usuario. Importa archivos desde Mis rutas o vincula OnelapFit en Configuración. Los originales se almacenan en `data/`.

```sh
docker compose up -d --build
docker compose ps
```

Abre `http://IP-DEL-SERVIDOR:8097` en tu navegador. La primera instalación necesita Internet. Desde 3.4.0 se requiere iniciar sesión. Usuario `admin`; contraseña inicial generada en `data/.admin-password` (consulta con `cat data/.admin-password`). La demo usa `demo / demo` cuando se habilita en Configuración → Sistema (desactivada por defecto). No publiques directamente en Internet: utiliza HTTPS mediante un proxy de confianza o Tailscale.

## Actualizar

**De 3.6.2 o anterior a 3.6.3: sigue obligatoriamente [MIGRACION-3.6.3.md](MIGRACION-3.6.3.md) antes de recrear Docker.** Las copias anteriores no incluían los originales externos.

Desde la carpeta de la instalación, ejecuta `./backup.sh` y `docker compose stop`. Extrae el contenido de la carpeta del nuevo ZIP sobre la instalación conservando `.env`, `data/`, `fit-history/` y `backups/` (o actualiza el código con Git si utilizas un repositorio). Ejecuta `docker compose up -d --build` y recarga el navegador.

## Más información

- [Manual de uso](MANUAL.md)
- [Configuración e integraciones](CONFIGURACION.md)
- [Copias de seguridad y recuperación](RESPALDOS.md)
- [Privacidad y seguridad](PRIVACIDAD.md)
- [Desarrollo, pruebas y GitHub](DESARROLLO.md)
- [Historial de cambios](CHANGELOG.md)

## Planificador (3.9.0)

Catálogo independiente de recorridos GPX, con filtros, favoritos, etiquetas, mapa, perfil, exportación y papelera. No afecta al kilometraje deportivo. El editor de geometría y envío a OnelapFit se incorporarán en versiones posteriores.

## Editor de recorridos (3.9.1.1)
Desde Planificador, Nueva ruta o Editar recorrido permite añadir puntos manualmente, invertir, recortar, cerrar un circuito y cambiar su inicio, con deshacer/rehacer. Los cambios se guardan como revisiones independientes. Se puede editar el nombre desde la cabecera. Exportar GPX devuelve el original sin cambios mientras la geometría no se haya editado (incluido su nombre interno); tras editarla genera un GPX del recorrido vigente. Descargar GPX original conserva siempre los bytes originales. Los puntos manuales no tienen elevación conocida. Selecciona Gravel, Carretera, MTB o Cicloturismo para calcular cada nuevo tramo con BRouter remoto, o Manual para líneas rectas. El recorrido previo se conserva. BRouter puede ajustar los extremos a vías cercanas (hasta 100 m); revisa las conexiones en el mapa. Si falla el servicio, el borrador no cambia. Cancela o pulsa × para salir; los cambios pendientes requieren confirmación.
