#!/usr/bin/env python3
"""Shared utilities for 4x Mesen HD Pack generation (NO external Python image libs required):
- Standard 2C02 NES RGB palette
- 2bpp NES CHR tile decoding / horizontal mirroring
- Seam-free Scale2x / EPX 4x pixel-art upscaler with smooth 16-bit shading
- Fast bulk PNG exporter via PowerShell System.Drawing (GDI+)
"""

import subprocess
import tempfile
from pathlib import Path

# Standard 2C02 NES RGB palette (64 entries, matching Mesen default)
NES_PALETTE = [
    (0x66,0x66,0x66), (0x00,0x2A,0x88), (0x14,0x12,0xA7), (0x3B,0x00,0xA4),
    (0x5C,0x00,0x7E), (0x6E,0x00,0x40), (0x6C,0x06,0x00), (0x56,0x1D,0x00),
    (0x33,0x35,0x00), (0x0B,0x48,0x00), (0x00,0x52,0x00), (0x00,0x4F,0x08),
    (0x00,0x40,0x4D), (0x00,0x00,0x00), (0x00,0x00,0x00), (0x00,0x00,0x00),
    (0xAD,0xAD,0xAD), (0x15,0x5F,0xD9), (0x42,0x40,0xFF), (0x75,0x27,0xFE),
    (0xA0,0x1A,0xCC), (0xB7,0x1E,0x7B), (0xB5,0x31,0x20), (0x99,0x4E,0x00),
    (0x6B,0x6D,0x00), (0x38,0x87,0x00), (0x0C,0x93,0x00), (0x00,0x8F,0x32),
    (0x00,0x7C,0x8D), (0x00,0x00,0x00), (0x00,0x00,0x00), (0x00,0x00,0x00),
    (0xFF,0xFE,0xFF), (0x64,0xB0,0xFF), (0x92,0x90,0xFF), (0xC6,0x76,0xFF),
    (0xF3,0x6A,0xFF), (0xFE,0x6E,0xCC), (0xFE,0x81,0x70), (0xEA,0x9E,0x22),
    (0xBC,0xBE,0x00), (0x88,0xD8,0x00), (0x5C,0xE4,0x30), (0x45,0xE0,0x82),
    (0x48,0xCD,0xDE), (0x4F,0x4F,0x4F), (0x00,0x00,0x00), (0x00,0x00,0x00),
    (0xFF,0xFE,0xFF), (0xC0,0xDF,0xFF), (0xD3,0xD2,0xFF), (0xE8,0xC8,0xFF),
    (0xFB,0xC2,0xFF), (0xFE,0xC4,0xEA), (0xFE,0xCC,0xC5), (0xF7,0xD8,0xA5),
    (0xE4,0xE5,0x94), (0xCF,0xEF,0x96), (0xBD,0xF4,0xAB), (0xB3,0xF3,0xCC),
    (0xB5,0xEB,0xF2), (0xB8,0xB8,0xB8), (0x00,0x00,0x00), (0x00,0x00,0x00),
]


def nes_rgb(idx: int) -> tuple:
    return NES_PALETTE[idx & 0x3F]


def decode_tile_2bpp(b16: bytes) -> list:
    """Decode 16-byte 2bpp CHR tile into 8x8 grid of color indices (0..3)."""
    p0, p1 = b16[:8], b16[8:16]
    grid = []
    for y in range(8):
        row = []
        r0, r1 = p0[y], p1[y]
        for x in range(8):
            bit = 7 - x
            val = ((r0 >> bit) & 1) | (((r1 >> bit) & 1) << 1)
            row.append(val)
        grid.append(row)
    return grid


def hflip_tile_2bpp(b16: bytes) -> bytes:
    """Horizontally mirror a 16-byte 2bpp NES CHR tile."""
    out = bytearray(16)
    for i in range(16):
        v = b16[i]
        rev = 0
        for b in range(8):
            if (v >> b) & 1:
                rev |= 1 << (7 - b)
        out[i] = rev
    return bytes(out)


