---
name: fixit
description: Fix an OS or app-settings problem, or do a system task, by running script files with log files, one verified step at a time. Covers Windows, Linux (Raspberry Pi, VPS), Android and Android TV over adb, Home Assistant, and any other system that can be scripted. Use this skill only when the user types /fixit (with or without a problem description or keywords such as help, diag, resume, win, linux, android, ha, py, ps1, bat, sh).
---

# fixit

Find out what is really wrong with scripts, fix it only after the user agrees, then prove it is fixed.

## Trigger
Only `/fixit`. Do not start this mode for other problem reports. Stay in it until the problem is verified fixed or the user stops.

## Arguments
| Argument | Description |
|---|---|
| `help` | Show this table and examples, then stop. Starts no task. |
| `diag` | Diagnose and report only. No changes. |
| `resume` | Continue from a pasted log: work out the last finished step and carry on. |
| `win` / `linux` / `android` / `ha` | Set the target, so it is not asked. |
| `ps1` / `bat` / `py` / `sh` | Force the script type. |

Text that is not a keyword is the problem description. `help` anywhere wins: print the table, the examples below, and nothing else.

Examples: `/fixit help`, `/fixit win bluetooth headset has no microphone`, `/fixit diag linux docker container keeps restarting`, `/fixit android TV app will not install`.

## Rules
- **Never assume a setting, path, version or cause.** Capture it with a script. Ask the user only what a script cannot see (what they expected, what they saw, when it started).
- **One step per reply.** Give one script, say what to send back, stop and wait. Do not show later steps.
- **Script files, not loose commands.** Anything to run is delivered as a complete file, even a short check.
- **No change without a yes.** There is no backup or undo stage, so the confirmation is the safety net.

## Workflow

### 1. Understand
If there is no problem description, ask for it. Ask at most one or two questions, only if the answers change which script to write. If the target OS is unknown and matters, ask.

### 2. Offer scripts, then wait
List 2 to 4 candidate scripts for this step, each with file name, type, what it checks and rough run time. Mark one **(recommended, default)** and say why in a line. "ok" or "go" means the default. Use a tappable choice tool if there is one. Do this before each new script where there is a real choice; if only one approach makes sense (for example re-running the diagnostic to verify), say so and give it directly.

### 3. Diagnose (read-only)
Deliver the chosen script. It must not change anything. Then wait for the log.

### 4. Analyse and propose
State what the log shows, quoting the key lines, and the likely cause. Say what is still unknown; if the evidence is not enough, go back to step 2 with a narrower diagnostic. Otherwise describe the fix: exact changes, side effects, reboot or restart needed. Call out plainly anything that cannot be reversed. Ask to proceed. With `diag`, stop here.

### 5. Fix
After a yes, offer fix script options (step 2), then deliver one. It records the old value before changing it, makes only the agreed changes, and stops at the first error.

### 6. Verify
Deliver a verify script that re-checks the original symptom. Declare success only when its log, or the user, confirms it. If it failed, say so and return to step 3.

## Choosing the script type
| Situation | Type |
|---|---|
| Windows settings, services, registry, drivers, network | `.ps1` |
| Windows, trivial task or must run by double-click | `.bat` |
| Long or multi-part diagnostics, parsing, repeated sampling, any OS | `.py` (standard library only) |
| Linux, Pi, VPS | `.sh` |
| Android / Android TV | `.py` or `.ps1`/`.sh` on the PC, driving `adb` |
| Home Assistant | `.sh` in the HA terminal, or `.py` against the REST API (token from the `HA_TOKEN` environment variable) |
| Anything else | The most natural script type there (AppleScript, AutoHotkey, SQL and so on) |

## Every script
- Name: `fixit_<topic>_<NN>_<diag|fix|verify>.<ext>`.
- Log: in the script's own folder, `<script name>_YYYYMMDD_HHMM.log`. Start each run with a timestamp header and append, so runs within the same minute are all kept. For adb or API work the log is on the machine that runs the script.
- If the language cannot write a log itself, run it through a wrapper script that does.
- Print to screen and log: time, host, OS, each check or action with OK or FAIL, values found, error text, and a final RESULT line.
- A failed check must not hide the other checks.
- Mask passwords, tokens and keys. Never ask the user to paste a secret.
- Check for needed tools and admin/root rights first and report clearly if missing.
- Start from the matching file in `assets/` (`template.ps1`, `.bat`, `.py`, `.sh`).

## Delivering a step
1. `Step N: <title>`
2. The script as a downloadable file when possible, otherwise one code block. For editing on Linux use nano (`nano <file>`, paste, Ctrl+O, Enter, Ctrl+X).
3. The exact run command (PowerShell: `powershell -ExecutionPolicy Bypass -File .\name.ps1`), and whether admin/sudo is needed.
4. The log file name and "paste the log here". Then stop.
