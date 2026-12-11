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
import os
def hilbert(z, x, y):
    d, s = 0, 1 << (z - 1) if z > 0 else 0
    while s > 0:
        rx = 1 if (x & s) else 0; ry = 1 if (y & s) else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1: x = s - 1 - x; y = s - 1 - y
            x, y = y, x
        s >>= 1
    return d
if os.environ.get('KOLEJNOSC') == 'hilbert':
    tiles = sorted(all_tiles(r.get_bytes), key=lambda t: (t[0][0], hilbert(*t[0])))
else:
    tiles = sorted(all_tiles(r.get_bytes), key=lambda t: (t[0][0], t[0][1], t[0][2]))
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
