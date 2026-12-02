---
name: photo-style
description: Edits a folder of photos in one consistent look and saves full size JPGs. Two looks are built in. Cool flash is a cool and modern flash film style with deep blacks, natural skin, strong sharpening and crops around the people. Natural is the photo at its best with no filter, for scenes like a city sunrise; every highlight is kept, shadows are opened and colors pop without looking fake. Both straighten each photo from its walls, doors and towers and flag blurry shots. Use this whenever someone wants to edit, color grade, batch edit, straighten, crop or "make consistent" a set of photos (RAW .ARW, .CR3, .NEF, .DNG files or iPhone JPG and HEIC), wants photos ready for an Instagram carousel or reel, asks for their photo style or preset, or wants a .cube LUT of the look, even if they don't say "skill" or "Cool flash".
---

# Photo style: Cool flash and Natural

This skill edits a whole set of photos so they look like one series, in one of two looks:

* **Cool flash** (the default): for people and parties. Described in the first part of this page.
* **Natural** (`--look natural`): for scenes, skylines and travel, when the person wants the photo at its best with no filter. Described in its own section further down.

The Cool flash look is cool and modern, like on camera flash at a party: deep blacks, teal blue shadows, skin that keeps its natural color, and nothing overexposed. Every photo also gets straightened, cropped around its people and sharpened, and the skill points out the photos that are probably not worth posting.

Everything runs locally on macOS. Photos never leave the computer.

## Before you start

* macOS with the Xcode command line tools (`xcode-select --install`), because the RAW reader and the face finder use Apple's own frameworks through two small Swift tools. `run.py` builds them on first use.
* Python 3 with `numpy`, `pillow` and `opencv-python-headless`. If one is missing, install it with `pip3 install numpy pillow opencv-python-headless`.

## How to run it

```bash
python3 <skill>/scripts/run.py "<folder of photos>"
```

The edited photos go to a new `Cool flash` folder inside the photo folder, unless `--out` names another one. The originals are never changed. A set of 55 RAW photos takes about 2 minutes.

When a folder has a RAW file and a JPG of the same shot, the RAW file is used, because it has more room in the bright and dark areas.

## What it does to every photo

1. **Opens the photo** with macOS's own RAW engine and turns it upright from the camera's rotation tag. RAW files open 2.5 stops darker, so flash lit faces and lamps keep their detail.
2. **Corrects it:** full white balance (removes the yellow of room lamps), the same brightness across the whole set, and a soft roll off, so the brightest 1% stays below white.
3. **Applies the Cool flash color:** an S curve, deeper blacks, a little more color, and teal blue only in the shadows. Skin tones are protected, so faces never turn blue or red.
4. **Finds faces, the main subject and blur** with Apple Vision.
5. **Straightens it** like Lightroom's Upright. It finds the upright lines of doors, cabinets, walls and bottles and where they meet. It turns the photo so the line from the center to that point is vertical, then reduces the lean up to a limit, so the photo isn't stretched. Shots from above (a table seen from overhead) and close ups without walls are left as shot, because their lines are table edges, hair or plates, and a wrong turn looks worse than none.
6. **Crops around the people** and keeps the photo's own shape: vertical stays vertical, horizontal stays horizontal. All faces stay in, sitting in the upper part of the frame. Without faces, it frames the main subject. It never crops tighter than 72% of the frame, and never leaves empty corners after straightening.
7. **Finishes it** with a light vignette, strong sharpening on brightness only (no colored outlines), fine grain, and saves a full size JPG at quality 95.

## What to show the person afterwards

`run.py` writes three things to the output folder:

* `_contact sheet.jpg`: every photo, with "straightened" and "BLURRY?" labels. Send this file so the person sees the whole set at a glance.
* `settings.json`: what was done to each photo (straightening, crop, quality score).
* The printed summary: how many photos were straightened and which ones look blurry or empty.

To confirm a run came out whole, `python3 <skill>/scripts/check.py "<folder>"` checks that every photo has an edited JPG that opens, a crop bigger than half the frame and no empty corners. It exits with code 1 and lists each problem when one fails.

Tell them which photos were flagged as blurry and let them decide. Don't delete or move photos.

Before saying the straightening is right, look at the photos yourself. Draw a few vertical lines over thumbnails of the straightened ones and check that walls and doors run along them. Only the person's eye is the final check, so ask them to look too.

## Fixing single photos

