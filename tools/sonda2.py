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
opis('lu','https://cita.lu/info_trafic/datex/situationrecord36')
opis('fr_agr','https://www.data.gouv.fr/api/1/datasets/r/5f814261-10d8-4b46-bcc1-e847b28a473f')
print('='*10,'ndw lista')
try:
    s,url,b=get('https://opendata.ndw.nu/'); t=tekst(b); print([x for x in re.findall(r'href="([^"]+)"',t)][:80])
except Exception as e: print('BLAD',e)
for f in ['planningsfeed_wegwerkzaamheden_en_evenementen.xml.gz','actuele_statusberichten.xml.gz','wegwerkzaamheden.xml.gz','srti.xml.gz']:
    opis('ndw '+f,'https://opendata.ndw.nu/'+f)
