# Upright straightening, like Lightroom's Upright.
# Finds the upright lines of doors, cabinets, walls and bottles and works out where they meet.
# They lean together when the camera points down or up. The photo is turned so the line from
# its center to that point is vertical, which makes it read as level, and then the lean is
# reduced up to a limit, so the photo isn't stretched. Shots from above and close ups without
# walls are left as shot. Corrections are 3x3 matrices in 0 to 1 coordinates, so they work at any size.
import sys, json, math, numpy as np, cv2

MAX_VERT = 25.0        # segments within this many degrees of vertical count as upright lines
INLIER = 1.5           # degrees a segment may miss the meeting point and still count

def segments(gray):
    g = cv2.bilateralFilter(gray, 7, 40, 7)                      # smooths grain, keeps edges
    lsd = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)
    L = lsd.detect(g)[0]
    if L is None: return np.zeros((0, 4))
    L = L.reshape(-1, 4)
    dx, dy = L[:, 2] - L[:, 0], L[:, 3] - L[:, 1]
    ln = np.hypot(dx, dy)
    ang = np.degrees(np.arctan2(np.abs(dx), np.abs(dy)))
    keep = (ln > 0.05 * max(gray.shape)) & (ang < MAX_VERT)
    return L[keep]

def seg_err(S, v):
    # Angle between each segment and the line from its middle to the meeting point v (homogeneous).
    mx, my = (S[:, 0] + S[:, 2]) / 2, (S[:, 1] + S[:, 3]) / 2
    d = np.stack([S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]], 1)
    if abs(v[2]) < 1e-9: t = np.tile(v[:2], (len(S), 1))
    else: t = np.stack([v[0] / v[2] - mx, v[1] / v[2] - my], 1)
    c = np.abs((d * t).sum(1)) / (np.linalg.norm(d, axis=1) * np.linalg.norm(t, axis=1) + 1e-9)
    return np.degrees(np.arccos(np.clip(c, 0, 1)))

def vanishing(S, seed=0):
    rng = np.random.default_rng(seed)
    p1 = np.c_[S[:, :2], np.ones(len(S))]; p2 = np.c_[S[:, 2:], np.ones(len(S))]
    lines = np.cross(p1, p2); lines /= np.linalg.norm(lines[:, :2], axis=1)[:, None]
    w = np.hypot(S[:, 2] - S[:, 0], S[:, 3] - S[:, 1])
    best, bv = -1, None
    prob = w / w.sum()
    for _ in range(600):
        i, j = rng.choice(len(S), 2, replace=False, p=prob)
        v = np.cross(lines[i], lines[j])
        if np.linalg.norm(v) < 1e-12: continue
        v = v / np.linalg.norm(v)
        sc = w[seg_err(S, v) < INLIER].sum()
        if sc > best: best, bv = sc, v
    inl = seg_err(S, bv) < INLIER
    # Refine with all agreeing segments: the point closest to all their lines.
    A = lines[inl] * w[inl][:, None]
    v = np.linalg.svd(A)[2][-1]
    if v[1] < 0: v = -v
    inl = seg_err(S, v) < INLIER
    return v, inl, w

