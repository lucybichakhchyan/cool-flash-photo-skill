# Edits a folder of photos in one look, from start to finish.
#
#   python3 run.py <folder or photos> [--look coolflash|natural] [--out <folder>] [--only DSC01806 DSC01814] [--workers 4]
#
# Two looks:
#   coolflash (default): cool modern flash, deep blacks, grain, crops around the people.
#   natural: the photo at its best with no filter; full frame, every highlight kept, edge only sharpening.
#
# For each photo in the Cool flash look, it:
#   1. opens the RAW file (or JPG or HEIC) with macOS's own engine and turns it upright;
#   2. corrects white balance and brightness, and keeps highlights from blowing out;
#   3. applies the Cool flash color;
#   4. finds faces, the main subject and blur with Apple Vision;
#   5. straightens it from upright lines (doors, cabinets, walls);
#   6. crops around the people, keeping the photo's own shape;
#   7. adds vignette, sharpening and grain, and saves a full size JPG at quality 95.
# The Natural look renders RAW files 2 stops dark (darker still when the sky would clip),
# brings brightness back without clipping, straightens, fine tunes the turn from a tower
# when there is one, keeps the full frame, and saves at quality 97.
#
# Writes settings.json, _contact sheet.jpg and a short report to the output folder.
# To fix one photo, edit its entry in settings.json and run again with --only:
#   "turn": 2.5            turns it by hand (degrees, positive is counterclockwise), in place of automatic
#   "no_straighten": true  leaves it as shot
#   "crop": [cx, cy, s]    center and size of the crop (0 to 1), in place of the automatic crop
import sys, os, json, argparse, subprocess, tempfile, zlib, numpy as np, cv2
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from look import load, correct, color, finish
import natural
from upright import measure, warp, best_rect, apply_pts, rotation

RAW = {'.arw', '.cr2', '.cr3', '.nef', '.nrw', '.raf', '.orf', '.rw2', '.dng', '.pef', '.srw', '.3fr', '.iiq'}
PLAIN = {'.jpg', '.jpeg', '.heic', '.heif', '.png', '.tif', '.tiff'}
MANUAL = ('turn', 'no_straighten', 'crop')

def build_tools():
    # Builds the two small macOS tools the first time, or after the Swift source changes.
    for name in ('render', 'analyze'):
        exe, src = os.path.join(HERE, name), os.path.join(HERE, name + '.swift')
        if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
            subprocess.run(['swiftc', '-O', src, '-o', exe], check=True, capture_output=True)

def autocrop(faces, salient):
    # Frames the people: all faces stay in, with faces in the upper part of the frame.
    # Without faces, it frames the main subject that Vision found. Never tighter than 72%.
    if faces:
        f = np.array(faces)
        x0, y0 = f[:, 0].min(), f[:, 1].min()
        x1, y1 = (f[:, 0] + f[:, 2]).max(), (f[:, 1] + f[:, 3]).max()
        s = float(np.clip(max((x1 - x0) * 2.4, (y1 - y0) * 3.2), 0.72, 0.95))
        return [(x0 + x1) / 2, (y0 + y1) / 2 + 0.12 * s, s]
    if salient:
        b = max(salient, key=lambda b: b[2] * b[3])
        s = float(np.clip(max(b[2], b[3]) * 1.15, 0.75, 0.95))
        return [b[0] + b[2] / 2, b[1] + b[3] / 2, s]
    return [0.5, 0.5, 0.95]

