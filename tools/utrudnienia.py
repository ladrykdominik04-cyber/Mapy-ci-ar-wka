#!/usr/bin/env python3
"""Pobiera aktualne zamknięcia dróg z darmowych źródeł państwowych i zapisuje
utrudnienia/zamkniecia.json dla aplikacji.

Format wyjścia:
{"v": "2026-12-11T02:00:00Z",
 "z": [{"k": "de", "t": "pelne"|"zjazd"|"tir" (zamknięte dla ciężarówek), "n": "A7 Kassel -> Hannover", "w": [[od, do], ...] (unix, null = nieznane; [] = trwa),
        "p": [[lon, lat, kurs], ...]}]}
p: 1-3 punkty na zamkniętym odcinku z kierunkiem jazdy (stopnie), żeby zamknąć tylko jedną jezdnię.

Źródła:
- de: Die Autobahn GmbH (verkehr.autobahn.de), bez klucza, tylko autostrady.
Każde źródło jest w osobnej funkcji; błąd jednego nie psuje reszty.
"""
import json, math, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UA = {'User-Agent': 'HusariaNavi/1.0 (github.com/ladrykdominik04-cyber/Mapy-ci-ar-wka)'}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def kurs(a, b):
    """Kierunek z punktu a do b w stopniach (0 = północ)."""
    la1, la2 = math.radians(a[1]), math.radians(b[1])
    dl = math.radians(b[0] - a[0])
    y = math.sin(dl) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dl)
    return round((math.degrees(math.atan2(y, x)) + 360) % 360)


def punkty(coords, ile=3):
    """Do 3 punktów rozłożonych na linii (25%, 50%, 75%) z kursem."""
    c = [(float(x[0]), float(x[1])) for x in coords if len(x) >= 2]
    if len(c) < 2:
        return []
    out = []
    n = len(c)
    for f in ([0.5] if n < 4 else [0.25, 0.5, 0.75][:ile]):
        i = min(n - 2, max(0, int(f * (n - 1))))
        a, b = c[i], c[i + 1]
        out.append([round((a[0] + b[0]) / 2, 6), round((a[1] + b[1]) / 2, 6), kurs(a, b)])
    return out


BERLIN = ZoneInfo('Europe/Berlin')


def _ts(d, hm):
    dd, mm, yy = d.split('.')
    y = int(yy) + (2000 if len(yy) == 2 else 0)
    h, mi = hm.split(':')
    if int(h) == 24:
        return int(datetime(y, int(mm), int(dd), 23, 59, tzinfo=BERLIN).timestamp()) + 60
    return int(datetime(y, int(mm), int(dd), int(h), int(mi), tzinfo=BERLIN).timestamp())


def okna_de(desc):
    """Okna czasowe zamknięcia z opisu Autobahn GmbH -> [[od, do], ...] (unix).
    Wzory: '13.12.26 von 05:00 bis 10:00 Uhr', '15.12.26 19:00 bis zum 16.12.26 05:00 Uhr',
    'Beginn: 10.12.26 um 20:00' + 'Ende: 11.12.26 um 05:00'."""
    D = r'(\d{2}\.\d{2}\.\d{2,4})'; H = r'(\d{1,2}:\d{2})'
    out, beg, end = [], None, None
    for linia in desc or []:
        s = str(linia)
        for m in re.finditer(D + r'\s+(?:von\s+)?' + H + r'\s+bis\s+(?:zum\s+)?' + D + r'\s+(?:um\s+)?' + H, s):
            out.append([_ts(m.group(1), m.group(2)), _ts(m.group(3), m.group(4))])
        for m in re.finditer(D + r'\s+von\s+' + H + r'\s+bis\s+' + H + r'(?!\S*\.\d)', s):
            a, b = _ts(m.group(1), m.group(2)), _ts(m.group(1), m.group(3))
            if b <= a:
                b += 86400
            if not any(o[0] == a for o in out):
                out.append([a, b])
        m = re.search(r'Beginn:\s*' + D + r'\s*um\s*' + H, s)
        if m: beg = _ts(m.group(1), m.group(2))
        m = re.search(r'Ende:\s*' + D + r'\s*um\s*' + H, s)
        if m: end = _ts(m.group(1), m.group(2))
    if not out and (beg or end):
        out.append([beg, end])
    return out


