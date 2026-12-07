---
name: markdownme
description: Turn a long AI chat into a clean, professional markdown document that captures the final outputs and the steps taken to reach them, so the user never has to scroll back through the conversation. Use this skill whenever the user types /markdownme (with or without arguments), or asks to summarise, document, wrap up, export, or "save as markdown" the work done in the current chat, even if they don't say "markdown". Also use it when the user says a task is finished and wants the important results, final scripts, settings or instructions pulled out for later reuse in future prompts. The optional keyword `reuse` adds a detailed ready-to-paste reuse prompt, and `/markdownme help` lists all arguments.
---

# markdownme

Condense the whole conversation into one reusable markdown document. The reader is the user (or a future AI chat) coming back later who wants the final answer and how it was reached, not the history of the conversation. Short, accurate and well organised beats long and complete.

## Critical: the output must come from THIS conversation

- The document is written from the content of the current chat. Never output the example file, never reuse its title, sections, commands or sample values (it is about an unrelated Nginx setup and exists only to show the style).
- You need the earlier messages of the conversation to do this. If you cannot see them (for example the platform only passes the latest message), do not fall back to the example. Say so in one sentence and ask the user to paste the conversation or the relevant parts, then continue.
- Before delivering, check that the H1 and every H2 describe the user's actual task.

## Invoking the skill

- Trigger: `/markdownme`, or a natural request such as "summarise this chat as markdown".
- Optional arguments after the command narrow the emphasis, for example `/markdownme focus on the nginx config` or `/markdownme keep it to the deployment steps`. Treat the argument as a priority hint: give that topic more depth and trim the rest. Still make sure the document covers the whole purpose of the task.
- The keyword `reuse` (for example `/markdownme reuse`, or combined with a focus such as `/markdownme reuse focus on the nginx config`) adds the "How to Reuse This Document" section. Without that keyword, never add it.
- With no arguments, summarise the entire conversation.

## Help argument

If the argument is `help` (also `-h`, `--help` or `?`), do not read the conversation and do not create any document. Reply with the block below as normal chat text, then stop:

```text
/markdownme: turn this chat into a clean markdown document

Arguments
  help          Show this list (also -h, --help, ?) and do nothing else
  reuse         Add the final "How to Reuse This Document" section with a detailed, ready-to-paste prompt
  <free text>   Focus the document on a topic, for example: focus on the nginx config
  (no argument) Summarise the whole conversation

Arguments can be combined, for example: /markdownme reuse focus on the nginx config

Examples
  /markdownme
  /markdownme focus on the deployment steps
  /markdownme reuse
```

## Workflow

1. **Read the entire conversation first**, start to end. Later messages often override earlier ones, so decide what is final only after reading everything.
2. **Check whether the task is finished.** If anything is unresolved (an error still open, a step not completed, a question the user never answered, a feature half built), do not write the document yet. List the incomplete items briefly and ask the user whether to proceed anyway, wait, or leave them out.
3. **Ask when in doubt.** If the topic name, scope, or which of several versions is the final one is unclear, ask one short, specific question before writing. Do not ask questions whose answers are already in the chat.
4. **Pick the topic name** (becomes the H1). Make it short and descriptive, with no emoji.
5. **Select the content** using the keep/discard rules below.
6. **Structure and write** the document using the format rules below.
7. **Run the final check** (see below), fix gaps, then deliver.

## What to keep and what to discard

Keep, because this is what makes the document useful later:
- The final working output: code, configuration, commands, prompts, settings, values, decisions.
- The steps actually followed to get there, in order, written as clear instructions.
- Decisions together with the reason behind them, when the reason would help someone repeat or adapt the task.
- Relevant environment and context: tools, versions, hostnames, paths, platforms.
- A short gotcha or warning only when it prevents someone from repeating a real mistake.

Discard, because it only adds scrolling back in a new form:
- Back-and-forth chatter, greetings, apologies, thanks, and clarifying exchanges.
- Failed attempts and abandoned approaches (except the one-line gotcha above).
- Earlier versions of anything that was later revised. Keep only the latest version.
- Testing inputs and outputs, unless they are really needed to debug or verify the result.

Mask secrets (passwords, API keys, tokens, private keys) as `<REDACTED>` or a descriptive placeholder such as `<API_KEY>`. Keep non-secret context such as hostnames, ports and paths.

## Format rules

**Headings**
- Exactly one H1, the topic name, with no emoji. H1 is never used anywhere else.
- Break the content into H2 sections, each starting with an emoji that matches the meaning of that section (e.g. `## 🛠️ Implementation Steps`). Choose deliberately: the icon should tell the reader what the section is about at a glance, not just decorate it. Do not reuse the same emoji for two H2s in one document, avoid vague ones (✨, 📌, 💫), and put the emoji first, then one space, then the title. Useful defaults: 🎯 objective or goal, 📋 requirements, 🧰 tools or environment, 🧭 decisions, 🔄 workflow, 🛠️ steps or implementation, ⚙️ configuration, 💻 code or scripts, 🧪 testing or verification, 📊 data or results, 🔐 security, 🌐 network, 🗂️ files and structure, 📦 install or packaging, 🚀 deployment, 💾 backup, ⚠️ gotchas, 🔧 troubleshooting, 📝 notes. Pick a more specific emoji whenever the topic has an obvious one (for example 🐳 Docker, 🐍 Python, 🏠 home automation, 📡 MQTT, 🔌 hardware).
- Use H3 inside an H2 only when it helps (for example Examples, Exceptions, Edge Cases, Troubleshooting). H3 emoji are optional; add one only if it adds value.
- Structure is flexible: let the content decide the sections. Do not force a fixed set of headings.

