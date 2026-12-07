# guideme

An AI skill that guides you through a task **one verified step at a time**, instead of dumping every step in one long answer.

## What it does

1. **Intake.** Asks only the relevant questions (what you know, what you tried, where you are stuck), then shows a multi-select checklist of the tools and requirements the task needs. You tick what you have and can add anything else in a custom entry.
2. **Plan.** Shows a markdown plan summary (goal, prerequisites, numbered steps, expected result, risks) and waits for your confirmation. Complex tasks get the plan as a markdown artifact or file.
3. **Step loop.** Gives exactly one instruction per message, says what success looks like and what to paste back, then waits. It moves on only when your feedback shows the step worked. If a step fails, it debugs first.
4. **Scripts.** A step that needs several commands is delivered as one script (Python first choice; Bash, PowerShell or batch when they fit better). Every script writes a log file and prints a short OK/FAIL summary at the end, which you paste back into the chat.

## How to use

Type the command, optionally with keywords and a task:

```
/guideme set up Vaultwarden in Docker
/guideme expert linux py set up WireGuard
/guideme resume
/guideme help
```

The skill starts only when you type `/guideme`. It never starts on its own.

## Keywords

Keywords can come before or after the task text and can be combined. A keyword never skips the plan confirmation or the one-step-at-a-time rule.

| Keyword | Effect |
|---|---|
| `help` | Lists all arguments with descriptions and examples, then stops. Starts no task. |
| `beginner` | Explains terms and reasons, names every menu and button, warns before risky actions. |
| `expert` | Terse steps: the command or setting plus the success check only. |
| `quick` | Short intake: only the tools and requirements checklist, then the plan. |
| `plan` | Intake and plan only, delivered as a markdown file or artifact. No step loop. |
| `resume` | Continue earlier work: paste the earlier plan or last log, confirm the step, carry on. |
| `dry` | Changing scripts run as a dry run first; the real run is a separate step. |
| `win` / `linux` / `mac` | Fixes the operating system. |
| `py` / `bash` / `ps` / `bat` | Forces the script language for the whole session. |

If two keywords conflict, the last one wins.

## Words you can use during a session

`next`, `back`, `skip`, `plan` (show the plan with progress), `stuck`, `explain`.

## Script rules

- Python by default; a language keyword always overrides.
- Runs as is, checks its prerequisites, never prints or logs secrets.
- Destructive actions get a dry-run mode or a confirmation first.
- Always ends with a printed summary and a log file (for example `guideme_step3.log`) to paste back.
- File edits on the Linux command line use nano instructions.

## Install

| Platform | How |
|---|---|
| Claude (claude.ai) | Settings, Capabilities, Skills: upload `guideme.zip`. |
| Claude Code | Copy the `guideme` folder to `~/.claude/skills/` (or a project's `.claude/skills/`). |
| Other AI tools | Paste the contents of `SKILL.md` as custom instructions or a project prompt. |

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | The skill itself (instructions the AI follows). |
| `README.md` | This file. |

## Related skills

`/markdownme` turns the finished chat into a reusable markdown document. `guideme` offers it when the goal is reached.
