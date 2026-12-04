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

## Variantes de recorridos (3.9.1.3)

En el editor de una ruta existente, **Guardar** actualiza esa ruta y **Guardar como nueva ruta** crea una variante con nombre propio sin cambiar la anterior. En Detalles, **Duplicar ruta** copia el recorrido vigente sin entrar al editor. Se copian la descripción, modalidad, etiquetas y favorito; la nueva ruta tiene identificador e historial propios y conserva el GPX original byte a byte. Eliminar una copia no afecta a las demás. La importación normal sigue detectando GPX idénticos.

## Editor de recorridos (3.9.1.2)
Desde Planificador, Nueva ruta o Editar recorrido permite añadir puntos manualmente, invertir, recortar, cerrar un circuito y cambiar su inicio, con deshacer/rehacer. Los cambios se guardan como revisiones independientes. Se puede editar el nombre desde la cabecera. Exportar GPX devuelve el original sin cambios mientras la geometría no se haya editado (incluido su nombre interno); tras editarla genera un GPX del recorrido vigente. Descargar GPX original conserva siempre los bytes originales. Los puntos manuales no tienen elevación conocida. Selecciona Gravel, Carretera, MTB o Cicloturismo para calcular cada nuevo tramo con BRouter remoto, o Manual para líneas rectas. El recorrido previo se conserva. BRouter puede ajustar los extremos a vías cercanas (hasta 100 m); revisa las conexiones en el mapa. Si falla el servicio, el borrador no cambia. Cancela o pulsa × para salir; los cambios pendientes requieren confirmación.

### Edición avanzada (3.9.1.2)

- Modificar tramo intermedio: pulsa dos vértices del mismo segmento, añade hasta diez puntos de paso opcionales en orden de marcha y pulsa Calcular tramo. El exterior del intervalo queda intacto.
- Conservar entre dos puntos: recorta ambos extremos, manteniendo los saltos de segmento.
- Guardar punto de salida: escribe un nombre y pulsa el mapa. Se guarda inmediatamente en SQLite, independientemente de Guardar recorrido. En Salidas y unión de rutas puedes eliminarlo.
- Ida y vuelta: selecciona una salida habitual y conecta ambos extremos del recorrido. Unir al final: selecciona otra ruta del catálogo y calcula la conexión entre ambas. La segunda ruta queda intacta.
- Las operaciones geométricas avanzadas se deshacen en un único paso. Si falla un cálculo, no se aplica ningún cambio. BRouter recibe los extremos de cada tramo; puede ajustar los puntos a vías cercanas. Manual no usa la red.


## Salida y ubicación actual (3.9.1.4)

En el editor, selecciona **Establecer salida** y pulsa sobre el mapa. En una ruta nueva fija el primer punto y pasa a Añadir al final. En un circuito exactamente cerrado selecciona un punto del trazado para cambiar su inicio sin alterar su geometría ni sentido. En rutas abiertas añade una conexión al inicio según el perfil elegido. Los marcadores identifican Salida y Fin (o Salida / Fin).

El botón de ubicación, bajo el zoom, solo centra el mapa, sin marcador ni círculo. No modifica la ruta. Para usar la posición como salida, centra el mapa y selecciona Establecer salida. En circuitos cerrados la posición debe estar cerca del trazado. El navegador requiere un contexto seguro (HTTPS o localhost) y permiso de ubicación. No se guarda ni se transmite la posición al servidor al centrar el mapa; al calcular un tramo con BRouter se envían los puntos necesarios. HTTPS se implantará en la PWA.

## Envío de recorridos (3.9.2)

En la ficha del Planificador, pulsa Enviar a OnelapFit y confirma. Se genera un GPX de navegación con el nombre y geometría vigentes, se valida localmente y mediante la previsualización remota y se envía a la cuenta vinculada. Comprueba el recorrido en la aplicación OnelapFit y transfiérelo al ciclocomputador desde ella. No se toca el GPX original ni las actividades.

El identificador remoto y la huella de la geometría se guardan en SQLite; no se repite un envío idéntico registrado por Ciclorutas. Si cambia el trazado se permite crear otra ruta remota, no sobrescribir la anterior. Si el resultado del guardado es incierto, se bloquea el reenvío del mismo trazado para evitar duplicados; verifica la aplicación OnelapFit. No se consultan rutas subidas por otros medios ni se borra ninguna ruta remota. La exportación manual sigue disponible. No disponible en demo. API no oficial, sujeta a cambios. Referencia MIT: https://github.com/czdanika/onelapfit-sync (protocolo GPX preview/save); referencia complementaria MIT: https://github.com/jeromecornet/magpx (flujo antiguo basado en Mapbox, no incorporado).

## HTTPS privado (3.9.3)

Después de actualizar y pasar las pruebas, ejecuta `./setup-https.sh` en la Raspberry. Configura Tailscale Serve privado en el puerto 10000, verifica TLS y cookies y conserva los servicios existentes. Consulta CONFIGURACION.md para reversión y comprobaciones.
