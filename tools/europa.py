#!/usr/bin/env python3
"""Mapa poglądowa całej Europy (zoom 0-6) z OpenFreeMap, zapisana jako MOBK1 (jak paczki krajów).
Użycie: europa.py wyjscie.mobk"""
import gzip, hashlib, json, math, struct, sys, time, urllib.request

BBOX = (-25.0, 34.0, 45.0, 72.0)   # lon min, lat min, lon max, lat max
MAXZ = 6

def get(url, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'mapy-ciezarowka (offline packs)', 'Accept-Encoding': 'gzip'})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
        except Exception as e:
            if getattr(e, 'code', None) == 404:
                return b''
            time.sleep(5 * (i + 1))
    raise RuntimeError('nie pobrano ' + url)

def tx(lon, z): return int((lon + 180) / 360 * 2 ** z)
def ty(lat, z):
    la = math.radians(lat)
    return int((1 - math.log(math.tan(la) + 1 / math.cos(la)) / math.pi) / 2 * 2 ** z)

tj = json.loads(get('https://tiles.openfreemap.org/planet'))
url = tj['tiles'][0]
meta = {'minzoom': 0, 'maxzoom': MAXZ, 'bounds': list(BBOX), 'kraj': 'eu', 'ogolna': True,
        'attribution': '© OpenMapTiles © OpenStreetMap, OpenFreeMap'}
seen = {}; n = d = 0
with open(sys.argv[1], 'wb') as o:
    m = json.dumps(meta).encode(); o.write(b'MOBK1' + struct.pack('<I', len(m)) + m)
    for z in range(MAXZ + 1):
        for x in range(tx(BBOX[0], z), tx(BBOX[2], z) + 1):
            for y in range(ty(BBOX[3], z), ty(BBOX[1], z) + 1):
                raw = get(url.replace('{z}', str(z)).replace('{x}', str(x)).replace('{y}', str(y)))
                if not raw:
                    continue
                k = hashlib.sha1(raw).digest()
                if k in seen:
                    o.write(struct.pack('<BIII', z, x, y, 0xFFFFFFFF) + struct.pack('<BII', *seen[k])); d += 1
                else:
                    seen[k] = (z, x, y); o.write(struct.pack('<BIII', z, x, y, len(raw)) + raw)
                n += 1
print('kafelków', n, 'duplikatów', d)
