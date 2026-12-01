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
