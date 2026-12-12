#!/bin/bash
B=https://mirrors.nic.funet.fi/index/geodata/vayla/digiroad/2025/Digiroad_K/
curl -sL $B | grep -oE 'href="[^"?/][^"]*"' | head -40
F=$(curl -sL $B | grep -oE 'href="[^"]*\.(zip|gpkg)"' | grep -iE 'koko|suomi|gpkg' | head -1 | sed 's/href="//;s/"//'); echo "plik: $F"
[ -n "$F" ] || exit 0
curl -sL -o d.zip "$B$F"; ls -la d.zip; unzip -l d.zip | head -40
unzip -o -q d.zip; G=$(find . -name '*.gpkg' | head -1); echo "gpkg: $G"
python3 - "$G" <<'P'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1]); t=[r[0] for r in c.execute("select table_name from gpkg_contents")]; print(t)
for x in t:
    if any(k in x.lower() for k in ('rajoit','max','paino','korkeus','pituus','leveys','akseli','kaistat','ajoneuv','vak')):
        cols=[r[1] for r in c.execute(f'pragma table_info("{x}")')]; n=c.execute(f'select count(*) from "{x}"').fetchone()[0]
        print('##',x,n,cols); 
        for r in c.execute(f'select * from "{x}" limit 3'): print([v if not isinstance(v,bytes) else '<geom %d>'%len(v) for v in r])
P
