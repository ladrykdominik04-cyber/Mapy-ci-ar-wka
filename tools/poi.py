#!/usr/bin/env python3
"""Paczka punktów offline dla kraju: fotoradary, odcinkowe pomiary, parkingi TIR,
stacje paliw, tunele ADR, ograniczenia dla ciężarówek, ulice i numery domów.

Wynik: katalog z kafelkami (z=10): p/x/y.json (punkty, ograniczenia) i a/x/y.json (ulice, adresy). Każdy kafelek to lista elementów:
  [typ, id, tagi, g]
typ: "n" (punkt), "w" (droga), "r" (relacja)
g:   [lon, lat]                 punkt albo środek drogi
     [[lon, lat], ...]          pełny przebieg drogi
     [[rola, lon, lat], ...]    węzły relacji
Aplikacja odpowiada na te same zapytania co serwer Overpass, ale z tych plików.

Użycie: poi.py wejscie.osm.pbf katalog_wyjscia
"""
import json, math, os, re, sys
from collections import defaultdict
import osmium

Z = 10
N = 2 ** Z

def tile(lon, lat):
    x = int((lon + 180) / 360 * N)
    la = math.radians(max(-85.0, min(85.0, lat)))
    y = int((1 - math.log(math.tan(la) + 1 / math.cos(la)) / math.pi) / 2 * N)
    return min(N - 1, max(0, x)), min(N - 1, max(0, y))

def r5(v):
    return round(v, 5)

RESTR_KEYS = ['maxheight', 'maxheight:physical', 'maxweight', 'maxweight:hgv', 'maxaxleload', 'maxwidth', 'maxlength']
STREET_HW = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
             'service', 'road', 'track', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link',
             'pedestrian'}
PARK_KEEP = ['amenity', 'hgv', 'highway', 'name', 'brand', 'capacity:hgv', 'opening_hours', 'fee']
FUEL_KEEP = ['amenity', 'hgv', 'name', 'brand', 'opening_hours', 'fuel:HGV_diesel']
ADR_RX = re.compile(r'adr', re.I)

def pick(tags, keys):
    return {k: tags[k] for k in keys if k in tags}

class Out:
    """Zbiera rekordy i co jakiś czas dopisuje je do plików kafelków (mało pamięci)."""
    def __init__(self, dst):
        self.dst = dst
        self.t = defaultdict(list)
        self.tiles = set()
        self.ile = 0
        self.streets = defaultdict(set)   # kafelek -> nazwy już zapisane
        self.n = defaultdict(int)

    def path(self, tl):
        return os.path.join(self.dst, tl[2], str(tl[0]), f'{tl[1]}.jsonl')

    def add(self, kat, typ, oid, tags, g, tiles):
        rec = json.dumps([typ, oid, tags, g], ensure_ascii=False, separators=(',', ':'))
        warstwa = 'a' if kat in ('addr', 'street') else 'p'
        for x, y in tiles:
            tl = (x, y, warstwa)
            self.t[tl].append(rec)
            self.ile += 1
        self.n[kat] += 1
        if self.ile > 1500000:
            self.flush()

    def flush(self):
        for tl, recs in self.t.items():
            p = self.path(tl)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'a', encoding='utf-8') as f:
                f.write('\n'.join(recs) + '\n')
            self.tiles.add(tl)
        self.t = defaultdict(list)
        self.ile = 0

    def finish(self):
        self.flush()
        for tl in self.tiles:
            p = self.path(tl)
            with open(p, encoding='utf-8') as f:
                lines = [l for l in f.read().split('\n') if l]
            with open(p[:-1], 'w', encoding='utf-8') as f:
                f.write('[' + ','.join(lines) + ']')
            os.remove(p)

def kind(tags, is_area):
    """Rodzaj elementu albo None, jeśli nie potrzebny."""
    out = []
    hw = tags.get('highway')
    if hw == 'speed_camera':
        out.append('cam')
    am = tags.get('amenity')
    if am == 'parking' and tags.get('hgv') in ('yes', 'designated'):
        out.append('park')
    if hw in ('rest_area', 'services'):
        out.append('park')
    if am == 'fuel' and tags.get('hgv') != 'no':
        out.append('fuel')
    if 'addr:housenumber' in tags and ('addr:street' in tags or 'addr:place' in tags):
        out.append('addr')
    if not is_area and hw:
        if tags.get('tunnel') and any(ADR_RX.search(k) and re.match(r'^[A-Ea-e]', v or '') for k, v in tags.items()):
            out.append('tun')
        if any(k in tags for k in RESTR_KEYS) or tags.get('hgv') in ('no', 'destination', 'delivery') or tags.get('hazmat') == 'no':
            out.append('rst')
        if tags.get('name') and hw in STREET_HW:
            out.append('street')
    return out

