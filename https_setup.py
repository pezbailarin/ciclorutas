"""Host-only private HTTPS setup. Never reset Serve/Funnel or enable Funnel."""
import argparse
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

PORT = 10000
TARGET = 'http://127.0.0.1:8097'
KEYS = {'CICLORUTAS_BIND': '127.0.0.1', 'CICLORUTAS_SECURE_COOKIE': '1'}
ENV = Path('.env')
STATE = Path('.env.https-state')


def run(*args, capture=True):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE if capture else None).stdout


def config():
    result = []
    for cmd in ('serve', 'funnel'):
        obj = json.loads(run('sudo', 'tailscale', cmd, 'status', '--json'))
        if obj is None:
            obj = {}
        if not isinstance(obj, dict):
            raise RuntimeError('Formato inesperado de Tailscale; no se modificará su configuración.')
        result.append(obj)
    return result


def port_present(obj):
    if isinstance(obj, dict):
        return any(str(k) == str(PORT) or str(k).endswith(':'+str(PORT)) or port_present(v) for k,v in obj.items())
    if isinstance(obj, list):
        return any(port_present(v) for v in obj)
    return False


def public_on_port(configs):
    return any(v for c in configs for k,v in (c.get("AllowFunnel") or {}).items() if k.endswith(":"+str(PORT)))


def private_ours(obj, host):
    key = f'{host}:{PORT}'
    web = obj.get('Web', {}) or {}
    tcp = obj.get('TCP', {}) or {}
    funnel = obj.get('AllowFunnel', {}) or {}
    entries = {k:v for k,v in web.items() if k.endswith(':'+str(PORT))}
    return (set(entries) == {key} and entries[key] == {'Handlers': {'/': {'Proxy': TARGET}}}
            and tcp.get(str(PORT), {}).get('HTTPS') is True
            and not any(v for k,v in funnel.items() if k.endswith(':'+str(PORT))))


def assert_free(configs, listeners):
    if any(port_present(c) for c in configs) or any(re.search(r':'+str(PORT)+r'\s', line) for line in listeners.splitlines()):
        raise RuntimeError(f'Puerto {PORT} ocupado o reservado. No se cambiará ningún servicio.')


