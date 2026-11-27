# The Cool flash look: correction, color and finish.
# Correction: white balance, matched brightness and protected highlights, so every photo starts level.
# Color: deep blacks, teal blue shadows, and skin that keeps its own color.
# Finish: light vignette, strong sharpening on brightness only, fine grain.
import numpy as np
from PIL import Image, ImageFilter

def load(path):
    # Reads the 16 bit file that the render tool writes.
    b = open(path, 'rb').read()
    w, h = np.frombuffer(b[:8], np.uint32)
    a = np.frombuffer(b[8:], np.uint16).reshape(h, w, 4)[..., :3]
    return a.astype(np.float32) / 65535.0

def to_lin(x): return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)

def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)

def luma(x): return x[..., 0] * 0.2126 + x[..., 1] * 0.7152 + x[..., 2] * 0.0722

def correct(img, target=0.10, cap=0.5, cool=0.015):
    lin = to_lin(img)
    small = lin[::8, ::8].reshape(-1, 3)
    L = luma(small)
    lo, hi = np.percentile(L, [10, 97])
    m = small[(L > lo) & (L < hi)].mean(0)
    lin = lin * (m.mean() / m)                                   # full white balance: no yellow from room lamps
    lin = lin * np.array([1 - cool, 1.0, 1 + cool])              # then a small step towards blue
    L = luma(lin[::8, ::8]).ravel()
    key = np.exp(np.mean(np.log(np.clip(L, 1e-4, None))))
    p99 = np.percentile(L, 99.0)
    gk, gl = target / key, cap / p99                             # the brightest 1% stays well below white
    g = gk if gk <= gl else gk ** 0.3 * gl ** 0.7
    lin = lin * float(np.clip(g, 0.35, 10))
    lin = lin / (1 + lin / 1.2) * (1 + 1 / 1.2)                  # soft roll off keeps lamps and flash spots from blowing out
    return to_srgb(lin)

def s_curve(x, k): return x + k * (x - 0.5) * (1 - np.abs(2 * x - 1))

def skin_mask(x):
    # Skin tones: red above green above blue, with moderate color. Values run from 0 to 1.
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    hue_ok = np.clip((r - g) * 12, 0, 1) * np.clip((g - b) * 12, 0, 1)
    sat = (np.max(x, -1) - np.min(x, -1)) / (np.max(x, -1) + 1e-4)
    return (hue_ok * np.clip(1 - np.abs(sat - 0.3) / 0.3, 0, 1) * np.clip(luma(x) * 4 - 0.4, 0, 1))[..., None]

def color(x):
    # The look's color. The .cube preset holds this same step.
    skin = skin_mask(x)
    x = s_curve(x, 0.34)
    x = np.clip((x - 0.025) / 0.975, 0, 1) ** 1.06                # deeper blacks
    L = luma(x)[..., None]; x = L + (x - L) * 1.05
    L = luma(x)[..., None]
    sh = np.clip(1 - L * 2.4, 0, 1)
    x = x + sh * np.array([-0.012, 0.002, 0.014]) * (1 - skin)    # teal blue in the shadows, never on skin
    return x * 0.97

def sharpen(img, amount=1.0):
    # Sharpens brightness only, so edges get crisp without colored outlines.
    y, cb, cr = img.convert('YCbCr').split()
    y = y.filter(ImageFilter.UnsharpMask(radius=1.0, percent=int(130 * amount), threshold=3))
    y = y.filter(ImageFilter.UnsharpMask(radius=4.0, percent=int(35 * amount), threshold=2))
    return Image.merge('YCbCr', (y, cb, cr)).convert('RGB')

def finish(x, seed=0, grain=0.014, vig=0.14, sharp=1.0):
    # x: float RGB from 0 to 1, already cropped. Returns the final image.
    h, w, _ = x.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / np.sqrt(2)
    x = x * (1 - vig * np.clip((r - 0.5) / 0.5, 0, 1) ** 1.8)[..., None]
    out = sharpen(Image.fromarray((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)), sharp)
    a = np.asarray(out).astype(np.float32) / 255
    n = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32)
    a = a + n[..., None] * grain * (1.0 - luma(a)[..., None])
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
