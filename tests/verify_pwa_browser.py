"""Optional real Chromium/service-worker smoke test, isolated HTTP fixture.
Run: python tests/verify_pwa_browser.py (Playwright + Chromium, no network).
Tests real browser cache/lifecycle, not production Flask, TLS or OS install UI.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import json
import mimetypes
import os
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
state = {'version': 'browser-test-one'}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        version = state['version']
        headers = {}
        if url.path == '/':
            body = (f'<!doctype html><html lang="es"><head><title>Ciclorutas fixture</title>'
                    '<link rel="manifest" href="/manifest.webmanifest">'
                    f'<script defer src="/static/js/pwa.js?v={version}"></script></head>'
                    f'<body><p id="release">{version}</p><button id="pwaInstall" hidden>Instalar aplicación</button>'
                    '<button id="pwaMenuUpdate" hidden>Actualizar aplicación</button></body></html>').encode()
            mime = 'text/html'
        elif url.path == '/sw.js':
            body = (ROOT/'static/pwa/sw.js').read_text().replace('/*__PWA_CONFIG__*/',
                f'const RELEASE = {json.dumps(version)}; const ASSETS = new Set(["/static/js/pwa.js"]);').encode()
            mime = 'application/javascript'; headers['Service-Worker-Allowed'] = '/'
        elif url.path == '/api/routes':
            body = b'{"private":"DO_NOT_CACHE"}'; mime = 'application/json'
        else:
            name = '/static/pwa/manifest.webmanifest' if url.path == '/manifest.webmanifest' else url.path
            path = ROOT/name.lstrip('/')
            if not name.startswith('/static/') or not path.is_file():
                self.send_error(404); return
            body = path.read_bytes(); mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
            if path.suffix == '.js': mime='application/javascript'
            if path.suffix == '.webmanifest': mime='application/manifest+json'
            headers['X-Ciclorutas-Release'] = version
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        for key, value in headers.items(): self.send_header(key, value)
        self.end_headers(); self.wfile.write(body)


def main():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM', '/usr/bin/chromium'), args=['--no-sandbox'])
            context = browser.new_context(); page = context.new_page()
            page.goto(base)
            page.wait_for_function("navigator.serviceWorker.getRegistration().then(r=>!!r?.active)")
            page.reload(); page.wait_for_function('!!navigator.serviceWorker.controller')
            assert page.evaluate('fetch("/api/routes").then(r=>r.json()).then(j=>j.private)') == 'DO_NOT_CACHE'
            entries = page.evaluate('''async()=>{const c=await caches.open('ciclorutas-static-browser-test-one');return (await c.keys()).map(r=>new URL(r.url).pathname+new URL(r.url).search)}''')
            assert set(entries) == {'/static/pwa/unavailable.html', '/static/js/pwa.js?v=browser-test-one'}, entries
            context.set_offline(True)
            page.goto(base); page.get_by_role('heading', name='Servidor no disponible').wait_for()
            context.set_offline(False); page.get_by_role('link', name='Reintentar').click()
            page.locator('#release').wait_for()
            second = context.new_page(); second.goto(base)
            state['version'] = 'browser-test-two'
            page.evaluate('navigator.serviceWorker.getRegistration().then(r=>r.update())')
            page.locator('.pwa-notice').wait_for()
            page.on('dialog', lambda dialog: dialog.accept())
            page.get_by_role('button', name='Actualizar', exact=True).click()
            page.get_by_text('Cierra las otras ventanas', exact=False).wait_for()
            assert page.locator('#release').inner_text() == 'browser-test-one'
            second.close(); page.get_by_role('button', name='Actualizar', exact=True).click()
            page.wait_for_function("document.getElementById('release')?.textContent === 'browser-test-two'")
            assert page.evaluate('caches.keys()') == ['ciclorutas-static-browser-test-two']
            browser.close()
            print('Chromium PWA: control real, caché pública, error/reintento y actualización sin recarga de otras ventanas: OK')
    finally:
        server.shutdown(); server.server_close()


if __name__ == '__main__': main()
