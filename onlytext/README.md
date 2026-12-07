# onlytext

Reads a file into an AI chat for the fewest tokens possible. A local Python script pulls out only the text and throws away everything else: fonts, formatting, metadata, page numbers, headers and footers, table of contents, emoji, and pictures. The AI reads the short result instead of the whole file.

By default the skill produces no output file and shows you no text. The text goes straight into the AI's context so you can ask questions about it.

## Usage

```
/onlytext manual.pdf
/onlytext manual.pdf 5-12
/onlytext manual.pdf 1,4,7-9
/onlytext manual.pdf 20-
/onlytext manual.pdf last 5
/onlytext manual.pdf the Installation chapter
/onlytext manual.pdf 5-12 ocr
/onlytext manual.pdf 5-12 download
/onlytext manual.pdf find torque
/onlytext manual.pdf info
/onlytext help
```

Pages mean the physical position in the file (the 5th page), not the number printed on the page. For other types the unit is: slides (PPTX), sheets (XLSX), chapters (EPUB), heading sections (DOCX, MD, HTML).

## Arguments

| Argument | What it does |
|---|---|
| `<pages>` | `5`, `5-12`, `1,4,7-9`, `20-`, `-5`, `first 10`, `last 5`, `all` (default), or a chapter name. |
| `ocr` | Also read text inside pictures and scanned pages with OCR. Off by default; without it, pictures are skipped and a note says which pages had pictures. Needs the tesseract engine. |
| `download` / `markdown` / `md` | Also return the cleaned text as `<original-name>.md` (one file per input file; large files are split by pages). Without one of these, no file is produced. |
| `find <term>` | Searches the file locally and lists matching pages with short snippets. Almost no tokens. Use `a\|b` for alternatives. |
| `info` (or `outline`) | Page count, outline, scanned/picture counts. Use it to choose pages. |
| `status` | Shows which pages the AI already holds for a file. |
| `pagemarks` | Prefixes each page with `[p5]` so the AI can cite pages. Costs a few tokens per page. |
| `toc` | Keeps table-of-contents pages (dropped by default). |
| `notes` | Includes speaker notes in PPTX (excluded by default). |
| `fresh` | Forgets what was already delivered and reads again. Use in a new conversation. |
| `password=XXX` | Password for protected PDFs. |
| `help` | Lists all arguments with their descriptions (no file needed). |
| `words=N` | Size limit per read (default 12000 words). If hit, the AI tells you what remains and asks. |

## What is kept and what is dropped

Kept: all body text, headings (as `#`), lists (as `-` or `1.`), tables (as markdown tables), links (as `[text](url)`), code (as code blocks), footnotes. Original wording is never rewritten.

Dropped: fonts, colours, layout, document properties, comments, page numbers, repeated headers and footers, watermarks, table of contents (unless `toc`), blank pages, emoji and decorative symbols (check and cross marks are kept), pictures and charts (unless `ocr`), "see page 45" style page references, and the hyphens and line breaks added by wrapping.

Spreadsheets: every sheet, values only (no formulas), sheet name on its own line, empty rows and columns removed.

## Supported files

PDF, DOCX, PPTX, XLSX/XLSM, CSV/TSV, HTML, EPUB, TXT, MD, JSON, code and config files, images (with `ocr`). Legacy DOC, XLS, PPT, ODT, ODS, ODP and RTF need LibreOffice (or pandoc for DOC/ODT/RTF). Archives and media files are not supported.

## Reading more later

The skill never reads the same pages twice. If you ask something that is not in the pages already read, the AI says so and asks whether to read more and which pages. New pages are added to what it already holds. Extracted pages are cached on disk, so repeating a range later is quick.

## Install

```
pip install pymupdf python-docx python-pptx openpyxl beautifulsoup4
```

OCR also needs the tesseract engine (`apt install tesseract-ocr`, `brew install tesseract`, or the UB-Mannheim installer on Windows). Run `python scripts/onlytext.py doctor` to see what is missing. Only the parts for the file types you use are needed. Without PyMuPDF, PDFs fall back to poppler (`pdftotext`) or `pypdf`, with no heading detection, links or tables.

## Notes and limits

- Savings are estimates: about 4 characters per token, and about 1,500 tokens per page for a natively read PDF.
- Platforms that place an uploaded file straight into the chat context have already spent those tokens before this skill runs. The saving is largest where the file sits on disk and only its path is given (Claude Code, Projects, large uploads, or when the platform lists the path without reading the file).
- Multi-column pages are handled for simple two-column layouts. Complex layouts and tables drawn without lines may come out in a slightly different order.
- English only.
- Cache location: `~/.onlytext` (set `ONLYTEXT_HOME` to change it).
