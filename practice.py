"""Speaking-practice analysis: speech rate, pauses, filler words, pitch variation.

Uses only numpy + the audio itself (no extra models). Per-utterance metrics go to
<vault>/Practice/metrics/YYYY-MM-DD.jsonl; the readable feedback note is
<vault>/Practice/YYYY-MM-DD Speaking.md (refreshed after every utterance).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import urllib.request
import wave
from pathlib import Path

import numpy as np

import stanley as S

FILLERS_ZH = ["呃", "嗯", "额", "啊", "那个", "就是", "然后"]
FILLERS_EN = ["um", "uh", "erm", "like", "you know", "i mean", "sort of", "kind of"]
CJK = re.compile(r"[㐀-鿿]")
WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


# ------------------------------------------------------------- analysis ----
def load(wav: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(wav)) as w:
        sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def speech_mask(x: np.ndarray, sr: int, hop: float = 0.02) -> np.ndarray:
    h = int(sr * hop)
    frames = x[: len(x) // h * h].reshape(-1, h)
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    floor = np.percentile(db, 10)
    return db > max(floor + 12, -50)


def pauses(mask: np.ndarray, hop: float = 0.02, min_pause: float = 0.4) -> tuple[float, list[float]]:
    idx = np.flatnonzero(mask)
    if len(idx) == 0:
        return 0.0, []
    inner = mask[idx[0]: idx[-1] + 1]
    out, run = [], 0
    for v in inner:
        if not v:
            run += 1
        else:
            if run * hop >= min_pause:
                out.append(run * hop)
            run = 0
    return len(inner) * hop, out


def pitch(x: np.ndarray, sr: int, mask: np.ndarray, hop: float = 0.02) -> list[float]:
    """Autocorrelation f0 (75-400 Hz) on voiced frames."""
    h, win = int(sr * hop), int(sr * 0.04)
    lo, hi = int(sr / 400), int(sr / 75)
    f0 = []
    for i in np.flatnonzero(mask):
        seg = x[i * h: i * h + win]
        if len(seg) < win:
            continue
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, "full")[win - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.45:
            f0.append(sr / lag)
    return f0


def count_fillers(text: str) -> dict[str, int]:
    low = text.lower()
    out = {}
    for f in FILLERS_ZH:
        n = low.count(f)
        if n:
            out[f] = n
    for f in FILLERS_EN:
        n = len(re.findall(rf"\b{re.escape(f)}\b", low))
        if n:
            out[f] = n
    return out


def analyse(wav: Path, text: str) -> dict:
    x, sr = load(wav)
    mask = speech_mask(x, sr)
    span, ps = pauses(mask)
    zh = len(CJK.findall(text))
    en = len(WORD.findall(text))
    syll = zh + en * 1.4  # rough: English words ≈ 1.4 syllables, one Chinese character = one syllable
    talk = max(span - sum(ps), 0.1)
    f0 = pitch(x, sr, mask)
    semis = 12 * np.log2(np.array(f0) / np.median(f0)) if len(f0) > 5 else np.array([])
    fill = count_fillers(text)
    return {
        "seconds": round(span, 1),
        "zh_chars": zh, "en_words": en,
        "syll_per_min": round(syll / span * 60) if span > 0.5 else 0,
        "articulation_per_min": round(syll / talk * 60) if talk > 0.5 else 0,
        "pauses": len(ps), "pause_seconds": round(sum(ps), 1),
        "long_pauses": sum(p >= 1.5 for p in ps),
        "fillers": fill, "filler_count": sum(fill.values()),
        "pitch_median_hz": round(float(np.median(f0))) if len(f0) > 5 else None,
        "pitch_var_semitones": round(float(np.std(semis)), 2) if len(semis) else None,
        "pitch_range_semitones": round(float(np.percentile(semis, 90) - np.percentile(semis, 10)), 1) if len(semis) else None,
    }


# --------------------------------------------------------------- storage ----
def metrics_file(d: dt.date) -> Path:
    return S.PRACTICE / "metrics" / f"{d.isoformat()}.jsonl"


def record(wav: Path, text: str, when: dt.datetime, saved: Path | None) -> dict:
    m = analyse(wav, text)
    m.update({"time": when.strftime("%H:%M:%S"), "text": text,
              "audio": str(saved.relative_to(S.VAULT)) if saved and S.VAULT in saved.parents else None})
    f = metrics_file(when.date())
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(m, ensure_ascii=False) + "\n")
    write_report(when.date())
    return m


def load_day(d: dt.date) -> list[dict]:
    f = metrics_file(d)
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


# ---------------------------------------------------------------- report ----
def summary(rows: list[dict]) -> dict:
    secs = sum(r["seconds"] for r in rows) or 1
    fill: dict[str, int] = {}
    for r in rows:
        for k, v in r["fillers"].items():
            fill[k] = fill.get(k, 0) + v
    pv = [r["pitch_var_semitones"] for r in rows if r["pitch_var_semitones"] is not None]
    w = [r["seconds"] for r in rows]
    return {
        "utterances": len(rows),
        "minutes": round(secs / 60, 1),
        "syll_per_min": round(np.average([r["syll_per_min"] for r in rows], weights=w)) if rows else 0,
        "fillers_per_min": round(sum(fill.values()) / secs * 60, 1),
        "top_fillers": sorted(fill.items(), key=lambda kv: -kv[1])[:5],
        "pauses_per_min": round(sum(r["pauses"] for r in rows) / secs * 60, 1),
        "long_pauses": sum(r["long_pauses"] for r in rows),
        "pitch_var_semitones": round(float(np.mean(pv)), 1) if pv else None,
    }


def quick_tips(s: dict) -> list[str]:
    tips = []
    r = s["syll_per_min"]
    if r > 280:
        tips.append(f"Fast pace ({r} syll/min). Pause for half a beat after each point.")
    elif r and r < 150:
        tips.append(f"Slow pace ({r} syll/min). Finish the sentence before you pause.")
    else:
        tips.append(f"Natural pace ({r} syll/min).")
    if s["fillers_per_min"] > 4:
        top = ", ".join(k for k, _ in s["top_fillers"][:3])
        tips.append(f"Many filler words ({s['fillers_per_min']}/min, mostly {top}). A silent pause sounds stronger than \"um\".")
    if s["long_pauses"]:
        tips.append(f"{s['long_pauses']} pauses over 1.5 s. Know the first word of your next sentence before you start it.")
    pv = s["pitch_var_semitones"]
    if pv is not None and pv < 2:
        tips.append(f"Little pitch variation ({pv} st), which sounds flat. Lift your voice on key words.")
    elif pv is not None:
        tips.append(f"Pitch varies {pv} st: expressive.")
    return tips


def coach_tips(d: dt.date, rows: list[dict], s: dict) -> str:
    transcript = "\n".join(f"- {r['text']}" for r in rows)[-6000:]
    prompt = (
        "You are a friendly speaking coach. "
        "Given today's metrics and transcripts, give 3-5 concrete, encouraging tips in English "
        "as a markdown bullet list. Mention specific phrases from the transcript "
        "that could be said more clearly or concisely. No preamble.\n\n"
        f"Metrics: {json.dumps(s, ensure_ascii=False)}\n\nTranscripts:\n{transcript}"
    )
    return S.llm(prompt, kind="practice")


def write_report(d: dt.date, coach: bool = False) -> Path:
    rows = load_day(d)
    path = S.PRACTICE / f"{d.isoformat()} Speaking.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    old_coach = ""
    if path.exists():
        m = re.search(r"## Coach\n(.*?)(?=\n## |\Z)", path.read_text(encoding="utf-8"), re.S)
        old_coach = m.group(1).strip() if m else ""
    if not rows:
        return path
    s = summary(rows)
    coach_txt = coach_tips(d, rows, s) if coach else old_coach
    fill = ", ".join(f"{k}×{v}" for k, v in s["top_fillers"]) or "—"
    lines = [
        "---", f"date: {d.isoformat()}", "type: stanley-practice", "tags: [stanley, practice]",
        f"day: \"[[{d.isoformat()}]]\"", f"minutes: {s['minutes']}", f"syll_per_min: {s['syll_per_min']}",
        f"fillers_per_min: {s['fillers_per_min']}", f"pauses_per_min: {s['pauses_per_min']}",
        f"pitch_var_semitones: {s['pitch_var_semitones']}", "---",
        f"# Speaking practice · {d.isoformat()}", "",
        f"Conversation: [[{d.isoformat()}]] · Speaker: [[{S.CFG['user']}]]", "",
        "## Today", "",
        "| | |", "|---|---|",
        f"| Talk time | {s['minutes']} min in {s['utterances']} turns |",
        f"| Speech rate | {s['syll_per_min']} syllables/min |",
        f"| Fillers | {s['fillers_per_min']}/min ({fill}) |",
        f"| Pauses ≥0.4s | {s['pauses_per_min']}/min, {s['long_pauses']} longer than 1.5s |",
        f"| Pitch variation | {s['pitch_var_semitones']} semitones (≈2 = flat, 3–5 = lively) |",
        "", "## Quick feedback", "", *[f"- {t}" for t in quick_tips(s)], "",
        "## Coach", "", coach_txt or "_Run `./stanley practice report` for LLM coaching on today._", "",
        "## Turns", "",
        "| time | sec | syll/min | fillers | pauses | pitch var | text | audio |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        text = r["text"].replace("|", "/")
        text = text if len(text) < 80 else text[:77] + "…"
        audio = f"![[{r['audio']}]]" if r.get("audio") else ""
        lines.append(f"| {r['time']} | {r['seconds']} | {r['syll_per_min']} | {r['filler_count']} | "
                     f"{r['pauses']} | {r['pitch_var_semitones']} | {text} | {audio} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

