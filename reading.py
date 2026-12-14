"""NOTES mode, reading a report: import its text, let the panel add to your judgments, and turn
the whole session into a one-page note when you're done.

Flow
  1. Set what you're reading (title + link / file path, or drop a PDF on the page).
     The text is extracted into Reading/_sources/<title>.md, so Stanley knows what the report says.
  2. Read. After a section, say one or two sentences of your own judgment. Each one is logged in
     Reading/<title>.md as "我的判断".
  3. Optional: "智库补充" asks the panel to build on your latest judgments, using the parts of the
     report that match them. Their lines are logged in the same note, marked as the panel's.
  4. "读完了" makes Reading/<title> · 一页纸.md with one Haiku call: what is changing in the industry,
     what it means for our merchants / customers, one small idea to try, and what to verify.
     Your own judgments are the backbone (quoted); the panel is secondary; claims that are in
     neither your words nor the report are marked 待核实.
"""
from __future__ import annotations

import datetime as dt
import html
import re
import subprocess
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import stanley as S

SOURCES = S.READING / "_sources"
MAX_CHARS = 400_000          # keep at most this much report text
PROMPT_CHARS = 24_000        # report text sent with "读完了"
JUDGMENT = re.compile(r"^- \*\*(\d{4}-\d\d-\d\d \d\d:\d\d)\*\* · 我的判断：(.+?)(?: \(\[\[[^\]]+\]\]\))?$", re.M)
PANEL_LINE = re.compile(r"^- \*\*(\d{4}-\d\d-\d\d \d\d:\d\d)\*\* · 智库·(\S+?)：(.+)$", re.M)
DISCUSSED = re.compile(r"^<!-- discussed (\d{4}-\d\d-\d\d \d\d:\d\d) -->$", re.M)


# ------------------------------------------------------------------ import ----
def _pdf_text(path: Path) -> str:
    r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("pdftotext failed: " + r.stderr.decode(errors="ignore")[-200:])
    return r.stdout.decode("utf-8", errors="ignore")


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
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(data); f.flush()
                return _tidy(_pdf_text(Path(f.name)))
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
    if suf in (".docx", ".doc", ".rtf", ".pages", ".odt"):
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
        raise RuntimeError("没取到正文（可能是扫描版 PDF 或需要登录的网页）")
    SOURCES.mkdir(parents=True, exist_ok=True)
    source_file(title).write_text(
        f"---\ntype: reading-source\ntags: [stanley, reading]\nsource: \"{source}\"\n"
        f"imported: {dt.datetime.now().isoformat(timespec='minutes')}\nchars: {len(text)}\n---\n\n{text}\n",
        encoding="utf-8")
    return len(text)


def spoken_file(title: str) -> Path:
    """What you read out loud about this report, organized by 整理今天 (topics.py)."""
    return S.READING / f"{S.safe_name(title)} · 口述整理.md"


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
LABEL = re.compile(r"^\s*(\d+)\s*[|｜:：]\s*(原文|判断|问题|其他)", re.M)
CLASSIFY = """{user}在读一份报告，大部分时间是逐字把报告原文念出来，偶尔插入自己的话。下面是语音转写，已切成句子并编号。
给每一句打一个标签：

原文：念的报告原文；或者用自己的话复述、转述、解释报告内容，描述报告里的图表、列表、步骤（比如 "So there are two kinds of bar…" "So for low commercial fit there is…"）。
判断：{user}自己的观点，报告里不会有的话。比如评价报告（"this is interesting / I don't agree"）、联系到自己的公司、客户、产品（"for us…" "maybe we can build…"）、自己的结论（"I think…" "我觉得…"）。
问题：{user}自己提出的疑问（问 Stanley 或问自己）。
其他：口头过渡、口误和杂音，比如 "next point" "okay let's continue" "sorry" "let's conclude" "第二点"。

规则：
- 报告原文本身经常用 we / our / you / I，比如 "We recommend…" "In our experience…"，这是报告作者在说话，标「原文」。
- 句子以 So / Okay / 那 开头不代表是判断，复述报告内容仍然是「原文」。
- 拿不准一律标「原文」。宁可漏掉一条判断，也不要把原文标成判断。

{lines}

每行输出一句的标签，格式「编号|标签」，不要输出别的。"""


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
    """For each text: [(sentence, label)], label in 原文 / 判断 / 问题 / 其他. Unlabelled = 原文."""
    flat = [(i, s) for i, t in enumerate(texts) for s in sentences(t)]
    labels: dict[int, str] = {}

    def run(start: int) -> None:
        part = flat[start:start + chunk]
        lines = "\n".join(f"{start + k + 1}. {s}" for k, (_, s) in enumerate(part))
        try:
            out = S.llm(CLASSIFY.format(user=S.CFG["user"], lines=lines),
                        "你只按要求的格式输出标签。", kind="classify")
            labels.update({int(n) - 1: lab for n, lab in LABEL.findall(out)})
        except Exception as e:  # unlabelled sentences count as the report: never a false 我的判断
            print("classify failed:", e)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(run, range(0, len(flat), chunk)))
    res: list[list[tuple[str, str]]] = [[] for _ in texts]
    for k, (i, s) in enumerate(flat):
        res[i].append((s, labels.get(k, "原文")))
    return res


