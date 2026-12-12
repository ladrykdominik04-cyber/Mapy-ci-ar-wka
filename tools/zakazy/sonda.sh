#!/bin/bash
curl -s https://cita.lu/info_trafic/datex/trafficregulation36 > lu.xml; ls -la lu.xml
python3 - <<'P'
import xml.etree.ElementTree as ET, collections
x=ET.parse('lu.xml').getroot(); c=collections.Counter(e.tag.split('}')[-1] for e in x.iter()); print(c.most_common(120))
tro=[e for e in x.iter() if e.tag.endswith('trafficRegulationOrder')]
print(len(tro))
for t in tro:
    s=ET.tostring(t,encoding='unicode')
    if 'Weight' in s or 'eight' in s.replace('lengthAffected',''):
        import re; s=re.sub(r'\s+',' ',s); print(s[:6000]); break
P
