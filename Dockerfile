FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY fetch_leaflet.py .
COPY static/vendor/leaflet/ static/vendor/leaflet/
RUN python fetch_leaflet.py
COPY fetch_maplibre.py .
RUN python fetch_maplibre.py
COPY export_service.py planned_elevation.py geocoder.py planner_exploration.py brouter_client.py planned_routes.py planned_gpx.py onelap_client.py onelap_service.py activity_storage.py LICENSE-onelap.txt app.py performance.py records.py comparisons.py duplicates.py bikes.py fit_data.py activity_xml.py gunicorn_conf.py limits.py photo_service.py system_service.py immich_config.py mobvoi_probe.py mobvoi_config.py mobvoi_service.py security.py .
COPY demo_assets demo_assets
RUN test -s demo_assets/gravel-espana.fit && test -s demo_assets/carretera-usa.fit && test -s demo_assets/garmin-edge1050.fit && test -s demo_assets/etxalar.gpx && python demo_assets/fetch_photos.py
COPY templates templates
COPY static static
USER 1000:1000
HEALTHCHECK --interval=60s --timeout=5s --start-period=60s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4).close()"]
CMD ["gunicorn","--config","gunicorn_conf.py","--bind","0.0.0.0:8080","--workers","1","--threads","4","--timeout","180","app:app"]