def log_spoken(text: str, when, title: str) -> int:
    """After a spoken note: keep only your own remarks as 我的判断 / 我的问题 in the reading note."""
    n = 0
    for s, lab in classify([text])[0]:
        if lab in ("判断", "问题"):
            n += S.add_judgment(title, s, when, "我的判断" if lab == "判断" else "我的问题")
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
        raise RuntimeError("先在 ⚙ → 对话 里设置在读的材料")
    body = f.read_text(encoding="utf-8")
    last = (DISCUSSED.findall(body) or [""])[-1]
    js = judgments(body, last) or judgments(body)[-3:]
    if not js:
        raise RuntimeError("还没有你的判断：读完一节，先说一两句你的看法")
    title = S.reading()["title"]
    ex = excerpts(report_text(title), " ".join(js), k=3, size=700)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(f"\n<!-- discussed {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} -->\n")
    return (f"我在读《{title}》。读完刚才这部分，我的判断是：\n"
            + "\n".join(f"- {j}" for j in js)
            + ("\n\n报告里相关的段落（原文）：\n" + "\n---\n".join(ex) if ex else "")
            + "\n\n请每位从自己的位置补充一两句：我没看到的、可能的方向，以及哪些说法需要核实。")


def log_panel(lines: list[tuple[str, str]]) -> None:
    f = note_path()
    if not f or not lines:
        return
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(f, "a", encoding="utf-8") as fh:
        for label, text in lines:
            fh.write(f"- **{now}** · 智库·{label}：{text.strip()}\n")


# ------------------------------------------------------------------ one-pager ----
def onepager_file(title: str) -> Path:
    return S.READING / f"{S.safe_name(title)} · 一页纸.md"


SYSTEM = ("你帮{user}把一次读研报的过程整理成一页纸。这一页纸是{user}自己的思考成果，会拿给老板或同事看，"
          "所以要以{user}的判断为主干，清楚、具体、克制，不要空话和套话。")

PROMPT = """报告：《{title}》{source}

{user}边读边说的判断（按时间顺序，这是主干）：
{judgments}

智库成员的补充（次要，只采纳有价值的）：
{panel}

报告原文（节选）：
<<<
{report}
>>>

请输出一页纸，Markdown，只包含下面四个二级标题，每节 2-4 条要点，全文 600 字以内：
## 这个行业在变什么
## 对我们的商户或客户意味着什么
## 可以试的一个小想法
## 还要核实的

规则：
- 尽量用{user}的原话，放在「」里；要点要能追溯到{user}的判断或报告原文。
- 采纳智库的观点时在句末标注（智库·标签），比如（智库·资本）。
- 报告原文里找不到、{user}也没说过的事实或数字，句末标（待核实），并放进「还要核实的」。
- 「可以试的一个小想法」只写一个，要小到下周就能动手，写清楚第一步。
- 不要写标题、前言、结语或任何说明，直接从第一个二级标题开始，写完「还要核实的」就结束。"""


def finish() -> tuple[Path, str]:
    """读完了: write the one-pager and link it from the reading note and the Daily note."""
    r = S.reading()
    f = note_path()
    if not f or not f.exists():
        raise RuntimeError("先设置在读的材料")
    body = f.read_text(encoding="utf-8")
    js = judgments(body)
    if not js and not report_text(r["title"]):
        raise RuntimeError("还没有内容：先读一段，或说一两句你的判断")
    panel = [f"- {label}：{t}" for _, label, t in PANEL_LINE.findall(body)]
    text = report_text(r["title"])
    if len(text) > PROMPT_CHARS:  # the opening (summary) + the passages your judgments point to
        rest = excerpts(text[4000:], " ".join(js), k=12, size=1500)
        text = text[:4000] + "\n…\n" + "\n…\n".join(rest)
    out = S.llm(PROMPT.format(title=r["title"], user=S.CFG["user"],
                              source=f"（来源：{r['source']}）" if r.get("source") else "",
                              judgments="\n".join(f"{i}. {j}" for i, j in enumerate(js, 1)) or "（这次没有说自己的判断，只念了原文。一页纸以报告内容为主，不要编造我的观点。）",
                              panel="\n".join(panel[-30:]) or "（无）",
                              report=text[:PROMPT_CHARS + 2000] or "（没有导入原文）"),
                system=SYSTEM.format(user=S.CFG["user"]), kind="reading")
    out = out.strip()
    out = out[out.find("## "):] if "## " in out else out
    out = re.split(r"\n-{3,}\s*\n", out)[0].strip()  # drop any note the model adds after a rule
    now = dt.datetime.now()
    one = onepager_file(r["title"])
    one.write_text(
        f"---\ntype: one-pager\ntags: [stanley, reading, one-pager]\nreport: \"[[{S.safe_name(r['title'])}]]\"\n"
        f"date: {now.date().isoformat()}\njudgments: {len(js)}\n---\n"
        f"# {r['title']} · 一页纸\n\n> 读于 {now.strftime('%Y-%m-%d')} · 基于我的 {len(js)} 条判断"
        + (f" · [原文]({r['source']})" if str(r.get("source", "")).startswith("http") else "") + "\n\n" + out + "\n",
        encoding="utf-8")
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(f"\n**读完了** {now.strftime('%Y-%m-%d %H:%M')} → [[{one.stem}]]\n")
    S.append_entry(S.CFG["user"], f"📄 读完《{r['title']}》 → [[{one.stem}]]", None, now, source="text")
    return one, one.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip()
