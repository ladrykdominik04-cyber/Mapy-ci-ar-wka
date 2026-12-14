B=https://husaria-zamkniecia.husaria-navi.workers.dev
for dst in "61.2690,22.9900" "61.3400,22.9150"; do for prof in "t=40&h=4&s=2.55&l=16.5&ax=10&n=5&v=90" "t=40&h=4&s=2.55&l=16.5&ax=10&n=5&v=80&hz=1"; do
 curl -s "$B/trasa?p=60.1000,24.9700:$dst&$prof&tolls=0&ferry=1&hw=0&g=1&d=test" -o r.json
 python3 -c "
import json;j=json.load(open('r.json'));p=j.get('pts',[])
print('$dst $prof', round(j.get('len',0)/1000), 'km', round(j.get('time',0)/60),'min', len(p),'pkt', j.get('blad'))
for f in (0.15,0.3,0.45,0.6,0.75,0.9): q=p[int(len(p)*f)]; print('  ',f,q)
"; done; done
