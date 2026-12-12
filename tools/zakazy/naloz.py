#!/usr/bin/env python3
"""Nakłada oficjalne ograniczenia (zakazy/*.jsonl.gz) na drogi z OSM.
Wynik: plik zmian .osc z drogami, którym dopisujemy maxheight/maxweight/maxaxleload/maxlength/maxwidth
(zawsze niższa z wartości: istniejąca w OSM albo oficjalna). Potem: osmium apply-changes.

Dopasowanie:
- linia (ograniczenie wzdłuż odcinka drogi): punkty co 15 m; droga musi biec max 8 m od nich
  w tym samym kierunku (±25°) przez min. 2 punkty (albo 1, gdy całe ograniczenie jest krótsze niż 30 m);
- punkt (znak): najbliższa droga do 15 m, przy podanym kierunku znaku zgodna co do kierunku (±35°).

Użycie: naloz.py drogi.osm.pbf zmiany.osc [minlon,minlat,maxlon,maxlat] zakazy/*.jsonl.gz
"""
import gzip, json, math, sys
from collections import defaultdict
import osmium

DROGI = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'service', 'living_street',
         'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road', 'track'}
KOM = 0.0003  # komórka siatki (~33 m szer.)


def wartosc(s):
    try:
        return float(str(s).replace(',', '.').split()[0].rstrip('mt'))
    except (ValueError, IndexError):
        return None


def kurs(a, b):
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.degrees(math.atan2((b[0] - a[0]) * k, b[1] - a[1])) % 360


def roznica(a, b):
    d = abs(a - b) % 180
    return min(d, 180 - d)


def odl_seg(p, a, b):
    k = math.cos(math.radians(p[1])) * 111320.0
    ax, ay = (a[0] - p[0]) * k, (a[1] - p[1]) * 111320.0
    bx, by = (b[0] - p[0]) * k, (b[1] - p[1]) * 111320.0
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / L)) if L else 0.0
    return math.hypot(ax + dx * t, ay + dy * t)


def hav(a, b):
    return odl_seg(a, b, b)


def wczytaj(pliki, bbox):
    feats = []
    for f in pliki:
        with gzip.open(f, 'rt', encoding='utf-8') as fh:
            for l in fh:
                r = json.loads(l)
                pts = r.get('g') or [r['p']]
                if bbox and not any(bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3] for x, y in pts):
                    continue
                # ograniczenia równe ogólnym limitom (4 m, 2,55 m, 44 t, 11,5 t, 18,75 m) nic nie zmieniają — pomijamy
                if r['t'] == 'hazmat':
                    feats.append(r); continue
                if r['v'] >= {'maxheight': 4.0, 'maxwidth': 2.55, 'maxweight': 44, 'maxaxleload': 11.5, 'maxlength': 18.75}.get(r['t'], 1e9):
                    continue
                feats.append(r)
    return feats


