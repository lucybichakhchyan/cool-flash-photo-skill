# Cool flash and Natural: a photo editing skill for Claude

I wanted my Instagram photos to look like one series, so I built this skill with Claude. It edits a whole folder of photos in the same look, straightens them and flags the blurry ones. It has two looks.

**Cool flash** is for people and parties. The look is cool and modern, like on camera flash at a party: deep blacks, teal blue shadows, natural skin and nothing overexposed. Faces keep their own color, so people never look red or blue.

**Natural** is for scenes, when you want the photo at its best with no filter. It keeps every highlight, opens the shadows so the city shows, makes colors pop without looking fake, and sharpens only the real edges.

Everything runs on your Mac. Your photos never leave your computer.

## Examples

Each example shows the camera's own processing next to the Cool flash result.

![Eight photos of two cats, the camera's own processing on top and Cool flash below](examples/cats.jpg)

The cat photos keep the look in motion blur and flash glare too. Their crops were set by hand, and the color and finish come from the skill.

The next three come straight from the skill, with nothing changed by hand.

![A cat on a chair by louvered doors, straightened so the doors stand upright](examples/cat-by-the-doors.jpg)

![A dinner table set for Thanksgiving, straightened from the walls and picture frames](examples/dinner-table.jpg)

![A Thanksgiving table full of food, shot from above and left as shot](examples/thanksgiving-food.jpg)

The Natural look on a Minneapolis sunrise, straight from the skill. On top, the camera's own processing burns out the brightest sky and leaves the city nearly black. Below, the sky keeps its color, the buildings and streets show, and the tower stands straight.

![Three photos of a Minneapolis sunrise with the Foshay Tower, the camera's own processing on top and the Natural look below](examples/minneapolis-sunrise.jpg)


## What it does

* Opens RAW files (Sony, Canon, Nikon, Fujifilm and any camera macOS supports) and iPhone JPG or HEIC.
* Corrects white balance and brightness, so every photo in the set matches.
* Keeps highlights from blowing out.
* Applies the Cool flash color.
* Straightens photos from their walls, doors and cabinets, the way Lightroom's Upright does.
* Crops around the people and keeps each photo vertical or horizontal as it was shot.
* Sharpens, adds fine grain, and saves full size JPGs at quality 95.
* Makes a contact sheet of the whole set and flags photos that look blurry or empty.
* Includes a `.cube` preset with the same color for Lightroom, VSCO, CapCut or DaVinci Resolve.

## Install

You need a Mac with the Xcode command line tools and Python 3.

```bash
xcode-select --install
pip3 install numpy pillow opencv-python-headless
git clone https://github.com/lucybichakhchyan/cool-flash-photo-skill ~/.claude/skills/photo-style
```

Then ask Claude Code to edit a folder of photos, for example: "Edit the photos in ~/Desktop/Party in my photo style."

You can also run it yourself:

```bash
python3 ~/.claude/skills/photo-style/scripts/run.py ~/Desktop/Party
```

```bash
python3 ~/.claude/skills/photo-style/scripts/run.py ~/Desktop/Sunrise --look natural
```

The edited photos go to a `Cool flash` or `Natural` folder next to your photos. Your originals are never changed.

## Fixing one photo

Each run writes a `settings.json` next to the photos. To change one photo, add a setting to its entry and run again with `--only`:

```json
"DSC01806": { "turn": 2.5 }
"DSC01823": { "no_straighten": true }
"DSC01791": { "crop": [0.5, 0.45, 0.8] }
```

```bash
python3 ~/.claude/skills/photo-style/scripts/run.py ~/Desktop/Party --only DSC01806
```

## What it can't do

It can't bring back detail the camera never recorded, fix motion blur or retouch skin. Photos without straight upright lines in them, like a table shot from above, stay as shot, because a wrong turn looks worse than none.

## How it works

* `scripts/render.swift` opens photos with Apple's Core Image RAW engine.
* `scripts/analyze.swift` finds faces, the main subject and a quality score with Apple Vision.
* `scripts/look.py` holds the Cool flash look: correction, color and finish.
* `scripts/natural.py` holds the Natural look: tone, shadows, color, finish and the tower check.
* `scripts/upright.py` finds where the upright lines meet with OpenCV and builds the straightening.
* `scripts/run.py` runs all of it on a folder.
* `scripts/check.py` confirms every photo came out whole, so an automation can fail when one didn't.
* `scripts/make_cube.py` writes the `.cube` preset.

## License

MIT
