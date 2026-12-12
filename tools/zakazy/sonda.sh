#!/bin/bash
UA='Mozilla/5.0 (X11; Linux x86_64) SkrzydlataNavi'
for h in nap.dgt.es nap-pre.dgt.es; do echo "=== $h"; curl -sL -A "$UA" "https://$h/en/dataset?q=TN-ITS" | grep -oE 'href="/en/dataset/[^"]+"' | sort -u | head; done
for h in nap.dgt.es nap-pre.dgt.es; do for d in $(curl -sL -A "$UA" "https://$h/en/dataset?q=TN-ITS" | grep -oE '/en/dataset/[a-z0-9_-]+' | sort -u | head -4); do echo "--- $h$d"; curl -sL -A "$UA" "https://$h$d" | grep -oE 'https?://[^"< ]+(xml|json|zip|gml|tnits)[^"< ]*' | sort -u | head -5; done; done
U=$(for h in nap.dgt.es nap-pre.dgt.es; do for d in $(curl -sL -A "$UA" "https://$h/en/dataset?q=TN-ITS" | grep -oE '/en/dataset/[a-z0-9_-]+' | sort -u | head -4); do curl -sL -A "$UA" "https://$h$d" | grep -oE 'https?://[^"< ]+' | grep -iE 'tnits|tn-its|datex|xml' | grep -v schema | head -2; done; done | head -1)
echo "URL: $U"; [ -n "$U" ] && curl -sL -A "$UA" -m 120 "$U" | tr -s ' \n' ' ' | head -c 3000
