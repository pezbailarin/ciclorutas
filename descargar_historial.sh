#!/bin/bash
set -euo pipefail
umask 077
BASE="$(cd "$(dirname "$0")" && pwd)"
EXPORT="$BASE/../onelap-fit-export"
cd "$BASE"
mkdir -p fit-history
exec 9>"$BASE/.history.lock"
flock -n 9 || { echo 'Ya hay una descarga de historial en curso.'; exit 1; }
python3 - "$BASE" "$EXPORT" <<'PY'
import configparser, os, pathlib, sys
base, export = map(pathlib.Path, sys.argv[1:])
target = base / 'config-history.ini'
config = configparser.ConfigParser(interpolation=None)
source = target if target.exists() else export / 'config.ini'
if not config.read(source):
    raise SystemExit(f'No se encuentra {source}')
if not config.has_section('onelap'):
    raise SystemExit('Falta la sección [onelap]')
config['onelap'].update(output_dir=str(base/'fit-history'), state_file=str(base/'.onelap-history-state.json'), start_date='', post_hook='')
fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as f:
    os.fchmod(f.fileno(), 0o600)
    config.write(f)
PY
# Solo descargar, nunca ejecutar sync_endurain.sh.
python3 "$EXPORT/onelap_fit_export.py" --config "$BASE/config-history.ini"
echo 'Descarga terminada. Pulsa Actualizar en Ciclorutas.'
