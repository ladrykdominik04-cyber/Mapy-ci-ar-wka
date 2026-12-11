#!/usr/bin/env python3
"""Tymczasowa sonda: pobiera próbki źródeł zamknięć i wypisuje ich strukturę."""
import gzip, json, re, sys, urllib.request
UA = {'User-Agent': 'HusariaNavi/1.0', 'Accept-Encoding': 'gzip'}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
        b = r.read(); 
        if b[:2] == b'\x1f\x8b': b = gzip.decompress(b)
        return r.status, r.headers.get('Content-Type'), b
Z = {
 'fi_roadworks': 'https://tie.digitraffic.fi/api/traffic-message/v2/roadworks',
 'fi_announce': 'https://tie.digitraffic.fi/api/traffic-message/v2/traffic-announcements',
 'fi_weight': 'https://tie.digitraffic.fi/api/traffic-message/v2/weight-restrictions',
 'es_dgt': 'https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v36.xml',
 'fr_dir': 'https://www.data.gouv.fr/api/1/datasets/r/d16c8cb6-0123-44e7-b8b1-f99fc6a59497',
 'lt_old': 'http://restrictions.eismoinfo.lt/',
 'lt_new': 'https://restrictions.eismoinfo.lt/',
}
for k, u in Z.items():
    print('=' * 20, k, u)
    try:
        s, ct, b = get(u)
        t = b.decode('utf-8', 'replace')
        print('status', s, ct, 'bajtów', len(b))
        if t.lstrip().startswith(('{', '[')):
            j = json.loads(t)
            if isinstance(j, dict):
                print('klucze', list(j)[:15])
                f = j.get('features') or j.get('data') or j.get('items')
                if isinstance(f, list):
                    print('elementów', len(f))
                    for x in f[:2]: print(json.dumps(x, ensure_ascii=False)[:2500])
            else:
                print('lista', len(j)); [print(json.dumps(x, ensure_ascii=False)[:2500]) for x in j[:2]]
        else:
            tags = re.findall(r'<(?:\w+:)?(\w+)[\s>]', t)
            from collections import Counter
            print('tagi', Counter(tags).most_common(60))
            i = t.find('roadClosed'); i = i if i >= 0 else t.find('situationRecord')
            print('FRAGMENT', t[max(0, i-2500):i+2500])
    except Exception as e:
        print('BŁĄD', e)
