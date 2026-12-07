#!/usr/bin/env python3
"""onlytext - pull only the text out of a file, cleaned for minimum AI tokens.

Commands:  help | doctor | info | read | find | export | status      (python onlytext.py -h)
Only the text that `read` prints is ever seen by the AI; everything else
(fonts, layout, metadata, page numbers, headers/footers, images) is dropped locally.
"""
import argparse, csv, hashlib, io, json, os, posixpath, re, shutil, subprocess, sys, tempfile, time, zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

HOME = Path(os.environ.get("ONLYTEXT_HOME") or (Path.home() / ".onlytext"))
OCR_CONF = 45
LABEL = {"pages": "p", "slides": "s", "sheets": "sheet", "sections": "sec", "chapters": "ch", "file": "f"}


class Fail(Exception):
    """code: 2 usage, 3 protected, 4 corrupt, 5 missing lib/tool, 6 non-English, 7 unsupported"""
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


def need(msg):
    raise Fail(5, "missing: " + msg)


# --------------------------------------------------------------------------- text cleaning
_INV = re.compile("[\u00ad\u200b\u200c\u200e\u200f\u2060\ufeff]")
_LIG = {"\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl"}
_EMO = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]")
_KEEP = set("\u2713\u2714\u2717\u2718")  # check / cross marks carry data in tables
BUL = "\u2022\u25aa\u25a0\u25cf\u25e6\u2023\u2219\u00b7\u25cb\u25c6\u25c7\u25b6\u25ba\u27a4\u27a2\u2726\u2756\u25a1"
BUL_RE = re.compile(r"^\s*(?:[" + BUL + r"]|[-\u2013\u2014*])\s+(?=\S)")
LIST_RE = re.compile(r"^\s*(?:[" + BUL + r"]|[-\u2013\u2014*])\s+\S|^\s*(?:\(?\d{1,3}[.)]|\(?[A-Za-z][.)])\s+\S")
PGNUM = re.compile(r"^\s*[-\u2013\u2014]?\s*(?:page\s*)?(?:\d{1,4}|[ivxlcdm]{1,7})(?:\s*(?:of|/)\s*\d{1,4})?\s*[-\u2013\u2014]?\s*$", re.I)
PAGEREF = re.compile(r"\s*\((?:see\s+)?(?:on\s+)?pages?\s+\d+(?:\s*[-\u2013]\s*\d+)?\)|(?<=[\w)])\s+on\s+pages?\s+\d+(?:\s*[-\u2013]\s*\d+)?", re.I)
LEADER = re.compile(r"(?:\.{4,}|(?:\. ){4,})\s*\d{1,4}\s*$")
TOC_HEAD = re.compile(r"^#*\s*(table of contents|contents|list of (figures|tables|illustrations))\s*$", re.I)
STOP = set("the of and to in a is that for it as with was on be by this are or from at an not have which you but can all if will one has their more when use these your there been than also such into each other only they its any may must should".split())


def norm(s):
    s = _INV.sub("", s).replace("\u00a0", " ").replace("\u2009", " ").replace("\u202f", " ")
    for k, v in _LIG.items():
        s = s.replace(k, v)
    return s


def strip_emoji(s):
    return _EMO.sub(lambda m: m.group(0) if m.group(0) in _KEEP else "", s)


def join_lines(lines):
    """Re-join hard-wrapped lines, fix end-of-line hyphenation, keep list rows apart."""
    rows = []
    for ln in lines:
        ln = norm(ln).strip()
        if not ln:
            continue
        if rows and not LIST_RE.match(ln):
            prev = rows[-1]
            if prev.endswith("-") and len(prev) > 1 and prev[-2].isalpha() and ln[:1].islower():
                rows[-1] = prev[:-1] + ln
            else:
                rows[-1] = prev + " " + ln
            continue
        rows.append(BUL_RE.sub("- ", ln, 1) if BUL_RE.match(ln) else ln)
    return "\n".join(rows)


def md_table(rows):
    rows = [[("" if c is None else str(c)).replace("|", "\\|").replace("\n", " ").strip() for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        return ""
    w = max(len(r) for r in rows)
    rows = [r + [""] * (w - len(r)) for r in rows]
    keep = [j for j in range(w) if any(r[j] for r in rows)]
    if not keep:
        return ""
    rows = [[r[j] for j in keep] for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "|".join("-" * 1 for _ in keep) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


_ITEM = re.compile(r"(?:- |\d{1,3}[.)] )\S")


def finish_text(paras):
    """Final pass: strip emoji, collapse spaces, one blank line between paragraphs. Code is untouched."""
    out = []
    for p in paras:
        if p.startswith("```"):
            out.append(p)
            continue
        p = strip_emoji(norm(p))
        lines = [re.sub(r"[ \t]+", " ", l).strip() for l in p.split("\n")]
        p = "\n".join(l for l in lines if l)
        if p:
            out.append(p)
    res = []
    for p in out:
        if res and _ITEM.match(p) and _ITEM.match(res[-1].rsplit("\n", 1)[-1]):
            res[-1] += "\n" + p
        else:
            res.append(p)
    return "\n\n".join(res)


def looks_english(text):
    letters = [c for c in text if c.isalpha()]
    if len(letters) > 200 and sum(1 for c in letters if c < "\u0250") / len(letters) < 0.8:
        return False
    words = re.findall(r"[A-Za-z']+", text)
    if len(words) < 80:
        return True
    return sum(1 for w in words if w.lower() in STOP) / len(words) >= 0.12


def ranges(nums):
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else f"{nums[i]}-{nums[j]}")
        i = j + 1
    return ",".join(out) or "-"


def est_tokens(chars):
    return int(chars / 4 + 0.999)


# --------------------------------------------------------------------------- OCR
def ocr_bytes(data, ext="png"):
    exe = shutil.which("tesseract")
    if not exe:
        need("tesseract OCR engine (Linux: sudo apt install tesseract-ocr | macOS: brew install tesseract | Windows: UB-Mannheim installer)")
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "i." + ext)
        with open(p, "wb") as f:
            f.write(data)
        r = subprocess.run([exe, p, "stdout", "-l", "eng", "tsv"], capture_output=True, text=True, timeout=180)
    groups = {}
    for ln in r.stdout.splitlines()[1:]:
        f = ln.split("\t")
        if len(f) < 12 or f[0] != "5":
            continue
        try:
            conf = float(f[10])
        except ValueError:
            continue
        w = f[11].strip()
        if conf < OCR_CONF or not w:
            continue
        groups.setdefault((int(f[2]), int(f[3])), {}).setdefault(int(f[4]), []).append(w)
    paras = []
    for k in sorted(groups):
        t = join_lines([" ".join(ws) for _, ws in sorted(groups[k].items())])
        if t:
            paras.append(t)
    return "\n\n".join(paras)


# --------------------------------------------------------------------------- page selection
def parse_pages(spec, n):
    s = (spec or "all").strip().lower()
    s = re.sub(r"\b(pages?|slides?|sheets?|sections?|chapters?)\b", "", s).strip()
    if s in ("", "all", "whole", "everything"):
        return list(range(1, n + 1)), False
    m = re.fullmatch(r"(first|last)\s*(\d+)", s)
    if m:
        k = max(1, int(m[2]))
        r = range(1, min(k, n) + 1) if m[1] == "first" else range(max(1, n - k + 1), n + 1)
        return list(r), k > n
    s = re.sub(r"\s*(?:to|through|thru|\u2013|\u2014)\s*", "-", s)
    s = re.sub(r"\band\b", ",", s)
    out, clipped = set(), False
    for part in re.split(r"[,\s;]+", s):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)", part)
        if m and (m[1] or m[2]):
            a, b = (int(m[1]) if m[1] else 1), (int(m[2]) if m[2] else n)
        elif part.isdigit():
            a = b = int(part)
        else:
            raise Fail(2, f"cannot understand page spec '{part}' (examples: 5-12 | 1,4,7-9 | 20- | -5 | last 5 | all)")
        if a > b:
            a, b = b, a
        if a < 1 or b > n:
            clipped = True
        a, b = max(a, 1), min(b, n)
        out.update(range(a, b + 1))
    if not out:
        raise Fail(2, f"selection is outside the document (1-{n})")
    return sorted(out), clipped


