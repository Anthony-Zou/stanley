"""NOTES mode, reading a report: import its text, let the panel add to your judgments, and turn
the whole session into a one-page note when you're done.

Flow
  1. Set what you're reading (title + link / file path, or drop a PDF on the page).
     The text is extracted into Reading/_sources/<title>.md, so Stanley knows what the report says.
  2. Read. After a section, say one or two sentences of your own judgment. Each one is logged in
     Reading/<title>.md as "My take".
  3. Optional: "Ask the panel" asks the panel to build on your latest judgments, using the parts of the
     report that match them. Their lines are logged in the same note, marked as the panel's.
  4. "Done reading" makes Reading/<title> · One-pager.md with one Haiku call: what is changing in the industry,
     what it means for your customers or business, one small idea to try, and what to verify.
     Your own judgments are the backbone (quoted); the panel is secondary; claims that are in
     neither your words nor the report are marked (to verify).
"""
from __future__ import annotations

import datetime as dt
import html
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import stanley as S

SOURCES = S.READING / "_sources"
MAX_CHARS = 400_000          # keep at most this much report text
PROMPT_CHARS = 24_000        # report text sent with "Done reading"
# Line grammar: docs/spec/v0.1/vault.md. The Chinese markers are what Stanley wrote before 0.1 went English
# (我的判断 = My take, 智库·X = Panel · X); they are still read so older vaults keep working.
JUDGMENT = re.compile(r"^- \*\*(\d{4}-\d\d-\d\d \d\d:\d\d)\*\* · (?:My take: |我的判断：)(.+?)(?: \(\[\[[^\]]+\]\]\))?$", re.M)
PANEL_LINE = re.compile(r"^- \*\*(\d{4}-\d\d-\d\d \d\d:\d\d)\*\* · (?:Panel · |智库·)(\S+?)(?:: |：)(.+)$", re.M)
DISCUSSED = re.compile(r"^<!-- discussed (\d{4}-\d\d-\d\d \d\d:\d\d) -->$", re.M)


# ------------------------------------------------------------------ import ----
def _pdf_text(path: Path) -> str:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext is missing: install poppler (Mac: brew install poppler; "
                           "Windows: winget install oschwartz10612.Poppler)")
    r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("pdftotext failed: " + r.stderr.decode(errors="ignore")[-200:])
    return r.stdout.decode("utf-8", errors="ignore")


def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def _html_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<(br|/p|/div|/h\d|/li|/tr)\b[^>]*>", "\n", raw)
    return html.unescape(re.sub(r"<[^>]+>", " ", raw))


def _tidy(text: str) -> str:
    text = text.replace("\f", "\n")
    lines = [re.sub(r"[ \t\u3000]+", " ", l).strip() for l in text.splitlines()]
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return out[:MAX_CHARS]


def extract(source: str) -> str:
    """Text of a report from a URL or a local file (PDF, HTML, Word, Markdown, text)."""
    src = source.strip()
    if src.startswith(("http://", "https://")):
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 (Stanley reader)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data, ctype = r.read(), r.headers.get("Content-Type", "")
        if "pdf" in ctype or data[:5] == b"%PDF-":
            with tempfile.TemporaryDirectory() as td:  # (Windows can't reopen a NamedTemporaryFile)
                f = Path(td) / "report.pdf"
                f.write_bytes(data)
                return _tidy(_pdf_text(f))
        charset = re.search(r"charset=([\w-]+)", ctype)
        return _tidy(_html_text(data.decode(charset.group(1) if charset else "utf-8", errors="ignore")))
    p = Path(src).expanduser()
    if not p.is_file():
        raise FileNotFoundError(src)
    suf = p.suffix.lower()
    if suf == ".pdf":
        return _tidy(_pdf_text(p))
    if suf in (".html", ".htm"):
        return _tidy(_html_text(p.read_text(errors="ignore")))
    if suf == ".docx" and not shutil.which("textutil"):  # Windows / Linux: read the Word XML directly
        return _tidy(_docx_text(p))
    if suf in (".docx", ".doc", ".rtf", ".pages", ".odt"):
        if not shutil.which("textutil"):
            raise RuntimeError(f"{suf} files can be read on a Mac only; save it as .docx or PDF")
        r = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(p)], capture_output=True, timeout=120)
        return _tidy(r.stdout.decode("utf-8", errors="ignore"))
    return _tidy(p.read_text(errors="ignore"))


