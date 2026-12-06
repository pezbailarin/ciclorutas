## 4.2.1 — Instalación y primer acceso

- Configuración inicial local de la contraseña de administrador, con un mínimo de 8 caracteres; el asistente no reaparece tras completarse.
- Conservación de credenciales existentes y eliminación del aviso de contraseña inicial en instalaciones anteriores.
- Demo habilitada en instalaciones nuevas y recomendación de desactivarla.
- Distribución de FIT públicos y comprobación de archivos de ejemplo.
- Descripciones del menú principal y aclaración de Duplicados.

## 4.2.0 — Exportación y portabilidad de datos

- Exportación GPX y CSV por catálogo, filtros o selección manual.
- Exportación GPX de rutas actuales y originales.
- Extensiones GPX para datos deportivos y metadatos.
- Progreso, cancelación y descarga de exportaciones.
- Calendario con anillos de color.

## 4.1.3 — Distribución y alineación de estadísticas

- Mapa de calor: distribución por salidas, distancia, tiempo activo o desnivel, con selección recordada.
- Rendimiento: porcentajes y magnitudes en columnas independientes con cifras tabulares.

## 4.1.2 — Ajustes de interfaz y mapa de calor

- Menú de fotografía en el avatar.
- Validación de desplegables de Estadísticas y agrupación mensual por defecto.
- Control de POI, acceso a Estadísticas y resumen con distribución por bicicleta en el mapa de calor.

## 4.1.1 — Correcciones de estadísticas

- Rendimiento: las zonas de frecuencia cardíaca muestran etiquetas compactas (< Z1, Z1… Z5 y > Z5), con la explicación completa accesible al pasar o pulsar.
- Bicicletas: la tabla comparativa conserva el ancho natural de sus columnas, evita partir encabezados y mantiene el desplazamiento horizontal con la primera columna fija.
- Ajuste fino del espaciado de filas en Rendimiento y de la presentación móvil de la comparativa.

## 4.1.0 — Rediseño integral de Estadísticas

- Cabecera y navegación fijas, filtros comunes plegables y presentación adaptada a móvil.
- Resumen con indicadores principales, columnas comparativas, evolución acumulada y objetivos compactos.
- Bicicletas: distribución en anillo, comparativa ordenable con fotografías y evolución apilada.
- Rendimiento: carga conjunta de resultados, progreso estable y reutilización de análisis por revisión de actividad. Contraste de cadencia con y sin ceros.
- Récords compactos, evolución con media y detalle por intervalo, calendario y clasificaciones adaptados.
- Se conservan las fórmulas estadísticas, los datos originales y las funciones de consulta.
- Pruebas de regresión de estadísticas, caché y presentación sin aceleración gráfica.

## 4.0.3.4 — Pulido visual y mantenimiento

- Ajustes de formularios, checkboxes, contraste de campos y botones de diálogo.
- Iconos SVG de cierre y pantalla de acceso compacta.
- Limpieza selectiva de reglas CSS redundantes y revisión de documentación.
- Pruebas de presentación en escritorio y móvil.

## 4.0.3.3 — Optimización selectiva

- Validación HTTP condicional de los catálogos de actividades, POI y recorridos planificados, sin guardar datos privados en caché persistente.
- Se evita transferir y descomprimir catálogos sin cambios; se mantienen las comprobaciones de concurrencia y la actualización manual completa.
- Se pausa la consulta periódica de estado de Immich cuando la aplicación no está visible y se retoma al volver.
- Pruebas de validadores, cambios locales y aislamiento de catálogos.

## 4.0.3.2 — Integridad y concurrencia

- Protección optimista del nombre de actividades y de los cambios de favoritos del planificador.
- Actualización de la revisión tras renombrar un recorrido planificado; protección adicional de anotaciones y sincronizaciones pendientes.
- Aviso sin datos personales ante colisiones de identificadores, conservando el comportamiento y los identificadores existentes.
- Verificación de originales importados durante el respaldo y pruebas de concurrencia del bloqueo compartido.

## 4.0.3.1 — Correcciones y seguridad

- Color uniforme coherente entre mapas 2D y 3D, también en el planificador; se conservan los colores de métricas y bicicletas.
- Protección Git y Docker de secretos internos fuera de su directorio habitual.
- Recuperación de la referencia al relieve 3D en README y recomendación de mantener la demo desactivada.
- Actualización de dependencias y pruebas de regresión.

## 4.0.2.4 — Papeleras y configuración

- Las papeleras se cierran al cambiar de catálogo.
- La conversión permite copias independientes y sustituye coincidencias exactas descartadas al guardar, en una transacción.
- Errores de guardado destacados; configuración compacta, avatar y cambio de contraseña desplegable.

## 4.0.2.3 — Mantenimiento de elevaciones

- Reparación masiva trasladada del planificador a Configuración → Sistema → Mantenimiento.
- Reparación automática y control de revisiones conservados.
- Exclusión del script local de mantenimiento en Git.

## 4.0.2.2 — Elevaciones del planificador

- Icono de mapa con lápiz para convertir actividades.
- Reparación de alturas ausentes al importar, guardar o duplicar geometría; originales y alturas válidas intactos.
- Acción de catálogo para completar las elevaciones pendientes, de forma secuencial y con confirmación.