def tile_to_rgba(grid, pal_bytes: tuple, transparent_zero: bool = True) -> list:
    """Convert HxW index grid (0..3) to flat RGBA tuple grid using 4 NES palette bytes."""
    cols = [(0, 0, 0, 0) if (transparent_zero and i == 0) else (*nes_rgb(pal_bytes[i]), 255) for i in range(4)]
    return [[cols[v] for v in row] for row in grid]


def scale2x_rgba(img: list) -> list:
    """Apply EPX / Scale2x 2x pixel-art scaling to a 2D list of RGBA tuples."""
    h = len(img)
    w = len(img[0])
    out = [[(0, 0, 0, 0)] * (w * 2) for _ in range(h * 2)]
    for y in range(h):
        ym = max(0, y - 1)
        yp = min(h - 1, y + 1)
        for x in range(w):
            xm = max(0, x - 1)
            xp = min(w - 1, x + 1)
            P = img[y][x]
            A = img[ym][x]
            B = img[y][xp]
            C = img[y][xm]
            D = img[yp][x]
            P1 = A if (C == A and C != D and A != B) else P
            P2 = B if (A == B and A != C and B != D) else P
            P3 = C if (D == C and D != B and C != A) else P
            P4 = D if (B == D and B != A and D != C) else P
            out[2 * y][2 * x] = P1
            out[2 * y][2 * x + 1] = P2
            out[2 * y + 1][2 * x] = P3
            out[2 * y + 1][2 * x + 1] = P4
    return out


def shade_16bit(img4x: list) -> list:
    """Subtle 16-bit SNES/GBA inner bevel highlight/shadow pass on 4x pixel art."""
    h = len(img4x)
    w = len(img4x[0])
    out = [row[:] for row in img4x]
    for y in range(h):
        for x in range(w):
            r, g, b, a = img4x[y][x]
            if a == 0:
                continue
            top_trans = (y == 0) or (img4x[y - 1][x][3] == 0)
            bot_trans = (y == h - 1) or (img4x[y + 1][x][3] == 0)
            left_same = (x > 0 and img4x[y][x - 1] == (r, g, b, a))
            up_same = (y > 0 and img4x[y - 1][x] == (r, g, b, a))
            # Subtle top-left inner sheen and bottom edge grounding
            if not top_trans and not up_same and not left_same and (r + g + b) < 700:
                out[y][x] = (min(255, r + 14), min(255, g + 14), min(255, b + 12), a)
            elif bot_trans and (r + g + b) > 90:
                out[y][x] = (max(0, r - 20), max(0, g - 20), max(0, b - 18), a)
    return out


