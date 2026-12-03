#!/usr/bin/env python3
"""Turn reviewed tables JSON into a markdown, CSV or XLSX deliverable.

Usage:
  python build_output.py tables.json --format md|csv|xlsx|xls|excel --title "Doc title" --out OUTPATH
  (xls and excel are aliases of xlsx: the output is always a real .xlsx file)

JSON is the structure produced by extract_tables.py (after review/fixes).
md   : H1 = --title, one H2 per table title, one markdown table each. Nothing else.
csv  : one CSV for a single table, a zip of CSVs when there are several.
xlsx : one sheet per table; date and number columns are written as real
       dates/numbers (display format kept as printed), everything else as text.
Cells flagged low-confidence by OCR get a trailing " [?]" in md/csv.
A short conversion report is printed to stdout (for the chat, never the file).
"""
import argparse, csv, datetime as dt, io, json, re, sys, zipfile

DATE_FORMATS = [  # (strptime, excel number_format) - day-first, India convention
    ("%d/%m/%Y", "dd/mm/yyyy"), ("%d-%m-%Y", "dd-mm-yyyy"), ("%d.%m.%Y", "dd.mm.yyyy"),
    ("%d/%m/%y", "dd/mm/yy"), ("%d-%m-%y", "dd-mm-yy"), ("%d-%b-%Y", "dd-mmm-yyyy"),
    ("%d-%b-%y", "dd-mmm-yy"), ("%d %b %Y", "dd mmm yyyy"), ("%d %b %y", "dd mmm yy"),
    ("%d %B %Y", "dd mmmm yyyy"), ("%Y-%m-%d", "yyyy-mm-dd"), ("%Y/%m/%d", "yyyy/mm/dd"),
]
NUM_RE = re.compile(r"^\(?-?\s*([₹$€£]|Rs\.?|INR)?\s*[\d,]*\d(\.\d+)?\)?(\s?(Dr|Cr|DR|CR|dr|cr)\.?)?$")
ID_HEADER = re.compile(r"(ref|cheque|chq|\bno\b|number|\bid\b|account|a/c|utr|txn id|serial|sl\.?)", re.I)


def esc_md(c):
    return c.replace("|", "\\|")


def flagged(t):
    return {(r, c) for r, c in t.get("low_conf", [])}


def cell_text(t, ri, ci, val, fl):
    # low_conf rows: 0 = header row, 1.. = data rows (extract_tables convention)
    return val + " [?]" if (ri + 1, ci) in fl and val else val


def to_md(tables, title):
    out = [f"# {title}", ""]
    for n, t in enumerate(tables, 1):
        out += [f"## {t.get('title') or f'Table {n}'}", ""]
        hdr = t["header"]
        fl = flagged(t)
        out.append("| " + " | ".join(esc_md(h) for h in hdr) + " |")
        out.append("| " + " | ".join("---" for _ in hdr) + " |")
        for ri, r in enumerate(t["rows"]):
            r = r + [""] * (len(hdr) - len(r))
            out.append("| " + " | ".join(esc_md(cell_text(t, ri, ci, v, fl)) for ci, v in enumerate(r)) + " |")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def to_csv_bytes(t):
    fl = flagged(t)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(t["header"])
    for ri, r in enumerate(t["rows"]):
        w.writerow([cell_text(t, ri, ci, v, fl) for ci, v in enumerate(r)])
    return buf.getvalue().encode("utf-8-sig")


def safe_name(s, n, used):
    s = re.sub(r"[\\/*?:\[\]]", " ", s or f"Table {n}").strip()[:31] or f"Table {n}"
    base, k = s, 2
    while s.lower() in used:
        s = f"{base[:28]} {k}"; k += 1
    used.add(s.lower())
    return s


def parse_date(v):
    for f, nf in DATE_FORMATS:
        try:
            return dt.datetime.strptime(v, f), nf
        except ValueError:
            pass
    return None


