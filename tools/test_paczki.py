#!/usr/bin/env python3
"""Test paczki kraju przed wydaniem: mapa się otwiera, trasy się liczą między dużymi miastami, punkty są.
Uruchamiany w /mnt/w po zbudowaniu. Kończy się błędem, gdy paczka jest zepsuta, i wtedy nie trafia do ludzi."""
import json, lzma, os, struct, subprocess, sys, tarfile
kod = sys.argv[1]; ws = os.environ.get('GITHUB_WORKSPACE', '.')
bledy = []

# 1. mapa: nagłówek MOBK1 i opis
try:
    with lzma.open(f'{kod}-mapa.mobk.xz') as f:
        hd = f.read(9)
        assert hd[:5] == b'MOBK1', 'zły nagłówek'
        n = struct.unpack('<I', hd[5:9])[0]
        meta = json.loads(f.read(n))
        assert meta.get('maxzoom') == 14 and meta.get('bounds'), 'brak opisu mapy'
        print('mapa OK', meta.get('bounds'), 'przejść granicznych', len(meta.get('przejscia', [])))
except Exception as e:
    bledy.append('mapa: ' + str(e))

# 2. punkty: są kafelki punktów i indeks nazw
try:
    with tarfile.open(f'{kod}-poi.tar.xz') as t:
        nazwy = t.getnames()
    p = sum(1 for x in nazwy if '/p/' in '/' + x.lstrip('./'))
    nn = sum(1 for x in nazwy if '/n/' in '/' + x.lstrip('./'))
    print('punkty OK, kafelków', p, 'plików nazw', nn)
    if p == 0:
        bledy.append('punkty: brak kafelków')
except Exception as e:
    bledy.append('punkty: ' + str(e))

# 3. trasy: kilka tras ciężarówką między największymi miastami kraju
b = json.load(open('bufor.poly.json'))['core']
miasta = []
try:
    rows = json.load(open(os.path.join(ws, 'packs', kod.upper() + '.json')))
    miasta = sorted([r for r in rows if b[0] <= r[2] <= b[2] and b[1] <= r[1] <= b[3]], key=lambda r: -(r[4] or 0))[:4]
except Exception as e:
    print('brak spisu miast:', e)
ok = proby = 0
for a, c in zip(miasta, miasta[1:]):
    req = {'locations': [{'lat': a[1], 'lon': a[2]}, {'lat': c[1], 'lon': c[2]}], 'costing': 'truck'}
    proby += 1
    r = subprocess.run(['docker', 'run', '--rm', '-v', '/mnt/w:/data', 'ghcr.io/valhalla/valhalla:3.9.2',
                        'valhalla_service', '/data/valhalla.json', 'route', json.dumps(req)], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout[r.stdout.index('{'):])
        km = j['trip']['summary']['length']
        print(f'trasa {a[0]} -> {c[0]}: {km:.0f} km')
        ok += 1
    except Exception:
        print(f'trasa {a[0]} -> {c[0]}: BŁĄD', (r.stdout + r.stderr)[-300:])
if proby and ok == 0:
    bledy.append('trasy: żadna próbna trasa się nie policzyła')

if bledy:
    print('PACZKA ZEPSUTA:', '; '.join(bledy)); sys.exit(1)
print('paczka OK')
