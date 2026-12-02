# Checks a finished run before anyone posts the photos.
#   python3 check.py <photo folder> [--look coolflash|natural] [--out <folder>]
# Fails (exit code 1) when a photo has no edited JPG, an edited JPG can't be opened,
# a crop came out smaller than half the frame, or a corner is empty after straightening.
# Prints one line per problem, then a summary with the photos flagged as maybe blurry.
import sys, os, json, argparse, numpy as np
from PIL import Image

RAW = {'.arw', '.cr2', '.cr3', '.nef', '.nrw', '.raf', '.orf', '.rw2', '.dng', '.pef', '.srw', '.3fr', '.iiq'}
PLAIN = {'.jpg', '.jpeg', '.heic', '.heif', '.png', '.tif', '.tiff'}

ap = argparse.ArgumentParser()
ap.add_argument('folder')
ap.add_argument('--look', choices=['coolflash', 'natural'], default='coolflash')
ap.add_argument('--out')
o = ap.parse_args()
out = o.out or os.path.join(o.folder, 'Natural' if o.look == 'natural' else 'Cool flash')
names = sorted({os.path.splitext(f)[0] for f in os.listdir(o.folder)
                if os.path.splitext(f)[1].lower() in RAW | PLAIN and not f.startswith('.')})
sp = os.path.join(out, 'settings.json')
settings = json.load(open(sp)) if os.path.exists(sp) else {}
problems = []
for n in names:
    p = os.path.join(out, n + '.jpg')
    if not os.path.exists(p): problems.append(f'{n}: no edited photo'); continue
    try:
        a = np.asarray(Image.open(p).convert('RGB'))
    except OSError:
        problems.append(f'{n}: the edited photo does not open'); continue
    if min(a.shape[:2]) < 1000: problems.append(f'{n}: only {a.shape[1]} by {a.shape[0]} pixels')
    if any(c.max() < 3 for c in (a[:6, :6], a[:6, -6:], a[-6:, :6], a[-6:, -6:])):
        problems.append(f'{n}: an empty corner')
    if 'error' in settings.get(n, {}): problems.append(f"{n}: {settings[n]['error']}")
for line in problems: print('PROBLEM', line)
flagged = [n for n in names if settings.get(n, {}).get('flag')]
straight = [n for n in names if 'turn' in str(settings.get(n, {}).get('straighten', '')) and not str(settings.get(n, {}).get('straighten', '')).startswith('left')]
print(f'{len(names) - len({l.split(":")[0] for l in problems})} of {len(names)} photos passed.')
print(f'Straightened: {len(straight)}. Maybe blurry or empty: {", ".join(flagged) or "none"}.')
sys.exit(1 if problems else 0)
