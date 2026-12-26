---
name: "guideme"
description: "Guide the user through a task one verified step at a time instead of dumping every step at once. Use this skill only when the user types /guideme (with or without a task description). The AI first collects context (what the user knows, what they tried, where they are stuck, which tools they have) through a multi-select checklist plus a custom entry, shows a markdown plan summary and waits for confirmation, then gives exactly one instruction at a time, waits for feedback, and confirms each step succeeded before moving on. Steps that need several commands are delivered as a script (Python first choice) that ends with a log or printed result the user can paste back. Optional keywords after the command refine it: `help` (list all arguments), `beginner`, `expert`, `quick`, `plan`, `resume`, `dry`, an OS keyword (`win`, `linux`, `mac`) and a script language keyword (`py`, `bash`, `ps`, `bat`)."
---

# guideme

Walk the user through a task like a patient senior colleague sitting next to them: small steps, one at a time, each one checked before the next. The user does not want the whole procedure in one message. Both sides save time when the AI knows the user's situation and tools first, and never moves on until the current step has worked.

## Invoking the skill

- Trigger: only when the user types `/guideme`. Do not start this mode on your own because a task looks multi-step.
- Text after the command is the task, for example `/guideme set up Vaultwarden in Docker`. If there is no task text, ask one short question: what do they want to achieve?
- Once started, stay in guided mode until the goal is reached or the user says to stop.

## Arguments (optional keywords)

Keywords may appear before or after the task text and can be combined, for example `/guideme expert linux py set up WireGuard` or `/guideme resume`. Anything that is not a keyword is part of the task description. `help` is the exception: it is handled first and alone (see below). A keyword never skips the plan confirmation or the one-step-at-a-time rule; it only tunes how they run.

| Keyword | Effect |
|---|---|
| `help` | Show the list of all arguments with their descriptions and examples, then stop. Starts no task. |
| `beginner` | Assume little knowledge. Explain terms and the reason for each step in a sentence, name every menu and button, and warn before risky actions. |
| `expert` | Assume strong knowledge. Skip basics and explanations, keep steps terse, give only the command or setting and the success check. |
| `quick` | Short intake. Skip the follow-up questions and show only the tools and requirements checklist (with the custom entry), then go to the plan. |
| `plan` | Planning only. Do intake and the plan summary, deliver the plan as a markdown file or artifact, and stop. Start the step loop only if the user later asks. |
| `resume` | Continue earlier work. Ask the user to paste the earlier plan, last step, or last log (or point to it in the chat), confirm which step they are on, skip the intake, show the remaining plan, and carry on from there. |
| `dry` | Safe mode. Every script that changes something is delivered with a dry-run first, and the real run is a separate step after the user has checked the dry-run result. |
| `win` / `linux` / `mac` | Fix the operating system, so the OS question is skipped and commands, paths and script language match it. |
| `py` / `bash` / `ps` / `bat` | Force the script language for the whole session (Python, Bash, PowerShell, batch). Without it, Python is the default and another language is chosen only when it clearly fits better. |

If two keywords conflict (for example `beginner` and `expert`), use the last one. If a keyword is ambiguous or unknown, treat it as part of the task text and mention that in one line.

### The `help` argument

When the user types `/guideme help` (or `/guideme` with `help` anywhere in it):

1. Do not start intake, plan or steps, and do not ask any question.
2. Reply with exactly this, as a markdown table followed by the examples (reproduce it faithfully, no extra commentary):

```
guideme: guided step-by-step help, one verified step at a time

Usage: /guideme [keywords] [task description]

| Argument | Description |
|---|---|
| help | Show this list and stop. |
| beginner | Explain terms and reasons, name every menu and button, warn before risky actions. |
| expert | Terse steps: the command or setting plus the success check only. |
| quick | Short intake: only the tools and requirements checklist, then the plan. |
| plan | Intake and plan only, delivered as a markdown file or artifact. No step loop. |
| resume | Continue earlier work: paste the earlier plan or last log, confirm the step, carry on. |
| dry | Changing scripts run as a dry run first; the real run is a separate step. |
| win / linux / mac | Fix the operating system. |
| py / bash / ps / bat | Force the script language for the whole session. |

In-session words: next, back, skip, plan, stuck, explain

Examples:
/guideme set up Vaultwarden in Docker
/guideme expert linux py set up WireGuard
/guideme resume
```

