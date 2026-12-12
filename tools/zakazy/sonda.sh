#!/bin/bash
for d in bridges tunnels tnits overhead_traffic_signs; do echo "=== CY $d"; curl -sL -m 60 "https://www.traffic4cyprus.org.cy/api/3/action/package_show?id=$d" | jq -c '.result|{license_id, res:[.resources[]|{name,format,url}]}' | head -c 1500; echo; done
U=$(curl -sL "https://www.traffic4cyprus.org.cy/api/3/action/package_show?id=bridges" | jq -r '[.result.resources[]|select(.format|test("json|JSON|csv|CSV"))][0].url'); echo "CY bridges url $U"; curl -sL -m 60 "$U" | head -c 1500; echo
echo "=== BE"; curl -sL "https://www.transportdata.be/api/3/action/package_show?id=tn-its" | jq -c '.result.resources[]|{name,url,format}'
echo "=== GB"; curl -s "https://s3-eu-west-1.amazonaws.com/roads.data.tfl.gov.uk/?list-type=2&delimiter=/&prefix=" | grep -oE '<Prefix>[^<]*</Prefix>|<Key>[^<]*</Key>' | head -40
curl -s "https://s3-eu-west-1.amazonaws.com/roads.data.tfl.gov.uk/?list-type=2&prefix=Bridges" | grep -oE '<Key>[^<]*</Key>' | head