def render(src, binf, look):
    # Returns the 16 bit render and, for the Natural look, the gain that brings its brightness back.
    raw = os.path.splitext(src)[1].lower() in RAW
    tool = os.path.join(HERE, 'render')
    if look != 'natural':
        r = subprocess.run([tool, src, binf, '-2.5' if raw else '0'], capture_output=True, text=True)
        return (None, r.stdout.strip() or r.stderr.strip()) if r.returncode else ((load(binf), None), 1.0)
    for ev in ((-2.0, -3.0, -4.0) if raw else (0.0,)):
        r = subprocess.run([tool, src, binf, str(ev), '0', '0.8', '1.0'], capture_output=True, text=True)
        if r.returncode: return None, r.stdout.strip() or r.stderr.strip()
        x = load(binf)
        if (x.max(-1) >= 0.99).mean() < 0.0005: break         # stop at the first exposure where nothing clips
    gain = 6.0 * 2 ** (-(ev + 2)) if raw else 1.0
    # A second copy with lighter noise reduction, used only to measure straightening:
    # the line finder reads building edges best at this setting.
    xg = x
    if raw:
        subprocess.run([tool, src, binf, str(ev), '0', '0.5', '1.0'], capture_output=True, text=True)
        xg = load(binf)
    return (x, xg), gain

def one(job):
    src, dst, manual, tmp, look = job
    name = os.path.splitext(os.path.basename(src))[0]
    binf = os.path.join(tmp, name + '.bin'); prev = os.path.join(tmp, name + '.jpg')
    xs, gain = render(src, binf, look)
    if xs is None: return {'name': name, 'error': gain}
    x, xg = xs
    os.remove(binf)
    if look == 'natural':
        geo = (np.clip(natural.base(xg, gain, contrast=0.08), 0, 1) * 255 + 0.5).astype(np.uint8)   # measured for straightening, never saved
        x = np.clip(natural.color(x, gain), 0, 1)
    else:
        x = np.clip(color(correct(x)), 0, 1)
    a0 = (x * 255 + 0.5).astype(np.uint8)
    if look != 'natural': geo = a0
    h, w = a0.shape[:2]
    p = Image.fromarray(a0); p.thumbnail((1600, 1600)); p.save(prev, quality=90)
    v = json.loads(subprocess.run([os.path.join(HERE, 'analyze'), prev], capture_output=True, text=True).stdout.strip().splitlines()[0])
    os.remove(prev)
    rec = {'name': name, 'look': look, 'score': round(v.get('score', 0), 2), 'faces': len(v.get('faces', []))}
    rec['flag'] = 'maybe blurry or empty' if v.get('score', 0) < -0.5 else ''
    # Straighten.
    H = None
    if manual.get('no_straighten'):
        rec['straighten'] = 'left as shot (by hand)'
    elif 'turn' in manual:
        H = rotation(manual['turn'], w, h); rec['straighten'] = f"turned {manual['turn']} by hand"
    else:
        m = measure(cv2.cvtColor(geo, cv2.COLOR_RGB2GRAY))
        H = m.get('H')
        rec['straighten'] = (f"{m['mode']}, turn {m['turn']}" if H else f"left as shot: {m.get('why')}")
        if look == 'natural':
            # Measured on the sharpened photo, where the tower's edges are clean; empty corners count as sky.
            a1, m1 = warp(geo, H) if H else (geo, None)
            g1 = cv2.cvtColor(natural.finish(np.ascontiguousarray(a1)), cv2.COLOR_RGB2GRAY)
            if m1 is not None: g1[m1 == 0] = 255
            t = natural.tower_turn(g1)
            if t:
                R = np.array(rotation(t, w, h))
                rec['straighten'] = (rec['straighten'] + f', tower fine turn {t}') if H else f'turn from the tower, {t}'
                H = (R @ np.array(H)).tolist() if H else R.tolist()
    # Crop. Cool flash frames the people; Natural keeps the whole frame.
    auto = autocrop(v.get('faces', []), v.get('salient', [])) if look != 'natural' else [0.5, 0.5, 1.0]
    rec['auto_crop'] = [round(c, 3) for c in auto]
    cx, cy, s = manual.get('crop') or auto
    a = a0
    if H:
        a, mask = warp(a0, H)
        cx, cy = apply_pts(H, [[cx, cy]])[0]
        cx, cy, s = best_rect(mask, cx, cy, s)
    cw, ch = w * s, h * s
    x0 = min(max(cx * w - cw / 2, 0), w - cw); y0 = min(max(cy * h - ch / 2, 0), h - ch)
    a = np.ascontiguousarray(a[round(y0):round(y0 + ch), round(x0):round(x0 + cw)])
    if look == 'natural':
        Image.fromarray(natural.finish(a)).save(dst, quality=97, subsampling=0)
    else:
        finish(a.astype(np.float32) / 255, seed=zlib.crc32(name.encode())).save(dst, quality=95, subsampling=0)
    return rec