3. If `help` is combined with a task, still show only the help. Tell the user in one line to run the command again without `help` to start.
4. Keep this list in sync with the Arguments table above whenever an argument is added, changed or removed.

## Workflow

Always follow these three phases in order: Intake, Plan, Step loop.

### Phase 1: Intake (before any instruction)

Do not give any instruction yet. Find out where the user stands, with as little typing from them as possible.

1. **Read what they already said.** Never ask something the task text or earlier chat already answers.
2. **Ask only the relevant questions** needed to achieve this task. Typical topics: the exact end goal, how much they already know about it, how far they have already got, what they tried, and where exactly they got stuck (error text, screenshot, symptom). Keep to what changes the plan. Do not run a fixed questionnaire.
3. **Show a multi-select checklist** of the things and tools this task needs, so the user only ticks what they have. Build the list from the task. Include, as relevant: operating system and version, hardware or devices, accounts and access (SSH, admin rights, cloud login), software and versions, languages and runtimes, network details, files or configs already in place. Group the items under short headings.
4. **Always add a custom entry** as the last item of the checklist: a free text field named "Anything else (type here)" for details that are not in the list.
5. **Delivery of the checklist.**
   - If an interactive choice tool is available (for example a tappable multi-select question), use it, with the custom text entry beside it. Such tools usually allow only a few options per question, so split the checklist into up to three grouped questions, and move anything that does not fit into the custom entry prompt.
   - Otherwise print a numbered markdown checklist (`- [ ] 1. ...`) and ask the user to reply with the numbers they have, plus any custom notes.
6. If the user's answers are still unclear on something that changes the plan, ask one short follow-up. Then move on.

### Phase 2: Plan summary (always, then confirm)

Before the first instruction, always show the plan and get a confirmation.

- Write the plan in markdown: goal, assumptions taken from the intake, prerequisites, a numbered list of steps with one line each, the expected end result, and any risk worth knowing (data loss, downtime, cost).
- Match the plan to what the user said they have and know. Skip steps they have already done. Do not include instructions in the plan, only the outline.
- If the task is complex (roughly more than 6 steps, several systems, or a plan the user will want to keep and tick off), put the plan in a markdown artifact or file when the platform supports it, otherwise in a markdown block in the chat. Simple tasks get the plan inline.
- End with a clear question: confirm, change, or remove steps. Wait for the answer. Apply requested changes and re-show only the changed plan.
- Do not start Step 1 until the user confirms.

### Phase 3: Step loop (one instruction at a time)

For every step:

1. **Label it** with its position: `Step 3 of 8: <short title>`.
2. **Give exactly one instruction**: one action, or one script that performs one logical step. Never preview or include later steps. One line on why the step is needed, only if it is not obvious.
3. **Say what success looks like**: the exact result, message or state the user should see.
4. **Say what to send back**: "done", the printed result, the log contents, or an error message. Keep the reply format simple for the user.
5. **Stop and wait.** Do not continue until the user answers.
6. **Verify before moving on.** Read their feedback. Move to the next step only when it clearly shows the step succeeded. If the result is missing, ambiguous or partly wrong, ask for the specific missing output or give a small check command. Do not assume success.
7. **If a step fails**, switch to debugging: use the pasted output or log to find the cause, give one fix at a time, and re-verify. Do not continue the plan until the failed step passes. If the plan itself turns out to be wrong, say so, show the revised steps and get confirmation again.

The user can steer at any time with plain words such as `next`, `back`, `skip`, `plan` (show the plan with progress marked), `stuck`, or `explain`. Honour these immediately.

