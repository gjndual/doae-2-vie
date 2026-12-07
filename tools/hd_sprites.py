#!/usr/bin/env python3
"""Generate 4x (64x64) 16-bit Pixel HD Battle & Overworld Sprites for DoaE II.

Battle Sprites:
  143 descriptors in Bank 0x32 $BA00/$BA90 (PRG 0x67A00) pointing to 6 frames
  of 4 column-major 8x8 tiles ([TL, BL, TR, BR] = 0x40B) in 8KB Banks 0x06..0x0D.
Overworld Sprites:
  80 sequential 16x16 sprites (320 tiles = [TL, BL, TR, BR]) in Bank 0x0E $8000..$93FF.
"""

from collections import defaultdict
from pathlib import Path

import hd_common

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"

# Active Sprite palettes (transparent color 0 = 0x0F + 3 colors)
BATTLE_SPR_PALETTES = [
    (0x0F, 0x30, 0x36, 0x15),  # Shu Red/White hero
    (0x0F, 0x27, 0x36, 0x01),  # Wei Blue hero
    (0x0F, 0x2B, 0x36, 0x07),  # Wu / Forest Green
    (0x0F, 0x27, 0x36, 0x0F),  # Brown/Black overworld NPCs (pal 3)
    (0x0F, 0x20, 0x26, 0x21),  # Imperial Red/Blue
    (0x0F, 0x12, 0x37, 0x20),  # Battle Blue/Skin/White
    (0x0F, 0x12, 0x37, 0x26),  # Battle Blue/Skin/Red
    (0x0F, 0x20, 0x37, 0x26),  # Portrait / Standard Red
    (0x0F, 0x20, 0x21, 0x01),  # Dark Blue armor
    (0x0F, 0x18, 0x37, 0x26),  # Ochre/Brown skin
    (0x0F, 0x00, 0x10, 0x20),  # Grey/Silver steel
    (0x0F, 0x28, 0x37, 0x26),  # Yellow/Gold Yellow Scarves
    (0x0F, 0x16, 0x27, 0x38),  # Battle Fire/Torch/Soldier (pal[160..168], $AD51)
    (0x0F, 0x02, 0x21, 0x20),  # Battle Navy/Water (pal[170])
    (0x0F, 0x17, 0x28, 0x38),  # Battle Straw/Gold (pal[171])
    (0x0F, 0x27, 0x38, 0x20),  # Battle Gold/White (pal[172])
]

OVERWORLD_SPR_PALETTES = [
    (0x0F, 0x30, 0x36, 0x15),  # Liu Bei Red/White
    (0x0F, 0x27, 0x36, 0x01),  # Wei Blue
    (0x0F, 0x2B, 0x36, 0x07),  # Wu Green
    (0x0F, 0x27, 0x36, 0x0F),  # Brown/Black NPC
    (0x0F, 0x20, 0x26, 0x21),  # Townspeople / King
    (0x0F, 0x17, 0x28, 0x38),  # Straw / Yellow Scarves
    (0x0F, 0x02, 0x21, 0x20),  # Navy / Water Sailor
    (0x0F, 0x16, 0x27, 0x38),  # Torch / Fire / Soldier
    (0x0F, 0x00, 0x10, 0x20),  # Wind / Rock / Smoke VFX (pal[169])
    (0x0F, 0x27, 0x38, 0x20),  # Gold / White VFX (pal[172])
    (0x0F, 0x20, 0x37, 0x26),  # Red / Cream VFX (pal[193])
    (0x0F, 0x20, 0x21, 0x01),  # Blue Accent VFX
]


def _decode_colmajor_16x16(tiles_4: list) -> list:
    """Combine 4 column-major 8x8 tiles [TL, BL, TR, BR] into 16x16 color-index matrix."""
    tl = hd_common.decode_tile_2bpp(tiles_4[0])
    bl = hd_common.decode_tile_2bpp(tiles_4[1])
    tr = hd_common.decode_tile_2bpp(tiles_4[2])
    br = hd_common.decode_tile_2bpp(tiles_4[3])
    grid = []
    for y in range(8):
        grid.append(tl[y] + tr[y])
    for y in range(8):
        grid.append(bl[y] + br[y])
    return grid


def _hflip_colmajor_4(tiles_4: list) -> list:
    """Mirror 16x16 col-major sprite [TL, BL, TR, BR] -> [hflip(TR), hflip(BR), hflip(TL), hflip(BL)]."""
    return [
        hd_common.hflip_tile_2bpp(tiles_4[2]),
        hd_common.hflip_tile_2bpp(tiles_4[3]),
        hd_common.hflip_tile_2bpp(tiles_4[0]),
        hd_common.hflip_tile_2bpp(tiles_4[1]),
    ]


