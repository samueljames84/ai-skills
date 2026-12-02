#!/usr/bin/env python3
"""
pdf_probe.py - optional helper for the markdownpdf skill.

Commands
  info    FILE                      page count, outline, per-page text/image stats
  text    FILE --pages SPEC         raw text per page, with "=== PAGE n ===" markers
  render  FILE --pages SPEC --out D rasterise pages to images for visual reading
  ocr     FILE --pages SPEC         OCR text for scanned pages (needs pytesseract)

Page SPEC (physical pages of the file, 1-based): all | 5 | 5-12 | 1,4,7-9 | 20- | -5
Pages outside the document are clipped and reported in "warnings".

Backends, first one available wins: PyMuPDF (fitz), pypdf, poppler CLI tools.
Output is JSON for info/render and plain text for text/ocr.
Exit code 3 = password needed or wrong (pass --password).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

try:
    import pymupdf as fitz  # PyMuPDF (new import name)
except Exception:
    try:
        import fitz  # PyMuPDF (old import name)
    except Exception:
        fitz = None
try:
    import pypdf
except Exception:
    pypdf = None


class NeedPassword(Exception):
    pass


def parse_pages(spec, total):
    warnings = []
    if not spec or spec.strip().lower() in ("all", "whole", "*"):
        return list(range(1, total + 1)), warnings
    pages = []
    for part in re.split(r"[,\s;]+", spec.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)\s*[-:\u2013]\s*(\d*)", part)
        if m:
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else total
            if a > b:
                a, b = b, a
        elif part.isdigit():
            a = b = int(part)
        else:
            raise SystemExit(f"Cannot understand page spec part: {part!r}")
        lo, hi = max(a, 1), min(b, total)
        if lo > hi:
            warnings.append(f"{part}: outside 1-{total}, skipped")
            continue
        if (lo, hi) != (a, b):
            warnings.append(f"{part}: clipped to {lo}-{hi}")
        pages.extend(range(lo, hi + 1))
    return sorted(set(pages)), warnings


def have(cmd):
    return shutil.which(cmd) is not None


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


# ---------- backend: PyMuPDF ----------
def fitz_open(path, password):
    doc = fitz.open(path)
    if doc.needs_pass:
        if not password or not doc.authenticate(password):
            raise NeedPassword()
    return doc


# ---------- backend: pypdf ----------
def pypdf_open(path, password):
    r = pypdf.PdfReader(path)
    if r.is_encrypted:
        if not password or r.decrypt(password) == 0:
            raise NeedPassword()
    return r


def pypdf_outline(r):
    out = []

    def walk(items, level):
        for it in items:
            if isinstance(it, list):
                walk(it, level + 1)
            else:
                try:
                    out.append([level, str(it.title), r.get_destination_page_number(it) + 1])
                except Exception:
                    pass

    try:
        walk(r.outline, 1)
    except Exception:
        pass
    return out


# ---------- poppler ----------
def poppler_pages(path, password):
    cmd = ["pdfinfo"] + (["-upw", password] if password else []) + [path]
    p = run(cmd)
    if "Incorrect password" in p.stderr or "Command Line Error" in p.stderr:
        raise NeedPassword()
    m = re.search(r"Pages:\s+(\d+)", p.stdout)
    return int(m.group(1)) if m else 0


def poppler_text(path, page, password, layout=False):
    cmd = ["pdftotext", "-f", str(page), "-l", str(page)]
    if layout:
        cmd.append("-layout")
    if password:
        cmd += ["-upw", password]
    return run(cmd + [path, "-"]).stdout


# ---------- commands ----------
def cmd_info(a):
    info = {"file": a.file, "backend": None}
    if fitz:
        info["backend"] = "pymupdf"
        doc = fitz_open(a.file, a.password)
        total = doc.page_count
        info["pages"] = total
        info["title"] = (doc.metadata or {}).get("title") or ""
        info["outline"] = [[l, t, p] for l, t, p in doc.get_toc()]
        stats = []
        for i, pg in enumerate(doc, 1):
            stats.append({"page": i, "chars": len(pg.get_text("text").strip()),
                          "images": len(pg.get_images()), "drawings": len(pg.get_drawings())})
        info["page_stats"] = stats
    elif pypdf:
        info["backend"] = "pypdf"
        r = pypdf_open(a.file, a.password)
        total = len(r.pages)
        info["pages"] = total
        info["title"] = (r.metadata.title if r.metadata and r.metadata.title else "")
        info["outline"] = pypdf_outline(r)
        stats = []
        for i, pg in enumerate(r.pages, 1):
            try:
                chars = len((pg.extract_text() or "").strip())
            except Exception:
                chars = 0
            try:
                imgs = len(pg.images)
            except Exception:
                imgs = 0
            stats.append({"page": i, "chars": chars, "images": imgs})
        info["page_stats"] = stats
    elif have("pdfinfo"):
        info["backend"] = "poppler"
        total = poppler_pages(a.file, a.password)
        info["pages"] = total
        info["outline"] = []
        info["page_stats"] = [{"page": i, "chars": len(poppler_text(a.file, i, a.password).strip())}
                              for i in range(1, total + 1)]
    else:
        raise SystemExit("NO_BACKEND: install pymupdf or pypdf, or poppler-utils; "
                         "otherwise read the PDF directly with the model.")
    low = [s["page"] for s in info["page_stats"] if s["chars"] < 20]
    info["pages_without_text_layer"] = low
    info["likely_scanned"] = bool(low) and len(low) >= 0.5 * info["pages"]
    print(json.dumps(info, ensure_ascii=False, indent=1))


def cmd_text(a):
    if fitz:
        doc = fitz_open(a.file, a.password)
        pages, warns = parse_pages(a.pages, doc.page_count)
        getter = lambda n: doc[n - 1].get_text("text", sort=True)
    elif pypdf:
        r = pypdf_open(a.file, a.password)
        pages, warns = parse_pages(a.pages, len(r.pages))
        getter = lambda n: r.pages[n - 1].extract_text() or ""
    elif have("pdftotext"):
        pages, warns = parse_pages(a.pages, poppler_pages(a.file, a.password))
        getter = lambda n: poppler_text(a.file, n, a.password, layout=True)
    else:
        raise SystemExit("NO_BACKEND")
    for w in warns:
        print(f"[warning] {w}", file=sys.stderr)
    for n in pages:
        print(f"=== PAGE {n} ===")
        print(re.sub(r"\n{3,}", "\n\n", getter(n)).strip())


def render_pages(a, pages):
    os.makedirs(a.out, exist_ok=True)
    out = []
    ext = "jpg" if a.format == "jpeg" else "png"
    if fitz:
        doc = fitz_open(a.file, a.password)
        for n in pages:
            pix = doc[n - 1].get_pixmap(dpi=a.dpi)
            path = os.path.join(a.out, f"page-{n:04d}.{ext}")
            pix.save(path)
            out.append(path)
    elif have("pdftoppm"):
        for n in pages:
            base = os.path.join(a.out, f"page-{n:04d}")
            cmd = ["pdftoppm", "-r", str(a.dpi), "-f", str(n), "-l", str(n), "-singlefile",
                   "-jpeg" if ext == "jpg" else "-png"]
            if a.password:
                cmd += ["-upw", a.password]
            run(cmd + [a.file, base])
            out.append(f"{base}.{ext}")
    else:
        raise SystemExit("NO_RENDERER: no PyMuPDF or pdftoppm; view the PDF pages directly with the model.")
    return out


def total_pages(a):
    if fitz:
        return fitz_open(a.file, a.password).page_count
    if pypdf:
        return len(pypdf_open(a.file, a.password).pages)
    return poppler_pages(a.file, a.password)


def cmd_render(a):
    pages, warns = parse_pages(a.pages, total_pages(a))
    files = render_pages(a, pages)
    print(json.dumps({"files": files, "warnings": warns}, indent=1))


def cmd_ocr(a):
    try:
        import pytesseract
        from PIL import Image
    except Exception:
        raise SystemExit("NO_OCR: pytesseract/Pillow not installed. Render pages with the 'render' "
                         "command and read the images with the model instead.")
    pages, warns = parse_pages(a.pages, total_pages(a))
    a.out = a.out or os.path.join("/tmp", "markdownpdf_ocr")
    files = render_pages(a, pages)
    for n, f in zip(pages, files):
        print(f"=== PAGE {n} ===")
        print(pytesseract.image_to_string(Image.open(f), lang="eng").rstrip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("info", cmd_info), ("text", cmd_text), ("render", cmd_render), ("ocr", cmd_ocr)):
        s = sub.add_parser(name)
        s.add_argument("file")
        s.add_argument("--password", default=None)
        if name != "info":
            s.add_argument("--pages", default="all")
        if name in ("render", "ocr"):
            s.add_argument("--out", default="/tmp/markdownpdf_pages" if name == "render" else None)
            s.add_argument("--dpi", type=int, default=110)
            s.add_argument("--format", choices=["png", "jpeg"], default="png")
        s.set_defaults(fn=fn)
    a = ap.parse_args()
    if not os.path.exists(a.file):
        raise SystemExit(f"FILE_NOT_FOUND: {a.file}")
    try:
        a.fn(a)
    except NeedPassword:
        print("PASSWORD_REQUIRED: the PDF is encrypted; ask the user for the password.", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
