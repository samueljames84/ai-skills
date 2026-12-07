---
name: onlytext
description: Read a file (PDF, DOCX, PPTX, XLSX, CSV, HTML, EPUB, TXT/MD, images, and more) into the AI's context using as few tokens as possible by extracting only the text, locally, with a script. Use this skill whenever the user types /onlytext (with or without a file, page range or arguments), or asks to read, load, take in or "only get the text of" a file or attachment cheaply. Drops fonts, metadata, page numbers, headers/footers, formatting and pictures. English only. Supports a `help` argument that lists every argument.
---

# onlytext

Goal: get a file's content into context for the fewest tokens. A local script extracts and cleans the text; you read only its output. Never read the raw file yourself (no native PDF reading, no page images, no `cat` of a binary) unless the user passes `ocr` and the script says it cannot do it.

Script: `scripts/onlytext.py` (run with `python`). Details for users are in `README.md`.

## Help

If the user types `/onlytext help` (or `/onlytext` with no file and no arguments), reply with the block below as-is in a code block, with no tool calls and no other text. Keep it in sync with the Arguments section.

```
/onlytext <file> [pages] [arguments]

PAGES    5 | 5-12 | 1,4,7-9 | 20- | -5 | first 10 | last 5 | all (default) | a chapter name
         (pages = position in the file; slides for PPTX, sheets for XLSX, chapters for EPUB,
          heading sections for DOCX/MD/HTML)

ocr                    Also read text inside pictures and scanned pages (needs tesseract). Off by default.
download|markdown|md   Also return the cleaned text as <original-name>.md. Without it, no file is produced.
find <term>            List the pages containing a term (use a|b for alternatives). Almost no tokens.
info | outline         Page count, outline, scanned/picture counts. Use it to pick pages.
status                 Show which pages the AI already holds for the file.
pagemarks              Prefix each page with [p5] so the AI can cite pages.
toc                    Keep table-of-contents pages (dropped by default).
notes                  Include speaker notes in PPTX (excluded by default).
fresh                  Forget what was delivered earlier and read again (new conversation).
password=XXX           Password for a protected PDF.
words=N                Size limit per read (default 12000 words).
help                   Show this list.
```

## Rules

- Never invent or fill in content. If the script fails, say so in one sentence.
- English only. If the script reports non-English text, stop and say this skill is English-only.
- Do not print or quote the extracted text back to the user, and do not save an output file, unless an output argument (`download`, `markdown`, `md`) was given. Both waste tokens.
- Never read the same pages twice in a conversation. The script tracks what was delivered and prints only new pages.
- One file per call. For several files, run the script once per file, separately.

## Invoking

`/onlytext <file> [pages] [arguments]`

Page input (physical position in the file, for PDF pages, PPTX slides, XLSX sheets, EPUB chapters, DOCX/MD heading sections): `5`, `5-12`, `1,4,7-9`, `20-`, `-5`, `first 10`, `last 5`, `all` (default), or a chapter name ("the Installation chapter" -> `--section "Installation"`).

Arguments (words, any order): `help`, `ocr`, `download` | `markdown` | `md`, `pagemarks`, `toc`, `notes`, `fresh`, `password=XXX`, `words=N`. Sub-commands: `find <term>`, `info` (or `outline`), `status`. Meaning of each is in `README.md`.

## Workflow

1. Locate the file (uploads folder or given path). If none, ask for it.
2. First run in a conversation: `python scripts/onlytext.py doctor` only if a run fails with `missing:`; otherwise skip it. If the script reports `missing: ...`, tell the user the exact install command it printed (for example `pip install pymupdf`) and wait.
3. If the user gave a chapter name or no pages for a large file, run `info` first (page count, outline, scanned/picture counts), then pick the pages or ask. Do not guess page ranges.
4. Read: `python scripts/onlytext.py read FILE --pages SPEC [--ocr] [--toc] [--notes] [--pagemarks] [--max-words N] [--password P]`. Add `--reset` on the first read of a file in this conversation (and when the user says `fresh`). Output is the text, then lines starting `#onlytext` with stats and notes. Those lines are for you; do not paste them verbatim.
5. If the output ends with `next=...`, the size limit was reached. Say what remains and ask whether to continue; do not continue on your own.
6. `download`, `markdown` or `md`: also run `export FILE --pages SPEC --out /mnt/user-data/outputs` and present the resulting `<name>.md` file(s) (one per input file; large ones are split by pages). Without these arguments produce no file.

## Remember what is held

After every read, record coverage: file name, units held (for example `manual.pdf: pages 5-12 of 240`), pictures not processed, and a two-to-three line summary of what those pages contain. If a memory tool is available, keep one line per file and replace it on the next read rather than adding a new one. `python scripts/onlytext.py status FILE` shows the exact held ranges if you lose track.

## Reply after reading

Keep it to a few lines, no extracted text:

1. `Read <file>, pages <new> (<held> of <total> now in context).`
2. Not processed: pictures on pages X (OCR was off), pages with no text layer, contents pages dropped, selection clipped. Only mention what the `#onlytext` notes line reports.
3. Short summary of what is held (two or three lines).
4. Token line: `~<tokens> tokens used, ~<native> if read natively (~<saved>% saved, estimate)`.
5. Invite: ask which pages to read next or what they want to know.

## Questions after reading

When the user asks something, answer only from the text already held.

- If the answer is not in the held pages: do not read the file again. Say "I can't find this in pages X-Y that I have read" and ask whether to read more, and which page range. Mention they can say `find <term>` to locate pages cheaply.
- Only when the user gives a new range: read it with `read` (no `--reset`). The script skips pages already delivered, so only new pages cost tokens. New text is added to what you hold; update the coverage record (for example pages 5-12 and 40-48).
- Asking for pages already read: answer from context, do not run the script.

## Errors

- `ERROR 3` password-protected: ask for the password (`password=...`). Do not try OCR.
- `ERROR 4` corrupt or unreadable: say so. Do not try OCR unless the user asked for `ocr`.
- `ERROR 5 missing: ...`: relay the install hint.
- `ERROR 6` non-English: stop.
- `ERROR 7` unsupported type: say which type is unsupported.
- No text found and pages have no text layer: say they look scanned and that `ocr` can read them (needs the tesseract engine).
