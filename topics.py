"""整理今天: sort a day of talking into topics, without needing the PDF.

You read reports out loud, say what you think, and tell Stanley what you did. All of it lands in
the Daily note, mixed together. This module:

  1. propose(day)  one Haiku call reads your lines of the day and proposes topics: each report or
                   article you read (matched to a reading you already have, if any), things you did,
                   and loose ideas. Nothing is written yet; the page lets you rename, merge or skip.
  2. apply(day, topics)  for each report / idea, one Haiku call (in parallel) writes
                   Reading/<title> · 口述整理.md from what you read out loud (a section per day) and
                   adds your judgments to Reading/<title>.md, so 读完了 (one-pager) and 练习 work
                   from it. Then Daily/<day> 整理.md indexes the day: what you read, did, thought.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reading as R
import stanley as S

ENTRY = re.compile(r"^#### (\d\d:\d\d:\d\d) · \[\[([^\]|]+)(?:\|[^\]]*)?\]\][^\n]*\n(.*?)(?=^#### |^## |\Z)", re.M | re.S)
MARKERS = ("📄", "🗂")  # lines Stanley wrote itself (one-pager done, day index)
KINDS = {"reading": "读的", "activity": "做的事", "idea": "想法"}
PROMPT_CHARS = 30_000


def state_file(day: dt.date) -> Path:
    return S.STATE_DIR / "topics" / f"{day.isoformat()}.json"


def index_file(day: dt.date) -> Path:
    return S.DAILY / f"{day.isoformat()} 整理.md"


def entries(day: dt.date) -> list[dict]:
    """Your own lines of the day, numbered from 1."""
    f = S.note_path(day)
    if not f.exists():
        return []
    out, marker = [], ""
    for t, who, text in ENTRY.findall(f.read_text(encoding="utf-8")):
        text = re.sub(r"!\[\[[^\]]+\]\]", "", text).strip()
        m = re.match(r"📖 开始读《(.+)》", text)
        if m and who == S.CFG["agent"]:  # 新报告: everything after this is about that report
            marker = m.group(1)
            continue
        if who != S.CFG["user"] or not text or text.startswith(MARKERS):
            continue
        m = re.match(r"📖 \[\[([^\]]+)\]\] · (.*)", text, re.S)
        reading = m.group(1) if m else ""
        text = (m.group(2) if m else text.lstrip("💭 ")).strip()
        if len(re.sub(r"\W", "", text)) < 4:  # 喂喂 / okay / 嗯
            continue
        out.append({"n": len(out) + 1, "time": t[:5], "text": text, "reading": reading, "marker": marker})
    return out


def known_readings() -> list[str]:
    if not S.READING.exists():
        return []
    fs = [f for f in S.READING.glob("*.md") if " · " not in f.stem]
    return [f.stem for f in sorted(fs, key=lambda f: -f.stat().st_mtime)[:30]]


def _json(raw: str):
    return json.loads(raw[raw.find("{"): raw.rfind("}") + 1])


# ------------------------------------------------------------------ 1. propose ----
PROPOSE = """下面是{user}今天对 Stanley 说的话（按时间编号）。{user}会把读到的报告/文章念出来、说自己的判断，也会讲今天做了什么。
请把这些话按话题分组。

已有的阅读笔记标题（同一份报告请直接用这个标题，不要另起名）：
{known}

今天的话：
{lines}

只输出 JSON：
{{"topics": [{{"title": "简短标题", "kind": "reading|activity|idea", "items": [编号...], "summary": "一句话说这组是什么"}}], "skip": [编号...]}}