def source_file(title: str) -> Path:
    return SOURCES / f"{S.safe_name(title)}.md"


def save_upload(title: str, filename: str, data: bytes) -> Path:
    """A file dropped on the page: kept next to the extracted text."""
    SOURCES.mkdir(parents=True, exist_ok=True)
    suffix = Path(filename).suffix.lower() or ".pdf"
    f = SOURCES / f"{S.safe_name(title)}{suffix}"
    f.write_bytes(data)
    return f


def import_text(title: str, source: str) -> int:
    """Extract the report into Reading/_sources/<title>.md; returns its length in characters."""
    text = extract(source)
    if len(text) < 200:
        raise RuntimeError("No text found (a scanned PDF, or a page that needs a login?)")
    SOURCES.mkdir(parents=True, exist_ok=True)
    source_file(title).write_text(
        f"---\ntype: reading-source\ntags: [stanley, reading]\nsource: \"{source}\"\n"
        f"imported: {dt.datetime.now().isoformat(timespec='minutes')}\nchars: {len(text)}\n---\n\n{text}\n",
        encoding="utf-8")
    S.emit("source.imported", note=str(source_file(title)), title=title, source=source, chars=len(text))
    return len(text)


def spoken_file(title: str) -> Path:
    """What you read out loud about this report, organized by "Sort my day" (topics.py)."""
    return S.READING / f"{S.safe_name(title)} · Spoken notes.md"


def report_text(title: str) -> str:
    """The report's text: the imported original if there is one, plus what you read out loud."""
    parts = []
    for f in (source_file(title), spoken_file(title)):
        if f.exists():
            parts.append(f.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip())
    return "\n\n".join(parts)


def status() -> dict:
    """What the page shows on the reading card."""
    r = S.reading()
    if not r.get("title"):
        return {}
    note = S.READING / f"{S.safe_name(r['title'])}.md"
    body = note.read_text(encoding="utf-8") if note.exists() else ""
    one = onepager_file(r["title"])
    return {"chars": len(report_text(r["title"])), "judgments": len(JUDGMENT.findall(body)),
            "panel": len(PANEL_LINE.findall(body)), "onepager": str(one) if one.exists() else None}


