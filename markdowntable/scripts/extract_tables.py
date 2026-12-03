#!/usr/bin/env python3
"""Extract tables from a PDF, DOCX or image into JSON.

Usage:
  python extract_tables.py FILE [--password PW] [--render DIR] [--no-merge] > tables.json

Output (stdout): {"source": ..., "kind": ..., "tables": [
    {"title": str|None, "header": [..], "rows": [[..]], "pages": [..],
     "detection": "ruled-lines|text-alignment|docx|ocr", "low_conf": [[row, col], ..]}]}

Exit codes: 0 ok, 2 bad input, 3 password needed or wrong (message on stderr:
PASSWORD_REQUIRED / WRONG_PASSWORD).
Only table content and a table title candidate are returned; all other text is ignored.
"""
import argparse, json, os, re, sys

IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif"}


def norm(s):
    if s is None:
        return ""
    return re.sub(r"\s+", " ", str(s).replace("\u00a0", " ")).strip()


def tidy(rows):
    """Drop empty rows/columns, normalise cells, pad ragged rows."""
    rows = [[norm(c) for c in r] for r in rows if r]
    rows = [r for r in rows if any(r)]
    if not rows:
        return []
    w = max(len(r) for r in rows)
    rows = [r + [""] * (w - len(r)) for r in rows]
    keep = [j for j in range(w) if any(r[j] for r in rows)]
    return [[r[j] for j in keep] for r in rows]


def looks_like_title(t):
    t = norm(t)
    if not t or len(t) > 100:
        return False
    if re.fullmatch(r"[\d\W_]+", t):
        return False
    return True


# ----------------------------------------------------------------- PDF
def pdf_tables(path, password, render_dir):
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    try:
        pdf = pdfplumber.open(path, password=password or None)
    except Exception as e:
        chain = repr(e) + repr(getattr(e, "__cause__", None)) + repr(getattr(e, "__context__", None))
        if isinstance(getattr(e, "__context__", None), PDFPasswordIncorrect) or \
           "PasswordIncorrect" in chain or "password" in chain.lower() or "encrypt" in chain.lower():
            sys.stderr.write("WRONG_PASSWORD\n" if password else "PASSWORD_REQUIRED\n")
            sys.exit(3)
        sys.stderr.write(f"cannot open PDF: {e}\n")
        sys.exit(2)
    out, ocr_pages = [], []
    with pdf:
        page_count = len(pdf.pages)
        for pno, page in enumerate(pdf.pages, 1):
            if render_dir:
                os.makedirs(render_dir, exist_ok=True)
                page.to_image(resolution=130).save(os.path.join(render_dir, f"page_{pno:03d}.png"))
            if len(page.chars) < 20:  # scanned page: OCR text only, ignore pictures
                ocr_pages.append(pno)
                img = page.to_image(resolution=300).original
                for t in image_tables(img):
                    t["pages"] = [pno]
                    out.append(t)
                continue
            out.extend(pdf_page_tables(page, pno))
    return out, {"scanned_pages_ocr": ocr_pages, "page_count": page_count}


def pdf_page_tables(page, pno):
    found = []
    ruled = page.find_tables({"vertical_strategy": "lines", "horizontal_strategy": "lines"})
    ruled = [t for t in ruled if len(t.rows) >= 2 and len(t.rows[0].cells) >= 2]
    ruled.sort(key=lambda t: t.bbox[1])
    prev_bottom = 0
    for t in ruled:
        data = tidy(t.extract())
        if len(data) < 2:
            continue
        x0, top, x1, bottom = t.bbox
        title = None
        region = page.crop((0, max(prev_bottom, top - 60), page.width, max(top - 0.5, prev_bottom + 1)))
        try:
            lines = region.extract_text_lines()
        except Exception:
            lines = []
        if lines and looks_like_title(lines[-1]["text"]) and top - lines[-1]["bottom"] < 40:
            title = norm(lines[-1]["text"])
        prev_bottom = bottom
        found.append({"title": title, "header": data[0], "rows": data[1:], "pages": [pno],
                      "detection": "ruled-lines", "low_conf": [], "_y": top})
    # unruled tables: cluster the words that are not inside a ruled table
    boxes = [t.bbox for t in ruled]
    words = []
    for w in page.extract_words(keep_blank_chars=False, use_text_flow=False):
        yc = (w["top"] + w["bottom"]) / 2
        if any(b[0] - 1 <= w["x0"] and w["x1"] <= b[2] + 1 and b[1] - 1 <= yc <= b[3] + 1 for b in boxes):
            continue
        words.append({"t": w["text"], "x0": w["x0"], "x1": w["x1"], "yc": yc,
                      "h": w["bottom"] - w["top"], "conf": 100.0})
    for t in words_to_tables(words, detection="text-alignment"):
        t["pages"] = [pno]
        t["_y"] = t.get("_y", 0)
        found.append(t)
    found.sort(key=lambda t: t.get("_y", 0))
    for t in found:
        t.pop("_y", None)
    return found


