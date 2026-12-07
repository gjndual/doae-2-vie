#!/usr/bin/env python3
"""Build the Android launcher icon from an ORIGINAL (non-HD) NES portrait.

The 8x8 CHR tile data of every portrait is stored in the HD Pack hires.txt
(<tile>img,TILEDATA,PALETTE,x,y,...), and data/officers.json determines each
officer's portrait index (pidx -> sheet + 192x192 slot). This script rebuilds
the 48x48 native portrait of one officer from those tiles + its NES palette,
then writes:

  res/mipmap-<dpi>/ic_launcher.png             (48dp legacy icon)
  res/mipmap-<dpi>/ic_launcher_foreground.png  (108dp adaptive foreground)
  res/mipmap-anydpi-v26/ic_launcher.xml        (adaptive icon, Android 8+)

Usage: python tools/build_app_icon.py [--officer "Zhuge Liang"]
"""
import argparse
import json
import pathlib
import struct
import zlib

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
HIRES = ROOT / "hdpack" / "Destiny of an Emperor II (VI)" / "hires.txt"
OFFICERS_JSON = ROOT / "data" / "officers.json"
RES = ROOT / "android" / "app" / "src" / "main" / "res"

GRID = 6          # portrait = 6x6 NES tiles (48x48 px)
HD_TILE = 32      # tile size inside the 4x HD sheets
SLOT = GRID * HD_TILE
PORTRAIT_PAL = "0F203726"

DENSITIES = {"mdpi": 1.0, "hdpi": 1.5, "xhdpi": 2.0, "xxhdpi": 3.0, "xxxhdpi": 4.0}

