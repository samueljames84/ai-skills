---
name: markdowntable
description: Extract only the tables from an uploaded PDF, Word (.docx) or image (screenshot or photo, with OCR) and deliver them as one clean markdown file, one table per table found (CSV or XLSX on request). Built mainly for bank statement transactions but works on any table. Use this skill whenever the user types /markdowntable, or asks to extract, pull out, copy or convert the table(s) or transactions from a statement, PDF, document or picture into markdown, Excel or CSV, even if they do not say "markdown".
---

# markdowntable

Turn the tables in one uploaded document into one markdown file. Everything that is not a table (letterhead, account details, summaries outside the table, paragraphs, footers, pictures) is discarded, because the user wants clean table data and nothing else. Work is mostly bank statements, so a transaction table that runs across many pages must come out as one table.

## Critical rules

- Write only what is in the document. Never invent, fix up or "complete" values. Unreadable OCR cells are marked `[?]`, never guessed.
- One file per run. If several files are attached, do not guess: ask which one to process with a clickable choice (the platform's choice tool, e.g. `ask_user_input_v0`; options are the file names, the user can type another). If no file is attached, ask for it in one sentence.
- English only (OCR is English). Table values stay exactly as printed, including account or card numbers inside descriptions: do not mask or reformat them.
- The file contains only: one H1 (document title), then for each table one H2 (the table title) and the table. No intro text, notes, summaries, dates or footers. Anything the user should know (warnings, errors, counts) goes in the chat reply.
- Never save a PDF password anywhere. Use it only for the extraction command.

## Invoking

`/markdowntable [argument]`, with the file attached, or a natural request. Arguments are case-insensitive and also understood in plain wording such as "give me excel".

| Argument | Description |
| --- | --- |
| *(none)* | Extract the tables and return a `.md` file |
| `csv` | Return a `.csv` file (several tables: a `.zip` with one CSV per table, since a CSV holds one table) |
| `excel` | Return an `.xlsx` file, one sheet per table |
| `xls` | Same as `excel`: always an `.xlsx` file, never legacy `.xls`; say so in one line |
| `xlsx` | Return an `.xlsx` file, one sheet per table |
| `help` | Show this list of arguments with their descriptions; process nothing |

### help

When the argument is `help` (or the user asks what the skill or its arguments do), reply with the table above plus two short lines: it handles one PDF, `.docx` or image per run, and only tables are extracted. Do not ask for a file, run any script or create any file. Check for `help` before anything else.

An unknown argument: show the same table and ask which one they want.

## Workflow

1. **Locate the file** (see rules above). Supported: `.pdf`, `.docx`, images (`.png .jpg .jpeg .tif .bmp .webp`). Anything else: say it is unsupported.
2. **Extract**
   `python scripts/extract_tables.py FILE > tables.json` (add `--render DIR` to also write page images for a visual check, `--password PW` for locked PDFs).
   - Exit code 3 with `PASSWORD_REQUIRED` or `WRONG_PASSWORD` on stderr: ask the user for the password in chat, then rerun with `--password`.
   - Digital PDFs use the text layer. Pages without text (scans) are OCR'd for text only and pictures are ignored. Images and screenshots are OCR'd with Tesseract.
   - Tables that continue across pages (same header repeated, or an untitled table with the same columns on the next page) are merged into one table and the repeated headers are dropped. Bank statements therefore come out as one big table.
3. **Review the JSON** (`title`, `header`, `rows`, `pages`, `detection`, `low_conf`):
   - `detection` of `ocr` or `text-alignment` is a best guess; look at the page or image yourself and confirm columns line up and nothing was split or fused. Fix cells in the JSON when the source clearly shows a different value (OCR slips like `O` for `0`, `l` for `1`).
   - Remove false tables (letterhead grids, summary strips, form layouts that are not tabular data). Keep real tables even when small.
   - Titles: use the title printed with the table. If none is printed, use a short neutral name (`Transactions` for a bank statement table, otherwise `Table N`). Never use account details as a title.
   - Multi-line cells are joined with a single space (already done). Where a use case clearly needs something else, choose the best option and say so in the chat.
   - Keep header names and column order exactly as in the source. If a table truly has no header row, generate `Column 1..N` and tell the user.
4. **No tables found** (empty `tables`, or all rejected as false): reply only "No tables to process." and stop. Do not create a file.
5. **Validate** (bank statements especially): `python scripts/validate.py tables.json`. It checks row/column consistency, unreadable dates, low-confidence OCR cells and whether the running balance equals previous balance minus debit plus credit. Fix what the source supports fixing; report the rest.
6. **Build**
   `python scripts/build_output.py tables.json --format <md|csv|xlsx> --title "<Title>" --out /mnt/user-data/outputs/<name>.<md|csv|xlsx>` (the script also accepts `xls` and `excel` and writes `.xlsx` for them; name the output file `.xlsx`)
   - H1 title: the source file name without extension, underscores and dashes turned into spaces.
   - Low-confidence cells get ` [?]` appended.
   - `--format xlsx`: one sheet per table, header bold, panes frozen. Date and number columns are written as real dates and numbers (day-first dates, display format kept, `Dr`/`Cr` suffixes kept in the number format); identifier columns (cheque no., reference, account, long digit strings, leading zeros) stay text. Indian lakh-style commas display with western grouping in Excel.
   - `--format csv`: one `.csv` for one table, a `.zip` of CSVs for several.
   Produce markdown when no format argument is given. With an argument, produce only that format (see Invoking), plus markdown too only if the user asks for both.
7. **Deliver**: present the file, then reply in chat with a short summary and offer the other formats in one line ("I can also give you this as CSV or Excel" (only when no format was requested)).

## Chat summary (short, never in the file)

Number of tables and rows, pages covered, whether pages were OCR'd, and anything that needs attention: balance mismatches (with the data row numbers), `[?]` cells, rows with unexpected column counts, headerless tables, tables removed as false positives. If everything reconciles, say so in a few words. Keep it to a few lines.

## Notes

- Dates are assumed day-first (DD/MM/YYYY), the Indian convention, when converting to XLSX. Markdown and CSV keep dates and numbers exactly as printed.
- If the OCR result looks poor (skewed or blurry photo), ask the user for a clearer image rather than shipping a table full of `[?]`.
- The scripts need `pdfplumber`, `python-docx`, `openpyxl`, `opencv-python`, `pytesseract` and the `tesseract` binary. If one is missing, install it with `pip install --break-system-packages`; if installation is impossible, read the file directly with your own vision and PDF understanding and follow the same output rules.
