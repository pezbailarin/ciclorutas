# Manual de uso

## Primer acceso

En una instalación nueva, abre `http://localhost:8097` desde el servidor o mediante un túnel SSH. Elige la contraseña de `admin` (mínimo 8 caracteres). La configuración inicial solo se realiza una vez. La cuenta `demo / demo` permite probar la aplicación con datos temporales. Desactívala desde Configuración → Sistema cuando no sea necesaria.

## Instalar Ciclorutas como aplicación

Abre la dirección HTTPS privada de Ciclorutas (Tailscale Services o Tailscale Serve) con Tailscale conectado. No uses la dirección HTTP de la red local para instalarla.

- Android: Chrome, menú de Ciclorutas **Instalar aplicación** cuando aparezca, o menú del navegador **Instalar aplicación** / **Añadir a pantalla de inicio**.
- iPhone y iPad: Safari, **Compartir → Añadir a pantalla de inicio**. Activa **Abrir como app web** si aparece.
- Escritorio: Chrome o Edge, opción de instalación en la barra de direcciones o menú; Safari en macOS, **Archivo → Añadir al Dock**, si está disponible.

La aplicación instalada sigue necesitando conexión a tu servidor. No descarga recorridos, fotografías ni mapas para uso offline. Si falla el acceso al iniciar, aparece una pantalla de reintento una vez activado el Service Worker. Si la conexión se pierde durante el uso, las operaciones que necesiten el servidor no podrán completarse.

Al detectar una actualización se ofrece **Actualizar** o **Más tarde**. Guarda tus cambios y termina las operaciones abiertas antes de actualizar. Si tienes otras ventanas de Ciclorutas abiertas, ciérralas primero. Cerrar todas las ventanas y volver a abrir la aplicación también aplica la actualización. No es necesario reinstalarla.


## Explorar las rutas

Selecciona una actividad en el listado para ver su trazado, estadísticas y perfil. Un punto ámbar identifica las rutas pendientes de personalizar hasta que cambies su nombre, añadas una anotación o edites un punto de interés. Las fotos automáticas no cambian este estado. Puedes buscar por nombre, fecha, anotaciones o puntos de interés, y ordenar por los criterios disponibles. El orden Incorporación muestra cuándo se añadió una actividad al archivo, independientemente de cuándo se realizó. Para rutas ya existentes se estima a partir de la fecha del archivo cuando hay un resumen previo. Las anotaciones y los puntos de interés se despliegan desde sus cabeceras; para modificar las notas pulsa Editar. Las anotaciones aparecen plegadas inicialmente, incluso si están vacías. Los interruptores de la cabecera muestran u ocultan los paneles. El calendario filtra por día o mes; vuelve a pulsar su control activo para quitar el filtro. El botón Actualizar vuelve a leer las actividades disponibles.

En el ordenador, las flechas izquierda y derecha permiten pasar a la ruta anterior o siguiente cuando no estás escribiendo ni manipulando el mapa. En el móvil, usa las pestañas Rutas, Mapa, Altura y Detalles.

## Mapas y perfil

El menú Mapa permite elegir el fondo cartográfico y activar capas adicionales. La capa de itinerarios ciclistas permite ajustar su transparencia. Puedes mostrar todas las rutas juntas o usar el mapa de calor para descubrir los lugares que más frecuentas. El menú Trazado permite colorear el recorrido por velocidad, pendiente, altitud, frecuencia cardíaca o cadencia, y añadir marcas cada cinco kilómetros. Los datos dependen de lo que haya registrado el ciclocomputador. El contorno y los segmentos de los trazados coloreados comparten un mismo lienzo durante la animación del zoom.

Mueve el cursor sobre el perfil para localizar el punto correspondiente en el mapa. En el ordenador puedes ajustar la altura del perfil. En móvil, abre Altura y desliza el dedo sobre el gráfico para consultar las mediciones. En ambos casos puedes elegir las curvas que deseas ver. Los temas claro y oscuro recuerdan su mapa seleccionado por separado.

## Anotaciones y puntos de interés

Si otro dispositivo modifica un nombre, una anotación o una ficha planificada mientras la editas, Ciclorutas puede rechazar el guardado para evitar sobrescribir los cambios. Copia el texto que quieras conservar, cancela y actualiza la ficha antes de repetir la edición. Las anotaciones mantienen además su borrador local hasta guardar o cancelar.

