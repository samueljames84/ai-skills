# fixit

Fixes OS and app-setting problems with script files and log files, one verified step at a time.
Targets: Windows, Linux (Pi, VPS), Android / Android TV (adb), Home Assistant, and anything else scriptable.

## Use
`/fixit [keywords] [problem]` (the skill runs only when you type `/fixit`)

| Argument | Description |
|---|---|
| `help` | List all arguments and stop |
| `diag` | Diagnose only, no changes |
| `resume` | Continue from a pasted log |
| `win` `linux` `android` `ha` | Set the target |
| `ps1` `bat` `py` `sh` | Force the script type |

## Flow
Describe → pick a script (a default is recommended) → diagnose (read-only) → you confirm the fix → fix → verify.

## Logs
Saved beside the script as `<script name>_YYYYMMDD_HHMM.log`; runs within the same minute are appended.

## Safety
Nothing changes without your confirmation. There is **no backup or undo** step (old values are only recorded in the log). Secrets are masked on a best-effort basis, so glance at a log before sharing it.

## Install
Upload `fixit.skill` where you manage your Claude skills.