# ---------------------------------------------------------------- DOCX
def docx_tables(path):
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(path)
    out, last_para = [], None
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(el, d)
            if norm(p.text):
                last_para = p
        elif tag == "tbl":
            t = Table(el, d)
            rows = []
            for r in t.rows:
                seen, cells = set(), []
                for c in r.cells:  # merged cells repeat the same object: keep once
                    if id(c._tc) in seen:
                        continue
                    seen.add(id(c._tc))
                    cells.append(c.text)
                rows.append(cells)
            data = tidy(rows)
            if len(data) < 1:
                continue
            title = None
            if last_para is not None and looks_like_title(last_para.text):
                title = norm(last_para.text)
            out.append({"title": title, "header": data[0], "rows": data[1:], "pages": [],
                        "detection": "docx", "low_conf": []})
            last_para = None
    return out, {}


# --------------------------------------------------------------- IMAGE
def image_tables(pil_img):
    import cv2, numpy as np, pytesseract
    img = cv2.cvtColor(np.array(pil_img.convert("RGB")), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    if w < 1800:
        s = 1800 / w
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = deskew(gray)
    data = pytesseract.image_to_data(gray, lang="eng", config="--psm 6",
                                     output_type=pytesseract.Output.DICT)
    words = []
    for i, t in enumerate(data["text"]):
        t = t.strip()
        if t and float(data["conf"][i]) >= 0:
            words.append({"t": t, "x0": data["left"][i], "x1": data["left"][i] + data["width"][i],
                          "yc": data["top"][i] + data["height"][i] / 2, "h": data["height"][i],
                          "conf": float(data["conf"][i])})
    return words_to_tables(words)


def words_to_tables(words, detection="ocr"):
    """Cluster positioned words ({t,x0,x1,yc,h,conf}) into tables: rows by y, columns by
    horizontal gaps. Works for OCR output and for unruled PDF text alike."""
    if not words:
        return []
    med_h = sorted(w_["h"] for w_ in words)[len(words) // 2]
    words.sort(key=lambda w_: w_["yc"])
    lines, cur = [], [words[0]]
    for wd in words[1:]:
        if abs(wd["yc"] - sum(x["yc"] for x in cur) / len(cur)) < 0.6 * med_h:
            cur.append(wd)
        else:
            lines.append(sorted(cur, key=lambda x: x["x0"]))
            cur = [wd]
    lines.append(sorted(cur, key=lambda x: x["x0"]))

    # cells per line: merge words whose gap is small
    gap = 1.2 * med_h
    def cells_of(line):
        cells, c = [], [line[0]]
        for wd in line[1:]:
            if wd["x0"] - c[-1]["x1"] <= gap:
                c.append(wd)
            else:
                cells.append(c)
                c = [wd]
        cells.append(c)
        return cells
    line_cells = [cells_of(l) for l in lines]

    # group consecutive multi-cell lines into table blocks
    blocks, cur, misses = [], [], 0
    for idx, lc in enumerate(line_cells):
        if len(lc) >= 3:
            cur.append(idx)
            misses = 0
        else:
            misses += 1
            if cur and misses >= 2:
                blocks.append(cur)
                cur = []
            elif cur:
                cur.append(idx)  # tolerate one wrapped/short line inside the table
    if cur:
        blocks.append(cur)
    tables = []
    for b in blocks:
        while b and len(line_cells[b[-1]]) < 3:
            b.pop()
        if len(b) < 3:
            continue
        # column boundaries from x-coverage of all cell spans in the block
        spans = [(c[0]["x0"], c[-1]["x1"]) for i in b for c in line_cells[i]]
        spans.sort()
        cols, (s0, e0) = [], spans[0]
        for s, e in spans[1:]:
            if s - e0 > gap:
                cols.append((s0, e0))
                s0, e0 = s, e
            else:
                e0 = max(e0, e)
        cols.append((s0, e0))
        if len(cols) < 3:
            continue
        rows, low = [], []
        for ri, i in enumerate(b):
            row = [""] * len(cols)
            confs = [[] for _ in cols]
            for wd in lines[i]:
                xc = (wd["x0"] + wd["x1"]) / 2
                j = min(range(len(cols)), key=lambda k: 0 if cols[k][0] <= xc <= cols[k][1]
                        else min(abs(xc - cols[k][0]), abs(xc - cols[k][1])))
                row[j] = (row[j] + " " + wd["t"]).strip()
                confs[j].append(wd["conf"])
            for j, cf in enumerate(confs):
                if cf and sum(cf) / len(cf) < 60:
                    low.append([ri, j])
            rows.append(row)
        # a row with a single filled cell that follows a full row is a wrapped line: join up
        merged = []
        for r in rows:
            if merged and sum(1 for c in r if c) == 1 and not r[0]:
                j = next(k for k, c in enumerate(r) if c)
                merged[-1][j] = (merged[-1][j] + " " + r[j]).strip()
            else:
                merged.append(r)
        title = None
        first = b[0]
        if first > 0:
            cand = " ".join(x["t"] for x in lines[first - 1])
            if looks_like_title(cand) and len(line_cells[first - 1]) < 3:
                title = norm(cand)
        data = tidy(merged)
        if len(data) >= 2:
            tables.append({"title": title, "header": data[0], "rows": data[1:], "pages": [],
                           "detection": detection, "low_conf": low,
                           "_y": lines[b[0]][0]["yc"]})
    return tables


def deskew(gray):
    import cv2, numpy as np
    bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    pts = cv2.findNonZero(bw)
    if pts is None:
        return gray
    ang = cv2.minAreaRect(pts)[-1]
    ang = ang - 90 if ang > 45 else ang
    if abs(ang) < 0.3 or abs(ang) > 15:
        return gray
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    return cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


# --------------------------------------------------------------- MERGE
def merge_continuations(tables):
    """Join tables that continue on the next page: same header repeated, or no
    title and the same column count (headerless continuation)."""
    out = []
    for t in tables:
        prev = out[-1] if out else None
        nxt_page = bool(prev and prev["pages"] and t["pages"]
                        and t["pages"][0] - prev["pages"][-1] == 1)
        if nxt_page and len(prev["header"]) == len(t["header"]):
            same = [norm(x).lower() for x in t["header"]] == [norm(x).lower() for x in prev["header"]]
            if same or (t["title"] is None and prev["detection"] == t["detection"]):
                base = len(prev["rows"]) + (0 if same else 1)
                if not same:
                    prev["rows"].append(t["header"])
                prev["rows"].extend(t["rows"])
                prev["low_conf"].extend([[r + base, c] for r, c in t["low_conf"]])
                prev["pages"].extend(p for p in t["pages"] if p not in prev["pages"])
                continue
        out.append(t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--password")
    ap.add_argument("--render", help="directory to write page images (PDF) for visual checking")
    ap.add_argument("--no-merge", action="store_true")
    a = ap.parse_args()
    if not os.path.isfile(a.file):
        sys.stderr.write("file not found\n"); sys.exit(2)
    ext = os.path.splitext(a.file)[1].lower()
    extra = {}
    if ext == ".pdf":
        kind = "pdf"; tables, extra = pdf_tables(a.file, a.password, a.render)
    elif ext in (".docx", ".dotx"):
        kind = "docx"; tables, extra = docx_tables(a.file)
    elif ext in IMG_EXT:
        from PIL import Image
        kind = "image"; tables = image_tables(Image.open(a.file))
    else:
        sys.stderr.write(f"unsupported file type {ext}\n"); sys.exit(2)
    for t in tables:
        t.pop("_y", None)
    n_raw = len(tables)
    if not a.no_merge:
        tables = merge_continuations(tables)
    json.dump({"source": os.path.basename(a.file), "kind": kind, "raw_table_count": n_raw,
               "tables": tables, **extra}, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
