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


def main(dst):
    teraz = int(time.time())
    wszystko, ok = [], 0
    for f in (zrodlo_de,):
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