def probki(feats):
    """Punkty kontrolne w siatce: (indeks cechy, punkt, kurs lub None)."""
    siatka = defaultdict(list)
    for i, r in enumerate(feats):
        if 'g' in r:
            g = r['g']; dl = 0.0; pk = []
            for a, b in zip(g, g[1:]):
                L = hav(a, b); n = max(1, int(L // 15)); kr = kurs(a, b)
                for s in range(n):
                    t = s / n
                    pk.append(([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], kr))
                dl += L
            pk.append((g[-1], kurs(g[-2], g[-1])))
            r['_n'] = len(pk); r['_dl'] = dl
            for p, kr in pk:
                siatka[(int(p[0] // KOM), int(p[1] // KOM))].append((i, p, kr))
        else:
            r['_n'] = 1; r['_dl'] = 0
            p = r['p']
            siatka[(int(p[0] // KOM), int(p[1] // KOM))].append((i, p, r.get('b')))
    return siatka


class Drogi(osmium.SimpleHandler):
    def __init__(self, feats, siatka):
        super().__init__()
        self.f, self.s = feats, siatka
        self.lin = defaultdict(lambda: defaultdict(int))   # cecha -> droga -> ile punktów
        self.pkt = {}                                        # cecha -> (odl, droga)
        self.drogi = {}
        self.gruby = {(int(x // 0.01), int(y // 0.01)) for (x, y) in ((c[0] * KOM, c[1] * KOM) for c in siatka)}

    def way(self, w):
        hw = w.tags.get('highway')
        if hw not in DROGI:
            return
        try:
            nd = [(n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(nd) < 2:
            return
        xs = [p[0] for p in nd]; ys = [p[1] for p in nd]
        x0, x1, y0, y1 = int(min(xs) // 0.01) - 1, int(max(xs) // 0.01) + 1, int(min(ys) // 0.01) - 1, int(max(ys) // 0.01) + 1
        if (x1 - x0) * (y1 - y0) < 400:
            if not any((cx, cy) in self.gruby for cx in range(x0, x1 + 1) for cy in range(y0, y1 + 1)):
                return
        traf = False
        for a, b in zip(nd, nd[1:]):
            kr = kurs(a, b); L = hav(a, b); n = max(1, int(L // 20))
            widz = set()
            for s in range(n + 1):
                t = s / n
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                cx, cy = int(x // KOM), int(y // KOM)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        widz.add((cx + dx, cy + dy))
            for c in widz:
                for i, p, pkr in self.s.get(c, ()):
                    d = odl_seg(p, a, b)
                    if 'g' in self.f[i]:
                        if d <= 8 and roznica(pkr, kr) <= 25:
                            self.lin[i][w.id] += 1; traf = True
                    elif d <= 15 and (pkr is None or roznica(pkr, kr) <= 35):
                        st = self.pkt.get(i)
                        if st is None or d < st[0]:
                            self.pkt[i] = (d, w.id); traf = True
        if traf:
            self.drogi[w.id] = (w.version, [n.ref for n in w.nodes], {t.k: t.v for t in w.tags})


def main():
    wej, wyj = sys.argv[1], sys.argv[2]
    reszta = sys.argv[3:]
    bbox = None
    if reszta and ',' in reszta[0] and not reszta[0].endswith('.gz'):
        bbox = [float(x) for x in reszta.pop(0).split(',')]
    feats = wczytaj(reszta, bbox)
    print(f'ograniczeń w obszarze: {len(feats)}', flush=True)
    if not feats:
        open(wyj, 'w').close(); return
    h = Drogi(feats, probki(feats))
    h.apply_file(wej, locations=True, idx='flex_mem')

    nowe = defaultdict(dict)  # droga -> tag -> wartość (najniższa)
    ok_lin = ok_pkt = 0
    for i, dr in h.lin.items():
        r = feats[i]; prog = 1 if r['_dl'] < 30 else 2
        trafione = [wid for wid, ile in dr.items() if ile >= prog]
        if trafione:
            ok_lin += 1
        for wid in trafione:
            st = nowe[wid].get(r['t'])
            nowe[wid][r['t']] = r['v'] if r['t'] == 'hazmat' else (min(st, r['v']) if st else r['v'])
    for i, (d, wid) in h.pkt.items():
        r = feats[i]; ok_pkt += 1
        st = nowe[wid].get(r['t'])
        nowe[wid][r['t']] = r['v'] if r['t'] == 'hazmat' else (min(st, r['v']) if st else r['v'])
    nlin = sum(1 for r in feats if 'g' in r)
    print(f'dopasowane: linie {ok_lin}/{nlin}, znaki {ok_pkt}/{len(feats) - nlin}', flush=True)

    zm = 0
    from xml.sax.saxutils import quoteattr
    with open(wyj, 'w', encoding='utf-8') as o:
        o.write('<?xml version="1.0" encoding="UTF-8"?>\n<osmChange version="0.6" generator="zakazy">\n<modify>\n')
        for wid, tagi in nowe.items():
            ver, nds, tg = h.drogi[wid]
            zmiana = False
            for t, v in tagi.items():
                if t == 'hazmat':
                    if tg.get('hazmat') != 'no':
                        tg['hazmat'] = 'no'; zmiana = True
                    continue
                st = wartosc(tg.get(t)) if t in tg else None
                if st is None or v < st - 0.01:
                    tg[t] = ('%g' % v); zmiana = True
            if not zmiana:
                continue
            zm += 1
            o.write(f'<way id="{wid}" version="{(ver or 0) + 1}">\n')
            for n in nds:
                o.write(f'<nd ref="{n}"/>\n')
            for k, v in tg.items():
                o.write(f'<tag k={quoteattr(k)} v={quoteattr(v)}/>\n')
            o.write('</way>\n')
        o.write('</modify>\n</osmChange>\n')
    print(f'zmienione drogi: {zm}', flush=True)


if __name__ == '__main__':
    main()
