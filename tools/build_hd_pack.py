#!/usr/bin/env python3
"""Master builder for the 4x (32x32 px/tile) Mesen HD Pack:
  hdpack/Destiny of an Emperor II (VI)/hires.txt + *.png

Combines:
  1. Crisp HD Vietnamese Font + 64 2-row merged tileNearby glyphs + icons/borders (font_hd.png)
  2. RTK XI 192x192 Portraits + mirrored variants (hd_portraits.py)
  3. 16-bit Pixel HD Battle & Overworld Sprites (hd_sprites.py)
  4. 16-bit Pixel HD BG Scenery & Battlegrounds (hd_bg.py)
  5. 16-bit Pixel HD Battle VFX, Cursors & HP Bars (hd_battle.py)
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi
import hd_common
import hd_portraits
import hd_sprites
import hd_bg
import hd_battle

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"
VI_ROM = ROOT / "Destiny of an Emperor II (VI).nes"
OUT_DIR = ROOT / "hdpack" / "Destiny of an Emperor II (VI)"

# Mode 1 text palettes: plane0 = 1bpp font, plane1 = 0 (color index 1 = white/text foreground)
TEXT_PALETTES_MODE1 = [
    "0F200F20",  # Status/Menu screen (pal[192])
    "0F203726",  # Battle/Dialogue main box (pal[193], pal[177])
    "0F202621",  # Overworld default dialogue (pal[12])
    "0F200029",  # Overworld Map 0 (pal[0])
    "0F201C2C",  # Town/Interior cyan tint
    "0F202717",  # Village/Brown tint
    "0F201000",  # Stone/Castle grey tint
    "0F202821",  # Overworld sub-pal
    "0F203516",  # Bright tint
    "0F202818",  # Battle HUD yellow/white
    "0F202521",  # Battle HUD blue
    "0F303615",  # Sprite HUD white/red
    "0F202313",  # Palace tint
    "0F200F0F",  # Dark fade / intro
]

# Mode 2 text palettes: plane0 = 0, plane1 = 1bpp font (used when $73 == 0 in Status 6x2 / $D070)
TEXT_PALETTES_MODE2 = [
    "0F0F2020",  # pal[192] Status screen Pal 1!
    "0F001020",  # Grey scale UI
    "0F202020",  # Pure white UI
    "0F102020",
]

# Special tiles that keep crisp geometric vector/pixel-art instead of system font
BORDER_AND_ICON_TILES = {
    0x0B, 0x0C, 0x0D, 0x0E,
    0x4E, 0x53,
    0x6D, 0x6E, 0x6F,
    0x70, 0x71,
    0x7D, 0x7E,
}

# Font tiles loaded into OAM Sprite PPU $0000 in battle (0x7957A: '0'..'9' + space) + HUD cursor/icons
SPRITE_FONT_TIDS = set(range(0x00, 0x0B)) | {0x0E, 0x4E, 0x53, 0x70, 0x71}
SPRITE_FONT_PALETTES = [
    "FF" + p[2:]
    for p in dict.fromkeys(
        TEXT_PALETTES_MODE1
        + [
            "0F202020",
            "0F302020",
            "0F200010",
            "0F202515",
            "0F202516",
            "0F202828",
            "0F202101",
            "0F302818",
            "0F162738",
            "0F022120",
            "0F172838",
            "0F273820",
            "0F273601",
            "0F2B3607",
            "0F123720",
            "0F123726",
            "0F183726",
            "0F001020",
            "0F372026",
            "0F372226",
        ]
    )
]


def _smooth_hi_mask(mask: list, passes: int = 2) -> list:
    """Smooth a 128x128 binary mask with a strided neighborhood filter."""
    s = len(mask)
    cur = mask
    for _ in range(passes):
        nxt = [[0.0] * s for _ in range(s)]
        for y in range(s):
            for x in range(s):
                acc, cnt = 0.0, 0.0
                for dy in (-3, -1, 1, 3):
                    yy = max(0, min(s - 1, y + dy))
                    row = cur[yy]
                    for dx in (-3, -1, 1, 3):
                        xx = max(0, min(s - 1, x + dx))
                        acc += row[xx]
                        cnt += 1.0
                nxt[y][x] = 1.0 if acc / cnt >= 0.5 else 0.0
        cur = nxt
    return cur


def _render_border_or_icon_32(tid: int, patched_font: bytes) -> list:
    """Render crisp 32x32 anti-aliased HD UI borders, symmetric corners, and battle/menu icons."""
    S = 128
    mask = [[0.0] * S for _ in range(S)]

    def fill_rect(x0, y0, x1, y1):
        for y in range(max(0, int(y0)), min(S, int(y1))):
            row = mask[y]
            for x in range(max(0, int(x0)), min(S, int(x1))):
                row[x] = 1.0

    def fill_poly(pts):
        n = len(pts)
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(S, int(max(ys)) + 1)):
            py = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= py < y2) or (y2 <= py < y1):
                    xs.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for x in range(max(0, int(round(xs[i]))), min(S, int(round(xs[i + 1])))):
                    mask[y][x] = 1.0

    def _xbr_smoothed_128(tile_id: int) -> list:
        t8 = patched_font[tile_id * 8 : (tile_id + 1) * 8]
        grid = [[(1 if (row >> (7 - x)) & 1 else 0) for x in range(8)] for row in t8]
        ig32 = hd_common.xbr4x_index_grid(grid, (0x0F, 0x20, 0x20, 0x20))
        tmp = [[1.0 if ig32[y // 4][x // 4] else 0.0 for x in range(S)] for y in range(S)]
        return _smooth_hi_mask(tmp, passes=2)

    if tid == 0x0C:
        fill_rect(0, 0, S, 16)
        fill_rect(0, 32, S, 48)
    elif tid == 0x0D:
        fill_rect(0, 80, S, 96)
        fill_rect(0, 112, S, 128)
    elif tid == 0x7D:
        fill_rect(0, 0, 16, S)
        fill_rect(32, 0, 48, S)
    elif tid == 0x7E:
        fill_rect(80, 0, 96, S)
        fill_rect(112, 0, 128, S)
    elif tid == 0x70:
        fill_poly([(26.0, 14.0), (108.0, 64.0), (26.0, 114.0)])
    elif tid == 0x71:
        fill_poly([(14.0, 40.0), (114.0, 40.0), (64.0, 112.0)])
    elif tid == 0x0E:
        fill_poly([(64, 12), (76, 52), (116, 64), (76, 76), (64, 116), (52, 76), (12, 64), (52, 52)])
        fill_poly([(30, 30), (64, 48), (98, 30), (80, 64), (98, 98), (64, 80), (30, 98), (48, 64)])
    elif tid in (0x0B, 0x6D, 0x6E, 0x6F):
        # Symmetrical smoothed base from 0x0B (top-left), mirrored to match 0x6F/0x6D/0x6E
        base = _xbr_smoothed_128(0x0B)
        hflip = tid in (0x6E, 0x6F)
        vflip = tid in (0x6D, 0x6E)
        for y in range(S):
            sy = (S - 1 - y) if vflip else y
            for x in range(S):
                sx = (S - 1 - x) if hflip else x
                mask[y][x] = base[sy][sx]
    else:
        mask = _xbr_smoothed_128(tid)

    # Downsample 128x128 -> 32x32 alpha coverage
    cov = [[0.0] * 32 for _ in range(32)]
    for y in range(32):
        for x in range(32):
            acc = 0.0
            for sy in range(4):
                row = mask[y * 4 + sy]
                for sx in range(4):
                    acc += row[x * 4 + sx]
            cov[y][x] = acc / 16.0

    rgba = [[(0, 0, 0, 0)] * 32 for _ in range(32)]
    for y in range(32):
        for x in range(32):
            fg = cov[y][x]
            if tid in (0x0C, 0x0D):
                sh = cov[y - 1][x] if y > 0 else 0.0
            elif tid in (0x7D, 0x7E):
                sh = cov[y][x - 1] if x > 0 else 0.0
            else:
                sh = cov[y - 1][x - 1] if (y > 0 and x > 0) else 0.0
            if fg <= 0.01 and sh <= 0.01:
                continue
            shade = 255 if y < 14 else (246 if y < 24 else 238)
            if fg >= 0.99:
                rgba[y][x] = (shade, shade, min(255, shade + 2), 255)
            else:
                sh_a = sh * (215.0 / 255.0) * (1.0 - fg)
                out_a = fg + sh_a
                if out_a <= 0.01:
                    continue
                r = (fg * shade + sh_a * 16.0) / out_a
                g = (fg * shade + sh_a * 16.0) / out_a
                b = (fg * min(255, shade + 2) + sh_a * 20.0) / out_a
                rgba[y][x] = (int(round(r)), int(round(g)), int(round(b)), int(round(out_a * 255.0)))
    return rgba


def generate_font_hd(rom: bytes, out_dir: Path) -> dict:
    """Render 512x384 PNG (16x12 grid of 32x32 glyphs) + emit HD font & 2-row merged rules."""
    patched_font = bytes(rom[0x1D400:0x1D800])
    ext_font = bytes(rom[0x1D800:0x1DA00])

    # Build character labels for all 128 base tiles + 64 extended (0x80..0xBF) tiles
    tile_to_char = {v: k for k, v in font_vi.CHAR_TO_TILE.items()}
    # Ensure space and tone fallback labels
    ext_chars = {}
    for tid in range(0x80, 0xC0):
        t_idx = (tid >> 4) & 3
        v_idx = tid & 0x0F
        tk = font_vi.TONE_ORDER[t_idx]
        bc = font_vi.BASE_VOWELS_16[v_idx]
        ext_chars[tid] = font_vi.REV_DECOMP.get((tk, bc), bc)

    # Render base PNG using PowerShell GDI+ for text glyphs + 4x Scale2x for borders/icons
    png_path = out_dir / "font_hd.png"
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        spec_items = []
        tone_items = []
        tone_names = {
            font_vi.TONE_TILES["ACUTE"]: "TONE_ACUTE",
            font_vi.TONE_TILES["GRAVE"]: "TONE_GRAVE",
            font_vi.TONE_TILES["HOOK"]: "TONE_HOOK",
            font_vi.TONE_TILES["TILDE"]: "TONE_TILDE",
        }
        for tid in range(128):
            gx = (tid % 16) * 32
            gy = (tid // 16) * 32
            if tid == 0x0A or tid in BORDER_AND_ICON_TILES:
                continue
            if tid in tone_names:
                tone_items.append({"x": gx, "y": gy, "tone": tone_names[tid]})
                continue
            ch = tile_to_char.get(tid, "")
            if ch:
                spec_items.append({"x": gx, "y": gy, "ch": ch})

        for tid in range(0x80, 0xC0):
            gx = (tid % 16) * 32
            gy = (tid // 16) * 32
            ch = ext_chars[tid]
            spec_items.append({"x": gx, "y": gy, "ch": ch})

        spec_p = td_p / "font_spec.json"
        spec_p.write_text(json.dumps({"chars": spec_items, "tones": tone_items}, ensure_ascii=False), encoding="utf-8")

        # Pre-render seamless supersampled 32x32 pixel art for borders & icons
        icon_jobs = []
        for tid in sorted(BORDER_AND_ICON_TILES):
            hd32 = _render_border_or_icon_32(tid, patched_font)
            raw_icon = td_p / f"icon_{tid:02X}.raw"
            raw_icon.write_bytes(hd_common.pack_rgba_grid_to_bgra(hd32))
            icon_jobs.append(((tid % 16) * 32, (tid // 16) * 32, str(raw_icon)))

        ps_lines = [
            "Add-Type -AssemblyName System.Drawing",
            "$bmp = New-Object System.Drawing.Bitmap(512, 384, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)",
            "$g = [System.Drawing.Graphics]::FromImage($bmp)",
            "$g.Clear([System.Drawing.Color]::Transparent)",
            "$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit",
            "$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality",
            "$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality",
            "$verdanaFamily = New-Object System.Drawing.FontFamily('Verdana')",
            "$tahomaFamily = New-Object System.Drawing.FontFamily('Tahoma')",
            "$consolasFamily = New-Object System.Drawing.FontFamily('Consolas')",
            "$brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 255, 255, 255))",
            "$shadow = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(215, 16, 16, 20))",
            "$sf = New-Object System.Drawing.StringFormat([System.Drawing.StringFormat]::GenericTypographic)",
            "$sf.Alignment = [System.Drawing.StringAlignment]::Center",
            "$sf.LineAlignment = [System.Drawing.StringAlignment]::Near",
            "$sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap",
            "",
            "function Draw-LowercaseL {",
            "  param($g, [float]$cx, [float]$cy)",
            "  $path = New-Object System.Drawing.Drawing2D.GraphicsPath",
            "  $stemX = $cx + 11.5; $topY = $cy + 6.5; $botY = $cy + 24.8",
            "  $pts = @(",
            "    (New-Object System.Drawing.PointF($stemX, $topY)),",
            "    (New-Object System.Drawing.PointF(($stemX + 5.8), $topY)),",
            "    (New-Object System.Drawing.PointF(($stemX + 5.8), ($botY - 5.2))),",
            "    (New-Object System.Drawing.PointF(($stemX + 6.6), ($botY - 3.6))),",
            "    (New-Object System.Drawing.PointF(($stemX + 9.2), ($botY - 3.2))),",
            "    (New-Object System.Drawing.PointF(($stemX + 9.2), $botY)),",
            "    (New-Object System.Drawing.PointF(($stemX + 3.8), $botY)),",
            "    (New-Object System.Drawing.PointF(($stemX + 0.8), ($botY - 1.4))),",
            "    (New-Object System.Drawing.PointF($stemX, ($botY - 4.2)))",
            "  )",
            "  $path.AddPolygon($pts)",
            "  $sPath = $path.Clone()",
            "  $sMat = New-Object System.Drawing.Drawing2D.Matrix",
            "  $sMat.Translate(1.5, 1.5)",
            "  $sPath.Transform($sMat)",
            "  $g.FillPath($shadow, $sPath)",
            "  $g.FillPath($brush, $path)",
            "  $sPath.Dispose(); $path.Dispose()",
            "}",
            "",
            "function Draw-GlyphCentered {",
            "  param($g, [string]$ch, [float]$cx, [float]$cy)",
            "  if ($ch -ceq 'l') { Draw-LowercaseL -g $g -cx $cx -cy $cy; return }",
            "  $useConsolasI = 'iìỉĩị'.Contains($ch)",
            "  $useTahoma = 'yýỳỷỹ'.Contains($ch)",
            "  $fam = if ($useConsolasI) { $consolasFamily } elseif ($useTahoma) { $tahomaFamily } else { $verdanaFamily }",
            "  $em = if ($useConsolasI) { 20.5 } elseif ($useTahoma) { 21.5 } else { 20.0 }",
            "  $ref = New-Object System.Drawing.Drawing2D.GraphicsPath",
            "  $ref.AddString('x', $fam, [int][System.Drawing.FontStyle]::Bold, $em, (New-Object System.Drawing.PointF(0,0)), $sf)",
            "  $rb = $ref.GetBounds(); $ref.Dispose()",
            "  $baseOffY = 24.8 - $rb.Bottom",
            "  $path = New-Object System.Drawing.Drawing2D.GraphicsPath",
            "  $path.AddString($ch, $fam, [int][System.Drawing.FontStyle]::Bold, $em, (New-Object System.Drawing.PointF(($cx + 16.0), ($cy + $baseOffY))), $sf)",
            "  $b = $path.GetBounds()",
            "  if ($b.Width -gt 0 -and $b.Height -gt 0) {",
            "    $sx = 1.45; $minW = 28.5; $maxW = 30.6",
            "    if ($useConsolasI) { $sx = [math]::Min(2.05, 21.0 / $b.Width) }",
            "    elseif ('.,!:;'.Contains($ch)) { $sx = 1.35 }",
            "    elseif ($ch -ceq 'I') { $sx = 1.90 }",
            "    elseif ('t1'.Contains($ch)) { $sx = [math]::Min(1.95, 24.5 / $b.Width) }",
            "    elseif ('r'.Contains($ch)) { $sx = [math]::Min(1.85, 24.5 / $b.Width) }",
            "    elseif ($useTahoma) { $sx = [math]::Min(1.85, 26.5 / $b.Width) }",
            "    else {",
            "      $ew = $b.Width * $sx",
            "      if ($ew -lt $minW) { $sx = [math]::Min(1.95, $minW / $b.Width) }",
            "      elseif ($ew -gt $maxW) { $sx = $maxW / $b.Width }",
            "    }",
            "    $gx = $b.X + $b.Width / 2.0; $gy = $b.Y + $b.Height / 2.0",
            "    $m1 = New-Object System.Drawing.Drawing2D.Matrix",
            "    $m1.Translate($gx, $gy); $m1.Scale($sx, 1.0); $m1.Translate(-$gx, -$gy)",
            "    $path.Transform($m1)",
            "    $b = $path.GetBounds()",
            "    # Clamp vertically only if tall stacked Vietnamese marks touch cell top/bottom",
            "    $topLim = $cy + 0.8; $botLim = $cy + 30.8",
            "    if ($b.Top -lt $topLim -or $b.Bottom -gt $botLim) {",
            "      $availH = 30.0",
            "      $sy = if ($b.Height -gt $availH) { $availH / $b.Height } else { 1.0 }",
            "      $gy2 = $b.Y + $b.Height / 2.0",
            "      $mY = New-Object System.Drawing.Drawing2D.Matrix",
            "      $mY.Translate($gx, $gy2); $mY.Scale(1.0, $sy); $mY.Translate(-$gx, -$gy2)",
            "      $path.Transform($mY)",
            "      $b = $path.GetBounds()",
            "    }",
            "    $dx = ($cx + 16.0) - ($b.X + $b.Width / 2.0)",
            "    $dy = 0.0",
            "    if ($b.Top -lt $topLim) { $dy = $topLim - $b.Top }",
            "    elseif ($b.Bottom -gt $botLim) { $dy = $botLim - $b.Bottom }",
            "    $m2 = New-Object System.Drawing.Drawing2D.Matrix; $m2.Translate($dx, $dy); $path.Transform($m2)",
            "    $sp = $path.Clone(); $ms = New-Object System.Drawing.Drawing2D.Matrix; $ms.Translate(1.3, 1.3); $sp.Transform($ms)",
            "    $g.FillPath($shadow, $sp); $sp.Dispose()",
            "    $g.FillPath($brush, $path)",
            "    if ($useConsolasI) {",
            "      $tp = New-Object System.Drawing.Pen($brush.Color, 1.1); $tp.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round",
            "      $g.DrawPath($tp, $path); $tp.Dispose()",
            "    }",
            "  }",
            "  $path.Dispose()",
            "}",
            "",
            "function Draw-ToneMark {",
            "  param($g, [string]$tone, [float]$cx, [float]$cy)",
            "  $pw = 3.0",
            "  $sp = New-Object System.Drawing.Pen($shadow.Color, $pw); $sp.StartCap='Round'; $sp.EndCap='Round'",
            "  $wp = New-Object System.Drawing.Pen($brush.Color, $pw); $wp.StartCap='Round'; $wp.EndCap='Round'",
            "  switch ($tone) {",
            "    'TONE_ACUTE' {",
            "      $p1 = New-Object System.Drawing.PointF(($cx+20.0), ($cy+24.5)); $p2 = New-Object System.Drawing.PointF(($cx+13.0), ($cy+30.5))",
            "      $g.DrawLine($sp, $p1.X+1.2, $p1.Y+1.2, $p2.X+1.2, $p2.Y+1.2); $g.DrawLine($wp, $p1, $p2)",
            "    }",
            "    'TONE_GRAVE' {",
            "      $p1 = New-Object System.Drawing.PointF(($cx+12.0), ($cy+24.5)); $p2 = New-Object System.Drawing.PointF(($cx+19.0), ($cy+30.5))",
            "      $g.DrawLine($sp, $p1.X+1.2, $p1.Y+1.2, $p2.X+1.2, $p2.Y+1.2); $g.DrawLine($wp, $p1, $p2)",
            "    }",
            "    'TONE_HOOK' {",
            "      $pts = @((New-Object System.Drawing.PointF(($cx+13.0),($cy+25.5))),(New-Object System.Drawing.PointF(($cx+16.5),($cy+23.8))),(New-Object System.Drawing.PointF(($cx+19.5),($cy+26.2))),(New-Object System.Drawing.PointF(($cx+17.5),($cy+29.2))),(New-Object System.Drawing.PointF(($cx+14.0),($cy+30.2))))",
            "      $sPts = $pts | ForEach-Object { New-Object System.Drawing.PointF(($_.X+1.2),($_.Y+1.2)) }",
            "      $g.DrawCurve($sp, $sPts, 0.5); $g.DrawCurve($wp, $pts, 0.5)",
            "    }",
            "    'TONE_TILDE' {",
            "      $pts = @((New-Object System.Drawing.PointF(($cx+9.0),($cy+29.0))),(New-Object System.Drawing.PointF(($cx+13.5),($cy+25.2))),(New-Object System.Drawing.PointF(($cx+18.5),($cy+29.5))),(New-Object System.Drawing.PointF(($cx+23.0),($cy+25.5))))",
            "      $sPts = $pts | ForEach-Object { New-Object System.Drawing.PointF(($_.X+1.2),($_.Y+1.2)) }",
            "      $g.DrawCurve($sp, $sPts, 0.5); $g.DrawCurve($wp, $pts, 0.5)",
            "    }",
            "  }",
            "  $sp.Dispose(); $wp.Dispose()",
            "}",
            "",
            f"$spec = Get-Content -Raw -Encoding UTF8 '{str(spec_p).replace(chr(39), chr(39)*2)}' | ConvertFrom-Json",
            "foreach ($it in $spec.chars) { Draw-GlyphCentered -g $g -ch $it.ch -cx $it.x -cy $it.y }",
            "foreach ($tn in $spec.tones) { Draw-ToneMark -g $g -tone $tn.tone -cx $tn.x -cy $tn.y }",
            "$g.Dispose()",
        ]
        for gx, gy, rpath in icon_jobs:
            rp_s = rpath.replace("'", "''")
            ps_lines.extend([
                f"$ib = [System.IO.File]::ReadAllBytes('{rp_s}')",
                "$icon = New-Object System.Drawing.Bitmap(32, 32, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)",
                "$rec = New-Object System.Drawing.Rectangle(0, 0, 32, 32)",
                "$dat = $icon.LockBits($rec, [System.Drawing.Imaging.ImageLockMode]::WriteOnly, $icon.PixelFormat)",
                "[System.Runtime.InteropServices.Marshal]::Copy($ib, 0, $dat.Scan0, $ib.Length)",
                "$icon.UnlockBits($dat)",
                "$g2 = [System.Drawing.Graphics]::FromImage($bmp)",
                f"$g2.DrawImage($icon, {gx}, {gy}, 32, 32)",
                "$g2.Dispose(); $icon.Dispose()",
            ])
        ps_lines.extend([
            f"$outDir = [System.IO.Path]::GetDirectoryName('{str(png_path).replace(chr(39), chr(39)*2)}')",
            "if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }",
            f"$bmp.Save('{str(png_path).replace(chr(39), chr(39)*2)}', [System.Drawing.Imaging.ImageFormat]::Png)",
            "$bmp.Dispose()",
        ])
        ps_p = td_p / "render_font.ps1"
        ps_p.write_text("\n".join(ps_lines), encoding="utf-8")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_p)], check=True)

    # Emit tile hashes & 2-row merged tileNearby conditions!
    def hash_mode1(b8: bytes) -> str:
        return (b8 + b"\x00" * 8).hex().upper()

    def hash_mode2(b8: bytes) -> str:
        return (b"\x00" * 8 + b8).hex().upper()

    def hash_mode3(b8: bytes) -> str:
        return (b8 + b8).hex().upper()

    conds = []
    tile_specs = []
    emitted_conds = set()

    # Blank space cell (tile 0x0A) coords for hiding floating tone above merged vowel
    spc_px, spc_py = (0x0A % 16) * 32, (0x0A // 16) * 32

    # 1. 2-Row Merged Rules (Mode 1): tone (0x72..0x75) directly above base vowel (BASE_VOWELS_16)
    for t_idx, tk in enumerate(font_vi.TONE_ORDER):
        tone_tid = font_vi.TONE_TILES[tk]
        tone_hex = hash_mode1(patched_font[tone_tid * 8 : (tone_tid + 1) * 8])
        for v_idx, bc in enumerate(font_vi.BASE_VOWELS_16):
            base_tid = font_vi.CHAR_TO_TILE[bc]
            base_hex = hash_mode1(patched_font[base_tid * 8 : (base_tid + 1) * 8])
            merged_id = 0x80 | (t_idx << 4) | v_idx
            m_px, m_py = (merged_id % 16) * 32, (merged_id // 16) * 32
            for pal in TEXT_PALETTES_MODE1:
                c_hide = f"h_{tone_tid:02X}_{base_tid:02X}_{pal}"
                c_merg = f"m_{base_tid:02X}_{tone_tid:02X}_{pal}"
                if c_hide not in emitted_conds:
                    emitted_conds.add(c_hide)
                    conds.append(f"<condition>{c_hide},tileNearby,0,8,{base_hex},{pal}")
                if c_merg not in emitted_conds:
                    emitted_conds.add(c_merg)
                    conds.append(f"<condition>{c_merg},tileNearby,0,-8,{tone_hex},{pal}")
                tile_specs.append((f"[{c_hide}]", "font_hd.png", tone_hex, pal, spc_px, spc_py, "N"))
                tile_specs.append((f"[{c_merg}]", "font_hd.png", base_hex, pal, m_px, m_py, "N"))

    all_mode3_pals = TEXT_PALETTES_MODE1 + [p for p in TEXT_PALETTES_MODE2 if p not in TEXT_PALETTES_MODE1]

    # 2. Unconditional Base 0x00..0x7F (skip 0x0A space so blank stays blank)
    for tid in range(128):
        if tid == 0x0A:
            continue
        t8 = patched_font[tid * 8 : (tid + 1) * 8]
        if not any(t8):
            continue
        px, py = (tid % 16) * 32, (tid // 16) * 32
        h1 = hash_mode1(t8)
        for pal in TEXT_PALETTES_MODE1:
            tile_specs.append(("", "font_hd.png", h1, pal, px, py, "Y" if pal == "0F200F20" else "N"))
        h2 = hash_mode2(t8)
        for pal in TEXT_PALETTES_MODE2:
            tile_specs.append(("", "font_hd.png", h2, pal, px, py, "Y" if pal == "0F0F2020" else "N"))
        h3 = hash_mode3(t8)
        for pal in all_mode3_pals:
            tile_specs.append(("", "font_hd.png", h3, pal, px, py, "Y" if pal == "0F200F20" else "N"))
        if tid in SPRITE_FONT_TIDS:
            for pal in SPRITE_FONT_PALETTES:
                tile_specs.append(("", "font_hd.png", h1, pal, px, py, "Y" if pal == "FF200F20" else "N"))

    # 3. Extended 1bpp 0x80..0xBF (Mode 1, Mode 2 & Mode 3 b8+b8 for $C033/$9A23 6x2 status/battle officer names)
    for tid in range(0x80, 0xC0):
        idx = tid - 0x80
        t8 = ext_font[idx * 8 : (idx + 1) * 8]
        if not any(t8):
            continue
        px, py = (tid % 16) * 32, (tid // 16) * 32
        h1 = hash_mode1(t8)
        for pal in TEXT_PALETTES_MODE1:
            tile_specs.append(("", "font_hd.png", h1, pal, px, py, "Y" if pal == "0F200F20" else "N"))
        h2 = hash_mode2(t8)
        for pal in TEXT_PALETTES_MODE2:
            tile_specs.append(("", "font_hd.png", h2, pal, px, py, "Y" if pal == "0F0F2020" else "N"))
        h3 = hash_mode3(t8)
        for pal in all_mode3_pals:
            tile_specs.append(("", "font_hd.png", h3, pal, px, py, "Y" if pal == "0F200F20" else "N"))
        if tid in SPRITE_FONT_TIDS:
            for pal in SPRITE_FONT_PALETTES:
                tile_specs.append(("", "font_hd.png", h1, pal, px, py, "Y" if pal == "FF200F20" else "N"))

    print(f"HD Font: 128 base + 64 merged glyphs -> {len(conds)} conditions, {len(tile_specs)} rules")
    return {"imgs": ["font_hd.png"], "conditions": conds, "tile_specs": tile_specs}


def main():
    rom_path = VI_ROM if VI_ROM.exists() else ORIG_ROM
    print(f"Building 4x Mesen HD Pack from {rom_path.name}...")
    rom = rom_path.read_bytes()[16:]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for pat in ("sprites_battle_*.png", "sprites_overworld_*.png", "bg_*.png", "battle_*.png"):
        for old_png in OUT_DIR.glob(pat):
            old_png.unlink()

    sections = [
        generate_font_hd(rom, OUT_DIR),
        hd_portraits.generate_portraits(OUT_DIR),
        hd_sprites.generate_sprites(OUT_DIR),
        hd_bg.generate_bg(OUT_DIR),
        hd_battle.generate_battle(OUT_DIR),
    ]

    imgs = []
    img_to_idx = {}
    for sec in sections:
        for sh in sec["imgs"]:
            if sh not in img_to_idx:
                img_to_idx[sh] = len(imgs)
                imgs.append(sh)

    lines = [
        "<ver>103",
        "# Destiny of an Emperor II: The Story of Zhuge Liang (VI) - 4x Mesen HD Pack",
        "<scale>4",
        "<overscan>0,0,0,0",
        "",
    ]
    for sh in imgs:
        lines.append(f"<img>{sh}")
    lines.append("")

    seen_conds = set()
    for sec in sections:
        for cl in sec["conditions"]:
            if cl not in seen_conds:
                seen_conds.add(cl)
                lines.append(cl)
    lines.append("")

    # Emit tile rules in priority order (Font merged -> Font fallback -> Portraits -> Sprites -> BG -> Battle)
    # Deduplicate exact (cond_prefix, tile_hex, pal_hex)
    seen_rules = set()
    rule_count = 0
    for sec in sections:
        for spec in sec["tile_specs"]:
            cond_pfx, sh, th, pal, px, py = spec[:6]
            is_def = spec[6] if len(spec) > 6 else "N"
            key = (cond_pfx, th, pal)
            if key in seen_rules:
                continue
            seen_rules.add(key)
            idx = img_to_idx[sh]
            lines.append(f"{cond_pfx}<tile>{idx},{th},{pal},{px},{py},1,{is_def}")
            rule_count += 1

    hires_path = OUT_DIR / "hires.txt"
    hires_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {hires_path}: {len(imgs)} PNG sheets, {len(seen_conds)} conditions, {rule_count} tile rules!")


if __name__ == "__main__":
    main()
