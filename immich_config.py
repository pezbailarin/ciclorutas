"""Local encrypted configuration for the optional Immich integration."""
import json
import os
import tempfile
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken


def validate_url(value):
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 33 or ord(c) == 127 for c in value):
        raise ValueError('Dirección de Immich no válida')
    value = value.rstrip('/')
    try:
        p = urllib.parse.urlsplit(value)
        if p.scheme not in ('http', 'https') or not p.hostname or p.username is not None or p.password is not None or '?' in value or '#' in value or '\\' in value:
            raise ValueError()
        if p.port is not None and not 1 <= p.port <= 65535:
            raise ValueError()
    except ValueError:
        raise ValueError('Introduce una dirección HTTP o HTTPS de Immich sin credenciales') from None
    return value


def validate_key(value):
    if not isinstance(value, str) or not value or len(value) > 4096 or any(not 33 <= ord(c) <= 126 for c in value):
        raise ValueError('Clave API no válida')
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward an API key to a redirected destination.
        return None


class ImmichConfig:
    def __init__(self, data, legacy_url='', legacy_key=''):
        self.path = Path(data)/'.immich-config'
        self.key_path = Path(data)/'.immich-key'
        self.error = ''
        self.value = {'url':'', 'key':'', 'enabled':False}
        try:
            if self.path.is_symlink() or self.key_path.is_symlink():
                raise ValueError()
            if self.path.exists():
                # Never fall back to a possibly obsolete environment secret.
                stored = json.loads(self._cipher().decrypt(self.path.read_bytes()))
                self.value = self.candidate(stored)
            elif legacy_url and legacy_key:
                self.save({'url':legacy_url, 'key':legacy_key, 'enabled':True})
        except (ValueError, TypeError, OSError, InvalidToken):
            self.error = 'No se pudo recuperar la configuración de Immich. Vuelve a introducir la conexión.'

    def _cipher(self, create=False):
        if self.key_path.is_symlink():
            raise ValueError('Clave local no válida')
        if create and not self.key_path.exists():
            try:
                fd = os.open(self.key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, 'wb') as f:
                    f.write(Fernet.generate_key()); f.flush(); os.fsync(f.fileno())
            except FileExistsError:
                pass
        return Fernet(self.key_path.read_bytes().strip())

    def candidate(self, body):
        if not isinstance(body, dict) or type(body.get('enabled')) is not bool:
            raise ValueError('Estado de integración no válido')
        url = body.get('url', '')
        key = body.get('key', '')
        if not isinstance(key, str):
            raise ValueError('Clave API no válida')
        if not isinstance(url, str):
            raise ValueError('Dirección de Immich no válida')
        if url:
            url = validate_url(url)
        if not key and url == self.value['url']:
            key = self.value['key']
        # A changed URL must never inherit the old server's secret.
        if url:
            if key:
                key = validate_key(key)
        elif key:
            raise ValueError('Introduce la dirección del servidor')
        if body['enabled'] and not (url and key):
            raise ValueError('Introduce la dirección y la clave API')
        return {'url':url, 'key':key, 'enabled':body['enabled']}

    def save(self, body):
        value = self.candidate(body)
        if self.path.is_symlink():
            raise ValueError('Archivo de configuración no válido')
        raw = self._cipher(create=True).encrypt(json.dumps(value).encode())
        fd, name = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name+'-')
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(raw); f.flush(); os.fsync(f.fileno())
            os.replace(name, self.path)
        finally:
            Path(name).unlink(missing_ok=True)
        self.value = value
        self.error = ''
        return self.status()

    def status(self):
        return {'url':self.value['url'], 'has_key':bool(self.value['key']), 'enabled':self.enabled, 'error':self.error, 'stored':self.path.is_file() and not self.error}

    @property
    def enabled(self):
        return bool(self.value['enabled'] and self.value['url'] and self.value['key'])

    @staticmethod
    def request(config, path, payload=None, image=False):
        headers = {'x-api-key':config['key'], 'Accept':'application/octet-stream' if image else 'application/json'}
        data = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(payload).encode()
        req = urllib.request.Request(config['url'] + '/api/' + path, data=data, headers=headers)
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=40) as response:
            return response.read(60*1024*1024+1)

    def test(self, body):
        return self.test_candidate(self.candidate(body))

    def test_candidate(self, config):
        if not config['url'] or not config['key']:
            raise ValueError('Introduce la dirección y la clave API')
        # Exercise the actual read/search permission, not just public ping.
        raw = self.request(config, 'search/metadata', {'type':'IMAGE','size':1,'page':1})
        result = json.loads(raw)
        if not isinstance(result, dict) or not isinstance(result.get('assets'), dict) or not isinstance(result['assets'].get('items'), list):
            raise ValueError('Respuesta de Immich no válida')
        return {'ok':True}