When the person says a photo is off, edit that photo's entry in `<output>/settings.json` and run again with `--only`:

```json
"DSC01806": { "turn": 2.5 }
"DSC01823": { "no_straighten": true }
"DSC01791": { "crop": [0.5, 0.45, 0.8] }
```

* `turn`: degrees, positive turns counterclockwise. It replaces the automatic straightening.
* `no_straighten`: leaves the photo as shot.
* `crop`: center across, center down and size, each from 0 to 1 of the frame (before straightening). It replaces the automatic crop.

```bash
python3 <skill>/scripts/run.py "<folder>" --only DSC01806 DSC01823
```

Hand settings stay in `settings.json`, so later runs keep them.

## The Natural look

Run it with `--look natural`. The photos go to a `Natural` folder.

```bash
python3 <skill>/scripts/run.py "<folder of photos>" --look natural
```

Use it when the person asks for the best version of a photo, the sharpest or cleanest result, no filter, or a natural edit, and when the photos are scenes rather than people at a party. It was made on a Minneapolis sunrise shot from a high window at ISO 1600 to 4000.

What it does, in `scripts/natural.py`:

1. **Opens RAW files 2 stops dark** with Apple's engine, with strong noise reduction for color and brightness, so noise is cleaned before any shadow is lifted. If any pixel still clips, it tries 3 and then 4 stops dark, so a bright sky never burns out.
2. **Brings the brightness back** with a roll off that never clips. Only the very brightest light (the sun, lit clouds) turns paler, as it does to the eye. Without that, a burnt cloud comes back as neon yellow.
3. **Opens the shadows** with an edge aware lift, like Lightroom's Shadows slider, so dark buildings and streets show. Lifted areas get neutral color, because the sensor's dark areas carry a red or blue cast. The lift stops about halfway: at high ISO, lifting more brings up noise, and smoothing that noise afterwards looks like watercolor.
4. **Color:** light vibrance, and reds and oranges eased back about 20%, so a big sunset sky reads as natural rather than intense. The person chose this over true color, which looked too red at full strength.
5. **Straightens it:** the usual upright lines first, then a fine turn from the tallest tower against the sky. A tapered tower leans inward on both sides by the same amount, so the average of its two sides is the camera's tilt. Straightening is measured on a separate copy with lighter noise reduction and no shadow lift, where building edges read most reliably; the turns changed by up to 2.5 degrees when measured on the final photo.
6. **Keeps the full frame.** Crops are only by hand: trim a building cut off at the edge with a `crop` setting.
7. **Finishes it** with a little clarity and sharpening on real edges only, much less in dark areas, then saves at quality 97.

Check the result for these, which went wrong while this look was made: a sky that is too red, black shadows with no detail, a glow along tall buildings, outlines around lit windows, a turn in the wrong direction, and crunchy or blotchy texture at 100% from lifting and sharpening noise. Always compare a few crops at 100% with the previous version before calling a change better.

## The .cube preset

`assets/Cool flash.cube` holds the look's color so it can be used in Lightroom, VSCO, CapCut, DaVinci Resolve or a phone editor, for example on iPhone photos or reels. `scripts/make_cube.py` rebuilds it after the color in `look.py` changes. A preset file can only hold color, so per photo brightness, sharpening, grain, straightening and crops still need `run.py`.

## Examples

`examples/` shows before and after photos: the camera's own processing next to this skill's result. `cats.jpg` holds the person's Cool flash favorites, and `minneapolis-sunrise.jpg` shows the Natural look. Look at them to know the target before changing the look, and to compare a new version against.

## What it can't do

* Bring back detail the camera never recorded, like a face lit pure white by the flash.
* Fix motion blur or missed focus.
* Retouch skin, remove objects or edit one area by hand.
* Straighten photos with no straight upright lines in them. Those stay as shot.

## Changing the look

The look lives in `scripts/look.py`: `correct` for white balance and brightness, `color` for the color, `finish` for vignette, sharpening and grain. Change it there, test on 4 to 6 photos with people in them, and compare against the previous version side by side before running a whole set. Skin is the first thing to check: the look went through a version that made faces red and one that made them blue.

## Noisy photos

If photos shot in very low light come out grainy, RawTherapee (`brew install --cask rawtherapee`) has better noise reduction than macOS. It runs without a window: `rawtherapee-cli -o /full/path/out.tif -t -b16 -Y -c photo.ARW`. The output path has to be a full path.
