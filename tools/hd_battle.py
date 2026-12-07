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
    (0x0F, 0x20, 0x37, 0x26),  # Fire/Sword/Blood red (pal[193] BG0)
    (0x0F, 0x2C, 0x29, 0x19),  # Battleground default green (pal[193] BG1)
    (0x0F, 0x20, 0x25, 0x21),  # Battle Water/Ice blue (pal[193] BG2 / $A14F[0])
    (0x0F, 0x20, 0x26, 0x22),  # Battle HUD BG2 ($A14F[1])
    (0x0F, 0x20, 0x27, 0x23),  # Battle HUD BG2 ($A14F[2])
    (0x0F, 0x20, 0x28, 0x24),  # Battle HUD BG2 ($A14F[3])
    (0x0F, 0x20, 0x29, 0x25),  # Battle HUD BG2 ($A14F[4])
    (0x0F, 0x20, 0x2A, 0x26),  # Battle HUD BG2 ($A14F[5])
    (0x0F, 0x20, 0x28, 0x28),  # Lightning/Thunder yellow (pal[193] BG3)
    (0x0F, 0x20, 0x0F, 0x20),  # Status / Crisp UI white
    (0x0F, 0x20, 0x26, 0x21),  # Battle HUD
    (0x0F, 0x20, 0x21, 0x01),  # Cursor / Blue accent
    (0x0F, 0x30, 0x36, 0x15),  # Hero cursor / highlight
    (0x0F, 0x12, 0x37, 0x26),  # pal[173] BG0
    (0x0F, 0x18, 0x37, 0x26),  # pal[173] BG1
    (0x0F, 0x00, 0x10, 0x20),  # pal[173] BG2
    (0x0F, 0x37, 0x20, 0x26),  # pal[177] BG0
    (0x0F, 0x12, 0x37, 0x20),  # pal[177] BG1
    (0x0F, 0x28, 0x37, 0x26),  # pal[178] BG0
    (0x0F, 0x28, 0x20, 0x26),  # pal[178] BG1
    (0x0F, 0x37, 0x22, 0x26),  # pal[178] BG2
    (0x0F, 0x20, 0x10, 0x00),  # Stone/Castle battle UI
    (0x0F, 0x27, 0x36, 0x01),  # Wei Blue sprite/OAM
    (0x0F, 0x2B, 0x36, 0x07),  # Wu Green sprite/OAM
    (0x0F, 0x27, 0x36, 0x0F),  # Brown/Black sprite/OAM
    (0x0F, 0x16, 0x27, 0x38),  # Battle Fire/Torch sprite/OAM
    (0x0F, 0x02, 0x21, 0x20),  # Battle Navy/Water sprite/OAM
    (0x0F, 0x17, 0x28, 0x38),  # Battle Straw/Gold sprite/OAM
    (0x0F, 0x27, 0x38, 0x20),  # Battle Gold/White sprite/OAM
    (0x0F, 0x20, 0x28, 0x18),  # Battle HUD / Overworld yellow
    (0x0F, 0x20, 0x27, 0x17),  # Village / Brown UI white
    (0x0F, 0x20, 0x1C, 0x2C),  # Town / Cyan UI white
    (0x0F, 0x20, 0x23, 0x13),  # Palace UI white
    (0x0F, 0x20, 0x25, 0x16),  # Battle Red/Pink UI white
    (0x0F, 0x20, 0x20, 0x0F),  # White/Black UI
    (0x0F, 0x20, 0x00, 0x28),  # Grey/Yellow UI white
    (0x0F, 0x20, 0x00, 0x27),  # Grey/Orange UI white
    (0x0F, 0x20, 0x00, 0x10),  # Greyscale UI white
    (0x0F, 0x20, 0x25, 0x15),  # Rose UI white
    (0x0F, 0x20, 0x25, 0x17),  # Warm UI white
    (0x0F, 0x20, 0x27, 0x07),  # Amber UI white
    (0x0F, 0x20, 0x2C, 0x1C),  # Jade UI white
    (0x0F, 0x20, 0x32, 0x22),  # Sky Blue UI white
    (0x0F, 0x20, 0x37, 0x17),  # Cream/Brown UI white
    (0x0F, 0x30, 0x28, 0x18),  # Gold Flash UI white
    (0x0F, 0x20, 0x20, 0x20),  # Solid White UI/Cursor
    (0x0F, 0x30, 0x20, 0x20),  # Bright White UI/Cursor
    (0x0F, 0x0F, 0x20, 0x20),  # Mode 2 / Inverted UI
    (0x0F, 0x17, 0x27, 0x38),  # Desert/Torch sprite
    (0x0F, 0x17, 0x27, 0x20),  # Cream/Brown sprite
    (0x0F, 0x15, 0x27, 0x38),  # Crimson/Gold sprite
    (0x0F, 0x15, 0x3C, 0x20),  # Officer/VFX cyan-crimson
    (0x0F, 0x27, 0x38, 0x02),  # Fade / Gold-Navy battle flash
    (0x0F, 0x17, 0x27, 0x02),  # Fade / Amber-Navy battle flash
    (0x0F, 0x17, 0x18, 0x01),  # Dark Gold/Blue fade
    (0x0F, 0x35, 0x25, 0x16),  # Pink/Red VFX
    (0x0F, 0x35, 0x25, 0x17),  # Rose/Amber VFX
    (0x0F, 0x3B, 0x2B, 0x1B),  # Jade/Mint Heal VFX
    (0x0F, 0x21, 0x11, 0x20),  # Bright Water/Ice
    (0x0F, 0x20, 0x28, 0x21),  # Battle UI Blue/Yellow
    (0x0F, 0x20, 0x00, 0x29),  # Green/White Battle
    (0x0F, 0x20, 0x2B, 0x1B),  # Emerald/White Heal
    (0x0F, 0x20, 0x0F, 0x0F),  # High-contrast flash
    (0x0F, 0x0F, 0x07, 0x18),  # Dark dim fade
    (0x0F, 0x0F, 0x00, 0x10),  # Shadow fade
    (0x0F, 0x07, 0x08, 0x0F),  # Deep dim fade
    (0x0F, 0x3C, 0x26, 0x17),  # Ice/Fire contrast
    (0x0F, 0x06, 0x16, 0x27),  # Deep Flame fade
    (0x0F, 0x05, 0x17, 0x28),  # Ember fade
    (0x0F, 0x2C, 0x16, 0x36),  # Forest/Fire
    (0x0F, 0x2C, 0x1C, 0x3C),  # Cyan/Ice flood
    (0x0F, 0x37, 0x27, 0x16),  # Flame bright
    (0x0F, 0x37, 0x27, 0x17),  # Sandstorm / Rock
    (0x0F, 0x37, 0x27, 0x2C),  # Whirlwind / Jade
    (0x0F, 0x38, 0x28, 0x18),  # Lightning / Gold bright
]


