#!/usr/bin/env python3
"""Generate 4x (32x32) 16-bit Pixel HD Background Scenery Tilesets & Battlegrounds for DoaE II.

Uses exact ROM mappings from Bank 26 ($B760 -> tileset, $B820/$B900 -> BG Palettes 0..3)
across all 160 maps, plus the 25 Battleground BG sets (Bank 0x18 + pal[194..218]).
"""

from pathlib import Path

import hd_common

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"


def _collect_bg_pairs(rom: bytes) -> list:
    """Return sorted unique list of (tile_bytes_16, pal_tuple_4) for all active maps & battlegrounds."""
    b26 = rom[0x68000:0x6C000]
    pairs = set()

    # 1. All 160 Map entries in Bank 26 ($B760 -> tileset 0..23, $B820/$B900 -> 4 BG palettes)
    ts_pals = set()
    mode3_ts_pals = set()
    for mid in range(160):
        ts = b26[0x3760 + mid] & 0x1F
        if ts >= 24:
            continue
        addr = b26[0x3820 + mid] | (b26[0x3900 + mid] << 8)
        if not (0xB900 <= addr < 0xBFC0):
            continue
        off = addr - 0x8000
        end = b26.find(0xFF, off)
        d = b26[off:end]
        if len(d) < 16 or d[0] not in (0, 1):
            continue
        pals4 = []
        if d[0] == 1:
            pals4.append((0x0F, d[1], d[2], d[3]))
            pos = 4
        else:
            pos = 1
        while pos + 4 <= len(d) and len(pals4) < 4:
            pals4.append((0x0F, d[pos + 1], d[pos + 2], d[pos + 3]))
            pos += 4
        for p4 in pals4:
            ts_pals.add((ts, p4))

        # Map animation modes from Bank 20 $92BF (0x512BF)
        b_anim = rom[0x512BF + (mid >> 1)]
        anim_mode = (b_anim & 0x0F) if (mid & 1) else (b_anim >> 4)
        if anim_mode == 1 and len(pals4) >= 2:
            # $91D7: Overworld / map water BG Pal 1 cycling ($03E5/$03E6)
            c3 = pals4[1][3]
            ts_pals.add((ts, (0x0F, 0x00, 0x21, c3)))
            ts_pals.add((ts, (0x0F, 0x21, 0x11, c3)))
        elif anim_mode == 2 and len(pals4) >= 3:
            # $91EF: Castle/interior BG Pal 2 cycling ($03EA/$03EB)
            c1 = pals4[2][1]
            ts_pals.add((ts, (0x0F, c1, 0x15, 0x27)))
            ts_pals.add((ts, (0x0F, c1, 0x27, 0x15)))
        elif anim_mode == 3:
            # $9207: Town/Castle animated water tiles $FC..$FF (16 rotation steps)
            for p4 in pals4:
                mode3_ts_pals.add((ts, p4))
        elif anim_mode == 4:
            # $9271: Waterfall BG Pal 2 cycling ($03E9..$03EB)
            ts_pals.add((ts, (0x0F, 0x20, 0x2C, 0x1C)))
            ts_pals.add((ts, (0x0F, 0x2C, 0x1C, 0x20)))
            ts_pals.add((ts, (0x0F, 0x1C, 0x20, 0x2C)))
        elif anim_mode == 5 and len(pals4) >= 1:
            # $9292: Fire/lava BG Pal 0 & 1 cycling
            ts_pals.add((ts, (0x0F, pals4[0][1], 0x16, 0x26)))
            ts_pals.add((ts, (0x0F, 0x06, 0x16, 0x27)))
            ts_pals.add((ts, (0x0F, 0x16, 0x27, 0x06)))
            ts_pals.add((ts, (0x0F, 0x27, 0x06, 0x16)))

        # Bank 31 $E489: mid==5 cycles BG Pal 1 through 06/16/27
        if mid == 5:
            ts_pals.add((ts, (0x0F, 0x06, 0x16, 0x27)))
            ts_pals.add((ts, (0x0F, 0x16, 0x27, 0x06)))
            ts_pals.add((ts, (0x0F, 0x27, 0x06, 0x16)))

    for ts, p4 in sorted(ts_pals):
        ts_off = 0x20000 + ts * 0x800
        for tid in range(128):
            t16 = rom[ts_off + tid * 16 : ts_off + (tid + 1) * 16]
            # Skip all-zero blank tiles so black space stays black
            if any(t16):
                pairs.add((t16, p4))

    # Runtime rotated water tiles (CHR-RAM $1FC8/$1FD8/$1FE8/$1FF8 = tiles 0x7C..0x7F plane 1)
    wave_p1 = rom[0x51312:0x5131A]
    wave_p2 = rom[0x5131A:0x51322]
    for ts, p4 in sorted(mode3_ts_pals):
        ts_off = 0x20000 + ts * 0x800
        for a7 in range(16):
            p1_rot = bytearray(8)
            p2_rot = bytearray(8)
            for y in range(8):
                w = (wave_p2[y] << 8) | wave_p1[y]
                for _ in range(a7):
                    w = (w >> 1) | ((w & 1) << 15)
                p1_rot[y] = w & 0xFF
                p2_rot[y] = (w >> 8) & 0xFF
            for tid, prot in ((0x7C, p1_rot), (0x7D, p2_rot), (0x7E, p1_rot), (0x7F, p2_rot)):
                t_orig = rom[ts_off + tid * 16 : ts_off + (tid + 1) * 16]
                t_rt = t_orig[:8] + bytes(prot)
                if any(t_rt):
                    pairs.add((t_rt, p4))

    # 2. Battleground Arenas (Bank 0x18 $8000..$BFFF, loaded via $DFCA -> 54 tiles per arena)
    # ROM $DFDF uses ADC #$C4 -> pal[196 + aidx] for 23 arenas (aidx 0..22), plus pal[193] BG0/2/3
    lo_tbl = rom[0x7DFEF : 0x7DFEF + 23]
    hi_tbl = rom[0x7E006 : 0x7E006 + 23]
    battle_shared_bg_pals = [
        (0x0F, 0x20, 0x37, 0x26),  # pal[193] BG0
        (0x0F, 0x20, 0x25, 0x21),  # pal[193] BG2
        (0x0F, 0x20, 0x28, 0x28),  # pal[193] BG3
    ]
    for aidx in range(23):
        addr = lo_tbl[aidx] | (hi_tbl[aidx] << 8)
        if addr < 0x8000 or addr >= 0xC000:
            continue
        bg_off = 0x30000 + (addr - 0x8000)
        p_idx = 196 + aidx
        paddr = b26[0x3820 + p_idx] | (b26[0x3900 + p_idx] << 8)
        if not (0xB900 <= paddr < 0xBFC0):
            continue
        poff = paddr - 0x8000
        pd = b26[poff : b26.find(0xFF, poff)]
        if len(pd) >= 4:
            arena_pals = [(0x0F, pd[1], pd[2], pd[3])] + battle_shared_bg_pals
            for k in range(54):
                if bg_off + (k + 1) * 16 <= 0x34000:
                    t16 = rom[bg_off + k * 16 : bg_off + (k + 1) * 16]
                    if any(t16):
                        for p4 in arena_pals:
                            pairs.add((t16, p4))

    # 3. Title/Intro/Palace BG Tiles (Bank 0x1A = 0x34000..0x37FFF with pal[183,187,192,219]/Title pals)
    extra_bg_pals = [
        (0x0F, 0x20, 0x0F, 0x20),
        (0x0F, 0x27, 0x15, 0x20),
        (0x0F, 0x2C, 0x1C, 0x20),
        (0x0F, 0x06, 0x16, 0x27),
        (0x0F, 0x27, 0x38, 0x02),
        (0x0F, 0x17, 0x27, 0x02),
        (0x0F, 0x20, 0x32, 0x22),
        (0x0F, 0x00, 0x10, 0x20),
        (0x0F, 0x17, 0x2C, 0x20),
        (0x0F, 0x15, 0x27, 0x38),
        (0x0F, 0x27, 0x37, 0x2C),
        (0x0F, 0x37, 0x27, 0x2C),
    ]
    for off in range(0x34000, 0x38000, 16):
        t16 = rom[off : off + 16]
        if any(t16):
            for p4 in extra_bg_pals:
                pairs.add((t16, p4))

    return sorted(pairs, key=lambda x: (x[1], x[0]))