Edita el título y la anotación de una ruta desde Detalles. El icono de nota de la tarjeta permite leer la anotación completa; el de cámara o chincheta indica fotografías o puntos de interés.

Pulsa Añadir POI y elige un lugar en el mapa, o pulsa directamente sobre el trazado (mantén pulsado en el móvil). Escribe el nombre y la descripción, elige una categoría y añade una foto opcional. El modo Automático selecciona Fotografía cuando hay una imagen y General en otro caso. Puedes utilizar las coordenadas de una foto que tenga ubicación registrada.

Para mover un punto existente, edítalo, pulsa Situar en mapa, arrástralo, pulsa Usar ubicación y guarda. Cancelar conserva la ubicación original. Los puntos de otras rutas pueden mostrarse desde Mapa → Capas adicionales. Las fotografías se pueden ampliar pulsando sobre ellas.

Si has conectado Immich, las fotos con ubicación tomadas durante la salida y cerca de su trazado pueden aparecer automáticamente. El botón de búsqueda de fotos permite revisar también el historial.

## Estadísticas y tiempo

El icono de barras muestra distancia, tiempo activo, desnivel y número de salidas por semana, mes o año, independientemente del filtro del listado. Las rutas de la papelera no cuentan. El tiempo activo corresponde al temporizador del dispositivo; no necesariamente al tiempo en movimiento.

La temperatura procede del ciclocomputador, cuando está disponible. El viento y el estado del cielo son estimaciones de un lugar y momento representativos de la salida, no mediciones de todo el recorrido. La flecha del viento indica hacia dónde sopla y las letras indican de dónde viene. La rosa se puede ocultar desde las capas adicionales.

## Exportar y eliminar

Exporta una ruta mediante GPX para utilizarla en otras aplicaciones. Incluye el recorrido, los datos compatibles disponibles y sus propios puntos de interés.

La papelera permite recuperar actividades ocultas. Al cambiar entre Actividades y Planificador se abandona la papelera y se vuelve al catálogo activo. La eliminación definitiva borra los datos asociados de Ciclorutas, pero no los archivos FIT originales ni las fotos originales de Immich. No renombres tus FIT: la aplicación utiliza sus nombres para identificar las actividades.

Consulta [Copias de seguridad](RESPALDOS.md) para proteger tus recuerdos y [Configuración](CONFIGURACION.md) para conectar otros servicios.

## Importar actividades

Pulsa el icono de subida en la cabecera del listado. Selecciona o arrastra uno o varios archivos FIT, GPX o TCX (hasta 32 MiB por archivo y 100.000 mensajes FIT o puntos GPX/TCX). Revisa el resultado y pulsa Importar. Si todos los archivos se cargan correctamente, se abre la actividad más reciente y se cierra la ventana. Los duplicados se muestran en ámbar y los errores en rojo; si hay incidencias, la ventana permanece abierta. Los archivos idénticos se omiten, incluso si tienen otro nombre. Un mismo recorrido exportado en distintos formatos puede aparecer dos veces. Si el archivo carece de fecha, aparecerá sin fecha y no contará en estadísticas por fechas. Los GPX de itinerarios sin tiempos no tendrán velocidad ni duración. Los originales se conservan y no se envían a Endurain.

## Telemetría en ruta

En Mapa → Capas adicionales activa Telemetría en ruta. Recorre el trazado o el perfil con el ratón; en móvil toca un punto del trazado. El panel conserva el último punto y muestra solo los datos disponibles. La pendiente se estima sobre un tramo cercano y el icono meteorológico representa la ruta completa.

## Bicicletas

Abre Mis bicicletas desde el menú desplegable del logotipo de Ciclorutas. Crea una ficha y elige su color pulsando el icono de bicicleta. Usa Fotografía o Cambiar fotografía y confirma los cambios con Guardar datos. Las pestañas Resumen, Ficha, Historial y Sensores permiten consultar estadísticas, editar los datos de compra, guardar presiones en bar y registrar gastos. El precio de cada entrada del historial es opcional. Si indicas kilometraje previo, introduce también la fecha de referencia inclusive para evitar duplicar kilómetros de rutas históricas.