def contact_sheet(recs, out):
    font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 18)
    T, cols = 300, 8
    rows = (len(recs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (T + 10) + 10, rows * (T + 40) + 10), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    for i, r in enumerate(recs):
        x, y = 10 + (i % cols) * (T + 10), 10 + (i // cols) * (T + 40)
        if 'error' in r:
            d.text((x, y + T // 2), r['name'] + ': could not open', fill=(255, 120, 120), font=font); continue
        im = Image.open(os.path.join(out, r['name'] + '.jpg')); im.thumbnail((T, T))
        sheet.paste(im, (x + (T - im.width) // 2, y))
        label = r['name'] + ('  straightened' if 'turn' in r['straighten'] and not r['straighten'].startswith('left') else '')
        if r['flag']: label += '  BLURRY?'
        d.text((x, y + T + 8), label, fill=(255, 120, 120) if r['flag'] else (220, 220, 220), font=font)
    sheet.save(os.path.join(out, '_contact sheet.jpg'), quality=88)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inputs', nargs='+')
    ap.add_argument('--look', choices=['coolflash', 'natural'], default='coolflash')
    ap.add_argument('--out')
    ap.add_argument('--only', nargs='*', default=[])
    ap.add_argument('--workers', type=int, default=4)
    o = ap.parse_args()
    files = []
    for p in o.inputs:
        if os.path.isdir(p):
            files += [os.path.join(p, f) for f in sorted(os.listdir(p)) if os.path.splitext(f)[1].lower() in RAW | PLAIN and not f.startswith('.')]
        else: files.append(p)
    # When a folder has both a RAW file and a JPG of the same shot, the RAW file wins.
    by = {}
    for f in files:
        k = os.path.splitext(os.path.basename(f))[0]
        if k not in by or os.path.splitext(f)[1].lower() in RAW: by[k] = f
    files = [by[k] for k in sorted(by)]
    if o.only: files = [f for f in files if os.path.splitext(os.path.basename(f))[0] in o.only]
    out = o.out or os.path.join(os.path.dirname(os.path.abspath(files[0])), 'Natural' if o.look == 'natural' else 'Cool flash')
    os.makedirs(out, exist_ok=True)
    build_tools()
    sp = os.path.join(out, 'settings.json')
    settings = json.load(open(sp)) if os.path.exists(sp) else {}
    tmp = tempfile.mkdtemp(prefix='photo-style-')
    jobs = []
    for f in files:
        n = os.path.splitext(os.path.basename(f))[0]
        manual = {k: v for k, v in settings.get(n, {}).items() if k in MANUAL}
        jobs.append((f, os.path.join(out, n + '.jpg'), manual, tmp, o.look))
    with Pool(o.workers) as pool:
        for r in pool.imap(one, jobs):
            n = r['name']
            manual = {k: v for k, v in settings.get(n, {}).items() if k in MANUAL}
            settings[n] = {**r, **manual}
            print(n, '|', r.get('error') or r['straighten'], '|', r.get('flag', ''), flush=True)
    os.rmdir(tmp)
    json.dump(dict(sorted(settings.items())), open(sp, 'w'), indent=1)
    recs = [settings[os.path.splitext(os.path.basename(f))[0]] for f in sorted(by.values())
            if os.path.exists(os.path.join(out, os.path.splitext(os.path.basename(f))[0] + '.jpg'))]
    contact_sheet(recs, out)
    flagged = [r['name'] for r in recs if r.get('flag')]
    print(f'\nDone: {len(recs)} photos in {out}')
    print('Straightened:', sum(1 for r in recs if 'turn' in r.get('straighten', '') and not r.get('straighten', '').startswith('left')))
    print('Maybe blurry or empty:', ', '.join(flagged) or 'none')

if __name__ == '__main__':
    main()