def generate_bg(out_dir: Path) -> dict:
    rom = ORIG_ROM.read_bytes()[16:]
    pairs = _collect_bg_pairs(rom)

    # Pack 60 x 60 tiles per sheet (1920 x 1920 px max, 3600 tiles per PNG)
    sheet_cols = 60
    sheet_rows = 60
    per_sheet = sheet_cols * sheet_rows
    imgs = []
    tile_specs = []
    png_jobs = []

    for s_start in range(0, len(pairs), per_sheet):
        batch = pairs[s_start : s_start + per_sheet]
        sheet_name = f"bg_{s_start // per_sheet}.png"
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
            hd32 = hd_common.upscale4x_tile_rgba(grid8, p4, transparent_zero=False, bevel=False)
            for yy in range(32):
                canvas[py + yy][px : px + 32] = hd32[yy]
            p_hex = "".join(f"{b:02X}" for b in p4)
            tile_specs.append(("", sheet_name, t16.hex().upper(), p_hex, px, py))
        png_jobs.append((out_dir / sheet_name, sw, sh, hd_common.pack_rgba_grid_to_bgra(canvas)))

    hd_common.save_rgba_pngs_ps(png_jobs)
    print(f"HD BG Scenery: {len(pairs)} unique (tile, pal) pairs -> {len(imgs)} sheets")
    return {"imgs": imgs, "conditions": [], "tile_specs": tile_specs}
