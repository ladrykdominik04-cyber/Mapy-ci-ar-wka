#!/usr/bin/env python3
"""Pobiera oficjalne ograniczenia dla ciężarówek (wysokość, masa, nacisk osi, długość, szerokość)
z otwartych baz państw i zapisuje je w jednym formacie: zakazy/{kraj}.jsonl.gz

Każda linia: {"t": "maxheight|maxweight|maxaxleload|maxlength|maxwidth", "v": liczba,
              "g": [[lon, lat], ...]   (linia wzdłuż drogi)  albo  "p": [lon, lat], "b": kierunek (znak),
              "z": "źródło/id"}
Użycie: pobierz.py no nl lu ...
"""
import gzip, json, math, re, sys, time, urllib.request, urllib.parse

UA = {'User-Agent': 'SkrzydlataNavi/1.0 (+https://github.com/ladrykdominik04-cyber/Mapy-ci-ar-wka)'}


def get(url, headers=None, tries=5):
    h = dict(UA); h.update(headers or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            print('  ponawiam', url[:120], e, flush=True)
            time.sleep(5 * (i + 1))


def hav(a, b):
    R = 6371000.0
    la1, la2 = math.radians(a[1]), math.radians(b[1])
    d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(d))


def uprosc(pts, tol=4.0):
    """Douglas-Peucker w metrach (prosto, bez shapely)."""
    if len(pts) < 3:
        return pts
    k = math.cos(math.radians(pts[0][1])) * 111320.0
    P = [((x - pts[0][0]) * k, (y - pts[0][1]) * 111320.0) for x, y in pts]
    keep = [False] * len(P); keep[0] = keep[-1] = True
    stos = [(0, len(P) - 1)]
    while stos:
        a, b = stos.pop()
        ax, ay = P[a]; bx, by = P[b]; dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
        best, bi = -1, -1
        for i in range(a + 1, b):
            px, py = P[i]
            if L:
                t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L)); qx, qy = ax + dx * t, ay + dy * t
            else:
                qx, qy = ax, ay
            d = (px - qx) ** 2 + (py - qy) ** 2
            if d > best:
                best, bi = d, i
        if bi > 0 and best > tol * tol:
            keep[bi] = True; stos += [(a, bi), (bi, b)]
    return [[round(p[0], 6), round(p[1], 6)] for p, k_ in zip(pts, keep) if k_]


# ---------- Norwegia: NVDB (Statens vegvesen), licencja NLOD ----------
NVDB = 'https://nvdbapiles.atlas.vegvesen.no/vegobjekter/api/v4/vegobjekter/'


def nvdb_linie(wkt):
    """WKT w srid 4326 z NVDB ma kolejność 'lat lon [z]'. Zwraca listę linii [[lon,lat],...]."""
    out = []
    for grp in re.findall(r'\(([^()]+)\)', wkt):
        pts = []
        for p in grp.split(','):
            c = p.split()
            if len(c) >= 2:
                pts.append([float(c[1]), float(c[0])])
        if pts:
            out.append(pts)
    return out


def nvdb(typ, cb):
    url = NVDB + str(typ) + '?' + urllib.parse.urlencode({'inkluder': 'egenskaper,geometri', 'srid': '4326', 'antall': 1000})
    n = 0
    while url:
        j = json.loads(get(url, {'X-Client': 'SkrzydlataNavi', 'Accept': 'application/json'}))
        for o in j.get('objekter', []):
            eg = {e.get('navn'): e.get('verdi') for e in o.get('egenskaper', [])}
            g = (o.get('geometri') or {}).get('wkt')
            if g:
                cb(o['id'], eg, g); n += 1
        m = j.get('metadata', {})
        url = m.get('neste', {}).get('href') if m.get('returnert') else None
    print(f'  NVDB {typ}: {n} obiektów', flush=True)


def kraj_no(zapisz):
    def wys(oid, eg, wkt):
        v = eg.get('Skilta høyde')
        if not v or not (1.5 < float(v) < 4.7):
            return
        for ln in nvdb_linie(wkt):
            if len(ln) == 1:
                zapisz({'t': 'maxheight', 'v': float(v), 'p': ln[0], 'z': f'no591/{oid}'})
            else:
                zapisz({'t': 'maxheight', 'v': float(v), 'g': uprosc(ln), 'z': f'no591/{oid}'})
    nvdb(591, wys)

    def bk(oid, eg, wkt):
        # Bruksklasse normaltransport, np. "Bk8 - 32 tonn", "BkT8 - 40 tonn", "Bk10 - 50 tonn"
        m = re.match(r'BkT?(\d+)\s*-\s*(\d+)\s*tonn', str(eg.get('Bruksklasse') or ''))
        tagi = []
        if m:
            osie, masa = int(m.group(1)), int(m.group(2))
            if osie < 10:
                tagi.append(('maxaxleload', float(osie)))
            if masa < 50:
                tagi.append(('maxweight', float(masa)))
        try:
            dl = float(str(eg.get('Maks vogntoglengde') or '').replace(',', '.'))
            if 5 < dl < 19.5:
                tagi.append(('maxlength', dl))
        except ValueError:
            pass
        if not tagi:
            return
        for ln in nvdb_linie(wkt):
            if len(ln) < 2:
                continue
            g = uprosc(ln, 6.0)
            for t, v in tagi:
                zapisz({'t': t, 'v': v, 'g': g, 'z': f'no904/{oid}'})
    nvdb(904, bk)


