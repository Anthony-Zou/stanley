"""Practice mode (练习): after reading a report, pitch what you found and get grilled.

A scenario puts one role on stage (boss, merchant customer, interviewer, investor). You give a
~60-second pitch: what you found, why it matters, what you propose. The role stays in character and
asks pointed questions grounded in the report and your one-pager, one at a time, reacting to how you
answered. "结束并点评" writes a coaching card to Stanley/Pitch/ (linked from the reading note and the
Daily note): did you lead with the conclusion, where you rambled, your most convincing line, how you
handled the questions, one thing to change next time, plus timing and speaking rate, so progress can
be tracked across sessions (the numbers are in the frontmatter).

This is deliberately separate from the panel: the panel helps you understand, this tests you.
"""
from __future__ import annotations

import datetime as dt
import re
import threading

import stanley as S

PITCH_DIR = S.VAULT / "Pitch"
MAX_QUESTIONS = 4

ROLES = {
    "boss": {"label": "老板", "title": "汇报", "look": "stanley_warm", "voice_en": "Miles", "voice_zh": "kokoro:zm_009|Han (Premium)",
             "who": "{user}的直属老板，团队负责人。忙、务实，只关心这件事对团队和业务有什么用、要花多少资源、"
                    "风险在哪、为什么现在做。不爱听背景，喜欢先听结论。",
             "goal": "向老板汇报读这份报告的收获，争取老板支持一个小尝试"},
    "client": {"label": "客户", "title": "Pitch", "look": "vrm:Sendagaya_Shino.vrm", "voice_en": "Pippa", "voice_zh": "kokoro:zf_059|Tingting",
               "who": "一位中小商户老板，平时很忙，对新东西有戒心。只关心能不能多赚钱、少麻烦、要不要改流程、要花多少钱、"
                      "出了问题谁负责。听不懂术语，会直接说「听不懂」。",
               "goal": "把报告里的发现变成对商户有用的建议，说服商户试一试"},
    "interview": {"label": "面试官", "title": "Interview", "look": "vrm:Seed-san.vrm", "voice_en": "Lottie", "voice_zh": "kokoro:zf_005|Tingting",
                  "who": "一位资深面试官（金融科技 / AI 方向）。会追问思考过程、证据、你个人的判断和贡献，"
                         "也会问「如果你错了会怎样」「你会怎么验证」。",
                  "goal": "在面试中讲清楚自己对这个行业的理解和判断"},
    "investor": {"label": "投资人", "title": "Investor", "look": "vrm:HairSample_Male.vrm", "voice_en": "Spencer", "voice_zh": "kokoro:zm_029|Rocko (Chinese (China mainland))",
                 "who": "一位挑剔的投资人。追问市场有多大、为什么是现在、证据是什么、竞争对手会怎么做、"
                        "最大的风险、你凭什么。会打断空话，要具体数字。",
                 "goal": "用这份报告的洞察说服投资人这个方向值得做"},
}

_lock = threading.Lock()
session: dict | None = None  # {scenario, title, started, turns:[{who, text, secs}]}


def active() -> bool:
    return session is not None


def public() -> dict:
    s = session
    roles = {k: {"label": v["label"], "title": v["title"], "look": v["look"],
                 "voice": {"en": v["voice_en"], "zh": v["voice_zh"]}} for k, v in ROLES.items()}
    if not s:
        return {"active": False, "roles": roles}
    return {"active": True, "roles": roles, "scenario": s["scenario"], "title": s["title"],
            "questions": sum(1 for t in s["turns"] if t["who"] != "me")}


def _context(query: str = "") -> str:
    """The one-pager if there is one, else report passages; empty when nothing is being read."""
    import reading as R
    r = S.reading()
    if not r.get("title"):
        return ""
    one = R.onepager_file(r["title"])
    parts = [f"报告：《{r['title']}》"]
    if one.exists():
        parts.append("{user}读完写的一页纸：\n".format(user=S.CFG["user"]) + one.read_text(encoding="utf-8").split("\n---\n", 1)[-1][:3000])
    text = R.report_text(r["title"])
    if text:
        ex = R.excerpts(text, query or r["title"], k=3, size=800)
        parts.append("报告原文节选：\n" + "\n---\n".join(ex))
    return "\n\n".join(parts)


