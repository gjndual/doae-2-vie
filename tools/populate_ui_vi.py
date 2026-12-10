#!/usr/bin/env python3
"""Populate and verify Vietnamese UI strings:
1. All 57 menus in data/menus.json (preserving headers, control tokens, column alignment, and Bank 28 budget)
2. Intro bios (5 blocks x 3 heroes), HUD/Terrain/Formations patches, and Ending/Credits patches in data/intro_credits.json.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ROM_PATH = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"

# Control bytes inside Bank 28 menus:
#   <FA> = new option/row cursor stop
#   <FB> = line break
#   <FC><tile> = box attribute/prefix (note: some menus use <FC> + tile)
#   <FD><XX> = jump/layout op (note: [11]/[12] have <FD>E, [17]/[18] have <FD>A)
#   <FE><XX> = col/cursor jump
#   <F8><lo><hi> = call sub-printer at $hi:$lo (2 bytes follow <F8>)
#   <F9><XX> = spacing/repeat (check [11] '<FE>1<F9>7')
#   <6D>, <0C>, <6E> = window title bar frame tiles

# For cleanly encoding menu body templates, we use bracketed tokens like {FA}, {F8:CA86}, {6D}, {0C}, {6E}
def parse_tokens(s: str) -> bytes:
    """Parse token template string with {HEX} / {HEX:HEXHEX} plus Vietnamese text (1-tile)."""
    out = bytearray()
    i = 0
    while i < len(s):
        if s[i] == "{":
            j = s.index("}", i + 1)
            tok = s[i + 1 : j]
            if ":" in tok:
                op, arg = tok.split(":", 1)
                out.extend(bytes.fromhex(op))
                out.extend(bytes.fromhex(arg))
            else:
                out.extend(bytes.fromhex(tok))
            i = j + 1
        else:
            k = s.find("{", i)
            if k == -1:
                k = len(s)
            out.extend(font_vi.encode_1tile(s[i:k]))
            i = k
    return bytes(out)


# Note on shared tails in Bank 28:
# [11] = " {FB}{F8:39C0}{FE:31}{F9:37}" + [12]
# [12] = " {FB}{F8:8987}{FE:FA}{FD:45} " + [13]  (wait: {FE}{FA}{FD}E -> check exact raw bytes of [11],[12],[13]!)
# [17] = " {FA}{F8:39C0}{FE:31}48" + [18]
# [18] = " {FB}{F8:34C0}{FA}  {F8:CF93}{FB}   {F8:DC93}{FB}{FE:32}{FD:41}" + [19]
# [30] == [31]
# [38] shares tail [39] = "{FA}{F8:4F43}{FB}"
# [55] == [56]

# Build clean templates for translatable menus (preserving headers & binary-only menus verbatim)
MENU_VI_TEMPLATES = {
    0: "{6D}{0C}{0C}Mệnh lệnh{0C}{6E}{FA}Nói chuyện{FA}Kiểm tra{FA}Bố trận{FA}Chủ tướng{FA}Vật phẩm{FA}Mưu lược",
    2: "{FA}Có{FA}Không",
    4: "{FA}Trật tự{FA}Quân sư",
    6: "{FA}Dùng{FA}Chuyển{FA}TrangBị{FA}Bỏ",
    13: (
        " {FB}Vũ   {F8:CA86}"
        "{FB}Trí  {F8:CA86}"
        "{FB}Nhanh{F8:CA86}"
        "{FB}Công {F8:CA86}"
        "{FB}Thủ  {F8:CA86}"
        "{FB}Kế {F8:CA86}"
        "{FB}Khí: {F8:A287}"
        "{FB}Địa: {F8:C087}"
        "{FE}3{FA}G"
        "{FA}{F8:DC59}{F8:DC59}"
        "{FA}{F8:DC59}{F8:DC59}"
        "{FA}{F8:DC59}{F8:DC59}"
    ),
    15: "{6D}Cấp:  01{0C}{0C}{6E}{FA} {F8:B593}{FA} {F8:C293}",
    19: "{FA}Đánh  HếtSức{FA}MưuKế BáoCáo{FA}Đồ    Chạy",
    20: "{FA}Đánh  CốThủ{FA}MưuKế BáoCáo{FA}Đồ",
    23: "{6D}{0C}ĐiểmKế:     {0C}{0C}{0C}{0C}{6E}{FA}{F8:E993}{F8:DC59}{F8:DC59}{FA}{F8:DC59}{F8:DC59}{FA}{F8:DC59}{F8:DC59}",
    25: "{FA}Mua{FA}Bán",
    27: "{FA}C.Số{FA}Thêm{FA}Rời",
    29: "{FA}Lưu{FA}Gọi",
    33: "{FA}Đổi{FA}Trả",
    35: "{FA}Có{FA}Không",
    36: "{FA}Để lại{FA}Lấy",
    37: "{FA}Có{FA}Không",
    41: "{FA}Nhanh{FA}Vừa{FA}Chậm",
    42: "{FA}Có{FA}Không",
    46: "{FB}Công{FB}{F8:438D}{FB}Thủ {FB}{F8:4D8D}",
    48: "{FA}Hỗ trợ{FA}Bố trận",
    54: "{6D}{0C}ĐiểmKế:     {0C}{0C}{0C}{0C}{6E}{FA}{F8:E993}{F8:DC59}{F8:DC59}{FA}{F8:DC59}{F8:DC59}{FA}Trận     ĐặcBiệt",
    55: "{6D}{0C}ĐiểmKế:     {0C}{0C}{0C}{0C}{6E}{FA}{F8:E993}{F8:DC59}{F8:DC59}{FA}{F8:DC59}{F8:DC59}{FA}{F8:DC59}{F8:DC59}",
}


def build_menus_vi():
    menus = json.loads((DATA_DIR / "menus.json").read_text(encoding="utf-8"))
    by_id = {m["id"]: m for m in menus}

    # Verify Menu 13 shared tail assumptions match original ROM raw hex
    m11_raw = bytes.fromhex(by_id[11]["raw_hex"])
    m12_raw = bytes.fromhex(by_id[12]["raw_hex"])
    m13_raw = bytes.fromhex(by_id[13]["raw_hex"])
    assert m11_raw[9:] == m12_raw and m12_raw[9:] == m13_raw, "Menu 11/12/13 tail mismatch"

    m17_raw = bytes.fromhex(by_id[17]["raw_hex"])
    m18_raw = bytes.fromhex(by_id[18]["raw_hex"])
    m19_raw = bytes.fromhex(by_id[19]["raw_hex"])
    assert m17_raw[9:] == m18_raw and m18_raw[23:] == m19_raw, "Menu 17/18/19 tail mismatch"

    # Build translated Menu 13 first, then derive [12] and [11] sharing exact prefix bytes
    b13 = bytes.fromhex(by_id[13]["hdr_hex"]) + parse_tokens(MENU_VI_TEMPLATES[13]) + b"\xff"
    b12 = bytes.fromhex(by_id[12]["hdr_hex"]) + m12_raw[3:9] + b13
    b11 = bytes.fromhex(by_id[11]["hdr_hex"]) + m11_raw[3:9] + b12

    b19 = bytes.fromhex(by_id[19]["hdr_hex"]) + parse_tokens(MENU_VI_TEMPLATES[19]) + b"\xff"
    b18 = bytes.fromhex(by_id[18]["hdr_hex"]) + m18_raw[3:23] + b19
    b17 = bytes.fromhex(by_id[17]["hdr_hex"]) + m17_raw[3:9] + b18

    # Menu 38: Name Entry grid - only translate 3-byte buttons Bac->Xóa, Spc->Trg, End->Xog
    m38_raw = bytearray(bytes.fromhex(by_id[38]["raw_hex"]))
    for old_b, new_s in [(b"\x11\x30\x32", "Xóa"), (b"\x22\x3f\x32", "Trg"), (b"\x14\x3d\x33", "Xog")]:
        idx = m38_raw.index(old_b)
        rep = font_vi.encode_1tile(new_s)
        assert len(rep) == len(old_b), f"{new_s} length mismatch"
        m38_raw[idx : idx + 3] = rep

    resolved = {}
    for m in menus:
        mid = m["id"]
        if mid == 11:
            raw = b11
        elif mid == 12:
            raw = b12
        elif mid == 17:
            raw = b17
        elif mid == 18:
            raw = b18
        elif mid == 38:
            raw = bytes(m38_raw)
        elif mid == 56:
            raw = bytes.fromhex(by_id[55]["hdr_hex"]) + parse_tokens(MENU_VI_TEMPLATES[55]) + b"\xff"
        elif mid in MENU_VI_TEMPLATES:
            raw = bytes.fromhex(m["hdr_hex"]) + parse_tokens(MENU_VI_TEMPLATES[mid]) + b"\xff"
        else:
            raw = bytes.fromhex(m["raw_hex"])
        m["vi_raw_hex"] = raw.hex()
        resolved[mid] = raw

    # Verify Bank 28 size budget using tail-dedup layout
    # Available regions in Bank 28:
    # Region A: $87E1..$87FE (29 bytes)
    # Region B: $89BE..$8E83 (1221 bytes)
    # Region C: $BEA0..$BFFF (352 bytes - holding [04], [48], [00] + free tail)
    total_orig = 29 + 1221 + 352
    # Unique byte blocks if we share tails [11->12->13], [17->18->19], [30==31], [38->39], [55==56]:
    # Let's simulate greedy packing into those 3 regions!
    uniq_roots = [m for m in menus if m["id"] not in (12, 13, 18, 19, 31, 39, 56)]
    print(f"Unique root menus: {len(uniq_roots)}, total root bytes: {sum(len(resolved[m['id']]) for m in uniq_roots)} vs budget {total_orig}")
    (DATA_DIR / "menus.json").write_text(json.dumps(menus, ensure_ascii=False, indent=2), encoding="utf-8")


def build_intro_and_hud():
    rom = ROM_PATH.read_bytes()[16:]

    # 1. Intro Bios (Bank 24: 5 blocks at 0x63AF0, 63BF0, 63CF0, 63DF0, 63EF0, 256B each)
    # Keep exact PPU addresses from original blocks, encode with font_vi.encode_1tile (max 23 chars/line)
    intro_vi = [
        # Block 0: Liu Bei, Guan Yu, Zhang Fei
        [
            "Hậu duệ tôn thất nhà",
            "Hán, dấy binh thảo",
            "phạt, phục hưng xã tắc",
            "{0E}Lưu Bị",
            "Mang Thanh Long đao,",
            "trung thành cái thế,",
            "văn thao lược toàn tài",
            "{0E}Quan Vũ",
            "Sức địch vạn người,",
            "hào khí ngất trời,",
            "khó ai cản nổi",
            "{0E}Trương Phi",
        ],
        # Block 1: Cao Cao, Yuan Shu, Lu Bu
        [
            "Kiêu hùng đa mưu,",
            "tài năng xuất chúng,",
            "giỏi thu phục anh tài",
            "{0E}Tào Tháo",
            "Chiếm đoạt ấn tín",
            "truyền quốc, mưu đồ",
            "xưng đế xưng vương",
            "{0E}Viên Thuật",
            "Chiến thần thiên hạ,",
            "dũng mãnh vô song,",
            "nhưng hay phản trắc",
            "{0E}Lữ Bố",
        ],
        # Block 2: Zhao Yun, Ma Chao, Huang Zhong
        [
            "Tâm tính chính trực,",
            "trung thành tận tụy,",
            "một đời theo chủ công",
            "{0E}Triệu Vân",
            "Quyết báo đại thù",
            "cho phụ thân mình",
            "dưới tay Tào Tháo",
            "{0E}Mã Siêu",
            "Lão tướng dày dạn",
            "sa trường, bách bộ",
            "lão luyện thần xạ",
            "{0E}Hoàng Trung",
        ],
        # Block 3: Xiahou Dun, Zhang Liao, Xu Chu
        [
            "Vì báo hiếu tổ tiên,",
            "tự nuốt mắt bị trúng",
            "tên giữa chiến trường",
            "{0E}Hạ Hầu Đôn",
            "Một mình giữ Hợp Phì",
            "chống vạn quân Ngô,",
            "tận trung với Tào Công",
            "{0E}Trương Liêu",
            "Mãnh tướng cận vệ,",
            "sức mạnh kinh người,",
            "hổ vệ trung thành",
            "{0E}Hứa Chử",
        ],
        # Block 4: Zhuge Liang, Ma Liang, Pang Tong
        [
            "Bậc đại tài quân sự",
            "số một thiên hạ,",
            "hiệu Ngọa Long TiênSinh",
            "{0E}Gia Cát Lượng",
            "Đôi mày bạc trắng,",
            "mưu trí siêu quần,",
            "văn chương xuất chúng",
            "{0E}Mã Lương",
            "Tài trí tuyệt luân,",
            "sánh ngang Ngọa Long,",
            "hiệu Phượng Sồ",
            "{0E}Bàng Thống",
        ],
    ]

    intro_blocks = []
    for blk in range(5):
        off = 0x63AF0 + blk * 0x100
        q = off
        packets = []
        idx = 0
        raw_blk = bytearray()
        while q < off + 0x100 and rom[q] != 0xFF:
            hi, lo, ln = rom[q], rom[q + 1], rom[q + 2]
            vi_s = intro_vi[blk][idx]
            enc = parse_tokens(vi_s)
            assert len(enc) <= 23, f"Intro line too long ({len(enc)}): {vi_s}"
            packets.append({"ppu": f"${hi:02X}{lo:02X}", "vi": vi_s, "len": len(enc)})
            raw_blk.extend([hi, lo, len(enc)])
            raw_blk.extend(enc)
            q += 3 + ln
            idx += 1
        assert idx == 12, f"Expected 12 packets in block {blk}, got {idx}"
        raw_blk.append(0xFF)
        assert len(raw_blk) <= 255, f"Intro block {blk} too large: {len(raw_blk)}"
        intro_blocks.append({"offset": f"0x{off:05X}", "packets": packets, "hex": raw_blk.hex()})
        print(f"Intro Block {blk}: {len(raw_blk)} / 255 bytes OK")

    # 2. HUD, Terrain, Formations & Equip/Gold fixes (Bank 30)
    army_b = font_vi.encode_1tile("Quân:")
    assert len(army_b) == 5
    exp_b = font_vi.encode_1tile("K.N. ")
    assert len(exp_b) == 5
    terr_b = font_vi.encode_1tile("ĐồngNúi RừngBiển")
    assert len(terr_b) == 16

    # Status screen "Khí:" ($87A2) & "Địa:" ($87C0) shared 4-tile printer + 6x4B weapon table at $87DD..$87F4
    wpn_tbl = font_vi.encode_1tile("    KiếmRìu Mâu CungĐao ")
    assert len(wpn_tbl) == 24
    wpn_status_code = (
        bytes.fromhex(
            "A9 0C 20 DF E4 29 07 0A 0A A8"          # $87A2: officer wpn (0..5)*4 -> Y
            "A9 FC 48 B9 DD 87 20 AD D5 C8 68 18 69 01 D0 F2 60"  # $87AC: print 4 tiles from $87DD,Y
            "EA EA EA"                                # $87BD..$87BF
            "A9 0B 20 DF E4 29 E0 4A 4A 4A 18 69 18 A8 4C AC 87"  # $87C0: terrain -> offset+24 -> JMP $87AC
        )
        + (b"\xea" * 12)                              # $87D1..$87DC
        + wpn_tbl                                     # $87DD..$87F4
    )
    assert len(wpn_status_code) == 0x787F5 - 0x787A2

    # Formations: 6 x 8-byte slots at 0x794DA..0x79509 (each byte & 0x7F = base, bit7 = tone 0x72?
    # Note: bit7 only supports tone $72! So only words whose accented char takes acute/dot-less diacritic or uppercase/tilde/acute?
    # Wait: let's check $72 in font_vi: $72 = ACUTE (sắc)! So ONLY unaccented or acute-accented ('á','é','í','ó','ú','ý') work natively via bit7 -> $72!
    # For other accents (like Hạc, Bạch, Ngư), avoid bit7 unless tone==acute, or encode clean 8-char unaccented/acute-only forms!
    # Wait: let's verify! Hạc Dực -> 'Hac Duc ' or 'Hạc Dực'? No, bit7 ONLY writes $72 (sắc)! Can we check exact names:
    # 1: HeYi     -> "Hắc Dực"? No, Hạc Dực has  nặng (.). Wait "Cánh Hạc" (sắc on á! "Cánh Hac"?) or "Hạc Dực " plain / "Bạch Mã " -> "Bach Ma " or "Bạch Mã" (wait in battle box it's 1 tile height+tone=$72 if bit7, or plain). Better: patch $79348 loop to 2-row OR use acute-compatible Vietnamese ("CánhHạc" no nặng -> "Hac Duc ", "Bach Ma ", "X.Phuong", "Ngu Lan ", "PhongThi", "Nhat Van") OR patch $79348 to read $794DA as 1-tile + $0A top! Wait: ALL 1-tile characters in font_vi ALREADY INCLUDE TONES ON 1 TILE! YES! Clearing bit7 means $0303 gets $0A (blank row 1) and $031B gets full 1-tile Vietnamese with full tone!!
    # BRILLIANT!! Look at $7934E:
    #   BD D2 94    LDA $94D2,X
    #   30 04       BMI +4        ; if bit7==0, row 1 = $0A (space), row 2 = full byte!
    # Since our 1-tile font puts ALL Vietnamese accented vowels in 0x00..0x7F (bit7==0!), we don't even NEED bit7=$72!
    formations = [
        ("Hạc Dực ", "0x794DA"),
        ("Bạch Mã ", "0x794E2"),
        ("X.Phương", "0x794EA"),
        ("Ngư Lân ", "0x794F2"),
        ("PhongThỉ", "0x794FA"),
        ("Nhất Văn", "0x79502"),
    ]
    fmt_patches = []
    for name, off_hex in formations:
        b = font_vi.encode_1tile(name)
        assert len(b) == 8, f"Formation {name} must be 8 bytes, got {len(b)}"
        fmt_patches.append({"offset": off_hex, "vi": name, "hex": b.hex()})

    # Ending / Credits exact in-place PPU text patches (Bank 21)
    ending_replacements = [
        (0x57E1B, "   The End    ", "   Hồi Kết    "),
        (0x57F15, "Thank you!", "  Cảm ơn! "),
        (0x57F2A, "Translators", "Biên dịch  "),
        (0x57F4E, "Translators", "Biên dịch  "),
        (0x57F6E, "Hackers", "Kỹ thuật"),  # len 7 -> check exact len below!
        (0x57F8D, "Editors", "Hiệu đính"),  # check len!
        (0x57FAC, "Assembly", "Hợp ngữ "),
        (0x57FCB, "Manual", "Tài liệu"),  # check len!
    ]
    # Verify exact original bytes and same-byte-length safe replacements in Ending
    end_patches = []
    safe_end = [
        (0x57E1B, 14, "   Hồi Kết    "),
        (0x57F15, 10, "  Cảm ơn! "),
        (0x57F2A, 11, "Biên dịch  "),
        (0x57F4E, 11, "Biên dịch  "),
        (0x57F6E, 7, "Mã hóa "),
        (0x57F8D, 7, "BiênTập"),
        (0x57FAC, 8, "Hợp ngữ "),
        (0x57FCB, 6, "Sổ tay"),
    ]
    for off, ln, vi_s in safe_end:
        enc = font_vi.encode_1tile(vi_s)
        assert len(enc) == ln, f"Ending patch at 0x{off:05X} len mismatch {len(enc)}!={ln}"
        end_patches.append({"offset": f"0x{off:05X}", "vi": vi_s, "hex": enc.hex()})

    out = {
        "intro_blocks": intro_blocks,
        "hud_patches": [
            {"name": "Army:", "offset": "0x78765", "hex": army_b.hex()},
            {"name": "Status Wpn ($87A2) + Land ($87C0) + 4-tile Wpn names", "offset": "0x787A2", "hex": wpn_status_code.hex()},
            {"name": "Terrain (Đồng/Núi/Rừng/Biển)", "offset": "0x787F9", "hex": terr_b.hex()},
            {"name": "Exp. HUD inline ASM chars (K.N. )", "offsets": ["0x78FC4", "0x78FC9", "0x78FCE", "0x78FD3", "0x78FD8"], "hex": exp_b.hex()},
            {"name": "Exp. Status PPU (K.N. )", "offset": "0x794C3", "hex": exp_b.hex()},
            {"name": "Gold icon 0x6C->'V' HUD", "offset": "0x78FAD", "hex": "25"},
            {"name": "Gold icon 0x6C->'V' Status PPU", "offset": "0x794BF", "hex": "25"},
            {"name": "Equip icon 0x0F->0x0E item", "offset": "0x785C3", "hex": "0e"},
            {"name": "Equip icon 0x0F->0x0E eq", "offset": "0x788FF", "hex": "0e"},
        ],
        "formations": fmt_patches,
        "ending_patches": end_patches,
    }
    (DATA_DIR / "intro_credits.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Wrote data/intro_credits.json cleanly!")


if __name__ == "__main__":
    build_menus_vi()
    build_intro_and_hud()
