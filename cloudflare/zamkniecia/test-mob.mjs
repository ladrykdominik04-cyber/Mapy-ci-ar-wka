import { zglosz, lista } from './src/zgloszenia.js';
const m=new Map(),env={KV:{get:async k=>m.get(k)||null,put:async(k,v)=>m.set(k,v)}};let n=0;const w=async()=>n++;
const P=(d,t)=>new Request('https://x',{method:'POST',body:JSON.stringify({d,t,lat:56.9,lon:24.1,bo:true})});
const g=async()=>(await (await lista(new URL('https://x/zgloszenia?lat=56.9&lon=24.1'),env)).json()).z.map(x=>x.t);
await zglosz(P('aaaaaa1','fotomobilny'),env,w);console.log('mobilny, 1 urządzenie:',await g(),'notatki',n);
await zglosz(P('aaaaaa1','fotoradar'),env,w);console.log('stacjonarny, 1 urządzenie:',await g());
await zglosz(P('bbbbbb2','fotoradar'),env,w);console.log('stacjonarny, 2 urządzenia:',await g(),'notatki',n);
const real=Date.now;Date.now=()=>real()+4*3600e3;console.log('po 4 godzinach:',await g());Date.now=real;