## 4.0.2.1 — Ajustes de conversión

- Acción de conversión mediante icono de mapa junto a la papelera.
- Opciones del editor alineadas horizontalmente.
- Reparación local de huecos cortos de elevación al copiar actividades, sin modificar coordenadas ni alturas válidas.

## 4.0.2 — Sincronización, integridad de la edición y reutilización de actividades

- Comprobación al recuperar el foco y cada 30 segundos, con protección de formularios.
- Borradores locales de anotaciones y comprobación de conflictos.
- Eliminación de la anotación automática de Immich.
- Creación de recorridos desde actividades con POI manuales opcionales.

# 4.0.1.2

- Editor: ubicación favorita sin duplicidad, cierre de ruta diferenciado de ida y vuelta por el mismo trazado.
- Planificador: recuperación de altitudes coincidentes en uniones; reparación explícita de elevaciones ausentes con interpolación corta y modelos de terreno IGN / Mapterhorn, conservando originales y revisiones.

# 4.0.1.1

- Pellizco de escritorio con zoom fraccionario sin modificar el ajuste de zoom táctil ni el sentido de la rueda.
- Buscador geográfico sobre el mapa; incorporación de resultados como puntos de paso y ubicaciones favoritas.
- Editor reorganizado: perfil recordado, ayuda contextual, marcadores de extremos y pasos, iconos SVG, ubicaciones favoritas y combinación de recorridos.
- Photon: idioma local compatible, registro de errores sin datos de búsqueda y atribución separada.
- Corrección de la exclusión de geocoder.py y comprobación de archivos COPY del Dockerfile antes de construir.

# 4.0.1

- Buscador geográfico Photon en el editor, centrado y extensión de rutas con el perfil seleccionado.
- Renderizador SVG compartido para contorno y trazado uniforme; conservación del encuadre al actualizar la misma selección.
- Gestión de pellizco de escritorio y encuadres con preferencia de movimiento reducido.
- Documentación de Tailscale Services, sin cambios de infraestructura ni de PWA.

# 4.0.0

- Aplicación web instalable (PWA) con identidad e iconos propios, modo independiente y adaptación a las áreas seguras de pantalla.
- Service Worker bajo HTTPS: caché exclusiva de código público versionado y pantalla genérica de servidor no disponible. Las actividades, fotos, sesiones, cartografía y API siguen dependiendo de la conexión al servidor.
- Aviso de actualización con recarga voluntaria, bloqueo con diálogos o editor abiertos y espera cuando hay otras ventanas de Ciclorutas abiertas. No se fuerza la recarga de otras sesiones.
- Instalación desde el menú cuando el navegador lo permite e instrucciones para Safari. Sin nuevas dependencias, contenedores ni migraciones.
- Retirada también del número de versión de la pantalla de acceso; se conserva en Configuración.

# 3.9.5.2

- Retirada de la versión de la cabecera principal; se conserva en Configuración.

# 3.9.5.1

- Selector de relieve con iconos SVG de montañas y mapa, tooltip contextual y etiqueta accesible.

# 3.9.5

- Visualizador MapLibre independiente bajo demanda para actividades y recorridos planificados, con relieve a escala real, inclinación, rotación, encuadre y cartografía independiente.
- Elevaciones de IGN/CNIG y Mapterhorn; retorno a 2D ante incompatibilidad, fallos o entrada al editor. Sin cambios de almacenamiento ni dependencias del servidor.
- Documentación de uso y privacidad actualizada; retirada de referencias históricas en documentación general y conservación de las capturas.

# 3.9.4

- Exploración del Planificador: clasificación aproximada de intervalos conocidos y sin coincidencia, distancia ponderada, análisis por lotes, mapa de calor opcional y sugerencias de coincidencias.
- Vínculos independientes entre actividades y rutas planificadas, con comparación geográfica y limpieza al eliminar definitivamente.
- Opacidad independiente de las capas de itinerarios ciclistas y MTB; menú principal con controles unificados.
- Geolocalización: segunda lectura si es poco precisa y protección frente a desplazamientos con error estimado superior a 1 km.
- README de presentación con capturas reales de la demo; nuevo GPX de Etxalar sin tiempos ni metadatos personales y ejemplos ficticios en Navarra.
- Exclusiones de credenciales reforzadas y comprobación preventiva opcional de archivos preparados para Git.

# 3.9.3

- HTTPS privado mediante Tailscale Serve en puerto 10000, con comprobación previa de conflictos, verificación TLS y cookies y reversión limitada.
- Publicación HTTP configurable, restringida a localhost al activar HTTPS. Se mantienen los otros servicios y no se habilita Funnel.
- Nombre de cookie propio para evitar colisiones con otras aplicaciones; nueva sesión necesaria.
- Gunicorn no confía en cabeceras de proxy; autenticación y CSRF sin cambios.

# 3.9.2

- Envío de GPX a la cuenta OnelapFit vinculada con validación local y remota, confirmación, identificador remoto y control de envíos duplicados o inciertos.
- Identificación de recorridos modificados; el nuevo envío crea una ruta remota independiente.
- Editor sin etiquetas de salida/fin, conserva el marcador verde y la bandera cartográfica. Geolocalización solo para centrar, sin botón adicional en editor.

