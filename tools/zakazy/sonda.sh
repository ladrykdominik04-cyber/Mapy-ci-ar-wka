UA='Mozilla/5.0 (X11; Linux x86_64) SkrzydlataNavi'
for f in dptgipuzkoa dptvalencia; do curl -sL -A "$UA" https://nap.dgt.es/tnits/titularesvia/${f}_tnits.xml -o $f.xml; ls -la $f.xml; done
python3 - <<'P'
import re,collections
for f in ('dptgipuzkoa','dptvalencia'):
    s=open(f+'.xml',encoding='utf-8',errors='replace').read()
    print(f, len(s), s.count('RoadFeature>'))
    print(collections.Counter(re.findall(r'RoadSignType[^>]*>\s*<[^>]*>([^<]*)<',s)).most_common(15))
    print(collections.Counter(re.findall(r'xlink:href="[^"#]*#?([^"]*)"',s)).most_common(25))
    i=s.find('R-20'); print(s[max(0,i-2500):i+1500] if i>0 else s[:3000])
    print(re.findall(r'<[^>]*(?:next|Next|page)[^>]*>',s)[:5])
P
