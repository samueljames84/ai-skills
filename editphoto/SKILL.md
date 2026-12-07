---
name: "editphoto"
description: Enhance the face in a portrait photo the way a studio photographer retouches prints (identity preserved, even soft skin tone), and optionally produce passport photos, a 4x2 maxi print sheet, plain-colour backgrounds or a cinematic YouTube frame. Use this skill whenever the user types /editphoto (with or without arguments) or attaches a portrait and asks to enhance, retouch, touch up, brighten or colour-correct the face, make a passport photo, change the photo background colour, or make a print sheet. Arguments - passport (or passportphoto), bg (or background) followed by a colour or hex, maxi, youtube, help.
---

# editphoto

Studio-style portrait retouching for print. The person must still look exactly like themselves, face and hair style included: this is colour and tone correction, never reshaping or restyling.

## Core principle: the image model never redraws the face or hair

Generative image models (Nano Banana included) regenerate pixels, so they drift the face and hair even when told not to. Prompts alone do not fix this. Therefore:

- **Face enhancement is done locally** with `scripts/finish.py tone`, which only smooths skin colour and applies a small lightness gain. Face structure, texture and shape are never touched, and hair is left alone: only skin-coloured pixels are adjusted, so hair style, colour, parting, length and volume stay exactly as in the original.
- The image model is used **only for things that need generation** (a new background, the cinematic scene, HDR for group photos), and afterwards the original face detail is **put back** with `finish.py restore`.
- Always keep the untouched original file; every restore and comparison uses it.

## Platform

- **Code execution available** (Claude with a computer, Gemini with code execution): run the full pipeline below.
- **Gemini:** generative edits use the **latest Nano Banana image model** available in the user's Gemini (the newest Nano Banana entry in the model or Create image menu; never an older one).
- **No code execution:** use the "No code execution" fallback at the end. Say plainly that face preservation cannot be guaranteed there.
- **No image tool at all:** do only the local steps and say which generative step was skipped. Never invent a result.

## Arguments

Parse everything after `/editphoto`, case-insensitive, in any order. Arguments combine (for example `passport bg #cfe8ff`, `passport maxi`).

| Argument | Meaning |
|---|---|
| *(none)* | Face enhancement only, original size kept, output JPG 80% |
| `passport` / `passportphoto` | Passport photo, see below |
| `bg` / `background` + colour | Plain background in that colour. Colour is a name or hex (`#RRGGBB`, `RRGGBB`, `#RGB`). If the colour is missing or unreadable, ask once |
| `maxi` | Passport photo repeated 8 times in a 4x2 grid. Implies `passport` |
| `youtube` | Cinematic 1280x720 frame, see below |
| `help` | Print the help text below, do nothing else, ask for no photo |

## Help text (for `help`)

Output exactly this list in the reply, then stop:

- `/editphoto` : enhance the face (soft, even skin tone, identity preserved), JPG 80%
- `/editphoto passport` or `passportphoto` : 3:4, 300 dpi, face straightened and about 80% of the frame, 10px white border plus 1px black outer line, JPG 80%
- `/editphoto bg <colour>` or `background <colour>` : plain background; colour name or hex such as `#cfe8ff`
- `/editphoto maxi` : 8 passport photos in a 4x2 grid with no gaps for maxi photo paper, 300 dpi, JPG 80%
- `/editphoto youtube` : high dynamic, high contrast cinematic look, faces preserved, new realistic AI background, 1280x720
- `/editphoto help` : this list

## Step 1: Inspect the photo

1. Confirm a photo is attached. If not, ask for it (except for `help`). Keep the original untouched as `orig.jpg`.
2. Count the faces. Look at the photo and estimate the **crown-to-chin box** `x,y,w,h` in pixels (OpenCV auto-detects it when installed; pass `--head` whenever detection is doubtful). Pass the same `--head` to every command below, and re-measure it after any step that changes the framing.
3. Branch:
   - **Exactly one face:** continue to Step 2.
   - **Several faces:** do the **HDR-only edit** (Step 3) and nothing else. No face, skin tone or content changes. `passport`, `maxi` and `bg` need a single face, so skip them and say so in one line. `youtube` still runs (faces are preserved by restore).
   - **No face found:** tell the user and stop; ask for another photo.

## Step 2: Single-face pipeline

Run in this order; skip steps the arguments do not need.

```bash
# a) passport only: straighten the head (auto from the eyes with OpenCV, or give --angle DEG)
python scripts/finish.py level orig.jpg level.jpg
# re-measure the head box on level.jpg

# b) ALWAYS: local, identity-safe enhancement
python scripts/finish.py tone level.jpg toned.jpg --head x,y,w,h
```

`tone` evens blotches and redness (colour only), removes a mild colour cast with a small clamped shift, and balances exposure on the face. For a **dark skin tone** (detected automatically) it lightens by exactly **5% lightness**, keeping the hue. Fair and medium skin tones get no lightening. Mention in the reply when the 5% was applied.

```bash
# c) only if bg was requested: background-only edit by the image model, then restore the face
#    prompt: see "Background prompt" below, input = toned.jpg
python scripts/finish.py compare toned.jpg model_bg.jpg --head x,y,w,h
python scripts/finish.py restore toned.jpg model_bg.jpg bg.jpg --head x,y,w,h
```

- `compare` must show similarity of at least 0.90 (same framing). If lower, the model moved or resized the person: re-run the model once with the stricter prompt below. If it still fails, deliver the `toned.jpg` result, say the background step failed, and offer to retry.
- `restore` keeps the original face and hair structure and texture and takes only the broad tone from the model's output, so the face and hair style are back to the real ones.