Pulsa el icono de bicicleta (o la interrogación) junto a la fecha en Detalles y elige una bicicleta; la asignación se guarda directamente. En el diálogo de importación puedes seleccionar una bicicleta para todo el lote, dejarlo sin asignar o usar detección automática. En Resumen puedes asignar rutas sin bicicleta o las del listado filtrado en bloque. Las asignaciones manuales prevalecen; los sensores ANT+ compatibles tienen prioridad sobre la bicicleta predeterminada en nuevas asignaciones. Si existen sensores de dos bicicletas se deja sin asignar. Los sensores reconocidos no son necesariamente todos los sensores físicos: depende del archivo FIT. No se utilizan pulsómetros ni ciclocomputadores para inferir la bicicleta.

El selector de bicicleta dentro de Filtros permite ver todas las bicicletas, una concreta o las rutas sin asignar. Afecta a los totales, calendario, trazados, mapa de calor y POI de otras rutas. Las estadísticas tienen su propio selector. Los iconos de bicicleta de las tarjetas son informativos: el cuadro muestra el color elegido y una interrogación indica que no hay bicicleta asignada. Puedes elegir también blanco, gris o negro. En la vista conjunta puedes elegir Por bicicleta en el menú Trazado. Archivar una bicicleta conserva sus actividades y evita nuevas asignaciones automáticas.

En el calendario, los días con actividad llevan el color de la bicicleta; cuando hay varias, se reparten sectores iguales. Los días sin bicicleta asignada se identifican con un tono beige (rayado cuando no hay otras bicicletas ese día). El historial de gastos se edita directamente en las celdas y guarda las entradas válidas al terminar la edición. Si los sensores son contradictorios, aparece un aviso y se requiere asignación manual; cambiar un sensor no modifica las asignaciones históricas.

En Detalles, pulsa el nombre de la actividad o su lápiz para editarlo. Guardar y Cancelar solo aparecen durante la edición; Intro guarda y Esc cancela. La bicicleta se cambia por separado. Los cuatro iconos permiten añadir un POI, comparar la actividad, exportar GPX y enviar la ruta a la papelera (con confirmación). El aspa junto al filtro de fecha permite quitarlo sin modificar el filtro de bicicleta. Los controles del perfil permiten mostrar u ocultar los sensores; la curva de velocidad se suaviza únicamente para la representación gráfica.


## Estadísticas y récords

Estadísticas contiene siete pestañas: Resumen, Calendario, Bicicletas, Rendimiento, Récords, Evolución y Clasificaciones. Los filtros comunes afectan a todas ellas, salvo a los objetivos personales. En móvil se muestran plegados. El mapa de calor utiliza estos mismos filtros.

En Resumen, pulsa una columna o un punto de la gráfica acumulada para consultar el valor y las actividades del intervalo. En Bicicletas, pulsa la leyenda o un intervalo de la evolución; ordena la comparativa pulsando sus encabezados. En Calendario, selecciona un día. En Evolución, pulsa un punto o abre el detalle por intervalo. La línea discontinua representa la media del periodo; los puntos huecos indican periodos parciales.

Rendimiento muestra los resultados al terminar el análisis y reutiliza los ya calculados. La información de cadencia distingue la media de muestras con y sin ceros de la media de resúmenes de actividad. En Récords, el mínimo para velocidad media es de 10 km por defecto y se puede modificar.

Los récords de distancia dentro de una salida se buscan en todos los intervalos consecutivos, no solo desde la salida. Se calculan con los puntos GPS originales y límites interpolados; los huecos no verificables se excluyen. Tiempo activo requiere eventos del temporizador FIT; para otras actividades se puede consultar el tiempo total cuando hay marcas temporales válidas. Las pausas verificadas se incluyen en el total y se excluyen del activo. La velocidad máxima corroborada usa el menor valor de pares contiguos compatibles de velocidad registrada, con límite de 100 km/h. Un dato no disponible no equivale a cero.

La copa del listado indica récords globales vigentes (con mínimo de 10 km para velocidad media). Mantén el puntero encima para ver el tooltip o pulsa para abrir los detalles. Una única copa ocupa una posición propia junto al resto de indicadores. Los filtros de Estadísticas no cambian las copas. Las marcas de intervalos y velocidad máxima no generan copa hasta terminar el análisis sin errores. Al abrir un récord de intervalo, se resalta el tramo en el mapa y en el perfil si se dispone de las marcas temporales y altitud necesarias. El listado de un récord acumulado permite abrir cada actividad.

