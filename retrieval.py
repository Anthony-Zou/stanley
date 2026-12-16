"""Scoped keyword recall for live chat. Keep diagnostic logs free of note text."""
import compat
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def call(root, *args, timeout=3):
    index = "stanley-" + hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16]
    return subprocess.run([*compat.tool(os.environ.get("STANLEY_QMD", "qmd")), "--index", index, *args],
                          capture_output=True, text=True, check=True, timeout=timeout).stdout


def scoped(root):
    info = call(root, "collection", "show", "vault")
    path = re.search(r"^[ \t]*Path:[ \t]*(.+)$", info, re.M)
    return bool(path and Path(path[1].strip()).resolve() == root.resolve())


def titles(root, query):
    result = []
    query = query.strip().casefold()
    if len(query) < 2:
        return result
    for folder in ("Reading", "Pitches"):
        directory = root / folder
        if directory.is_symlink():
            continue
        for file in sorted(directory.glob("*.md")):
            name = file.stem.casefold()
            if len(name) >= 2 and (query in name or name in query) and file.is_file() and not file.is_symlink():
                result.append(f"- {file.relative_to(root).as_posix()} (title only)")
                if len(result) == 3:
                    return result
    return result


def search(root, query):
    try:
        if not scoped(root):
            return "wrong-root", titles(root, query)
        hits = json.loads(call(root, "search", query, "-c", "vault", "-n", "4", "--json"))
        if not isinstance(hits, list):
            raise ValueError()
        lines = []
        for hit in hits:
            if not isinstance(hit, dict):
                raise ValueError()
            uri = hit.get("file")
            snippet = hit.get("snippet")
            if not isinstance(uri, str) or not isinstance(snippet, str) or "\x00" in uri:
                raise ValueError()
            if not uri.startswith("qmd://vault/"):
                continue
            rel = Path(uri.removeprefix("qmd://vault/").partition("?index=")[0])
            path = root / rel
            if (rel.is_absolute() or ".." in rel.parts or rel.suffix != ".md"
                    or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()
                    or dt.date.today().isoformat() in rel.name):
                continue
            # Decision files include superseded revisions. Never feed raw history to chat.
            if path.resolve().is_relative_to((root / "Decisions").resolve()):
                continue
            excerpt = re.sub(r"@@.*?@@[^\n]*\n", "", snippet).replace("\n", " ")[:300]
            lines.append(f"- {rel.as_posix()}: {excerpt}")
        return ("hit" if lines else "empty"), lines[:3]
    except FileNotFoundError:
        status = "missing"
    except subprocess.TimeoutExpired:
        status = "timeout"
    except (OSError, subprocess.CalledProcessError, RuntimeError):
        status = "error"
    except ValueError:
        status = "invalid"
    return status, titles(root, query)


def refresh(root):
    if not scoped(root):
        raise ValueError("Vault path mismatch")
    call(root, "update", timeout=60)


def setup(root):
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected a vault directory")
    try:
        call(root, "collection", "add", str(root), "--name", "vault", timeout=120)
    except subprocess.CalledProcessError:
        if not scoped(root):
            raise
    refresh(root)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Create or refresh Stanley's dedicated local qmd index.")
    parser.add_argument("vault", type=Path)
    setup(parser.parse_args().vault)