def start(scenario: str) -> tuple[dict, str]:
    """Begin a session; returns (role, opening line)."""
    global session
    role = ROLES.get(scenario) or ROLES["boss"]
    title = S.reading().get("title", "")
    with _lock:
        session = {"scenario": scenario if scenario in ROLES else "boss", "title": title,
                   "started": dt.datetime.now(), "turns": []}
    subject = f"读《{title}》的发现" if title else "你最近在想的一个想法"
    opening = {
        "boss": f"好，给你一分钟，说说你{subject}，对我们有什么用。",
        "client": f"你说有东西对我的生意有帮助？给你一分钟，讲讲看。",
        "interview": f"我们开始吧。用一分钟讲讲你{subject}，以及你自己的判断。",
        "investor": f"时间有限，一分钟。说说{subject}，为什么值得我关心。",
    }[session["scenario"]]
    if S.reply_lang() == "en":
        opening = {"boss": "Okay, you have one minute. What did you find, and why should we care?",
                   "client": "You said this could help my business? One minute, go.",
                   "interview": "Let's start. Take one minute: what did you learn, and what's your own view?",
                   "investor": "One minute. What did you find and why should I care?"}[session["scenario"]]
    session["turns"].append({"who": role["label"], "text": opening, "secs": None})
    return role, opening


SYSTEM = """你在一次口语练习里扮演：{who}
场景：{user}要{goal}。{user}正在练习表达和说服，你的任务是像真实的对方一样提问，让练习有压力但公平。

{context}

规则：
- 始终保持角色，不要教学、不要点评表达技巧、不要说「好问题」之类的客套。
- 每次只说 1-3 句口语：先对{user}刚才的回答给一个真实的简短反应（没回答到点上就直说「你没回答我的问题」），
  再问一个具体、尖锐、和报告内容相关的问题。一次只问一个问题。
- 问题要从你这个角色真正在乎的角度出发，优先追问{user}说得最含糊、最没证据、或最关键的地方。
- 已经问了 {asked} 个问题。到第 {max} 个问题之后，不再提问，用一句话收尾，比如「好，我知道了，今天先到这」。
- 只写说出口的话：不要列表、markdown、emoji，也不要（皱眉）这类动作或表情描写。用{lang}说话。
{lang_rule}"""


def turn(text: str, secs: float | None) -> tuple[dict, str]:
    """The user said something; the role answers in character."""
    s = session
    if not s:
        raise RuntimeError("练习还没开始")
    role = ROLES[s["scenario"]]
    s["turns"].append({"who": "me", "text": text, "secs": round(secs, 1) if secs else None})
    asked = sum(1 for t in s["turns"] if t["who"] != "me") - 1  # minus the opening line
    convo = "\n".join(("{u}：".format(u=S.CFG["user"]) if t["who"] == "me" else f"你：") + t["text"] for t in s["turns"])
    lang = "英文" if S.reply_lang() == "en" else "中文（专有名词可保留英文）"
    system = SYSTEM.format(who=role["who"].format(user=S.CFG["user"]), user=S.CFG["user"], goal=role["goal"],
                           context=_context(text), asked=asked, max=MAX_QUESTIONS, lang=lang,
                           lang_rule=S.lang_rule("你") if S.reply_lang() == "en" else "")
    out = S.llm(f"到目前为止的对话：\n{convo}\n\n轮到你了。", system=system, kind="pitch").strip()
    out = re.sub(r"^(你|{label})[：:]\s*".format(label=role["label"]), "", out)
    out = re.sub(r"[（(][^（）()\d]{1,10}[）)]", "", out).strip()  # stage directions are not spoken
    s["turns"].append({"who": role["label"], "text": out, "secs": None})
    return role, out


# ------------------------------------------------------------------ coaching card ----
COACH_SYSTEM = "你是{user}的表达教练，直接、具体、友善。{user}在练习用口语汇报和说服别人，目标是开会和面试时更会讲。"
COACH = """场景：{scenario}（对方：{role}）
{topic}

下面是练习的逐字稿（语音转写，可能有错字；括号里是那段话实际说话的秒数）：
{convo}

请写一张点评卡，Markdown，只用下面这些二级标题，每节 1-3 条，全文 450 字以内：
## 一句话总评
## 先讲结论了吗
## 啰嗦或绕的地方
## 最有说服力的一句
## 回答追问
## 下次只改一件事

规则：
- 引用{user}的原话时放在「」里，具体指出哪一句。
- 「先讲结论了吗」：看第一段 pitch 的前两句有没有直接说出发现和建议。
- 「回答追问」：逐个看有没有正面回答、有没有用证据、有没有被带跑。
- 「下次只改一件事」只写一件，给一个能直接照着说的改写示范。
- 不要写标题、前言或结语。"""