# ------------------------------------------------------------------ excerpts ----
def _bigrams(s: str) -> set[str]:
    s = re.sub(r"\s+", "", s.lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def excerpts(text: str, query: str, k: int = 4, size: int = 900) -> list[str]:
    """The k passages of the report that share the most character pairs with query (no model needed;
    works for Chinese and English alike)."""
    paras, cur = [], ""
    for block in re.split(r"\n\s*\n", text):
        if len(cur) + len(block) > size and cur:
            paras.append(cur); cur = ""
        cur += block.strip() + "\n"
    if cur.strip():
        paras.append(cur)
    q = _bigrams(query)
    scored = sorted(range(len(paras)), key=lambda i: -len(q & _bigrams(paras[i])))[:k]
    return [paras[i].strip() for i in sorted(scored)]


# ------------------------------------------------------------------ your words vs. the report ----
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+|(?<=[。！？])")
LABEL = re.compile(r"^\s*(\d+)\s*[|｜:：]\s*(SOURCE|TAKE|QUESTION|OTHER)", re.M | re.I)
CLASSIFY = """{user} is reading a report. Most of the time they read the report out loud word for word, and now
and then they add words of their own. Below is the speech-to-text transcript, split into numbered sentences.
Give each sentence one label:

SOURCE: the report's own text read out loud; or {user} restating, paraphrasing or explaining the report,
  describing its charts, lists or steps (e.g. "So there are two kinds of bar…", "So for low commercial fit there is…").
TAKE: {user}'s own opinion, something the report would not say. E.g. judging the report ("this is
  interesting / I don't agree"), linking it to their own company, customers or product ("for us…",
  "maybe we can build…"), their own conclusion ("I think…").
QUESTION: a question {user} raises (to Stanley or to themselves).
OTHER: spoken transitions, slips and noise, e.g. "next point", "okay let's continue", "sorry", "let's conclude".

Rules:
- Report text itself often uses we / our / you / I ("We recommend…", "In our experience…"): that is the
  author speaking, label it SOURCE.
- A sentence starting with So / Okay is not a take by itself; restating the report is still SOURCE.
- When unsure, label SOURCE. Better to miss a take than to label report text as a take.
- Sentences may be in English, Chinese or a mix.

{lines}

Output one line per sentence as "number|LABEL" and nothing else."""


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for piece in SENT_SPLIT.split(text.strip()):
        piece = piece.strip()
        if not piece:
            continue
        if out and len(re.sub(r"\W", "", piece)) < 6:  # "Next." "Okay," glued to its neighbour
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def classify(texts: list[str], chunk: int = 80) -> list[list[tuple[str, str]]]:
    """For each text: [(sentence, label)], label in SOURCE / TAKE / QUESTION / OTHER. Unlabelled = SOURCE."""
    flat = [(i, s) for i, t in enumerate(texts) for s in sentences(t)]
    labels: dict[int, str] = {}

    def run(start: int) -> None:
        part = flat[start:start + chunk]
        lines = "\n".join(f"{start + k + 1}. {s}" for k, (_, s) in enumerate(part))
        try:
            out = S.llm(CLASSIFY.format(user=S.CFG["user"], lines=lines),
                        "Output only the labels, in the requested format.", kind="classify")
            labels.update({int(n) - 1: lab.upper() for n, lab in LABEL.findall(out)})
        except Exception as e:  # unlabelled sentences count as the report: never a false "My take"
            print("classify failed:", e)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(run, range(0, len(flat), chunk)))
    res: list[list[tuple[str, str]]] = [[] for _ in texts]
    for k, (i, s) in enumerate(flat):
        res[i].append((s, labels.get(k, "SOURCE")))
    return res


def log_spoken(text: str, when, title: str) -> int:
    """After a spoken note: keep only your own remarks as "My take" / "My question" in the reading note."""
    n = 0
    for s, lab in classify([text])[0]:
        if lab in ("TAKE", "QUESTION"):
            n += S.add_judgment(title, s, when, "My take" if lab == "TAKE" else "My question")
    return n


# ------------------------------------------------------------------ judgments & panel ----
def note_path() -> Path | None:
    r = S.reading()
    return S.READING / f"{S.safe_name(r['title'])}.md" if r.get("title") else None


def judgments(body: str, since: str = "") -> list[str]:
    return [t.strip() for ts, t in JUDGMENT.findall(body) if ts > since]


def discuss_prompt() -> str:
    """The panel's turn: your judgments since the last discussion + matching report passages."""
    f = note_path()
    if not f or not f.exists():
        raise RuntimeError("First set what you are reading in ⚙ → Chat")
    body = f.read_text(encoding="utf-8")
    last = (DISCUSSED.findall(body) or [""])[-1]
    js = judgments(body, last) or judgments(body)[-3:]
    if not js:
        raise RuntimeError("No takes yet: after a section, say a sentence or two of your own view")
    title = S.reading()["title"]
    ex = excerpts(report_text(title), " ".join(js), k=3, size=700)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(f"\n<!-- discussed {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} -->\n")
    return (f"I'm reading “{title}”. After the part I just read, my take is:\n"
            + "\n".join(f"- {j}" for j in js)
            + ("\n\nRelated passages from the report:\n" + "\n---\n".join(ex) if ex else "")
            + "\n\nEach of you, add a sentence or two from where you stand: what I'm missing, where this "
              "could go, and which claims need checking.")


def log_panel(lines: list[tuple[str, str]]) -> None:
    f = note_path()
    if not f or not lines:
        return
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(f, "a", encoding="utf-8") as fh:
        for label, text in lines:
            fh.write(f"- **{now}** · Panel · {label}: {text.strip()}\n")
    S.emit("panel.logged", note=str(f), title=S.reading().get("title", ""),
           lines=[{"label": label, "text": text.strip()} for label, text in lines])