def _extract_battle_frames(rom: bytes) -> list:
    """Extract all unique 4-tile frames referenced by the 143 battle sprite descriptors."""
    seen = {}
    for did in range(143):
        addr = rom[0x67A00 + did] | (rom[0x67A90 + did] << 8)
        off = 0x64000 + (addr - 0x8000)
        desc = rom[off : off + 7]
        bank8k = ((desc[0] & 0x70) >> 3) + 0x06
        bank_prg = bank8k * 0x2000
        for fidx in range(6):
            fid = desc[1 + fidx]
            foff = bank_prg + fid * 0x40
            if foff + 0x40 > len(rom):
                continue
            t4 = [rom[foff + k * 16 : foff + (k + 1) * 16] for k in range(4)]
            if not any(any(x) for x in t4):
                continue
            sig = b"".join(t4)
            if sig not in seen:
                seen[sig] = t4
            # Also include mirrored frame for facing left vs right in battle
            ft4 = _hflip_colmajor_4(t4)
            fsig = b"".join(ft4)
            if fsig not in seen:
                seen[fsig] = ft4
    # Also include 16x16 col-major battle frames in Banks 0x0C..0x0D (0x18000..0x1BFFF)
    for foff in range(0x18000, 0x1C000, 0x40):
        t4 = [rom[foff + k * 16 : foff + (k + 1) * 16] for k in range(4)]
        if not any(any(x) for x in t4):
            continue
        sig = b"".join(t4)
        if sig not in seen:
            seen[sig] = t4
        ft4 = _hflip_colmajor_4(t4)
        fsig = b"".join(ft4)
        if fsig not in seen:
            seen[fsig] = ft4
    return list(seen.values())


def _extract_overworld_frames(rom: bytes) -> list:
    """Extract 80 16x16 column-major sprites from Bank 0x0E $8000..$93FF."""
    seen = {}
    base = 0x1C000
    for sid in range(80):
        off = base + sid * 0x40
        t4 = [rom[off + k * 16 : off + (k + 1) * 16] for k in range(4)]
        if not any(any(x) for x in t4):
            continue
        sig = b"".join(t4)
        if sig not in seen:
            seen[sig] = t4
        ft4 = _hflip_colmajor_4(t4)
        fsig = b"".join(ft4)
        if fsig not in seen:
            seen[fsig] = ft4
    return list(seen.values())


