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


# ---------- Luksemburg: Datex II (Administration des ponts et chaussées / CITA), rozporządzenie UE 2022/670 ----------
def kraj_lu(zapisz):
    import xml.etree.ElementTree as ET
    x = ET.fromstring(get('https://cita.lu/info_trafic/datex/trafficregulation36'))
    tg = lambda e: e.tag.split('}')[-1]
    XSI = '{http://www.w3.org/2001/XMLSchema-instance}type'
    MAPA = {'vehicleHeight': 'maxheight', 'vehicleWidth': 'maxwidth', 'vehicleLength': 'maxlength',
            'heaviestAxleWeight': 'maxaxleload', 'grossVehicleWeight': 'maxweight'}
    n = 0
    for tro in x.iter():
        if tg(tro) != 'trafficRegulationOrder':
            continue
        # geometria w stopniach (EPSG 4937/4326, kolejność lon lat [h]); pomijamy lokalny układ 9895
        linie = []
        for e in tro.iter():
            if tg(e) == 'gmlLineString' and ('4937' in (e.get('srsName') or '') or '4326' in (e.get('srsName') or '')):
                dim = int(e.get('srsDimension') or 2)
                for pl in e:
                    if tg(pl) == 'posList' and pl.text:
                        c = [float(a) for a in pl.text.split()]
                        linie.append([[c[i], c[i + 1]] for i in range(0, len(c) - dim + 1, dim)])
        if not linie:
            continue
        war = {}
        for reg in tro.iter():
            if tg(reg) != 'trafficRegulation':
                continue
            typ = next((e for e in reg if tg(e) == 'typeOfRegulation'), None)
            if typ is None or 'AccessRestriction' not in (typ.get(XSI) or ''):
                continue
            if not any(tg(e) == 'accessRestrictionType' and e.text == 'noEntry' for e in typ.iter()):
                continue
            for ch in reg.iter():
                if not tg(ch).endswith('Characteristic'):
                    continue
                op = next((e.text for e in ch if tg(e) == 'comparisonOperator'), '')
                if op not in ('greaterThan', 'greaterThanOrEqualTo'):
                    continue
                for e in ch:
                    if tg(e) in MAPA:
                        try:
                            v = float(e.text)
                        except (TypeError, ValueError):
                            continue
                        k = MAPA[tg(e)]
                        if k in ('maxweight', 'maxaxleload') and v > 100:
                            v /= 1000.0
                        war[k] = min(war.get(k, v), v)
        for k, v in war.items():
            for ln in linie:
                if len(ln) >= 2:
                    zapisz({'t': k, 'v': v, 'g': uprosc(ln), 'z': 'lu/' + (tro.get('id') or '')}); n += 1
    print(f'  LU: {n} ograniczeń', flush=True)


# ---------- Finlandia: Digiroad (Väylävirasto/Fintraffic), CC BY 4.0; kopia na mirrors.nic.funet.fi ----------
DIGIROAD = 'https://mirrors.nic.funet.fi/index/geodata/vayla/digiroad/2025/Digiroad_K/gpkg/KokoSuomi_Digiroad_K_GeoPackage.gpkg'
TAB_FI = {'DR_SUURIN_SALLITTU_KORKEUS_K': 'maxheight', 'DR_SUURIN_SALLITTU_MASSA_K': 'maxweight',
          'DR_YHDISTELMAN_SUURIN_SALLITTU_MASSA_K': 'maxweight', 'DR_SUURIN_SALLITTU_AKSELIMASSA_K': 'maxaxleload',
          'DR_SUURIN_SALLITTU_LEVEYS_K': 'maxwidth', 'DR_SUURIN_SALLITTU_PITUUS_K': 'maxlength'}


def gpkg_geom(b):
    import struct
    from shapely import wkb
    flags = b[3]; env = (flags >> 1) & 7
    off = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}.get(env, 0)
    return wkb.loads(bytes(b[off:]))


