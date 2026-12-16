#!/bin/sh
# Optional real-engine smoke check using synthetic vaults.
set -eu
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
env -i PATH="$PATH" HOME="$scratch" XDG_CONFIG_HOME="$scratch/config" XDG_CACHE_HOME="$scratch/cache" \
    "${PYTHON:-python3}" -B - <<'PY'
from pathlib import Path
import retrieval as r
a, b = (Path.home() / name for name in ("A", "B"))
for root, marker in [(a, "alpha"), (b, "bravo")]:
    root.mkdir()
    (root / "Test File.md").write_text("# Test\nrecall " + marker)
    r.setup(root)
r.setup(a)
for root, expected, other in [(a, "alpha", "bravo"), (b, "bravo", "alpha")]:
    status, lines = r.search(root, "recall")
    assert status == "hit" and expected in str(lines) and other not in str(lines), (status, lines)
    assert r.search(root, "absentxyz") == ("empty", [])
print("PASS: two isolated qmd indexes, repeat setup, correct hits, no cross-vault matches, no-match queries")
PY