def split_env(text):
    lines = text.splitlines(keepends=True)
    found = {k: [] for k in KEYS}
    kept = []
    for line in lines:
        m = re.match(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=', line)
        if m and m[1] in KEYS:
            # Refuse non-simple/multiline definitions rather than corrupting dotenv.
            if not re.fullmatch(r'\s*(?:export\s+)?'+m[1]+r'\s*=\s*(?:[0-9.]+|"[0-9.]+"|\'[0-9.]+\')?\s*(?:#[^\n]*)?\n?', line):
                raise RuntimeError(f'Definición no simple de {m[1]} en .env; revisarla manualmente.')
            found[m[1]].append(line)
        else:
            kept.append(line)
    return ''.join(kept), found


def atomic(path, text):
    fd, name = tempfile.mkstemp(prefix='.env.https-tmp-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def apply_env(values):
    text = ENV.read_text() if ENV.exists() else ''
    base, _ = split_env(text)
    if base and not base.endswith('\n'): base += '\n'
    atomic(ENV, base + ''.join(line.rstrip('\n')+'\n' for lines in values.values() for line in lines))


def check_env():
    if any(k in os.environ for k in KEYS):
        raise RuntimeError('Desexporta CICLORUTAS_BIND y CICLORUTAS_SECURE_COOKIE antes de continuar.')
    if ENV.is_symlink() or STATE.is_symlink():
        raise RuntimeError('No se modifican archivos de configuración enlazados.')


def compose_check():
    c = json.loads(run('docker','compose','config','--format','json'))['services']['ciclorutas']
    ports = c.get('ports', [])
    if len(ports)!=1 or ports[0].get('host_ip')!='127.0.0.1' or str(ports[0].get('published'))!='8097' or ports[0].get('target')!=8080 or str(c['environment'].get('CICLORUTAS_SECURE_COOKIE'))!='1':
        raise RuntimeError('Compose no confirma la publicación local y las cookies seguras.')


def runtime_check():
    cid = run("docker", "compose", "ps", "-q", "ciclorutas").strip()
    if not cid: raise RuntimeError("No se encuentra el contenedor en ejecución.")
    bindings = json.loads(run("docker", "inspect", "--format", "{{json .NetworkSettings.Ports}}", cid))
    if bindings.get("8080/tcp") != [{"HostIp":"127.0.0.1", "HostPort":"8097"}] or any(v for k,v in bindings.items() if k!="8080/tcp"):
        raise RuntimeError("El contenedor no confirma una única publicación local.")


def rebuild():
    run('docker','compose','up','-d','--build',capture=False)


def health(url, secure=False):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last = None
    for _ in range(20):
        try:
            with opener.open(url+'/api/health', timeout=5) as r:
                if json.load(r).get('status')!='ok' or r.geturl()!=url+'/api/health': raise RuntimeError('Respuesta de salud inesperada.')
            if secure:
                with opener.open(url+'/login',timeout=5) as r:
                    cookies = r.headers.get_all('Set-Cookie') or []
                    if not any(c.startswith('ciclorutas_session=') and all(flag in c.lower() for flag in ('; secure','; httponly','samesite=lax')) for c in cookies):
                        raise RuntimeError('No se confirmaron las cookies seguras.')
            return
        except (OSError, ValueError, RuntimeError) as e:
            last=e; time.sleep(2)
    raise RuntimeError(f'No se verificó {url}: {type(last).__name__}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rollback',action='store_true',help='retirar solo el Serve creado aquí y restaurar acceso anterior')
    parser.add_argument('--verify',action='store_true',help='verificar configuración actual sin modificarla')
    args=parser.parse_args()
    check_env()
    run('sudo','-v',capture=False)
    if args.rollback or args.verify:
        saved=json.loads(STATE.read_text())
        host=saved['host']; url=f'https://{host}:{PORT}'
        configs=config()
        owned=private_ours(configs[0],host) and not public_on_port(configs)
        if args.verify:
            if not owned: raise RuntimeError('No se confirma Serve privado en el puerto previsto.')
            compose_check(); runtime_check(); health(url,True); print('HTTPS privado y cookies verificadas:',url); return
        if any(port_present(c) for c in configs) and not owned:
            raise RuntimeError('El puerto tiene otra configuración; no se retirará automáticamente.')
        print('Se retirará únicamente el acceso HTTPS de Ciclorutas y se restaurará su configuración HTTP anterior (puede volver a ser accesible por LAN).')
        if input('Escribe RESTAURAR para continuar: ')!='RESTAURAR': return
        if owned: run('sudo','tailscale','serve',f'--https={PORT}','off',capture=False)
        apply_env(saved['previous']); rebuild(); health(TARGET); STATE.unlink()
        print('Configuración anterior restaurada.'); return
    if STATE.exists(): raise RuntimeError('Ya existe una operación registrada. Usa --verify o --rollback.')
    status=json.loads(run('tailscale','status','--json'))
    host=status.get('Self',{}).get('DNSName','').rstrip('.')
    if status.get('BackendState')!='Running' or not re.fullmatch(r'[a-zA-Z0-9.-]+\.ts\.net',host):
        raise RuntimeError('Tailscale debe estar conectado y tener nombre DNS válido.')
    assert_free(config(),run('ss','-ltnH'))
    previous=split_env(ENV.read_text() if ENV.exists() else '')[1]
    print(f'Ciclorutas quedará accesible solo por Tailscale Serve: https://{host}:{PORT}\nSe cerrará el acceso HTTP remoto al puerto 8097. No se modificará Funnel ni se abrirán puertos del router.\nLos servicios del mismo nombre DNS comparten ámbito de cookies aunque usen otros puertos; deben ser de confianza.\nSe reconstruirá el contenedor. Puedes revertir con ./setup-https.sh --rollback.')
    if input('Escribe ACTIVAR para continuar: ')!='ACTIVAR': return
    assert_free(config(),run('ss','-ltnH'))
    atomic(STATE,json.dumps({'host':host,'previous':previous}))
    apply_env({k:[f'{k}={v}\n'] for k,v in KEYS.items()})
    compose_check(); rebuild(); runtime_check(); health(TARGET)
    assert_free(config(),run('ss','-ltnH'))
    run('sudo','tailscale','serve','--bg',f'--https={PORT}',TARGET,capture=False)
    configs=config()
    if not private_ours(configs[0],host) or public_on_port(configs):
        raise RuntimeError('No se pudo confirmar la configuración privada; revisa tailscale serve status.')
    url=f'https://{host}:{PORT}'; health(url,True)
    print('HTTPS privado y cookies verificadas:',url)


if __name__=='__main__':
    try: main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f'Operación detenida: {e if isinstance(e,RuntimeError) else type(e).__name__}.',file=__import__('sys').stderr)
        if STATE.exists(): print('Configuración registrada. Consulta ./setup-https.sh --verify o --rollback. No ejecutes tailscale serve reset.',file=__import__('sys').stderr)
        raise SystemExit(1)