def kraj_fi(zapisz):
    import os, sqlite3, subprocess
    from pyproj import Transformer
    plik = os.environ.get('DIGIROAD_GPKG', '/mnt/w/fi.gpkg')
    if not os.path.exists(plik):
        os.makedirs(os.path.dirname(plik), exist_ok=True)
        subprocess.run(['curl', '-sSfL', '--retry', '5', '--retry-delay', '30', '-o', plik, DIGIROAD], check=True)
    tr = Transformer.from_crs(3067, 4326, always_xy=True)
    c = sqlite3.connect(plik)
    def linie(g):
        gs = getattr(g, 'geoms', [g])
        for x in gs:
            pts = [list(tr.transform(p[0], p[1])) for p in x.coords]
            if len(pts) >= 2:
                yield uprosc(pts)
    for tab, t in TAB_FI.items():
        n = 0
        for oid, geom, arvo in c.execute(f'select ID, geom, ARVO from "{tab}"'):
            if arvo is None or geom is None:
                continue
            v = float(arvo)
            if t in ('maxheight', 'maxwidth', 'maxlength') and v > 30:
                v /= 100.0   # cm -> m
            if t in ('maxweight', 'maxaxleload') and v > 100:
                v /= 1000.0  # kg -> t
            for ln in linie(gpkg_geom(geom)):
                zapisz({'t': t, 'v': round(v, 2), 'g': ln, 'z': f'fi/{tab[3:-2].lower()}/{oid}'}); n += 1
        print(f'  Digiroad {tab}: {n}', flush=True)
    # zakaz przewozu materiałów niebezpiecznych (VAK), tylko stały (bez godzin)
    n = 0
    for oid, geom, czas in c.execute('select ID, geom, VOIM_AIKA from "DR_VAK_RAJOITUS_K"'):
        if geom is None or (czas and str(czas).strip()):
            continue
        for ln in linie(gpkg_geom(geom)):
            zapisz({'t': 'hazmat', 'v': 'no', 'g': ln, 'z': f'fi/vak/{oid}'}); n += 1
    print(f'  Digiroad VAK: {n}', flush=True)


# ---------- Francja: zbiory departamentów i miast (data.gouv.fr, Licence Ouverte) ----------
ODS = 'https://{}/api/explore/v2.1/catalog/datasets/{}/exports/geojson'
# (adres, pole z wartością, pole z rodzajem ograniczenia albo stały tag)
ZBIORY_FR = [
    (ODS.format('opendata.hauts-de-seine.fr', 'gabarits-et-limitation-de-poids-des-ponts'), 'limite', 'nature'),
    (ODS.format('data.mulhouse-alsace.fr', '68224_limitation-de-tonnage-sur-les-voies-et-places-de-mulhouse'), 'poids_limi', 'maxweight'),
    (ODS.format('data.maine-et-loire.fr', '224900019_limitation-de-tonnage-en-maine-et-loire'), 'limitation', 'maxweight'),
    (ODS.format('data.maine-et-loire.fr', '224900019_limitation-de-gabarit-en-maine-et-loire'), 'valeur_limitation', 'nature_contrainte'),
    (ODS.format('data.cannes.fr', 'limitation-de-gabarit'), 'signvert', 'jednostka'),
    ('https://departement-ain.opendata.arcgis.com/api/download/v1/items/4e500b6034534219bea91817abb4341e/geojson?layers=14', 'tonnage', 'maxweight'),
    (ODS.format('data.lamayenne.fr', '225300011_limitations-tonnage-routes-departementales'), 'tonnage', 'maxweight'),
]


def rodzaj(txt):
    t = str(txt).lower()
    for tag, sl in (('maxheight', ('haut',)), ('maxwidth', ('larg',)), ('maxlength', ('long',)), ('maxaxleload', ('essieu',)),
                    ('maxweight', ('poids', 'tonn', 'charge', 'masse'))):
        if any(x in t for x in sl):
            return tag
    return None


def liczba(x):
    m = re.search(r'(\d+(?:[.,]\d+)?)', str(x))
    return float(m.group(1).replace(',', '.')) if m else None