def _build_sprite_sheets(out_dir: Path, frames_with_pals: list, prefix: str, imgs: list, conds: list, tile_specs: list):
    """Upscale (t4, pal) frames into 1920x1920 (30x30 frames of 64x64) 16-bit Pixel HD PNG sheets.
    Each frame's 4 tiles sit inside its 64x64 cell at:
      TL: (bx+0, by+0), BL: (bx+0, by+32), TR: (bx+32, by+0), BR: (bx+32, by+32).
    """
    sheet_cols = 30
    sheet_rows = 30
    per_sheet = sheet_cols * sheet_rows  # 900 frames per 1920x1920 sheet
    png_jobs = []
    frame_locs = []  # parallel to frames_with_pals -> (sheet_name, bx, by)

    grid16_cache = {}
    xbr_cache = {}

    for s_start in range(0, len(frames_with_pals), per_sheet):
        batch = frames_with_pals[s_start : s_start + per_sheet]
        sheet_name = f"{prefix}_{s_start // per_sheet}.png"
        imgs.append(sheet_name)
        rows_needed = (len(batch) + sheet_cols - 1) // sheet_cols
        cols_needed = sheet_cols if len(batch) >= sheet_cols else len(batch)
        sw = cols_needed * 64
        sh = rows_needed * 64
        canvas = [[(0, 0, 0, 0)] * sw for _ in range(sh)]
        for i, (t4, pal) in enumerate(batch):
            bx = (i % sheet_cols) * 64
            by = (i // sheet_cols) * 64
            frame_locs.append((sheet_name, bx, by))
            sig = b"".join(t4)
            grid16 = grid16_cache.get(sig)
            if grid16 is None:
                grid16 = _decode_colmajor_16x16(t4)
                grid16_cache[sig] = grid16
            xkey = (sig, pal)
            g64 = xbr_cache.get(xkey)
            if g64 is None:
                g64 = hd_common.xbr4x_index_grid(grid16, pal, transparent_zero=True)
                xbr_cache[xkey] = g64
            hd64 = hd_common.shade_sprite_ramps_64(g64, pal)
            for yy in range(64):
                canvas[by + yy][bx : bx + 64] = hd64[yy]
        png_jobs.append((out_dir / sheet_name, sw, sh, hd_common.pack_rgba_grid_to_bgra(canvas)))

    hd_common.save_rgba_pngs_ps(png_jobs)

    # Disambiguate shared tiles across frames for the same palette using tileNearby within 16x16 cell
    # Offsets of [TL, BL, TR, BR] in NES pixel coords: (0,0), (0,8), (8,0), (8,8)
    slot_xy = [(0, 0), (0, 8), (8, 0), (8, 8)]
    occ = defaultdict(list)  # (tile_hex, pal_hex) -> [(fidx, slot_k)]
    pal_hexs = []
    t_hexs_all = []
    for fidx, (t4, pal) in enumerate(frames_with_pals):
        # Mesen 2.x OAM sprite PaletteColors uses 0xFF for transparent color index 0
        p_hex = "FF" + "".join(f"{b:02X}" for b in pal[1:])
        pal_hexs.append(p_hex)
        thexs = [t.hex().upper() for t in t4]
        t_hexs_all.append(thexs)
        for sk in range(4):
            if any(c != "0" for c in thexs[sk]):
                occ[(thexs[sk], p_hex)].append((fidx, sk))

    emitted_conds = set()
    cond_specs = []
    fallback_specs = []
    uncond_specs = []
    fallback_seen = set()

    for fidx, (t4, pal) in enumerate(frames_with_pals):
        sh, bx, by = frame_locs[fidx]
        p_hex = pal_hexs[fidx]
        thexs = t_hexs_all[fidx]
        for sk in range(4):
            th = thexs[sk]
            if not any(c != "0" for c in th):
                continue
            sx, sy = slot_xy[sk]
            px, py = bx + sx * 4, by + sy * 4
            confs = [x for x in occ[(th, p_hex)] if x[0] != fidx]
            if not confs:
                uncond_specs.append(("", sh, th, p_hex, px, py))
                continue
            nbr = None
            for nk in range(4):
                if nk == sk:
                    continue
                nth = thexs[nk]
                if not any(c != "0" for c in nth):
                    continue
                dx = slot_xy[nk][0] - sx
                dy = slot_xy[nk][1] - sy
                ok = True
                for cf_idx, cf_sk in confs:
                    csx, csy = slot_xy[cf_sk]
                    tnx, tny = csx + dx, csy + dy
                    for m_k, (mx, my) in enumerate(slot_xy):
                        if mx == tnx and my == tny and t_hexs_all[cf_idx][m_k] == nth:
                            ok = False
                            break
                    if not ok:
                        break
                if ok:
                    nbr = (dx, dy, nth)
                    break
            if nbr:
                dx, dy, nth = nbr
                cname = f"{prefix}_{fidx}_{sk}_{p_hex}"
                if cname not in emitted_conds:
                    emitted_conds.add(cname)
                    conds.append(f"<condition>{cname},spriteNearby,{dx},{dy},{nth},{p_hex}")
                cond_specs.append((f"[{cname}]", sh, th, p_hex, px, py))
                if (th, p_hex) not in fallback_seen:
                    fallback_seen.add((th, p_hex))
                    fallback_specs.append(("", sh, th, p_hex, px, py))
            else:
                uncond_specs.append(("", sh, th, p_hex, px, py))

    tile_specs.extend(cond_specs)
    tile_specs.extend(fallback_specs)
    tile_specs.extend(uncond_specs)


def generate_sprites(out_dir: Path) -> dict:
    rom = ORIG_ROM.read_bytes()[16:]
    b_frames = _extract_battle_frames(rom)
    o_frames = _extract_overworld_frames(rom)

    # Deduplicate (frame, pal) pairs
    b_jobs = [(f, pal) for f in b_frames for pal in BATTLE_SPR_PALETTES]
    o_jobs = [(f, pal) for f in o_frames for pal in OVERWORLD_SPR_PALETTES]

    imgs, conds, tile_specs = [], [], []
    _build_sprite_sheets(out_dir, b_jobs, "sprites_battle", imgs, conds, tile_specs)
    _build_sprite_sheets(out_dir, o_jobs, "sprites_overworld", imgs, conds, tile_specs)
    print(f"HD Sprites: {len(b_frames)} battle + {len(o_frames)} overworld unique frames -> {len(imgs)} sheets, {len(tile_specs)} rules")
    return {"imgs": imgs, "conditions": conds, "tile_specs": tile_specs}