# 3.9.1.4

- Editor: operación Establecer salida; inicio explícito de rutas nuevas, cambio de inicio de circuitos cerrados y conexión al inicio de rutas abiertas.
- Marcadores de salida y fin durante la edición.
- Control de ubicación actual común al mapa y opción de usarla como salida; aviso HTTPS y manejo de permisos. Sin seguimiento ni almacenamiento de la ubicación.

# 3.9.1.3

- Guardar como nueva ruta desde el editor y duplicar desde la ficha.
- Migración transaccional del índice de GPX originales para permitir copias intencionadas sin desactivar la detección de duplicados en importación.
- Historial independiente y conservación íntegra del original; pruebas de migración, aislamiento y API.

# 3.9.1.2

- Editor avanzado: sustitución de intervalos, puntos de paso, recorte entre dos puntos, salidas habituales persistentes y unión de rutas.
- Operaciones geométricas atómicas en el borrador y conservación de originales.

# 3.9.1.1

- BRouter remoto: perfiles gravel, carretera, MTB y cicloturismo; modo manual alternativo. Cálculo independiente de tramos de inicio, final y cierre.
- Editor móvil: oculta el estado superpuesto, salida × y confirmación de cambios pendientes.
- API de cálculo con validación y límites; sin nuevos contenedores.

# 3.9.1.0

- Editor manual de recorridos con revisiones, creación, inversión, recorte, cierre y cambio de inicio de circuitos, deshacer/rehacer.
- Edición directa del nombre en el Planificador.
- Exportación sin regenerar el GPX mientras se conserva la geometría original.

# 3.9.0.1

- Corregida la respuesta JSON de la previsualización GPX del Planificador: Flask no admite argumentos posicionales y nominales simultáneamente.

# 3.9.0

- Planificador independiente: catálogo GPX, importación múltiple, originales inmutables, revisión inicial, favoritos, modalidades, etiquetas, filtros, papelera y exportación.
- Cartografía compartida con actividades, vista de una o todas las rutas filtradas y perfil de altura.
- Récords: extremos kilométricos y tramo destacado en Canvas; marcadores SVG.
- Sistema: botones de optimización fotográfica compactos y estado inactivo neutro.
- Nuevas tablas SQLite incluidas en la copia consistente existente; sin nuevas dependencias ni contenedores.

# 3.8.3

- Mobvoi: cliente nativo de sincronización manual y diaria opcional; OnelapFit se sincroniza primero si está vinculado. Código 3 confirmado, distancia en metros y tiempo en movimiento en milisegundos.
- Filtros estrictos antes de solicitar TCX: ciclismo, al menos 15 km, intervalo válido sin solapamiento con originales locales, identificador no importado. Se repiten bajo el bloqueo de publicación. Validación del TCX y registro persistente de identificadores importados. Caché de intervalos para evitar reprocesar originales.
- Integraciones: listado de ciclismo con valores formateados y motivo de descarte, verde para candidatos, gris para descartes y rojo para errores. Estado de conexión validado persistente e independiente de las consultas parciales.
- Sistema: checkbox de demo alineado, separación de apartados, texto breve y resultado de análisis de optimización fotográfica más claro.
- No se modifica la cartografía, la red Docker ni los servicios externos. La conexión y descarga TCX reales quedan pendientes de validación.

# 3.8.2.8

- Mobvoi: credenciales persistentes cifradas localmente, guardado y desvinculación desde Integraciones. No se devuelve el token al navegador ni se incluye en el backup comprimido.
- Tabla de diagnóstico con fechas, códigos, distancia y tiempo brutos, conversiones provisionales y solapamiento orientativo con las actividades locales. Hasta 100 páginas y presupuesto de consulta de 65 segundos; se indican resultados parciales. Sin descargas TCX.

# 3.8.2.7

- Mobvoi: lectura de start_at/end_at en segundos o milisegundos, diagnóstico agregado de motion_code y etiquetas deportivas reconocibles, comprobaciones de intervalo y unidades sin asumir metros. Consultas parciales en amarillo. Sin descargas TCX. Se mantienen los límites de paginación; no se presupone orden cronológico.

# 3.8.2.6

- Mobvoi: intervalo de fechas y accesos de 7/30/90 días, paginación limitada y reducción automática del tamaño de página. Diagnóstico de ciclismo con recuentos, sin TCX ni credenciales persistentes. Se indica si la consulta es parcial.
- Indicadores de estado con colores explícitos y mayor especificidad CSS.
- Los filtros definitivos de distancia y solapamiento siguen pendientes de confirmar los metadatos.

# 3.8.2.5

- Diagnóstico Mobvoi por fase y código seguro, sin registrar credenciales ni descargar TCX.
- Cabeceras de consulta alineadas con el cliente de referencia.
- Reintentos limitados de estado Immich y mensajes de conexión en español.
- Indicadores amarillos pendientes y rojos en caso de fallo.

# 3.8.2.4

- Tarjetas de integraciones homogéneas y compactas: cabeceras sin estilos globales, acción y configuración plegable, estado y fecha española.
- Diagnóstico Mobvoi de solo lectura: consulta una página de metadatos, muestra nombres y tipos de campos sin valores ni credenciales. No guarda token ni descarga TCX. La sincronización completa sigue pendiente para 3.8.3.

