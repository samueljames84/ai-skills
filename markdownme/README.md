# markdownme

## Table of Contents

- [🎯 Overview](#-overview)
- [🧩 Features](#-features)
- [🚀 Installation](#-installation)
- [▶️ Usage](#️-usage)
- [🔄 How It Works](#-how-it-works)
- [🧱 Output Format](#-output-format)
- [📤 Delivery and Platform Support](#-delivery-and-platform-support)
- [🗂️ Repository Structure](#️-repository-structure)
- [🛠️ Customising](#️-customising)
- [🧭 Limitations and Notes](#-limitations-and-notes)

---

## 🎯 Overview

`markdownme` is an AI skill that turns a long chat into one clean, professional markdown document. Fine-tuning a task with an AI assistant takes many prompts and answers; once the task is done, the important results are buried in scrollback. This skill reads the whole conversation and keeps only the **final outputs** and the **steps taken to reach them**, ready to read later or reuse in future prompts.

---

## 🧩 Features

- Reads the entire conversation and keeps only the final working output, the steps followed, key decisions and relevant context.
- Discards chatter, failed attempts, earlier versions and test inputs and outputs (unless needed for debugging).
- Produces structured documentation: tables, callouts, code blocks, and mermaid diagrams where they add value.
- Masks secrets such as passwords, keys and tokens.
- Saves long scripts (over about a page) as separate files and references them by name.
- Stops and asks when the task is unfinished or something is unclear, instead of guessing.
- `help` argument lists every argument with its description.
- Optional `reuse` keyword adds a detailed, ready-to-paste prompt for continuing the work in a new chat.
- Updates the previous document when run again in the same chat.

---

## 🚀 Installation

| Platform | How |
|---|---|
| Claude.ai | Open Settings, Capabilities, Skills, and upload `markdownme.skill` (or click **Save skill** on the file card) |
| Claude Code | Copy this folder to `~/.claude/skills/markdownme/` (personal) or `.claude/skills/markdownme/` (project) |
| Gemini | Use the contents of `SKILL.md` as the instructions for a Gem or session; how a skill is loaded depends on the Gemini product you use |

> 💡 **Tip:** Keep the skill name and folder name `markdownme` unchanged when updating, otherwise the update installs as a separate skill.

---

## ▶️ Usage

Run the command at the end of a chat, after the task is done:

```text
/markdownme help
/markdownme
/markdownme focus on the nginx config
/markdownme reuse
/markdownme reuse focus on the nginx config
```

| Argument | Effect |
|---|---|
| `help` (also `-h`, `--help`, `?`) | Lists all arguments with their descriptions and does nothing else |
| none | Summarises the whole conversation |
| free text, such as `focus on the nginx config` | Gives that topic more depth and trims the rest, while still covering the whole purpose |
| `reuse` | Adds the final `How to Reuse This Document` section with a detailed prompt in a code block; without it, that section is never added |

Natural requests such as "summarise this chat as markdown" also trigger the skill.

---

## 🔄 How It Works

```mermaid
flowchart TD
    A["/markdownme with optional focus or reuse"] --> B["Read the whole chat"]
    B --> C{"Task finished?"}
    C -->|No| D["List incomplete items and ask the user"]
    D --> C
    C -->|Yes| E{"Anything unclear?"}
    E -->|Yes| F["Ask one short question"]
    F --> E
    E -->|No| G["Select content: final outputs and steps"]
    G --> H["Write the markdown"]
    H --> I["Final coverage check"]
    I --> J["Deliver file, Canvas or code block"]
```

---

## 🧱 Output Format

- Exactly one H1, the topic name, with no emoji.
- H2 sections, each starting with an emoji that matches its meaning (no repeats within a document); optional H3 for sub topics.
- Table of contents when there are more than 4 H2 sections.
- A `---` separator after every H2 section.
- The document ends with the last separator, then `Date: YYYY-MM-DD` on the next line, and nothing after it.
- Code blocks always carry a language tag, and notes use callouts such as `> ⚠️ **Warning:**` and `> 💡 **Tip:**`.
- File name: `markdownme-<topic-slug>-<YYYY-MM-DD>.md`.

`references/example-output.md` shows the finished look on an unrelated sample subject.

---

## 📤 Delivery and Platform Support

The skill delivers using the first option the platform supports:

| Order | Option | Behaviour |
|---|---|---|
| 1 | Real file | Creates the `.md` file and presents it for download, plus an artifact where supported |
| 2 | Canvas or document | Puts the markdown in Canvas (for example Gemini Canvas) with a note to use Export, such as Export to Google Docs |
| 3 | Code block | One code block with the file name to save it under |

When it falls back to option 2 or 3 it says so in one line.

---

## 🗂️ Repository Structure

```text
markdownme/
├── SKILL.md                      # skill instructions and metadata
├── README.md                     # this file
└── references/
    └── example-output.md         # style example only, never returned as output
```

---

## 🛠️ Customising

All behaviour lives in `SKILL.md`. To change the skill:

1. Edit the matching rule in `SKILL.md` (keep the front matter `name: markdownme`).
2. Keep `references/example-output.md` marked as a style example only.
3. Re-package or re-upload the skill and test it at the end of a finished chat.

> ⚠️ **Warning:** Do not remove the rule that forbids returning the example file. Without it, some models return the example instead of summarising the chat.

---

## 🧭 Limitations and Notes

- The skill needs access to the earlier messages of the conversation; if the platform only passes the latest message, it asks you to paste the conversation.
- Quality depends on the length and clarity of the chat; very long chats may need a focus argument.
- File creation differs by platform, so the delivery fallback may apply.
- Output is English only.

---
Date: 2026-12-07
