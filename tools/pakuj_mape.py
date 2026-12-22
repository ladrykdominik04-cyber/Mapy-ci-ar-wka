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

# Odchudzanie: w zbliżeniu (z>=13) z warstwy landcover wyrzucamy trawę i pola uprawne (lasy, wodę, mokradła zostawiamy).
ZOOM_ZIELEN, WYRZUC_KLASY = 13, {"grass", "farmland"}
def _vi(b, p):
    r = 0; s = 0
    while True:
        c = b[p]; p += 1; r |= (c & 127) << s; s += 7
        if c < 128: return r, p
def _enc(v):
    o = bytearray()
    while True:
        c = v & 127; v >>= 7
        if v: o.append(c | 128)
        else: o.append(c); return bytes(o)
def _filtruj_landcover(ly):
    # ly: zawartość warstwy; zwraca nową zawartość bez cech o klasie z WYRZUC_KLASY
    q = 0; cechy = []; reszta = []; keys = []; vals = []
    while q < len(ly):
        st = q; t, q = _vi(ly, q); w = t & 7; f = t >> 3
        if w == 2:
            L, q = _vi(ly, q); body = ly[q:q + L]; q += L
            if f == 2: cechy.append((st, q, body))
            else:
                reszta.append((st, q))
                if f == 3: keys.append(body.decode())
                elif f == 4:  # value: pole 1 = string
                    try:
                        t2, p2 = _vi(body, 0)
                        if t2 >> 3 == 1 and t2 & 7 == 2:
                            L2, p2 = _vi(body, p2); vals.append(body[p2:p2 + L2].decode())
                        else: vals.append(None)
                    except Exception: vals.append(None)
        elif w == 0:
            _, q = _vi(ly, q); reszta.append((st, q))
        else:
            return ly
    if "class" not in keys: return ly
    ki = keys.index("class"); zle = {i for i, v in enumerate(vals) if v in WYRZUC_KLASY}
    out = bytearray(); porz = 0
    # zachowaj kolejność: najpierw wszystko co nie jest cechą, potem cechy (kolejność pól w protobuf nie ma znaczenia)
    for a, b in reszta: out += ly[a:b]
    for a, b, body in cechy:
        r = 0; tags = None
        while r < len(body):
            t, r = _vi(body, r)
            if t & 7 == 2:
                L, r = _vi(body, r)
                if t >> 3 == 2:
                    tags = []; pp = r
                    while pp < r + L:
                        v, pp = _vi(body, pp); tags.append(v)
                r += L
            elif t & 7 == 0: _, r = _vi(body, r)
            else: break
        if tags and any(tags[i] == ki and tags[i + 1] in zle for i in range(0, len(tags) - 1, 2)): porz += 1; continue
        out += ly[a:b]
    return bytes(out)
def odchudz_kafel(z, raw):
    if z < ZOOM_ZIELEN: return raw
    out = bytearray(); p = 0
    while p < len(raw):
        st = p; t, p = _vi(raw, p)
        if t & 7 != 2: return raw
        L, p = _vi(raw, p); ly = raw[p:p + L]; p += L
        if t >> 3 == 3:
            q = 0; name = ''
            while q < len(ly):
                t2, q = _vi(ly, q)
                if t2 & 7 == 2:
                    L2, q = _vi(ly, q)
                    if t2 >> 3 == 1: name = ly[q:q + L2].decode(); break
                    q += L2
                elif t2 & 7 == 0: _, q = _vi(ly, q)
                else: break
            if name == 'landcover':
                nl = _filtruj_landcover(ly)
                out += _enc(t) + _enc(len(nl)) + nl; continue
        out += raw[st:p]
    return bytes(out)
seen = {}; n = 0; d = 0
with open(dst, 'wb') as o:
    m = json.dumps(meta).encode(); o.write(b"MOBK1" + struct.pack("<I", len(m)) + m)
    for (z, x, y), data in tiles:
        raw = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
        raw = odchudz_kafel(z, raw)
        k = hashlib.sha1(raw).digest()
        if k in seen:
            o.write(struct.pack("<BIII", z, x, y, 0xFFFFFFFF) + struct.pack("<BII", *seen[k])); d += 1
        else:
            seen[k] = (z, x, y); o.write(struct.pack("<BIII", z, x, y, len(raw)) + raw)
        n += 1
print("kafelków", n, "duplikatów", d, meta)