def zrodlo_de():
    baza = 'https://verkehr.autobahn.de/o/autobahn'
    drogi = get(baza + '/').get('roads', [])
    out, typy = [], {}
    for d in drogi:
        d = d.strip()
        if not d:
            continue
        try:
            j = get(f'{baza}/{urllib.request.quote(d)}/services/closure')
        except Exception as e:
            print('de', d, 'błąd', e)
            continue
        for it in j.get('closure', []):
            dt = it.get('display_type', '')
            typy[dt] = typy.get(dt, 0) + 1
            if dt not in ('CLOSURE', 'CLOSURE_ENTRY_EXIT') and not dt.startswith('CLOSURE_LOAD'):
                continue
            geo = (it.get('geometry') or {}).get('coordinates') or []
            if geo and isinstance(geo[0][0], list):  # MultiLineString
                geo = max(geo, key=len)
            p = punkty(geo)
            if not p:
                pt = it.get('point') or ''
                try:
                    lon, lat = [float(x) for x in pt.split(',')[:2]]
                    p = [[lon, lat, None]]
                except Exception:
                    continue
            if dt == 'CLOSURE_ENTRY_EXIT':
                p = p[:1]
            desc = it.get('description') or []
            w = okna_de(desc)
            if not w and it.get('future') in (True, 'true'):
                continue  # przyszłe bez znanych godzin: pomijamy, żeby nie blokować na zapas
            if not w and it.get('startTimestamp'):
                try:
                    w = [[int(datetime.fromisoformat(it['startTimestamp'].replace('Z', '+00:00')).timestamp()), None]]
                except Exception:
                    pass
            nazwa = ' '.join(x for x in [it.get('title', ''), it.get('subtitle', '')] if x).strip()
            out.append({'k': 'de', 't': 'pelne' if dt == 'CLOSURE' else ('tir' if dt.startswith('CLOSURE_LOAD') else 'zjazd'), 'n': nazwa[:120],
                        'w': w, 'p': p})
        time.sleep(0.2)
    print('de: dróg', len(drogi), 'typy', typy, 'zapisane', len(out))
    return out



# ---------- wspólne ----------
def punkty_bez(coords):
    """Jak punkty(), ale bez kursu (zamknięte w obie strony)."""
    return [[x, y, None] for x, y, _ in punkty(coords)]


def iso(s):
    if not s:
        return None
    try:
        return int(datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp())
    except Exception:
        return None


def get_txt(url):
    req = urllib.request.Request(url, headers=dict(UA, **{'Accept-Encoding': 'gzip'}))
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
    if b[:2] == b'\x1f\x8b':
        import gzip
        b = gzip.decompress(b)
    return b.decode('utf-8', 'replace')


# ---------- Litwa: restrictions.eismoinfo.lt (Via Lietuva) ----------
def zrodlo_lt():
    j = json.loads(get_txt('https://restrictions.eismoinfo.lt/'))
    out, typy, kier = [], {}, {}
    for it in j:
        loc = it.get('location') or {}
        nums = [float(x) for x in str(loc.get('polyline') or '').split()]
        coords = [[nums[i + 1], nums[i]] for i in range(0, len(nums) - 1, 2)]  # "lat lon lat lon"
        if len(coords) < 2:
            continue
        d = loc.get('direction') or ''
        kier[d] = kier.get(d, 0) + 1
        pel, g = False, {}
        for r in it.get('restrictions') or []:
            rt, v, tt = r.get('restrictionType'), r.get('value'), (r.get('transportType') or 'All')
            typy[rt] = typy.get(rt, 0) + 1
            if tt not in ('All', 'HGV', 'Heavy', 'Truck', 'Trucks', 'heavyGoodsVehicle'):
                continue
            if rt == 'roadClosed':
                pel = True
            elif v:
                key = {'weightLimit': 'm', 'heightLimit': 'h', 'widthLimit': 's', 'axleLoadLimit': 'n', 'axleWeightLimit': 'n', 'lengthLimit': 'l'}.get(rt)
                if key:
                    g[key] = float(v)
        if not pel and not g:
            continue
        if d in ('POSITIVE', 'FORWARD', 'ONE_DIRECTION'):  # jeden kierunek: zgodnie z kolejnością punktów
            p = punkty(coords)
        elif d in ('NEGATIVE', 'BACKWARD'):
            p = punkty(coords[::-1])
        else:
            p = punkty_bez(coords)
        z = {'k': 'lt', 't': 'pelne' if pel else 'lim', 'n': ((it.get('shortDescription') or '') + ' ' + (loc.get('street') or '')).strip()[:120],
             'w': [[iso(it.get('startTime')), iso(it.get('endTime'))]], 'p': p}
        if g:
            z['g'] = g
        out.append(z)
    print('lt: wpisów', len(j), 'ograniczenia', typy, 'kierunki', kier, 'zapisane', len(out))
    return out


