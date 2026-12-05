#!/usr/bin/env python3
"""Generate 4x (32x32) 16-bit Pixel HD Battle VFX, Strategy Effects, Cursors & HP Bars for DoaE II.

Covers:
  - Bank 0x0F (0x1E000..0x1FFFF): Battle slash/fire/water/thunder/heal VFX & UI icons
  - Bank 0x1E $B800..$B9FF (0x3F800..0x3F9FF): HUD HP bars, soldier/horse icons
"""

from pathlib import Path

import hd_common

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"

VFX_PALETTES = [
    (0x0F, 0x20, 0x37, 0x26),  # Fire/Sword/Blood red
    (0x0F, 0x20, 0x25, 0x21),  # Battle Water/Ice blue
    (0x0F, 0x20, 0x28, 0x28),  # Lightning/Thunder yellow
    (0x0F, 0x20, 0x0F, 0x20),  # Status / Crisp UI white
    (0x0F, 0x20, 0x26, 0x21),  # Battle HUD
    (0x0F, 0x20, 0x21, 0x01),  # Cursor / Blue accent
    (0x0F, 0x30, 0x36, 0x15),  # Hero cursor / highlight
]


def generate_battle(out_dir: Path) -> dict:
    rom = ORIG_ROM.read_bytes()[16:]
    # Gather unique non-empty 2bpp tiles from Bank 0x0F (0x1E000..0x1FFFF) and HUD (0x3F800..0x3F9FF)
    tiles = {}
    for start, end in [(0x1E000, 0x20000), (0x3F800, 0x3FA00)]:
        for off in range(start, end, 16):
            t16 = rom[off : off + 16]
            if any(t16) and t16 not in tiles:
                tiles[t16] = True

    pairs = [(t16, p4) for t16 in tiles for p4 in VFX_PALETTES]
    sheet_cols = 60
    sheet_rows = 60
    per_sheet = sheet_cols * sheet_rows  # 3600 tiles per 1920x1920 sheet
    imgs, tile_specs, png_jobs = [], [], []

    for s_start in range(0, len(pairs), per_sheet):
        batch = pairs[s_start : s_start + per_sheet]
        sheet_name = f"battle_{s_start // per_sheet}.png"
        imgs.append(sheet_name)
        rows_needed = (len(batch) + sheet_cols - 1) // sheet_cols
        cols_needed = sheet_cols if len(batch) >= sheet_cols else len(batch)
        sw = cols_needed * 32
        sh = rows_needed * 32
        canvas = [[(0, 0, 0, 0)] * sw for _ in range(sh)]
        for i, (t16, p4) in enumerate(batch):
            px = (i % sheet_cols) * 32
            py = (i // sheet_cols) * 32
            grid8 = hd_common.decode_tile_2bpp(t16)
            hd32 = hd_common.upscale4x_tile_rgba(grid8, p4, transparent_zero=True, bevel=False)
            for yy in range(32):
                canvas[py + yy][px : px + 32] = hd32[yy]
            p_bg = "".join(f"{b:02X}" for b in p4)
            p_spr = "FF" + p_bg[2:]
            tile_specs.append(("", sheet_name, t16.hex().upper(), p_bg, px, py))
            tile_specs.append(("", sheet_name, t16.hex().upper(), p_spr, px, py))
        png_jobs.append((out_dir / sheet_name, sw, sh, hd_common.pack_rgba_grid_to_bgra(canvas)))

    hd_common.save_rgba_pngs_ps(png_jobs)
    print(f"HD Battle VFX/UI: {len(tiles)} unique tiles x {len(VFX_PALETTES)} pals -> {len(imgs)} sheets")
    return {"imgs": imgs, "conditions": [], "tile_specs": tile_specs}
