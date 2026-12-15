#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-all}" in
  offline) set -- 'test_memory*.py' 'test_vault_format.py' 'test_dev_loop.py' ;;
  all) set -- tests/test_*.py ;;
  *) echo "Usage: scripts/check.sh [offline|all]" >&2; exit 2 ;;
esac
test -f tests/test_memory_summary.py
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/home" "$scratch/vault" "$scratch/state"
for pattern do
  pattern=${pattern##*/}
  env -i HOME="$scratch/home" PATH="$PATH" LANG=C PYTHONUTF8=1 \
    STANLEY_VAULT_DIR="$scratch/vault" STANLEY_STATE_DIR="$scratch/state" \
    "${PYTHON:-python3}" -B -m unittest discover -v -s tests -p "$pattern"
done