# ---------- Hiszpania: DGT DATEX II v3.6 (bez Kraju Basków i Katalonii) ----------
def zrodlo_es():
    import xml.etree.ElementTree as ET
    root = ET.fromstring(get_txt('https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v36.xml').encode('utf-8'))
    L = lambda e: e.tag.rsplit('}', 1)[-1]
    def find(e, name):
        return [x for x in e.iter() if L(x) == name]
    def txt(e, name):
        f = find(e, name)
        return (f[0].text or '').strip() if f else ''
    out, typy = [], {}
    for sr in find(root, 'situationRecord'):
        mt = txt(sr, 'roadOrCarriagewayOrLaneManagementType')
        typy[mt] = typy.get(mt, 0) + 1
        if mt not in ('roadClosed', 'carriagewayClosures'):
            continue
        vt = [x.text for x in find(sr, 'vehicleType')]
        if vt and not any(v in ('anyVehicle', 'lorry', 'heavyGoodsVehicle', 'articulatedVehicle', 'goodsVehicle') for v in vt):
            continue
        if txt(sr, 'validityStatus') == 'suspended':
            continue
        def pt(name):
            for e in find(sr, name):
                la, lo = txt(e, 'latitude'), txt(e, 'longitude')
                if la and lo:
                    return [float(lo), float(la)]
        a, b = pt('from'), pt('to')
        if not a or not b:
            continue
        kier = txt(sr, 'tpegDirectionRoad') or txt(sr, 'tpegDirection')
        coords = [a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], b]
        obie = kier in ('both', 'allDirections', 'bothWays', '')
        if mt == 'carriagewayClosures' and obie:
            continue  # zamknięta jedna jezdnia, ale nie wiadomo która: nie blokujemy obu
        p = punkty_bez(coords) if obie else punkty(coords)
        nazwa = (txt(sr, 'roadName') + ' ' + (txt(sr, 'municipality') or '')).strip()
        out.append({'k': 'es', 't': 'pelne', 'n': nazwa[:120], 'w': [[iso(txt(sr, 'overallStartTime')), iso(txt(sr, 'overallEndTime'))]], 'p': p})
    print('es: typy', typy, 'zapisane', len(out))
    return out


# ---------- Finlandia: Digitraffic (Fintraffic), Simple JSON ----------
HEL = ZoneInfo('Europe/Helsinki')
DNI_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def okna_fi(faza, teraz):
    td = faza.get('timeAndDuration') or {}
    a, b = iso(td.get('startTime')), iso(td.get('endTime'))
    wh = faza.get('workingHours') or []
    if not wh:
        return [[a, b]]
    out = []
    for dzien in range(-1, 3):
        d = datetime.fromtimestamp(teraz, HEL).date().toordinal() + dzien
        dd = datetime.fromordinal(d)
        for w in wh:
            if w.get('weekday') != DNI_EN[dd.weekday()]:
                continue
            try:
                h1, m1 = [int(x) for x in w['startTime'].split(':')[:2]]
                h2, m2 = [int(x) for x in w['endTime'].split(':')[:2]]
            except Exception:
                continue
            s = int(datetime(dd.year, dd.month, dd.day, h1, m1, tzinfo=HEL).timestamp())
            e = int(datetime(dd.year, dd.month, dd.day, h2 % 24, m2, tzinfo=HEL).timestamp())
            if e <= s:
                e += 86400
            if (a is None or e >= a) and (b is None or s <= b):
                out.append([max(s, a or s), min(e, b or e)])
    return out