def geojson_fr(url, pole, rodz, zapisz, kod):
    j = json.loads(get(url))
    n = 0; pierwszy = True
    for f in j.get('features', []):
        p = f.get('properties') or {}; g = f.get('geometry') or {}
        if pierwszy:
            print('   pola:', {k: (str(v)[:30]) for k, v in list(p.items())[:25]}, flush=True); pierwszy = False
        if pole == 'auto':  # pierwsze pole z wysokością/prześwitem
            k_ = next((k for k in p if any(x in k.lower() for x in ('height', 'clearance', 'headroom', 'restrict')) and stopy(p[k]) is not None), None)
            surowa = p.get(k_) if k_ else None
        else:
            surowa = p.get(pole)
        w = stopy(surowa)
        if w is None:
            continue
        if rodz.startswith('max'):
            tag = rodz
        elif rodz == 'jednostka':   # np. "3.5T" albo "3,20 m"
            tag = 'maxweight' if re.search(r'\d\s*t', str(surowa).lower()) else ('maxheight' if re.search(r'\d\s*m', str(surowa).lower()) else None)
        else:
            tag = rodzaj(p.get(rodz))
        if not tag:
            continue
        if tag in ('maxheight', 'maxwidth', 'maxlength') and w > 30:
            w /= 100.0
        if tag in ('maxweight', 'maxaxleload') and w > 100:
            w /= 1000.0
        if not {'maxheight': 1.5 < w < 4.7, 'maxwidth': 1.5 < w < 3.5, 'maxlength': 4 < w < 25, 'maxweight': 2 < w < 60, 'maxaxleload': 1 < w < 13}[tag]:
            continue
        typ = g.get('type'); c = g.get('coordinates')
        linie = c if typ == 'MultiLineString' else ([c] if typ == 'LineString' else [])
        pts = [c] if typ == 'Point' else (c if typ == 'MultiPoint' else [])
        for ln in linie:
            if len(ln) >= 2:
                zapisz({'t': tag, 'v': round(w, 2), 'g': uprosc([[a[0], a[1]] for a in ln]), 'z': kod}); n += 1
        for q in pts:
            zapisz({'t': tag, 'v': round(w, 2), 'p': [round(q[0], 6), round(q[1], 6)], 'z': kod}); n += 1
    return n


def stopy(x):
    """Liczba z tekstu; 14'6\" albo 14ft 6in -> metry."""
    t = str(x or '')
    m = re.search(r"(\d+)\s*(?:'|ft|feet)\s*(\d+)?", t)
    if m and not re.search(r'\d\s*m\b', t):
        return round((int(m.group(1)) * 12 + int(m.group(2) or 0)) * 0.0254, 2)
    return liczba(t)


HUB = 'https://hub.arcgis.com/api/v3/datasets/{}/downloads/data?format=geojson&spatialRefId=4326'
ZBIORY_GB = [(HUB.format('b33b145fd16c40c9a97bb2c49307ff14_0'), 'auto', 'maxheight'),   # Highland
             (HUB.format('b4daceceb3504cfa8858b289ff29aea0_6'), 'auto', 'maxheight')]   # Perth and Kinross


def kraj_fr(zapisz):
    for u, pole, rodz in ZBIORY_FR:
        try:
            n = geojson_fr(u, pole, rodz, zapisz, 'fr/' + u.split('/')[2])
            print(f'  FR {u.split("/")[2]} {u.split("/")[-3][:50]}: {n}', flush=True)
        except Exception as e:
            print('  FR błąd', u[:90], e, flush=True)


# ---------- Wielka Brytania: Londyn (Transport for London) — niskie przejazdy ----------
def kraj_gb(zapisz):
    import io, openpyxl
    w = openpyxl.load_workbook(io.BytesIO(get('https://s3-eu-west-1.amazonaws.com/roads.data.tfl.gov.uk/BridgesRestrictions/height-restrictions-in-london.xlsx')), read_only=True)
    n = 0; kat = {}
    for i, r in enumerate(w.worksheets[0].iter_rows(values_only=True)):
        if i == 0 or not r or r[5] is None or r[6] is None:
            continue
        txt = str(r[0]); kat[txt] = kat.get(txt, 0) + 1
        v = liczba(txt)  # dolna granica przedziału (bezpieczniej)
        if v and 1.5 < v < 4.7:
            zapisz({'t': 'maxheight', 'v': v, 'p': [round(float(r[6]), 6), round(float(r[5]), 6)], 'z': 'gb/tfl'}); n += 1
    for u, pole, rodz in ZBIORY_GB:
        try:
            k = geojson_fr(u, pole, rodz, zapisz, 'gb/' + u.split('/')[6][:12])
            print(f'  GB {u.split("/")[6][:12]}: {k}', flush=True)
        except Exception as e:
            print('  GB błąd', u[:80], e, flush=True)
    print('  TfL kategorie:', kat, flush=True)
    print(f'  GB Londyn: {n}', flush=True)


