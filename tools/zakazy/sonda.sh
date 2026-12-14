B=https://husaria-zamkniecia.husaria-navi.workers.dev
for st in "60.2090,25.1850" "60.1520,24.9120"; do for x in "hz=0&ferry=1" "hz=1&ferry=1" "hz=1&ferry=0" "hz=1&tun=E&ferry=1"; do
 curl -s "$B/trasa?p=$st:61.2690,22.9900&t=40&h=4&s=2.55&l=16.5&ax=10&n=5&v=80&$x&tolls=0&hw=0&g=1&d=test" -o r.json
 python3 -c "
import json;j=json.load(open('r.json'));p=j.get('pts',[])
print('$st $x', round(j.get('len',0)/1000), 'km', round(j.get('time',0)/60),'min', j.get('blad'), [p[int(len(p)*f)] for f in (0.3,0.6)] if p else '')
"; done; done
