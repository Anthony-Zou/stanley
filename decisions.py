"""Local decision ledger. A preview is never indexed or saved."""
import datetime as dt
import compat
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import time
import uuid
import unicodedata

KEY = secrets.token_bytes(32)
FIELDS = {"topic": 140, "choice": 600, "reason": 1200, "revisit": 600, "quote": 1500}
STATES = {"deferred", "chosen", "rejected", "closed"}


class Conflict(Exception):
    """A newer revision or a manual edit requires reconciliation."""


def _path(root, key):
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError("Invalid decision ID")
    folder = root / "Decisions"
    path = folder / f"Decision-{key}.md"
    if folder.is_symlink() or path.is_symlink():
        raise Conflict("Linked decision notes are unsupported")
    return path


def _content(card):
    result = {}
    for name, limit in FIELDS.items():
        value = card.get(name, "")
        if not isinstance(value, str) or len(value) > limit or len(value.splitlines()) > 1 or "\x00" in value:
            raise ValueError(f"Invalid {name}")
        result[name] = value.strip()
        if not result[name] and name in ("topic", "choice", "reason"):
            raise ValueError(f"Missing {name}")
    if not isinstance(card.get("state"), str) or card["state"] not in STATES:
        raise ValueError("Invalid decision state")
    review_on = card.get("review_on", "")
    if not isinstance(review_on, str):
        raise ValueError("Invalid review date")
    if review_on:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", review_on):
            raise ValueError("Use YYYY-MM-DD for the review date")
        dt.date.fromisoformat(review_on)
        if card["state"] == "closed":
            raise ValueError("Closed decisions cannot have a scheduled review")
        result["review_on"] = review_on
    result["state"] = card["state"]
    return result


def _sign(card):
    return hmac.new(KEY, json.dumps(card, sort_keys=True).encode(), hashlib.sha256).hexdigest()


def _render(items):
    latest = items[-1]
    lines = ["---", "type: stanley-decision", "id: " + latest["id"],
             f"version: {latest['version']}", "---", "# " + latest["topic"], ""]
    for item in reversed(items):
        lines += [f"## v{item['version']} · {item['state']} · {item['confirmed_at']}",
                  f"- Topic: {item['topic']}", f"- Decision: {item['choice']}",
                  f"- Reason: {item['reason']}", f"- Revisit: {item['revisit'] or '—'}",
                  *([f"- Review on: {item['review_on']}"] if item.get("review_on") else []),
                  f"- User-provided excerpt: {item['quote'] or '—'}", ""]
    # A single canonical record is checked against the visible text before writing.
    data = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e")
    return "\n".join(lines) + "\n<!-- stanley-history " + data + " -->\n"


def history(root, key):
    path = _path(root, key)
    if not path.exists():
        return []
    try:
        raw = path.read_text(encoding="utf8")
        data = raw.rsplit("\n<!-- stanley-history ", 1)[1].removesuffix(" -->\n")
        items = json.loads(data)
        if not isinstance(items, list) or not items:
            raise ValueError()
        for i, entry in enumerate(items, 1):
            if entry["id"] != key or entry["version"] != i or not isinstance(entry["confirmed_at"], str):
                raise ValueError()
            _content(entry)
        if raw != _render(items):
            raise ValueError()
        return items
    except (KeyError, IndexError, ValueError, TypeError, AttributeError) as exc:
        raise Conflict(f"Manual changes in {path.name}. Resolve before saving.") from exc


def scan(root):
    """Read on demand so edits and removals are observed across processes."""
    entries, skipped = [], 0
    if (root / "Decisions").is_symlink():
        raise Conflict("Linked decision folder is unsupported")
    for path in (root / "Decisions").glob("Decision-*.md"):
        if re.fullmatch(r"Decision-[0-9a-f]{32}\.md", path.name):
            try:
                versions = history(root, path.stem[9:])
            except (Conflict, OSError):
                skipped += 1
                continue
            if versions:
                entries.append(versions)
    entries.sort(key=lambda versions: versions[-1]["confirmed_at"], reverse=True)
    return entries, skipped


def current(root):
    return [versions[-1] for versions in scan(root)[0]]