def _build_xbr_luts(pal_bytes: tuple, transparent_zero: bool, smooth: bool):
    """Build perceptual YUV distance & subpixel blend tables for a 4-color NES palette."""
    cols = tuple(
        (0, 0, 0, 0) if (transparent_zero and i == 0) else (*nes_rgb(pal_bytes[i]), 255)
        for i in range(4)
    )
    dist = [[0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            if i == j:
                continue
            r1, g1, b1, a1 = cols[i]
            r2, g2, b2, a2 = cols[j]
            if a1 != a2:
                dist[i][j] = 100000
            else:
                dr, dg, db = r1 - r2, g1 - g2, b1 - b2
                y = abs(299 * dr + 587 * dg + 114 * db)
                u = abs(-169 * dr - 331 * dg + 500 * db)
                v = abs(500 * dr - 419 * dg - 81 * db)
                dist[i][j] = (48 * y + 7 * u + 6 * v) // 10

    blut = {}
    for i in range(4):
        ci = cols[i]
        for j in range(4):
            cj = cols[j]
            for wt in (25, 50, 75, 100):
                if i == j:
                    blut[(i, j, wt)] = ci
                elif wt == 100:
                    blut[(i, j, wt)] = cj
                elif ci[3] == 0 and cj[3] == 0:
                    blut[(i, j, wt)] = (0, 0, 0, 0)
                elif ci[3] == 0:
                    blut[(i, j, wt)] = cj if wt >= 50 else (0, 0, 0, 0)
                elif cj[3] == 0:
                    blut[(i, j, wt)] = ci if wt < 50 else (0, 0, 0, 0)
                elif not smooth:
                    blut[(i, j, wt)] = cj if wt >= 50 else ci
                else:
                    blut[(i, j, wt)] = (
                        (ci[0] * (100 - wt) + cj[0] * wt + 50) // 100,
                        (ci[1] * (100 - wt) + cj[1] * wt + 50) // 100,
                        (ci[2] * (100 - wt) + cj[2] * wt + 50) // 100,
                        255,
                    )
    return cols, dist, blut


_XBR_LUT_CACHE = {}


def xbr4x_tile_rgba(grid, pal_bytes: tuple, transparent_zero: bool = True, smooth: bool = True) -> list:
    """Upscale a 2bpp index grid (0..3) 4x using Hyllian 4xBR edge-directed interpolation."""
    key = (pal_bytes, transparent_zero, smooth)
    cached = _XBR_LUT_CACHE.get(key)
    if cached is None:
        cached = _build_xbr_luts(pal_bytes, transparent_zero, smooth)
        _XBR_LUT_CACHE[key] = cached
    cols, dist, blut = cached

    h = len(grid)
    w = len(grid[0])
    # Pad by 2 pixels on all sides once (0 for transparent sprites, edge-clamp for opaque tiles)
    pw = w + 4
    pad = [0] * (pw * (h + 4))
    for py in range(h + 4):
        sy = min(h - 1, max(0, py - 2)) if not transparent_zero else (py - 2)
        if not (0 <= sy < h):
            continue
        row_off = py * pw
        src = grid[sy]
        for px in range(w + 4):
            sx = min(w - 1, max(0, px - 2)) if not transparent_zero else (px - 2)
            if 0 <= sx < w:
                pad[row_off + px] = src[sx]

    out = [[None] * (w * 4) for _ in range(h * 4)]
    pw2 = pw * 2
    corners = (
        # (b_off, c_off, d_off, f_off, g_off, h_off, i_off, f4_off, i4_off, h5_off, i5_off, e15..e3)
        (-pw, -pw + 1, -1, 1, pw - 1, pw, pw + 1, 2, pw + 2, pw2, pw2 + 1, 15, 14, 13, 12, 11, 10, 7, 3),
        (1, pw + 1, -pw, pw, -pw - 1, -1, pw - 1, pw2, pw2 - 1, -2, pw - 2, 12, 8, 4, 0, 13, 9, 14, 15),
        (pw, pw - 1, 1, -1, -pw + 1, -pw, -pw - 1, -2, -pw - 2, -pw2, -pw2 - 1, 0, 1, 2, 3, 4, 5, 8, 12),
        (-1, -pw - 1, pw, -pw, pw + 1, 1, -pw + 1, -pw2, -pw2 + 1, 2, -pw + 2, 3, 7, 11, 15, 2, 6, 1, 0),
    )

    for y in range(h):
        cbase = (y + 2) * pw + 2
        y4 = y * 4
        r0, r1, r2, r3 = out[y4], out[y4 + 1], out[y4 + 2], out[y4 + 3]
        for x in range(w):
            p = cbase + x
            E = pad[p]
            ep = [cols[E]] * 16
            dE = dist[E]
            for bo, co, do, fo, go, ho, io, f4o, i4o, h5o, i5o, e15, e14, e13, e12, e11, e10, e7, e3 in corners:
                h_ = pad[p + ho]
                f = pad[p + fo]
                if E == h_ or E == f:
                    continue
                b = pad[p + bo]
                c = pad[p + co]
                d = pad[p + do]
                g_ = pad[p + go]
                i = pad[p + io]
                di = dist[i]
                dh = dist[h_]
                df = dist[f]
                if (
                    dE[c] + dE[g_] + di[pad[p + h5o]] + di[pad[p + f4o]] + 4 * dh[f]
                    >= dh[d] + dh[pad[p + i5o]] + df[b] + df[pad[p + i4o]] + 4 * dE[i]
                ):
                    continue
                px_idx = f if dE[f] <= dE[h_] else h_
                ke = df[g_]
                ki = dh[c]
                lw = (2 * ke <= ki) and (E != g_) and (d != g_)
                uw = (ke >= 2 * ki) and (E != c) and (b != c)
                if lw and uw:
                    ep[e15] = blut[(E, px_idx, 100)]
                    ep[e14] = blut[(E, px_idx, 100)]
                    ep[e11] = blut[(E, px_idx, 100)]
                    ep[e13] = blut[(E, px_idx, 75)]
                    ep[e10] = blut[(E, px_idx, 75)]
                    ep[e7] = blut[(E, px_idx, 75)]
                    ep[e12] = blut[(E, px_idx, 25)]
                    ep[e3] = blut[(E, px_idx, 25)]
                elif lw:
                    ep[e15] = blut[(E, px_idx, 100)]
                    ep[e14] = blut[(E, px_idx, 100)]
                    ep[e13] = blut[(E, px_idx, 75)]
                    ep[e11] = blut[(E, px_idx, 75)]
                    ep[e12] = blut[(E, px_idx, 25)]
                    ep[e10] = blut[(E, px_idx, 25)]
                elif uw:
                    ep[e15] = blut[(E, px_idx, 100)]
                    ep[e11] = blut[(E, px_idx, 100)]
                    ep[e7] = blut[(E, px_idx, 75)]
                    ep[e14] = blut[(E, px_idx, 75)]
                    ep[e3] = blut[(E, px_idx, 25)]
                    ep[e10] = blut[(E, px_idx, 25)]
                else:
                    ep[e15] = blut[(E, px_idx, 100)]
                    ep[e14] = blut[(E, px_idx, 50)]
                    ep[e11] = blut[(E, px_idx, 50)]

            x4 = x * 4
            r0[x4 : x4 + 4] = ep[0:4]
            r1[x4 : x4 + 4] = ep[4:8]
            r2[x4 : x4 + 4] = ep[8:12]
            r3[x4 : x4 + 4] = ep[12:16]
    return out


def upscale4x_tile_rgba(grid, pal_bytes: tuple, transparent_zero: bool = True, bevel: bool = True) -> list:
    """Upscale a 2bpp index grid 4x using clean Hyllian 4xBR edge-directed pixel art."""
    return xbr4x_tile_rgba(grid, pal_bytes, transparent_zero=transparent_zero, smooth=True)


def save_rgba_pngs_ps(jobs: list):
    """Save multiple (Path, width, height, flat_bgra_bytes) PNGs in ONE fast PowerShell GDI+ call."""
    if not jobs:
        return
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        ps_lines = ["Add-Type -AssemblyName System.Drawing"]
        for i, (out_path, w, h, bgra) in enumerate(jobs):
            raw_p = td_p / f"img_{i}.raw"
            raw_p.write_bytes(bgra)
            out_s = str(out_path).replace("'", "''")
            raw_s = str(raw_p).replace("'", "''")
            ps_lines.append(
                f"$bmp = New-Object System.Drawing.Bitmap({w}, {h}, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb); "
                f"$bytes = [System.IO.File]::ReadAllBytes('{raw_s}'); "
                f"$rect = New-Object System.Drawing.Rectangle(0, 0, {w}, {h}); "
                f"$data = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::WriteOnly, $bmp.PixelFormat); "
                f"[System.Runtime.InteropServices.Marshal]::Copy($bytes, 0, $data.Scan0, $bytes.Length); "
                f"$bmp.UnlockBits($data); "
                f"$dir = [System.IO.Path]::GetDirectoryName('{out_s}'); "
                f"if (-not (Test-Path $dir)) {{ New-Item -ItemType Directory -Force -Path $dir | Out-Null }}; "
                f"$bmp.Save('{out_s}', [System.Drawing.Imaging.ImageFormat]::Png); "
                f"$bmp.Dispose()"
            )
        ps_p = td_p / "save.ps1"
        ps_p.write_text("\n".join(ps_lines), encoding="utf-8")
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_p)],
            check=True,
        )


def pack_rgba_grid_to_bgra(grid: list) -> bytes:
    """Pack HxW RGBA tuple matrix into flat BGRA bytes for System.Drawing Format32bppArgb."""
    buf = bytearray(len(grid) * len(grid[0]) * 4)
    k = 0
    for row in grid:
        for r, g, b, a in row:
            buf[k] = b
            buf[k + 1] = g
            buf[k + 2] = r
            buf[k + 3] = a
            k += 4
    return bytes(buf)
