#!/bin/bash
H='X-Client: SkrzydlataNavi'
A='https://nvdbapiles.atlas.vegvesen.no/vegobjekter/api/v4/vegobjekter'
for t in 591 904; do echo "=== NO $t"; curl -s -H "$H" -H 'Accept: application/json' "$A/$t?antall=2&inkluder=egenskaper,metadata&srid=4326" | jq -c '{n:.metadata, o:[.objekter[]|{id, eg:[.egenskaper[]|{id,navn,verdi,enhet:.enhet.kortnavn}|select(.navn!="Liste av lokasjonsattributt")]}]}' | cut -c1-2500; done
echo "=== NO 591 geometri"; curl -s -H "$H" -H 'Accept: application/json' "$A/591?antall=1&inkluder=geometri,lokasjon&srid=4326" | jq -c '.objekter[0]|{g:(.geometri.wkt[0:120]), lok:(.lokasjon|tostring|.[0:600])}'
echo "=== NO 591 ile"; curl -s -H "$H" -H 'Accept: application/json' "$A/591/statistikk" ; echo
echo "=== NO 904 ile"; curl -s -H "$H" -H 'Accept: application/json' "$A/904/statistikk" ; echo
echo "=== FI digiroad"; curl -sL https://www.digiroad.fi/ | grep -oiE 'href="[^"]*(lataa|download|aineisto|julkaisu|gpkg|zip)[^"]*"' | sort -u | head -30
curl -sL https://ava.vaylapilvi.fi/ava/Tie/Digiroad/ | head -c 1500; echo
echo "=== LU xml"; curl -s https://cita.lu/info_trafic/datex/trafficregulation36 | head -c 3000; echo
echo "=== CY"; curl -sL https://traffic4cyprus.org.cy/ | grep -oiE 'href="[^"]*"' | sort -u | grep -iE 'data|catalog|dataset|regul|restric|api' | head -20
