# The Natural look: the photo at its best, with no filter.
# Made for scenes like a city sunrise from a high window: keeps every highlight, makes colors pop
# without looking fake, and makes the photo as sharp and clean as the file allows.
#
# Tone: brightness comes back with a roll off that never clips and keeps the sky's color;
#       only the very brightest light (the sun, lit clouds) turns paler, as it does to the eye.
# Shadows: dark buildings and streets are opened up with an edge aware lift, like Lightroom's Shadows,
#       so the city shows without a glow around the skyline; lifted areas get neutral color and gentle smoothing.
# Color: light vibrance, and reds and oranges eased back about 20% so a big sky reads as natural.
# Finish: a little clarity, and sharpening on real edges only, so flat sky and dark noise stay smooth.
# Level: after the usual straightening, the tallest tower against the sky is used to fine tune the turn.
import math, numpy as np, cv2
from look import to_lin, to_srgb, luma

def tone(x, gain=6.0, contrast=0.0):
    lin = to_lin(x) * gain
    m = lin.max(-1, keepdims=True)
    W = max(float(np.percentile(m[::4, ::4], 99.95)), 1.0)
    m2 = m * (1 + m / W ** 2) / (1 + m)                     # the brightest point lands at white, smoothly
    lin = lin * (m2 / np.maximum(m, 1e-6))
    d = np.clip((m / W - 0.55) / 0.45, 0, 1) ** 1.5 * 0.7   # only the top of the range turns paler
    Y = luma(lin)[..., None]
    lin = Y + (lin - Y) * (1 - d)
    s = to_srgb(lin)
    L = luma(s)[..., None]
    hl = np.clip((L - 0.45) / 0.45, 0, 1) ** 1.5
    s = L + (s - L) * (1 - 0.45 * hl)
    s = s + contrast * (s - 0.5) * (1 - np.abs(2 * s - 1))
    return np.clip(s, 0, 1)

def vibrance(x, amount=0.15):
    # Raises color more where it is weak than where it is strong, so nothing turns neon.
    L = luma(x)[..., None]
    sat = x.max(-1, keepdims=True) - x.min(-1, keepdims=True)
    return np.clip(L + (x - L) * (1 + amount * (1 - np.clip(sat / 0.6, 0, 1))), 0, 1)