# Standard 2C02 NES palette (64 entries)
NES = [
    (84, 84, 84), (0, 30, 116), (8, 16, 144), (48, 0, 136), (68, 0, 100), (92, 0, 48), (84, 4, 0), (60, 24, 0),
    (32, 42, 0), (8, 58, 0), (0, 64, 0), (0, 60, 0), (0, 50, 60), (0, 0, 0), (0, 0, 0), (0, 0, 0),
    (152, 150, 152), (8, 76, 196), (48, 50, 236), (92, 30, 228), (136, 20, 176), (160, 20, 100), (152, 34, 32), (120, 60, 0),
    (84, 90, 0), (40, 114, 0), (8, 124, 0), (0, 118, 40), (0, 102, 120), (0, 0, 0), (0, 0, 0), (0, 0, 0),
    (236, 238, 236), (76, 154, 236), (120, 124, 236), (176, 98, 236), (228, 84, 236), (236, 88, 180), (236, 106, 100), (212, 136, 32),
    (160, 170, 0), (116, 196, 0), (76, 208, 32), (56, 204, 108), (56, 180, 204), (60, 60, 60), (0, 0, 0), (0, 0, 0),
    (236, 238, 236), (168, 204, 236), (188, 188, 236), (212, 178, 236), (236, 174, 236), (236, 174, 212), (236, 180, 176), (228, 196, 144),
    (204, 210, 120), (180, 222, 120), (168, 226, 144), (152, 226, 180), (160, 214, 228), (160, 162, 160), (0, 0, 0), (0, 0, 0),
]

ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@android:color/black" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
</adaptive-icon>
"""


def _find_portrait_index(officer: str) -> int:
    officers = json.loads(OFFICERS_JSON.read_text(encoding="utf-8"))
    masks = [0xC0, 0x30, 0x0C, 0x03, 0xC0, 0x30]
    shrs = [6, 4, 2, 0, 6, 4]
    seen = {}
    target_lower = officer.strip().lower()

    for o in officers:
        b = bytes.fromhex(o["stats_hex"])
        pieces = tuple(b[14:20])
        if pieces == (169, 169, 169, 169, 169, 169):
            continue
        banks = tuple(((b[20 if r < 4 else 21] & masks[r]) >> shrs[r]) for r in range(6))
        sig = (pieces, banks)
        if sig not in seen:
            seen[sig] = len(seen)
        if o["en"].strip().lower() == target_lower:
            return seen[sig]

    raise SystemExit(f"[ICON] Portrait '{officer}' not found in {OFFICERS_JSON}")


def _tile_fields(line: str) -> list:
    return line.split("<tile>", 1)[1].split(",")


def build_portrait_pixels(officer: str):
    """Return 48x48 list of (R, G, B, A) rows for the requested officer."""
    pidx = _find_portrait_index(officer)
    sheet_name = f"portraits_{pidx // 16}.png"
    local_idx = pidx % 16
    base_x = (local_idx % 4) * SLOT
    base_y = (local_idx // 4) * SLOT

    lines = HIRES.read_text(encoding="utf-8").splitlines()
    imgs = [l[5:].strip() for l in lines if l.startswith("<img>")]
    try:
        img_idx = str(imgs.index(sheet_name))
    except ValueError:
        raise SystemExit(f"[ICON] Sheet '{sheet_name}' not found in {HIRES}")

    grid = {}
    for l in lines:
        if "<tile>" not in l:
            continue
        g = _tile_fields(l)
        if g[0] != img_idx or g[2] != PORTRAIT_PAL:
            continue
        x, y = int(g[3]), int(g[4])
        if base_x <= x < base_x + SLOT and base_y <= y < base_y + SLOT:
            grid[((y - base_y) // HD_TILE, (x - base_x) // HD_TILE)] = bytes.fromhex(g[1])

    if not grid:
        raise SystemExit(f"[ICON] No tiles found for '{officer}' (pidx={pidx}, {sheet_name} @ {base_x},{base_y})")

    pal = [NES[int(PORTRAIT_PAL[i:i + 2], 16)] for i in range(0, 8, 2)]
    size = GRID * 8
    bg = pal[0] + (255,)
    pixels = [[bg for _ in range(size)] for _ in range(size)]
    for (r, c), tb in grid.items():
        for yy in range(8):
            lo, hi = tb[yy], tb[yy + 8]
            for xx in range(8):
                bit = 7 - xx
                v = ((lo >> bit) & 1) | (((hi >> bit) & 1) << 1)
                pixels[r * 8 + yy][c * 8 + xx] = pal[v] + (255,)

    print(f"[ICON] {officer}: pidx={pidx} sheet={sheet_name}({img_idx}) slot=({base_x},{base_y}) tiles={len(grid)}/36")
    return pixels


def _write_png_stdlib(path: pathlib.Path, pixels: list, out_size: int) -> None:
    """Minimal nearest-neighbor RGBA PNG writer using stdlib zlib only."""
    src_h = len(pixels)
    src_w = len(pixels[0])
    raw = bytearray()
    for y in range(out_size):
        raw.append(0)
        sy = (y * src_h) // out_size
        row = pixels[sy]
        for x in range(out_size):
            sx = (x * src_w) // out_size
            raw.extend(row[sx])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", out_size, out_size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    path.write_bytes(png)


def write_icons(pixels: list) -> None:
    pil_im = None
    if Image is not None:
        size = len(pixels)
        pil_im = Image.new("RGBA", (size, size))
        pil_im.putdata([px for row in pixels for px in row])

    for name, k in DENSITIES.items():
        d = RES / f"mipmap-{name}"
        d.mkdir(parents=True, exist_ok=True)
        s = round(48 * k)
        fg = round(108 * k)
        if pil_im is not None:
            pil_im.resize((s, s), Image.NEAREST).save(d / "ic_launcher.png", optimize=True)
            pil_im.resize((fg, fg), Image.NEAREST).save(d / "ic_launcher_foreground.png", optimize=True)
        else:
            _write_png_stdlib(d / "ic_launcher.png", pixels, s)
            _write_png_stdlib(d / "ic_launcher_foreground.png", pixels, fg)
        print(f"[ICON] {d.name}: {s}px / foreground {fg}px")

    a = RES / "mipmap-anydpi-v26"
    a.mkdir(parents=True, exist_ok=True)
    (a / "ic_launcher.xml").write_text(ADAPTIVE_XML, encoding="utf-8")
    print(f"[ICON] {a / 'ic_launcher.xml'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--officer", default="Zhuge Liang", help='English name in data/officers.json')
    args = ap.parse_args()
    write_icons(build_portrait_pixels(args.officer))


if __name__ == "__main__":
    main()