def _smooth_binary_mask(m: list, passes: int = 2) -> list:
    """Smooth 64x64 binary mask with weighted 5x5 neighborhood voting to remove 4x stairsteps."""
    h, w = len(m), len(m[0])
    cur = [[1 if m[y][x] else 0 for x in range(w)] for y in range(h)]
    for _ in range(passes):
        nxt = [[0] * w for _ in range(h)]
        for y in range(h):
            for x in range(w):
                s, tot = 0, 0
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        wt = 4 if (dx == 0 and dy == 0) else (3 if abs(dx) + abs(dy) == 1 else (2 if abs(dx) <= 1 and abs(dy) <= 1 else 1))
                        yy, xx = y + dy, x + dx
                        v = cur[yy][xx] if (0 <= yy < h and 0 <= xx < w) else 0
                        s += v * wt
                        tot += wt
                nxt[y][x] = 1 if s * 2 >= tot else 0
        cur = nxt
    return cur


def _render_cursor_64_quads(t4: list, p4: tuple) -> list:
    """Render 16x16 col-major sprite [TL, BL, TR, BR] as seamless 64x64 shaded HD, returning 4 32x32 tiles."""
    dec = [hd_common.decode_tile_2bpp(t) for t in t4]
    grid16 = [[0] * 16 for _ in range(16)]
    for y in range(8):
        for x in range(8):
            grid16[y][x] = dec[0][y][x]
            grid16[y + 8][x] = dec[1][y][x]
            grid16[y][x + 8] = dec[2][y][x]
            grid16[y + 8][x + 8] = dec[3][y][x]

    ig64 = hd_common.xbr4x_index_grid(grid16, p4)
    sm = _smooth_binary_mask(ig64, passes=2)
    base_rgb = hd_common.NES_PALETTE[p4[1]]
    hi_rgb = (min(255, base_rgb[0] + 12), min(255, base_rgb[1] + 12), min(255, base_rgb[2] + 12))
    mid_rgb = base_rgb
    sh_rgb = (int(base_rgb[0] * 0.78), int(base_rgb[1] * 0.83), min(255, int(base_rgb[2] * 0.92)))
    outline = (16, 22, 38, 235)

    rgba64 = [[(0, 0, 0, 0)] * 64 for _ in range(64)]
    for y in range(64):
        for x in range(64):
            if sm[y][x]:
                above = sm[y - 1][x] if y > 0 else 0
                below = sm[y + 1][x] if y < 63 else 0
                below2 = sm[y + 2][x] if y < 62 else 0
                if not below or not below2:
                    c = sh_rgb
                elif not above:
                    c = hi_rgb
                else:
                    c = mid_rgb
                rgba64[y][x] = (c[0], c[1], c[2], 255)
            else:
                adj = any(
                    0 <= y + dy < 64 and 0 <= x + dx < 64 and sm[y + dy][x + dx]
                    for dy in (-1, 0, 1)
                    for dx in (-1, 0, 1)
                )
                if adj:
                    rgba64[y][x] = outline

    # Split back into [TL, BL, TR, BR] 32x32 tiles matching col-major order
    return [
        [rgba64[y][0:32] for y in range(0, 32)],
        [rgba64[y][0:32] for y in range(32, 64)],
        [rgba64[y][32:64] for y in range(0, 32)],
        [rgba64[y][32:64] for y in range(32, 64)],
    ]