# 3.8.2.3

- Immich configurable desde Integraciones: dirección, clave API, habilitación y prueba de búsqueda. Migración de variables de entorno a un archivo cifrado con Fernet; configuración y clave local excluidas del backup portable. No se devuelven claves al navegador ni se siguen redirecciones HTTP en las peticiones de Immich.
- Flechas de dirección: cálculo sobre una ventana de 48 píxeles de recorrido, desplazamiento limitado a 36 píxeles cuando mejora la orientación y omisión en curvas ambiguas. Sin cambios en los trazados, animaciones ni motores cartográficos.
- Pruebas de cifrado, migración, exclusión de secretos, acceso de administrador y orientación de flechas.
- Requisito para 3.8.3: Mobvoi exclusivamente como respaldo de ciclismo de al menos 15 km, sin solapamiento temporal con ninguna actividad existente; filtro obligatorio antes de descargar el TCX. No implementado en esta versión.

# 3.8.2.2

- Corrige la prueba de aislamiento de la demo: compara todos los ajustes persistentes antes y después de las operaciones de demostración, incluidos los ajustes de activación. Sin cambios funcionales.

# 3.8.2.1

- Configuración → Integraciones: tarjetas compactas de OnelapFit e Immich, opciones avanzadas plegables y estado de búsqueda de fotos.
- Se conserva la configuración de Immich en .env y el diálogo de búsqueda existente.

# 3.8.2

- Demo desactivada por defecto, control exclusivo del administrador desde Sistema, dos sesiones reservadas, caducidad de 30 minutos y revocación al desactivar.
- Elimina la contraseña inicial cuando existe un hash persistido o configurado; conserva el acceso de arranque hasta el cambio de contraseña.
- Separa los límites de intentos demo y administrador; no confía en cabeceras de proxy. Puerto y cookies sin cambios de configuración.
- CSP de diagnóstico (Report-Only), no bloqueante. Conserva todos los mapas.
- Registro atómico de la última copia correcta, advertencia a las 36 horas; retención sin cambios.
- Etiquetas accesibles, foco de retorno en Configuración, errores de acceso anunciados y cifras tabulares en Sistema.
- Pruebas de regresión para demo, contraseña inicial y respaldo. Sin cambios en rutas, estadísticas ni cartografía.

# 3.8.1.3

- Dibuja el contorno negro y los segmentos coloreados de la actividad en un único Canvas, en ese orden, para evitar que se transformen o redibujen en fotogramas distintos durante el zoom. Conserva el zoom animado y las protecciones MapLibre.

# 3.8.1.2

- Recupera la animación de zoom de Leaflet y sincroniza el lienzo vectorial durante la transición, sin callbacks diferidos del adaptador tras retirar la capa.
- Agrupa actualizaciones por fotograma y redimensiona MapLibre únicamente cuando cambia el tamaño del panel.
- La prueba de diagnóstico usa la versión de la aplicación en lugar de una constante obsoleta.

# 3.8.1.1

- Protege el ciclo de vida de la capa MapLibre y sincroniza su cámara con Leaflet.
- Evita excepciones de callbacks tras retirar una capa y conserva el mapa ráster de respaldo.
- Desactiva la animación de zoom de Leaflet para evitar transformaciones divergentes.

# 3.8.1

- Cabecera de actividad compacta: fecha y bicicleta en una fila, nombre legible con edición bajo demanda, Guardar y Cancelar solo durante la edición. Asignación de bicicleta independiente y guardado directo con recuperación visual ante errores.
- Comparar actividad se traslada a la barra de acciones con Añadir POI, Exportar GPX y Eliminar. Iconos accesibles y objetivos táctiles adaptados.
- Anotaciones plegadas inicialmente, incluso si están vacías, y espaciado reducido en el panel de detalles. Sin cambios en API, datos, algoritmos ni dependencias.

# 3.8.0

- Sistema: diagnóstico local, almacenamiento y visibilidad de las copias locales (montaje de solo lectura).
- Análisis y optimización voluntaria de fotos existentes, secuencial, con copia previa verificada de los originales afectados; sin cambios en Immich; herramienta de restauración selectiva desde el host.
- Lectura agrupada de resúmenes para el listado y reutilización de FIT decodificados durante la inicialización de demo; caché LRU de hasta tres archivos con el mismo límite total de 30.000 mensajes. El escaneo de récords se inicia después de un breve margen para la primera representación.

# 3.7.6.1

- POI agrupados también en rutas individuales; separación al ampliar y despliegue radial interactivo de marcadores coincidentes.
- Immich solicita primero una previsualización, luego miniatura y finalmente el original si el endpoint no está disponible o autorizado. Se mantienen los límites de descarga y decodificación.
- JPEG optimizado centralmente: POI hasta 1920 px, bicicletas hasta 800 × 600, avatar hasta 512 px; calidad inicial hasta 85, objetivo 500 KiB y máximo 1 MiB. No se modifican fotografías existentes ni originales remotos.
- Sin dependencias nuevas ni migraciones.

# 3.7.6