**Separators**
- End every H2 section with a horizontal rule (`---`), including the last one.
- After the last separator, add the date line in this exact format, on the next line, and write nothing after it:

```
---
Date: YYYY-MM-DD
```

Use today's date from the conversation context. Never copy a date from the template or from an earlier document.

**Table of contents**
- Add a table of contents directly under the H1 when the document has more than 4 H2 sections. Link each H2 with anchors.

**Rich elements** (use where they add clarity, not for decoration)
- Tables for comparisons, settings, parameters and option lists.
- Blockquote callouts for notes, written like `> ⚠️ **Warning:** ...` and `> 💡 **Tip:** ...`.
- Inline code for commands, file names, values and identifiers; bold for key terms; italic for light emphasis.
- Code blocks always carry a language tag (```bash, ```python, ```yaml, ```json, and so on).
- Mermaid diagrams (flowcharts, sequence or state diagrams) wherever a process, architecture or decision flow exists and the diagram adds real value. Keep the syntax simple, wrap labels containing special characters in quotes, and skip the diagram if the content has no natural flow.

**Length and tone**
- English, concise and professional, like documentation written for a colleague.
- As long as needed to cover the whole purpose, no longer. Prefer the important material over completeness.

## Skeleton

Fill this with real content from the conversation. Placeholders in angle brackets are never kept in the output.

```markdown
# <Topic name from the chat, no emoji>

## Table of Contents
(only when there are more than 4 H2 sections)

## <emoji> <Objective or purpose of the task>
<short content>

---

## <emoji> <Section for each major part of the work>
<steps, tables, code blocks, callouts, mermaid where useful>

---
Date: <today, YYYY-MM-DD>
```

## Long code and scripts

If a script, config or code listing is longer than about one page, do not paste it into the markdown. Save it as its own file with a sensible name and refer to it by name in the document (for example "see `install_apk.py`"). Deliver those files together with the markdown. Short snippets stay inline in code blocks.

## Reuse section (only on request)

Do not add a "How to Reuse This Document" section by default. Add it only when the user passes the keyword `reuse` or clearly asks for a reusable prompt.

When requested, make it the last content section: an H2 `## 🔁 How to Reuse This Document` (with its separator, before the date line). Start with one sentence telling the user to paste the prompt into a new chat together with this document and any listed files. Then give a single ```text code block holding a thorough, self-contained prompt written as direct instructions to the AI. Explain it well: this is not a short summary. Cover, in this order:

1. **Role and goal:** what the AI should achieve and why.
2. **Context:** the environment, tools, versions, constraints and decisions from the document, so the AI does not have to ask again.
3. **Inputs to provide:** the values the user must fill in as `<PLACEHOLDERS>` and the files to attach.
4. **How to use the document:** follow the steps in order, treat the final configurations as the base, adapt only the user's values, and ask before any destructive action.
5. **Constraints and pitfalls:** the key gotchas and rules from the document.
6. **Expected output:** the format of the answer and what "done" looks like, including how to verify it.
7. **Improvement mode:** if the user reports a problem or wants a change, compare it with the document and propose the smallest change that fixes it.

A typical prompt runs 15 to 40 lines. Base every line on this conversation; never copy wording from the example file.

## Updating an existing document

If a markdownme document already exists in this conversation, update that same file by default rather than starting a new one: merge new decisions into the right sections, remove what became outdated, and refresh the date line. Create a new document only if the user asks or the topic is clearly different.

## Final check before delivering

Before delivering, quickly verify:
- The document covers the full purpose of the task and the steps needed to repeat it.
- The final versions of code, commands and settings are the ones included, with no leftover earlier versions.
- Nothing from the discard list slipped in, and no secrets are exposed.
- Format rules are met: single H1 with no emoji, a fitting and unique emoji on every H2, separator after every H2, table of contents if more than 4 H2, language tags on code blocks, date line last.
- The reuse section is present only if the user passed `reuse`, and then it is detailed (all seven parts).

If the check reveals a gap you cannot fill from the chat, ask the user rather than guessing.

## Delivery

Always deliver the result. Use the first option below that the platform supports:

1. **A real file.** If you can create files (a file-writing tool, an artifact tool, or code execution that saves a file), create `markdownme-<topic-slug>-<YYYY-MM-DD>.md` (lowercase slug with hyphens, today's date; when updating an existing document keep its file name) and present it so the user can download it. Also show it as an artifact in the chat when the platform supports artifacts, and provide any separate code files next to it.
2. **Canvas or document.** If you cannot create files but can open a Canvas or document (for example Gemini Canvas), put the full markdown there and tell the user to use its Export or Share option (for example Export to Google Docs), or to copy it.
3. **Code block.** Otherwise output the complete markdown in one code block and state the file name to save it under.

When you use option 2 or 3, say so in one short line, for example "I can't create a downloadable file here, so the markdown is in Canvas; use Export to save it." On Gemini on the web, try option 1 (code execution) first, then Canvas. Never end with only a summary and no delivered content.

Keep the reply after delivering short: one or two lines on what was produced and anything notable that was left out.

## Reference

`references/example-output.md` shows the finished look for an unrelated sample task. Open it only if you are unsure about style or layout, and never copy its content into the answer.
