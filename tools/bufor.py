# Wczytuje plik .poly kraju (Geofabrik), poszerza o bufor (stopnie) i zapisuje .poly oraz rdzeń (bbox) do JSON
import sys, json
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
src, dst, buf = sys.argv[1], sys.argv[2], float(sys.argv[3])
polys, cur, hole = [], None, False
lines = open(src).read().split('\n')[1:]
for ln in lines:
    t = ln.strip()
    if not t: continue
    tok = t.split()
    if t == 'END':
        if cur is not None and len(cur) > 2: polys.append((hole, cur))
        cur = None; continue
    if len(tok) == 1:
        cur = []; hole = t.startswith('!'); continue
    if cur is not None: cur.append((float(tok[0]), float(tok[1])))
outer = unary_union([Polygon(c) for h, c in polys if not h])
core = outer.bounds
g = outer.buffer(buf, resolution=4).simplify(0.01)
geoms = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
with open(dst, 'w') as o:
    o.write('bufor\n')
    for i, pg in enumerate(geoms):
        o.write(f'{i+1}\n')
        for x, y in pg.exterior.coords: o.write(f'   {x:.6f}   {y:.6f}\n')
        o.write('END\n')
    o.write('END\n')
json.dump({"core": [round(v, 4) for v in core], "bounds": [round(v, 4) for v in g.bounds]}, open(dst + '.json', 'w'))
print('rdzeń', core, 'z buforem', g.bounds)