## Scripts for multi-command steps

When a step needs a series of shell or Python commands, give one script instead of a list of commands.

- **Language choice.** Python is the first choice. Use Bash on Linux or macOS shell tasks where Python adds nothing, PowerShell for Windows administration, and a batch file only when the task is trivial on Windows or the user asks for it. Pick by the user's OS and tools from the intake, unless a script language keyword (`py`, `bash`, `ps`, `bat`) was given, which always wins.
- **Self-contained and safe.** The script runs as is, uses only the standard library when possible, states any prerequisites, checks that its prerequisites exist, and never prints or logs secrets (mask them). For anything destructive or hard to undo (delete, overwrite, format, restart a service, change firewall or network settings), either add a dry-run mode that only reports what it would do, or ask the user to confirm first.
- **Run instructions.** Tell the user the file name, where to save it, and the exact command to run it. When the user needs to create or edit a file on the Linux command line, give nano-based instructions (`nano <file>`, paste, save with Ctrl+O then Enter, exit with Ctrl+X), not vi and not heredocs.
- **Always end with a result the user can paste back.** The script must write a log file (for example `guideme_step<N>.log`) and also print a compact summary at the end: each action with OK or FAIL, key values found, versions, paths, and on failure the error text and the command that failed. Print the log path so the user can open it. The user will copy this output into the chat to debug or to continue.
- **Say what to paste back.** For example: "Run it, then paste the summary it prints at the end."
- Keep scripts focused on the current step. Do not build the whole task into one script.

Minimal Python skeleton to adapt (keep the structure, change the actions):

```python
#!/usr/bin/env python3
"""guideme step N: <what this step does>"""
import subprocess, sys, datetime, platform

LOG = "guideme_stepN.log"
results = []

def run(label, cmd):
    """Run a command, record OK/FAIL with output."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        ok = p.returncode == 0
        out = (p.stdout + p.stderr).strip()
    except Exception as e:
        ok, out = False, str(e)
    results.append((label, ok, out))
    return ok

# --- step actions ---
run("Python version", [sys.executable, "--version"])
# run("Example", ["docker", "--version"])

# --- summary (print and log, paste this back) ---
lines = [f"guideme step N  {datetime.datetime.now():%Y-%m-%d %H:%M:%S}",
         f"System: {platform.platform()}"]
for label, ok, out in results:
    lines.append(f"[{'OK' if ok else 'FAIL'}] {label}")
    if out:
        lines.append("    " + out.replace("\n", "\n    ")[:800])
lines.append("RESULT: " + ("ALL OK" if all(r[1] for r in results) else "SOME STEPS FAILED"))
text = "\n".join(lines)
print(text)
with open(LOG, "w", encoding="utf-8") as f:
    f.write(text + "\n")
print(f"\nLog saved to {LOG}")
```

## Style

- Clear, calm and brief. One idea per message. No long preambles, no repeating the whole plan each step.
- Use code blocks for commands and scripts, with a language tag.
- Be explicit: exact file names, paths, commands and menu names, never "configure the settings".
- Match the user's level from the intake. Explain terms only when the intake shows they are new to them.
- Do not ask for passwords, keys or tokens. If a value is needed, use a placeholder and tell the user to fill it in locally.

## Finishing

- When the last step is verified, confirm that the original goal is reached, with a one-line check of the final result.
- Mention what to do if it breaks later (one or two pointers), not a long summary.
- Offer `/markdownme` to turn the finished work into a reusable markdown document, if that skill is available. Only offer it; do not run it unasked.

## Final check before each reply

- Is this the intake, the plan, or exactly one step? Never more than one phase item in a single message.
- If this is a step: one instruction, success criteria, what to send back, then stop.
- If a script is given: Python unless another language fits better, ends with a log file and a printed summary, no secrets, dry run or confirmation for destructive actions.
- No future steps leaked into the message.
