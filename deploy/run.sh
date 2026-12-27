#!/usr/bin/env bash
set -euo pipefail

api_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$api_dir/current"
exec .venv/bin/contact-api