def _build_cursor_quad_cache(rom: bytes) -> dict:
    """Pre-render seamless 16x16 battle target cursor (0x3F8F0..0x3F92F: t15..t18) + H-flip."""
    t_norm = [rom[0x3F800 + i * 16 : 0x3F800 + (i + 1) * 16] for i in (15, 16, 17, 18)]
    t_flip = [hd_common.hflip_tile_2bpp(rom[0x3F800 + i * 16 : 0x3F800 + (i + 1) * 16]) for i in (17, 18, 15, 16)]
    cache = {}
    for p4 in VFX_PALETTES:
        q_norm = _render_cursor_64_quads(t_norm, p4)
        for ti, q in zip(t_norm, q_norm):
            cache[(ti, p4)] = q
        q_flip = _render_cursor_64_quads(t_flip, p4)
        for ti, q in zip(t_flip, q_flip):
            cache[(ti, p4)] = q
    return cache


def _build_vfx_sheet_cache_16x8(rom: bytes, base: int = 0x43800) -> dict:
    """Upscale 16x8 (128x64 px) Battle Strategy VFX sheet seamlessly so multi-tile flames/waves have zero seams."""
    grid_64x128 = [[0] * 128 for _ in range(64)]
    tile_map = {}  # (row, col) -> (t16, ft16)
    for tid in range(128):
        r, c = tid // 16, tid % 16
        t16 = rom[base + tid * 16 : base + (tid + 1) * 16]
        if any(t16):
            tile_map[(r, c)] = (t16, hd_common.hflip_tile_2bpp(t16))
            g8 = hd_common.decode_tile_2bpp(t16)
            for yy in range(8):
                grid_64x128[r * 8 + yy][c * 8 : (c + 1) * 8] = g8[yy]

    cache = {}
    for p4 in VFX_PALETTES:
        ig = hd_common.xbr4x_index_grid(grid_64x128, p4)
        cols = [(0, 0, 0, 0)] + [(*hd_common.NES_PALETTE[b], 255) for b in p4[1:]]
        for (r, c), (t16, ft16) in tile_map.items():
            x0, y0 = c * 32, r * 32
            hd32 = [[cols[ig[y0 + yy][x0 + xx]] for xx in range(32)] for yy in range(32)]
            cache.setdefault((t16, p4), hd32)
            cache.setdefault((ft16, p4), [row[::-1] for row in hd32])
    return cache


def _extract_a300_extra_vfx_tiles(rom: bytes) -> dict:
    """Collect tiles from 0x18000..0x1DFFF referenced by $A300 VFX scripts (X=16..114) as {t16: start_phys}."""
    refs = {}
    for x in range(16, 115):
        b = rom[0x464C2 + x * 2]
        h = rom[0x464C2 + x * 2 + 1]
        base_phys = b * 0x2000 + (h * 256 - 0x8000)
        if not (0x18000 <= base_phys < 0x1E000):
            continue
        scr_addr = rom[0x4691B + x] | (rom[0x46993 + x] << 8)
        scr_off = 0x44000 + (scr_addr - 0x8000)
        if not (0x44000 <= scr_off < 0x48000):
            continue
        nf = rom[scr_off + 1]
        if nf > 40:
            continue
        for fi in range(nf):
            fid = rom[scr_off + 2 + fi]
            faddr = rom[0x4664B + fid] | (rom[0x4674B + fid] << 8)
            foff = 0x44000 + (faddr - 0x8000)
            if not (0x44000 <= foff < 0x48000):
                continue
            cnt = rom[foff]
            if cnt > 24:
                continue
            for k in range(cnt + 1):
                tid = rom[foff + 2 + 2 * k]
                tp = base_phys + tid * 16
                if tp + 16 <= len(rom):
                    t16 = rom[tp : tp + 16]
                    if any(t16):
                        refs.setdefault(t16, tp)
                        ft16 = hd_common.hflip_tile_2bpp(t16)
                        if any(ft16):
                            refs.setdefault(ft16, tp)
    return refs


