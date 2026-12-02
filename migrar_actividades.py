#!/usr/bin/env python3
"""Run on host, with old exporter and Ciclorutas stopped."""
from pathlib import Path
import argparse
import fcntl
import sys
from activity_storage import migrate


def main():
    root=Path(__file__).resolve().parent
    parser=argparse.ArgumentParser(description='Copiar y verificar los originales externos sin modificar sus nombres ni SQLite.')
    parser.add_argument('--fits',type=Path,default=root.parent/'onelap-fit-export'/'fit')
    parser.add_argument('--history',type=Path,default=root/'fit-history')
    args=parser.parse_args()
    if not (root/'data/map.sqlite').is_file(): raise ValueError('No se encuentra la instalación existente')
    for folder in (args.fits,args.history): print(f'Origen: {folder} ({"disponible" if folder.is_dir() else "NO EXISTE"})')
    if not args.fits.is_dir(): raise ValueError('Falta el origen FIT; indica --fits con la carpeta correcta. No se ha migrado.')
    if not args.history.is_dir(): raise ValueError('Falta fit-history; indica --history con la carpeta correcta. Si nunca hubo historial, crea una carpeta vacía y úsala expresamente.')
    if input('¿Exportador y Ciclorutas detenidos? Escribe MIGRAR: ').strip()!='MIGRAR': raise ValueError('Cancelado')
    with (root/'data/.photo-backup.lock').open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        total,copied=migrate([(args.fits,'fits'),(args.history,'history')],root/'data')
    print(f'Migración verificada: {total} originales, {copied} nuevos. No se ha eliminado ningún fichero de origen.')
    print('Comprueba ahora las actividades y crea una copia completa con ./backup.sh.')

if __name__=='__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as exc:
        print(f'Migración interrumpida: {exc}',file=sys.stderr);sys.exit(1)
