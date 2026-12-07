#!/usr/bin/env python3
"""editphoto finishing helper: deterministic print steps (crop, borders, grid, resize, JPG q80).

Generative work (face retouch, straightening, background, cinematic look) is done by the
image model BEFORE this script runs. Requires Pillow. OpenCV is optional (auto face box).

Usage:
  finish.py level    IN OUT [--angle DEG]   straighten (auto from eyes if OpenCV, else --angle)
  finish.py tone     IN OUT [--head x,y,w,h]  identity-safe local skin tone/colour normalise
  finish.py restore  ORIG EDITED OUT [--head x,y,w,h]  put ORIG's face detail back into an AI edit
  finish.py compare  ORIG EDITED [--head x,y,w,h]     face similarity check (0-1)
  finish.py passport IN OUT [--bg HEX] [--head x,y,w,h]
  finish.py maxi     IN OUT                 (IN = finished passport JPG)
  finish.py stage    IN OUT [--head x,y,w,h]  fit portrait on a 1280x720 canvas, print new head box
  finish.py youtube  IN OUT
  finish.py check    FILE
"""
import argparse, sys
import math
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter

QUALITY = 80
W, H = 900, 1200          # 3x4 in at 300 dpi, 3:4
WHITE, BLACK = 10, 1      # white border, then 1px black outermost
HEAD_FRACTION = 0.80      # crown-to-chin height as share of the photo area height
TOP_MARGIN = 0.08         # crown sits this far below the top of the photo area


def parse_color(value):
    v = value.strip()
    if len(v) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in v):
        v = "#" + v
    return ImageColor.getrgb(v)


def auto_head_box(img):
    """Estimate crown-to-chin box with OpenCV Haar cascade; return None if unavailable."""
    try:
        import cv2, numpy as np
    except ImportError:
        return None
    gray = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
    cas = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = cas.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    top = y - 0.30 * h            # Haar box starts near the brow; add forehead and hair
    height = 1.30 * h             # approx crown-to-chin
    return int(x), int(top), int(w), int(height)


def save(img, path, dpi):
    img.convert("RGB").save(path, "JPEG", quality=QUALITY, dpi=(dpi, dpi), optimize=True)


# ---------- identity-safe face tools (never regenerate pixels) ----------

