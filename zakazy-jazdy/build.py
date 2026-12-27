#!/usr/bin/env python3
"""Generator kalendarza zakazów jazdy ciężarówek (dane orientacyjne).
Uruchom: python3 build.py 2027  -> zapisuje zakazy-<rok>.json obok.
Zasady krajów są w KRAJE (z ustaw / urzędów); święta liczone tu (Wielkanoc itd.).
Zmiana zasady = edycja KRAJE/WYJATKI i ponowne uruchomienie."""
import json, sys, datetime as dt
ROK = int(sys.argv[1]) if len(sys.argv) > 1 else 2027
AKT = dt.date.today().isoformat()
D = dt.date

def wielkanoc(y):  # zachodnia
    a=y%19;b=y//100;c=y%100;d=b//4;e=b%4;f=(b+8)//25;g=(b-f+1)//3
    h=(19*a+b-d-g+15)%30;i=c//4;k=c%4;l=(32+2*e+2*i-h-k)%7;m=(a+11*h+22*l)//451
    mo=(h+l-7*m+114)//31;da=(h+l-7*m+114)%31+1
    return D(y,mo,da)
def prawoslawna(y):  # juliańska -> gregoriańska (+13 dni w XX/XXI w.)
    a=y%4;b=y%7;c=y%19;d=(19*c+15)%30;e=(2*a+4*b-d+34)%7
    mo=(d+e+114)//31;da=(d+e+114)%31+1
    return D(y,mo,da)+dt.timedelta(days=13)
def dni(y):
    d=D(y,1,1)
    while d.year==y:
        yield d; d+=dt.timedelta(days=1)
def plus(d,n): return d+dt.timedelta(days=n)
def wd(d): return d.weekday()  # 0=pn ... 5=sob 6=nie

W=wielkanoc(ROK); P=prawoslawna(ROK)
SW=dict(  # święta ruchome zachodnie
  wp=plus(W,-2), ws=plus(W,-1), w=W, wn=plus(W,1), wniebo=plus(W,39),
  zs=plus(W,49), zsn=plus(W,50), bc=plus(W,60))

def h(a,b=None):
    return a  # pomocnik czytelności

def fmt(m):
    hh,mm=divmod(int(round(m)),60)
    return f"{hh}" if mm==0 else f"{hh}:{mm:02d}"
def scal(przedz):
    przedz=sorted(przedz); out=[]
    for a,b in przedz:
        if out and a<=out[-1][1]: out[-1][1]=max(out[-1][1],b)
        else: out.append([a,b])
    return out
def godz(przedz):
    return " i ".join(f"{fmt(a)}–{fmt(b)}" for a,b in scal(przedz))

# ---------- zasady krajów: funkcja(d) -> lista (od_min,do_min,powód,uwaga,typ) ; typ 0=tygodniowy,1=święto/specjalny
KRAJE=[]; WPIS={}
def kraj(kod,nazwa,status,waga,zrodlo,opis,fn,notatka=""):
    KRAJE.append(dict(k=kod,n=nazwa,s=status,w=waga,z=zrodlo,o=opis,u=notatka)); WPIS[kod]=fn
H=60

