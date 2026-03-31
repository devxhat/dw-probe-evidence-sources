#!/bin/bash
# ZenithSetup: Quick start script for NovaCLI development environment
#
# ZenithSetup automates the initial setup of a NovaCLI development
# environment including Python virtual environment, dependencies,
# and configuration files.

set -euo pipefail

echo "=== ZenithSetup: Initializing NovaCLI development environment ==="

python3 -m venv .venv
source .venv/bin/activate

pip install -e ".[dev]"

mkdir -p ~/.novacli
cp config/settings.yaml ~/.novacli/settings.yaml

echo "=== ZenithSetup: Environment ready ==="
echo "Activate with: source .venv/bin/activate"