# ------------------------------------------------------------------ one-pager ----
def onepager_file(title: str) -> Path:
    return S.READING / f"{S.safe_name(title)} · One-pager.md"


SYSTEM = ("You help {user} turn a session of reading a research report into a one-pager. It is {user}'s own "
          "thinking and will be shown to a manager or colleagues, so {user}'s takes are the backbone. Be clear, "
          "specific and restrained; no filler or clichés.")

PROMPT = """Report: “{title}”{source}

{user}'s takes while reading (in order; this is the backbone):
{judgments}

What the panel added (secondary; use only what is valuable):
{panel}

Report text (excerpts):
<<<
{report}
>>>

Write the one-pager in Markdown with only these four level-2 headings, 2-4 bullets each, under 400 words:
## What is changing in this industry
## What it means for our customers or business
## One small idea to try
## Still to verify

Rules:
- Use {user}'s own words where you can, in "quotes"; every bullet must trace back to {user}'s takes or the report.
- When you use a panel point, tag it at the end, e.g. (Panel · Capital).
- Facts or numbers that are neither in the report nor said by {user} get "(to verify)" at the end and also go
  under "Still to verify".
- "One small idea to try": just one, small enough to start next week, with the first step spelled out.
- No title, preamble, closing or notes: start at the first heading and stop after "Still to verify".
- Write in {lang}."""


def finish() -> tuple[Path, str]:
    """Done reading: write the one-pager and link it from the reading note and the Daily note."""
    r = S.reading()
    f = note_path()
    if not f or not f.exists():
        raise RuntimeError("First set what you are reading")
    body = f.read_text(encoding="utf-8")
    js = judgments(body)
    if not js and not report_text(r["title"]):
        raise RuntimeError("Nothing yet: read a section, or say a sentence or two of your own view")
    panel = [f"- {label}: {t}" for _, label, t in PANEL_LINE.findall(body)]
    text = report_text(r["title"])
    if len(text) > PROMPT_CHARS:  # the opening (summary) + the passages your judgments point to
        rest = excerpts(text[4000:], " ".join(js), k=12, size=1500)
        text = text[:4000] + "\n…\n" + "\n…\n".join(rest)
    out = S.llm(PROMPT.format(title=r["title"], user=S.CFG["user"],
                              source=f" (source: {r['source']})" if r.get("source") else "", lang=S.out_lang(),
                              judgments="\n".join(f"{i}. {j}" for i, j in enumerate(js, 1)) or "(No takes this time, only the report read out loud. Base the one-pager on the report and do not invent my views.)",
                              panel="\n".join(panel[-30:]) or "(none)",
                              report=text[:PROMPT_CHARS + 2000] or "(report text not imported)"),
                system=SYSTEM.format(user=S.CFG["user"]), kind="reading")
    out = out.strip()
    out = out[out.find("## "):] if "## " in out else out
    out = re.split(r"\n-{3,}\s*\n", out)[0].strip()  # drop any note the model adds after a rule
    now = dt.datetime.now()
    one = onepager_file(r["title"])
    one.write_text(
        f"---\ntype: one-pager\ntags: [stanley, reading, one-pager]\nreport: \"[[{S.safe_name(r['title'])}]]\"\n"
        f"date: {now.date().isoformat()}\njudgments: {len(js)}\n---\n"
        f"# {r['title']} · One-pager\n\n> Read on {now.strftime('%Y-%m-%d')} · based on {len(js)} of my takes"
        + (f" · [source]({r['source']})" if str(r.get("source", "")).startswith("http") else "") + "\n\n" + out + "\n",
        encoding="utf-8")
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(f"\n**Done reading** {now.strftime('%Y-%m-%d %H:%M')} → [[{one.stem}]]\n")
    S.append_entry(S.CFG["user"], f"📄 Finished “{r['title']}” → [[{one.stem}]]", None, now, source="text")
    S.emit("onepager.written", note=str(one), reading=str(f), title=r["title"], takes=len(js))
    return one, one.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip()
