#!/usr/bin/env python3
"""Generate 4x (192x192) RTK XI Portrait HD sheets + tileNearby rules for DoaE II.

Each DoaE II portrait is 6 rows x 6 cols = 36 tiles (48x48 px -> 192x192 HD).
Officer bytes 14..19 specify 6 piece IDs (each 0x60 bytes = 6 tiles) and bytes
20..21 specify 2-bit bank indices (Banks 0..3).
Both unflipped ($7A != 0) and horizontally flipped ($7A == 0) orientations are generated.
"""

import json
import re
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

import hd_common

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"
DATA_DIR = ROOT / "data"
RTK11_DIR = Path(r"F:\viethoa-nes\Destiny of an Emperor\data\portraits_rtk11")

# Active BG palettes used for DoaE II Portraits (BG Pal 3 / BG Pal 0..1 variants in ROM)
PORTRAIT_PALETTES = [
    "0F203726",  # Status screen & Battle portrait (pal[192], pal[173], pal[177])
    "0F202821",  # Overworld talk (pal[12])
    "0F200029",  # Intro/Overworld variant (pal[0])
    "0F202717",  # Town/Castle variant (pal[11], pal[197])
    "0F201000",  # Interior grey variant (pal[2], pal[21])
    "0F202621",  # Dark/Red accent variant
    "0F372716",  # Warlord skin variant
]


def _norm_name(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def load_rtk11_mapping():
    idx = json.loads((RTK11_DIR / "index.json").read_text(encoding="utf-8"))
    by_name = {}
    created_pool = []
    for item in idx:
        if item["slug"].startswith("Created"):
            created_pool.append(RTK11_DIR / item["file"])
            continue
        p = RTK11_DIR / item["file"]
        for n in item.get("names", []):
            by_name[_norm_name(n)] = p
        sl = re.sub(r"^\d+-|_[AB]$|2$", "", item["slug"])
        by_name.setdefault(_norm_name(sl), p)
    created_pool.sort()
    return by_name, created_pool


def extract_unique_portraits(rom: bytes):
    """Extract all non-empty unique 6x6 tile portraits from officers.json."""
    offs = json.loads((DATA_DIR / "officers.json").read_text(encoding="utf-8"))
    by_sig = {}
    masks = [0xC0, 0x30, 0x0C, 0x03, 0xC0, 0x30]
    shrs = [6, 4, 2, 0, 6, 4]

    for o in offs:
        b = bytes.fromhex(o["stats_hex"])
        pieces = tuple(b[14:20])
        banks = tuple(((b[20 if r < 4 else 21] & masks[r]) >> shrs[r]) for r in range(6))
        sig = (pieces, banks)
        if sig not in by_sig:
            grid = []
            has_pixels = False
            for r in range(6):
                off = banks[r] * 0x4000 + pieces[r] * 0x60
                row_tiles = []
                for c in range(6):
                    t = rom[off + c * 16 : off + (c + 1) * 16]
                    if any(t):
                        has_pixels = True
                    row_tiles.append(t.hex().upper())
                grid.append(row_tiles)
            if has_pixels:
                by_sig[sig] = {"sig": sig, "grid": grid, "officers": []}
        if sig in by_sig:
            by_sig[sig]["officers"].append(o)

    return list(by_sig.values())


def flip_grid_horiz(grid):
    """Mirror a 6x6 tile-hex grid horizontally (reverses columns & flips each 2bpp tile)."""
    out = []
    for r in range(6):
        row = []
        for c in range(5, -1, -1):
            t_bytes = bytes.fromhex(grid[r][c])
            row.append(hd_common.hflip_tile_2bpp(t_bytes).hex().upper())
        out.append(row)
    return out


def match_portraits_to_jpgs(portraits: list):
    by_name, created_pool = load_rtk11_mapping()
    for pidx, p in enumerate(portraits):
        jpg = None
        for o in p["officers"]:
            k = _norm_name(o["en"])
            if k in by_name:
                jpg = by_name[k]
                break
        if jpg is None:
            # Deterministic generic male RTK XI portrait from Created pool
            jpg = created_pool[pidx % len(created_pool)]
        p["jpg"] = jpg


def render_portrait_sheets_ps(out_dir: Path, portraits: list, flipped: bool):
    """Pack up to 16 portraits (4x4 cells of 192x192 -> 768x768) per PNG sheet via GDI+."""
    prefix = "portraits_flip" if flipped else "portraits"
    cols_per_sheet = 4
    per_sheet = 16
    jobs = []
    sheet_map = {}  # pidx -> (sheet_name, px_x, px_y)

    for s_idx in range(0, len(portraits), per_sheet):
        batch = portraits[s_idx : s_idx + per_sheet]
        sheet_name = f"{prefix}_{s_idx // per_sheet}.png"
        items = []
        for i, p in enumerate(batch):
            gx = (i % cols_per_sheet) * 192
            gy = (i // cols_per_sheet) * 192
            sheet_map[s_idx + i] = (sheet_name, gx, gy)
            items.append((str(p["jpg"]), gx, gy))
        jobs.append((str(out_dir / sheet_name), items))

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        ps = [
            "Add-Type -AssemblyName System.Drawing",
            f"$flip = {'$true' if flipped else '$false'}",
        ]
        for sheet_path, items in jobs:
            sp_s = sheet_path.replace("'", "''")
            ps.append("$canvas = New-Object System.Drawing.Bitmap(768, 768, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)")
            ps.append("$g = [System.Drawing.Graphics]::FromImage($canvas)")
            ps.append("$g.Clear([System.Drawing.Color]::Transparent)")
            ps.append("$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic")
            ps.append("$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality")
            ps.append("$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality")
            for jpg_s, gx, gy in items:
                js = jpg_s.replace("'", "''")
                ps.append(f"$src = [System.Drawing.Image]::FromFile('{js}')")
                ps.append("if ($flip) { $src.RotateFlip([System.Drawing.RotateFlipType]::RotateNoneFlipX) }")
                ps.append(f"$g.DrawImage($src, {gx}, {gy}, 192, 192)")
                ps.append("$src.Dispose()")
            ps.append("$g.Dispose()")
            ps.append(f"$canvas.Save('{sp_s}', [System.Drawing.Imaging.ImageFormat]::Png)")
            ps.append("$canvas.Dispose()")
        ps_file = td_p / "build_portraits.ps1"
        ps_file.write_text("\n".join(ps), encoding="utf-8")
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file)],
            check=True,
        )
    return sheet_map