# ---------- Belgia (Flandria): TN-ITS Agentschap Wegen en Verkeer, CC BY — paczki zmian składane w stan bieżący ----------
def kraj_be(zapisz):
    import xml.etree.ElementTree as ET, collections
    from concurrent.futures import ThreadPoolExecutor
    lista = get('https://opendata.apps.mow.vlaanderen.be/tn-its/rest/dataset').decode('utf-8', 'replace')
    adresy = re.findall(r'href="(https://[^"]+/rest/dataset/[0-9a-f-]{36})"', lista)
    print(f'  BE paczek: {len(adresy)}', flush=True)
    tg = lambda e: e.tag.split('}')[-1]
    XL = '{http://www.w3.org/1999/xlink}href'
    typy = collections.Counter()

    def pobierz_paczke(u):
        try:
            return tnits_cechy(get(u, tries=4))
        except Exception as e:
            return None
    return kraj_be_dalej(zapisz, adresy, pobierz_paczke)


def tnits_cechy(dane):
    import xml.etree.ElementTree as ET
    tg = lambda e: e.tag.split('}')[-1]
    XL = '{http://www.w3.org/1999/xlink}href'
    if True:
        x = ET.fromstring(dane)
        czas = next((e.text for e in x.iter() if tg(e) == 'datasetCreationTime'), '')
        cechy = []
        for rf in x.iter():
            if tg(rf) != 'RoadFeature':
                continue
            fid = next((e.text for e in rf.iter() if tg(e) == 'id' and e.text and len(list(e)) == 0), None)
            upd = next((e.text for e in rf.iter() if tg(e) == 'type' and e.text in ('Add', 'Modify', 'Remove')), 'Add')
            war = {}
            for gp in rf.iter():
                if tg(gp) != 'GenericRoadFeatureProperty':
                    continue
                t = next((e.get(XL, '') for e in gp if tg(e) == 'type'), '').split('#')[-1]
                v = next((e.text for e in gp if tg(e) == 'value'), None)
                jedn = next((e.get(XL, '') for e in gp if tg(e) == 'valueReference'), '').split('#')[-1]
                war[t] = (v, jedn)
            geo = None
            for e in rf.iter():
                if tg(e) in ('coordinates', 'pos', 'posList') and e.text and e.text.strip():
                    txt = e.text.strip()
                    if ',' in txt:
                        pts = [[float(a) for a in q.split(',')[:2]] for q in txt.split()]
                    else:
                        c = [float(a) for a in txt.split()]; pts = [[c[i], c[i + 1]] for i in range(0, len(c) - 1, 2)]
                    if tg(e) in ('pos', 'posList'):  # GML 4326: kolejność lat lon
                        pts = [[b, a] for a, b in pts]
                    geo = pts; break
            cechy.append((fid, upd, war, geo))
        return czas, cechy


def kraj_be_dalej(zapisz, adresy, pobierz_paczke):
    import collections
    from concurrent.futures import ThreadPoolExecutor
    typy = collections.Counter()

    # stan zapamiętany między przebiegami: paczki są w kolejności czasu, przetwarzamy tylko nowe (limit czasu na przebieg)
    import os
    plik = 'zakazy/be_stan.json.gz'
    stan, zrobione = {}, 0
    if os.path.exists(plik):
        with gzip.open(plik, 'rt', encoding='utf-8') as f:
            d = json.load(f); stan = {k: tuple(v) for k, v in d['stan'].items()}; zrobione = d['zrobione']
    if zrobione > len(adresy):
        stan, zrobione = {}, 0
    start = time.time()
    with ThreadPoolExecutor(12) as ex:
        while zrobione < len(adresy) and time.time() - start < 70 * 60:
            porcja = adresy[zrobione:zrobione + 300]
            wyniki = list(ex.map(pobierz_paczke, porcja))
            if any(w is None for w in wyniki):
                bad = next(i for i, w in enumerate(wyniki) if w is None)
                wyniki = wyniki[:bad]
            for czas, cechy in wyniki:
                for fid, upd, war, geo in cechy:
                    if not fid:
                        continue
                    # trzymamy tylko cechy z ograniczeniami dla ciężarówek (stan musi być mały)
                    if upd == 'Remove' or not any(k.lower().startswith('maximum') and 'speed' not in k.lower() for k in war):
                        stan.pop(fid, None)
                    else:
                        stan[fid] = (war, geo)
            zrobione += len(wyniki)
            print(f'  BE przetworzone {zrobione}/{len(adresy)}', flush=True)
            if len(wyniki) < len(porcja):
                break
    with gzip.open(plik, 'wt', encoding='utf-8') as f:
        json.dump({'zrobione': zrobione, 'stan': stan}, f, separators=(',', ':'))
    n = tnits_zapisz(stan, zapisz, 'be', typy)
    print('  BE typy właściwości:', typy.most_common(40), flush=True)
    print(f'  BE: aktywnych cech {len(stan)}, ograniczeń {n}', flush=True)