def resolve_selection(a, src):
    n = src.count
    if getattr(a, "section", None):
        q = a.section.lower()
        ol = src.outline()
        hits = [(i, e) for i, e in enumerate(ol) if q in e[1].lower()]
        if not hits:
            raise Fail(2, f"no outline entry matches '{a.section}' (run: info)")
        i, (lvl, title, start) = hits[0]
        if src.kind == "pages":
            end = n
            for lv2, _, p2 in ol[i + 1:]:
                if lv2 <= lvl:
                    end = max(start, p2 - 1) if p2 > start else start
                    break
        else:
            end = start
        print(f"#onlytext section '{title}' -> {src.kind} {start}-{end}" + (f" (also matched: {', '.join(e[1] for _, e in hits[1:4])})" if len(hits) > 1 else ""))
        return list(range(start, end + 1)), False
    return parse_pages(a.pages, n)


# --------------------------------------------------------------------------- cache / manifest
def file_id(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        h.update(f.read(1 << 20))
    h.update(str(os.path.getsize(path)).encode())
    return h.hexdigest()[:10]


def cdir(path):
    slug = re.sub(r"[^a-z0-9]+", "-", Path(path).stem.lower()).strip("-")[:40] or "file"
    d = HOME / f"{slug}-{file_id(path)}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_man(d):
    f = d / "manifest.json"
    return json.loads(f.read_text("utf-8")) if f.exists() else {}


def save_man(d, m):
    (d / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), "utf-8")


def optkey(a):
    k = ("o" if getattr(a, "ocr", False) else "") + ("t" if getattr(a, "toc", False) else "") + ("n" if getattr(a, "notes", False) else "")
    return k or "-"


# --------------------------------------------------------------------------- PDF
_MONO = re.compile(r"mono|courier|consolas|menlo|typewriter|lucida console|source code", re.I)


def _key(t):
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", t.lower())).strip()[:120]


def _rs(s):
    return f"{round(s * 2) / 2:.1f}"


