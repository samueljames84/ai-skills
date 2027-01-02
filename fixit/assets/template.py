#!/usr/bin/env python3
"""fixit: <purpose>"""
import datetime, pathlib, platform, re, subprocess

SCRIPT = pathlib.Path(__file__).resolve()
LOG = SCRIPT.with_name(f"{SCRIPT.stem}_{datetime.datetime.now():%Y%m%d_%H%M}.log")
SECRET = re.compile(r"(?i)((?:password|passwd|token|secret|api[_-]?key)[\"']?\s*[=:]\s*)\S+")
failed = False


def say(text):
    text = SECRET.sub(r"\1****", text)
    print(text)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(text + "\n")


def check(label, cmd, timeout=120):
    global failed
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        ok, out = p.returncode == 0, (p.stdout + p.stderr).strip()
    except Exception as e:
        ok, out = False, str(e)
    failed = failed or not ok
    say(f"[{'OK' if ok else 'FAIL'}] {label}")
    if out:
        say("    " + out.replace("\n", "\n    "))
    return ok, out


say(f"===== {SCRIPT.stem} {datetime.datetime.now():%F %T} {platform.node()} {platform.platform()} =====")
# add checks or actions here
say("RESULT: " + ("FAILURES FOUND" if failed else "ALL OK"))
print(f"Log: {LOG}")
