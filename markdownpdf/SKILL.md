---
name: markdownpdf
description: Convert a PDF (whole file, a page range, or chapters) into a compact, AI-friendly markdown file that keeps all necessary content while using far fewer tokens than reading the raw PDF, so it can be used as precise context in later prompts. Use this skill whenever the user types /markdownpdf (with or without a file and page numbers), or asks to convert, extract, read efficiently, compress, or "turn this PDF into markdown" for use with AI, even if they do not say "markdown". Pictures, diagrams, charts and formulas are converted into short code blocks the AI can understand. English PDFs only. `/markdownpdf help` lists all arguments.
---

# markdownpdf

Convert a PDF into one markdown file written for an AI reader, not a human one. Goal: keep every piece of necessary content (text, numbers, tables, figure information, formulas, notes) while dropping everything that costs tokens without adding context. Preserving content always beats making the file short.

## Critical rules

- Write only what is in the user's PDF. Never invent, guess or "complete" values, and never output placeholders. If you cannot open or read the PDF (no file attached, no access), say so in one sentence and ask the user to upload it.
- English only. If the selected pages are not in English, stop, say that this skill handles English PDFs only (other languages need their own skill), and do not convert. Isolated foreign words inside English text are fine.
- One PDF per run. If several are given, ask which one to convert first.

## Invoking

`/markdownpdf <file> [pages]`, or a natural request such as "convert pages 5 to 12 of manual.pdf to markdown".

Accept page input in any form and interpret it generously: `5`, `5-12`, `1,4,7-9`, `20-` (page 20 to the end), `-5` (start to 5), `first 10`, `last 5`, `pages 5 to 12`, `all` or `whole`, or chapter and section names (map them to pages using the PDF outline or headings). Page numbers always mean the physical position in the file (the 5th page of the PDF), not the number printed on the page.

If no page input is given, or it cannot be understood, do not guess. Show the page count and the chapter outline (when the PDF has one) and ask whether to convert the whole PDF or which pages. Use the platform's choice or question tool when it has one. If the PDF is password protected, ask the user for the password. Pages outside the document are clipped to the real range and mentioned in the notes.

## Help argument

If the argument is `help` (also `-h`, `--help` or `?`), do not open any PDF and do not convert anything. Reply with the block below as normal chat text, then stop:

```text
/markdownpdf: convert a PDF into compact, AI-friendly markdown

Arguments
  help          Show this list (also -h, --help, ?) and do nothing else
  <file>        The PDF to convert (one PDF per run); upload or attach it if it is not in the chat
  <pages>       Which pages to convert; if omitted or unclear, you are asked to choose
                  5            page 5
                  5-12         pages 5 to 12
                  1,4,7-9      a list of pages and ranges
                  20-  / -5    page 20 to the end / the start to page 5
                  first 10, last 5
                  all, whole   the entire PDF
                  <chapter>    a chapter or section name, mapped to pages using the PDF outline

Notes
  - Page numbers are the position in the file (the 5th page of the PDF), not the printed number.
  - Pages outside the document are clipped to the real range.
  - Password-protected PDFs: you are asked for the password.
  - English PDFs only. Large selections are split by chapter after a warning.

Examples
  /markdownpdf manual.pdf
  /markdownpdf manual.pdf 5-12
  /markdownpdf manual.pdf the Installation chapter
```

## Workflow

1. **Locate the PDF.** If none is available, ask for it.
2. **Inspect it:** page count, outline, whether pages have a text layer, whether they contain figures.
3. **Resolve the page selection** (ask if needed, see above).
4. **Check size.** If the selection is more than about 50 pages, or the output would clearly exceed about 30,000 tokens, warn the user and propose splitting by chapter into several files. Wait for confirmation before converting.
5. **Check the language** of the selected pages (English only).
6. **Extract:** read the text layer; run OCR for pages without one; look at the page image for any page with figures, diagrams, charts, equations, or tables that extracted badly.
7. **Convert and clean** following the rules below.
8. **Final check** (below), then save and deliver.

## Tools

Use whatever works, in this order, and fall back without fuss:
1. The helper script `scripts/pdf_probe.py` when Python is available. It has `info` (pages, outline, text-layer stats), `text --pages SPEC`, `render --pages SPEC --out DIR` (page images) and `ocr --pages SPEC`. It uses PyMuPDF, pypdf or poppler, whichever is installed, and takes `--password`. Run `python scripts/pdf_probe.py -h` for details.
2. Command line tools or libraries already present (`pdftotext`, `pdftoppm`, `pdfplumber`, `pypdf`, `pytesseract`).
3. With no Python or tools at all, read the PDF directly with the model's own PDF and image understanding. The workflow and output are identical.

Render a page image only when the page needs it (figures, diagrams, charts, equations, badly extracted tables), because images cost far more tokens than text.

## What to keep and what to remove

Keep, exactly and completely:
- All body text, headings with their numbering, steps, specifications, values, units, part numbers, identifiers, commands and code.
- Table content, plus table and figure labels, numbers and captions, so the user can find them in the PDF.
- Notes, warnings and cautions, footnotes, definitions, and the text of cross-references.
- Passwords, tokens, keys and similar values exactly as written. Do not mask anything.

