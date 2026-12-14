B=https://husaria-zamkniecia.husaria-navi.workers.dev
curl -s "$B/trasa?p=52.2297,21.0122:50.0647,19.945&g=1&d=test" | jq -c '[.sl[]|[.[0],.[1],.[2]]], (.pts|length)'
curl -s "$B/trasa?p=56.80,24.25:58.385,24.497&g=1&hz=1&d=test" | jq -c '{blad, sl, kr, n:(.pts|length)}' | cut -c1-600
curl -s "$B/trasa?p=60.2090,25.1850:61.2690,22.9900&g=1&d=test" | jq -c '{sl, kr, n:(.pts|length)}' | cut -c1-600