def parse_num(v):
    v = v.strip()
    if not v or not NUM_RE.match(v):
        return None
    suffix = re.search(r"(Dr|Cr|DR|CR|dr|cr)\.?$", v)
    core = re.sub(r"(Dr|Cr|DR|CR|dr|cr)\.?$", "", v)
    neg = core.strip().startswith("(") or core.strip().startswith("-")
    digits = re.sub(r"[^\d.]", "", core)
    if not digits:
        return None
    if len(digits) > 1 and digits[0] == "0" and "." not in digits:  # leading zeros = identifier
        return None
    if "." not in digits and len(digits) >= 11:  # long digit runs = reference numbers
        return None
    num = float(digits) if "." in digits else int(digits)
    dec = len(digits.split(".")[1]) if "." in digits else 0
    return (-num if neg else num), dec, (suffix.group(1).capitalize() if suffix else None)


def to_xlsx(tables, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook(); wb.remove(wb.active)
    used, report = set(), []
    for n, t in enumerate(tables, 1):
        ws = wb.create_sheet(safe_name(t.get("title"), n, used))
        hdr = t["header"]; ws.append(hdr)
        for c in ws[1]:
            c.font = Font(bold=True)
        rows = [r + [""] * (len(hdr) - len(r)) for r in t["rows"]]
        plan = []
        for ci, h in enumerate(hdr):
            vals = [r[ci] for r in rows if r[ci]]
            kind = "text"
            if vals and not ID_HEADER.search(h or ""):
                d = [parse_date(v) for v in vals]
                if sum(x is not None for x in d) / len(vals) >= 0.8 and len({x[1] for x in d if x}) == 1:
                    kind = "date"
                elif sum(parse_num(v) is not None for v in vals) / len(vals) >= 0.8:
                    kind = "number"
            plan.append(kind)
        bad = 0
        for r in rows:
            out = []
            for ci, v in enumerate(r):
                if plan[ci] == "date" and v:
                    p = parse_date(v); out.append((p[0], p[1]) if p else (v, None))
                    bad += p is None
                elif plan[ci] == "number" and v:
                    p = parse_num(v)
                    if p:
                        nf = ("#,##0" if p[1] == 0 else "#,##0." + "0" * p[1])
                        if p[2]:
                            nf += f' "{p[2]}"'
                        out.append((p[0], nf))
                    else:
                        out.append((v, None)); bad += 1
                else:
                    out.append((v, None))
            ws.append([x[0] for x in out])
            for ci, (_, nf) in enumerate(out):
                if nf:
                    ws.cell(row=ws.max_row, column=ci + 1).number_format = nf
        for ci, h in enumerate(hdr, 1):
            width = max([len(str(h))] + [len(str(r[ci - 1])) for r in rows[:200]]) + 2
            ws.column_dimensions[ws.cell(row=1, column=ci).column_letter].width = min(width, 60)
        ws.freeze_panes = "A2"
        report.append(f"sheet '{ws.title}': date cols={[hdr[i] for i,k in enumerate(plan) if k=='date']}, "
                      f"number cols={[hdr[i] for i,k in enumerate(plan) if k=='number']}, "
                      f"cells left as text in typed columns={bad}")
    wb.save(path)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json"); ap.add_argument("--format", default="md", type=str.lower,
                    choices=["md", "markdown", "csv", "xlsx", "xls", "excel"],
                    help="csv -> .csv; xlsx/xls/excel -> .xlsx; md (default)")
    ap.add_argument("--title", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.format = {"markdown": "md", "xls": "xlsx", "excel": "xlsx"}.get(a.format, a.format)
    tables = json.load(open(a.json, encoding="utf-8"))["tables"]
    if not tables:
        print("NO_TABLES"); sys.exit(0)
    if a.format == "md":
        open(a.out, "w", encoding="utf-8").write(to_md(tables, a.title))
        print(f"wrote {a.out}: {len(tables)} table(s), {sum(len(t['rows']) for t in tables)} data row(s)")
    elif a.format == "csv":
        if len(tables) == 1:
            open(a.out, "wb").write(to_csv_bytes(tables[0]))
        else:
            used = set()
            with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
                for n, t in enumerate(tables, 1):
                    z.writestr(f"{n:02d} {safe_name(t.get('title'), n, used)}.csv", to_csv_bytes(t))
        print(f"wrote {a.out}: {len(tables)} table(s)")
    else:
        for line in to_xlsx(tables, a.out):
            print(line)
        print(f"wrote {a.out}: {len(tables)} sheet(s)")


if __name__ == "__main__":
    main()
