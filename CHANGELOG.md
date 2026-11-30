# Historial de cambios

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
