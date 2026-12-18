#!/usr/bin/env bash
# Start the Larkfield demo again after ./stop.sh, with its data.
set -euo pipefail
cd "$(dirname "$0")"; source ./env.sh; docker compose up -d --wait