def _terms(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def recall(root, query, selected=None):
    """Match current or previous titles, and only return a confirmed current card."""
    if not isinstance(query, str) or len(query) > 500 or not _terms(query):
        raise ValueError("Enter a decision topic (up to 500 characters).")
    q = _terms(query)

    def matches(title):
        t = _terms(title)
        if not t:
            return False
        if re.search(r"[一-鿿]", t):
            return t == q or (min(len(t), len(q)) >= 2 and (t in q or q in t))
        return f" {t} " in f" {q} " or f" {q} " in f" {t} "

    entries, skipped = scan(root)
    candidates = [versions[-1] for versions in entries
                  if any(matches(item["topic"]) for item in versions)]
    if selected is not None:
        candidates = [card for card in candidates if card["id"] == selected]
    if not candidates:
        return dict(status="missing", skipped=skipped)
    if len(candidates) > 1:
        fields = ("id", "topic", "confirmed_at", "version")
        return dict(status="choose", skipped=skipped,
                    options=[{k: item[k] for k in fields} for item in candidates])
    card = candidates[0]
    return dict(status="found", skipped=skipped, card=card,
                source=_path(root, card["id"]).relative_to(root).as_posix())


def draft(root, form):
    card = _content(form)
    version = form.get("version", 0)
    if type(version) is not int or version < 0:
        raise ValueError("Invalid version")
    key = form.get("id", uuid.uuid4().hex)
    if ("id" in form) != (version > 0):
        raise ValueError("Existing decisions require a version")
    if len(history(root, key)) != version:
        raise Conflict("Version changed. Reopen the latest decision.")
    card.update(id=key, version=version + 1, expires=int(time.time()) + 900)
    return {"card": card, "token": _sign(card)}


def confirm(root, preview):
    card = preview.get("card")
    token = preview.get("token")
    if (not isinstance(card, dict) or not isinstance(token, str)
            or not token.isascii() or not hmac.compare_digest(_sign(card), token)):
        raise ValueError("Preview changed. Please preview again.")
    if card["expires"] <= time.time():
        raise Conflict("Preview expired. Please preview again.")
    path = _path(root, card["id"])
    path.parent.mkdir(exist_ok=True, parents=True)
    # Serialise writes from different handler threads and processes.
    lock = (path.parent / ".stanley-decisions.lock").open("a+b")
    try:
        compat.lock(lock)
        items = history(root, card["id"])
        if items and items[-1]["receipt"] == token:
            return items[-1]
        if len(items) + 1 != card["version"]:
            raise Conflict("A newer version exists. Reopen it before reviewing.")
        record = {k: v for k, v in card.items() if k != "expires"}
        record.update(receipt=token, confirmed_at=dt.datetime.now(dt.timezone.utc).isoformat())
        temp = None
        try:
            with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf8", delete=False) as f:
                temp = Path(f.name)
                f.write(_render(items + [record]))
                f.flush()
                os.fsync(f.fileno())
            if history(root, card["id"]) != items:
                raise Conflict("The file changed during save.")
            os.replace(temp, path)
        finally:
            if temp:
                temp.unlink(missing_ok=True)
        return record
    finally:
        lock.close()


def _review_revision(item):
    # Keep receipts and unrecognized fields out of the reflection.
    return dict(_content(item), id=item["id"], version=item["version"],
                confirmed_at=item["confirmed_at"])


def _review_preview(items):
    if not items:
        raise ValueError("No confirmed decision to review")
    return {
        "original": _review_revision(items[0]),
        "questions": {
            "reasoning": "What supported the original choice, and what was uncertain?",
            "alternative": "What other explanation could you have tested then?",
        },
    }


def begin_review(root, key):
    """Read the local ledger but show only the first confirmed version."""
    return _review_preview(history(root, key))


def finish_review(root, key, preview, reasoning, alternative):
    """Compare a local reflection with later edits, which do not prove an outcome.

    The caller retains the preview between steps. Neither step saves a decision
    or sends content to a provider.
    """
    for answer in (reasoning, alternative):
        if not isinstance(answer, str) or not answer.strip() or len(answer) > FIELDS["reason"]:
            raise ValueError("Provide both reflections in 1 to 1200 characters each")
    items = history(root, key)
    current_preview = _review_preview(items)
    if current_preview != preview:
        raise Conflict("The original decision changed. Restart the review.")
    return {
        "original": current_preview["original"],
        "reflection": {"reasoning": reasoning.strip(), "alternative": alternative.strip()},
        "later_revisions": [_review_revision(item) for item in items[1:]],
        "question": "What independent evidence would confirm or contradict your reasoning?",
    }