La primera carga de un historial calcula los intervalos por lotes; las siguientes reutilizan la caché. Los errores de lectura se indican en la pantalla y las marcas analizadas parcialmente son provisionales. Para reintentar, usa Actualizar en la vista principal. No se modifican los archivos originales. Las medias mensuales son de resúmenes de actividad; para velocidad y sensores se ponderan por tiempo activo si está disponible para todos los resúmenes válidos, sin afirmar cobertura completa de sensores.

En Comparar, activa Media histórica para consultar las últimas 5, 10, 20 o todas las actividades anteriores con similitud aproximada de al menos 80 % en ambos sentidos de cobertura, dirección de circulación igual y no ambigua y filtro de bicicleta seleccionado. Se muestran medias aritméticas y número de datos por magnitud; no se añade una cuarta actividad al mapa ni una curva de alineación geográfica.

## Comparar actividades

Abre **Comparar actividades** en el menú, o pulsa el icono **Comparar actividad** en la barra de acciones de una ficha. Selecciona hasta tres salidas. La primera será la referencia; puedes cambiarla desde las etiquetas superiores. La búsqueda se inicia automáticamente y muestra coincidencias aproximadas, con filtros para mismo sentido, inverso y bicicletas. Puedes volver a Todas las actividades y elegir cualquier salida, aunque no coincida. Los porcentajes corresponden a la cobertura de la referencia y de la candidata, respectivamente. Los recorridos de ida y vuelta pueden tener sentido ambiguo.

En escritorio se muestran mapa, gráfica y tabla; en móvil hay pestañas. Desmarca una etiqueta superior para ocultar el trazado y la curva, sin quitar la actividad de la tabla. Cambia la magnitud y el eje horizontal. El cursor sincroniza posiciones por distancia propia o tiempo propio, no por punto geográfico equivalente. El tiempo activo por punto requiere eventos de temporizador FIT; sin ellos no se inventa. Las gráficas no rellenan los huecos de sensores ni las pausas. Los datos globales se muestran según el resumen disponible, con su procedencia.

La primera búsqueda analiza las actividades en lotes y puede ser más lenta que las siguientes. No se guardan las comparaciones. La detección usa proximidad GPS y rumbo local, no garantiza el orden de cada pasada ni distingue siempre caminos paralelos; la alineación geográfica avanzada queda pendiente. Las medias históricas se consultan en Comparar.

## Configuración e integración OnelapFit
Abre el menú de Ciclorutas → Configuración. Introduce tu cuenta y contraseña de OnelapFit internacional y comprueba la conexión. Guarda para vincular. Puedes activar la sincronización automática, ajustar la frecuencia o pulsar Sincronizar ahora y Revisar historial completo. Para modificar solo la frecuencia, deja vacíos los campos de credenciales. Desvincular conserva todos los FIT. Si restauras una copia, vuelve a vincular la cuenta.

### Objetivos personales

En Estadísticas > Resumen, pulsa Configurar objetivos. Puedes fijar distancia (km), tiempo activo (horas decimales), número de salidas y desnivel positivo (m) para cada semana, mes y año. Deja en blanco los que no quieras usar. Se repiten en cada periodo natural; la semana comienza el lunes. Se guardan con los ajustes de la cuenta y se incluyen en el respaldo de SQLite. En demo solo duran la sesión.

Los objetivos son globales e independientes de los filtros del Resumen. Se utilizan los resúmenes de las actividades visibles, sin papelera ni fuentes secundarias fusionadas. La marca vertical representa el ritmo esperado según los días naturales transcurridos, incluyendo hoy. Si faltan datos de alguna salida, el progreso conocido es un mínimo. Los objetivos superados muestran el porcentaje y la cantidad por encima de la meta.

### Mapa de calor continuo

Activa el icono del mapa de calor. Los colores siguen la geometría GPS simplificada de las actividades, no se muestran cuadrados. El azul indica menor frecuencia y el rojo mayor frecuencia relativa. Cada actividad cuenta una sola vez por zona de paso; la proximidad se estima mediante un índice espacial adaptativo, por lo que vías paralelas cercanas pueden compartir frecuencia. El grosor cambia con el zoom. Ajusta la opacidad del conjunto entre 10 y 100 %. Se conserva en el navegador, separada para la demo. El perfil de altura se oculta temporalmente mientras se muestra el calor.