Result with no extra arguments: `toned.jpg` (JPG 80%), delivered as `<original>-enhanced.jpg`.

### Background prompt (for `bg`, input `toned.jpg`)

```text
Edit this photo: replace ONLY the background with a perfectly plain, flat, uniform colour <HEX>.
Do not touch the person: do not redraw, retouch, resize, move, crop or re-light the person, face, hair or
clothing. Keep the hair style exactly as is: same cut, length, parting, fringe, curls, volume and hair colour,
including stray strands and the hairline. Keep the exact same framing, position and size, and the same image dimensions. Clean hair edges,
no halo, no gradient, no shadow. Return the same photo with only the background changed.
```

For `passport` without `bg`, use plain white `#FFFFFF` for the passport background.

## Step 3: HDR-only edit (several faces)

```text
Apply a natural HDR tone-map to this photo: recover highlight and shadow detail, add local contrast and
clarity, keep colours natural. Do not change any face, skin tone, person, object, text or the
composition. Preserve every element of the photo exactly.
```

Output JPG 80%, original size. No other edits.

## Step 4: Finishing by argument

### `passport` / `passportphoto`

```bash
python scripts/finish.py passport bg.jpg passport.jpg --bg "#FFFFFF" --head x,y,w,h
```

(Use `toned.jpg` instead of `bg.jpg` when no background step ran. Re-measure the head box on that file.) Result: **900x1200 px (3x4 in) at 300 dpi, 3:4**, **10 px white border**, then a **1 px black outermost line**, JPG 80%. The head (crown to chin) covers about **80% of the photo height**, centred, crown slightly below the top edge. "80% of the photo area" is interpreted as head height, since a face cannot cover 80% of a portrait by area.

### `maxi`

Builds the passport photo first, then:

```bash
python scripts/finish.py maxi passport.jpg maxi.jpg
```

Result: **3600x2400 px, 300 dpi**, 4 columns x 2 rows, 8 copies, no gaps (neighbouring black lines touch and act as cutting guides), JPG 80%. Deliver both `passport.jpg` and `maxi.jpg`.

### `youtube`

```bash
python scripts/finish.py tone orig.jpg toned.jpg --head x,y,w,h
python scripts/finish.py stage toned.jpg stage.jpg --head x,y,w,h      # prints the new head box
# image model: cinematic scene prompt below, input = stage.jpg
python scripts/finish.py compare stage.jpg model_scene.jpg --head <new box>
python scripts/finish.py restore stage.jpg model_scene.jpg scene.jpg --head <new box>
python scripts/finish.py youtube scene.jpg youtube.jpg
```

`stage` puts the portrait on a 16:9 canvas first so the model changes the surroundings without moving the person, which is what makes `restore` possible. Cinematic scene prompt:

```text
Turn this into a high-dynamic-range, high-contrast cinematic frame. Replace the background and surroundings
with a realistic, photographic AI scene similar in setting and mood to the original place. Cinematic colour
grade, deep contrast, rich highlights, subtle depth of field, lighting that matches the subject.
Do NOT redraw, resize, move or reshape the person, the face or the hair: keep the person exactly where and how
large they are in this image, with identical facial features, expression and hair style (same cut, length, parting and colour). Same 16:9 framing.
```

Result: **1280x720**, JPG 80%. If `bg` is also given, tell the user that `youtube` replaces the background with a scene, so the plain colour was not applied.

### No code execution

1. Use the stricter prompt below with the **latest Nano Banana**, uploading the original as the reference image and asking for **one change only** (tone, or background), never several at once.
2. Tell the user plainly that the model may still drift the face, and that this skill cannot guarantee identity without the scripts. To fix it afterwards on a computer: `python finish.py restore orig.jpg model_output.jpg fixed.jpg --head x,y,w,h` (and `compare` to check). Exact pixel sizes, 300 dpi and JPG 80% also need `finish.py`.

```text
This is an edit of the attached photo, NOT a new image. Keep the person's face pixel-for-pixel identical:
same identity, bone structure, eyes, nose, lips, teeth, eyebrows, wrinkles, moles, expression, age and head angle.
Keep the hair style exactly: same cut, length, parting, fringe, curls, volume, hairline and hair colour. Do not reshape, slim, smooth, beautify, de-age or re-light features, and do not restyle, tidy or recolour the hair. Change only:
<ONE change: even out skin colour tone softly / replace the background with plain #HEX>.
Everything else stays exactly as in the original, same framing and dimensions.
```

## Step 5: Verify and deliver

1. Run `python scripts/finish.py check <file>` on each output and confirm: size, dpi, 3:4 for passport, 3600x2400 for maxi, 1280x720 for youtube.
2. Look at the output beside the original: it must be recognisably the same person, same features, expression and hair style, with correct borders and no gaps in the maxi grid.
3. Deliver real files and present them where the platform allows. Names: `<original>-enhanced.jpg`, `<original>-passport.jpg`, `<original>-maxi.jpg`, `<original>-youtube.jpg`.
4. Reply in one or two lines: what was produced, and anything skipped or interpreted (the 80% rule, several faces found, 5% skin lightening applied or not, a failed background step).

## Rules

- Identity first: never alter facial structure, features, expression, age or hair style (cut, length, parting, volume, colour). Enhancement is colour, tone and light evenness only, and it is done locally.
- The image model is never given the face or hair to redraw without `restore` afterwards.
- The 5% lightening is applied only for dark skin tones, only as a lightness change.
- Several faces means HDR only (plus `youtube` if asked).
- Output is always JPG at quality 80. Passport and maxi are always 300 dpi.
- Do not keep or share the photo beyond delivering the result.