class Pdf:
    kind = "pages"

    def __init__(self, path, a, d):
        self.path, self.ocr, self.keep_toc, self.pw = path, a.ocr, a.toc, a.password
        self.d, self.ok = d, optkey(a)
        self.fz = None
        try:
            try:
                import pymupdf as fz
            except ImportError:
                import fitz as fz
            self.fz = fz
        except ImportError:
            pass
        if self.fz:
            self._open_fitz()
        else:
            self._open_fallback()
        if self.count < 1:
            raise Fail(4, "PDF has no pages")
        self._st = None

    # -- opening
    def _open_fitz(self):
        try:
            self.doc = self.fz.open(self.path)
        except Exception as e:
            raise Fail(4, f"corrupt or unreadable PDF ({e})")
        if self.doc.needs_pass:
            if not self.pw or not self.doc.authenticate(self.pw):
                raise Fail(3, "PDF is password-protected" + (" (wrong password)" if self.pw else " (supply password=...)"))
        self.count = self.doc.page_count
        self.mode = "fitz"

    def _open_fallback(self):
        self.mode = None
        if shutil.which("pdftotext") and shutil.which("pdfinfo"):
            cmd = ["pdfinfo"] + (["-upw", self.pw] if self.pw else []) + [self.path]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if "ncorrect password" in r.stderr:
                raise Fail(3, "PDF is password-protected" + (" (wrong password)" if self.pw else " (supply password=...)"))
            m = re.search(r"Pages:\s+(\d+)", r.stdout)
            if not m:
                raise Fail(4, "corrupt or unreadable PDF")
            self.count, self.mode = int(m[1]), "poppler"
            return
        try:
            import pypdf
        except ImportError:
            need("pip install pymupdf   (best; or install poppler-utils, or pip install pypdf)")
        try:
            rd = pypdf.PdfReader(self.path)
            if rd.is_encrypted and not (self.pw and rd.decrypt(self.pw)):
                raise Fail(3, "PDF is password-protected" + (" (wrong password)" if self.pw else " (supply password=...)"))
            self.rd, self.count, self.mode = rd, len(rd.pages), "pypdf"
        except Fail:
            raise
        except Exception as e:
            raise Fail(4, f"corrupt or unreadable PDF ({e})")

    def outline(self):
        try:
            if self.mode == "fitz":
                return [(l, t.strip(), p) for l, t, p in self.doc.get_toc() if p > 0 and t.strip()]
        except Exception:
            pass
        return []

    # -- document-wide stats (body size, heading sizes, repeated header/footer text)
    def _blk(self, b):
        lines, wsz, n, mono = [], 0.0, 0, 0
        for l in b["lines"]:
            lines.append("".join(s["text"] for s in l["spans"]))
            for s in l["spans"]:
                c = len(s["text"].strip())
                wsz += s["size"] * c
                n += c
                if c and ((s["flags"] & 8) or _MONO.search(s["font"])):
                    mono += c
        return lines, (wsz / n if n else 0.0), (n > 0 and mono > 0.8 * n)

    def stats(self):
        if self._st:
            return self._st
        f = self.d / "pdfstats.json"
        if f.exists():
            self._st = json.loads(f.read_text("utf-8"))
            return self._st
        if self.mode != "fitz":
            self._st = {"margin": [], "levels": {}}
            return self._st
        n = self.count
        sample = sorted(set(round(1 + k * (n - 1) / 39) for k in range(40))) if n > 40 else list(range(1, n + 1))
        sizes, mk = Counter(), Counter()
        for p in sample:
            page = self.doc[p - 1]
            H = page.rect.height
            seen = set()
            for b in page.get_text("dict", flags=self.fz.TEXT_MEDIABOX_CLIP)["blocks"]:
                if b["type"] != 0:
                    continue
                lines, size, mono = self._blk(b)
                t = " ".join(lines).strip()
                if not t:
                    continue
                sizes[_rs(size)] += len(t)
                if b["bbox"][3] < H * 0.09 or b["bbox"][1] > H * 0.91:
                    seen.add(_key(t))
            mk.update(seen)
        thr = max(2, int(0.3 * len(sample))) if len(sample) >= 4 else (2 if len(sample) >= 2 else 10 ** 6)
        margin = [k for k, c in mk.items() if c >= thr]
        levels = {}
        if sizes:
            body = float(max(sizes, key=sizes.get))
            tot = sum(sizes.values())
            heads = sorted((float(s) for s in sizes if float(s) >= body * 1.15 and sizes[s] < 0.2 * tot), reverse=True)[:3]
            levels = {f"{h:.1f}": i + 1 for i, h in enumerate(heads)}
        self._st = {"margin": margin, "levels": levels}
        f.write_text(json.dumps(self._st), "utf-8")
        return self._st

    # -- per-page extraction (cached)
    def unit(self, i):
        f = self.d / f"u-{self.ok}-{i}.json"
        if f.exists():
            return json.loads(f.read_text("utf-8"))
        u = self._extract(i)
        f.write_text(json.dumps(u, ensure_ascii=False), "utf-8")
        return u

    def _extract(self, i):
        if self.mode == "fitz":
            return self._extract_fitz(i)
        return self._extract_plain(i)

    def _ocr_page(self, page):
        return ocr_bytes(page.get_pixmap(dpi=200).tobytes("png"))

    def _extract_fitz(self, i):
        fz, page = self.fz, self.doc[i - 1]
        W, H = page.rect.width, page.rect.height
        st = self.stats()
        margin = set(st["margin"])
        flags = fz.TEXT_MEDIABOX_CLIP | fz.TEXT_PRESERVE_WHITESPACE | (fz.TEXT_PRESERVE_IMAGES if self.ocr else 0)
        d = page.get_text("dict", flags=flags)
        raw = len(page.get_text())
        items, nimg = [], 0
        tabs = []
        try:
            tabs = [t for t in page.find_tables().tables if t.row_count >= 2 and t.col_count >= 2]
        except Exception:
            pass
        rects = [fz.Rect(t.bbox) for t in tabs]
        for t, r in zip(tabs, rects):
            md = md_table(t.extract())
            if md:
                items.append(dict(kind="table", text=md, x0=r.x0, y0=r.y0, x1=r.x1, y1=r.y1))
        if not self.ocr:
            try:
                nimg = sum(1 for im in page.get_image_info() if (im["bbox"][2] - im["bbox"][0]) > 30 and (im["bbox"][3] - im["bbox"][1]) > 30)
            except Exception:
                nimg = 0
        for b in d["blocks"]:
            x0, y0, x1, y1 = b["bbox"]
            if b["type"] == 1:
                if (x1 - x0) > 30 and (y1 - y0) > 30:
                    nimg += 1
                if self.ocr and (x1 - x0) > 60 and (y1 - y0) > 25:
                    try:
                        t = ocr_bytes(b["image"], b.get("ext", "png"))
                    except Fail:
                        raise
                    except Exception:
                        t = ""
                    if len(t) >= 15:
                        items.append(dict(kind="ocr", text=t, x0=x0, y0=y0, x1=x1, y1=y1))
                continue
            lines, size, mono = self._blk(b)
            text = " ".join(lines).strip()
            if not text:
                continue
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if any(r.contains(fz.Point(cx, cy)) for r in rects):
                continue
            if (y1 < H * 0.09 or y0 > H * 0.91) and (PGNUM.match(text) or _key(text) in margin):
                continue
            items.append(dict(kind="text", lines=lines, size=size, mono=mono, x0=x0, y0=y0, x1=x1, y1=y1))
        notext = not any(it["kind"] in ("text", "ocr") for it in items)
        if notext and self.ocr and not any(it["kind"] in ("table", "ocr") for it in items):
            try:
                t = self._ocr_page(page)
            except Fail:
                raise
            except Exception:
                t = ""
            if t:
                items.append(dict(kind="ocr", text=t, x0=0, y0=0, x1=W, y1=H))
                notext = False
        paras = self._to_paras(order_items(items, W), st)
        toc = False
        if not self.keep_toc:
            paras, toc = toc_filter(paras)
        if any(re.search(r"intentionally\s+(left\s+)?blank", p, re.I) and len(p) < 80 for p in paras) and len(paras) <= 2:
            paras = []
        text = finish_text(paras)
        text = self._links(page, text)
        text = PAGEREF.sub("", text)
        return dict(t=text, img=nimg, raw=raw, notext=notext and not text, toc=toc)

    def _to_paras(self, items, st):
        paras, cur = [], None

        def flush():
            nonlocal cur
            if not cur:
                return
            lines = cur["lines"]
            if cur["mono"]:
                body = "\n".join(l.rstrip() for l in lines if l.strip())
                paras.append(("```\n" + body + "\n```") if len(lines) > 1 else "`" + body.strip() + "`")
            else:
                t = join_lines(lines)
                lvl = st["levels"].get(_rs(cur["size"]))
                if lvl and t and "\n" not in t and len(t) <= 140 and not PGNUM.match(t):
                    t = "#" * lvl + " " + t
                if t:
                    paras.append(t)
            cur = None

        for it in items:
            if it["kind"] != "text":
                flush()
                paras.append(it["text"])
                continue
            if cur and cur["mono"] == it["mono"] and abs(cur["size"] - it["size"]) < 0.6 \
                    and -2 < it["y0"] - cur["y1"] < 0.35 * it["size"] + (0.6 * it["size"] if it["mono"] else 0) \
                    and it["x0"] >= cur["x0"] - 2 * it["size"] \
                    and not (any(LIST_RE.match(l) for l in cur["lines"]) and it["x0"] <= cur["x0"] + 1):
                cur["lines"] = cur["lines"] + it["lines"]
                cur["y1"] = it["y1"]
                continue
            flush()
            cur = dict(it)
        flush()
        return paras

    def _links(self, page, text):
        try:
            links = page.get_links()
        except Exception:
            return text
        done = set()
        for l in links:
            uri = l.get("uri")
            if not uri or l.get("kind") != self.fz.LINK_URI:
                continue
            r = self.fz.Rect(l["from"])
            t = " ".join(w[4] for w in page.get_text("words") if r.contains(self.fz.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))).strip()
            if len(t) < 2 or t.lower().startswith(("http", "www.")) or t in done:
                continue
            if t in text and f"[{t}](" not in text:
                text = text.replace(t, f"[{t}]({uri})", 1)
                done.add(t)
        return text

    # -- fallbacks without PyMuPDF
    def _extract_plain(self, i):
        if self.mode == "poppler":
            cmd = ["pdftotext", "-f", str(i), "-l", str(i), "-enc", "UTF-8"] + (["-upw", self.pw] if self.pw else []) + [self.path, "-"]
            raw = subprocess.run(cmd, capture_output=True, text=True).stdout
        else:
            try:
                raw = self.rd.pages[i - 1].extract_text() or ""
            except Exception:
                raw = ""
        notext = not raw.strip()
        if notext and self.ocr:
            if self.mode == "poppler" and shutil.which("pdftoppm"):
                with tempfile.TemporaryDirectory() as td:
                    subprocess.run(["pdftoppm", "-r", "200", "-f", str(i), "-l", str(i), "-png"] + (["-upw", self.pw] if self.pw else []) + [self.path, os.path.join(td, "p")], capture_output=True)
                    pngs = sorted(Path(td).glob("p*.png"))
                    raw = ocr_bytes(pngs[0].read_bytes()) if pngs else ""
            else:
                need("pip install pymupdf (OCR of PDFs needs PyMuPDF or poppler-utils)")
        lines = [l for l in raw.split("\n")]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and PGNUM.match(lines[-1]):
            lines.pop()
        if lines and PGNUM.match(lines[0]):
            lines.pop(0)
        paras, buf = [], []
        for l in lines + [""]:
            if l.strip():
                buf.append(l)
            elif buf:
                paras.append(join_lines(buf))
                buf = []
        toc = False
        if not self.keep_toc:
            paras, toc = toc_filter(paras)
        text = PAGEREF.sub("", finish_text(paras))
        return dict(t=text, img=0, raw=len(raw), notext=notext and not text, toc=toc)