Por defecto se usan los filtros del listado, incluida la búsqueda. Para aplicar exactamente los filtros comunes de Estadísticas (bicicleta, periodo, distancia mínima y desnivel máximo), utiliza «Mapa de calor» dentro de Estadísticas o activa «Usar filtros de Estadísticas» en la leyenda. En ese modo el listado conserva sus propios filtros. Desmarca la opción para volver al ámbito del listado. Los POI se ajustan al ámbito del mapa. Selecciona una actividad desde el listado para regresar al detalle.

Se reutiliza la caché de geometría existente. Los cambios de zoom y opacidad son locales, sin releer archivos ni solicitar de nuevo los recorridos.


### Importación y fotografías

La importación tiene dos fases: comprobación previa (no guarda actividades) y guardado al pulsar Importar. La barra avanza por archivos, no por bytes. Durante el trabajo no se puede cerrar el diálogo. Al terminar se muestra un resumen de importados, duplicados exactos omitidos y errores. Cerrar no cancela lo ya guardado; los archivos no confirmados pueden reintentarse y los duplicados exactos se omiten. Las posibles coincidencias se revisan mediante el botón Revisar duplicados.

Si el icono de Immich muestra una advertencia, púlsalo para ver el estado de búsqueda de fotografías. Las incidencias de esa integración no implican un fallo de importación FIT. Para diagnóstico, `docker compose logs --since=30m ciclorutas | grep immich_issue` muestra la etapa y clase de excepción sin claves ni respuestas remotas. No se elevan los límites de seguridad de las imágenes.

Las estadísticas usan actividades válidas del listado canónico. Los objetivos siguen siendo globales. En los gráficos, ≥ indica un mínimo conocido cuando faltan datos. Los récords acumulados de distancia y desnivel requieren cobertura completa en el periodo seleccionado.

### Fotografías y POI

Los POI cercanos se agrupan también al seleccionar una ruta. Pulsa el grupo para ampliar o desplegar sus marcadores. Las nuevas fotografías se guardan como JPEG optimizado; los originales de Immich y las fotos existentes se conservan. Si Immich no permite acceder a sus previsualizaciones, se intenta una miniatura o el original sujeto a los límites de seguridad.

### Sistema

Configuración → Sistema muestra espacio libre, cachés, fotografías y copias locales. El diagnóstico no verifica la integridad de los respaldos ni de la copia externa.

- **Analizar:** calcula el ahorro sin modificar fotografías.
- **Optimizar:** crea un ZIP verificado en `data/photo-optimization-backups/` antes de modificar las imágenes. Conserva los JPEG que cumplen los límites y omite imágenes que no se pueden decodificar de forma segura.
- **Cuenta demo:** mantener desactivada cuando no sea necesaria. Al desactivarla se invalidan sus sesiones.
- **Copias:** muestra la última ejecución correcta de `backup.sh` y avisa al superar 36 horas.

Ejecutar `backup.sh` antes de optimizar. La copia de fotografías es independiente de los siete respaldos completos y no se elimina automáticamente. Consultar [RESPALDOS.md](RESPALDOS.md) para restaurar las imágenes.

### Integraciones

En Configuración → Integraciones se muestran OnelapFit e Immich. Despliega las opciones avanzadas de OnelapFit para cambiar la cuenta, frecuencia o consultar el historial. Immich muestra el estado y la última búsqueda; Buscar fotografías abre el diálogo habitual. Despliega Configuración de la conexión para modificar el servidor, probar la clave API y activar o desactivar la integración sin reiniciar Docker. Una clave en blanco conserva la anterior solamente si el servidor no cambia.


### Mobvoi

En Configuración → Integraciones → Mobvoi → Configurar, conserva las credenciales ya guardadas o introduce ACCOUNT_ID y WW_TOKEN y pulsa Guardar credenciales. Comprobar listado consulta el intervalo elegido sin descargar TCX. Las credenciales validadas muestran Conectado incluso si el listado es parcial. Solo aparecen actividades de ciclismo, con distancia en kilómetros, tiempo en movimiento y motivo de descarte. Verde indica que se puede importar; gris, que no cumple los requisitos; rojo, un fallo.

