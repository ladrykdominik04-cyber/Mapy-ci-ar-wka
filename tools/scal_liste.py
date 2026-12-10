import json, sys
k = json.load(open('mapy/kraje.json'))
for f in sys.argv[1:]:
    e = json.load(open(f)); k = [x for x in k if x["kod"] != e["kod"]] + [e]
import locale
ORDER = "aąbcćdeęfghijklłmnńoóprsśtuwyzźż"
key = lambda s: [ORDER.index(c) if c in ORDER else 99 for c in s.lower()]
k.sort(key=lambda x: (not x.get("ogolna"), key(x["nazwa"])))
json.dump(k, open('mapy/kraje.json', 'w'), ensure_ascii=False, indent=1)
print(len(k), 'krajów')
