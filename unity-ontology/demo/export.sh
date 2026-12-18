#!/usr/bin/env bash
# Export the ontology to larkfield.ttl, in Turtle.
set -euo pipefail
cd "$(dirname "$0")"; source ./env.sh
UC_TOKEN="$(docker compose exec -T server bin/uc-admin-token)" ./run.sh export.py larkfield.ttl
