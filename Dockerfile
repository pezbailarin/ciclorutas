FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir Flask==3.1.2 fitdecode==0.10.0 Pillow==12.0.0 gunicorn==23.0.0 tzdata
COPY fetch_leaflet.py .
COPY static/vendor/leaflet/ static/vendor/leaflet/
RUN python fetch_leaflet.py
COPY fetch_maplibre.py .
RUN python fetch_maplibre.py
COPY app.py fit_data.py activity_xml.py gunicorn_conf.py .
COPY templates templates
COPY static static
USER 1000:1000
HEALTHCHECK --interval=60s --timeout=5s --start-period=60s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4).close()"]
CMD ["gunicorn","--config","gunicorn_conf.py","--bind","0.0.0.0:8080","--workers","1","--threads","4","--timeout","180","app:app"]
