import gzip, re, sys, urllib.request
from collections import Counter
UA={'User-Agent':'HusariaNavi/1.0','Accept-Encoding':'gzip'}
def get(u,lim=None):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90) as r:
        b=r.read() if lim is None else r.read(lim)
        return r.status, r.geturl(), b
def tekst(b):
    if b[:2]==b'\x1f\x8b':
        try: b=gzip.decompress(b)
        except Exception: b=gzip.GzipFile(fileobj=__import__('io').BytesIO(b)).read()
    return b.decode('utf-8','replace')
def opis(k,u):
    print('='*10,k,u)
    try:
        s,url,b=get(u); t=tekst(b); print('status',s,'->',url,'bajtów',len(b),'tekst',len(t))
        tg=Counter(re.findall(r'<(?:\w+:)?(\w+)[\s>/]',t)); print('tagi',tg.most_common(45))
        mt=Counter(re.findall(r'<(?:\w+:)?roadOrCarriagewayOrLaneManagementType>([^<]*)<',t)); print('zarzadzanie',mt.most_common())
        i=t.find('roadClosed'); i=i if i>=0 else t.find('situationRecord'); print('FRAG',t[max(0,i-3000):i+1500])
    except Exception as e: print('BLAD',e)
opis('ndw actueel','https://opendata.ndw.nu/actueel_beeld.xml.gz')
s,url,b=get('https://opendata.ndw.nu/actueel_beeld.xml.gz');tx=tekst(b)
print('posList',tx.count('posList'),'latitude',tx.count('latitude'),'openlr',tx.count('openlr'),'alertC',tx.count('alertC'))
for m in re.finditer(r'roadClosed|carriagewayClosures',tx):
    print('PRZYKLAD',tx[max(0,m.start()-4000):m.start()+300]);break
