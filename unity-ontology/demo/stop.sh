#!/usr/bin/env bash
# Stop the Larkfield demo and keep its data. ./resume.sh starts it again.
set -euo pipefail
cd "$(dirname "$0")"; source ./env.sh; docker compose stop