def zrodlo_fi():
    teraz = int(time.time())
    out, typy, cechy = [], {}, {}
    for sciezka in ('roadworks', 'traffic-announcements', 'weight-restrictions'):
        j = json.loads(get_txt('https://tie.digitraffic.fi/api/traffic-message/v2/' + sciezka))
        for f in j.get('features', []):
            g = f.get('geometry') or {}
            if g.get('type') == 'MultiLineString' and g.get('coordinates'):
                coords = max(g['coordinates'], key=len)
            elif g.get('type') == 'LineString':
                coords = g.get('coordinates') or []
            else:
                coords = []
            if len(coords) < 2:
                continue
            for an in (f.get('properties') or {}).get('announcements', []):
                okna, pel, lim = [], False, {}
                for c in an.get('features') or []:
                    nm = (c.get('name') or '')
                    cechy[nm[:40]] = cechy.get(nm[:40], 0) + 1
                    if re.match(r'(?i)^tie (on )?suljettu', nm):
                        pel = True
                    m = re.search(r'(?i)(?:painorajoitus|ajoneuvon suurin sallittu massa|massa)\D{0,20}(\d+(?:[.,]\d+)?)\s*t', nm)
                    if m and 'weight' in sciezka:
                        lim['m'] = float(m.group(1).replace(',', '.'))
                    q = c.get('quantity')
                    if 'weight' in sciezka and q and (c.get('unit') or '').lower() in ('t', 'tonni', 'tonnia'):
                        lim['m'] = float(q)
                okna_ogolne = []
                if pel or lim:
                    td = an.get('timeAndDuration') or {}
                    okna_ogolne = [[iso(td.get('startTime')), iso(td.get('endTime'))]]
                for faza in an.get('roadWorkPhases') or []:
                    for r in faza.get('restrictions') or []:
                        rt = r.get('type') or ''
                        typy[rt] = typy.get(rt, 0) + 1
                        if rt.lower() in ('road closed', 'road_closed', 'closed', 'road closure'):
                            pel = True
                            okna += okna_fi(faza, teraz)
                if not pel and not lim:
                    continue
                if not okna and not any((f2.get('restrictions') or []) for f2 in an.get('roadWorkPhases') or []):
                    okna = okna_ogolne  # brak godzin pracy w fazach: obowiązuje cały okres
                if not okna:
                    continue  # zamknięcie tylko w godzinach pracy, a w najbliższych dniach ich nie ma
                kier = ((an.get('locationDetails') or {}).get('roadAddressLocation') or {}).get('direction')
                z = {'k': 'fi', 't': 'pelne' if pel else 'lim', 'n': (an.get('title') or '')[:120], 'w': okna,
                     'p': punkty_bez(coords) if kier in (None, 'both', 'unknown') else punkty(coords if kier == 'pos' else coords[::-1])}
                if lim and not pel:
                    z['g'] = lim
                out.append(z)
    print('fi: typy ograniczeń', typy, 'najczęstsze cechy', sorted(cechy.items(), key=lambda x: -x[1])[:25], 'zapisane', len(out))
    return out

def main(dst):
    teraz = int(time.time())
    wszystko, ok = [], 0
    for f in (zrodlo_de, zrodlo_lt, zrodlo_es, zrodlo_fi):
        try:
            wszystko += f()
            ok += 1
        except Exception as e:
            print(f.__name__, 'nie wyszło:', e)
    # okna: bez zakończonych i bez zaczynających się później niż za 48 h; [] = trwa bez znanego końca
    wynik, byly = [], set()
    for z in wszystko:
        klucz = (z['n'], tuple(z['p'][0][:2]))
        if klucz in byly:
            continue
        byly.add(klucz)
        if z['w']:
            z['w'] = [o for o in z['w'] if not (o[1] and o[1] < teraz) and not (o[0] and o[0] > teraz + 48 * 3600)]
            if not z['w']:
                continue
        wynik.append(z)
    wszystko = wynik
    if not ok:
        print('Żadne źródło nie odpowiedziało: nie nadpisuję pliku (żeby nie skasować ostatnich dobrych).')
        return 1
    os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
    json.dump({'v': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'z': wszystko},
              open(dst, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('zapisano', len(wszystko), 'zamknięć do', dst)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'utrudnienia/zamkniecia.json'))