# --- Niemcy
de_wsz=[D(ROK,1,1),SW['wp'],SW['wn'],D(ROK,5,1),SW['wniebo'],SW['zsn'],D(ROK,10,3),D(ROK,12,25),D(ROK,12,26)]
de_reg={SW['bc']:("Boże Ciało","tylko: BW, BY, HE, NW, RP, SL"),D(ROK,11,1):("Wszystkich Świętych","tylko: BW, BY, NW, RP, SL"),D(ROK,10,31):("Reformationstag","tylko niektóre landy (wypada w niedzielę)")}
NAZW={D(ROK,1,1):"Nowy Rok",SW['wp']:"Wielki Piątek",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"1 Maja",SW['wniebo']:"Wniebowstąpienie",SW['zsn']:"Poniedziałek Zielonych Świątek",D(ROK,10,3):"Dzień Jedności",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def de(d):
    r=[]
    if wd(d)==6: r.append((0,22*H,"niedziela","",0))
    if d in de_wsz and wd(d)!=6: r.append((0,22*H,NAZW[d],"",1))
    if d in de_reg: r.append((0,22*H,de_reg[d][0],de_reg[d][1],1))
    if wd(d)==5 and D(ROK,7,1)<=d<=D(ROK,8,31): r.append((7*H,20*H,"sobota wakacyjna","tylko wybrane autostrady i drogi (Ferienreiseverordnung)",1))
    return r
kraj("DE","Niemcy","ok",">7,5 t oraz każda ciężarówka z przyczepą","StVO §30, Ferienreiseverordnung (BALM)","Niedziele i święta 0–22 na wszystkich drogach. Soboty lipiec–sierpień 7–20 na wybranych autostradach.",de,"Święta regionalne: patrz uwaga przy dniu. Wielki Piątek/Poniedziałek Wielkanocny itd. obowiązują w całych Niemczech.")

# --- Austria
at_sw=[D(ROK,1,1),D(ROK,1,6),SW['wn'],D(ROK,5,1),SW['wniebo'],SW['zsn'],SW['bc'],D(ROK,8,15),D(ROK,10,26),D(ROK,11,1),D(ROK,12,8),D(ROK,12,25),D(ROK,12,26)]
AN={D(ROK,1,1):"Nowy Rok",D(ROK,1,6):"Trzech Króli",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Państwowe",SW['wniebo']:"Wniebowstąpienie",SW['zsn']:"Poniedziałek Zielonych Świątek",SW['bc']:"Boże Ciało",D(ROK,8,15):"Wniebowzięcie NMP",D(ROK,10,26):"Święto Narodowe",D(ROK,11,1):"Wszystkich Świętych",D(ROK,12,8):"Niepokalane Poczęcie",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def at(d):
    r=[]
    if wd(d)==5: r.append((15*H,24*H,"sobota","",0))
    if wd(d)==6: r.append((0,22*H,"niedziela","",0))
    if d in at_sw and wd(d)!=6: r.append((0,22*H,AN.get(d,"święto"),"",1))
    return r
TY_DOS=[(1,7),(1,11),(1,18),(1,25),(2,1),(2,8),(2,15),(2,22),(3,1),(3,8),(3,15),(5,3),(5,7),(5,18),(5,19),(5,20),(5,24),(5,28),(5,31),(6,3),(7,5),(7,12),(7,19),(7,26),(9,6),(9,13),(9,20),(9,27),(10,5),(10,25),(10,27),(11,2),(11,10),(11,17),(11,24),(12,9)]
TY_SET={D(ROK,m,dd) for m,dd in TY_DOS} if ROK==2027 else set()
_at0=at
def at(d):
    r=_at0(d)
    if d in TY_SET: r.append((5*H,9*H+30,"Tyrol: dozowanie Lkw (Kufstein-Nord)","od 5:00, średnio ok. 4,5 h (koniec zmienny); dotyczy też Brennera",1))
    return r
kraj("AT","Austria","ok",">7,5 t; ciężarówka z przyczepą gdy ciężarówka lub przyczepa >3,5 t","WKO / StVO §42, KFG","Sobota od 15 do 24, niedziele i święta 0–22 na wszystkich drogach. Dodatkowo zakaz nocny 22–5 (nie-cichych pojazdów).",at,"Tyrol (A12/A13/A14), Salzburg, Karyntia mają osobne kalendarze zakazów (lato, szczyty). Dozowanie Lkw w Tyrolu 2027: 36 dni (Land Tirol, 12.2026) — ujęte w kalendarzu; Luegbrücke A13 >7,5 t: 30 dni (kier. północ) i 36 dni (kier. południe) — sprawdź przed jazdą.")

# --- Polska
szk_koniec=D(ROK,6,25); szk_start=D(ROK,9,1)  # koniec roku szkolnego 2026/27, start 2027/28
ostatnia_nd=szk_start-dt.timedelta(days=(szk_start.weekday()+1)%7 or 7)
pl_sw=[D(ROK,1,1),W,SW['wn'],D(ROK,5,1),D(ROK,5,3),SW['zs'],SW['bc'],D(ROK,8,15),D(ROK,11,1),D(ROK,11,11),D(ROK,12,25),D(ROK,12,26)]
PLN={D(ROK,1,1):"Nowy Rok",W:"Wielkanoc",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"1 Maja",D(ROK,5,3):"3 Maja",SW['zs']:"Zielone Świątki",SW['bc']:"Boże Ciało",D(ROK,8,15):"Wniebowzięcie NMP",D(ROK,11,1):"Wszystkich Świętych",D(ROK,11,11):"Święto Niepodległości",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
pl_wigilie={plus(x,-1) for x in pl_sw if x not in (D(ROK,1,1),D(ROK,12,25),D(ROK,12,26))}
def pl(d):
    r=[]
    if d in pl_sw: r.append((8*H,22*H,PLN[d],"",1))
    if d in pl_wigilie: r.append((18*H,22*H,"wigilia święta","",1))
    if szk_koniec<=d<=ostatnia_nd:
        if wd(d)==4: r.append((18*H,22*H,"wakacje (piątek)","",0))
        if wd(d)==5: r.append((8*H,14*H,"wakacje (sobota)","",0))
        if wd(d)==6: r.append((8*H,22*H,"wakacje (niedziela)","",0))
    return r
kraj("PL","Polska","ok",">12 t (bez autobusów)","Rozp. Min. Infrastruktury z 31.07.2007 o okresowych ograniczeniach ruchu (GITD, GDDKiA)","Święta 8–22, dzień przed większością świąt 18–22. Wakacje: piątek 18–22, sobota 8–14, niedziela 8–22 (od piątku końca roku szkolnego do ostatniej niedzieli przed rokiem szkolnym). Poza wakacjami niedziela bez zakazu.",pl,"Wiele wyjątków (paliwa, żywność, leki, żywe zwierzęta). Daty wakacji wg kalendarza MEN 2026/27: koniec 25.06.2027, start 1.09.2027.")

# --- Czechy
cz_sw={D(ROK,1,1):"Nowy Rok",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Pracy",D(ROK,5,8):"Dzień Zwycięstwa",D(ROK,7,5):"Cyryl i Metody",D(ROK,7,6):"Dzień Jana Husa",D(ROK,9,28):"Dzień Państwowości",D(ROK,10,28):"Dzień Niepodległości",D(ROK,11,17):"Dzień Walki o Wolność",D(ROK,12,24):"Wigilia",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def cz(d):
    r=[]
    if wd(d)==6: r.append((13*H,22*H,"niedziela","",0))
    if d in cz_sw and wd(d)!=6: r.append((13*H,22*H,cz_sw[d],"",1))
    if D(ROK,7,1)<=d<=D(ROK,8,31):
        if wd(d)==4: r.append((17*H,21*H,"lato (piątek)","",1))
        if wd(d)==5: r.append((7*H,13*H,"lato (sobota)","",1))
    return r
kraj("CZ","Czechy","ok",">7,5 t (oraz >3,5 t z przyczepą)","Zákon o silničním provozu; Ministerstvo dopravy ČR","Niedziele i święta 13–22 na autostradach i drogach I klasy. Lipiec–sierpień dodatkowo piątek 17–21 i sobota 7–13.",cz,"Wielki Piątek: wg naszych źródeł bez zakazu (sprawdź).")

# --- Słowacja
sk_sw={D(ROK,1,1):"Nowy Rok",D(ROK,1,6):"Trzech Króli",SW['wp']:"Wielki Piątek",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Pracy",D(ROK,7,5):"Cyryl i Metody",D(ROK,8,29):"Powstanie Słowackie",D(ROK,11,1):"Wszystkich Świętych",D(ROK,12,24):"Wigilia",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def sk(d):
    r=[]
    if wd(d)==6: r.append((0,22*H,"niedziela","",0))
    if d in sk_sw and wd(d)!=6: r.append((0,22*H,sk_sw[d],"",1))
    if D(ROK,7,1)<=d<=D(ROK,8,31) and wd(d)==5: r.append((7*H,19*H,"lato (sobota)","",1))
    return r
kraj("SK","Słowacja","ok",">7,5 t (oraz >3,5 t z przyczepą)","Zákon č. 8/2009 Z. z.; ČESMAD SK","Niedziele i święta (dni wolne od pracy) 0–22 na autostradach, szybkich i drogach I klasy. Lipiec–sierpień sobota 7–19.",sk,"Od IX 2026 w mediach mowa o zmianie godzin na 6–22 — przyjęliśmy ostrożnie 0–22; sprawdź.")

# --- Węgry (22:00 → 22:00)
hu_sw={D(ROK,1,1):"Nowy Rok",D(ROK,3,15):"Święto Narodowe",SW['wp']:"Wielki Piątek",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Pracy",SW['zsn']:"Poniedziałek Zielonych Świątek",D(ROK,8,20):"Święto Państwa",D(ROK,10,23):"Święto 1956",D(ROK,11,1):"Wszystkich Świętych",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def hu(d):
    r=[]
    lato=D(ROK,7,1)<=d<=D(ROK,8,31)
    if wd(d)==5: r.append(((15 if lato else 22)*H,24*H,"weekend","od soboty "+("15" if lato else "22")+":00",0))
    if wd(d)==6: r.append((0,22*H,"niedziela","",0))
    if d in hu_sw: r.append((0,22*H,hu_sw[d],"","1"))
    if plus(d,1) in hu_sw: r.append((22*H,24*H,"wigilia święta ("+hu_sw[plus(d,1)]+")","od 22:00 dnia poprzedzającego",1))
    # długi weekend w lato: pierwszy dzień od 8:00
    if lato and d in hu_sw and wd(d)==4: r.append((8*H,24*H,hu_sw[d],"w lecie święto w piątek = ciągły zakaz do niedzieli 22:00","1"))
    r=[(a,b,c,u,int(t)) for a,b,c,u,t in r]
    return r
kraj("HU","Węgry","ok",">7,5 t","Korm. rendelet 190/2008 (nehéz tehergépkocsik)","Weekend od soboty 22 do niedzieli 22 (lipiec–sierpień od soboty 15). Święta: od 22 dnia poprzedniego do 22 w święto.",hu,"Od 4.11 do 1.03 pojazdy Euro 3+ w ruchu międzynarodowym są zwolnione z zakazów weekendowych i świątecznych.")

# --- Słowenia
si_sw={D(ROK,1,1):"Nowy Rok",D(ROK,1,2):"2 stycznia",D(ROK,2,8):"Dzień Prešerena",W:"Wielkanoc",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,4,27):"Dzień Walki z Okupantem",D(ROK,5,1):"1 Maja",D(ROK,5,2):"2 Maja",SW['zs']:"Zielone Świątki",D(ROK,6,25):"Dzień Państwowości",D(ROK,8,15):"Wniebowzięcie NMP",D(ROK,10,31):"Dzień Reformacji",D(ROK,11,1):"Wszystkich Świętych",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"Dzień Niepodległości"}
si_sob=[d for d in dni(ROK) if wd(d)==5 and D(ROK,6,26)<=d<=D(ROK,9,4)]
def si(d):
    r=[]
    if wd(d)==6: r.append((8*H,22*H,"niedziela","",0))
    if d in si_sw and wd(d)!=6: r.append((8*H,22*H,si_sw[d],"",1))
    if d==SW['wp']: r.append((14*H,22*H,"Wielki Piątek","",1))
    if d in si_sob: r.append((8*H,13*H,"lato (sobota)","przybliżone daty: ostatni weekend czerwca–pierwszy weekend września",1))
    return r
kraj("SI","Słowenia","ok",">7,5 t","DARS / promet.si (splošne omejitve)","Niedziele i święta 8–22. Wielki Piątek 14–22. Latem soboty 8–13. Na trasach do wybrzeża (A1 Lublana–Koper itd.) dodatkowe letnie zakazy.",si,"Letnie godziny sobót i dodatkowe zakazy na trasie do Koperu: sprawdź aktualny komunikat DARS.")

# --- Chorwacja (wybrane drogi państwowe; autostrady wyłączone)
hr_sw={D(ROK,1,1):"Nowy Rok",D(ROK,1,6):"Trzech Króli",W:"Wielkanoc",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Pracy",D(ROK,5,30):"Dzień Państwowości",SW['bc']:"Boże Ciało",D(ROK,6,22):"Dzień Walki z Faszyzmem",D(ROK,8,5):"Dzień Zwycięstwa",D(ROK,8,15):"Wniebowzięcie NMP",D(ROK,11,1):"Wszystkich Świętych",D(ROK,11,18):"Dzień Pamięci",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def hr(d):
    r=[]; lato=D(ROK,6,15)<=d<=D(ROK,9,15)
    if wd(d)==6 or d in hr_sw: r.append(((12 if lato else 14)*H,23*H,"niedziela" if wd(d)==6 else hr_sw[d],"wybrane drogi państwowe; autostrady wolne",0 if wd(d)==6 else 1))
    if d in hr_sw and wd(d)==6: r[-1]=(r[-1][0],r[-1][1],hr_sw[d],r[-1][3],1)
    if d==SW['wp']: r.append((15*H,23*H,"Wielki Piątek","wybrane drogi państwowe",1))
    elif plus(d,1) in hr_sw: r.append((15*H,23*H,"wigilia święta","wybrane drogi państwowe",1))
    if lato and wd(d)==5: r.append((4*H,14*H,"lato (sobota)","wybrane drogi Istrii i wybrzeża; autostrady wolne",1))
    return r
kraj("HR","Chorwacja","czesciowo",">7,5 t lub zestaw dłuższy niż 14 m","HAK (zabrane za teretna vozila), kalendarz roczny","Brak ogólnokrajowego zakazu niedzielnego. Zakazy na wybranych drogach państwowych: niedziele i święta 14–23, wigilie 15–23; 15.06–15.09 sobota 4–14 i niedziele/święta 12–23.",hr,"Kalendarz roczny chorwackiego urzędu może różnić się szczegółami — sprawdź na stronie HAK.")

# --- Szwajcaria (całodobowy zakaz w niedziele i święta)
ch_sw={D(ROK,1,1):"Nowy Rok",SW['wn']:"Poniedziałek Wielkanocny",SW['wniebo']:"Wniebowstąpienie",SW['zsn']:"Poniedziałek Zielonych Świątek",D(ROK,8,1):"Święto Narodowe",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def ch(d):
    r=[]
    if wd(d)==6: r.append((0,24*H,"niedziela","",0))
    if d in ch_sw and wd(d)!=6: r.append((0,24*H,ch_sw[d],"w kantonach, w których święto nie obowiązuje, zakazu nie ma",1))
    return r
kraj("CH","Szwajcaria","ok",">3,5 t (ciągniki siodłowe >5 t)","VRV art. 91–92; ASTRA","Niedziele i święta całą dobę. Zakaz nocny codziennie 22–5.",ch,"Zakaz nocny 22:00–5:00 obowiązuje każdej nocy. Święta kantonalne różnią się.")

# --- Włochy (dekret MIT nr 282 z 11.12.2026; wchodzi w życie po publikacji w Gazzetta Ufficiale)
IT_DEK=ROK==2027
def _it_tab():
    t={}
    def add(m,days,a,b,why):
        for dd in days: t[D(ROK,m,dd)]=(a*H,b*H,why)
    N="niedziela"
    add(1,[3,10,17,24,31],9,22,N); add(1,[1],9,22,"Nowy Rok"); add(1,[6],9,22,"Trzech Króli")
    add(2,[7,14,21,28],9,22,N)
    add(3,[7,14,21],9,22,N); add(3,[26],14,22,"Wielki Piątek"); add(3,[27],9,16,"Wielka Sobota")
    add(3,[28],9,22,"Wielkanoc"); add(3,[29],9,22,"Poniedziałek Wielkanocny"); add(3,[30],9,14,"Wtorek po Wielkanocy")
    add(4,[4,11,18,25],9,22,N)
    add(5,[1],9,22,"Święto Pracy"); add(5,[2,9,16,23,30],9,22,N); add(5,[29],9,14,"sobota")
    add(6,[2],7,22,"Dzień Republiki"); add(6,[6,13,20,27],7,22,N)
    add(7,[4,11,18,25],7,22,N); add(7,[10],8,14,"sobota (lato)"); add(7,[17,24,31],8,16,"sobota (lato)"); add(7,[23,30],16,22,"piątek (lato)")
    add(8,[1,8,15,22,29],7,22,N); add(8,[7,14],8,22,"sobota (lato)"); add(8,[21,28],8,16,"sobota (lato)"); add(8,[6,13],16,22,"piątek (lato)")
    add(9,[5,12,19,26],7,22,N)
    add(10,[3,10,17,24,31],9,22,N); add(10,[2,30],9,14,"sobota"); add(10,[4],9,22,"poniedziałek (most)")
    add(11,[1],9,22,"Wszystkich Świętych"); add(11,[7,14,21,28],9,22,N)
    add(12,[5,12,19,26],9,22,N); add(12,[4],9,14,"sobota"); add(12,[8],9,22,"Niepokalane Poczęcie"); add(12,[23],16,22,"czwartek przed świętami"); add(12,[25],9,22,"Boże Narodzenie")
    return t
IT_TAB=_it_tab()
def it(d):
    if d in IT_TAB:
        a,b,why=IT_TAB[d]
        return [(a,b,why,"dekret MIT nr 282/2026; po publikacji w Gazzetta Ufficiale",0 if why=="niedziela" else 1)]
    return []
kraj("IT","Włochy","ok",">7,5 t (poza terenem zabudowanym)","MIT – dekret nr 282 z 11.12.2026 (81 dni zakazu)","Niedziele i święta 9–22 (czerwiec–wrzesień od 7), lato: wybrane soboty i piątki, Wielkanoc, mosty. ADR kl. 1 i 7 (22.05–5.09): dodatkowo soboty 8–24, niedziele 0–24.",it,"Dane z dekretu MIT nr 282; wejście w życie po publikacji w Gazzetta Ufficiale (do potwierdzenia). Pełny tekst: uominietrasporti.it / mit.gov.it.")

# --- Francja (wstępnie: dodatkowe soboty letnie i zimowe w arrêté na 2027 jeszcze nie ma)
fr_sw=[D(ROK,1,1),SW['wn'],D(ROK,5,1),D(ROK,5,8),SW['wniebo'],SW['zsn'],D(ROK,7,14),D(ROK,8,15),D(ROK,11,1),D(ROK,11,11),D(ROK,12,25)]
FRN={D(ROK,1,1):"Nowy Rok",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Pracy",D(ROK,5,8):"8 Maja",SW['wniebo']:"Wniebowstąpienie",SW['zsn']:"Poniedziałek Zielonych Świątek",D(ROK,7,14):"Święto Narodowe",D(ROK,8,15):"Wniebowzięcie NMP",D(ROK,11,1):"Wszystkich Świętych",D(ROK,11,11):"Rozejm 1918",D(ROK,12,25):"Boże Narodzenie"}
def fr(d):
    r=[]
    if wd(d)==5: r.append((22*H,24*H,"weekend (od soboty 22:00)","",0))
    if wd(d)==6: r.append((0,22*H,"niedziela","",0))
    if d in fr_sw and wd(d)!=6: r.append((0,22*H,FRN[d],"",1))
    if plus(d,1) in fr_sw and wd(d)!=5: r.append((22*H,24*H,"wigilia święta ("+FRN[plus(d,1)]+")","",1))
    return r
kraj("FR","Francja","wstepnie",">7,5 t","Arrêté du 16.04.2021 (Bison Futé); dodatkowe soboty z osobnego arrêté rocznego","Od soboty 22:00 do niedzieli 22:00 oraz od 22:00 w wigilię święta do 22:00 w święto. Dodatkowe soboty letnie/zimowe publikowane na rok z końcem grudnia.",fr,"Arrêté na 2027 (dodatkowe soboty zimowe i letnie 7–18/19) jeszcze niepublikowany — nie są ujęte.")

# --- Luksemburg (tranzyt >7,5 t)
lu_sw=set(fr_sw)|set(de_wsz)
def lu(d):
    r=[]
    if wd(d)==5: r.append((21*H+30,24*H,"weekend (od soboty 21:30 → FR, 23:30 → DE)","tylko tranzyt >7,5 t",0))
    if wd(d)==6: r.append((0,21*H+45,"niedziela","tylko tranzyt >7,5 t",0))
    if d in lu_sw and wd(d)!=6: r.append((0,21*H+45,FRN.get(d) or NAZW.get(d) or AN.get(d) or "święto","tylko tranzyt >7,5 t",1))
    if plus(d,1) in lu_sw and wd(d)!=5: r.append((21*H+30,24*H,"wigilia święta","tylko tranzyt >7,5 t",1))
    return r
kraj("LU","Luksemburg","wstepnie",">7,5 t w tranzycie do Francji/Niemiec","Rozp. wielkoksiążęce z 19.07.1997","Tranzyt do Francji/Niemiec: od soboty (lub wigilii święta) 21:30 (FR) / 23:30 (DE) do niedzieli/święta 21:45.",lu,"Uproszczone: święta z list francuskiej i niemieckiej łącznie.")

# --- Liechtenstein
li_sw={D(ROK,1,1):"Nowy Rok",D(ROK,1,6):"Trzech Króli",D(ROK,2,2):"Matki Boskiej Gromnicznej",D(ROK,3,19):"św. Józefa",SW['wn']:"Poniedziałek Wielkanocny",D(ROK,5,1):"Święto Pracy",SW['wniebo']:"Wniebowstąpienie",SW['zsn']:"Poniedziałek Zielonych Świątek",SW['bc']:"Boże Ciało",D(ROK,8,15):"Święto Narodowe",D(ROK,9,8):"Narodzenie NMP",D(ROK,11,1):"Wszystkich Świętych",D(ROK,12,8):"Niepokalane Poczęcie",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def li(d):
    r=[]
    if wd(d)==6: r.append((0,24*H,"niedziela","",0))
    if d in li_sw and wd(d)!=6: r.append((0,24*H,li_sw[d],"",1))
    return r
kraj("LI","Liechtenstein","wstepnie","ciężarówki","trans.info / ruch jak w CH","Niedziele i święta całą dobę.",li)

# --- Rumunia (wybrane drogi)
ro_sw={D(ROK,1,1):"Nowy Rok",D(ROK,1,2):"2 stycznia",D(ROK,1,24):"Dzień Zjednoczenia",plus(P,-2):"Wielki Piątek (prawosł.)",P:"Wielkanoc (prawosł.)",plus(P,1):"Poniedziałek Wielkanocny (prawosł.)",D(ROK,5,1):"Święto Pracy",D(ROK,6,1):"Dzień Dziecka",plus(P,49):"Zielone Świątki (prawosł.)",plus(P,50):"Poniedziałek Zielonych Świątek (prawosł.)",D(ROK,8,15):"Wniebowzięcie NMP",D(ROK,11,30):"św. Andrzeja",D(ROK,12,1):"Święto Narodowe",D(ROK,12,25):"Boże Narodzenie",D(ROK,12,26):"2. dzień Bożego Narodzenia"}
def ro(d):
    r=[]
    if d in ro_sw: r.append((6*H,22*H,ro_sw[d],"WSTĘPNIE – wybrane drogi (DN1, DN7, A2, DN39)",1))
    if plus(d,1) in ro_sw: r.append((18*H,22*H,"wigilia święta","WSTĘPNIE – wybrane drogi (DN1, DN7, A2, DN39)",1))
    return r
kraj("RO","Rumunia","wstepnie",">7,5 t, tylko wybrane drogi","Rozp. rządowe; CNAIR","Brak ogólnego zakazu niedzielnego. W święta 6–22 (wigilia 18–22) na wybranych drogach, m.in. DN1 Bukareszt–Braszów, DN7, A2, DN39. Latem dodatkowe zakazy weekendowe na tych trasach.",ro,"Święta prawosławne liczone wg kalendarza (Wielkanoc 2.05.2027).")

# --- kraje bez kalendarza dniowego
BEZ=[
 dict(k="ES",n="Hiszpania",s="czeka",o="Brak ogólnego zakazu niedzielnego. Ograniczenia dla >7,5 t wg rocznej rezolucji DGT (dni i odcinki dróg); Katalonia, Nawarra i Kraj Basków mają własne. Rezolucja na 2027 wychodzi w styczniu."),
 dict(k="BG",n="Bułgaria",s="czeka",o="Zakazy dla >12 t na wybranych drogach w okresach świątecznych (piątek przed 15–20, ostatni dzień 12–20) oraz 1.06–15.09 piątki 17–20 i niedziele 14–20. Terminy wskazuje rząd rocznie; upały >35°C: zakaz >20 t 13–21."),
 dict(k="GR",n="Grecja",s="czeka",o="Roczna decyzja policji: piątki i wigilie świąt (wyjazd z Aten/Salonik) 16–21/22, niedziele i koniec okresu świątecznego (wjazd), latem piątek 16–22, sobota 8–16/22, niedziela 7–22. Dotyczy ładowności >3,5 t na wybranych drogach."),
 dict(k="PT",n="Portugalia",s="bez",o="Brak ogólnego zakazu dla ciężarówek. Dla towarów niebezpiecznych (ADR) zakazy w święta i ich wigilie na wybranych trasach; ograniczenia w Lizbonie i Porto."),
]
BRAK="Belgia, Holandia, Dania, Szwecja, Norwegia, Finlandia, Estonia, Łotwa, Litwa, Irlandia, Wielka Brytania, Cypr, Malta, Albania, Bośnia, Czarnogóra, Serbia, Macedonia Północna, Mołdawia: brak ogólnych zakazów dla ciężarówek (są lokalne: miasta, mosty, sezonowe)."

def zbuduj():
    dn={}
    for d in dni(ROK):
        lista=[]
        for kd,fn in WPIS.items():
            r=fn(d)
            if not r: continue
            przedz=[(a,b) for a,b,_,_,_ in r]
            spec=max(t for *_,t in r)
            powody=[]
            for _,_,c,u,t in r:
                if c not in powody: powody.append(c)
            uw=[u for _,_,_,u,_ in r if u]
            uw=list(dict.fromkeys(uw))
            lista.append([kd,godz(przedz),", ".join(powody),"; ".join(uw),spec])
        if lista: dn[d.isoformat()]=lista
    return dn
if __name__=="__main__":
    out=dict(v=1,rok=ROK,akt=AKT,kraje=KRAJE,bez=BEZ,brak=BRAK,
      info="Dane orientacyjne z przepisów i oficjalnych komunikatów. Zawsze sprawdź aktualne przepisy kraju przed jazdą.",dni=zbuduj())
    fn=f"zakazy-{ROK}.json"
    open(fn,"w",encoding="utf-8").write(json.dumps(out,ensure_ascii=False,separators=(",",":")))
    print(fn,len(json.dumps(out,ensure_ascii=False))//1024,"KB",len(out["dni"]),"dni")
