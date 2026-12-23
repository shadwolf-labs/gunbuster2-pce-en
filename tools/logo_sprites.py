"""Helpers for the title-logo sprites (Vol. 1 + Vol. 2): read a sprite layout from a SAT dump and draw / rebuild
the 16x16 sprite cells (4 bit planes, 128 bytes per cell, as tools/v2title.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from v2title import cells_get, cell_put

def sat(s):
    out = []
    for i in range(64):
        y, x, p, a = [int.from_bytes(s[i * 8 + k * 2:i * 8 + k * 2 + 2], 'little') for k in range(4)]
        if y or x: out.append(dict(i=i, y=(y & 0x3FF) - 64, x=(x & 0x3FF) - 32, pat=p & 0x7FF, a=a,
                                    w=32 if a & 0x100 else 16, h=(16, 32, 64, 64)[(a >> 12) & 3], pal=a & 15))
    return out

def cell_byte(pat, cx, cy):
    """VRAM byte address of 16x16 cell (cx, cy) of a sprite whose SAT pattern field is pat (word addr = field << 5,
    one cell = 64 words = 2 field units; cells go +1 across, +2 down)."""
    return ((pat + 2 * (cx + 2 * cy)) << 5) * 2

def rgb(pal_bytes, n):
    c = int.from_bytes(pal_bytes[2 * n:2 * n + 2], 'little')
    return (((c >> 3) & 7) * 36, ((c >> 6) & 7) * 36, (c & 7) * 36)
