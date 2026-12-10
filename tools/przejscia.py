# Przejścia graniczne: punkty, gdzie główne drogi przecinają granicę kraju; sąsiad ustalany po stronie drogi za granicą.
# Dopisuje do bufor.poly.json pola "poly" (uproszczony kształt kraju) i "przejscia" [[lon,lat,sasiad,klasa],...]
import sys, json, osmium
from shapely.geometry import Polygon, LineString, Point, MultiPoint
from shapely.ops import unary_union
from shapely.prepared import prep
KOD = {"poland":"pl","lithuania":"lt","latvia":"lv","estonia":"ee","germany":"de","czech-republic":"cz","slovakia":"sk","austria":"at",
 "hungary":"hu","slovenia":"si","croatia":"hr","romania":"ro","bulgaria":"bg","serbia":"rs","netherlands":"nl","belgium":"be","luxembourg":"lu",
 "france":"fr","switzerland":"ch","italy":"it","spain":"es","portugal":"pt","denmark":"dk","sweden":"se","norway":"no","finland":"fi","greece":"gr",
 "ukraine":"ua","belarus":"by","kaliningrad":"ru","northwestern-fed-district":"ru","moldova":"md","macedonia":"mk","turkey":"tr","kosovo":"xk",
 "montenegro":"me","bosnia-herzegovina":"ba","albania":"al","andorra":"ad","monaco":"mc","liechtenstein":"li"}
def readpoly(fn):
    polys, cur, hole = [], None, False
    for ln in open(fn).read().split('\n')[1:]:
        t = ln.strip()
        if not t: continue
        tok = t.split()
        if t == 'END':
            if cur is not None and len(cur) > 2: polys.append((hole, cur))
            cur = None; continue
        if len(tok) == 1: cur = []; hole = t.startswith('!'); continue
        if cur is not None: cur.append((float(tok[0]), float(tok[1])))
    outer = unary_union([Polygon(c).buffer(0) for h, c in polys if not h])
    holes = [Polygon(c).buffer(0) for h, c in polys if h]
    return outer.difference(unary_union(holes)) if holes else outer
core = readpoly(sys.argv[1]); roads = sys.argv[2]; meta = sys.argv[3]
nbs = []
for a in sys.argv[4:]:
    path, fn = a.split('=', 1)
    try: nbs.append((KOD.get(path.split('/')[-1], path.split('/')[-1][:2]), prep(readpoly(fn).buffer(0.002))))
    except Exception as e: print('sąsiad', path, e)
edge = core.boundary; pc = prep(core)
RANK = {"motorway":0,"trunk":1,"primary":2,"secondary":3,"motorway_link":1,"trunk_link":2}
out = []
class H(osmium.SimpleHandler):
    def way(self, w):
        hw = w.tags.get('highway')
        if hw not in RANK: return
        try: coords = [(n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError: return
        if len(coords) < 2: return
        ls = LineString(coords)
        if not ls.crosses(core) and not ls.intersects(edge): return
        inter = ls.intersection(edge)
        pts = [inter] if inter.geom_type == 'Point' else [g for g in getattr(inter, 'geoms', []) if g.geom_type == 'Point']
        for p in pts:
            d = ls.project(p)
            nb = None
            for dd in (0.004, -0.004, 0.008, -0.008):
                q = ls.interpolate(max(0, min(ls.length, d + dd)))
                if not pc.contains(q):
                    for k, pp in nbs:
                        if pp.contains(q): nb = k; break
                if nb: break
            if nb: out.append((round(p.x, 5), round(p.y, 5), nb, RANK[hw]))
H().apply_file(roads, locations=True)
out.sort(key=lambda x: x[3])
keep = []
for x in out:
    if not any(k[2] == x[2] and abs(k[0]-x[0]) < 0.02 and abs(k[1]-x[1]) < 0.015 for k in keep): keep.append(x)
d = json.load(open(meta))
g = core.simplify(0.01)
gs = list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
d["poly"] = [[[round(x, 3), round(y, 3)] for x, y in pg.exterior.coords] for pg in gs if pg.area > 0.0005]
d["przejscia"] = [list(k) for k in keep]
json.dump(d, open(meta, 'w'))
from collections import Counter
print('przejść', len(keep), Counter(k[2] for k in keep), 'wielokątów', len(d["poly"]))
