#!/usr/bin/env python3
"""Usuwa z wydania mapy-v1 stare paczki krajów, na które nie wskazuje już mapy/kraje.json."""
import json, re, subprocess, sys
repo = sys.argv[1]
uzyte = set()
for k in json.load(open('mapy/kraje.json')):
    for t in ('mapa', 'trasy', 'poi'):
        if k.get(t):
            uzyte.add(k[t]['url'])
            for c in k[t].get('czesci', []):
                uzyte.add(c['url'])
nazwy = subprocess.run(['gh', 'release', 'view', 'mapy-v1', '-R', repo, '--json', 'assets', '-q', '.assets[].name'],
                       capture_output=True, text=True, check=True).stdout.split()
for n in nazwy:
    if re.match(r'^[a-z]{2}-(mapa|trasy|poi)[-.]', n) and n not in uzyte:
        print('usuwam', n)
        subprocess.run(['gh', 'release', 'delete-asset', 'mapy-v1', n, '-y', '-R', repo])