- Importación masiva con progreso de comprobación y guardado, confirmación final persistente, recuento de resultados, reintento de archivos no confirmados y acceso explícito a Duplicados. No se cierra automáticamente al terminar.
- Immich: estado trasladado al diálogo de fotos y aviso en su icono; diagnósticos por etapa sin exponer claves ni respuestas remotas. Validación de identificadores, paginación, respuestas e imágenes; una foto inválida no impide importar las siguientes. Los errores transitorios siguen siendo reintentables. La causa de la incidencia real debe confirmarse con el nuevo diagnóstico.
- Estadísticas: selección común de actividades válidas y únicas; exclusión de fechas inválidas y errores en los agregados; valores negativos excluidos de medias y clasificaciones; acumulados parciales identificados como mínimos conocidos; récords acumulados requieren datos completos del periodo seleccionado. Objetivos conservan su ámbito global.
- Pruebas de regresión cruzadas y del controlador de importación; pruebas de Immich añadidas. No se modifica la caché deportiva, las fusiones, el mapa de calor continuo, los backups ni OnelapFit. Sin migraciones ni dependencias nuevas.

# 3.7.5.1

- Mapa de calor continuo sobre los trazados GPS simplificados existentes; sin cuadrados visibles. Colores por frecuencia aproximada de actividades próximas, contando cada salida una sola vez por zona.
- Grosor adaptativo de 3–5 píxeles y halo suave; opacidad del conjunto. Índice espacial local adaptativo y presupuesto de subdivisión, sin nuevas peticiones ni regeneración de caché.
- Leyenda sin desbordamiento, casilla alineada y perfil de altura oculto temporalmente en modo calor; se restaura la preferencia al salir.
- Se conservan filtros, POI, API y caché de geometría. Immich e importación masiva quedan para 3.7.6.

# 3.7.5

- Mapa de calor con celdas adaptativas de 25 m proyectados en adelante según zoom, límite de 12.000 celdas y agrupación sin duplicar actividades.
- Opacidad regulable y persistente por navegador; leyenda de frecuencia, número de actividades GPS y resolución efectiva.
- Filtros del listado (bicicleta, año, mes, calendario, búsqueda) o filtros comunes de Estadísticas mediante acceso directo y selector explícito. POI coherentes con el ámbito del mapa.
- Actualización única de la caché de geometría a 25 m; no modifica la caché deportiva ni los originales. API de 100 m conservada para clientes anteriores.
- Sin dependencias nuevas. El zoom y la opacidad no requieren peticiones al servidor.

# 3.7.4

- Objetivos personales opcionales y recurrentes por semana (lunes a domingo), mes y año: distancia, tiempo activo, salidas y desnivel positivo.
- Configuración en Estadísticas > Resumen; persistencia en user_settings, sin migración ni dependencias. Demo editable solo durante su sesión aislada.
- Progreso, pendiente, ritmo esperado por días naturales y previsión lineal; cobertura incompleta explícita. Los objetivos ignoran los filtros comunes y usan el listado canónico de actividades sin reprocesar FIT.
- Diseño compacto compatible con temas claro/oscuro y móvil. No se modifican backups, Onelap ni tarjetas de actividades.

# 3.7.3

- Zonas cardíacas por FC máxima o reserva (Karvonen), estimación de Tanaka y cobertura de muestras; perfil actual aplicado al histórico.
- FTP opcional, zonas de potencia y W/kg a partir de muestras válidas, sin releer originales al cambiar el perfil.
- Consolidación de la inclusión de performance.py en .dockerignore.

# 3.7.2

- Rendimiento: distribuciones por tiempo y distancia, cadencia, potencia y pendiente; caché persistente por actividad, con procedencia y cobertura.
- Formato español de fechas, periodos y porcentajes en estadísticas.

# 3.7.1

- Calendario anual con intensidad fija por distancia, tiempo, desnivel o salidas; detalle diario y distribución semanal.
- Comparativa por bicicleta, reparto y evolución de uso, con filtros comunes y cobertura.
- Sin cambios de base de datos ni nuevas dependencias.

# 3.7.0

- Resumen estadístico ampliado, indicadores secundarios y cobertura por actividad.
- Filtros comunes de periodo, bicicleta, distancia mínima y desnivel máximo; fechas personalizadas inclusivas.
- Agrupaciones semanales, mensuales, trimestrales y anuales en Resumen y Evolución.
- Comparación con periodo anterior cuando existe referencia temporal, modo acumulado y acceso a actividades desde las barras.
- Los indicadores utilizan exclusivamente los resúmenes existentes; no hay migración de SQLite ni nuevas dependencias.
- Icono de marcador para añadir POI. Calendario anual, bicicletas, rendimiento, objetivos y mapa de calor quedan para siguientes entregas.

# 3.6.3.1

