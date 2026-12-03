#!/usr/bin/env python3
"""Sanity-check extracted tables; prints a short report for the chat (never the file).

Usage: python validate.py tables.json
Checks per table: ragged/empty cells, low-confidence OCR cells, unparseable dates,
and - when Debit/Credit (or Withdrawal/Deposit) and Balance columns exist - whether
each running balance equals previous balance - debit + credit (either row order).
"""
import json, re, sys
from build_output import parse_date, parse_num

def find(hdr, pat):
    for i, h in enumerate(hdr):
        if re.search(pat, h or "", re.I):
            return i
    return None

def num(v):
    p = parse_num(v) if v else None
    if not p:
        return None
    val, _, sfx = p
    return val

def check_balance(t):
    h = t["header"]
    bal = find(h, r"balance")
    deb = find(h, r"debit|withdraw|\bdr\b")
    cre = find(h, r"credit|deposit|\bcr\b")
    if bal is None or (deb is None and cre is None):
        return None
    rows = [r + [""] * (len(h) - len(r)) for r in t["rows"]]
    def run(seq):
        bad, checked, prev = [], 0, None
        for idx, r in seq:
            b = num(r[bal])
            if b is None:
                continue
            if prev is not None:
                d = (num(r[deb]) or 0) if deb is not None else 0
                c = (num(r[cre]) or 0) if cre is not None else 0
                checked += 1
                if abs(prev - d + c - b) > 0.011:
                    bad.append(idx + 1)
            prev = b
        return bad, checked
    fwd = run(list(enumerate(rows)))
    rev = run(list(reversed(list(enumerate(rows)))))
    best = fwd if len(fwd[0]) <= len(rev[0]) else rev
    order = "oldest first" if best is fwd else "newest first"
    return best[0], best[1], order

def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    tables = data["tables"]
    print(f"{len(tables)} table(s) found in {data.get('source')}")
    for n, t in enumerate(tables, 1):
        w = len(t["header"])
        rows = t["rows"]
        ragged = sum(1 for r in rows if len(r) != w)
        empties = sum(1 for r in rows for c in r if not c)
        print(f"- Table {n} '{t.get('title') or 'untitled'}': {len(rows)} rows x {w} cols, "
              f"pages {t.get('pages') or '-'}, detection {t.get('detection')}")
        if ragged: print(f"    ! {ragged} rows with a different column count")
        if empties: print(f"    . {empties} empty cells (may be genuine blanks)")
        if t.get("low_conf"): print(f"    ! {len(t['low_conf'])} low-confidence OCR cells (marked [?]): check against the image")
        di = find(t["header"], r"date")
        if di is not None:
            vals = [r[di] for r in rows if len(r) > di and r[di]]
            bad = [v for v in vals if parse_date(v) is None]
            if bad: print(f"    ! {len(bad)} date value(s) not recognised, e.g. {bad[:3]}")
        res = check_balance(t)
        if res:
            bad, checked, order = res
            if bad:
                print(f"    ! running balance mismatch on {len(bad)} of {checked} rows ({order}), "
                      f"data rows {bad[:10]}{'...' if len(bad)>10 else ''} - likely OCR/extraction error or a missing row")
            else:
                print(f"    OK running balance reconciles on all {checked} checked rows ({order})")

if __name__ == "__main__":
    main()