# ---------- Holandia: NDW, znaki drogowe (open data) ----------
NDW = 'https://data.ndw.nu/api/rest/static-road-data/traffic-signs/v4/current-state?rvvCode='
ZNAKI_NL = {'C17': 'maxlength', 'C18': 'maxwidth', 'C19': 'maxheight', 'C20': 'maxaxleload', 'C21': 'maxweight'}


def kraj_nl(zapisz):
    for kod, tag in ZNAKI_NL.items():
        j = json.loads(get(NDW + kod))
        n = 0
        for f in j.get('features', []):
            p = f.get('properties') or {}
            if p.get('status') != 'PLACED':
                continue
            m = re.match(r'^\s*(\d+(?:[.,]\d+)?)\s*(m|t)?\s*$', str(p.get('blackCode') or ''))
            if not m:
                continue
            v = float(m.group(1).replace(',', '.'))
            ok = {'maxheight': 1.5 < v < 4.7, 'maxwidth': 1.5 < v < 3.5, 'maxlength': 4 < v < 25,
                  'maxweight': 2 < v < 60, 'maxaxleload': 1 < v < 13}[tag]
            c = (f.get('geometry') or {}).get('coordinates')
            if not ok or not c:
                continue
            r = {'t': tag, 'v': v, 'p': [round(c[0], 6), round(c[1], 6)], 'z': f'ndw/{f.get("id")}'}
            if p.get('bearing') is not None:
                r['b'] = p['bearing']
            zapisz(r); n += 1
        print(f'  NDW {kod}: {n} znaków', flush=True)


# ---------- Luksemburg: Datex II (Administration des ponts et chaussées / CITA) ----------
def kraj_lu(zapisz):
    import xml.etree.ElementTree as ET
    x = ET.fromstring(get('https://cita.lu/info_trafic/datex/trafficregulation36'))
    tag = lambda e: e.tag.split('}')[-1]
    n = 0
    for tro in x.iter():
        if tag(tro) != 'trafficRegulationOrder':
            continue
        # wartości ograniczeń (wysokość, szerokość, długość, nacisk osi, masa)
        war = []
        for e in tro.iter():
            t = tag(e)
            if t in ('heightCharacteristic', 'widthCharacteristic', 'lengthCharacteristic', 'heaviestAxleWeightCharacteristic', 'grossWeightCharacteristic'):
                v = None
                for s in e.iter():
                    if tag(s) in ('vehicleHeight', 'vehicleWidth', 'vehicleLength', 'heaviestAxleWeight', 'grossVehicleWeight'):
                        try:
                            v = float(s.text)
                        except (TypeError, ValueError):
                            pass
                if v:
                    k = {'heightCharacteristic': 'maxheight', 'widthCharacteristic': 'maxwidth', 'lengthCharacteristic': 'maxlength',
                         'heaviestAxleWeightCharacteristic': 'maxaxleload', 'grossWeightCharacteristic': 'maxweight'}[t]
                    if k in ('maxweight', 'maxaxleload') and v > 100:
                        v = v / 1000.0  # kg -> t
                    war.append((k, v))
        if not war:
            continue
        # geometria: współrzędne z rozszerzenia GNSS / posList
        linie = []
        for e in tro.iter():
            if tag(e) in ('posList', 'gmlLineString') and e.text and e.text.strip():
                c = [float(a) for a in e.text.split()]
                if len(c) >= 4:
                    linie.append([[c[i + 1], c[i]] if 45 < c[i] < 52 else [c[i], c[i + 1]] for i in range(0, len(c) - 1, 2)])
            if tag(e) == 'coordinatesForDisplay':
                la = lo = None
                for s in e:
                    if tag(s) == 'latitude': la = float(s.text)
                    if tag(s) == 'longitude': lo = float(s.text)
                if la and lo:
                    linie.append([[lo, la]])
        for k, v in war:
            for ln in linie:
                if len(ln) >= 2:
                    zapisz({'t': k, 'v': v, 'g': uprosc(ln), 'z': 'lu/' + tro.get('id', '')}); n += 1
                elif ln:
                    zapisz({'t': k, 'v': v, 'p': ln[0], 'z': 'lu/' + tro.get('id', '')}); n += 1
    print(f'  LU: {n} ograniczeń', flush=True)


KRAJE = {'no': kraj_no, 'nl': kraj_nl, 'lu': kraj_lu}

if __name__ == '__main__':
    import os
    os.makedirs('zakazy', exist_ok=True)
    zle = []
    for kod in sys.argv[1:] or list(KRAJE):
        print('==', kod, flush=True)
        wiersze = []
        try:
            KRAJE[kod](wiersze.append)
        except Exception as e:
            print('  BŁĄD', kod, e, flush=True); zle.append(kod); continue
        if not wiersze:
            print('  brak danych — zostawiam poprzedni plik', flush=True); zle.append(kod); continue
        ile = {}
        for w in wiersze:
            ile[w['t']] = ile.get(w['t'], 0) + 1
        with gzip.open(f'zakazy/{kod}.jsonl.gz', 'wt', encoding='utf-8') as f:
            for w in wiersze:
                f.write(json.dumps(w, separators=(',', ':'), ensure_ascii=False) + '\n')
        print('  zapisane:', ile, flush=True)
    if zle:
        print('NIEUDANE:', ' '.join(zle))
