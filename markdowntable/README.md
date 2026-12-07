# markdowntable

An AI skill that pulls **only the tables** out of one uploaded document (PDF, Word `.docx`, or a picture) and returns them as a clean markdown file, CSV or Excel. Built mainly for **bank statement transactions**, but it works on any table.

Everything that is not a table (letterhead, account details, paragraphs, footers, summary boxes outside the table, pictures) is discarded. Only the table title is kept.

## Usage

Attach one file and either type the command or ask in plain words ("extract the tables from this statement as excel").

```
/markdowntable [format]
```

| Argument | Output |
| --- | --- |
| *(none)* | `.md` file |
| `csv` | `.csv` file (several tables: a `.zip` with one CSV per table) |
| `excel` | `.xlsx` file, one sheet per table |
| `xls` | same as `excel`: `.xlsx` file, never legacy `.xls` |
| `xlsx` | `.xlsx` file, one sheet per table |
| `help` | lists all arguments with their descriptions; processes nothing |

Arguments are case-insensitive. An unknown argument shows the help list and asks which one you want.

## What you get

- **Markdown:** one `# H1` (the source file name), then one `## H2` per table (the table's own title) followed by the table. Nothing else: no intro, notes, summaries or footer.
- **Excel:** one sheet per table, bold header, frozen first row. Date and number columns are real dates and numbers (day-first dates, display format kept, `Dr`/`Cr` suffixes preserved). Cheque numbers, references, account numbers and leading-zero IDs stay text.
- **CSV:** UTF-8 with BOM, so Excel opens it correctly.
- **Chat reply:** a short summary (tables, rows, pages, OCR used) plus any problems found. Errors and warnings are never written into the file.

## Behavior

- One file per run. If several files are attached, the skill asks which one to use.
- Password-protected PDFs: the skill asks for the password in chat and never stores it.
- Digital PDFs: text layer is used. Scanned PDFs: pages are OCR'd for text only, pictures are ignored. Images and screenshots: OCR (English only).
- A table that continues across pages (repeated header) is merged into one table, so a bank statement comes out as one big table.
- Values, column names and column order are kept exactly as printed, including account or card numbers inside descriptions.
- Unreadable OCR cells are marked `[?]`, never guessed.
- No tables found: the skill replies "No tables to process." and creates no file.
- Bank statements are checked: running balance = previous balance - debit + credit, either row order. Mismatches are reported in chat with row numbers.

## Contents

| File | Purpose |
| --- | --- |
| `SKILL.md` | Instructions Claude follows |
| `scripts/extract_tables.py` | PDF / DOCX / image to tables JSON (merge, OCR, password handling) |
| `scripts/validate.py` | Consistency and running-balance checks for the chat report |
| `scripts/build_output.py` | JSON to `.md`, `.csv` or `.xlsx` |

Manual run:

```
python scripts/extract_tables.py statement.pdf [--password PW] [--render pages_dir] > tables.json
python scripts/validate.py tables.json
python scripts/build_output.py tables.json --format xlsx --title "Statement" --out statement.xlsx
```

Exit code 3 from `extract_tables.py` means the PDF needs a password (`PASSWORD_REQUIRED`) or the one given is wrong (`WRONG_PASSWORD`).

## Requirements

Python packages `pdfplumber`, `python-docx`, `openpyxl`, `opencv-python`, `numpy`, `Pillow`, `pytesseract`, and the `tesseract` binary with English data.

## Limitations

- English only.
- Table detection on photos and unruled layouts is a best guess: columns are found from spacing, so the result should be glanced at against the source. Blurry or heavily skewed photos give poor OCR; a clearer image is better.
- Dates are assumed day-first (DD/MM/YYYY) when converting to Excel.
- Indian lakh-style commas (`1,23,456.00`) are read correctly but Excel displays them with western grouping.