def order_items(items, W):
    """Reading order: top-to-bottom, with simple two-column handling between full-width items."""
    items = sorted(items, key=lambda x: (x["y0"], x["x0"]))
    out, seg, mid = [], [], W / 2

    def flush():
        left = [x for x in seg if x["x1"] <= mid + 6]
        right = [x for x in seg if x["x0"] >= mid - 6 and x not in left]
        if len(left) >= 2 and len(right) >= 2 and len(left) + len(right) == len(seg):
            out.extend(sorted(left, key=lambda x: x["y0"]) + sorted(right, key=lambda x: x["y0"]))
        else:
            out.extend(seg)
        seg.clear()

    for it in items:
        if (it["x1"] - it["x0"]) > 0.6 * W:
            flush()
            out.append(it)
        else:
            seg.append(it)
    flush()
    return out


def toc_filter(paras):
    """Drop table-of-contents rows; report whether the whole page was a contents page."""
    rows = [r for p in paras for r in p.split("\n") if r.strip()]
    hits = [r for r in rows if LEADER.search(r)]
    first = next((p for p in paras[:2] if TOC_HEAD.match(p.strip())), None)
    if first or (len(hits) >= 5 and len(hits) / max(1, len(rows)) >= 0.5):
        return [], True
    if hits:
        paras = ["\n".join(r for r in p.split("\n") if not LEADER.search(r)) for p in paras]
        paras = [p for p in paras if p.strip()]
    return paras, False


# --------------------------------------------------------------------------- other formats (eager: all units at once)
class Eager:
    def __init__(self, kind, units, outline):
        self.kind, self.units, self._ol = kind, units, outline
        self.count = len(units)

    def outline(self):
        return self._ol

    def unit(self, i):
        return self.units[i - 1]


def split_sections(items):
    """items: [(text, imgs)] with '#'-marked headings -> (units, outline)."""
    def lvl(t):
        m = re.match(r"(#{1,6}) ", t)
        return len(m[1]) if m else 0

    levels = [lvl(t) for t, _ in items]
    present = [l for l in levels if l]
    if not present:
        txt = finish_text([t for t, _ in items])
        return [dict(t=txt, img=sum(g for _, g in items), raw=len(txt), notext=not txt, toc=False)], []
    mn = min(present)
    groups, cur = [], []
    for (t, g), l in zip(items, levels):
        if l == mn and cur and any(lvl(x) == mn for x, _ in cur):
            groups.append(cur)
            cur = []
        cur.append((t, g))
    groups.append(cur)
    units, outline = [], []
    for gi, grp in enumerate(groups, 1):
        txt = finish_text([t for t, _ in grp])
        units.append(dict(t=txt, img=sum(g for _, g in grp), raw=len(txt), notext=not txt, toc=False))
        for t, _ in grp:
            l = lvl(t)
            if l and l <= mn + 1:
                outline.append((l - mn + 1, re.sub(r"^#+ ", "", t.split("\n")[0]), gi))
    return units, outline


def read_text_file(path):
    data = Path(path).read_bytes()
    if b"\x00" in data[:4096] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise Fail(7, f"'{Path(path).name}' looks like a binary file, not text")
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return data.decode("utf-8", "ignore")


def light_clean(txt):
    txt = strip_emoji(norm(txt))
    txt = "\n".join(l.rstrip() for l in txt.splitlines())
    return re.sub(r"\n{3,}", "\n\n", txt).strip()


def build_text(path, o, ext):
    txt = read_text_file(path)
    if ext in ("md", "markdown"):
        lines, fence, items, cur = txt.splitlines(), False, [], []
        for l in lines:
            if l.lstrip().startswith("```"):
                fence = not fence
            if not fence and re.match(r"#{1,6} \S", l) and cur:
                items.append("\n".join(cur))
                cur = []
            cur.append(l)
        items.append("\n".join(cur))
        units = []
        for t in items:
            t = light_clean(t)
            units.append(dict(t=t, img=0, raw=len(t), notext=not t, toc=False))
        ol = []
        for gi, t in enumerate(items, 1):
            m = re.match(r"(#{1,6}) (.+)", t.strip())
            if m:
                ol.append((len(m[1]), m[2].strip(), gi))
        if len(units) > 1:
            return "sections", units, ol
        return "file", units, []
    if ext == "json":
        try:
            txt = json.dumps(json.loads(txt), separators=(",", ":"), ensure_ascii=False)
        except Exception:
            pass
        t = txt.strip()
    elif ext in ("txt", "text", "rst", "log", ""):
        t = light_clean(txt)
    else:  # code / data / config: keep content exactly, only trim trailing space and blank runs
        t = re.sub(r"\n{3,}", "\n\n", "\n".join(l.rstrip() for l in txt.splitlines())).strip()
    return "file", [dict(t=t, img=0, raw=len(t), notext=not t, toc=False)], []


def build_csv(path, o, ext):
    txt = read_text_file(path)
    delim = "\t" if ext == "tsv" else ","
    try:
        delim = csv.Sniffer().sniff(txt[:4096], delimiters=",;\t|").delimiter if ext == "csv" else delim
    except Exception:
        pass
    rows = list(csv.reader(io.StringIO(txt), delimiter=delim))
    t = md_table(rows)
    return "file", [dict(t=t, img=0, raw=len(txt), notext=not t, toc=False)], []


