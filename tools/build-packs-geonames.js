// Buduje packs/XX.json z pełnych zrzutów GeoNames (wszystkie zamieszkane miejsca, klasa P), CC BY 4.0.
// Użycie: node tools/build-packs-geonames.js <katalog z plikami XX.txt i admin1CodesASCII.txt>
const fs=require('fs'),path=require('path');
const dir=process.argv[2];
const CN={AT:'Austria',BE:'Belgia',BG:'Bułgaria',BY:'Białoruś',CH:'Szwajcaria',CZ:'Czechy',DE:'Niemcy',DK:'Dania',EE:'Estonia',ES:'Hiszpania',FI:'Finlandia',FR:'Francja',GB:'Wlk. Brytania',GR:'Grecja',HR:'Chorwacja',HU:'Węgry',IE:'Irlandia',IT:'Włochy',LT:'Litwa',LU:'Luksemburg',LV:'Łotwa',MD:'Mołdawia',NL:'Holandia',NO:'Norwegia',PT:'Portugalia',RO:'Rumunia',RS:'Serbia',SE:'Szwecja',SI:'Słowenia',SK:'Słowacja',UA:'Ukraina',BA:'Bośnia',ME:'Czarnogóra',MK:'Macedonia',AL:'Albania',XK:'Kosowo',LI:'Liechtenstein',MC:'Monako',AD:'Andora',SM:'San Marino',MT:'Malta',TR:'Turcja',CY:'Cypr',IS:'Islandia',FO:'Wyspy Owcze'};
const SKIP=new Set(['PPLH','PPLQ','PPLW','PPLCH']);
const adm={};
for(const l of fs.readFileSync(path.join(dir,'admin1CodesASCII.txt'),'utf8').split('\n')){const c=l.split('\t');if(c.length>1)adm[c[0]]=c[1]}
const idx=JSON.parse(fs.readFileSync('packs/index.json','utf8')).filter(x=>x.cc==='PL');
// inne nazwy (np. polskie: Kijów, Lwów, Saloniki) dla większych miejscowości, tylko alfabet łaciński
const LAT=/^[\p{Script=Latin}][\p{Script=Latin} '’.\-]{1,30}$/u,WAZNE=new Set(['PPLC','PPLA','PPLA2']);
const nk=t=>t.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ł/g,'l');
for(const cc of Object.keys(CN)){
  const f=path.join(dir,cc+'.txt');if(!fs.existsSync(f)){console.log('brak',cc);continue}
  const rows=[],seen=new Set();
  for(const l of fs.readFileSync(f,'utf8').split('\n')){
    const c=l.split('\t');if(c.length<15||c[6]!=='P'||SKIP.has(c[7]))continue;
    const key=c[1]+'|'+(+c[4]).toFixed(2)+'|'+(+c[5]).toFixed(2);if(seen.has(key))continue;seen.add(key);
    const a=adm[cc+'.'+c[10]];
    const row=[c[1],+(+c[4]).toFixed(4),+(+c[5]).toFixed(4),(a?a+', ':'')+CN[cc],+c[14]||0];
    if((+c[14]||0)>=10000||WAZNE.has(c[7])){const u=new Set([nk(c[1]),nk(c[2])]),alt=[];
      for(const x of (c[3]||'').split(',')){const t=x.trim();if(!LAT.test(t)||/\d/.test(t))continue;const k=nk(t);if(u.has(k))continue;u.add(k);alt.push(t);if(alt.length>=12)break}
      if(alt.length)row.push(alt.join('|'))}
    rows.push(row);
  }
  const j=JSON.stringify(rows);fs.writeFileSync('packs/'+cc+'.json',j);
  idx.push({cc,name:CN[cc],n:rows.length,size:Buffer.byteLength(j)});
  console.log(cc,rows.length);
}
idx.sort((a,b)=>a.name.localeCompare(b.name,'pl'));
fs.writeFileSync('packs/index.json',JSON.stringify(idx));
