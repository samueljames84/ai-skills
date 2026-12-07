# editphoto

An AI skill that enhances the face in a portrait photo the way a studio photographer prepares prints: the person stays exactly the same, the skin tone becomes even and soft. It can also produce passport photos, a ready-to-print maxi sheet, plain-colour backgrounds and a cinematic YouTube frame.

## What it does

- Preserves the original face (no reshaping) and the hair style (cut, length, parting, volume, colour), normalises skin colour tone, gives soft studio-style lighting.
- Dark skin tone: lightens the skin by about 5% (lightness only, natural hue).
- Photo with several faces: applies HDR only and preserves all content.
- On Gemini it uses the latest Nano Banana image model for the generative edits.

## How the face is kept unchanged

Image models such as Nano Banana redraw pixels, so they can drift a face or hair style even when told not to. This skill therefore never lets the model enhance the face:

1. **`tone`** enhances the skin locally (colour smoothing, mild cast removal, exposure balance, +5% lightness for dark skin) without touching face structure, texture or hair (only skin-coloured pixels are adjusted).
2. The model is used only for backgrounds, the cinematic scene and HDR for group photos.
3. **`restore`** then puts the original face and hair detail back into the model's output, and **`compare`** reports a face similarity score (0.90 or higher means the face and framing were kept).

## Arguments

| Argument | Description |
|---|---|
| *(none)* | Enhance the face, keep original size, JPG 80% |
| `passport` / `passportphoto` | 3:4 passport photo, 900x1200 px at 300 dpi, face straightened and about 80% of the frame height, 10 px white border plus 1 px black outer border, JPG 80% |
| `bg <colour>` / `background <colour>` | Plain background; colour name or hex (`#cfe8ff`, `cfe8ff`, `#fff`). Passport defaults to white |
| `maxi` | 8 passport photos in a 4x2 grid, no gaps, 3600x2400 px at 300 dpi, JPG 80% (for maxi photo paper) |
| `youtube` | High dynamic, high contrast cinematic look, faces preserved, new realistic AI background, 1280x720, JPG 80% |
| `help` | Lists all arguments with descriptions |

Arguments combine, for example `/editphoto passport bg #cfe8ff` or `/editphoto passport maxi`.

## Examples

```text
/editphoto
/editphoto passport
/editphoto passport bg #e6f0ff
/editphoto maxi
/editphoto youtube
/editphoto help
```

## Notes

- "80% of the photo area" is applied as: head (crown to chin) fills about 80% of the photo height.
- Passport, maxi and bg need exactly one face. With several faces the skill does HDR only and tells you.
- `youtube` replaces the background, so a `bg` colour is not applied with it.
- Face preservation, exact pixel sizes, 300 dpi and JPG 80% come from `scripts/finish.py`, which needs Python with Pillow and NumPy (OpenCV is optional for automatic face and eye detection). Without code execution only the model prompt is used, so face preservation and sizes are not guaranteed; run `finish.py restore` afterwards on a computer.

## Install

1. Download `editphoto.zip` and unzip it, so you have a folder named `editphoto`.
2. **Claude:** Settings, Capabilities, Skills, upload the zip (or the folder as a zip with `editphoto/` at its root).
3. **Gemini:** paste the contents of `SKILL.md` into a Gem's instructions (Gems, New Gem). Enable code execution if you want exact sizes, and run `scripts/finish.py` separately when it is not available.

## Files

```text
editphoto/
├── SKILL.md            skill instructions
├── README.md           this file
└── scripts/
    └── finish.py       level, tone, restore, compare, passport, maxi, stage, youtube, check
```

## Script usage (manual)

```bash
pip install pillow numpy      # opencv-python optional (auto face/eye detection)
# --head is the crown-to-chin box x,y,w,h in pixels
python scripts/finish.py level orig.jpg level.jpg                       # straighten (or --angle DEG)
python scripts/finish.py tone level.jpg toned.jpg --head x,y,w,h        # identity-safe enhancement
python scripts/finish.py compare toned.jpg model_out.jpg --head x,y,w,h # face similarity check
python scripts/finish.py restore toned.jpg model_out.jpg fixed.jpg --head x,y,w,h
python scripts/finish.py passport fixed.jpg passport.jpg --bg "#FFFFFF" --head x,y,w,h
python scripts/finish.py maxi passport.jpg maxi.jpg
python scripts/finish.py stage toned.jpg stage.jpg --head x,y,w,h       # 16:9 canvas for youtube
python scripts/finish.py youtube scene.jpg youtube.jpg
python scripts/finish.py check maxi.jpg
```