def tnits_zapisz(stan, zapisz, kod, typy):
    MAPA = (('height', 'maxheight'), ('width', 'maxwidth'), ('length', 'maxlength'), ('axle', 'maxaxleload'), ('weight', 'maxweight'), ('mass', 'maxweight'))
    n = 0
    for fid, (war, geo) in stan.items():
        for k in war:
            typy[k] += 1
        if not geo:
            continue
        for k, (v, jedn) in war.items():
            kl = k.lower()
            if 'speed' in kl or 'bearing' in kl:
                continue
            tag = next((t for s_, t in MAPA if s_ in kl), None)
            w = liczba(v) if (tag and v) else None
            if not w:
                continue
            if jedn.lower() in ('kg', 'kilogram') or (tag in ('maxweight', 'maxaxleload') and w > 100):
                w /= 1000.0
            if jedn.lower() in ('cm',) or (tag in ('maxheight', 'maxwidth', 'maxlength') and w > 30):
                w /= 100.0
            r = {'t': tag, 'v': round(w, 2), 'z': kod + '/' + fid[:40]}
            if len(geo) >= 2:
                r['g'] = uprosc(geo)
            else:
                r['p'] = [round(geo[0][0], 6), round(geo[0][1], 6)]
                b_ = war.get('roadSignBearing', (None, ''))[0]
                if b_:
                    try: r['b'] = float(b_)
                    except ValueError: pass
            zapisz(r); n += 1
    return n


# ---------- Hiszpania: NAP DGT — znaki pionowe zarządców dróg w TN-ITS ----------
def kraj_es(zapisz):
    import collections
    H = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) SkrzydlataNavi'}
    adresy = set()
    for q in ('TN-ITS', 'senalizacion vertical', 'tnits'):
        html = get('https://nap.dgt.es/en/dataset?q=' + urllib.parse.quote(q), H).decode('utf-8', 'replace')
        for d in set(re.findall(r'/en/dataset/[a-z0-9_-]+', html)):
            try:
                strona = get('https://nap.dgt.es' + d, H).decode('utf-8', 'replace')
            except Exception:
                continue
            for u in re.findall(r'https://nap\.dgt\.es/tnits/[^"<\s]+\.xml', strona):
                if 'elocidad' not in u:
                    adresy.add(u)
    print('  ES pliki:', sorted(adresy), flush=True)
    typy = collections.Counter(); n = 0
    for u in sorted(adresy):
        try:
            _, cechy = tnits_cechy(get(u, H))
        except Exception as e:
            print('  ES błąd', u, e, flush=True); continue
        stan = {fid or str(i): (war, geo) for i, (fid, upd, war, geo) in enumerate(cechy) if upd != 'Remove'}
        n += tnits_zapisz(stan, zapisz, 'es', typy)
    print('  ES typy:', typy.most_common(30), flush=True)
    print(f'  ES ograniczeń: {n}', flush=True)


KRAJE = {'no': kraj_no, 'nl': kraj_nl, 'lu': kraj_lu, 'fi': kraj_fi, 'fr': kraj_fr, 'gb': kraj_gb, 'be': kraj_be, 'es': kraj_es}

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