- Configuración con Perfil, Apariencia y Vinculaciones, cabecera/pestañas fijas y contenido desplazable. Avatar JPEG sin EXIF y datos personales opcionales guardados en SQLite; edad calculada. Preferencias de tema claro/oscuro/sistema, mapas, flechas, brújula, telemetría y copas sincronizadas en el administrador; demo local y separada.
- Cambio de contraseña con verificación de la actual y confirmación; hash en SQLite (incluido en respaldos portables), sesiones de administrador anteriores invalidadas. Demo no puede cambiar contraseña, perfil, avatar ni vinculaciones, también en API.
- Login: prevenir doble envío, mantener CSRF y recuperar un POST repetido de una sesión ya autenticada con redirección; formulario caducado sin sesión devuelve 403 con mensaje en español.
- Onelap: checkboxes de tamaño normal y alineación izquierda, mensaje de comprobación junto al botón y estados claros; mensajes de sincronización separados. No se modifican el sincronizador, la migración ni el formato de backup.
- Hasta dos reintentos de peticiones GET de rutas/bicicletas/POI ante fallos de red; no se reintentan escrituras. No se modifica la altura de las tarjetas de actividades.
- Pruebas adicionales de autenticación, ajustes, avatar, cambio de contraseña y copia portable.

# 3.6.3

- Integración opcional OnelapFit: autenticación regional, cifrado Fernet, estado y sincronización manual/automática; sin `onelap-fit-export` ni cron adicional para Onelap.
- Originales dentro de `data/fits/` y `data/history/`, manteniendo sus nombres y precedencia. Migración con SHA-256, sin cambios de identificadores ni borrado de orígenes.
- Backups verificados formato 2 incluyen originales internos; restauración compatible con formato 1 (aviso por archivos externos). Retención de siete copias intacta; credenciales y clave excluidas.
- Configuración solo administrador, CSRF existente, demo aislada. Nueva dependencia cryptography. Cliente adaptado de onelap-fit-export (MIT).
- Se incorpora la corrección `!records.py` en `.dockerignore`.
- Pruebas de almacenamiento, sincronización simulada, cifrado, respaldo y API. Sin validación real de Onelap ni Docker en el entorno de desarrollo.

# 3.6.2

- Estadísticas a pantalla completa con Resumen, Récords, Evolución y Clasificaciones; filtros por bicicleta, periodo, distancia y desnivel en las vistas nuevas.
- Récords de actividades completas y acumulados; mejores intervalos consecutivos de 1, 5, 10, 20, 30, 40, 50, 75 y 100 km por distancia GPS. Tiempo activo solamente cuando hay eventos de temporizador verificables; tiempo total alternativo. Límites interpolados, sin unir huecos de registro no verificables. Velocidad máxima corroborada por muestras contiguas (hasta 100 km/h); no se aceptan picos aislados ni velocidades calculadas por GPS para ese récord.
- Una copa por actividad con récord global vigente, con tooltip y diálogo de detalle, colocada en el espacio de indicadores sin aumentar la altura de la tarjeta. Los récords por bicicleta o periodo se consultan en Estadísticas.
- Pulsar un récord abre su actividad; los intervalos se resaltan en el mapa y, si hay perfil temporal y altimétrico suficiente, en la gráfica. Los acumulados abren el listado de las actividades correspondientes.
- Evolución mensual con datos ausentes diferenciados y clasificación ascendente/descendente; media histórica opcional en el resumen de comparación, basada en actividades anteriores similares y filtro de bicicleta. No es una alineación geográfica de tramos.
- Caché de récords en la tabla de caché existente, vinculada a las fuentes y versión de cálculo. Análisis paginado de una actividad sin caché por petición; sin cambios de esquema ni en el sistema de respaldo ni en los datos demo. Versión interna corregida a 3.6.2.
- La 3.6.1 (alineación geográfica avanzada) queda aplazada. Las pruebas Docker/Flask/FIT y visuales completas deben validarse en el entorno de destino.

# 3.6.0.5

- Comparador de escritorio: mapa y gráfica comparten la altura disponible; resumen con desplazamiento independiente. En ventanas bajas se conserva el desplazamiento vertical. Móvil sin cambios.

# 3.6.0.4

- Columna de selección más compacta; mapa más alto y gráfica inmediatamente debajo, sin depender de la altura del resumen.
- Resumen con cabecera fija y nombre de bicicleta en una sola línea, sin icono ni punto.
- Mantiene las pestañas móviles.

# 3.6.0.3

- Ajustes iniciales de presentación de la comparación.

# 3.6.0.2

- Comparte el catálogo de mapas ráster entre ambas vistas y usa el mapa principal activo cuando está disponible; para mapas vectoriales utiliza IGN Callejero gris.
- Permite enviar únicamente el origen a servidores externos HTTPS desde la vista principal, conforme a la política de mosaicos OSM. Mantiene no-referrer para las demás respuestas.
- Evita solicitar mosaicos de una vista inicial arbitraria antes de cargar el recorrido.

# 3.6.0.1

- Corrige el identificador del diálogo de comparación.
- El acceso desde el menú utiliza la actividad abierta como referencia.

# 3.6.0

- Vista de comparación independiente a pantalla completa, desde el menú o la ficha de actividad, con selección de hasta tres actividades, referencia intercambiable y filtros por bicicleta.
- Detección aproximada de recorridos iguales, similares, parciales y compartidos, con porcentajes bidireccionales y sentido inverso separado. Búsqueda paginada y caché geométrica SQLite invalidada por la identidad de actividad y por fusiones/separaciones.
- Tabla de estadísticas completas y diferencias respecto a la referencia, mapa con trazados superpuestos y gráficas por distancia GPS, tiempo transcurrido o tiempo de temporizador FIT cuando existen eventos.
- Etiquetas de procedencia, datos ausentes y discontinuidades; pausas no interpoladas. Sin cambios en los archivos originales, algoritmo de duplicados ni contenido demo.
- La coincidencia espacial no equivale todavía a una alineación ordenada precisa de cada pasada; los tramos seleccionables y la diferencia temporal acumulada quedan para 3.6.1. Las medias históricas y evolución quedan para 3.6.2.