def finish() -> tuple[str, str, dict]:
    """End the session: coaching card → Stanley/Pitch/. Returns (path, markdown body, stats)."""
    global session
    with _lock:
        s, session = session, None
    if not s or not any(t["who"] == "me" for t in s["turns"]):
        raise RuntimeError("还没说话，没有可以点评的")
    role = ROLES[s["scenario"]]
    mine = [t for t in s["turns"] if t["who"] == "me"]
    first = mine[0]
    secs = [t["secs"] for t in mine if t["secs"]]
    chars = sum(len(re.sub(r"\s", "", t["text"])) for t in mine if t["secs"])
    stats = {"pitch_secs": first["secs"], "rate_cpm": round(chars / sum(secs) * 60) if secs else None,
             "questions": max(0, sum(1 for t in s["turns"] if t["who"] != "me") - 1), "turns": len(mine)}
    convo = "\n".join((f"{S.CFG['user']}" + (f"（{t['secs']} 秒）" if t["secs"] else "") if t["who"] == "me" else role["label"])
                      + "：" + t["text"] for t in s["turns"])
    body = S.llm(COACH.format(scenario=role["goal"], role=role["label"], user=S.CFG["user"], convo=convo,
                              topic=f"主题：读《{s['title']}》的发现" if s["title"] else ""),
                 system=COACH_SYSTEM.format(user=S.CFG["user"]), kind="pitch").strip()
    body = body[body.find("## "):] if "## " in body else body
    body = re.split(r"\n-{3,}\s*\n", body)[0].strip()
    now = dt.datetime.now()
    PITCH_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{now.strftime('%Y-%m-%d %H%M')} {role['label']}" + (f" · {S.safe_name(s['title'])[:60]}" if s["title"] else "")
    f = PITCH_DIR / f"{name}.md"
    timing = []
    if stats["pitch_secs"]:
        timing.append(f"开场 pitch {stats['pitch_secs']:.0f} 秒（目标 60 秒）")
    if stats["rate_cpm"]:
        timing.append(f"语速约 {stats['rate_cpm']} 字/分钟")
    timing.append(f"被追问 {stats['questions']} 次")
    transcript = "\n".join(f"> **{S.CFG['user'] if t['who'] == 'me' else role['label']}**：{t['text']}" + ("\n>" if i < len(s["turns"]) - 1 else "")
                           for i, t in enumerate(s["turns"]))
    f.write_text(
        "---\ntype: pitch-practice\ntags: [stanley, pitch]\n"
        f"date: {now.date().isoformat()}\nscenario: {s['scenario']}\n"
        + (f"report: \"[[{S.safe_name(s['title'])}]]\"\n" if s["title"] else "")
        + "".join(f"{k}: {v}\n" for k, v in stats.items() if v is not None)
        + f"---\n# 练习反馈 · {role['label']}{('（' + s['title'] + '）') if s['title'] else ''}\n\n> "
        + " · ".join(timing) + "\n\n" + body + "\n\n## 逐字稿\n\n" + transcript + "\n",
        encoding="utf-8")
    if s["title"]:
        import reading as R
        note = S.READING / f"{S.safe_name(s['title'])}.md"
        if note.exists():
            with open(note, "a", encoding="utf-8") as fh:
                fh.write(f"\n**练习** {now.strftime('%Y-%m-%d %H:%M')} · {role['label']} → [[{f.stem}]]\n")
    S.append_entry(S.CFG["user"], f"🎤 练习（{role['label']}）→ [[{f.stem}]]", None, now, source="text")
    card = f"# 练习反馈 · {role['label']}\n\n> " + " · ".join(timing) + "\n\n" + body
    return str(f), card, stats


def cancel() -> None:
    global session
    with _lock:
        session = None