def _emit_portrait_rules(norm_grids, norm_map, flip_grids, flip_map, cond_lines: list, tile_specs: list, imgs: list):
    """Emit Mesen HD tile rules for both normal and flipped portraits using a unified conflict table."""
    orientations = [
        ("pn", norm_grids, norm_map),
        ("pf", flip_grids, flip_map),
    ]
    for _, _, smap in orientations:
        for sh in sorted({v[0] for v in smap.values()}):
            imgs.append(sh)

    ZERO_TILE = "0" * 32
    SOLID_TILE = "FFFFFFFFFFFFFFFF0000000000000000"

    # Unified list of all grids across both orientations so a tile unique in one
    # orientation is never emitted unconditionally if it also appears in the other.
    all_entries = []  # (tag_prefix, pidx, grid, sheet_map)
    for tag_prefix, grids, smap in orientations:
        for pidx, g in enumerate(grids):
            all_entries.append((tag_prefix, pidx, g, smap))

    all_grids = [e[2] for e in all_entries]
    occ = defaultdict(list)
    for gidx, g in enumerate(all_grids):
        for r in range(6):
            for c in range(6):
                th = g[r][c]
                if th != ZERO_TILE:
                    occ[th].append((gidx, r, c))

    emitted_conds = set()

    # Deterministic neighbor search order: orthogonal & nearby offsets first
    nbr_offsets = []
    for dist in range(1, 11):
        for dr in range(-5, 6):
            for dc in range(-5, 6):
                if (dr != 0 or dc != 0) and (abs(dr) + abs(dc) == dist):
                    nbr_offsets.append((dr, dc))

    missing_count = 0
    for gidx, (tag_prefix, pidx, g, smap) in enumerate(all_entries):
        sh, bx, by = smap[pidx]
        for r in range(6):
            for c in range(6):
                th = g[r][c]
                if th == ZERO_TILE:
                    continue
                px, py = bx + c * 32, by + r * 32
                conflicts = [x for x in occ[th] if x[0] != gidx]
                if not conflicts:
                    for pal in PORTRAIT_PALETTES:
                        tile_specs.append(("", sh, th, pal, px, py))
                    continue

                # Collect candidate neighbors across the full 6x6 portrait grid
                valid_singles = []
                solid_singles = []
                chosen_nbr = None
                for dr, dc in nbr_offsets:
                    nr, nc = r + dr, c + dc
                    if not (0 <= nr < 6 and 0 <= nc < 6):
                        continue
                    nth = g[nr][nc]
                    if nth == ZERO_TILE:
                        continue
                    rem = {
                        (ogidx, orr, occ_c)
                        for (ogidx, orr, occ_c) in conflicts
                        if 0 <= orr + dr < 6 and 0 <= occ_c + dc < 6 and all_grids[ogidx][orr + dr][occ_c + dc] == nth
                    }
                    if not rem:
                        if nth != SOLID_TILE:
                            chosen_nbr = [(dr, dc, nth)]
                            break
                        if not solid_singles:
                            solid_singles.append((dr, dc, nth, rem))
                        continue
                    if len(rem) < len(conflicts):
                        entry = (dr, dc, nth, rem)
                        if nth == SOLID_TILE:
                            solid_singles.append(entry)
                        else:
                            valid_singles.append(entry)

                if chosen_nbr is None and solid_singles and not solid_singles[0][3]:
                    d0, c0, t0, _ = solid_singles[0]
                    chosen_nbr = [(d0, c0, t0)]

                candidates = valid_singles + solid_singles
                if chosen_nbr is None:
                    # Try pair of distinguishing neighbors (prefer fewest remaining conflicts)
                    ordered = sorted(candidates, key=lambda x: (x[2] == SOLID_TILE, len(x[3])))
                    for i1 in range(len(ordered)):
                        d1, c1, t1, rem1 = ordered[i1]
                        for i2 in range(i1 + 1, len(ordered)):
                            d2, c2, t2, rem2 = ordered[i2]
                            if not (rem1 & rem2):
                                chosen_nbr = [(d1, c1, t1), (d2, c2, t2)]
                                break
                        if chosen_nbr is not None:
                            break

                if chosen_nbr is None:
                    # Try triple of distinguishing neighbors for deeply shared bottom/edge rows
                    ordered = sorted(candidates, key=lambda x: (x[2] == SOLID_TILE, len(x[3])))
                    for i1 in range(min(24, len(ordered))):
                        d1, c1, t1, rem1 = ordered[i1]
                        for i2 in range(i1 + 1, len(ordered)):
                            d2, c2, t2, rem2 = ordered[i2]
                            rem12 = rem1 & rem2
                            if len(rem12) == len(rem1):
                                continue
                            for i3 in range(i2 + 1, len(ordered)):
                                d3, c3, t3, rem3 = ordered[i3]
                                if not (rem12 & rem3):
                                    chosen_nbr = [(d1, c1, t1), (d2, c2, t2), (d3, c3, t3)]
                                    break
                            if chosen_nbr is not None:
                                break
                        if chosen_nbr is not None:
                            break

                if chosen_nbr:
                    for pal in PORTRAIT_PALETTES:
                        cnames = []
                        for k_i, (dr, dc, nth) in enumerate(chosen_nbr):
                            cname = f"{tag_prefix}_{pidx}_{r}_{c}_{k_i}_{pal}"
                            if cname not in emitted_conds:
                                emitted_conds.add(cname)
                                cond_lines.append(f"<condition>{cname},tileNearby,{dc * 8},{dr * 8},{nth},{pal}")
                            cnames.append(cname)
                        prefix_cond = "[" + "&".join(cnames) + "]"
                        tile_specs.append((prefix_cond, sh, th, pal, px, py))
                else:
                    missing_count += 1

    if missing_count:
        print(f"WARNING: {missing_count} portrait tile(s) could not be disambiguated!")


def generate_portraits(out_dir: Path) -> dict:
    rom = ORIG_ROM.read_bytes()[16:]
    portraits = extract_unique_portraits(rom)
    match_portraits_to_jpgs(portraits)

    # Render normal & flipped portrait sheets
    norm_grids = [p["grid"] for p in portraits]
    flip_grids = [flip_grid_horiz(p["grid"]) for p in portraits]
    norm_map = render_portrait_sheets_ps(out_dir, portraits, flipped=False)
    flip_map = render_portrait_sheets_ps(out_dir, portraits, flipped=True)

    imgs, conds, tile_specs = [], [], []
    _emit_portrait_rules(norm_grids, norm_map, flip_grids, flip_map, conds, tile_specs, imgs)
    print(f"HD Portraits: {len(portraits)} portraits -> {len(imgs)} sheets, {len(conds)} conditions, {len(tile_specs)} rules")
    return {"imgs": imgs, "conditions": conds, "tile_specs": tile_specs}