Sincronizar ahora utiliza el intervalo seleccionado y sincroniza primero OnelapFit si está vinculado. Solo descarga ciclismo de 15 km o más, sin solapamiento temporal con ningún original existente y sin importación previa. Si los datos son insuficientes para descartar un solapamiento, no descarga. La sincronización diaria es opcional, desactivada inicialmente; al habilitarla y guardar, revisa los últimos siete días. El primer intento puede empezar tras unos segundos. Los TCX se conservan en data/imports y se respaldan junto a los otros originales. No modifica Ticwatch_analyzer ni fusiona actividades. Las incorporaciones posteriores de OnelapFit se gestionan con el sistema de duplicados existente.

Las consultas están limitadas a 100 páginas y unos 65 segundos de listado, con reducción de tamaño de página si la respuesta supera 2 MiB. Una consulta parcial no certifica que se haya revisado todo el intervalo. El estado de la conexión es independiente del resultado. Para introducir credenciales usa una conexión de confianza, preferiblemente HTTPS. El token y la clave local quedan fuera de las copias comprimidas; las carpetas completas previas a una restauración pueden conservarlos.

## Planificador

Selecciona Planificador junto a Actividades. Importa uno o varios GPX, revisa el resultado y confirma. Filtra por modalidad, distancia, ascenso, etiquetas o favoritos; selecciona una ruta para ver mapa, altura y detalles. Todas muestra las rutas filtradas. Edita la ficha o exporta el recorrido vigente; Original descarga el archivo intacto. La papelera permite recuperar rutas o eliminarlas definitivamente previa confirmación. Sin elevaciones completas no se estima el desnivel. Los recorridos no se contabilizan como actividades.

En Actividades, pulsa la copa y un récord de tramo para ver sus extremos y su intervalo destacado.

## Variantes de recorridos

En el editor de una ruta existente, **Guardar** actualiza esa ruta y **Guardar como nueva ruta** crea una variante con nombre propio sin cambiar la anterior. En Detalles, **Duplicar ruta** copia el recorrido vigente sin entrar al editor. Se copian la descripción, modalidad, etiquetas y favorito; la nueva ruta tiene identificador e historial propios y conserva el GPX original byte a byte. Eliminar una copia no afecta a las demás. La importación normal sigue detectando GPX idénticos.

## Editor de recorridos
Desde Planificador, Nueva ruta o Editar recorrido permite añadir puntos manualmente, invertir, recortar, cerrar un circuito y cambiar su inicio, con deshacer/rehacer. Los cambios se guardan como revisiones independientes. Se puede editar el nombre desde la cabecera. Exportar GPX devuelve el original sin cambios mientras la geometría no se haya editado (incluido su nombre interno); tras editarla genera un GPX del recorrido vigente. Descargar GPX original conserva siempre los bytes originales. Los puntos manuales no tienen elevación conocida hasta guardar; al guardar o importar se intenta completar las alturas ausentes mediante el modelo de terreno. Selecciona Gravel, Carretera, MTB o Cicloturismo para calcular cada nuevo tramo con BRouter remoto, o Manual para líneas rectas. El recorrido previo se conserva. BRouter puede ajustar los extremos a vías cercanas (hasta 100 m); revisa las conexiones en el mapa. Si falla el servicio, el borrador no cambia. Cancela o pulsa × para salir; los cambios pendientes requieren confirmación.

### Edición avanzada

- Modificar tramo / puntos de paso: pulsa dos vértices del mismo segmento, añade hasta diez puntos de paso opcionales en orden de marcha y pulsa Calcular tramo. El exterior del intervalo queda intacto.
- Conservar entre dos puntos: recorta ambos extremos, manteniendo los saltos de segmento.
- Ubicaciones favoritas: pulsa Añadir ubicación, escribe un nombre y pulsa el mapa. Se guarda inmediatamente en SQLite, independientemente de Guardar recorrido. En Ubicaciones favoritas puedes eliminarla.
- Ubicaciones favoritas: selecciona una ubicación y pulsa Conectar ambos extremos para conectar ambos extremos del recorrido. En Combinar recorridos, selecciona otra ruta del catálogo y pulsa Unir al final. La segunda ruta queda intacta.
- Las operaciones geométricas avanzadas se deshacen en un único paso. Si falla un cálculo, no se aplica ningún cambio. BRouter recibe los extremos de cada tramo; puede ajustar los puntos a vías cercanas. Manual no usa la red.


## Salida y ubicación actual