def _fmt(v):
    import datetime
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) and abs(v) < 1e15 else format(v, ".10g")
    if isinstance(v, datetime.datetime):
        return v.date().isoformat() if v.time() == datetime.time(0) else v.isoformat(sep=" ")
    if isinstance(v, (datetime.date, datetime.time)):
        return v.isoformat()
    return str(v)


def build_xlsx(path, o, ext):
    try:
        import openpyxl
    except ImportError:
        need("pip install openpyxl")
    check_office(path)
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        raise Fail(4, f"corrupt or unreadable spreadsheet ({e})")
    units, ol = [], []
    for k, ws in enumerate(wb.worksheets, 1):
        rows = [[_fmt(c) for c in r] for r in ws.iter_rows(values_only=True)]
        t = ws.title + "\n" + md_table(rows) if any(any(r) for r in rows) else ""
        units.append(dict(t=t.strip(), img=0, raw=len(t), notext=not t.strip(), toc=False))
        ol.append((1, ws.title, k))
    return "sheets", units, ol


def check_office(path):
    with open(path, "rb") as f:
        if f.read(8) == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise Fail(3, "Office file is password-protected (encrypted) or legacy format")


def build_docx(path, o, ext):
    try:
        import docx
        from docx.oxml.ns import qn
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        need("pip install python-docx")
    check_office(path)
    try:
        d = docx.Document(path)
    except Exception as e:
        raise Fail(4, f"corrupt or unreadable DOCX ({e})")
    part = d.part
    items, num = [], 0

    def run_text(r, cnt):
        s = []
        for el in r.iterchildren():
            tag = el.tag.split("}")[1]
            if tag == "t":
                s.append(el.text or "")
            elif tag in ("tab", "br"):
                s.append(" ")
            elif tag == "noBreakHyphen":
                s.append("-")
            elif tag in ("drawing", "pict"):
                cnt[0] += 1
                if o.ocr:
                    for bl in el.iter(qn("a:blip")):
                        rid = bl.get(qn("r:embed"))
                        try:
                            t = ocr_bytes(part.related_parts[rid].blob)
                        except Fail:
                            raise
                        except Exception:
                            t = ""
                        if t:
                            s.append(" " + t.replace("\n\n", " ") + " ")
        return "".join(s)

    def para_text(p, cnt):
        out = []
        for ch in p._p.iterchildren():
            tag = ch.tag.split("}")[1]
            if tag == "r":
                out.append(run_text(ch, cnt))
            elif tag == "hyperlink":
                txt = "".join(run_text(r, cnt) for r in ch.iter(qn("w:r")))
                rid = ch.get(qn("r:id"))
                url = part.rels[rid].target_ref if rid and rid in part.rels else None
                if url and txt.strip() and not url.startswith("#") and txt.strip() != url:
                    out.append(f"[{txt.strip()}]({url})")
                else:
                    out.append(txt)
            elif tag in ("ins", "smartTag"):
                for r in ch.iter(qn("w:r")):
                    out.append(run_text(r, cnt))
        return re.sub(r"\s+", " ", "".join(out)).strip()

    for ch in d.element.body.iterchildren():
        tag = ch.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(ch, d)
            cnt = [0]
            text = para_text(p, cnt)
            sname = (p.style.name if p.style is not None else "") or ""
            if not o.toc and re.match(r"(toc|table of contents)", sname, re.I):
                continue
            if not text:
                if cnt[0]:
                    items.append(("", cnt[0]))
                continue
            m = re.match(r"heading (\d)", sname, re.I)
            if m:
                text, num = "#" * int(m[1]) + " " + text, 0
            elif sname.lower() == "title":
                text, num = "# " + text, 0
            elif ch.pPr is not None and ch.pPr.numPr is not None or sname.lower().startswith("list"):
                if "number" in sname.lower():
                    num += 1
                    text = f"{num}. {text}"
                else:
                    text, num = "- " + text, 0
            else:
                num = 0
            items.append((text, cnt[0]))
        elif tag == "tbl":
            num = 0
            t = Table(ch, d)
            rows = []
            for tr in t.rows:
                seen, cells = set(), []
                for c in tr.cells:
                    if id(c._tc) in seen:
                        continue
                    seen.add(id(c._tc))
                    cells.append(" ".join(pp.text for pp in c.paragraphs).strip())
                rows.append(cells)
            md = md_table(rows)
            if md:
                items.append((md, 0))
    items = [(t, g) for t, g in items if t or g]
    units, ol = split_sections([(t, g) for t, g in items if t] + [("", sum(g for t, g in items if not t))] if any(not t for t, _ in items) else items)
    return "sections" if len(units) > 1 else "file", units, ol


def build_pptx(path, o, ext):
    try:
        from pptx import Presentation
    except ImportError:
        need("pip install python-pptx")
    check_office(path)
    try:
        prs = Presentation(path)
    except Exception as e:
        raise Fail(4, f"corrupt or unreadable PPTX ({e})")

    def flat(shapes):
        for s in shapes:
            if getattr(s, "shape_type", None) == 6:
                yield from flat(s.shapes)
            else:
                yield s

    def para_md(p):
        out = []
        for r in p.runs:
            try:
                addr = r.hyperlink.address
            except Exception:
                addr = None
            t = r.text
            out.append(f"[{t.strip()}]({addr})" if addr and t.strip() and t.strip() != addr else t)
        return re.sub(r"\s+", " ", "".join(out) or p.text.replace("\v", " ")).strip()

    units, ol = [], []
    for k, slide in enumerate(prs.slides, 1):
        title_id = slide.shapes.title.shape_id if slide.shapes.title is not None else None
        paras, imgs, title = [], 0, ""
        for sh in sorted(flat(slide.shapes), key=lambda s: ((s.top or 0), (s.left or 0))):
            pt = ""
            if sh.is_placeholder:
                pt = str(sh.placeholder_format.type)
                if any(x in pt for x in ("SLIDE_NUMBER", "FOOTER", "DATE")):
                    continue
            if getattr(sh, "has_table", False) and sh.has_table:
                md = md_table([[c.text for c in r.cells] for r in sh.table.rows])
                if md:
                    paras.append(md)
                continue
            if getattr(sh, "has_chart", False) and sh.has_chart:
                imgs += 1
                continue
            try:
                blob = sh.image.blob
                imgs += 1
                if o.ocr:
                    t = ocr_bytes(blob)
                    if t:
                        paras.append(t)
                continue
            except AttributeError:
                pass
            except Fail:
                raise
            except Exception:
                imgs += 1
                continue
            if sh.has_text_frame:
                rows = [para_md(p) for p in sh.text_frame.paragraphs]
                rows = [r for r in rows if r]
                if not rows:
                    continue
                if sh.shape_id == title_id:
                    title = rows[0]
                    paras.append("## " + " ".join(rows))
                elif "BODY" in pt or "OBJECT" in pt:
                    paras.append("\n".join("- " + r for r in rows))
                else:
                    paras.append("\n".join(rows))
        if o.notes and slide.has_notes_slide:
            nt = slide.notes_slide.notes_text_frame.text.strip() if slide.notes_slide.notes_text_frame is not None else ""
            if nt:
                paras.append("Notes: " + re.sub(r"\s+", " ", nt))
        t = finish_text(paras)
        units.append(dict(t=t, img=imgs, raw=len(t), notext=not t, toc=False))
        ol.append((1, title or f"slide {k}", k))
    return "slides", units, ol


