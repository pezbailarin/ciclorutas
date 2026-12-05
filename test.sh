#!/usr/bin/env bash
# Tests in an isolated container: never mount production data or configuration.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ${1:-} == --backup-only ]]; then
    exec python3 -m unittest discover -s tests -p test_backup.py -v
fi
if [[ $# != 0 ]]; then echo 'Uso: ./test.sh [--backup-only]' >&2; exit 2; fi
image=$(docker compose config --images)
if [[ -z "$image" || "$image" == *$'\n'* ]]; then echo 'No se pudo identificar una única imagen de Ciclorutas.' >&2; exit 1; fi
python3 tests/check_docker_context.py
python3 tests/check_git_guard.py
# Build explicitly from current source (does not stop or recreate the service).
docker compose build ciclorutas
# /source is deliberately not mounted: only the tests and host backup module.
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
    --user 1000:1000 -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/app:/test-support \
    --mount "type=bind,src=$PWD/tests,dst=/tests,readonly" \
    --mount "type=bind,src=$PWD/backup_tools.py,dst=/test-support/backup_tools.py,readonly" \
    --mount "type=bind,src=$PWD/https_setup.py,dst=/test-support/https_setup.py,readonly" \
    --mount "type=bind,src=$PWD/restore_photo_backup.py,dst=/test-support/restore_photo_backup.py,readonly" \
    --entrypoint python "$image" -m unittest discover -s /tests -v