En el editor, selecciona **Establecer salida** y pulsa sobre el mapa. En una ruta nueva fija el primer punto y pasa a Añadir al final. En un circuito exactamente cerrado selecciona un punto del trazado para cambiar su inicio sin alterar su geometría ni sentido. En rutas abiertas añade una conexión al inicio según el perfil elegido. El punto de salida y la bandera de llegada identifican los extremos, sin etiquetas.

El botón de ubicación, bajo el zoom, solo centra el mapa, sin marcador ni círculo. No modifica la ruta. Para usar la posición como salida, centra el mapa y selecciona Establecer salida. En circuitos cerrados la posición debe estar cerca del trazado. El navegador requiere un contexto seguro (HTTPS o localhost) y permiso de ubicación. No se guarda ni se transmite la posición al servidor al centrar el mapa; al calcular un tramo con BRouter se envían los puntos necesarios. El acceso HTTPS privado se puede configurar con Tailscale.

## Envío de recorridos

En la ficha del Planificador, pulsa Enviar a OnelapFit y confirma. Se genera un GPX de navegación con el nombre y geometría vigentes, se valida localmente y mediante la previsualización remota y se envía a la cuenta vinculada. Comprueba el recorrido en la aplicación OnelapFit y transfiérelo al ciclocomputador desde ella. No se toca el GPX original ni las actividades.

El identificador remoto y la huella de la geometría se guardan en SQLite; no se repite un envío idéntico registrado por Ciclorutas. Si cambia el trazado se permite crear otra ruta remota, no sobrescribir la anterior. Si el resultado del guardado es incierto, se bloquea el reenvío del mismo trazado para evitar duplicados; verifica la aplicación OnelapFit. No se consultan rutas subidas por otros medios ni se borra ninguna ruta remota. La exportación manual sigue disponible. No disponible en demo. API no oficial, sujeta a cambios. Referencia MIT: https://github.com/czdanika/onelapfit-sync (protocolo GPX preview/save); referencia complementaria MIT: https://github.com/jeromecornet/magpx (flujo antiguo basado en Mapbox, no incorporado).

## Acceso HTTPS

Con Tailscale conectado, abre la URL HTTPS indicada por `./setup-https.sh`. Inicia sesión normalmente. El botón de ubicación del mapa requiere permiso del navegador; no registra tu posición. El acceso HTTP remoto deja de estar disponible al activar HTTPS.

## Exploración y seguimiento

En la ficha del Planificador, abre **Exploración y seguimiento** y pulsa **Analizar recorrido**. Se analizan las actividades disponibles del historial completo, sin aplicar los filtros del listado. El verde identifica los intervalos conocidos y el azul los que no tienen coincidencias identificadas. Los porcentajes se calculan sobre la distancia del recorrido, no sobre la cantidad de puntos GPS. Puedes mostrar u ocultar el resultado y superponer el mapa de calor sin modificar la cartografía ni las estadísticas.

La comparación usa muestras ponderadas del GPX, una tolerancia de 40 m y una comprobación aproximada de dirección, admitiendo el sentido inverso. Los caminos paralelos cercanos pueden confundirse; la falta de coincidencia no demuestra que nunca hayas pasado por allí. Las rutas muy largas se muestrean con menor resolución. Los segmentos discontinuos no se unen para el cálculo. Si no se pueden leer algunas actividades, se informa y se utiliza «No identificado» en lugar de «Aparentemente nuevo». Los cálculos se realizan por lotes y reutilizan la caché geográfica. Cancelar detiene la solicitud de nuevos lotes, no necesariamente el lote que ya se esté procesando.

En **Actividades vinculadas**, selecciona una actividad y pulsa Vincular actividad. Puedes asociar varias a una ruta; las coincidencias de al menos el 80 % en ambos sentidos se sugieren tras un análisis, sin vincularlas automáticamente. Comparar muestra las distancias GPS y la cobertura recíproca respecto al recorrido vigente; la línea discontinua violeta es el recorrido realizado, representado con muestras geográficas. No compara tiempos deportivos ni altera el GPX. Desvincular solo retira la asociación. La papelera conserva los vínculos; la eliminación definitiva de la ruta o de la actividad los elimina. Una fuente fusionada deja de estar disponible individualmente hasta separarla.

En Mapa → Capas adicionales, **Itinerarios ciclistas** y **Rutas MTB** tienen controles de opacidad independientes. Los valores se recuerdan en el navegador. El botón de ubicación intenta una segunda lectura si la primera es poco precisa y no centra con un error estimado superior a 1 km.