class Rel(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.rels = []
        self.need = set()

    def relation(self, r):
        if r.tags.get('enforcement') != 'average_speed':
            return
        mem = [(m.role, m.ref) for m in r.members if m.type == 'n']
        if len(mem) < 2:
            return
        self.rels.append((r.id, pick(r.tags, ['enforcement', 'maxspeed', 'maxspeed:hgv']), mem))
        self.need.update(ref for _, ref in mem)

class Main(osmium.SimpleHandler):
    def __init__(self, out, need):
        super().__init__()
        self.o = out
        self.need = need
        self.loc = {}

    def node(self, n):
        if n.id in self.need and n.location.valid():
            self.loc[n.id] = (r5(n.location.lon), r5(n.location.lat))
        if not len(n.tags):
            return
        tags = {t.k: t.v for t in n.tags}
        ks = kind(tags, True)
        if not ks or not n.location.valid():
            return
        lon, lat = r5(n.location.lon), r5(n.location.lat)
        tl = [tile(lon, lat)]
        for k in ks:
            if k == 'cam':
                self.o.add(k, 'n', n.id, pick(tags, ['highway', 'direction', 'maxspeed']), [lon, lat], tl)
            elif k == 'park':
                self.o.add(k, 'n', n.id, pick(tags, PARK_KEEP), [lon, lat], tl)
            elif k == 'fuel':
                self.o.add(k, 'n', n.id, pick(tags, FUEL_KEEP), [lon, lat], tl)
            elif k == 'addr':
                self.o.add(k, 'n', n.id, pick(tags, ['addr:street', 'addr:place', 'addr:housenumber']), [lon, lat], tl)

    def way(self, w):
        if not len(w.tags):
            return
        tags = {t.k: t.v for t in w.tags}
        closed = len(w.nodes) > 3 and w.nodes[0].ref == w.nodes[-1].ref
        is_area = closed and (tags.get('area') == 'yes' or 'building' in tags or tags.get('amenity') in ('parking', 'fuel')
                              or tags.get('highway') in ('rest_area', 'services'))
        ks = kind(tags, is_area)
        if not ks:
            return
        pts = [(r5(n.lon), r5(n.lat)) for n in w.nodes if n.location.valid()]
        if not pts:
            return
        cx = r5(sum(p[0] for p in pts) / len(pts)); cy = r5(sum(p[1] for p in pts) / len(pts))
        ctl = [tile(cx, cy)]
        alltl = sorted({tile(*p) for p in pts})
        for k in ks:
            if k == 'park':
                self.o.add(k, 'w', w.id, pick(tags, PARK_KEEP), [cx, cy], ctl)
            elif k == 'fuel':
                self.o.add(k, 'w', w.id, pick(tags, FUEL_KEEP), [cx, cy], ctl)
            elif k == 'addr':
                self.o.add(k, 'w', w.id, pick(tags, ['addr:street', 'addr:place', 'addr:housenumber']), [cx, cy], ctl)
            elif k == 'tun':
                tg = {kk: vv for kk, vv in tags.items() if ADR_RX.search(kk)}
                tg.update(pick(tags, ['highway', 'tunnel', 'name']))
                self.o.add(k, 'w', w.id, tg, [list(p) for p in pts], alltl)
            elif k == 'rst':
                self.o.add(k, 'w', w.id, pick(tags, ['highway', 'hgv', 'hazmat', 'oneway'] + RESTR_KEYS), [list(p) for p in pts], alltl)
            elif k == 'street':
                # jedna pozycja na nazwę w kafelku: środkowy punkt drogi
                name = tags['name']
                mx, my = pts[len(pts) // 2]
                tl = tile(mx, my)
                if name in self.o.streets[tl]:
                    continue
                self.o.streets[tl].add(name)
                self.o.add(k, 'w', w.id, {'highway': tags['highway'], 'name': name}, [mx, my], [tl])

def main():
    src, dst = sys.argv[1], sys.argv[2]
    rel = Rel()
    rel.apply_file(src)
    os.makedirs(dst, exist_ok=True)
    out = Out(dst)
    h = Main(out, rel.need)
    h.apply_file(src, locations=True, idx='flex_mem')
    for rid, tags, mem in rel.rels:
        ms = [[role, *h.loc[ref]] for role, ref in mem if ref in h.loc]
        if len(ms) < 2:
            continue
        out.add('avg', 'r', rid, tags, ms, sorted({tile(m[1], m[2]) for m in ms}))
    out.finish()
    print('punkty', dict(out.n), 'kafelków', len(out.tiles))

if __name__ == '__main__':
    main()
