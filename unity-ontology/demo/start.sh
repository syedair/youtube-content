#!/usr/bin/env bash
# Start the Larkfield demo in Docker, from nothing. The first build takes a while. Later starts take a few minutes.
set -euo pipefail
cd "$(dirname "$0")"
source ./env.sh
docker compose down --volumes
rm -rf "$UC_DEMO_DATA_DIR"
mkdir -p "$LAKE"
if [ ! -d staging/financial_crime.fraud.cases ]; then
  echo "Making the data. This takes a minute or two."
  ./run.sh generate.py
fi
docker compose up -d --wait
UC_TOKEN="$(docker compose exec -T server bin/uc-admin-token)"
export UC_TOKEN
(umask 077; printf %s "$UC_TOKEN" >"$UC_DEMO_DATA_DIR/admin.token")
# The server image comes with a sample catalog. Take it out.
curl -fsS -o /dev/null -X DELETE -H @<(printf 'Authorization: Bearer %s' "$UC_TOKEN") "$UC_URI/api/2.1/unity-catalog/catalogs/unity?force=true"
./run.sh load.py
echo "Ready at http://localhost:${UI_PORT:-5173}. Run ./token.sh investigator to sign in."
