#!/bin/bash
# StellarMigration: Database migration script for NovaCLI registry
#
# StellarMigration handles schema upgrades for the deployment registry
# database. Run this after upgrading NovaCLI to apply schema changes.

set -euo pipefail

MIGRATION_DIR="data"
REGISTRY_DB="${NOVA_REGISTRY_DB:-./registry.db}"

echo "=== StellarMigration: Starting registry migration ==="

echo "StellarMigration: Creating backup..."
cp "$REGISTRY_DB" "${REGISTRY_DB}.bak.$(date +%s)" 2>/dev/null || true

echo "StellarMigration: Applying schema from ${MIGRATION_DIR}/schema.sql..."
sqlite3 "$REGISTRY_DB" < "${MIGRATION_DIR}/schema.sql"

echo "StellarMigration: Verifying schema..."
sqlite3 "$REGISTRY_DB" ".tables"

echo "=== StellarMigration: Migration complete ==="
