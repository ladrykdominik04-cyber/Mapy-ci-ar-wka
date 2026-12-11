# Zamienia polska.pmtiles na strumień MOBK1 (surowe kafelki, duplikaty jako odwołania), do spakowania xz.
# Format: b"MOBK1", u32 długość meta, meta JSON, potem wpisy: u8 z, u32 x, u32 y, u32 n, n bajtów (n=0xFFFFFFFF: u8 z,u32 x,u32 y kafelka-wzorca)
import sys, gzip, struct, json, hashlib
from pmtiles.reader import Reader, MmapSource, all_tiles
src, dst = sys.argv[1], sys.argv[2]
extra = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
f = open(src, 'rb'); r = Reader(MmapSource(f))
h = r.header(); md = r.metadata()
meta = {"minzoom": h["min_zoom"], "maxzoom": h["max_zoom"],
        "bounds": [h["min_lon_e7"]/1e7, h["min_lat_e7"]/1e7, h["max_lon_e7"]/1e7, h["max_lat_e7"]/1e7],
        "attribution": md.get("attribution", "© OpenStreetMap")}
meta.update(extra)
tiles = sorted(all_tiles(r.get_bytes), key=lambda t: (t[0][0], t[0][1], t[0][2]))
# Przycinanie: od z11 w górę bez kafelków leżących dalej niż ok. 5 km za granicą kraju (tam aplikacja bierze mapę sąsiada).
# Oddalone widoki (z<=10) zostają z pełnym pasem, żeby przy granicy nie było pustych miejsc.
import os, math
POLY = os.environ.get('POLY_KRAJU')
ZOOM_CIECIA, MARGINES = 11, 0.06   # stopnie, ok. 4-7 km
granica = None
if POLY and os.path.exists(POLY):
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    from shapely.prepared import prep
    pol, cur, dziura = [], None, False
    for ln in open(POLY).read().split('\n')[1:]:
        s = ln.strip()
        if not s: continue
        tk = s.split()
        if s == 'END':
            if cur is not None and len(cur) > 2 and not dziura: pol.append(Polygon(cur).buffer(0))
            cur = None; continue
        if len(tk) == 1: cur = []; dziura = s.startswith('!'); continue
        if cur is not None: cur.append((float(tk[0]), float(tk[1])))
    granica = prep(unary_union(pol).buffer(MARGINES))
def kafel_bbox(z, x, y):
    n = 2 ** z
    lon1, lon2 = x / n * 360 - 180, (x + 1) / n * 360 - 180
    lat1 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    lat2 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lon1, lat1, lon2, lat2
if granica is not None:
    przed = len(tiles)
    tiles = [t for t in tiles if t[0][0] < ZOOM_CIECIA or granica.intersects(box(*kafel_bbox(*t[0])))]
    print('przycięte kafelki poza pasem 5 km:', przed - len(tiles), 'z', przed)
seen = {}; n = 0; d = 0
with open(dst, 'wb') as o:
    m = json.dumps(meta).encode(); o.write(b"MOBK1" + struct.pack("<I", len(m)) + m)
    for (z, x, y), data in tiles:
        raw = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
        k = hashlib.sha1(raw).digest()
        if k in seen:
            o.write(struct.pack("<BIII", z, x, y, 0xFFFFFFFF) + struct.pack("<BII", *seen[k])); d += 1
        else:
            seen[k] = (z, x, y); o.write(struct.pack("<BIII", z, x, y, len(raw)) + raw)
        n += 1
print("kafelków", n, "duplikatów", d, meta)