def generate_battle(out_dir: Path) -> dict:
    import hd_sprites

    rom = ORIG_ROM.read_bytes()[16:]
    tile_cache = _build_cursor_quad_cache(rom)
    vfx_16x8 = _build_vfx_sheet_cache_16x8(rom, 0x43800)
    for k, v in vfx_16x8.items():
        tile_cache.setdefault(k, v)

    # Collect unique tiles for core UI/VFX banks (full VFX_PALETTES) vs sprite/cutscene banks (sprite+flash palettes)
    b_spr_pals = set(hd_sprites.BATTLE_SPR_PALETTES)
    o_spr_pals = set(hd_sprites.OVERWORLD_SPR_PALETTES)
    spr_vfx_pals = [
        (0x0F, 0x20, 0x28, 0x28), (0x0F, 0x20, 0x25, 0x21), (0x0F, 0x20, 0x0F, 0x20),
        (0x0F, 0x20, 0x20, 0x20), (0x0F, 0x30, 0x20, 0x20), (0x0F, 0x20, 0x28, 0x18),
        (0x0F, 0x37, 0x20, 0x26), (0x0F, 0x37, 0x22, 0x26), (0x0F, 0x28, 0x20, 0x26),
        (0x0F, 0x30, 0x28, 0x18), (0x0F, 0x17, 0x27, 0x38), (0x0F, 0x17, 0x27, 0x20),
        (0x0F, 0x15, 0x27, 0x38), (0x0F, 0x15, 0x3C, 0x20), (0x0F, 0x27, 0x38, 0x02),
        (0x0F, 0x17, 0x27, 0x02), (0x0F, 0x35, 0x25, 0x16), (0x0F, 0x3B, 0x2B, 0x1B),
        (0x0F, 0x21, 0x11, 0x20), (0x0F, 0x3C, 0x26, 0x17), (0x0F, 0x37, 0x27, 0x16),
        (0x0F, 0x38, 0x28, 0x18), (0x0F, 0x2C, 0x1C, 0x3C), (0x0F, 0x20, 0x10, 0x00),
    ]
    spr_all_pals = list(dict.fromkeys(list(hd_sprites.BATTLE_SPR_PALETTES) + spr_vfx_pals))

    def _gather(ranges):
        res = {}
        for start, end, add_flip in ranges:
            for off in range(start, end, 16):
                t16 = rom[off : off + 16]
                if any(t16):
                    res.setdefault(t16, True)
                    if add_flip:
                        ft16 = hd_common.hflip_tile_2bpp(t16)
                        if any(ft16):
                            res.setdefault(ft16, True)
        return res

    core_tiles = _gather([
        (0x1E000, 0x20000, False),  # Bank 0x0F: Battle VFX / particles
        (0x3F800, 0x3FA00, True),   # Bank 0x1E $B800: Battle HUD, HP bars, target cursor
        (0x43800, 0x44000, True),   # Bank 0x21 $B800: Fire, Water, Rock, Thunder, Wind, Heal VFX
    ])
    spr_bank_tiles = _gather([
        (0x16000, 0x18000, True),   # Bank 0x0B: Battle sprites / OAM
        (0x43400, 0x43800, True),   # Bank 0x21 $B400: Cutscene sprites
        (0x3F400, 0x3F800, True),   # Bank 0x1E $B400: Cutscene sprites
        (0x5F800, 0x60000, True),   # Bank 0x2E $B800: Opening/Ending sprites
    ])

    seen_pairs = set()
    pairs = []
    for t16 in core_tiles:
        for p4 in VFX_PALETTES:
            if (t16, p4) not in seen_pairs:
                seen_pairs.add((t16, p4))
                pairs.append((t16, p4))
    for t16 in spr_bank_tiles:
        for p4 in spr_all_pals:
            if (t16, p4) not in seen_pairs:
                seen_pairs.add((t16, p4))
                pairs.append((t16, p4))

    # Also cover $A300 VFX tiles in 0x18000..0x1DFFF for sprite/flash palettes not covered by hd_sprites.py
    for t16, tp in _extract_a300_extra_vfx_tiles(rom).items():
        covered = b_spr_pals if tp < 0x1C000 else (o_spr_pals if tp < 0x1D400 else set())
        for p4 in spr_all_pals:
            if p4 not in covered and (t16, p4) not in seen_pairs:
                seen_pairs.add((t16, p4))
                pairs.append((t16, p4))
    tiles = {t for t, _ in pairs}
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
            hd32 = tile_cache.get((t16, p4))
            if hd32 is None:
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