# 3.5.1

- Segundo detector por trazado ordenado para actividades con relojes desfasados por pausas; coincidencias temporales y espaciales siguen requiriendo confirmación.
- Alineación conservadora de sensores por anclas GPS recíprocas; no se incorporan mediciones si la alineación no es fiable.
- Duplicados agrupados por componentes; fusión múltiple disponible solo si coinciden todos los pares y ninguna coincidencia fue rechazada.
- Fusión de grupos existentes con separación reversible, recuperando la composición anterior. Las fusiones múltiples se deshacen por pasos en orden inverso.
- Tercera actividad de demostración Garmin Edge 1050, asignada a la bicicleta de carretera, con POI ficticios.
- Sin cambios de esquema SQLite; se invalidan las cachés de actividades fusionadas y las huellas de comparación. Analizar histórico para recalcular coincidencias existentes.
- Sigue sin concatenar trazados parciales ni ponderar todas las medias por pausas. Las pruebas Docker/Flask/FIT deben ejecutarse en destino.

# 3.5.0-beta.1 — versión de prueba

- Detección de coincidencias GPS y temporales, incluidos registros parciales y formatos distintos.
- Revisión manual en el menú Duplicados, búsqueda bajo demanda del histórico y detección de archivos nuevos.
- Fusión reversible con archivos originales intactos, conservación de POI, anotaciones y asignaciones; selección automática de fuente técnica y aportaciones complementarias.
- Normalización de cubiertas 700C, cambio de foto desde la imagen, dibujo de bicicleta sin foto y ampliación del perfil solo en pantallas pequeñas.
- Fichas, historial y POI ficticios ampliados en demo.
- Limitaciones de esta beta: no se unen dos grupos previamente fusionados directamente; se debe separar uno primero. No se concatenan automáticamente trazados parciales. La fuente técnica se elige automáticamente; las medias de sensores complementarios se calculan sobre muestras válidas, sin ponderación completa por pausas. Pendientes las pruebas de integración con Docker y el lector FIT real.

# 3.4.5

- Ficha de bicicletas con cabecera fija y contenido desplazable en pantallas pequeñas.
- Zoom del mapa con eventos wheel y mousewheel, incluidos ratones externos en Android.

# 3.4.4

- Dos filas por rueda en la ficha.
- Elimina el texto redundante del diálogo Immich.
- Tooltips y cursores adaptados a ratones externos en dispositivos híbridos.

# 3.4.3

- Ficha de bicicletas compacta: cubierta unificada, presión recomendada por rueda, ETRTO y montaje con cámara autosellante. Se ocultan los campos de kilometraje previo, fecha de referencia y circunferencia real sin borrar sus datos. Los cálculos usan distancia registrada y ETRTO.
- TCO por kilómetro en Resumen, incluyendo gastos del Historial.
- Confirmación de cierre de sesión y escaneo Immich manual por ruta o global, con recuperación voluntaria de fotos eliminadas en su ruta original. El escaneo automático conserva su comportamiento.

# 3.4.2

- Botón Mis bicicletas con borde y tamaño coherentes con Cerrar sesión.
- Perfil móvil más compacto en vertical, adaptable en horizontal y vista ampliada con cierre accesible.
- Se conserva el mismo gráfico y la selección de sensores.

# 3.4.1
- Demo con dos FIT aportados y dos bicicletas ficticias.
- Fotografías de producto descargadas durante la construcción si están disponibles.
- Perfil móvil panorámico y sin ejes secundarios laterales en pantallas estrechas.

# 3.4.0

- Acceso admin y demo aislada, CSRF, cabeceras, protección de GPX y fotografías.
- Docker: usuario sin privilegios, sistema de archivos de solo lectura y dependencias fijadas.
- Ficha de bicicletas: peso, transmisión, cubiertas independientes y desarrollos.
- Historial: tipo de gasto; registros anteriores conservados como Otros.
- Desplegables adaptados al tema.
- Demo con Trek ficticia y recorrido ilustrativo de Ojos Negros.

# Historial de cambios

## 3.3.7 — Robustez

- Límite de importación coherente: 32 MiB por actividad y 33 MiB por petición; validación de objetos JSON y respuesta 413 JSON.
- Lectura acotada de actividades sincronizadas e importadas: hasta 100.000 mensajes FIT o puntos XML y 32 MiB.
- GPX/TCX: distancia y desnivel sin saltos entre segmentos, velocidad media ponderada por tiempo con GPS válido y filtro de 3 m para el desnivel. Exportación GPX conserva segmentos. Se invalidan las cachés derivadas de XML, no los datos personales.
- Procesamiento común de fotos, límites de bytes y píxeles, eliminación de metadatos de derivados y escritura atómica. Limpieza de fotos antiguas después de confirmar SQLite.
- Pruebas de regresión adicionales; sin cambios de interfaz ni esquema SQLite.
- Pendiente: discontinuidades visuales de los trazados en el mapa (actual API de puntos plana), recuperación de huérfanos tras apagones, autenticación y duplicados aproximados.

