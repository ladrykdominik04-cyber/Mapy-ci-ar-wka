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

Użycie: poi.py wejscie.osm.pbf katalog_wyjscia [strefy_lez.osm.pbf]
"""
import json, math, os, re, sys, unicodedata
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

OVT = ['overtaking', 'overtaking:hgv', 'overtaking:forward', 'overtaking:backward', 'overtaking:hgv:forward', 'overtaking:hgv:backward']
RESTR_KEYS = ['maxheight', 'maxheight:physical', 'maxweight', 'maxweight:hgv', 'maxaxleload', 'maxwidth', 'maxlength']
STREET_HW = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
             'service', 'road', 'track', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link',
             'pedestrian'}
PARK_KEEP = ['amenity', 'hgv', 'highway', 'name', 'brand', 'operator', 'capacity:hgv', 'capacity', 'opening_hours', 'fee', 'toilets', 'shower', 'supervised', 'lit', 'maxstay']
FUEL_KEEP = ['amenity', 'hgv', 'name', 'brand', 'operator', 'opening_hours', 'fuel:HGV_diesel', 'fuel:diesel', 'fuel:adblue', 'fuel:lng', 'fuel:cng']
INNE_KEEP = ['amenity', 'shop', 'barrier', 'railway', 'hgv', 'name', 'brand', 'operator', 'opening_hours', 'car_wash', 'service:vehicle:truck', 'socket:type2_combo', 'socket:mcs', 'maxpower']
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
    sh = tags.get('shop')
    hgv = tags.get('hgv') in ('yes', 'designated')
    if sh in ('truck', 'truck_repair', 'tyres') or (sh == 'car_repair' and (hgv or tags.get('service:vehicle:truck') == 'yes')) or am == 'vehicle_inspection':
        out.append('serwis')
    if am in ('car_wash', 'truck_wash') and (hgv or am == 'truck_wash' or 'truck' in tags.get('car_wash', '') or 'tir' in tags.get('name', '').lower()):
        out.append('myjnia')
    if am == 'weighbridge':
        out.append('waga')
    if tags.get('barrier') == 'border_control':
        out.append('granica')
    if am == 'charging_station' and (hgv or 'socket:mcs' in tags):
        out.append('ladowarka')
    if tags.get('railway') == 'level_crossing':
        out.append('przejazd')
    if not is_area and hw:
        if tags.get('tunnel') and any(ADR_RX.search(k) and re.match(r'^[A-Ea-e]', v or '') for k, v in tags.items()):
            out.append('tun')
        if any(k in tags for k in RESTR_KEYS) or tags.get('hgv') in ('no', 'destination', 'delivery') or tags.get('hazmat') == 'no':
            out.append('rst')
        if tags.get('name') and hw in STREET_HW:
            out.append('street')
        if any(tags.get(k) in ('no', 'caution') for k in OVT):
            out.append('wypr')
    return out

INNE = ('serwis', 'myjnia', 'waga', 'granica', 'ladowarka')
AM_SKIP = {'bench', 'waste_basket', 'parking_space', 'bicycle_parking', 'vending_machine', 'telephone', 'post_box', 'recycling',
           'drinking_water', 'shelter', 'hunting_stand', 'toilets', 'clock', 'grit_bin', 'waste_disposal', 'letter_box', 'atm',
           'parking_entrance', 'motorcycle_parking', 'feeding_place', 'game_feeding', 'fountain', 'water_point', 'bbq'}
LAND = {'industrial', 'commercial', 'retail'}
BUD = {'warehouse', 'industrial', 'commercial', 'retail', 'office', 'factory', 'hangar', 'service'}

# cyrylica i greka na litery łacińskie, żeby dało się wyszukać „kyiv”, „thessaloniki” bez polskich znaków (tak samo robi aplikacja)
TRANS = dict(zip('абвгґдеєжзиіїйклмнопрстуфхцчшщьюяыэёъђјљњћџѓќѕαβγδεζηθικλμνξοπρσςτυφχψωάέήίόύώϊϋΐΰ',
    ['a','b','v','g','g','d','e','ie','zh','z','i','i','i','i','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','iu','ia','y','e','e','',
     'dj','j','lj','nj','c','dz','gj','kj','dz','a','v','g','d','e','z','i','th','i','k','l','m','n','x','o','p','r','s','s','t','y','f','ch','ps','o','a','e','i','i','o','y','o','i','y','i','y']))

def norm(t):
    t = t.lower().replace('ł', 'l').replace('ß', 'ss').replace('ı', 'i')
    t = ''.join(TRANS.get(c, c) for c in t)
    t = ''.join(c for c in unicodedata.normalize('NFKD', t) if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()

class Indeks:
    """Wyszukiwarka bez internetu: nazwy firm i miejsc (n/xx.json) oraz kody pocztowe (k/xx.json)."""
    def __init__(self):
        self.n = defaultdict(list)
        self.seen = set()
        self.kody = {}

    def label(self, tags):
        for k in ('shop', 'office', 'craft', 'industrial', 'amenity', 'tourism', 'man_made', 'landuse', 'building', 'company'):
            if k in tags:
                return k + '=' + tags[k]
        return ''

    def wanted(self, tags):
        if 'name' not in tags:
            return False
        if 'shop' in tags or 'office' in tags or 'craft' in tags or 'industrial' in tags or 'company' in tags:
            return True
        if tags.get('amenity') and tags['amenity'] not in AM_SKIP:
            return True
        if tags.get('tourism') in ('hotel', 'motel', 'hostel', 'guest_house', 'camp_site'):
            return True
        if tags.get('man_made') == 'works' or tags.get('landuse') in LAND or tags.get('building') in BUD:
            return True
        return False

    def node(self, tags, lon, lat):
        pc = tags.get('addr:postcode')
        if pc:
            pc = pc.strip().upper()
            e = self.kody.get(pc)
            if e is None:
                e = self.kody[pc] = [0.0, 0.0, 0, defaultdict(int)]
            e[0] += lon; e[1] += lat; e[2] += 1
            if tags.get('addr:city'):
                e[3][tags['addr:city']] += 1
        if not self.wanted(tags):
            return
        name = tags['name']
        inne = [tags[k] for k in ('name:pl', 'name:en', 'int_name', 'name:latin') if tags.get(k) and tags[k] != name]
        # nazwa w cyrylicy/grece: pokazujemy polską albo angielską, jeśli jest
        if inne and not re.search(r'[a-zA-Z]', name):
            name, inne = inne[0], [name] + inne[1:]
        key = (name, round(lon, 3), round(lat, 3))
        if key in self.seen:
            return
        self.seen.add(key)
        rec = [name, lon, lat, self.label(tags), tags.get('addr:city', '')]
        inne = list(dict.fromkeys(inne))
        if inne:
            rec.append('|'.join(inne))
        for p in {w[:2] for w in norm(' '.join([name] + inne)).split() if len(w) >= 2}:
            self.n[p].append(rec)

    def zapisz(self, dst):
        os.makedirs(os.path.join(dst, 'n'), exist_ok=True)
        for p, recs in self.n.items():
            with open(os.path.join(dst, 'n', p + '.json'), 'w', encoding='utf-8') as f:
                json.dump(recs, f, ensure_ascii=False, separators=(',', ':'))
        kp = defaultdict(dict)
        for pc, (sx, sy, c, miasta) in self.kody.items():
            m = max(miasta.items(), key=lambda x: x[1])[0] if miasta else ''
            kp[norm(pc).replace(' ', '')[:2] or '_'][pc] = [r5(sx / c), r5(sy / c), c, m]
        os.makedirs(os.path.join(dst, 'k'), exist_ok=True)
        for p, d in kp.items():
            with open(os.path.join(dst, 'k', p + '.json'), 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
        return sum(len(v) for v in self.n.values()), len(self.kody)

class Lez(osmium.SimpleHandler):
    """Strefy niskiej emisji (boundary=low_emission_zone) jako wielokąty."""
    def __init__(self):
        super().__init__()
        self.z = []

    def area(self, a):
        if a.tags.get('boundary') != 'low_emission_zone':
            return
        rings = []
        for o in a.outer_rings():
            rings.append([[r5(n.lon), r5(n.lat)] for n in o])
        if rings:
            self.z.append({'name': a.tags.get('name', ''), 'tags': {t.k: t.v for t in a.tags if t.k not in ('type', 'boundary')}, 'poly': rings})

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
        self.idx = Indeks()

    def node(self, n):
        if n.id in self.need and n.location.valid():
            self.loc[n.id] = (r5(n.location.lon), r5(n.location.lat))
        if not len(n.tags):
            return
        tags = {t.k: t.v for t in n.tags}
        ks = kind(tags, True)
        if not n.location.valid():
            return
        if not ks:
            if self.idx.wanted(tags) or 'addr:postcode' in tags:
                self.idx.node(tags, r5(n.location.lon), r5(n.location.lat))
            return
        lon, lat = r5(n.location.lon), r5(n.location.lat)
        tl = [tile(lon, lat)]
        for k in ks:
            if k == 'cam':
                self.o.add(k, 'n', n.id, pick(tags, ['highway', 'direction', 'maxspeed', 'maxspeed:hgv', 'maxspeed:hgv:conditional']), [lon, lat], tl)
            elif k == 'park':
                self.o.add(k, 'n', n.id, pick(tags, PARK_KEEP), [lon, lat], tl)
            elif k == 'fuel':
                self.o.add(k, 'n', n.id, pick(tags, FUEL_KEEP), [lon, lat], tl)
            elif k == 'addr':
                self.o.add(k, 'n', n.id, pick(tags, ['addr:street', 'addr:place', 'addr:housenumber']), [lon, lat], tl)
            elif k == 'przejazd':
                self.o.add(k, 'n', n.id, {'railway': 'level_crossing'}, [lon, lat], tl)
            elif k in INNE:
                self.o.add(k, 'n', n.id, pick(tags, INNE_KEEP), [lon, lat], tl)
        self.idx.node(tags, lon, lat)

    def way(self, w):
        if not len(w.tags):
            return
        tags = {t.k: t.v for t in w.tags}
        closed = len(w.nodes) > 3 and w.nodes[0].ref == w.nodes[-1].ref
        is_area = closed and (tags.get('area') == 'yes' or 'building' in tags or tags.get('amenity') in ('parking', 'fuel')
                              or tags.get('highway') in ('rest_area', 'services'))
        ks = kind(tags, is_area)
        named = closed and self.idx.wanted(tags)
        if not ks and not named and 'addr:postcode' not in tags:
            return
        pts = [(r5(n.lon), r5(n.lat)) for n in w.nodes if n.location.valid()]
        if not pts:
            return
        cx = r5(sum(p[0] for p in pts) / len(pts)); cy = r5(sum(p[1] for p in pts) / len(pts))
        self.idx.node(tags, cx, cy)
        ctl = [tile(cx, cy)]
        alltl = sorted({tile(*p) for p in pts})
        for k in ks:
            if k == 'park':
                self.o.add(k, 'w', w.id, pick(tags, PARK_KEEP), [cx, cy], ctl)
            elif k == 'fuel':
                self.o.add(k, 'w', w.id, pick(tags, FUEL_KEEP), [cx, cy], ctl)
            elif k == 'addr':
                self.o.add(k, 'w', w.id, pick(tags, ['addr:street', 'addr:place', 'addr:housenumber']), [cx, cy], ctl)
            elif k in INNE:
                self.o.add(k, 'w', w.id, pick(tags, INNE_KEEP), [cx, cy], ctl)
            elif k == 'tun':
                tg = {kk: vv for kk, vv in tags.items() if ADR_RX.search(kk)}
                tg.update(pick(tags, ['highway', 'tunnel', 'name']))
                self.o.add(k, 'w', w.id, tg, [list(p) for p in pts], alltl)
            elif k == 'wypr':
                self.o.add(k, 'w', w.id, pick(tags, ['highway', 'oneway'] + OVT), [list(p) for p in pts], alltl)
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
    nn, nk = h.idx.zapisz(dst)
    nl = 0
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        lz = Lez()
        lz.apply_file(sys.argv[3], locations=True)
        with open(os.path.join(dst, 'lez.json'), 'w', encoding='utf-8') as f:
            json.dump(lz.z, f, ensure_ascii=False, separators=(',', ':'))
        nl = len(lz.z)
    print('punkty', dict(out.n), 'kafelków', len(out.tiles), 'nazw', nn, 'kodów', nk, 'stref', nl)

if __name__ == '__main__':
    main()
