#!/usr/bin/env bash
# Pobiera plik .osm.pbf dla ścieżki Geofabrik (np. europe/germany) do bieżącego katalogu jako europe_germany.osm.pbf.
# Duże kraje z tools/podzial.json pobiera po regionach (4 naraz, na zmianę z dwóch serwerów) i skleja osmium.
# Użycie: pobierz.sh <ścieżka> [kolejność: g = najpierw Geofabrik, f = najpierw openstreetmap.fr]
set -u
SKRYPT=$(dirname "$0")
jeden() {  # $1 ścieżka, $2 plik wyjściowy, $3 g|f
  local G="https://download.geofabrik.de/$1-latest.osm.pbf" F="https://download.openstreetmap.fr/extracts/$1-latest.osm.pbf" F2="https://download.openstreetmap.fr/extracts/$1.osm.pbf"
  # Geofabrik bywa chwilowo niedostępny dla GitHuba (blokada przy wielu połączeniach): cierpliwie, do ok. 15 min
  local KG="curl -sSfL --speed-limit 100000 --speed-time 120 --connect-timeout 30 --retry 10 --retry-delay 90 --retry-all-errors -o $2"
  local K="curl -sSfL --speed-limit 100000 --speed-time 120 --connect-timeout 30 --retry 3 --retry-delay 30 --retry-all-errors -o $2"
  local t0=$(date +%s)
  if [ "${3:-g}" = f ]; then $K "$F" || $K "$F2" || $KG "$G"; else $KG "$G" || $K "$F" || $K "$F2"; fi
  local r=$?; echo "  $1: $(( $(stat -c %s "$2" 2>/dev/null || echo 0) >> 20 )) MB w $(( $(date +%s) - t0 )) s (kod $r)"; return $r
}
export -f jeden
n=$(echo "$1" | tr / _)
CZ=$(python3 -c "import json,sys;print(' '.join(json.load(open('$SKRYPT/podzial.json')).get('$1',[])))" 2>/dev/null)
if [ -z "$CZ" ]; then jeden "$1" "$n.osm.pbf" "${2:-g}"; exit $?; fi
echo "$1: pobieram po regionach"
mkdir -p "czesci_$n"; i=0; : > "czesci_$n/lista"
for c in $CZ; do i=$((i+1)); echo "$c czesci_$n/$(echo $c | tr / _).osm.pbf $([ $((i%2)) = 0 ] && echo f || echo g)" >> "czesci_$n/lista"; done
xargs -P 3 -L 1 bash -c 'jeden "$0" "$1" "$2"' < "czesci_$n/lista" || { echo "nie udało się pobrać części $1"; exit 1; }
osmium merge --overwrite -o "$n.osm.pbf" czesci_$n/*.osm.pbf && rm -rf "czesci_$n" && ls -la "$n.osm.pbf"