def ease_warm(x, keep=0.78):
    # Eases back reds and oranges, so a big sunrise sky reads as natural rather than intense.
    hsv = cv2.cvtColor((np.clip(x, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    h = hsv[..., 0] * 2
    w = np.clip(1 - np.abs(((h + 30) % 360) - 45) / 45, 0, 1)[..., None]
    L = luma(x)[..., None]
    return np.clip(L + (x - L) * (1 - (1 - keep) * w), 0, 1)

def open_shadows(x, amount=1.3, pivot=0.45):
    # The brightness map is smoothed along edges, so the bright sky doesn't spill onto the buildings.
    L = np.clip(luma(x), 1e-4, 1)
    h, w = L.shape
    # Half size and a tight color range: looser settings leave an orange glow along tall buildings,
    # tighter ones draw outlines around lit windows.
    sm = cv2.resize(np.log(L).astype(np.float32), (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    base = cv2.bilateralFilter(sm, 0, 0.25, max(w, h) / 2 * 0.02)
    base = cv2.bilateralFilter(base, 0, 0.25, max(w, h) / 2 * 0.04)
    base = np.exp(cv2.resize(base, (w, h), interpolation=cv2.INTER_LINEAR))
    t = np.clip(1 - base / pivot, 0, 1) ** 1.6                # 1 in the deepest shadows, 0 from midtones up
    out = x * (1 + amount * 1.8 * t)[..., None]
    Y = luma(out)[..., None]
    out = Y + (out - Y) * (1 - 0.6 * t[..., None])            # lifted shadows lose the sensor's color cast
    return np.clip(out, 0, 1), t

def smooth_shadows(x, t):
    # Smooths brightness noise only where shadows were lifted most; detail elsewhere stays crisp.
    y = cv2.cvtColor((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2YCrCb)
    d = cv2.fastNlMeansDenoising(y[..., 0], None, h=7, templateWindowSize=5, searchWindowSize=15)
    k = np.clip(t * 1.2, 0, 1)
    y[..., 0] = (y[..., 0] * (1 - k) + d * k).astype(np.uint8)
    return cv2.cvtColor(y, cv2.COLOR_YCrCb2RGB).astype(np.float32) / 255

def base(x, gain=6.0, contrast=0.0):
    # Tone and color before the shadow lift. Straightening is measured on this version,
    # because dark buildings against a bright sky show their edges and the tower most clearly.
    return ease_warm(vibrance(tone(x, gain, contrast)))

def color(x, gain=6.0):
    x, t = open_shadows(base(x, gain))
    return smooth_shadows(x, t)

def clarity(img8, amount=0.15, radius=24):
    lab = cv2.cvtColor(img8, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0]
    lab[..., 0] = np.clip(L + amount * (L - cv2.GaussianBlur(L, (0, 0), radius)), 0, 255)
    return cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2RGB)

def sharpen_edges(img8, amount=1.3, radius=0.9, amount2=0.45, radius2=2.0):
    # Sharpens brightness only, and only where there is a real edge.
    lab = cv2.cvtColor(img8, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0]
    edge = cv2.GaussianBlur(np.hypot(cv2.Sobel(L, cv2.CV_32F, 1, 0), cv2.Sobel(L, cv2.CV_32F, 0, 1)), (0, 0), 1.5)
    mask = np.clip((edge - 6) / 24, 0, 1)
    d1 = L - cv2.GaussianBlur(L, (0, 0), radius)
    d2 = L - cv2.GaussianBlur(L, (0, 0), radius2)
    lab[..., 0] = np.clip(L + mask * (amount * d1 + amount2 * d2), 0, 255)
    return cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2RGB)

def finish(img8):
    return sharpen_edges(clarity(img8))

def tower_turn(gray):
    # Finds the tallest tower standing above the skyline and measures the lean of its two sides.
    # A tapered tower leans inward on both sides by the same amount, so their average is the camera's tilt.
    # Returns the turn in degrees (positive is counterclockwise), or None when the sides don't agree.
    g = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 1.2)
    h, w = g.shape
    sky = np.percentile(g[: h // 6], 40)
    dark = g < sky * 0.55
    top = np.where(dark.any(0), dark.argmax(0), h)
    base = np.percentile(top, 60)
    cols = np.where(top < base - 0.08 * h)[0]
    if len(cols) < 5: return None
    runs = [r for r in np.split(cols, np.where(np.diff(cols) > 2)[0] + 1) if len(r) > w * 0.012]
    if not runs: return None
    r = min(runs, key=lambda r: top[r].mean())
    x0, x1 = r[0], r[-1]
    ytop = int(np.percentile(top[r], 80)) + int(0.02 * h)
    ybot = int(base) - int(0.01 * h)
    if ybot - ytop < 0.06 * h: return None
    left, right = [], []
    lo = max(0, x0 - 40); mid = (x1 - x0) // 2 + (x0 - lo)
    for y in range(ytop, ybot, 2):
        idx = np.where(dark[y, lo: min(w, x1 + 40)])[0]
        if len(idx) < 3: continue
        hit = [q for q in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1) if q[0] <= mid <= q[-1]]
        if hit: left.append((y, hit[0][0] + lo)); right.append((y, hit[0][-1] + lo))
    if len(left) < 20: return None
    angs = []
    for P in (np.array(left, float), np.array(right, float)):
        P = P[int(len(P) * 0.25): int(len(P) * 0.9)]
        res = P[:, 1] - np.polyval(np.polyfit(P[:, 0], P[:, 1], 1), P[:, 0])
        keep = np.abs(res) < 2.5 * np.median(np.abs(res)) + 1
        angs.append(math.degrees(math.atan(np.polyfit(P[keep, 0], P[keep, 1], 1)[0])))
    # Sides that lean the same way show camera tilt even when they differ a little; sides far apart are noise.
    same_way = angs[0] * angs[1] > 0 and abs(angs[0] - angs[1]) < 3 and max(abs(a) for a in angs) < 6
    if abs(angs[0] - angs[1]) > 1.0 and not same_way: return None
    turn = -float(np.mean(angs))
    return round(turn, 2) if 0.15 <= abs(turn) <= 3 else None
