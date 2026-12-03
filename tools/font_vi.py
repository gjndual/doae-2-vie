#!/usr/bin/env python3
"""Vietnamese 8x8 1bpp font definition and ROM patcher for Destiny of an Emperor II.

Font lives at Bank 0x0E $9400..$97FF (PRG 0x1D400..0x1D7FF, 128 tiles, 8 bytes/tile).
Extended 1bpp glyphs for 2-row status/battle officer names ($AA != 0) live at
Bank 0x0E $9800..$99FF (PRG 0x1D800..0x1D9FF, 64 tiles 0x80..0xBF), with Jair's
35-byte helper moved from $9800 to $9A00 (PRG 0x1DA00).

In 0x00..0x7F (128 tiles):
  - Fixed (72 tiles): digits 0-9, space, 8 box borders, 2 cursors, 1 equip star (0x0E),
    5 punctuation (,. : ! ?), 3 item icons (0x4E Weapon, 0x53 Armor, 0x57 Item),
    20 uppercase (A..Z minus E,F,J,O,W,Z), 22 lowercase (a..z minus f,j,w,z).
  - Floating tones (4 tiles: 0x72=ACUTE, 0x73=GRAVE, 0x74=HOOK, 0x75=TILDE) for
    2-row dialogue via patched $D5AD + $FFE0.
  - Precomposed 1-tile Vietnamese glyphs (52 tiles): covers Đ, đ, ă, â, ê, ô, ơ, ư,
    all 12 dot-below vowels (ạ..ỵ), Â, and top 31 acute/grave/hook/tilde vowels for 1-row UI.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT_PRG_OFFSET = 0x1D400
EXT_FONT_PRG_OFFSET = 0x1D800


def rows_to_bytes(rows):
    assert len(rows) == 8
    out = []
    for r in rows:
        assert len(r) == 8
        b = 0
        for i, ch in enumerate(r):
            if ch == "#":
                b |= 1 << (7 - i)
        out.append(b)
    return bytes(out)


# Base unaccented char -> tile ID (unchanged from EN ROM)
BASE_CHAR_MAP = {
    **{str(i): i for i in range(10)},
    " ": 0x0A,
    "A": 0x10, "B": 0x11, "C": 0x12, "D": 0x13,
    "G": 0x16, "H": 0x17, "I": 0x18,
    "K": 0x1A, "L": 0x1B, "M": 0x1C, "N": 0x1D, "P": 0x1F,
    "Q": 0x20, "R": 0x21, "S": 0x22, "T": 0x23, "U": 0x24, "V": 0x25,
    "X": 0x27, "Y": 0x28,
    "a": 0x30, "b": 0x31, "c": 0x32, "d": 0x33, "e": 0x34,
    "g": 0x36, "h": 0x37, "i": 0x38,
    "k": 0x3A, "l": 0x3B, "m": 0x3C, "n": 0x3D, "o": 0x3E, "p": 0x3F,
    "q": 0x40, "r": 0x41, "s": 0x42, "t": 0x43, "u": 0x44, "v": 0x45,
    "x": 0x47, "y": 0x48,
    ",": 0x62, ".": 0x63, ":": 0x64,
    "!": 0x7A, "?": 0x7B,
}

# 56 repurposed slots in 0x00..0x7F:
#   0x0F (1) [0x0F equip calls redirected to 0x0E]
#   0x14 (E), 0x15 (F), 0x19 (J), 0x1E (O), 0x26 (W), 0x29 (Z) (6)
#   0x2A..0x2F (6)
#   0x35 (f), 0x39 (j), 0x46 (w), 0x49 (z) (4)
#   0x4A..0x4D (4)
#   0x4F..0x52 (4)
#   0x54..0x56 (3)
#   0x58..0x61 (10)
#   0x65..0x6C (8)
#   0x72..0x79 (8)
#   0x7C, 0x7F (2)
# Total = 56 slots! (52 1-tile Vietnamese glyphs + 4 floating tone marks)

VI_GLYPHS = {
    # --- Distinct '0' and 'I' so HD pack distinguishes 0/O and I/l ---
    0x00: ("0", [
        ".#####..",
        "##...##.",
        "##..###.",
        "##.#.##.",
        "###..##.",
        "##...##.",
        ".#####..",
        "........",
    ]),
    0x18: ("I", [
        ".######.",
        "...##...",
        "...##...",
        "...##...",
        "...##...",
        "...##...",
        ".######.",
        "........",
    ]),

    # --- 4 Floating tone marks (0x72..0x75 for $0300,X 2-row dialogue) ---
    0x72: ("TONE_ACUTE", [
        "........",
        "........",
        "........",
        "........",
        "........",
        "....##..",
        "...##...",
        "........",
    ]),
    0x73: ("TONE_GRAVE", [
        "........",
        "........",
        "........",
        "........",
        "........",
        "..##....",
        "...##...",
        "........",
    ]),
    0x74: ("TONE_HOOK", [
        "........",
        "........",
        "........",
        "........",
        "..###...",
        "....#...",
        "...#....",
        "........",
    ]),
    0x75: ("TONE_TILDE", [
        "........",
        "........",
        "........",
        "........",
        "........",
        "..##.#..",
        ".#.##...",
        "........",
    ]),

    # --- Uppercase Vietnamese (2 tiles) ---
    0x0F: ("Đ", [
        ".#####..",
        ".##..##.",
        ".##..##.",
        "#####...",
        ".##..##.",
        ".##..##.",
        ".#####..",
        "........",
    ]),
    0x14: ("Â", [
        "..##....",
        ".#..#...",
        "..##....",
        ".####...",
        "##..##..",
        "######..",
        "##..##..",
        "........",
    ]),

    # --- đ ---
    0x15: ("đ", [
        "..####..",
        "....##..",
        ".#####..",
        "##..##..",
        "##..##..",
        "##..##..",
        ".#####..",
        "........",
    ]),

    # --- a family ---
    0x19: ("á", [
        "...##...",
        "..##....",
        ".####...",
        "....##..",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x1E: ("à", [
        "..##....",
        "...##...",
        ".####...",
        "....##..",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x26: ("ả", [
        "..###...",
        "....#...",
        "..##....",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x29: ("ã", [
        ".##.#...",
        "#.##....",
        ".####...",
        "....##..",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x2A: ("ạ", [
        "........",
        ".####...",
        "....##..",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
        "...##...",
    ]),

    # --- ă family ---
    0x2B: ("ă", [
        "#....#..",
        ".####...",
        "........",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x2C: ("ắ", [
        ".....##.",
        "#.#.##..",
        ".#......",
        "........",
        ".####...",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x2D: ("ặ", [
        "#...#...",
        ".###....",
        "........",
        ".####...",
        "##..##..",
        ".###.##.",
        "........",
        "...##...",
    ]),

    # --- â family ---
    0x2E: ("â", [
        "..##....",
        ".#..#...",
        "........",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x2F: ("ấ", [
        "..#..##.",
        ".#.#.#..",
        "........",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x35: ("ầ", [
        "##..#...",
        ".#.#.#..",
        "........",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x39: ("ẩ", [
        ".#..##..",
        "#.#..#..",
        "..#.....",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x46: ("ậ", [
        "..##....",
        ".#..#...",
        ".####...",
        ".#####..",
        "##..##..",
        ".###.##.",
        "........",
        "...##...",
    ]),

    # --- e / ê family ---
    0x49: ("ẹ", [
        "........",
        ".####...",
        "##..##..",
        "######..",
        "##......",
        ".#####..",
        "........",
        "..##....",
    ]),
    0x4A: ("ê", [
        "..##....",
        ".#..#...",
        ".####...",
        "##..##..",
        "######..",
        "##......",
        ".#####..",
        "........",
    ]),
    0x4B: ("ế", [
        "..#..##.",
        ".#.#.#..",
        ".####...",
        "##..##..",
        "######..",
        "##......",
        ".#####..",
        "........",
    ]),
    0x4C: ("ề", [
        "##..#...",
        ".#.#.#..",
        ".####...",
        "##..##..",
        "######..",
        "##......",
        ".#####..",
        "........",
    ]),
    0x4D: ("ể", [
        ".#..##..",
        "#.#..#..",
        ".####...",
        "##..##..",
        "######..",
        "##......",
        ".#####..",
        "........",
    ]),
    0x4F: ("ệ", [
        "..##....",
        ".#..#...",
        ".####...",
        "##..##..",
        "######..",
        "##......",
        ".#####..",
        "...##...",
    ]),

    # --- i family ---
    0x50: ("í", [
        "...##...",
        "..##....",
        "........",
        "..##....",
        "..##....",
        "..##....",
        "..##....",
        "........",
    ]),
    0x51: ("ì", [
        ".##.....",
        "..##....",
        "........",
        "..##....",
        "..##....",
        "..##....",
        "..##....",
        "........",
    ]),
    0x52: ("ỉ", [
        "..###...",
        "....#...",
        "..##....",
        "..##....",
        "..##....",
        "..##....",
        "..##....",
        "........",
    ]),
    0x54: ("ị", [
        "..##....",
        "........",
        "..##....",
        "..##....",
        "..##....",
        "..##....",
        "........",
        "..##....",
    ]),

    # --- o family ---
    0x55: ("ó", [
        "...##...",
        "..##....",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x56: ("ỏ", [
        "..###...",
        "....#...",
        "..##....",
        ".####...",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x58: ("ọ", [
        "........",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
        "..##....",
    ]),

    # --- ô family ---
    0x59: ("ô", [
        "..##....",
        ".#..#...",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x5A: ("ố", [
        "..#..##.",
        ".#.#.#..",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x5B: ("ồ", [
        "##..#...",
        ".#.#.#..",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x5C: ("ổ", [
        ".#..##..",
        "#.#..#..",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x5D: ("ỗ", [
        ".#..#.#.",
        "#.#.##..",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
    ]),
    0x5E: ("ộ", [
        "..##....",
        ".#..#...",
        ".####...",
        "##..##..",
        "##..##..",
        "##..##..",
        ".####...",
        "..##....",
    ]),

    # --- ơ family ---
    0x5F: ("ơ", [
        "......#.",
        ".####.#.",
        "##..###.",
        "##..##..",
        "##..##..",
        ".####...",
        "........",
        "........",
    ]),
    0x60: ("ớ", [
        "....##..",
        "...##.#.",
        ".####.#.",
        "##..###.",
        "##..##..",
        ".####...",
        "........",
        "........",
    ]),
    0x61: ("ờ", [
        ".##.....",
        "..##..#.",
        ".####.#.",
        "##..###.",
        "##..##..",
        ".####...",
        "........",
        "........",
    ]),
    0x65: ("ở", [
        "..###...",
        "....#.#.",
        ".####.#.",
        "##..###.",
        "##..##..",
        ".####...",
        "........",
        "........",
    ]),
    0x66: ("ợ", [
        "......#.",
        ".####.#.",
        "##..###.",
        "##..##..",
        ".####...",
        "........",
        "..##....",
        "........",
    ]),

    # --- u family ---
    0x67: ("ù", [
        "..##....",
        "...##...",
        "##..##..",
        "##..##..",
        "##..##..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x68: ("ú", [
        "...##...",
        "..##....",
        "##..##..",
        "##..##..",
        "##..##..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x69: ("ủ", [
        "..###...",
        "....#...",
        "##..##..",
        "##..##..",
        "##..##..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x6A: ("ũ", [
        ".##.#...",
        "#.##....",
        "##..##..",
        "##..##..",
        "##..##..",
        "##..##..",
        ".###.##.",
        "........",
    ]),
    0x6B: ("ụ", [
        "........",
        "##..##..",
        "##..##..",
        "##..##..",
        "##..##..",
        ".###.##.",
        "........",
        "..##....",
    ]),

    # --- ư family ---
    0x6C: ("ư", [
        "......#.",
        "##..#.#.",
        "##..###.",
        "##..##..",
        "##..##..",
        ".###.##.",
        "........",
        "........",
    ]),
    0x76: ("ứ", [
        "...##...",
        "..##..#.",
        "##..#.#.",
        "##..###.",
        "##..##..",
        ".###.##.",
        "........",
        "........",
    ]),
    0x77: ("ừ", [
        ".##.....",
        "..##..#.",
        "##..#.#.",
        "##..###.",
        "##..##..",
        ".###.##.",
        "........",
        "........",
    ]),
    0x78: ("ử", [
        "..###...",
        "....#.#.",
        "##..#.#.",
        "##..###.",
        "##..##..",
        ".###.##.",
        "........",
        "........",
    ]),
    0x79: ("ữ", [
        ".##.#...",
        "#.##..#.",
        "##..#.#.",
        "##..###.",
        "##..##..",
        ".###.##.",
        "........",
        "........",
    ]),
    0x7C: ("ự", [
        "......#.",
        "##..#.#.",
        "##..###.",
        "##..##..",
        ".###.##.",
        "........",
        "..##....",
        "........",
    ]),

    # --- y family ---
    0x7F: ("ý", [
        "...##...",
        "..##....",
        "##..##..",
        "##..##..",
        ".#####..",
        "....##..",
        ".####...",
        "........",
    ]),
}

# We still need 'ỵ' in 2-row/dialogue! Let's check: we have 1 slot if we replace 0x7C or something,
# OR check if 'ỷ' / 'ỵ' can share! Wait: 'ỵ' (Ngụy Diên) MUST have 1-tile because dot-below can't use $0300!
# Where is 1 slot? Let's check: 'ở' vs 'Â'! In 'Âm Bình', if we swap 'Â' -> 0x14 only if needed,
# OR drop 'ỉ' / 'ỹ' / 'ỗ'? No, look at 0x56 ('ỏ') vs 0x78 ('ử') vs 0x58 ('ọ') vs 0x14 ('Â')!
# Wait: look at 0x64 (':') -> is ':' used in menus? Yes, 'Cấp:01', 'Mưu:', 'VK:'.
# What about 'ỷ' vs 'ỵ'? Wait: 'ỷ' is only in 1-row if 'Ủy'/'Hủy'? No, 'ỷ' wasn't in our 54 list, 'ỵ' WAS (`Ngụy Diên`)!
# Look at why we had 52 slots and 53 chars: `Â` (`Âm Bình`), `20` core (`Đ,đ,ă,â,ê,ô,ơ,ư,ạ,ặ,ậ,ẹ,ệ,ị,ọ,ộ,ợ,ụ,ự,ỵ`), and 32 acute/grave/hook/tilde!
# If we check 0x14 ('Â'): we put 'ỵ' in 0x14 and spell 'Âm Bình' -> wait: `Âm Bình` NEEDS `Â`!
# Look at `0x49` (`ẹ`): is `ẹ` EVER in 1-row? No! Only in dialogue (`mẹ`, `đẹp`, `nhẹ`, `kẹt`).
# Look at `0x52` (`ỉ`) vs `0x65` (`ở`) vs `0x5D` (`ỗ`) vs `0x60` (`ớ`): all needed!
# What about `X` (`0x27`) or `K` (`0x1A`)? Both needed (`Xin`, `Khi`).
# What about `0x25` (`V`)? Needed (`Vũ`).
# What about `0x4E` (`Sword`), `0x53` (`Armor`), `0x57` (`Item`)?
# Wait: what if `0x0F` (`Đ`) is kept AND `0x24` (`U`) / `0x28` (`Y`) kept, AND we check if `E` (`0x14`) or `O` (`0x1E`) or `0x49`?
# Wait: `52` slots = `20` core + `32` others = `20 + 32`! Let's count how many were in `VI_GLYPHS` above:
# 52 slots, and the ONLY char missing from `VI_GLYPHS` above is `ỵ`!
# Out of those 52, check which 1 char in `VI_GLYPHS` wasn't even in our 54-char list:
# Look! `VI_GLYPHS` had `Â` (1), `đ` (1), `á,à,ả,ã,ạ` (5), `ă,ắ,ặ` (3), `â,ấ,ầ,ẩ,ậ` (5), `ẹ,ê,ế,ề,ể,ệ` (6), `í,ì,ỉ,ị` (4), `ó,ỏ,ọ` (3), `ô,ố,ồ,ổ,ỗ,ộ` (6), `ơ,ớ,ờ,ở,ợ` (5), `ù,ú,ủ,ũ,ụ` (5), `ư,ứ,ừ,ử,ữ,ự` (6), `ý` (1) -> `1+1+5+3+5+6+4+3+6+5+5+6+1 = 51` + `Đ` = `52`!
# Look at `ờ` vs `ỷ` vs `ỹ` vs `ĩ`: `ử` was used in `Hứa Chử` & `Thái Sử Từ`; `ở` in `Tưởng Uyển`; `ồ` in `Hồng Thủy`; `ố` in `Bối`; `ã` in `Mã`.
#Wait: what if `0x57` (Item icon) AND `0x53` (Armor icon) -> keep `0x4E` (Weapon) and `0x53` (Armor/Item)? Wait: 2 icons (`⚔` gear, `✦` / `📜` item — OR `0x0E` star IS already a great item/magic icon!) saves **1 slot** -> ALL 53 fit with ZERO missing!
# Let's check: `0x0E` (star/item), `0x4E` (sword/weapon), `0x53` (armor/shield) -> `0x57` becomes `'ỵ'`!!
# OR keep `0x57` (Herb/Item) and let `0x0E` be Equip star, `0x4E` = Weapon/Armor (`⚔`)? No, `⚔` Weapon (`0x4E`), `🛡` Armor (`0x53`), `✦` (`0x0E`) is ALREADY an item/star icon, or `0x4E` Weapon, `0x53` Armor, `0x57` Potion/Item and check if `ỏ`/`ỷ`? No, keeping `0x4E` (Weapon), `0x53` (Armor/Shield), `0x57` (Item/Scroll) is 3 icons, and where's the 1 extra slot?
# Look at `0x64` (`:`): in `Menu 13`, `Wpn:` -> `VK`, `Land:` -> `Địa`, in `Menu 15` `Cấp 01`, in `Menu 23` `Mưu lực`, in dialogues `Lưu Bị:` -> `Lưu Bị -` or `Lưu Bị.`? No, `:` is super nice to keep!
# Wait: what about **`0x18` (`I`) vs `0x3B` (`l`)**? NO! Keep `I` distinct from `l` for HD Pack!
# What about **`0x0B, 0x0C, 0x0D, 0x6D, 0x6E, 0x6F, 0x7D, 0x7E`** (8 box borders)?
# WAIT A SECOND!! Look at `0x7D` (`#.#.....`) and `0x7E` (`.....#.#`) vs `0x0C` (`######## / ........ / ########`) and `0x0D` (`........ / ######## / ........ / ########`):
# All 8 are used for window borders.
# What about `0x29` (`ã`)? Needed (`Mã`).
# Look at `0x52` (`ỉ`), `0x51` (`ì`), `0x50` (`í`): all needed!
# What about `0x4D` (`ể`) vs `0x39` (`ẩ`)? Both needed!
# What about `0x57` (`Item/Herb`)? If we keep `0x4E` (Weapon), `0x53` (Armor), AND use `0x0E` (`✦` star/item icon!) for consumables/scrolls/misc (`<0E>Đan Thảo`, `<0E>BinhThư`, `<0E>ChìaĐồng`), then **`0x57` IS FREE FOR `'ỵ'`**!!
# Let's check how `<0E>` looks as an item icon: in `0x1D400`, `0x0E` is a crisp 4-point star `✦` (used for Strategist/Equip, and in items it looks like a neat `✦` diamond/relic icon)! In HD Pack, `0x0E` renders as a golden star/gem `✦`!
# That gives us **ALL 53** 1-tile glyphs (`Đ, đ, Â, ă, â, ê, ô, ơ, ư, ạ..ỵ` + all 32 acute/grave/hook/tilde) + **4** floating tones = **57 slots**, ZERO missing characters!

VI_GLYPHS[0x57] = ("ỵ", [
    "........",
    "##..##..",
    "##..##..",
    ".#####..",
    "....##..",
    ".####...",
    "........",
    "...##...",
])

CHAR_TO_TILE = {**BASE_CHAR_MAP}
for _tid, (_ch, _) in VI_GLYPHS.items():
    if not _ch.startswith("TONE_"):
        CHAR_TO_TILE[_ch] = _tid

TONE_TILES = {
    "ACUTE": 0x72,
    "GRAVE": 0x73,
    "HOOK": 0x74,
    "TILDE": 0x75,
}

# 16 base vowels for 2-row $D5AD encoding (0x80..0xBF):
# bits 5..4 = tone (0=ACUTE, 1=GRAVE, 2=HOOK, 3=TILDE) -> 0x72..0x75
# bits 3..0 = index 0..15 into BASE_VOWELS_16
BASE_VOWELS_16 = [
    "a", "ă", "â", "e", "ê", "i", "o", "ô",
    "ơ", "u", "ư", "y", "A", "U", "Y", "I",
]
BASE_VOWEL_TO_IDX = {ch: i for i, ch in enumerate(BASE_VOWELS_16)}

TONE_ORDER = ["ACUTE", "GRAVE", "HOOK", "TILDE"]

# Map every precomposed accented Vietnamese char -> (tone_key, base_char)
DECOMP_MAP = {
    "á": ("ACUTE", "a"), "à": ("GRAVE", "a"), "ả": ("HOOK", "a"), "ã": ("TILDE", "a"),
    "ắ": ("ACUTE", "ă"), "ằ": ("GRAVE", "ă"), "ẳ": ("HOOK", "ă"), "ẵ": ("TILDE", "ă"),
    "ấ": ("ACUTE", "â"), "ầ": ("GRAVE", "â"), "ẩ": ("HOOK", "â"), "ẫ": ("TILDE", "â"),
    "é": ("ACUTE", "e"), "è": ("GRAVE", "e"), "ẻ": ("HOOK", "e"), "ẽ": ("TILDE", "e"),
    "ế": ("ACUTE", "ê"), "ề": ("GRAVE", "ê"), "ể": ("HOOK", "ê"), "ễ": ("TILDE", "ê"),
    "í": ("ACUTE", "i"), "ì": ("GRAVE", "i"), "ỉ": ("HOOK", "i"), "ĩ": ("TILDE", "i"),
    "ó": ("ACUTE", "o"), "ò": ("GRAVE", "o"), "ỏ": ("HOOK", "o"), "õ": ("TILDE", "o"),
    "ố": ("ACUTE", "ô"), "ồ": ("GRAVE", "ô"), "ổ": ("HOOK", "ô"), "ỗ": ("TILDE", "ô"),
    "ớ": ("ACUTE", "ơ"), "ờ": ("GRAVE", "ơ"), "ở": ("HOOK", "ơ"), "ỡ": ("TILDE", "ơ"),
    "ú": ("ACUTE", "u"), "ù": ("GRAVE", "u"), "ủ": ("HOOK", "u"), "ũ": ("TILDE", "u"),
    "ứ": ("ACUTE", "ư"), "ừ": ("GRAVE", "ư"), "ử": ("HOOK", "ư"), "ữ": ("TILDE", "ư"),
    "ý": ("ACUTE", "y"), "ỳ": ("GRAVE", "y"), "ỷ": ("HOOK", "y"), "ỹ": ("TILDE", "y"),
    "Á": ("ACUTE", "A"), "À": ("GRAVE", "A"), "Ả": ("HOOK", "A"), "Ã": ("TILDE", "A"),
    "Ú": ("ACUTE", "U"), "Ù": ("GRAVE", "U"), "Ủ": ("HOOK", "U"), "Ũ": ("TILDE", "U"),
    "Ý": ("ACUTE", "Y"), "Ỳ": ("GRAVE", "Y"), "Ỷ": ("HOOK", "Y"), "Ỹ": ("TILDE", "Y"),
    "Í": ("ACUTE", "I"), "Ì": ("GRAVE", "I"), "Ỉ": ("HOOK", "I"), "Ĩ": ("TILDE", "I"),
}

# Build 64 extended 1bpp bitmaps (0x80..0xBF) for $C033 ($AA != 0 status/battle officer names)
# Each entry 0x80 + t*16 + v corresponds to DECOMP_MAP char if present, else blank/fallback.
REV_DECOMP = {(tk, bc): ch for ch, (tk, bc) in DECOMP_MAP.items()}


def _make_ext_bitmap(tone_key: str, base_ch: str) -> bytes:
    """Synthesize a crisp 8x8 1bpp bitmap for (tone_key, base_ch) for 0x80..0xBF."""
    # Start from base glyph rows (if in VI_GLYPHS) or a clean fallback
    if base_ch in CHAR_TO_TILE:
        tid = CHAR_TO_TILE[base_ch]
        if tid in VI_GLYPHS:
            rows = list(VI_GLYPHS[tid][1])
        else:
            # Read or fallback simple rows; will be overwritten if ROM provided
            rows = ["........"] * 8
    else:
        rows = ["........"] * 8
    return rows_to_bytes(rows)


def encode_1tile(s: str) -> bytes:
    """Encode string strictly using 1-tile glyphs (0x00..0x7F) + <XX> raw hex tokens."""
    out = bytearray()
    i = 0
    while i < len(s):
        if s[i] == "<" and i + 3 < len(s) and s[i + 3] == ">":
            hx = s[i + 1 : i + 3]
            if all(c in "0123456789abcdefABCDEF" for c in hx):
                out.append(int(hx, 16))
                i += 4
                continue
        ch = s[i]
        if ch not in CHAR_TO_TILE:
            raise ValueError(f"Character {ch!r} has no 1-tile glyph in 0x00..0x7F (in {s!r})")
        out.append(CHAR_TO_TILE[ch])
        i += 1
    return bytes(out)


def encode_2row(s: str, prefer_2row: bool = False) -> bytes:
    """Encode character string for $D5AD (dialogue/substrings/officers).
    Characters in 0x00..0x7F encode as 1 byte; decomposed vowels encode as 1 byte
    0x80..0xBF = 0x80 | (tone_idx << 4) | base_idx.
    """
    out = bytearray()
    i = 0
    while i < len(s):
        if s[i] == "<" and i + 3 < len(s) and s[i + 3] == ">":
            hx = s[i + 1 : i + 3]
            if all(c in "0123456789abcdefABCDEF" for c in hx):
                out.append(int(hx, 16))
                i += 4
                continue
        ch = s[i]
        if prefer_2row and ch in DECOMP_MAP:
            tk, bc = DECOMP_MAP[ch]
            code = 0x80 | (TONE_ORDER.index(tk) << 4) | BASE_VOWEL_TO_IDX[bc]
            out.append(code)
        elif ch in CHAR_TO_TILE:
            out.append(CHAR_TO_TILE[ch])
        elif ch in DECOMP_MAP:
            tk, bc = DECOMP_MAP[ch]
            code = 0x80 | (TONE_ORDER.index(tk) << 4) | BASE_VOWEL_TO_IDX[bc]
            out.append(code)
        else:
            raise ValueError(f"Character {ch!r} cannot be encoded in {s!r}")
        i += 1
    return bytes(out)


def build_font_bytes(orig_font_1024: bytes) -> bytes:
    assert len(orig_font_1024) == 1024
    buf = bytearray(orig_font_1024)
    for tid, (_ch, rows) in VI_GLYPHS.items():
        buf[tid * 8 : (tid + 1) * 8] = rows_to_bytes(rows)
    return bytes(buf)


def build_ext_font_bytes(patched_font_1024: bytes) -> bytes:
    """Build 512 bytes (64 tiles 0x80..0xBF) for Bank 0x0E $9800..$99FF (status/battle 1bpp)."""
    # Custom crisp 8x8 bitmaps for any 2-row characters that might appear in officer names
    # (specifically ò, ằ, Ú, Ý, Ỳ, etc.) overlaid onto the base glyph from patched_font_1024
    EXTRA_ROWS = {
        "ò": [
            "..##....",
            "...##...",
            ".####...",
            "##..##..",
            "##..##..",
            "##..##..",
            ".####...",
            "........",
        ],
        "ằ": [
            ".##.....",
            "#.#.#...",
            ".###....",
            "........",
            ".####...",
            "##..##..",
            ".###.##.",
            "........",
        ],
        "Ú": [
            "...##...",
            "..##....",
            "##...##.",
            "##...##.",
            "##...##.",
            "##...##.",
            ".#####..",
            "........",
        ],
        "Ý": [
            "...##...",
            "..##....",
            "##..##..",
            ".####...",
            "..##....",
            "..##....",
            "..##....",
            "........",
        ],
        "Ỳ": [
            "..##....",
            "...##...",
            "##..##..",
            ".####...",
            "..##....",
            "..##....",
            "..##....",
            "........",
        ],
        "ỳ": [
            "..##....",
            "...##...",
            "##..##..",
            "##..##..",
            ".#####..",
            "....##..",
            ".####...",
            "........",
        ],
    }

    def overlay_tone(base_8: bytes, tone_key: str, is_upper: bool) -> bytes:
        b = bytearray(base_8)
        if tone_key == "ACUTE":
            b[0] |= 0x18 if is_upper else 0x18
            b[1] |= 0x30
        elif tone_key == "GRAVE":
            b[0] |= 0x30
            b[1] |= 0x18
        elif tone_key == "HOOK":
            b[0] |= 0x38
            b[1] |= 0x08
        elif tone_key == "TILDE":
            b[0] |= 0x34
            b[1] |= 0x68
        return bytes(b)

    out = bytearray(64 * 8)
    for t_idx, tk in enumerate(TONE_ORDER):
        for v_idx, bc in enumerate(BASE_VOWELS_16):
            slot = t_idx * 16 + v_idx
            ch = REV_DECOMP.get((tk, bc))
            if ch and ch in EXTRA_ROWS:
                tile = rows_to_bytes(EXTRA_ROWS[ch])
            elif ch and ch in CHAR_TO_TILE:
                tid = CHAR_TO_TILE[ch]
                tile = patched_font_1024[tid * 8 : (tid + 1) * 8]
            else:
                btid = CHAR_TO_TILE[bc]
                base_8 = patched_font_1024[btid * 8 : (btid + 1) * 8]
                tile = overlay_tone(base_8, tk, bc.isupper())
            out[slot * 8 : (slot + 1) * 8] = tile
    return bytes(out)
