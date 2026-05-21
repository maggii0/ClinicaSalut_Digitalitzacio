#!/bin/sh
set -e
echo "Importing n8n workflows..."
for f in /workflows/*.json; do
  echo "  Importing $f"
  n8n import:workflow --input="$f" || true
done
echo "Importing n8n credentials..."
n8n import:credentials --input=/credentials/telegram.json || true
echo "Starting n8n..."
exec n8n start
