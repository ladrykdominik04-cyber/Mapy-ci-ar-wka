#!/bin/bash
j(){ echo "=== $1"; curl -sL -m 60 "$2" | head -c ${3:-2500}; echo; }
j DE-wfs "https://sgx.geodatenzentrum.de/wfs_begrenzstrassenv?REQUEST=GetCapabilities&SERVICE=WFS" 3000
j DE-wms "https://sgx.geodatenzentrum.de/wms_begrenzstrassenv?REQUEST=GetCapabilities&SERVICE=WMS" 1500
j CY "https://www.traffic4cyprus.org.cy/api/3/action/package_search?q=restriction&rows=20" 3000
j CY2 "https://www.traffic4cyprus.org.cy/api/3/action/package_list" 3000
j FR "https://www.data.gouv.fr/api/1/datasets/?q=limitation+tonnage+gabarit&page_size=20" 200
curl -sL "https://www.data.gouv.fr/api/1/datasets/?q=tonnage&page_size=50" | jq -r '.data[]|"\(.title) | \(.organization.name) | \(.license) | \([.resources[].format]|join(","))"' | head -40
curl -sL "https://www.data.gouv.fr/api/1/datasets/?q=gabarit&page_size=50" | jq -r '.data[]|"\(.title) | \(.organization.name) | \(.license) | \([.resources[].format]|join(","))"' | head -40
j BE "https://www.transportdata.be/api/3/action/package_search?q=tn-its&rows=10" 3000
j ES "https://nap.dgt.es/api/3/action/package_search?q=restricciones&rows=20" 2500
j EE "https://avaandmed.eesti.ee/api/datasets?search=datex" 2000
j GB "http://roads.data.tfl.gov.uk/" 1500
