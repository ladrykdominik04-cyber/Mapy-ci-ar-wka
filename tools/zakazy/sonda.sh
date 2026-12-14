B=https://husaria-zamkniecia.husaria-navi.workers.dev
curl -s "$B/trasa?p=52.2297,21.0122:50.0647,19.945&g=1&d=test" | jq -c 'del(.pts)|.man=(.man|length?)|.sl=(.sl|length? // .sl)' | cut -c1-900
EOF_ONLY=1