BLOCKS_T = {"p", "div", "section", "article", "main", "body", "blockquote", "li", "dl", "dd", "dt", "figure", "figcaption", "details", "summary", "header", "center", "address", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "table", "pre"}


def html_to_items(html):
    try:
        from bs4 import BeautifulSoup, NavigableString, Comment
    except ImportError:
        need("pip install beautifulsoup4")
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "svg", "template", "iframe", "nav", "footer", "aside", "form", "button", "select", "head"]):
        t.decompose()
    imgs = len(soup.find_all("img"))
    ws = lambda s: re.sub(r"\s+", " ", s).strip()

    def inl(c):
        if c.name == "a":
            txt, href = ws(inline(c)), c.get("href", "")
            if txt and href and not href.startswith(("#", "javascript:")) and txt != href:
                return f"[{txt}]({href})"
            return txt
        if c.name == "br":
            return " "
        if c.name == "img":
            return ""
        return inline(c)

    def inline(node):
        out = []
        for c in node.children:
            if isinstance(c, Comment):
                continue
            out.append(str(c) if isinstance(c, NavigableString) else inl(c))
        return "".join(out)

    paras = []

    def listmd(lst, depth=0):
        rows = []
        for k, li in enumerate(lst.find_all("li", recursive=False), 1):
            nested = [x for x in li.children if getattr(x, "name", None) in ("ul", "ol")]
            for n_ in nested:
                n_.extract()
            t = ws(inline(li))
            if t:
                rows.append(("  " * depth) + (f"{k}. " if lst.name == "ol" else "- ") + t)
            for n_ in nested:
                rows.append(listmd(n_, depth + 1))
        return "\n".join(r for r in rows if r)

    def table(tb):
        rows = []
        for tr in tb.find_all("tr"):
            rows.append([ws(inline(c)) for c in tr.find_all(["th", "td"], recursive=False)])
        return md_table(rows)

    def block(node):
        buf = []

        def flush():
            t = ws("".join(buf))
            buf.clear()
            if t:
                paras.append(t)

        for c in node.children:
            if isinstance(c, Comment):
                continue
            if isinstance(c, NavigableString):
                buf.append(str(c))
                continue
            n = c.name
            if n in ("h1", "h2", "h3", "h4", "h5", "h6"):
                flush()
                t = ws(inline(c))
                if t:
                    paras.append("#" * int(n[1]) + " " + t)
            elif n in ("ul", "ol"):
                flush()
                t = listmd(c)
                if t:
                    paras.append(t)
            elif n == "table":
                flush()
                t = table(c)
                if t:
                    paras.append(t)
            elif n == "pre":
                flush()
                paras.append("```\n" + c.get_text().strip("\n") + "\n```")
            elif n in BLOCKS_T:
                flush()
                if c.find(list(BLOCKS_T)):
                    block(c)
                else:
                    t = ws(inline(c))
                    if t:
                        paras.append(t)
            elif n == "br":
                buf.append(" ")
            elif n == "hr":
                flush()
            else:
                buf.append(inl(c))
        flush()

    block(soup.body or soup)
    return [(p, 0) for p in paras], imgs


def build_html(path, o, ext):
    items, imgs = html_to_items(read_text_file(path))
    units, ol = split_sections(items)
    units[0]["img"] = imgs
    return ("sections" if len(units) > 1 else "file"), units, ol


def build_epub(path, o, ext):
    try:
        z = zipfile.ZipFile(path)
        cont = z.read("META-INF/container.xml").decode("utf-8", "ignore")
        opf_path = re.search(r'full-path="([^"]+)"', cont)[1]
        opf = z.read(opf_path).decode("utf-8", "ignore")
    except Exception as e:
        raise Fail(4, f"corrupt or unreadable EPUB ({e})")
    man = {}
    for m in re.finditer(r"<item\b([^>]*)>", opf):
        at = m[1]
        i, h = re.search(r'\bid="([^"]+)"', at), re.search(r'\bhref="([^"]+)"', at)
        if i and h:
            man[i[1]] = (unquote(h[1]), "nav" in (re.search(r'properties="([^"]*)"', at) or [None, ""])[1], re.search(r'media-type="([^"]*)"', at)[1] if re.search(r'media-type="([^"]*)"', at) else "")
    base = posixpath.dirname(opf_path)
    units, ol = [], []
    for m in re.finditer(r'<itemref\b[^>]*idref="([^"]+)"', opf):
        ent = man.get(m[1])
        if not ent or ent[1] or "html" not in ent[2]:
            continue
        try:
            html = z.read(posixpath.normpath(posixpath.join(base, ent[0]))).decode("utf-8", "ignore")
        except KeyError:
            continue
        items, imgs = html_to_items(html)
        t = finish_text([p for p, _ in items])
        if len(t) < 30:
            continue
        if not o.toc and TOC_HEAD.match(t.split("\n")[0]):
            continue
        units.append(dict(t=t, img=imgs, raw=len(t), notext=False, toc=False))
        first = next((p for p, _ in items if p.startswith("#")), None)
        ol.append((1, re.sub(r"^#+ ", "", first) if first else f"chapter {len(units)}", len(units)))
    if not units:
        raise Fail(4, "EPUB contains no readable chapters")
    return "chapters", units, ol


def build_image(path, o, ext):
    if not o.ocr:
        return "file", [dict(t="", img=1, raw=0, notext=True, toc=False)], []
    t = finish_text([ocr_bytes(Path(path).read_bytes(), ext)])
    return "file", [dict(t=t, img=1, raw=len(t), notext=not t, toc=False)], []


def soffice_convert(path, target):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None
    td = tempfile.mkdtemp()
    subprocess.run([exe, "--headless", "--convert-to", target, "--outdir", td, path], capture_output=True, timeout=240)
    out = Path(td) / (Path(path).stem + "." + target)
    return str(out) if out.exists() else None


def build_pandoc(path, o, ext):
    exe = shutil.which("pandoc")
    if not exe:
        need(f".{ext} needs LibreOffice (soffice) or pandoc; install one of them")
    r = subprocess.run([exe, path, "-t", "gfm-raw_html", "--wrap=none"], capture_output=True, text=True, timeout=240)
    if r.returncode:
        raise Fail(4, f"pandoc could not read the file: {r.stderr.strip()[:200]}")
    t = light_clean(r.stdout)
    return "file", [dict(t=t, img=0, raw=len(t), notext=not t, toc=False)], []


