#!/bin/bash
# Sonda: jak wyglądają oficjalne dane o ograniczeniach (tylko podgląd, nic nie zapisuje)
H='X-Client: SkrzydlataNavi'
echo "=== NO 591 Høydebegrensning"; curl -s -H "$H" -H 'Accept: application/json' "https://nvdbapiles.atlas.vegvesen.no/vegobjekter/api/v4/vegobjekter/591?antall=2&inkluder=egenskaper,geometri,metadata&srid=4326" | head -c 3000; echo
echo "=== NO typy z 'bruksklasse'"; curl -s -H "$H" -H 'Accept: application/json' "https://nvdbapiles.atlas.vegvesen.no/vegobjekttyper?inkluder=minimum" | jq -c '.[] | select(.navn|test("ruksklasse|øyde|ekt|ksellast|lengde|Trafikkregulering";"i")) | {id,navn}' | head -40
echo "=== NL C19"; curl -s "https://data.ndw.nu/api/rest/static-road-data/traffic-signs/v4/current-state?rvvCode=C19" | head -c 2000; echo
echo "=== NL lista"; curl -sI "https://data.ndw.nu/api/rest/static-road-data/traffic-signs/v4/current-state" | head -5
echo "=== LU"; curl -s "https://data.public.lu/api/1/datasets/cita-reglementations-et-restrictions-de-circulation-en-datex-ii/" | jq -c '.resources[] | {title,url,format,filesize}' | head
echo "=== CY"; curl -sL -o /dev/null -w '%{http_code} %{url_effective}\n' https://traffic4cyprus.org.cy/