规则：
- reading：读的一份报告或文章（念的原文 + 对它的判断放在一起）。标题用报告名，已有的就用已有标题；报告名太长就取主标题，不超过 50 个字符，不要副标题。
- activity：今天做的事、见的人、开的会。
- idea：和读的东西无关的独立想法。
- 每个编号只放进一个组；测试麦克风、打招呼、没意义的碎句放进 skip。
- 同一份报告分散在不同时间也合成一组。标注了【在读：X】的句子属于报告 X，标题就用 X；在读的报告换了，就是另一组。
- 组宁少勿多，不要为一两句闲话单独建组（可放 skip）。"""


def propose(day: dt.date | None = None) -> dict:
    day = day or dt.date.today()
    es = entries(day)
    if not es:
        raise RuntimeError("今天还没有你说的话")
    lines, used = [], 0
    for e in es:
        l = f"{e['n']}. [{e['time']}]" + (f"【在读：{e['reading'] or e.get('marker')}】" if e["reading"] or e.get("marker") else "") + " " + e["text"][:400]
        used += len(l)
        if used > PROMPT_CHARS:
            break
        lines.append(l)
    known = known_readings()
    out = _json(S.llm(PROPOSE.format(user=S.CFG["user"], known="\n".join(f"- {k}" for k in known) or "（无）",
                                     lines="\n".join(lines)),
                      "你只输出合法的 JSON，不输出别的。", kind="topics"))
    valid = {e["n"] for e in es}
    seen: set[int] = set()
    topics = []
    for t in out.get("topics", []):
        items = [int(i) for i in t.get("items", []) if str(i).isdigit() and int(i) in valid and int(i) not in seen]
        seen.update(items)
        title = re.sub(r"[\[\]|#^]", "", str(t.get("title", ""))).strip()[:60]
        if not items or not title:
            continue
        kind = t.get("kind") if t.get("kind") in KINDS else "idea"
        topics.append({"title": title, "kind": kind, "items": items, "summary": str(t.get("summary", "")).strip(),
                       "existing": title in known})
    prop = {"date": day.isoformat(), "entries": es, "topics": topics,
            "skip": sorted(valid - seen), "applied": None}
    state_file(day).parent.mkdir(parents=True, exist_ok=True)
    state_file(day).write_text(json.dumps(prop, ensure_ascii=False, indent=1), encoding="utf-8")
    return prop


def load(day: dt.date | None = None) -> dict:
    f = state_file(day or dt.date.today())
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


# ------------------------------------------------------------------ 2. apply ----
REPORT = """{user}在读《{title}》，边读边把报告内容念出来，中间偶尔插入自己的看法和疑问（已标出）。下面是{user}说的原话（语音转写，有错字和断句问题）：

{lines}

请把它整理成一份可以拿给同事看的读书报告。只输出下面的 Markdown，不要前言和结语：

### 概要
（3-5 条：这份报告讲什么、核心结论、最重要的数字）
### 报告内容
（按报告自己的章节组织，每个章节一个四级标题，比如「#### 3.1.3 Provably fair 与自托管」；章节号听不清就按主题起标题。每节 2-6 条要点，把念的内容压缩成清楚的要点，保留数字、公司名、小节号；只写{user}念到的内容，不要补充）
### 待核实
（标了【我的问题】的句子、转写听不清的名称或数字、念到一半断掉的地方；没有就写「暂无」。不要提句子编号）

标了【我的判断】的句子是{user}自己的看法，不是报告内容：不要写进「概要」和「报告内容」，也不要自己另写一节判断。没有任何标记很正常（说明全程在念原文），不要在输出里提到标记。

用中文写，专有名词和关键术语保留英文原文（比如 provably fair、GGR、wagered volume）。修正明显的转写错误（比如 probably fair → provably fair），拿不准的放进「待核实」。"""


def _section(f: Path, day: str, title: str, body: str) -> None:
    """Replace (or add) this day's section of the 口述整理 note."""
    head = (f"---\ntype: reading-spoken\ntags: [stanley, reading]\nreport: \"[[{S.safe_name(title)}]]\"\n---\n"
            f"# {title} · 口述整理\n\n> 我读这份报告时念出来的内容和当时的判断，由 Stanley 按天整理。"
            f"一页纸和练习都会用到它。\n")
    text = f.read_text(encoding="utf-8") if f.exists() else head
    text = re.sub(rf"\n## {day}\n.*?(?=\n## \d{{4}}-|\Z)", "", text, flags=re.S).rstrip() + "\n"
    f.write_text(text + f"\n## {day}\n\n{body.strip()}\n", encoding="utf-8")


