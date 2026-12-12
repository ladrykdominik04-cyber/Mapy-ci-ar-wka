#!/bin/bash
echo "=== FI funet"; curl -sL https://mirrors.nic.funet.fi/index/geodata/vayla/digiroad/ | grep -oE 'href="[^"]+"' | tail -15
curl -sL https://mirrors.nic.funet.fi/index/geodata/vayla/digiroad/2025/ | grep -oE 'href="[^"]+"' | head -30
curl -sL https://mirrors.nic.funet.fi/index/geodata/vayla/digiroad/2026/ | grep -oE 'href="[^"]+"' | head -30
echo "=== FI digiroad.fi"; curl -sL -o /dev/null -w '%{http_code} %{url_effective}\n' https://www.digiroad.fi/
curl -sL https://www.digiroad.fi/ | grep -oE 'href="[^"]+"' | grep -iE 'lataa|aineisto|download|julkaisu|zip|gpkg|ava\.' | head -20
echo "=== SE lastkajen"; curl -s -o - -w '\n%{http_code}\n' "https://lastkajen.trafikverket.se/api/DataPackage/GetDataPackages" | head -c 1500
curl -s -o - -w '\n%{http_code}\n' "https://lastkajen.trafikverket.se/api/DataPackage/GetPublishedDataPackages" | head -c 1500
