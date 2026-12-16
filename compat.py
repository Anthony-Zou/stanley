"""What differs between macOS, Windows and Linux, in one place. Stdlib only; imports nothing of Stanley.

  lock / unlock        an exclusive lock on an open file (fcntl, or msvcrt on Windows)
  tool(name)           argv to run a command-line tool found on PATH (npm .cmd shims resolved safely)
  script_argv(path)    argv to run a hook or adapter script (a #! line means nothing to Windows)
  venv_python(dir)     the python inside a virtualenv
  exe_name(name)       "whisper-server" -> "whisper-server.exe" on Windows
  sapi_voices / sapi_wav   Windows' own voices (SAPI), Stanley's built-in voice there
  play_wav(path)       play a WAV file to the speakers
  mic_input(mic)       ffmpeg input arguments for the microphone
  ensure_utf8()        restart under Python's UTF-8 mode on Windows (notes are UTF-8, Windows' default is not)
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"

if IS_WIN:
    import msvcrt
else:
    import fcntl


# ------------------------------------------------------------------ files ----
def lock(f) -> None:
    """Exclusive lock on an open file, blocking until it is free."""
    if IS_WIN:
        f.seek(0)
        while True:  # LK_LOCK retries for 10 s and then raises; keep waiting like flock does
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                return
            except OSError:
                continue
    fcntl.flock(f, fcntl.LOCK_EX)


def unlock(f) -> None:
    # The next lock holder must see buffered writes before this handle closes.
    f.flush()
    if IS_WIN:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        return
    fcntl.flock(f, fcntl.LOCK_UN)


def ensure_utf8() -> None:
    """On Windows, open() and pipes default to the ANSI code page, which breaks notes with Chinese or
    emoji. Python's UTF-8 mode fixes all of them at once; it can only be set at start, so restart."""
    if IS_WIN and not sys.flags.utf8_mode and not os.environ.get("STANLEY_NO_UTF8_RESTART"):
        env = {**os.environ, "PYTHONUTF8": "1", "STANLEY_NO_UTF8_RESTART": "1"}
        try:
            sys.exit(subprocess.call([sys.executable, "-X", "utf8", *sys.argv], env=env))
        except KeyboardInterrupt:
            sys.exit(130)


# ------------------------------------------------------------------ programs ----
_BATCH = (".cmd", ".bat")
_SHIM_TARGET = re.compile(r'"%(?:~?dp0%?|dp0%)\\([^"%]+)"')


def _from_npm_shim(shim: Path) -> list[str] | None:
    """npm's foo.cmd ends with: "%_prog%" "%dp0%\\node_modules\\pkg\\bin\\foo" %*. Run that script with
    node directly: arguments passed to a .cmd go through cmd.exe, which would read & | > ^ % in
    what you said as commands."""
    try:
        text = shim.read_text(errors="ignore")
    except OSError:
        return None
    hits = _SHIM_TARGET.findall(text)
    if not hits:
        return None
    script = (shim.parent / hits[-1]).resolve()
    if not script.is_file():
        return None
    node = shim.parent / "node.exe"
    node = str(node) if node.is_file() else shutil.which("node")
    return [node, str(script)] if node else None


def tool(name: str) -> list[str]:
    """argv prefix to run `name` from PATH. On Windows a .exe runs as is; an npm .cmd shim is turned
    into `node script`; any other batch file is refused, because its arguments would pass through cmd.exe."""
    if not IS_WIN:
        return [name]
    found = shutil.which(name)
    if not found:
        return [name]  # let the caller get the usual FileNotFoundError
    if Path(found).suffix.lower() not in _BATCH:
        return [found]
    exe = shutil.which(name + ".exe")
    if exe:
        return [exe]
    direct = _from_npm_shim(Path(found))
    if direct:
        return direct
    raise FileNotFoundError(f"{name}: only a batch file ({found}) was found, which Stanley does not run "
                            f"with your words as arguments; install the native {name}.exe")


def script_argv(path: Path) -> list[str]:
    """argv for a hook/adapter script. macOS and Linux read the #! line; Windows goes by extension,
    so a #!/usr/bin/env python3 script runs with this Python, and a sh/bash one with Git Bash."""
    p = Path(path)
    if not IS_WIN:
        return [str(p)]
    suf = p.suffix.lower()
    if suf in (".exe", ".com"):
        return [str(p)]
    if suf in (".py", ".pyw"):
        return [sys.executable, str(p)]
    if suf == ".ps1":
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(p)]
    if suf in _BATCH:
        return ["cmd", "/d", "/c", str(p)]  # no arguments of ours follow: payloads go on stdin
    try:
        first = p.open("rb").readline(200).decode("utf-8", "ignore")
    except OSError:
        first = ""
    if first.startswith("#!"):
        if "python" in first:
            return [sys.executable, str(p)]
        if "node" in first and shutil.which("node"):
            return [shutil.which("node"), str(p)]
        if re.search(r"\b(ba|z|da)?sh\b", first):
            bash = git_bash()
            if bash:
                return [bash, str(p)]
    return [str(p)]


def git_bash() -> str | None:
    for c in (os.environ.get("STANLEY_BASH"),
              Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe",
              Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "bin" / "bash.exe"):
        if c and Path(c).is_file():
            return str(c)
    w = shutil.which("bash")
    # C:\Windows\System32\bash.exe is WSL, which can't see Windows paths the same way
    return w if w and "system32" not in w.lower() else None


