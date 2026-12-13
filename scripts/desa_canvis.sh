#!/usr/bin/env bash
# Desa al repositori els fitxers de dades que hagin canviat (dades/, hidrogen/dades/, normativa/data/).
set -euo pipefail
missatge="${1:-Actualització de dades}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add dades normativa/data hidrogen/dades
if git diff --cached --quiet; then
  echo "Sense canvis."
  exit 0
fi
git commit -q -m "${missatge} · $(TZ=Europe/Madrid date '+%Y-%m-%d %H:%M')"
for i in 1 2 3; do
  if git pull -q --rebase && git push -q; then echo "Canvis desats."; exit 0; fi
  sleep $((i * 5))
done
echo "No s'han pogut desar els canvis." >&2
exit 1
