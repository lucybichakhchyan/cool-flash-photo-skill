# Writes the Cool flash color as a .cube preset for Lightroom, VSCO, CapCut and phone editors.
# It holds the color and the small step towards blue. Per photo brightness, sharpening,
# grain and vignette can't go into a preset file, so it suits photos that are already well exposed.
#   python3 make_cube.py "Cool flash.cube"
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from look import color, to_lin, to_srgb
N = 33
g = np.linspace(0, 1, N, dtype=np.float32)
b, gg, r = np.meshgrid(g, g, g, indexing='ij')          # .cube order: red changes fastest
rgb = np.stack([r, gg, b], -1).reshape(1, -1, 3)
rgb = to_srgb(to_lin(rgb) * np.array([0.985, 1.0, 1.015]))
out = np.clip(color(rgb), 0, 1).reshape(-1, 3)
with open(sys.argv[1], 'w') as f:
    f.write('TITLE "Cool flash"\nLUT_3D_SIZE 33\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
    for v in out: f.write('%.6f %.6f %.6f\n' % tuple(v))