## Relieve 3D

Selecciona una actividad o ruta planificada y pulsa el icono de montañas en el mapa para activar el relieve. El icono de mapa permite volver a 2D. Elige la cartografía topográfica, satélite, clara u oscura. Arrastra para desplazarte, usa la rueda o pellizca para ampliar y arrastra con el botón derecho o desliza/gira dos dedos para inclinar y rotar. La brújula recupera la orientación y Encuadrar ajusta el recorrido. El relieve se muestra a escala real (1×). El perfil conserva las alturas originales. Puedes consultar los POI de la actividad. El editor, la exploración, la comparación y el mapa de calor se utilizan en 2D. Cambiar de recorrido o entrar al editor recupera el 2D, que siempre es el modo inicial. Si la cartografía no carga, vuelve a 2D.

### Buscar lugares al editar recorridos

En el editor, escribe un pueblo, calle o punto de interés en el buscador situado sobre el mapa y pulsa la lupa o Intro. Se favorecen los resultados próximos al centro del mapa sin limitar el país. Al elegir uno se centra el mapa y aparece un marcador provisional. Puedes añadirlo al inicio o al final con el perfil seleccionado (BRouter o Manual), o como punto de paso tras marcar ambos extremos en «Modificar tramo / puntos de paso». También puedes guardarlo como ubicación favorita. La selección por sí sola no cambia la ruta; los cambios se pueden deshacer antes de guardar. Pulsa Limpiar búsqueda para retirar el marcador.

Elige el perfil de navegación al principio: se recuerda la última selección en este navegador. La ayuda bajo la herramienta cambia a medida que marcas los puntos del recorrido.

En ordenadores compatibles, el pellizco sobre el mapa controla el zoom cartográfico; fuera del mapa se conserva el zoom del navegador. La rueda respeta la configuración del sistema.


### Cierre y elevaciones de recorridos

En el editor, **Cerrar ruta** conecta el final con el origen mediante el perfil seleccionado; **Crear ida y vuelta** añade el mismo trazado en sentido inverso sin consultar BRouter. **Invertir sentido** solo cambia el orden. En Ubicaciones favoritas, **Conectar ambos extremos** enlaza el inicio y final con la ubicación elegida.

Al guardar, duplicar con edición o importar, se intenta completar automáticamente las alturas ausentes. Si faltan altitudes, la ficha indica cuántos puntos están afectados. En Configuración → Sistema → Mantenimiento se pueden completar las elevaciones pendientes del catálogo de forma secuencial. **Completar elevaciones** conserva las coordenadas y las alturas existentes, recupera coincidencias, interpola huecos cortos de hasta 100 m y consulta teselas del IGN o Mapterhorn para el resto. Puede quedar una reparación parcial por cobertura, disponibilidad o límites de consulta; se puede repetir. Las alturas estimadas no son mediciones GPS. El GPX original y las revisiones anteriores se conservan.

### Reutilizar una actividad

Pulsa el icono de mapa con lápiz «Crear recorrido planificado», junto a la papelera de la ficha. El editor recibe una copia del trazado y permite conservar la descripción y los POI manuales sin fotografías. El recorrido se incorpora al catálogo al guardar. Se permiten copias independientes aunque exista otra activa. Si coincide exactamente con el GPX generado de una ruta en la papelera, se sustituye la copia descartada al guardar correctamente; cancelar no cambia la papelera. Los huecos cortos de altitud se interpolan sin modificar el trazado; si quedan huecos, utiliza «Completar elevaciones». Las anotaciones de actividad se conservan como borradores locales hasta guardar o cancelar.

## Exportación

En el menú principal, Exportar catálogo permite seleccionar todas las entradas, las filtradas o una selección manual. Las actividades se exportan en GPX o CSV; las rutas, en GPX actual u original. Los GPX múltiples se agrupan en ZIP. Las exportaciones caducan tras una hora. La demo conserva las descargas individuales.

GPX conserva el trazado y las lecturas mediante extensiones Garmin y Ciclorutas. Otras aplicaciones pueden ignorar estas extensiones. CSV utiliza metros, segundos y metros por segundo, separador de punto y coma y coma decimal. Los archivos originales de actividades permanecen en las copias de seguridad.