def soft_blur(arr, radius):
    """Large smooth blur of a float array using down/up sampling (no SciPy needed)."""
    h, w = arr.shape
    f = max(1, int(radius))
    im = Image.fromarray(arr.astype("float32"), "F")
    for _ in range(2):
        small = im.resize((max(1, w // f), max(1, h // f)), Image.BOX)
        im = small.resize((w, h), Image.BICUBIC)
    return np.asarray(im, dtype="float32")


def head_ellipse(size, box, feather_frac=0.12):
    w, h = size
    x, y, bw, bh = box
    m = Image.new("L", (w, h), 0)
    cx, cy = x + bw / 2, y + bh / 2
    ImageDraw.Draw(m).ellipse((cx - bw * 0.62, cy - bh * 0.56, cx + bw * 0.62, cy + bh * 0.56), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(max(2, bw * feather_frac)))
    return np.asarray(m, dtype="float32") / 255.0


def get_box(img, head):
    box = head or auto_head_box(img)
    if not box:
        sys.exit("No face box. Pass --head x,y,w,h (crown-to-chin box in source pixels).")
    return box


def tone(src, dst, head):
    """Even, soft skin tone using only chroma smoothing and a gentle lightness gain.
    Luminance detail (the face's structure and texture) is never blurred or moved."""
    img = Image.open(src).convert("RGB")
    box = get_box(img, head)
    Y, Cb, Cr = [np.asarray(c, dtype="float32") for c in img.convert("YCbCr").split()]
    ell = head_ellipse(img.size, box)
    skin = ((Cr > 133) & (Cr < 180) & (Cb > 77) & (Cb < 130) & (ell > 0.5)).astype("float32")
    if skin.sum() < 500:
        skin = (ell > 0.5).astype("float32")
    wgt = np.clip(soft_blur(skin, max(2, box[2] / 25)) * ell, 0, 1)
    n = max(wgt.sum(), 1.0)
    # 1) even out blotches and redness: smooth chroma only (masked, so background does not bleed in)
    r = max(3, box[2] / 10)
    den = soft_blur(wgt, r) + 1e-6
    for C in (Cb, Cr):
        smooth = soft_blur(C * wgt, r) / den
        C += (smooth - C) * wgt * 0.65
    # 2) remove a mild colour cast: small, clamped shift towards the face's own neutral centre
    for C, centre in ((Cb, 104.0), (Cr, 150.0)):
        mean = (C * wgt).sum() / n
        C += np.clip((centre - mean) * 0.25, -4, 4) * wgt
    # 3) lightness: +5% for dark skin, otherwise gentle exposure balance on the face
    mean_y = (Y * wgt).sum() / n
    if mean_y < 100:
        gain, note = 1.05, "dark skin: +5% lightness"
    else:
        gain, note = float(np.clip(150.0 / mean_y, 0.95, 1.08)), "exposure balance"
    Y *= 1 + (gain - 1) * wgt
    out = Image.merge("YCbCr", [Image.fromarray(np.clip(c, 0, 255).astype("uint8")) for c in (Y, Cb, Cr)])
    save(out.convert("RGB"), dst, 300)
    print(f"tone: skin pixels {int(skin.sum())}, mean Y {mean_y:.0f}, gain {gain:.3f} ({note})")


def restore(orig_path, edit_path, dst, head):
    """out = original + (blur(edited) - blur(original)) inside the face area.
    Keeps the ORIGINAL face structure and texture; takes only the broad tone from the AI edit."""
    orig = Image.open(orig_path).convert("RGB")
    edit = Image.open(edit_path).convert("RGB").resize(orig.size, Image.LANCZOS)
    box = get_box(orig, head)
    ell = head_ellipse(orig.size, box, 0.18)[..., None]
    r = max(3, box[2] / 10)
    o = np.asarray(orig, dtype="float32")
    e = np.asarray(edit, dtype="float32")
    ob = np.stack([soft_blur(o[..., i], r) for i in range(3)], -1)
    eb = np.stack([soft_blur(e[..., i], r) for i in range(3)], -1)
    face = np.clip(o + (eb - ob), 0, 255)
    out = face * ell + e * (1 - ell)
    save(Image.fromarray(out.astype("uint8")), dst, 300)
    print("restore: original face detail put back; similarity", compare(orig_path, edit_path, head, quiet=True))


def compare(orig_path, edit_path, head, quiet=False):
    orig = Image.open(orig_path).convert("L")
    edit = Image.open(edit_path).convert("L").resize(orig.size, Image.LANCZOS)
    box = get_box(orig, head)
    x, y, w, h = box
    crop = (max(0, x), max(0, y), min(orig.width, x + w), min(orig.height, y + h))
    a = np.asarray(orig.crop(crop).resize((96, 96)), dtype="float32").ravel()
    b = np.asarray(edit.crop(crop).resize((96, 96)), dtype="float32").ravel()
    a -= a.mean(); b -= b.mean()
    score = float((a @ b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))
    if quiet:
        return round(score, 3)
    verdict = "same framing, face structure kept" if score > 0.9 else "FACE OR FRAMING CHANGED - do not use this edit as is, run restore"
    print(f"compare: face similarity {score:.3f} ({verdict})")
    return score


def level(src, dst, angle):
    img = Image.open(src).convert("RGB")
    if angle is None:
        try:
            import cv2
        except ImportError:
            sys.exit("No OpenCV: pass --angle DEG (positive = rotate counter-clockwise).")
        g = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
        box = auto_head_box(img)
        if not box:
            sys.exit("No face found: pass --angle DEG.")
        x, y, w, h = box
        roi = g[max(0, y):y + h, max(0, x):x + w]
        eyes = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml").detectMultiScale(roi, 1.1, 6)
        eyes = sorted(eyes, key=lambda e: -e[2] * e[3])[:2]
        if len(eyes) < 2:
            sys.exit("Eyes not found: pass --angle DEG.")
        (x1, y1, w1, h1), (x2, y2, w2, h2) = sorted(eyes, key=lambda e: e[0])
        angle = -math.degrees(math.atan2((y2 + h2 / 2) - (y1 + h1 / 2), (x2 + w2 / 2) - (x1 + w1 / 2)))
    edge = tuple(int(v) for v in np.asarray(img.resize((1, 1), Image.BOX))[0, 0])
    save(img.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=edge), dst, 300)
    print(f"level: rotated {angle:.2f} deg (re-detect the head box afterwards)")


def passport(src, dst, bg, head):
    img = Image.open(src).convert("RGB")
    box = head or auto_head_box(img)
    if not box:
        sys.exit("No face box. Pass --head x,y,w,h (crown-to-chin box in source pixels).")
    x, y, w, h = box
    inner_w, inner_h = W - 2 * (WHITE + BLACK), H - 2 * (WHITE + BLACK)
    scale = HEAD_FRACTION * inner_h / h
    win_w, win_h = inner_w / scale, inner_h / scale
    left = x + w / 2 - win_w / 2
    top = y - TOP_MARGIN * win_h
    canvas = Image.new("RGB", (round(win_w), round(win_h)), bg)
    canvas.paste(img, (round(-left), round(-top)))
    photo = canvas.resize((inner_w, inner_h), Image.LANCZOS)
    framed = Image.new("RGB", (W - 2 * BLACK, H - 2 * BLACK), (255, 255, 255))
    framed.paste(photo, (WHITE, WHITE))
    out = Image.new("RGB", (W, H), (0, 0, 0))
    out.paste(framed, (BLACK, BLACK))
    save(out, dst, 300)


def maxi(src, dst):
    tile = Image.open(src).convert("RGB").resize((W, H), Image.LANCZOS)
    sheet = Image.new("RGB", (4 * W, 2 * H))
    for r in range(2):
        for c in range(4):
            sheet.paste(tile, (c * W, r * H))
    save(sheet, dst, 300)


def stage(src, dst, head):
    """Place the (toned) portrait on a 1280x720 canvas with a blurred extension of itself, so an AI
    can replace the background WITHOUT moving the person; restore() then works on the same framing."""
    img = Image.open(src).convert("RGB")
    box = head or auto_head_box(img)
    tw, th = 1280, 720
    s_fit = min(tw / img.width, th / img.height)
    fg = img.resize((round(img.width * s_fit), round(img.height * s_fit)), Image.LANCZOS)
    s_cov = max(tw / img.width, th / img.height)
    cov = img.resize((round(img.width * s_cov), round(img.height * s_cov)), Image.LANCZOS)
    l, t = (cov.width - tw) // 2, (cov.height - th) // 2
    canvas = cov.crop((l, t, l + tw, t + th)).filter(ImageFilter.GaussianBlur(40))
    ox, oy = (tw - fg.width) // 2, (th - fg.height) // 2
    canvas.paste(fg, (ox, oy))
    save(canvas, dst, 72)
    if box:
        x, y, w, h = box
        print("new head box:", f"{round(x * s_fit + ox)},{round(y * s_fit + oy)},{round(w * s_fit)},{round(h * s_fit)}")


def youtube(src, dst):
    img = Image.open(src).convert("RGB")
    tw, th = 1280, 720
    s = max(tw / img.width, th / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    save(img.crop((l, t, l + tw, t + th)), dst, 72)


def check(path):
    im = Image.open(path)
    print(f"{path}: {im.size[0]}x{im.size[1]} px, format={im.format}, dpi={im.info.get('dpi')}, "
          f"aspect={im.size[0]/im.size[1]:.4f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["level", "tone", "restore", "compare", "passport", "maxi", "stage", "youtube", "check"])
    ap.add_argument("src")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("extra", nargs="?")
    ap.add_argument("--angle", type=float)
    ap.add_argument("--bg", default="#FFFFFF")
    ap.add_argument("--head", help="crown-to-chin box x,y,w,h in source pixels")
    a = ap.parse_args()
    head = tuple(int(float(v)) for v in a.head.split(",")) if a.head else None
    if a.cmd == "check":
        check(a.src)
    elif a.cmd == "tone":
        tone(a.src, a.dst, head); check(a.dst)
    elif a.cmd == "level":
        level(a.src, a.dst, a.angle); check(a.dst)
    elif a.cmd == "stage":
        stage(a.src, a.dst, head); check(a.dst)
    elif a.cmd == "compare":
        compare(a.src, a.dst, head)
    elif a.cmd == "restore":
        if not a.extra:
            sys.exit("usage: restore ORIG EDITED OUT")
        restore(a.src, a.dst, a.extra, head); check(a.extra)
    else:
        if not a.dst:
            sys.exit("OUT path required")
        if a.cmd == "passport":
            passport(a.src, a.dst, parse_color(a.bg),
                     tuple(int(float(v)) for v in a.head.split(",")) if a.head else None)
        elif a.cmd == "maxi":
            maxi(a.src, a.dst)
        else:
            youtube(a.src, a.dst)
        check(a.dst)