## 3.3.6 — Detalles y perfil móvil

- Ajustado el espaciado de las secciones de detalles. Las anotaciones vacías se abren en modo edición sin enfocar el teclado; los POI permanecen plegados. Nueva pestaña Altura en móvil con acceso al perfil y sus mediciones.

## 3.3.4 — Paneles y orden de incorporación

- Anotaciones en modo lectura con edición explícita, secciones plegables de notas y POI, interruptores de paneles y orden por incorporación persistente.

## 3.3.3 — Ajustes de interfaz

- Indicador de personalización, acciones directas, alineación de métricas y eliminación rápida del filtro de fecha. Historial de bicicletas con más espacio para el concepto y cabecera de ruta compacta.

## 3.3.1 — Corrección de carga de actividades

- Corregido el selector de bicicleta del panel de detalles y desacoplada la carga del perfil.

## 3.3 — Diseño y experiencia de uso

- Diálogos, ficha de bicicletas, selectores y perfil gráfico más coherentes y compactos.
- Controles activos reconocibles, métricas de ruta agrupadas y acciones destructivas en un menú.
- Variables de estilo compartidas y mejoras de contraste, espaciado y navegación.

## 3.2–3.2.5 — Bicicletas

- Fichas, estadísticas, historial de gastos y reglas de sensores FIT.
- Asignación individual, masiva y durante la importación; filtros por bicicleta.
- Refinamiento de las tarjetas, los totales, los menús y el anclaje de POI.
- Diálogos compactos, historial editable, calendario por bicicleta y aviso de sensores contradictorios; prioridad de los tooltips de iconos.
- Iconografía de bicicletas con contorno contrastado, colores neutros y un indicador independiente para las rutas sin asignar.

- Resumen de bicicleta y asignación compactos; fechas de presentación uniformes.

## 3.1–3.1.1 — Importación y telemetría

- Importación manual de FIT, GPX y TCX, conservando originales y detectando duplicados exactos.
- Telemetría en ruta, activable en capas adicionales.
- Respaldos de archivos importados y pruebas de regresión.
- Refinamiento de la cabecera, capas, telemetría e importación; identificación de rutas pendientes de personalizar.

## 3.0.1 — Unificación del nombre

- Nombre interno, servicio Docker, configuración y respaldos unificados como Ciclorutas.
- Sin cambios funcionales ni de esquema.

## 3.0 — Consolidación y preparación para GitHub

- Registro de acontecimientos relevantes en Docker con rotación y límite de tamaño.
- Documentación reorganizada por finalidad, instrucciones centradas en el funcionamiento actual.
- Exclusión de datos y credenciales de Git, plantilla de configuración y guía de publicación privada.
- Se mantienen las funciones, datos y nombres internos de la instalación.

## 2.24–2.26 — Seguridad, pruebas y arquitectura

- Bibliotecas cartográficas locales con versiones fijadas y verificación de integridad; consultas meteorológicas con coordenadas redondeadas.
- Pruebas automatizadas de aplicación, migración, privacidad, copias y restauración.
- Modularización de JavaScript, lectura FIT compartida y arranque explícito de procesos auxiliares.

## 2.21–2.23 — Ciclorutas, POI y meteorología

- Cambio de nombre visible a Ciclorutas, manteniendo compatibilidad de la instalación.
- Categorías de puntos de interés y visualización de puntos de otras rutas.
- Temperatura registrada por el dispositivo y estimación meteorológica con viento y estado del cielo.
- Mapas vectoriales Immich y selección por tema; control de opacidad de itinerarios ciclistas.
- Retoques agrupados de legibilidad, densidad de tarjetas, controles y ayudas emergentes.

## 2.14–2.20 — Rendimiento, protección y estadísticas

- Recursos locales, ejecución sin root, separación de interfaz y código.
- Trazado coloreado por métricas, marcas kilométricas, perfil interactivo y exportación GPX enriquecida.
- Búsqueda de anotaciones y POI, edición de ubicación y mejoras de navegación móvil.
- Cachés, precalentamiento, deduplicación de FIT y compresión de respuestas.
- Copias consistentes con verificación, restauración interactiva, retención y destino externo; exclusión de cachés regenerables.
- Estadísticas por periodo y temas claro y oscuro.

## 2.0–2.13 — Integraciones y experiencia de uso

- Revisión visual, cartografía ampliada, calendario de actividades y mejoras del perfil.
- Importación automática de fotografías geolocalizadas desde Immich, con deduplicación.
- Papelera y eliminación definitiva de datos locales sin borrar FIT originales.
- Exclusión de actividades de distancia cero, métricas de tiempo y optimización de la carga de mapas.

## 1.x — Ciclomapa

- Primera aplicación de archivo cartográfico de actividades FIT, con historial independiente, anotaciones y fotografías.
- Vista conjunta de recorridos, mapa de calor, filtros y ordenación.
- Paneles de detalles, perfil de altura, mapas alternativos y adaptación a móviles.
- Evolución de los controles y correcciones de estabilidad.


## Anexo histórico: migración a originales internos (3.6.3)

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
