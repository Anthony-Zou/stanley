#!/usr/bin/env python3
"""Check a vault against the Stanley Vault Format (docs/spec/). Stdlib only.

  python3 tools/check_vault.py [VAULT]          # default: $STANLEY_VAULT_DIR or ~/Documents/Stanley Vault
  python3 tools/check_vault.py VAULT --json     # machine-readable report

Errors break the format (a plugin or Stanley itself may misread the note). Warnings are allowed by the
spec but worth a look. Exit code 1 if there is any error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SPEC_DIR = Path(__file__).resolve().parent.parent / "docs" / "spec" / "v0.1"
SCHEMAS = SPEC_DIR / "schemas"

# frontmatter `type` -> schema file
TYPES = {
    "stanley-daily": "daily", "stanley-day-index": "day-summary", "reading": "reading",
    "reading-source": "reading-source", "reading-spoken": "spoken-notes", "one-pager": "one-pager",
    "persona": "persona", "persona-memory": "persona-memory", "pitch-practice": "practice-card",
    "stanley-practice": "speaking", "person": None, "index": None,
}

# line grammar (docs/spec/v0.1/vault.md)
STAMP = r"\*\*\d{4}-\d\d-\d\d \d\d:\d\d\*\*"
# legacy markers (Stanley before the English release) are accepted: see vault.md "Legacy markers"
TAKE = re.compile(rf"^- {STAMP} · (My take: |My question: |我的判断：|我的问题：).+?( \(\[\[\d{{4}}-\d\d-\d\d\]\]\))?$")
PANEL = re.compile(rf"^- {STAMP} · (Panel · \S+?: |智库·\S+?：).+$")
DISCUSSED = re.compile(r"^<!-- discussed \d{4}-\d\d-\d\d \d\d:\d\d -->$")
DONE = re.compile(r"^\*\*(Done reading|Practice|读完了|练习)\*\* \d{4}-\d\d-\d\d \d\d:\d\d( · [^→]+)? → \[\[[^\]]+\]\]$")
LEGACY = re.compile(r"^- \*\*[^*]+\*\* · (我的判断|我的问题|智库·)|^\*\*(读完了|练习)\*\* |^## 我的判断与讨论", re.M)
ENTRY = re.compile(r"^#### \d\d:\d\d:\d\d · \[\[[^\]]+\]\]( 🎙| 🔊)?$")
ONEPAGER_H2 = ["What is changing in this industry", "What it means for our customers or business",
               "One small idea to try", "Still to verify"]
SPOKEN_H3 = ["Summary", "Report contents", "My takes", "To verify"]


# ------------------------------------------------------------------ frontmatter ----
def _scalar(v: str):
    v = v.strip()
    if v == "":
        return None
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [] if not inner else [_scalar(x) for x in re.findall(r'"[^"]*"|[^,]+', inner)]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v


def frontmatter(text: str) -> tuple[dict | None, str, list[str]]:
    """The flat YAML subset the spec allows: `key: value`, inline [lists], quoted strings."""
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None, text, []
    meta, problems = {}, []
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        km = re.match(r"^([A-Za-z_][\w-]*):(.*)$", line)
        if not km:
            problems.append(f"frontmatter line is not flat `key: value`: {line[:60]!r}")
            continue
        meta[km.group(1)] = _scalar(km.group(2))
    return meta, m.group(2), problems


# ------------------------------------------------------------------ tiny JSON Schema subset ----
_PY = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict,
       "null": type(None)}


def validate(value, schema: dict, path: str = "") -> list[str]:
    errs = []
    t = schema.get("type")
    if t:
        ts = t if isinstance(t, list) else [t]
        ok = any(isinstance(value, _PY[x]) and not (x in ("integer", "number") and isinstance(value, bool)) for x in ts)
        if not ok:
            return [f"{path or 'value'}: expected {t}, got {type(value).__name__} ({value!r})"[:160]]
    if "const" in schema and value != schema["const"]:
        errs.append(f"{path}: must be {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: must be one of {schema['enum']}, got {value!r}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{path}: {value!r} does not match {schema['pattern']}")
        if len(value) < schema.get("minLength", 0):
            errs.append(f"{path}: must not be empty")
    if isinstance(value, (int, float)) and "minimum" in schema and value < schema["minimum"]:
        errs.append(f"{path}: must be ≥ {schema['minimum']}")
    if isinstance(value, list):
        for i, x in enumerate(value):
            errs += validate(x, schema.get("items", {}), f"{path}[{i}]")
        if "contains" in schema and not any(not validate(x, schema["contains"]) for x in value):
            errs.append(f"{path}: must contain {schema['contains'].get('const', schema['contains'])!r}")
    for sub in schema.get("allOf", []):
        errs += validate(value, sub, path)
    if isinstance(value, dict):
        for k in schema.get("required", []):
            if k not in value or value[k] is None:
                errs.append(f"missing required `{k}`")
        for k, sub in schema.get("properties", {}).items():
            if k in value and value[k] is not None:
                errs += validate(value[k], sub, k)
    return errs


_schema_cache: dict[str, dict] = {}


def schema(name: str) -> dict:
    if name not in _schema_cache:
        _schema_cache[name] = json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))
    return _schema_cache[name]


# ------------------------------------------------------------------ per-type body checks ----
def body_reading(body: str) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    for line in body.splitlines():
        if line.startswith("- **") and not (TAKE.match(line) or PANEL.match(line)):
            if re.match(r"^- \*\*[^*]*\*\* · (My take|My question|Panel|我的判断|我的问题|智库)", line):
                errs.append(f"malformed take / question / panel line: {line[:80]!r}")
            else:  # the reader may write anything by hand; it is just not machine-read
                warns.append(f"hand-written line, not read as a take: {line[:60]!r}")
        elif line.startswith("<!--") and not DISCUSSED.match(line):
            warns.append(f"unknown comment marker: {line[:60]!r}")
        elif line.startswith("**") and not DONE.match(line):
            warns.append(f"unknown bold marker line: {line[:60]!r}")
    if "## My takes and discussion" not in body and "## 我的判断与讨论" not in body:
        warns.append("no `## My takes and discussion` heading")
    if LEGACY.search(body):
        warns.append("uses legacy Chinese markers (read fine; new lines are written in English)")
    return errs, warns


def body_onepager(body: str) -> tuple[list[str], list[str]]:
    h2 = re.findall(r"^## (.+)$", body, re.M)
    if len(h2) != len(ONEPAGER_H2):
        return [f"a one-pager has exactly {len(ONEPAGER_H2)} `##` sections, got {len(h2)}: {h2}"], []
    if h2 != ONEPAGER_H2:  # allowed: headings translated into the note's language
        return [], [f"headings differ from {ONEPAGER_H2} (fine if translated): {h2}"]
    return [], []


def body_spoken(body: str) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    days = re.split(r"^## (\d{4}-\d\d-\d\d)\s*$", body, flags=re.M)
    if len(days) < 3:
        return ["no `## YYYY-MM-DD` day section"], []
    for day, sec in zip(days[1::2], days[2::2]):
        h3 = re.findall(r"^### (.+)$", sec, re.M)
        if len(h3) != len(SPOKEN_H3):
            errs.append(f"{day}: a day has exactly {len(SPOKEN_H3)} `###` sections, got {len(h3)}: {h3}")
        elif h3 != SPOKEN_H3:
            warns.append(f"{day}: sections differ from {SPOKEN_H3} (fine if translated): {h3}")
    return errs, warns


def body_daily(body: str) -> tuple[list[str], list[str]]:
    errs = [f"malformed entry header: {l[:60]!r}" for l in body.splitlines()
            if l.startswith("#### ") and not ENTRY.match(l)]
    return errs, []


BODY = {"reading": body_reading, "one-pager": body_onepager, "reading-spoken": body_spoken,
        "stanley-daily": body_daily}


# ------------------------------------------------------------------ vault walk ----
def check(vault: Path) -> dict:
    report = {"vault": str(vault), "notes": 0, "errors": [], "warnings": [], "types": {}}

    def err(f, m): report["errors"].append(f"{f.relative_to(vault)}: {m}")
    def warn(f, m): report["warnings"].append(f"{f.relative_to(vault)}: {m}")

    marker = vault / ".stanley" / "vault.json"
    if marker.exists():
        try:
            for e in validate(json.loads(marker.read_text()), schema("vault-marker")):
                err(marker, e)
        except json.JSONDecodeError as e:
            err(marker, f"not JSON: {e}")
    else:
        report["warnings"].append(".stanley/vault.json: missing (Stanley writes it on its next start)")

    for d in ("Daily", "Reading", "Personas", "People"):
        if not (vault / d).is_dir():
            report["warnings"].append(f"{d}/: folder missing")

    for f in sorted(vault.rglob("*.md")):
        rel = f.relative_to(vault)
        if any(p.startswith(".") for p in rel.parts) or rel.parts[0] in ("audio", "recordings"):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        meta, body, problems = frontmatter(text)
        if meta is None:
            continue  # notes without frontmatter are the user's own; the format leaves them alone
        report["notes"] += 1
        for p in problems:
            (err if rel.parts[0] == "Personas" else warn)(f, p)
        t = meta.get("type")
        report["types"][t] = report["types"].get(t, 0) + 1
        if t not in TYPES:
            if not (isinstance(t, str) and t.startswith("x-")):
                warn(f, f"unknown type {t!r} (plugins must use `x-<plugin>-<name>`)")
            continue
        if TYPES[t]:
            for e in validate(meta, schema(TYPES[t])):
                err(f, e)
        if t in BODY:
            es, ws = BODY[t](body)
            for e in es: err(f, e)
            for w in ws: warn(f, w)
        # placement and naming
        if t == "persona":
            if rel.parts[0] != "Personas" or f.name != "persona.md":
                err(f, "persona notes live at Personas/<Name>/persona.md")
            elif meta.get("name") and meta["name"] != f.parent.name:
                warn(f, f"name {meta['name']!r} differs from folder {f.parent.name!r}")
        if t in ("reading-spoken", "one-pager"):
            main = f.parent / (f.stem.split(" · ")[0] + ".md")
            if not main.exists():
                warn(f, f"no main reading note {main.name!r} next to it")
        if t == "stanley-daily" and not re.fullmatch(r"\d{4}-\d\d-\d\d\.md", f.name):
            err(f, "daily notes are named YYYY-MM-DD.md")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("vault", nargs="?", default=os.environ.get(
        "STANLEY_VAULT_DIR", str(Path.home() / "Documents/Stanley Vault")))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    vault = Path(a.vault).expanduser()
    if not vault.is_dir():
        print(f"not a folder: {vault}", file=sys.stderr)
        return 2
    r = check(vault)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(f"Stanley Vault Format v0.1 · {vault}\n{r['notes']} notes with frontmatter · "
              + ", ".join(f"{k}: {v}" for k, v in sorted(r["types"].items(), key=lambda kv: str(kv[0]))))
        for e in r["errors"]:
            print("  ✗", e)
        for w in r["warnings"]:
            print("  !", w)
        print(f"{len(r['errors'])} errors, {len(r['warnings'])} warnings")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
