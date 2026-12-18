#!/usr/bin/env bash
# Ask every question in questions.txt with and without the ontology. Usage: eval.sh <run number>. Skips answers it already has.
cd "$(dirname "$0")" && mkdir -p answers
while IFS='|' read -r id who q; do for arm in with without; do [ -s "answers/$id-$arm-$1.txt" ] || printf '%s\0' "$id|$who|$arm|$1|$q"; done; done < questions.txt |
  xargs -0 -P 5 -n 1 bash -c 'IFS="|" read -r id who arm n q <<< "$0"; ./ask.sh "$who" "$arm" "$q" > "answers/$id-$arm-$n.txt" 2>&1'
