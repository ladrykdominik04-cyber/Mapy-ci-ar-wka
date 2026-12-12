#!/bin/bash
an(){ python3 - "$1" <<'P'
import sys,collections,xml.etree.ElementTree as ET,re
d=open(sys.argv[1],'rb').read(); print('bytes',len(d))
try: x=ET.fromstring(d)
except Exception as e: print('nie XML',e, d[:500]); sys.exit()
c=collections.Counter(e.tag.split('}')[-1] for e in x.iter()); print(c.most_common(60))
vals=collections.Counter()
for e in x.iter():
    t=e.tag.split('}')[-1]
    if t in ('type','roadFeatureType','propertyType','featureType','name') and e.text: vals[e.text.strip()[:60]]+=1
    for k,v in e.attrib.items():
        if 'href' in k and 'codelist' in v.lower(): vals[v.split('/')[-1][:60]]+=1
print(vals.most_common(60))
s=re.sub(r'\s+',' ',d.decode('utf-8','replace')); i=max(0,s.find('eight')-1500); print(s[i:i+3500])
P
}
curl -sL -m 120 https://opendata.apps.mow.vlaanderen.be/tn-its/rest/dataset -o be.xml; echo "=== BE"; an be.xml
curl -sL -m 120 "https://fixcyprus.cy/gnosis/tnits/queryDataSets/" -o cy.xml; echo "=== CY tnits"; an cy.xml
curl -sL -m 120 "https://fixcyprus.cy/gnosis/open/api/nap/datasets/bridges/" -o cyb.xml; echo "=== CY bridges"; an cyb.xml