IMG_EXT = {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "gif", "webp"}
LEGACY = {"doc": ("docx", build_docx), "rtf": ("docx", build_docx), "odt": ("docx", build_docx), "xls": ("xlsx", build_xlsx), "ods": ("xlsx", build_xlsx),
          "ppt": ("pptx", build_pptx), "odp": ("pptx", build_pptx), "pps": ("pptx", build_pptx)}


def open_source(path, a):
    if not os.path.isfile(path):
        raise Fail(2, f"file not found: {path}")
    ext = Path(path).suffix.lower().lstrip(".")
    d = cdir(path)
    if ext == "pdf":
        return Pdf(path, a, d)
    ok = optkey(a)
    cache = d / f"eager-{ok}.json"
    if cache.exists():
        j = json.loads(cache.read_text("utf-8"))
        return Eager(j["kind"], j["units"], [tuple(x) for x in j["outline"]])
    if ext in ("docx", "docm", "dotx"):
        res = build_docx(path, a, ext)
    elif ext in ("pptx", "pptm", "potx"):
        res = build_pptx(path, a, ext)
    elif ext in ("xlsx", "xlsm", "xltx"):
        res = build_xlsx(path, a, ext)
    elif ext in LEGACY:
        target, fn = LEGACY[ext]
        conv = soffice_convert(path, target)
        res = fn(conv, a, target) if conv else (build_pandoc(path, a, ext) if ext in ("doc", "rtf", "odt") and shutil.which("pandoc") else need(f".{ext} needs LibreOffice (soffice) to convert; install it or save the file as .{target}"))
    elif ext in ("csv", "tsv"):
        res = build_csv(path, a, ext)
    elif ext in ("html", "htm", "xhtml"):
        res = build_html(path, a, ext)
    elif ext == "epub":
        res = build_epub(path, a, ext)
    elif ext in IMG_EXT:
        res = build_image(path, a, ext)
    elif ext in ("zip", "7z", "rar", "gz", "exe", "dll", "bin", "mp3", "mp4", "mkv", "avi", "mov", "wav", "iso"):
        raise Fail(7, f".{ext} is not a readable document type")
    else:
        res = build_text(path, a, ext)
    kind, units, ol = res
    cache.write_text(json.dumps(dict(kind=kind, units=units, outline=ol), ensure_ascii=False), "utf-8")
    return Eager(kind, units, ol)


# --------------------------------------------------------------------------- assembling
def can_join(prev, nxt):
    last, first = prev.rsplit("\n\n", 1)[-1], nxt.split("\n\n", 1)[0]
    return bool(last) and not last.startswith(("#", "|", "```", "- ", "`")) and not first.startswith(("#", "|", "```", "- ", "`")) \
        and last[-1] not in ".!?:;)\"\u201d'\u2019]" and first[:1].islower()


def assemble(items, kind, marks=False):
    parts, prev = [], None
    for idx, u in items:
        t = u["t"].strip()
        if not t:
            continue
        if marks:
            t = f"[{LABEL.get(kind, 'u')}{idx}]\n" + t
        if parts and kind == "pages" and not marks and prev == idx - 1 and can_join(parts[-1], t):
            p = parts[-1]
            parts[-1] = (p[:-1] + t) if p.endswith("-") and p[-2:-1].isalpha() else (p + " " + t)
        else:
            parts.append(t)
        prev = idx
    return "\n\n".join(parts)


# --------------------------------------------------------------------------- commands
HELP_TEXT = """/onlytext <file> [pages] [arguments]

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
help                   Show this list."""


def cmd_help(a):
    print(HELP_TEXT)


def cmd_doctor(a):
    def has(mod):
        try:
            __import__(mod)
            return True
        except Exception:
            return False

    rows = [("PDF (best)", has("pymupdf") or has("fitz"), "pip install pymupdf"),
            ("PDF (fallback)", bool(shutil.which("pdftotext")) or has("pypdf"), "poppler-utils or pip install pypdf"),
            ("DOCX", has("docx"), "pip install python-docx"), ("PPTX", has("pptx"), "pip install python-pptx"),
            ("XLSX", has("openpyxl"), "pip install openpyxl"), ("HTML/EPUB", has("bs4"), "pip install beautifulsoup4"),
            ("OCR (ocr argument)", bool(shutil.which("tesseract")), "install the tesseract engine (apt install tesseract-ocr | brew install tesseract)"),
            ("legacy doc/xls/ppt/odt", bool(shutil.which("soffice") or shutil.which("libreoffice") or shutil.which("pandoc")), "install LibreOffice or pandoc")]
    for name, ok, hint in rows:
        print(f"{'ok     ' if ok else 'MISSING'} {name}" + ("" if ok else f"  ->  {hint}"))
    print("one-line install of all python parts: pip install pymupdf python-docx python-pptx openpyxl beautifulsoup4")


def cmd_info(a):
    src = open_source(a.file, a)
    n = src.count
    ext = Path(a.file).suffix.lower().lstrip(".")
    extra = ""
    if isinstance(src, Pdf) and src.mode == "fitz":
        idx = list(range(1, n + 1)) if n <= 400 else sorted(set(round(1 + k * (n - 1) / 399) for k in range(400)))
        notext = sum(1 for p in idx if not src.doc[p - 1].get_text("text").strip())
        imgp = sum(1 for p in idx if src.doc[p - 1].get_images())
        extra = f" no_text_layer_pages={notext}/{len(idx)} pages_with_images={imgp}/{len(idx)}"
    elif isinstance(src, Eager):
        extra = f" images={sum(u['img'] for u in src.units)}"
    print(f"#info file={Path(a.file).name} type={ext} units={src.kind} count={n}{extra} size_kb={os.path.getsize(a.file) // 1024}")
    ol = src.outline()
    if ol:
        print("#outline (title -> start)")
        for lvl, t, p in ol[:150]:
            print(f"{'  ' * (lvl - 1)}{t[:90]} -> {p}")
        if len(ol) > 150:
            print(f"... {len(ol) - 150} more entries")
    else:
        print("#outline none (use page numbers, or find <term>)")