def is_runnable(p: Path) -> bool:
    """A hook/adapter file that may run: executable on macOS/Linux; on Windows, any file that is not
    obviously a note (Windows has no executable bit)."""
    if not p.is_file():
        return False
    if IS_WIN:
        return p.suffix.lower() not in (".md", ".txt", ".json", ".log", ".bak")
    return os.access(p, os.X_OK)


def venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if IS_WIN else "bin/python")


def native_path(p) -> str:
    """A path a C program on Windows can open: whisper.cpp reads its arguments in the ANSI code page,
    so a folder like "C:/Users/张三" gets its 8.3 short name ("C:/Users/8D2E~1") instead."""
    s = str(p)
    if not IS_WIN or s.isascii():
        return s
    import ctypes
    buf = ctypes.create_unicode_buffer(32768)
    n = ctypes.windll.kernel32.GetShortPathNameW(s, buf, len(buf))
    return buf.value if 0 < n < len(buf) else s


def ascii_only(text: str) -> str:
    """Text for a command-line argument of a C program on Windows (non-ASCII arrives as '?')."""
    return text if not IS_WIN else text.encode("ascii", "ignore").decode()


def exe_name(name: str) -> str:
    return name + ".exe" if IS_WIN and not name.lower().endswith(".exe") else name


# ------------------------------------------------------------------ voice (Windows) ----
_SAPI_LIST = ("Add-Type -AssemblyName System.Speech;"
              "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
              "foreach($v in $s.GetInstalledVoices()){if($v.Enabled){"
              "[Console]::Out.WriteLine($v.VoiceInfo.Name+[char]9+$v.VoiceInfo.Culture.Name)}}")
# Text, voice and file arrive in environment variables, never in the script itself.
_SAPI_SPEAK = ("[Console]::InputEncoding=[Text.Encoding]::UTF8;"
               "Add-Type -AssemblyName System.Speech;"
               "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
               "if($env:STANLEY_SAPI_VOICE){$s.SelectVoice($env:STANLEY_SAPI_VOICE)};"
               "$s.SetOutputToWaveFile($env:STANLEY_SAPI_OUT);"
               "$s.Speak([Console]::In.ReadToEnd());$s.Dispose()")
_sapi_cache: list[tuple[str, str]] | None = None


def _powershell() -> str:
    return shutil.which("powershell") or shutil.which("pwsh") or "powershell"


def sapi_voices() -> list[tuple[str, str]]:
    """[(name, culture)] of Windows' installed voices, e.g. ('Microsoft Huihui Desktop', 'zh-CN')."""
    global _sapi_cache
    if _sapi_cache is None:
        _sapi_cache = []
        if IS_WIN:
            try:
                out = subprocess.run([_powershell(), "-NoProfile", "-NonInteractive", "-Command", _SAPI_LIST],
                                     capture_output=True, text=True, timeout=20, encoding="utf-8").stdout
                _sapi_cache = [tuple(l.split("\t", 1)) for l in out.splitlines() if "\t" in l]
            except Exception:
                pass
    return _sapi_cache


def sapi_pick(voice: str, zh: bool) -> str | None:
    """The installed Windows voice for a setting: the name itself, a name that starts with it, or
    else the first voice in the line's language (macOS names like Tingting mean 'a Chinese voice')."""
    have = sapi_voices()
    if not have:
        return None
    v = (voice or "").strip().lower()
    for name, _ in have:
        if v and name.lower() == v:
            return name
    for name, _ in have:
        if v and (name.lower().startswith(v) or f" {v} " in f" {name.lower()} "):
            return name
    want = "zh" if zh else "en"
    for name, culture in have:
        if culture.lower().startswith(want):
            return name
    # a named voice that isn't here: skip it; no name at all (the last resort): the default voice
    return "" if not v or not zh else None


def sapi_wav(text: str, voice: str, out: Path) -> None:
    env = {**os.environ, "STANLEY_SAPI_VOICE": voice or "", "STANLEY_SAPI_OUT": str(out)}
    r = subprocess.run([_powershell(), "-NoProfile", "-NonInteractive", "-Command", _SAPI_SPEAK],
                       input=text.encode("utf-8"), capture_output=True, timeout=120, env=env)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError("Windows voice failed: " + r.stderr.decode("utf-8", "replace")[-300:])


# ------------------------------------------------------------------ audio ----
def play_wav(path: Path) -> None:
    if IS_WIN:
        import winsound
        winsound.PlaySound(str(path), winsound.SND_FILENAME)
        return
    for cmd in (["afplay"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd + [str(path)], check=False)
            return


def mic_input(mic: str) -> list[str]:
    """ffmpeg input for the microphone. macOS: avfoundation ':0'. Windows: DirectShow, by device name
    (STANLEY_MIC='Microphone (Realtek Audio)'); the default ':0' means the first one. Linux: pulse."""
    if IS_WIN:
        name = mic if mic and mic != ":0" else _first_dshow_mic()
        return ["-f", "dshow", "-i", "audio=" + name]
    if IS_MAC:
        return ["-f", "avfoundation", "-i", mic]
    return ["-f", "pulse", "-i", "default" if mic in ("", ":0") else mic]


def _first_dshow_mic() -> str:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in r.stderr.splitlines():
        m = re.search(r'"([^"]+)"\s*\(audio\)', line)
        if m:
            return m.group(1)
    raise RuntimeError("no microphone found (ffmpeg -list_devices true -f dshow -i dummy)")