Remove:
- Running headers and footers, page numbers, watermarks, blank pages and "intentionally left blank" pages.
- The table of contents, lists of figures and tables, and back-of-book indexes.
- Copyright and legal boilerplate, marketing text, and repeated logos.
- Decorative images, stock photos and anything that carries no information.
- Page numbers inside cross-references ("see Section 4.2 on page 45" becomes "see Section 4.2").

Repair extraction damage: join words split by line-end hyphens, restore reading order in multi-column layouts, merge paragraphs broken by page breaks, and move footnotes to the end of their section.

## Output format

Write for an AI reader: plain, compact, no emoji, no decorative formatting, no blank-line padding.

**Structure.** Mimic the PDF structure and keep its own titles and numbering verbatim (for example `3.2 Installation`). Use one H1 for the document title (taken from the first page, the metadata, or the file name), H2 for chapters, H3 for sections, H4 and below for deeper levels. This holds even when the page range starts in the middle of a chapter.

**Header line.** Directly under the H1 add one line: `Source: manual.pdf, pages 5-12` (for split files: `Source: manual.pdf, pages 5-12, part 2 of 4`).

**Separators and ending.** End every H2 section with a `---` line. The file ends with the last separator, then `Date: YYYY-MM-DD` (the conversion date) on the next line, and nothing after it.

**Elements**
- Tables: markdown tables, with the caption line above (`Table 4: Pin assignment`). For tables wider than about 8 columns use a compact `csv` code block with a header row.
- Equations: LaTeX (`$...$`, `$$...$$`) for real equations; plain text such as `V = I x R` for simple ones. Equations shown as pictures also become LaTeX.
- Code or command listings: exact, in a code block with a language tag.
- Notes and warnings: blockquotes in the PDF's own wording, such as `> WARNING: ...`, `> NOTE: ...`, `> CAUTION: ...`.
- Footnotes: keep the marker in the text as `[1]` and list `Footnote 1: ...` at the end of the section.

**Figures, diagrams and pictures.** Put the caption exactly as printed (`Figure 3: Pump wiring`) on its own line, followed by one code block that captures the whole context of the picture in the most compact form an AI can read. Capture every label, value, unit, direction, connection, legend, axis name and range, and every decision branch. Completeness matters more than length: aim for at most about 100 lines per picture, and exceed that only when the content needs it. Never invent values; mark anything unreadable as `[unclear: <what is visible>]`. Do not add diagrams that are not in the PDF and do not save the original images.

| Picture type | Convert to |
|---|---|
| Flowchart, process, state or sequence diagram | `mermaid` block |
| Block, system or network diagram | `mermaid` block, or a `text` list such as `A -> B: label` |
| Circuit, wiring, pinout | `text` connection list such as `U1.pin3 -> J2.1 (24V)` |
| Chart or graph | `csv` data points or key values, plus axis names, units, legend and trend |
| Picture of a table | markdown table |
| Equation | LaTeX |
| Screenshot or interface | `text` with the visible labels, layout, menu path, fields and values |
| Timing diagram or waveform | `text` list of events with their timing values |
| Annotated photo | `text` list of the numbered or labelled parts |
| Decorative image | omit |

**Conversion notes.** Only when something was skipped or is unclear, add a short `## Conversion Notes` section near the end (with its separator) listing it, for example pages clipped to the real range, pages that could not be read, or items marked `[unclear]`. Refer to physical page numbers here. Skip the section when there is nothing to report.

**Reuse section.** Add a short final section, `## Reuse` (with its separator), containing a small `text` block the user can paste into a new chat, for example: `Use the attached markdown as the reference for <TOPIC>. Answer only from it and tell me when something is not covered.` Keep it to two or three lines.

## File names and splitting

Name the file `<pdf-slug>_p<start>-<end>.md` with the pages zero padded to four digits and the slug in lowercase with hyphens, for example `manual_p0005-0012.md`. Alphabetical order then matches page order. When splitting a large PDF by chapter, create one file per part (`manual_p0001-0040.md`, `manual_p0041-0090.md`, ...). Each part has the same H1, its own `Source` line with the part number, and only its own chapters.

## Final check before delivering

- Every paragraph, table, figure and formula in the selected pages is represented, with labels and numbers intact.
- No headers, footers, page numbers, table of contents or boilerplate remain, and nothing was invented.
- Values, identifiers and code are exact.
- Structure follows the PDF, `Source` line present, separator after every H2, date line last.

If a gap cannot be resolved from the PDF, say so in the notes section rather than guessing.

## Delivery

Always deliver the result. Use the first option below that the platform supports:

1. **A real file.** If you can create files (a file-writing tool, an artifact tool, or code execution that saves a file), create the markdown file named as described in File names and splitting (one file per part when split) and present it so the user can download it. An artifact view is not required.
2. **Canvas or document.** If you cannot create files but can open a Canvas or document (for example Gemini Canvas), put the full markdown there and tell the user to use its Export or Share option (for example Export to Google Docs), or to copy it.
3. **Code block.** Otherwise output the complete markdown in one code block and state the file name to save it under.

When you use option 2 or 3, say so in one short line, for example "I can't create a downloadable file here, so the markdown is in Canvas; use Export to save it." On Gemini on the web, try option 1 (code execution) first, then Canvas. Never end with only a summary and no delivered content.

Keep the reply short: file name or names, pages covered, and an approximate token saving compared with the raw PDF (estimate with about 4 characters per token, or about 1,600 tokens per page for scanned pages read as images, for example "about 60% fewer tokens"). Say it is an estimate. Put this figure in the reply only, never inside the document.