def measure(img):
    # img: a file path, or a greyscale uint8 array.
    if isinstance(img, str): img = cv2.imread(img, cv2.IMREAD_GRAYSCALE)
    h0, w0 = img.shape
    s = 1400 / max(h0, w0)
    g = cv2.resize(img, (round(w0 * s), round(h0 * s)), interpolation=cv2.INTER_AREA)
    h, w = g.shape
    S = segments(g)
    res = {'lines': int(len(S))}
    if len(S) < 4: res['why'] = 'too few upright lines'; return res
    v, inl, wt = vanishing(S)
    share = wt[inl].sum() / wt.sum()
    xs = ((S[inl, 0] + S[inl, 2]) / 2) / w
    spread = float(xs.max() - xs.min()) if inl.sum() else 0
    res.update(inliers=int(inl.sum()), share=round(float(share), 2), spread=round(spread, 2))
    if inl.sum() < 3 or share < 0.35: res['why'] = 'lines do not agree'; return res
    cx, cy = w / 2, h / 2
    if abs(v[2]) < 1e-9: vx, vy = v[0] * 1e9, v[1] * 1e9
    else: vx, vy = v[0] / v[2], v[1] / v[2]
    if vy < cy: vx, vy = 2 * cx - vx, 2 * cy - vy             # same direction whether it meets above or below
    # 1. Turn: the line from the center to the meeting point becomes vertical,
    #    so left and right sides lean by the same amount.
    turn = math.degrees(math.atan2(vx - cx, vy - cy))
    res['turn'] = round(turn, 2)
    dist = math.hypot(vx - cx, vy - cy) / h
    res['vp_dist'] = round(min(dist, 99), 2)
    # Looking steeply down at a table: the 'upright' lines are table and plate edges, not walls.
    # When the camera points steeply down, only a small turn is safe to trust.
    if dist < 1.6 and (inl.sum() < 8 or abs(turn) > 2): res['why'] = 'shot from above, no walls to go by'; return res
    if abs(turn) > 10: res['why'] = 'turn too big to trust'; return res
    R = np.vstack([cv2.getRotationMatrix2D((cx, cy), -turn, 1), [0, 0, 1]])
    # 2. Lean: made smaller, up to a limit, only when lines cover the frame.
    Hm, k = R, 0.0
    if spread >= 0.3 and abs(v[2]) > 1e-9:
        vr = R @ np.array([vx, vy, 1.0])
        def keystone(k):
            src, dst = [], []
            for x in (0.25 * w, 0.75 * w):
                Lp = np.cross(vr, [x, cy, 1])
                for y in (0, h):
                    q = np.cross(Lp, [0, 1, -y]); q = q[:2] / q[2]
                    src.append(q); dst.append(q + k * (np.array([x, y]) - q))
            return cv2.getPerspectiveTransform(np.float32(src), np.float32(dst))
        for kk in np.linspace(1, 0, 21):
            K = keystone(kk)
            if edge_lean(np.linalg.inv(np.diag([w, h, 1.0])) @ K @ np.diag([w, h, 1.0])) <= 4.0:
                k = kk; break
        if k > 0: Hm = keystone(k) @ R
    res['keystone'] = round(float(k), 2)
    res['mode'] = 'turn + upright' if k > 0 else 'turn only'
    D = np.diag([w, h, 1.0])
    Hn = np.linalg.inv(D) @ Hm @ D
    res['H'] = (Hn / Hn[2, 2]).tolist()
    return res

def edge_lean(Hn):
    c = apply_pts(Hn, [[0, 0], [1, 0], [1, 1], [0, 1]])
    return max(abs(math.degrees(math.atan2(c[0][0] - c[3][0], 1))), abs(math.degrees(math.atan2(c[1][0] - c[2][0], 1))))

def apply_pts(Hn, pts):
    p = np.c_[np.array(pts, float), np.ones(len(pts))] @ np.array(Hn).T
    return (p[:, :2] / p[:, 2:]).tolist()

def warp(img, Hn):
    # img: uint8 array. Returns the corrected image and a mask of the area that has picture.
    h, w = img.shape[:2]
    D = np.diag([w, h, 1.0])
    Hf = D @ np.array(Hn) @ np.linalg.inv(D)
    out = cv2.warpPerspective(img, Hf, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), Hf, (w, h), flags=cv2.INTER_NEAREST)
    return out, mask

def best_rect(mask, cx, cy, s_want):
    # Largest frame of the photo's own shape, centerd as close to (cx, cy) as possible, with no empty corners.
    h, w = mask.shape
    m = cv2.erode(mask, np.ones((13, 13), np.uint8)) > 0     # stays 6 pixels inside, clear of the soft border the turn leaves
    def fits(cx, cy, s):
        x0, x1 = (cx - s / 2) * w, (cx + s / 2) * w; y0, y1 = (cy - s / 2) * h, (cy + s / 2) * h
        if x0 < 0 or y0 < 0 or x1 > w or y1 > h: return False
        xs = np.linspace(x0, x1 - 1, 60).astype(int); ys = np.linspace(y0, y1 - 1, 60).astype(int)
        return m[ys, xs[0]].all() and m[ys, xs[-1]].all() and m[ys[0], xs].all() and m[ys[-1], xs].all()
    for s in np.arange(s_want, 0.5, -0.01):
        for f in np.linspace(0, 1, 11):               # slide the center towards the middle if needed
            c1, c2 = cx + (0.5 - cx) * f, cy + (0.5 - cy) * f
            if fits(c1, c2, s): return c1, c2, s
    return 0.5, 0.5, 0.5


def rotation(deg, w, h):
    # A plain turn as a correction matrix in 0 to 1 coordinates. Positive turns counterclockwise.
    R = np.vstack([cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1), [0, 0, 1]])
    D = np.diag([w, h, 1.0])
    Hn = np.linalg.inv(D) @ R @ D
    return (Hn / Hn[2, 2]).tolist()