def cmd_read(a):
    src = open_source(a.file, a)
    d = cdir(a.file)
    man = load_man(d)
    sel, clipped = resolve_selection(a, src)
    if a.reset:
        man["delivered"], man["imgpages"] = {}, {}
    dl, imgp = man.setdefault("delivered", {}), man.setdefault("imgpages", {})
    mark = "o" if a.ocr else "p"
    todo = [i for i in sel if str(i) not in dl or (a.ocr and dl[str(i)] == "p" and imgp.get(str(i), 0) > 0)]
    name = Path(a.file).name
    if not todo:
        print(f"#onlytext {name}: {src.kind} {ranges(sel)} are already in context - nothing read. held={ranges(int(k) for k in dl)}/{src.count}")
        return
    chosen, words, items = [], 0, []
    for i in todo:
        u = src.unit(i)
        w = len(u["t"].split())
        if chosen and words + w > a.max_words:
            break
        chosen.append(i)
        items.append((i, u))
        words += w
    rest = [i for i in todo if i not in chosen]
    text = assemble(items, src.kind, a.pagemarks)
    if not looks_english(text):
        raise Fail(6, "text is not English; this skill handles English only")
    for i, u in items:
        dl[str(i)] = mark
        imgp[str(i)] = u["img"] if not a.ocr else 0
    man.update(file=name, kind=src.kind, count=src.count, updated=time.strftime("%Y-%m-%d %H:%M"))
    save_man(d, man)
    if text:
        print(text)
        print()
    raw = sum(u["raw"] for _, u in items)
    out_t = est_tokens(len(text))
    nat = max(est_tokens(raw), 1500 * len(items)) if src.kind == "pages" else est_tokens(raw)
    saved = max(0, round(100 * (1 - out_t / nat))) if nat else 0
    held = ranges(int(k) for k in dl)
    print(f"#onlytext file={name} units={src.kind} new={ranges(chosen)} held={held}/{src.count} ocr={'on' if a.ocr else 'off'} words={words} tokens~{out_t} native~{nat} saved~{saved}%")
    notes = []
    imgs = [(i, u["img"]) for i, u in items if u["img"]]
    if imgs:
        notes.append(f"pictures {'OCR-processed' if a.ocr else 'NOT processed'} on {src.kind} {ranges(i for i, _ in imgs)} ({sum(g for _, g in imgs)} total)")
    nt = [i for i, u in items if u["notext"]]
    if nt:
        notes.append(f"no text layer on {src.kind} {ranges(nt)}" + ("" if a.ocr else " (scanned? re-run with ocr)"))
    tc = [i for i, u in items if u.get("toc")]
    if tc:
        notes.append(f"contents pages dropped: {ranges(tc)}")
    if clipped:
        notes.append("selection clipped to the real range")
    if rest:
        notes.append(f"output limit reached; {len(rest)} unit(s) not read yet, next={ranges(rest)}")
    if notes:
        print("#onlytext " + " | ".join(notes))


def cmd_find(a):
    src = open_source(a.file, a)
    rx = re.compile("|".join(re.escape(t) for t in a.term.split("|") if t), re.I)
    hits, total = [], 0
    for i in range(1, src.count + 1):
        t = src.unit(i)["t"]
        ms = list(rx.finditer(t))
        if ms:
            total += len(ms)
            m = ms[0]
            s = re.sub(r"\s+", " ", t[max(0, m.start() - 60): m.end() + 60])
            hits.append((i, len(ms), s))
    print(f"#find '{a.term}' in {Path(a.file).name}: {total} match(es) on {src.kind} {ranges(h[0] for h in hits)}")
    for i, c, s in hits[: a.max]:
        print(f"{LABEL.get(src.kind, 'u')}{i} (x{c}): ...{s}...")
    if len(hits) > a.max:
        print(f"... {len(hits) - a.max} more {src.kind}")


def cmd_export(a):
    src = open_source(a.file, a)
    sel, clipped = resolve_selection(a, src)
    stem, name = Path(a.file).stem, Path(a.file).name
    outdir = Path(a.out or ("/mnt/user-data/outputs" if os.path.isdir("/mnt/user-data/outputs") else "."))
    outdir.mkdir(parents=True, exist_ok=True)
    parts, cur, w = [], [], 0
    for i in sel:
        u = src.unit(i)
        n = len(u["t"].split())
        if cur and w + n > a.max_words:
            parts.append(cur)
            cur, w = [], 0
        cur.append((i, u))
        w += n
    if cur:
        parts.append(cur)
    for k, part in enumerate(parts, 1):
        lo, hi = part[0][0], part[-1][0]
        fn = f"{stem}.md" if len(parts) == 1 else f"{stem}_p{lo:04d}-{hi:04d}.md"
        src_line = f"Source: {name}, {src.kind} {ranges(i for i, _ in part)}" + (f", part {k} of {len(parts)}" if len(parts) > 1 else "")
        body = assemble(part, src.kind, a.pagemarks)
        (outdir / fn).write_text(f"# {stem}\n{src_line}\n\n{body}\n", "utf-8")
        print(f"#exported {outdir / fn} words={len(body.split())}")


def cmd_status(a):
    src_path = a.file
    d = cdir(src_path)
    m = load_man(d)
    if not m:
        print(f"#status {Path(src_path).name}: nothing read yet")
        return
    print(f"#status {m.get('file')}: {m.get('kind')} held={ranges(int(k) for k in m.get('delivered', {}))}/{m.get('count')} updated={m.get('updated')}")


def build_parser():
    p = argparse.ArgumentParser(prog="onlytext", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, sel=True):
        sp.add_argument("file")
        sp.add_argument("--ocr", action="store_true", help="OCR pictures and scanned pages (needs tesseract)")
        sp.add_argument("--toc", action="store_true", help="keep table-of-contents pages")
        sp.add_argument("--notes", action="store_true", help="include speaker notes (pptx)")
        sp.add_argument("--password", default=None)
        if sel:
            sp.add_argument("--pages", default="all", help='5-12 | 1,4,7-9 | 20- | -5 | first 10 | last 5 | all')
            sp.add_argument("--section", default=None, help="chapter/heading name from the outline")

    sub.add_parser("help").set_defaults(fn=cmd_help)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    sp = sub.add_parser("info"); common(sp, False); sp.set_defaults(fn=cmd_info)
    sp = sub.add_parser("read"); common(sp)
    sp.add_argument("--reset", action="store_true", help="forget what was already delivered (new conversation)")
    sp.add_argument("--pagemarks", action="store_true", help="prefix each unit with [p5] so the AI can cite it")
    sp.add_argument("--max-words", type=int, default=12000)
    sp.set_defaults(fn=cmd_read)
    sp = sub.add_parser("find"); common(sp, False); sp.add_argument("term", help="text to look for; use | for alternatives"); sp.add_argument("--max", type=int, default=15); sp.set_defaults(fn=cmd_find)
    sp = sub.add_parser("export"); common(sp)
    sp.add_argument("--out", default=None); sp.add_argument("--pagemarks", action="store_true"); sp.add_argument("--max-words", type=int, default=20000)
    sp.set_defaults(fn=cmd_export)
    sp = sub.add_parser("status"); sp.add_argument("file"); sp.set_defaults(fn=cmd_status)
    return p


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    a = build_parser().parse_args()
    try:
        a.fn(a)
    except Fail as e:
        print(f"#onlytext ERROR {e.code}: {e.msg}")
        sys.exit(e.code)
    except Exception as e:  # keep the AI-facing output short
        print(f"#onlytext ERROR 1: {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
