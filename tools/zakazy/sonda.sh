#!/bin/bash
UA='Mozilla/5.0 (X11; Linux x86_64) SkrzydlataNavi'
c(){ echo "=== $1"; curl -sL -m 60 -A "$UA" "$2" | tr -s ' \n\t' ' ' | head -c ${3:-1200}; echo; }
ck(){ echo "=== $1"; curl -sL -m 60 -A "$UA" "$2" | jq -r '.result.results[]?|"\(.name) | \(.title) | \([.resources[]?|.format]|unique|join(","))"' 2>/dev/null | head -${3:-25}; }
c ES "https://nap.dgt.es/" 600
ck ES-ckan "https://nap.dgt.es/api/3/action/package_search?q=restricciones&rows=30"
ck GR "https://data.nap.gov.gr/api/3/action/package_search?q=restriction&rows=30"
ck GR2 "https://data.nap.gov.gr/api/3/action/package_search?rows=60" 60
ck IT "https://www.cciss.it/api/3/action/package_search?q=limitazioni&rows=30"
c IT2 "https://www.opentrasporti.it/" 400
ck HR "https://www.promet-info.hr/api/3/action/package_search?q=ograni&rows=30"
c BG "https://ntd.mtc.government.bg/" 400
ck UK "https://data.gov.uk/api/3/action/package_search?q=height+restriction+bridges&rows=40" 40
ck UK2 "https://data.gov.uk/api/3/action/package_search?q=weight+restriction&rows=40" 40
ck LV "https://data.gov.lv/dati/api/3/action/package_search?q=ierobe%C5%BEojumi&rows=30"
ck LT "https://data.gov.lt/api/3/action/package_search?q=apribojimai&rows=30"
ck AT "https://www.data.gv.at/katalog/api/3/action/package_search?q=gewichtsbeschr%C3%A4nkung&rows=30"
ck AT2 "https://www.data.gv.at/katalog/api/3/action/package_search?q=durchfahrtsh%C3%B6he&rows=30"
ck DK "https://www.opendata.dk/api/3/action/package_search?q=frihøjde&rows=20"
ck DE "https://www.govdata.de/ckan/api/3/action/package_search?q=durchfahrtsh%C3%B6he&rows=40" 40
ck DE2 "https://www.govdata.de/ckan/api/3/action/package_search?q=gewichtsbeschr%C3%A4nkung+br%C3%BCcke&rows=40" 40
ck CZ "https://data.gov.cz/api/3/action/package_search?q=zatížitelnost&rows=20"
ck PL "https://dane.gov.pl/api/3/action/package_search?q=nośność&rows=20"
c PL2 "https://api.dane.gov.pl/1.4/search?q=no%C5%9Bno%C5%9B%C4%87%20most%C3%B3w&per_page=20" 1500
c BY "https://beldorcenter.by/" 300
ck IE "https://data.gov.ie/api/3/action/package_search?q=height+restriction&rows=20"
ck BE "https://www.transportdata.be/api/3/action/package_search?q=gewicht&rows=30"
ck SI "https://podatki.gov.si/api/3/action/package_search?q=omejitev&rows=20"
