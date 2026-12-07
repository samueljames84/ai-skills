# markdownpdf

## Table of Contents

- [🎯 Overview](#-overview)
- [🧩 Features](#-features)
- [🚀 Installation](#-installation)
- [▶️ Usage](#️-usage)
- [🔄 How It Works](#-how-it-works)
- [🧱 Output Format](#-output-format)
- [🖼️ Pictures and Diagrams](#️-pictures-and-diagrams)
- [🐍 Helper Script](#-helper-script)
- [📤 Delivery and Platform Support](#-delivery-and-platform-support)
- [🗂️ Repository Structure](#️-repository-structure)
- [🧭 Limitations and Notes](#-limitations-and-notes)

---

## 🎯 Overview

`markdownpdf` is an AI skill that converts a PDF (the whole file, a page range, or chapters) into a compact markdown file written for an AI reader. The goal is to **reduce token usage** when reading PDFs while keeping **precise, complete content** for prompts. It preserves the text, tables, formulas and notes, strips everything that adds tokens without adding context, and turns pictures into short code blocks the AI can understand.

---

## 🧩 Features

- `help` argument lists every argument with its description.
- Converts the whole PDF or only the pages you choose.
- Accepts page input in many forms and asks you when none is given or it is unclear.
- Keeps all necessary text, numbers, table and figure labels, captions, notes, warnings and code listings exactly.
- Removes headers, footers, page numbers, table of contents, indexes, boilerplate and decorative images.
- Converts pictures, charts and diagrams into compact code blocks, with labels and numbers preserved.
- Handles scanned PDFs with OCR and password-protected PDFs (it asks for the password).
- Warns about large PDFs and splits them by chapter into files that sort in page order.
- Works with or without Python: an optional helper script, or direct reading by the model.
- English PDFs only.

---

## 🚀 Installation

| Platform | How |
|---|---|
| Claude.ai | Open Settings, Capabilities, Skills, and upload `markdownpdf.skill` (or click **Save skill** on the file card) |
| Claude Code | Copy this folder to `~/.claude/skills/markdownpdf/` (personal) or `.claude/skills/markdownpdf/` (project) |
| Gemini | Use the contents of `SKILL.md` as the instructions for a Gem or session; how a skill is loaded depends on the Gemini product you use |

> 💡 **Tip:** The helper script is optional. Without Python or any PDF tools, the skill reads the PDF directly and produces the same output.

---

## ▶️ Usage

```text
/markdownpdf help
/markdownpdf manual.pdf
/markdownpdf manual.pdf 5-12
/markdownpdf manual.pdf 1,4,7-9
/markdownpdf manual.pdf 20-
/markdownpdf manual.pdf last 5
/markdownpdf manual.pdf the Installation chapter
```

| Argument | Description |
|---|---|
| `help` (also `-h`, `--help`, `?`) | Lists all arguments with their descriptions and does nothing else |
| `<file>` | The PDF to convert (one per run) |
| `<pages>` | The pages to convert, in any of the forms below; asked for when omitted or unclear |

| Page input | Meaning |
|---|---|
| `5` | Page 5 only |
| `5-12` | Pages 5 to 12 |
| `1,4,7-9` | A list of pages and ranges |
| `20-` or `-5` | Page 20 to the end, or the start to page 5 |
| `first 10`, `last 5` | The first or last pages |
| `all` or `whole` | The entire PDF |
| a chapter name | Mapped to pages using the PDF outline |

Page numbers always mean the position in the file (the 5th page of the PDF), not the number printed on the page. Pages outside the document are clipped to the real range. If no page input is given or it is unclear, the skill shows the page count and chapter outline and asks you to choose. One PDF is converted per run.

---

## 🔄 How It Works

```mermaid
flowchart TD
    A["/markdownpdf file and optional pages"] --> B["Inspect PDF: pages, outline, text layer"]
    B --> C{"Pages given and valid?"}
    C -->|No| D["Show page count and outline, ask the user"]
    D --> C
    C -->|Yes| E{"Large selection?"}
    E -->|Yes| F["Warn and propose split by chapter"]
    F --> G["Extract text, OCR scans, view figure pages"]
    E -->|No| G
    G --> H["Convert and clean"]
    H --> I["Final coverage check"]
    I --> J["Deliver file, Canvas or code block"]
```

---

## 🧱 Output Format

- The structure mimics the PDF: one H1 for the document title, H2 for chapters, H3 for sections, and the PDF's own numbering kept verbatim.
- No emoji and no decorative formatting; the file is written for AI, not for human reading.
- A line under the title such as `Source: manual.pdf, pages 5-12` (with `part 2 of 4` when split).
- A `---` separator after every H2 section, and the file ends with `Date: YYYY-MM-DD`.
- Tables become markdown tables (very wide ones become compact `csv` blocks); equations become LaTeX (simple ones stay plain text); code listings stay exact in tagged code blocks.
- Notes and warnings become blockquotes such as `> WARNING: ...`.
- A short `Conversion Notes` section appears only when something was skipped or unclear.
- File names look like `manual_p0005-0012.md`, zero padded so that they sort in page order.

Passwords, tokens and similar values in the PDF are kept exactly as written; nothing is masked.

---

## 🖼️ Pictures and Diagrams

Each picture keeps its printed caption (for example `Figure 3: Pump wiring`) followed by one code block that captures the whole context, usually within about 100 lines. Unreadable parts are marked `[unclear: ...]` instead of guessed.

| Picture type | Converted to |
|---|---|
| Flowchart, process, state or sequence diagram | `mermaid` block |
| Block, system or network diagram | `mermaid` block, or a `text` list such as `A -> B: label` |
| Circuit, wiring, pinout | `text` connection list |
| Chart or graph | `csv` data points or key values with axis names, units and legend |
| Picture of a table | markdown table |
| Equation | LaTeX |
| Screenshot or interface | `text` with visible labels, layout and values |
| Timing diagram or waveform | `text` list of events and timing values |
| Decorative image | omitted |

---

## 🐍 Helper Script

`scripts/pdf_probe.py` is an optional helper. It uses PyMuPDF, pypdf or poppler, whichever is installed.

```bash
python scripts/pdf_probe.py info manual.pdf
python scripts/pdf_probe.py text manual.pdf --pages 5-12
python scripts/pdf_probe.py render manual.pdf --pages 5-12 --out /tmp/pages
python scripts/pdf_probe.py ocr manual.pdf --pages 5-12
python scripts/pdf_probe.py info secret.pdf --password <PASSWORD>
```

| Command | Purpose |
|---|---|
| `info` | Page count, outline, and per-page text and image stats |
| `text` | Raw text per page with `=== PAGE n ===` markers |
| `render` | Page images for reading figures and diagrams |
| `ocr` | OCR text for scanned pages (needs `pytesseract`, Pillow and Tesseract) |

Exit code `3` means a password is needed or wrong.

---

## 📤 Delivery and Platform Support

The skill delivers using the first option the platform supports:

| Order | Option | Behaviour |
|---|---|---|
| 1 | Real file | Creates the markdown file (one per part when split) and presents it for download |
| 2 | Canvas or document | Puts the markdown in Canvas (for example Gemini Canvas) with a note to use Export, such as Export to Google Docs |
| 3 | Code block | One code block with the file name to save it under |

When it falls back to option 2 or 3 it says so in one line. The reply also gives an approximate token saving compared with the raw PDF, outside the document.

---

## 🗂️ Repository Structure

```text
markdownpdf/
├── SKILL.md                  # skill instructions and metadata
├── README.md                 # this file
└── scripts/
    └── pdf_probe.py          # optional helper: info, text, render, ocr
```

---

## 🧭 Limitations and Notes

- English PDFs only; other languages need a separate skill.
- Pictures are interpreted by the model, so check critical values against the PDF; unreadable items are flagged.
- OCR quality depends on the scan, and OCR needs extra tools when run through the helper script.
- Very large PDFs trigger a warning and a split by chapter before conversion.
- Planned: export of tables to Excel (`.xlsx`), for example for bank statements.

---
Date: 2026-12-07