def _report(day: dt.date, topic: dict, by_n: dict) -> dict:
    title = topic["title"]
    es = [by_n[i] for i in topic["items"] if i in by_n]
    labelled = R.classify([e["text"] for e in es])  # your own remarks vs. the report read aloud
    mine: list[tuple[str, str, str]] = []  # (time, label, sentence)
    lines = []
    for e, sents in zip(es, labelled):
        parts = []
        for sent, lab in sents:
            if lab in ("判断", "问题"):
                mine.append((e["time"], lab, sent))
                sent = f"【我的{lab}】{sent}"
            parts.append(sent)
        if parts:
            lines.append(f"[{e['time']}] " + " ".join(parts))
    out = S.llm(REPORT.format(user=S.CFG["user"], title=title, lines="\n".join(lines)[:PROMPT_CHARS]),
                "你是细致的整理助手，只按要求的格式输出。", kind="topics")
    body = out.strip()
    body = body[body.find("### "):] if "### " in body else body
    body = re.sub(r"\n### 我的判断\n.*?(?=\n### |\Z)", "", body, flags=re.S)  # we write that one ourselves
    js = [(t, sent) for t, lab, sent in mine if lab == "判断"]
    mj = "\n### 我的判断\n" + ("\n".join(f"- 「{sent}」（{t}）" for t, sent in js) if js
                                 else "- 暂无：这次基本都在念原文，没有单独说出自己的看法。") + "\n"
    body = body.replace("\n### 待核实", mj + "\n### 待核实", 1) if "\n### 待核实" in body else body + "\n" + mj
    note = S.reading_note(title)
    _section(R.spoken_file(title), day.isoformat(), title, body)
    added = 0
    for t, lab, sent in mine:
        when = dt.datetime.combine(day, dt.time.fromisoformat(t))
        added += S.add_judgment(title, sent, when, "我的判断" if lab == "判断" else "我的问题") and lab == "判断"
    return {"title": title, "kind": topic["kind"], "note": str(note), "spoken": str(R.spoken_file(title)),
            "judgments": added, "questions": sum(lab == "问题" for _, lab, _ in mine), "lines": len(es)}


def apply(day: dt.date | None, topics: list[dict]) -> dict:
    """Write the topic notes and the day's index. topics: [{title, kind, items}] as edited on the page."""
    day = day or dt.date.today()
    prop = load(day)
    by_n = {e["n"]: e for e in prop.get("entries") or entries(day)}
    merged: dict[str, dict] = {}  # two rows with the same title are one topic
    for t in topics:
        title = re.sub(r"[\[\]|#^]", "", str(t.get("title", ""))).strip()[:60]
        kind = t.get("kind")
        items = [int(i) for i in t.get("items", []) if int(i) in by_n]
        if not title or kind not in KINDS or not items:
            continue
        m = merged.setdefault(title, {"title": title, "kind": kind, "items": [], "summary": t.get("summary", "")})
        m["items"] = sorted(set(m["items"] + items))
    todo = [t for t in merged.values() if t["kind"] in ("reading", "idea")]
    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(lambda t: _report(day, t, by_n), todo))
    f = write_index(day, list(merged.values()), by_n)
    prop.update({"topics": list(merged.values()), "applied": dt.datetime.now().isoformat(timespec="minutes"),
                 "results": done, "index": str(f)})
    state_file(day).parent.mkdir(parents=True, exist_ok=True)
    state_file(day).write_text(json.dumps(prop, ensure_ascii=False, indent=1), encoding="utf-8")
    return prop


def write_index(day: dt.date, topics: list[dict], by_n: dict) -> Path:
    def span(t):
        ts = [by_n[i]["time"] for i in t["items"]]
        return ts[0] if len(set(ts)) == 1 else f"{min(ts)}–{max(ts)}"
    out = [f"---\ndate: {day.isoformat()}\ntype: stanley-day-index\ntags: [stanley, daily]\n---\n"
           f"# {day.isoformat()} · 今天整理\n\n← [[{day.isoformat()}]]（完整记录）\n"]
    for kind, head in (("reading", "## 今天读的"), ("activity", "## 今天做的事"), ("idea", "## 想法")):
        ts = [t for t in topics if t["kind"] == kind]
        if not ts:
            continue
        out.append(f"\n{head}\n")
        for t in sorted(ts, key=span):
            s = f" — {t['summary']}" if t.get("summary") else ""
            if kind == "activity":
                out.append(f"- **{span(t)}** {t['title']}{s}")
                continue
            one = R.onepager_file(t["title"])
            extra = f" · [[{one.stem}|一页纸]]" if one.exists() else ""
            out.append(f"- **{span(t)}** [[{S.safe_name(t['title'])}]] · "
                       f"[[{R.spoken_file(t['title']).stem}|口述整理]]{extra}{s}")
    f = index_file(day)
    first = not f.exists()
    f.write_text("\n".join(out) + "\n", encoding="utf-8")
    if first:
        S.append_entry(S.CFG["agent"], f"🗂 今天整理 → [[{f.stem}]]", None, dt.datetime.now(), source="text")
    return f
