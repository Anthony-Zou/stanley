#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec python3 preview_decisions.py
