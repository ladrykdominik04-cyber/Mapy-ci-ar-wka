#!/usr/bin/env python3
"""Usuwa z wydania mapy-v1 stare paczki krajów.

Bezpieczne przy równoległych budowach: plik jest kasowany tylko wtedy, gdy
mapy/kraje.json wskazuje dla tego kraju i typu na NOWSZĄ datę niż data pliku
(albo plik nie ma daty w nazwie). Pliki nowsze niż wpis na liście należą do
budowy, która jeszcze się nie zapisała, więc zostają.
"""
import json, re, subprocess, sys
repo = sys.argv[1]

WZOR = re.compile(r'^([a-z]{2})-(mapa|trasy|poi)(?:-(\d{4}-\d{2}-\d{2}))?\.(?:mobk|tar)\.xz(?:\.\d{2})?$')

uzyte, wersja = set(), {}
for k in json.load(open('mapy/kraje.json')):
    for t in ('mapa', 'trasy', 'poi'):
        if k.get(t):
            uzyte.add(k[t]['url'])
            for c in k[t].get('czesci', []):
                uzyte.add(c['url'])
            m = WZOR.match(k[t]['url'])
            if m and m.group(3):
                wersja[(m.group(1), t)] = m.group(3)

nazwy = subprocess.run(['gh', 'release', 'view', 'mapy-v1', '-R', repo, '--json', 'assets', '-q', '.assets[].name'],
                       capture_output=True, text=True, check=True).stdout.split()
for n in nazwy:
    m = WZOR.match(n)
    if not m or n in uzyte:
        continue
    kod, typ, data = m.groups()
    aktualna = wersja.get((kod, typ))
    if aktualna is None:
        print('zostawiam (brak kraju na liście)', n)
        continue
    if data is not None and data >= aktualna:
        print('zostawiam (nowszy niż lista, budowa w toku?)', n)
        continue
    print('usuwam', n)
    subprocess.run(['gh', 'release', 'delete-asset', 'mapy-v1', n, '-y', '-R', repo])
