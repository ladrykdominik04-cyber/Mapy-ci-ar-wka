#!/bin/bash
sudo mkdir -p /mnt/w && sudo chown $USER /mnt/w && cd /mnt/w
curl -sL -o fi.gpkg https://mirrors.nic.funet.fi/index/geodata/vayla/digiroad/2025/Digiroad_K/gpkg/KokoSuomi_Digiroad_K_GeoPackage.gpkg; ls -la fi.gpkg
python3 - <<'P'
import sqlite3
c=sqlite3.connect('fi.gpkg'); t=[r[0] for r in c.execute("select table_name from gpkg_contents")]; print(t)
for x in t:
    cols=[r[1] for r in c.execute(f'pragma table_info("{x}")')]
    if any(k in x.lower() for k in ('rajoit','max','paino','korkeus','pituus','leveys','akseli','ajoneuv','vak','suurin')):
        n=c.execute(f'select count(*) from "{x}"').fetchone()[0]
        print('##',x,n,cols)
        for r in c.execute(f'select * from "{x}" limit 4'): print([v if not isinstance(v,bytes) else '<geom %d>'%len(v) for v in r])
        try:
            for r in c.execute(f'select tyyppi,count(*) from "{x}" group by tyyppi limit 30'): print('  tyyppi',r)
        except Exception as e: pass
P
