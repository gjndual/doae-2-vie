#!/usr/bin/env python3
"""Build localized Vietnamese NES ROM: Destiny of an Emperor II (VI).nes"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"
OUT_ROM = ROOT / "Destiny of an Emperor II (VI).nes"
DATA_DIR = ROOT / "data"


def patch_font_and_asm(prg: bytearray):
    """Install 1bpp font, extended 1bpp glyphs, 6502 2-row dialogue hook,
    6x2 officer printer improvements, and Bank 30 icon/HUD fixes."""
    # 1. 1bpp Font (Bank 0x0E $9400..$97FF -> PRG 0x1D400..0x1D7FF)
    orig_font = bytes(prg[0x1D400:0x1D800])
    patched_font = font_vi.build_font_bytes(orig_font)
    assert len(patched_font) == 1024
    prg[0x1D400:0x1D800] = patched_font

    # 2. Relocate Jair's 35B helper ($9800..$9822 -> $9A00..$9A22, PRG 0x1DA00..0x1DA22)
    # Must read from original 0x1D800..0x1D823 BEFORE overwriting 0x1D800 with extended glyphs!
    jair_helper = bytes(prg[0x1D800:0x1D823])
    assert jair_helper[:4] == b"\x86\xf1\xa9\x0a", f"Unexpected Jair helper bytes: {jair_helper[:8].hex()}"
    prg[0x1DA00:0x1DA23] = jair_helper
    # Update Bank 31 $D48C: JSR $9815 -> JSR $9A15, and $C0B2: JSR $9800 -> JSR $9A00
    assert prg[0x7D48C:0x7D48F] == b"\x20\x15\x98"
    prg[0x7D48C:0x7D48F] = b"\x20\x15\x9a"
    assert prg[0x7C0B2:0x7C0B5] == b"\x20\x00\x98"
    prg[0x7C0B2:0x7C0B5] = b"\x20\x00\x9a"

    # Append relocated draw_char body ($C05C..$C0AC, 81B) to Bank 0x0E $9A23 (PRG 0x1DA23)
    draw_body = bytearray(prg[0x7C05C:0x7C0AD])
    assert len(draw_body) == 81 and draw_body[0] == 0xA9 and draw_body[-1] == 0x60
    # When $73 == 0 ($9A4F BNE $9A5E not taken -> Status/6x2 PPU $1400+), original code
    # jumped straight to Mode 2 ($08), leaving old font tiles from $DF93 in Plane 0.
    # Redirect $9A51..$9A5D -> $9A74: first write Mode 1 (Plane 0 = b8, Plane 1 = 00),
    # then write Mode 2 (Plane 1 = b8), yielding clean b8+b8 (Color 3) matching HD font!
    assert draw_body[0x2A:0x3B] == b"\xa5\x73\xd0\x0d\xa5\x3b\x18\x69\x04\x85\x3b\xa5\x3c\x09\x10\x85\x3c"
    draw_body[0x2E:0x3B] = b"\x4c\x74\x9a" + (b"\xea" * 10)
    prg[0x1DA23 : 0x1DA23 + len(draw_body)] = draw_body

    # Helper at Bank 0x0E $9A74..$9A97 (PRG 0x1DA74..0x1DA97, 36B)
    helper_9a74 = bytes.fromhex(
        "A5 10 48 A5 11 48"     # LDA $10; PHA; LDA $11; PHA
        "A5 3C 09 10 85 3C A8"  # LDA $3C; ORA #$10; STA $3C; TAY
        "A5 3B A2 01 20 B2 C5"  # LDA $3B (Mode 1); LDX #$01; JSR $C5B2
        "68 85 11 68 85 10"     # PLA; STA $11; PLA; STA $10
        "A5 3B 18 69 04 85 3B"  # LDA $3B; CLC; ADC #$04 (Mode 2); STA $3B
        "4C 5E 9A"              # JMP $9A5E
    )
    assert len(helper_9a74) == 36
    prg[0x1DA74 : 0x1DA74 + len(helper_9a74)] = helper_9a74

    # 3. Extended 1bpp font (64 tiles 0x80..0xBF -> Bank 0x0E $9800..$99FF, PRG 0x1D800..0x1D9FF)
    ext_font = font_vi.build_ext_font_bytes(patched_font)
    assert len(ext_font) == 512
    prg[0x1D800:0x1D9FF + 1] = ext_font

    # 4. Rewrite Bank 31 $C033..$C0AC (PRG 0x7C033..0x7C0AC, leaving $C0B7+ intact)
    #    - $C033..$C06B (57 bytes): 6x2 officer printer supporting:
    #        * $FE/$FF terminate
    #        * $FC skipped in 6x2 (for "Gia<FC>Cát Lượng" -> "GiaCát" / "Lượng")
    #        * $0A wraps to row 2 col 0 without wasting col 0 space
    #        * $FD prints space on current row without wrapping ("Hạ<FD>Hầu Thượng")
    #        * char drawn via $C063 -> maps Bank 0E, JMP $9A23
    c033_code = bytearray()
    def emit(bs):
        c033_code.extend(bs)

    # PC starts at $C033
    emit(b"\xa9\x0e\x20\xe5\xc6")          # $C033: LDA #$0E; JSR $C6E5
    emit(b"\x20\x00\x9a")                  # $C038: JSR $9A00
    loop_pc = 0xC03B                       # $C03B:
    emit(b"\xa9\x36\x20\xe5\xc6")          # $C03B: LDA #$36; JSR $C6E5
    emit(b"\xb1\xf3")                      # $C040: LDA ($F3),Y
    emit(b"\xc9\xfe")                      # $C042: CMP #$FE
    bcs_done_at = len(c033_code)
    emit(b"\xb0\x00")                      # $C044: BCS $C0B7
    emit(b"\xc9\xfc")                      # $C046: CMP #$FC
    beq_fc_at = len(c033_code)
    emit(b"\xf0\x00")                      # $C048: BEQ next
    emit(b"\xc9\x0a")                      # $C04A: CMP #$0A
    beq_0a_at = len(c033_code)
    emit(b"\xf0\x00")                      # $C04C: BEQ wrap
    emit(b"\xc9\xfd")                      # $C04E: CMP #$FD
    emit(b"\xd0\x02")                      # $C050: BNE draw_call
    emit(b"\xa9\x0a")                      # $C052: LDA #$0A
    jsr_draw_at = len(c033_code)
    emit(b"\x20\x00\xc0")                  # $C054: JSR draw
    next_pc = 0xC033 + len(c033_code)      # $C057: next:
    emit(b"\xc8")                          # $C057: INY
    bne_loop_disp = (loop_pc - (0xC033 + len(c033_code) + 2)) & 0xFF
    emit(bytes([0xD0, bne_loop_disp]))     # $C058: BNE $C03B
    wrap_pc = 0xC033 + len(c033_code)      # $C05A: wrap:
    emit(b"\xa5\xf1\x18\x69\x18\xaa")      # $C05A: LDA $F1; CLC; ADC #$18; TAX
    emit(bytes([0x4C, next_pc & 0xFF, next_pc >> 8]))  # JMP next ($C057)
    draw_pc = 0xC033 + len(c033_code)      # $C063: draw:
    emit(b"\x48\xa9\x0e\x20\xe5\xc6\x4c\x23\x9a")      # PHA; LDA #$0E; JSR $C6E5; JMP $9A23

    # Patch relative/abs targets inside c033_code
    c033_code[bcs_done_at + 1] = (0xC0B7 - (0xC033 + bcs_done_at + 2)) & 0xFF
    c033_code[beq_fc_at + 1] = (next_pc - (0xC033 + beq_fc_at + 2)) & 0xFF
    c033_code[beq_0a_at + 1] = (wrap_pc - (0xC033 + beq_0a_at + 2)) & 0xFF
    c033_code[jsr_draw_at + 1] = draw_pc & 0xFF
    c033_code[jsr_draw_at + 2] = draw_pc >> 8

    end_c033 = 0xC033 + len(c033_code)
    assert end_c033 <= 0xC070, f"c033_code overflowed $C070: ${end_c033:04X}"
    prg[0x7C033 : 0x7C033 + len(c033_code)] = c033_code
    prg[0x7C033 + len(c033_code) : 0x7C070] = b"\xff" * (0xC070 - end_c033)

    # 5. BASE_VOWELS_16 table at $C070..$C07F (PRG 0x7C070..0x7C07F)
    vowels_16 = bytes(font_vi.CHAR_TO_TILE[ch] for ch in font_vi.BASE_VOWELS_16)
    assert len(vowels_16) == 16
    prg[0x7C070:0x7C080] = vowels_16

    # 6. $D5AD 2-row continuation routine at $C080..$C0AC (PRG 0x7C080..0x7C0AC)
    # Handles:
    #   - $FC/$FD -> space 0x0A via JMP $D5C6
    #   - $80..$BF -> tone (0x72..0x75) into $0300,X + base from $C070,Y into $0318,X, preserving Y!
    c080_code = bytearray()
    c080_code.extend(b"\xc9\xfc")          # $C080: CMP #$FC
    bcs_spc_at = len(c080_code)
    c080_code.extend(b"\xb0\x00")          # $C082: BCS is_space
    c080_code.extend(b"\x48")              # $C084: PHA
    c080_code.extend(b"\x4a\x4a\x4a\x4a")  # $C085: LSR x4
    c080_code.extend(b"\x29\x03\x18\x69\x72")  # $C089: AND #3; CLC; ADC #$72
    c080_code.extend(b"\x9d\x00\x03")      # $C08E: STA $0300,X
    c080_code.extend(b"\x68\x29\x0f")      # $C091: PLA; AND #$0F
    c080_code.extend(b"\x9d\x18\x03")      # $C094: STA $0318,X (temp)
    c080_code.extend(b"\x98\x48")          # $C097: TYA; PHA (save caller Y)
    c080_code.extend(b"\xbc\x18\x03")      # $C099: LDY $0318,X
    c080_code.extend(b"\xb9\x70\xc0")      # $C09C: LDA $C070,Y (BASE_VOWELS_16)
    c080_code.extend(b"\x9d\x18\x03")      # $C09F: STA $0318,X
    c080_code.extend(b"\x68\xa8")          # $C0A2: PLA; TAY (restore Y)
    c080_code.extend(b"\xe8\x60")          # $C0A4: INX; RTS
    spc_pc = 0xC080 + len(c080_code)       # $C0A6: is_space:
    c080_code.extend(b"\xa9\x0a\x4c\xc6\xd5")  # LDA #$0A; JMP $D5C6
    c080_code[bcs_spc_at + 1] = (spc_pc - (0xC080 + bcs_spc_at + 2)) & 0xFF
    assert 0xC080 + len(c080_code) <= 0xC0AD
    prg[0x7C080 : 0x7C080 + len(c080_code)] = c080_code
    prg[0x7C080 + len(c080_code) : 0x7C0AD] = b"\xff" * (0xC0AD - (0xC080 + len(c080_code)))

    # 7. Hook $D5AD..$D5CA (PRG 0x7D5AD..0x7D5CA): CMP #$80; BCC $D5C6; JMP $C080
    assert prg[0x7D5AD] == 0x48 and prg[0x7D5C6:0x7D5CB] == b"\x9d\x18\x03\xe8\x60"
    prg[0x7D5AD:0x7D5B4] = b"\xc9\x80\x90\x15\x4c\x80\xc0"
    prg[0x7D5B4:0x7D5C6] = b"\xea" * (0xD5C6 - 0xD5B4)


def patch_static_tables(prg: bytearray):
    """Patch Cities, Tactics, Items, Officers, Title Menu, Menus, Intro Bios, HUD, Formations, Ending."""
    # 1. Cities (Bank 20: 32 fixed 8-byte slots at 0x50467 / 0x50537)
    cities = json.loads((DATA_DIR / "cities.json").read_text(encoding="utf-8"))
    for c in cities:
        off = int(c["prg"], 16)
        enc = font_vi.encode_1tile(c["vi"])
        assert len(enc) <= 8, f"City {c['vi']} > 8 bytes"
        prg[off : off + 8] = enc.ljust(8, b"\x0a")

    # 2. Bank 26: Tactics (55 ptrs at $8640/$8678) + Items (128 ptrs at $8100/$8180)
    b26 = bytearray(prg[0x68000:0x6C000])
    tactics = json.loads((DATA_DIR / "tactics.json").read_text(encoding="utf-8"))
    items = json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8"))

    # Deduplicate by original pointer so identical slots still share addresses
    t_orig = [b26[0x640 + i] | (b26[0x678 + i] << 8) for i in range(55)]
    t_map = {}
    t_cursor = 0x8B96
    for i, t in enumerate(tactics):
        op = t_orig[i]
        if op not in t_map:
            enc = font_vi.encode_1tile(t["vi"]) + b"\xff"
            assert t_cursor + len(enc) <= 0x8E00, "Tactics overflow $8E00"
            t_map[op] = t_cursor
            b26[t_cursor - 0x8000 : t_cursor - 0x8000 + len(enc)] = enc
            t_cursor += len(enc)
        np = t_map[op]
        b26[0x640 + i] = np & 0xFF
        b26[0x678 + i] = np >> 8

    # Remaining Bank 26 free chunks for Items: $8200..$8640, t_cursor..$8E00, $BFC0..$C000
    i_orig = [b26[0x100 + i] | (b26[0x180 + i] << 8) for i in range(128)]
    i_regions = [[0x8200, 0x8640], [t_cursor, 0x8E00], [0xBFC0, 0xC000]]
    i_map = {}
    for i, it in enumerate(items):
        op = i_orig[i]
        if op not in i_map:
            hdr = bytes.fromhex(it["hdr_hex"])
            assert len(hdr) == 2
            enc = hdr + font_vi.encode_1tile(it["vi"]) + b"\xff"
            placed = None
            for reg in i_regions:
                if reg[0] + len(enc) <= reg[1]:
                    placed = reg[0]
                    reg[0] += len(enc)
                    break
            assert placed is not None, f"Bank 26 out of space packing item {i}: {it['vi']}"
            b26[placed - 0x8000 : placed - 0x8000 + len(enc)] = enc
            i_map[op] = placed
        np = i_map[op]
        b26[0x100 + i] = np & 0xFF
        b26[0x180 + i] = np >> 8
    prg[0x68000:0x6C000] = b26

    # 3. Bank 27: Officers (256 ptrs at $9E00/$9F00, records packed in $A0E0..$C000)
    #    plus Generic/Event NPC pointers (112 ptrs at $A000/$A070 -> officers or $BD4C..$BDBE 2-byte pairs).
    b27 = bytearray(prg[0x6C000:0x70000])
    officers = json.loads((DATA_DIR / "officers.json").read_text(encoding="utf-8"))
    o_orig = [b27[0x1E00 + i] | (b27[0x1F00 + i] << 8) for i in range(256)]
    npc_orig = [b27[0x2000 + i] | (b27[0x2070 + i] << 8) for i in range(112)]
    npc_tail_start, npc_tail_end = 0xBD4C, 0xBDBE
    npc_tail_blob = bytes(b27[npc_tail_start - 0x8000 : npc_tail_end - 0x8000])

    o_map = {}
    o_cursor = 0xA0E0
    for i, o in enumerate(officers):
        op = o_orig[i]
        if i == 0xE7:
            op = o_orig[0xE8]  # Repair CTC's broken 0xE7 ptr to share clean 0xE8 record
        if op not in o_map:
            hdr = bytes.fromhex(o["stats_hex"])
            assert len(hdr) == 22
            term = bytes([int(o.get("term", "0xFF"), 16)])
            enc = hdr + font_vi.encode_2row(o["vi"]) + term
            assert o_cursor + len(enc) <= 0xC000, f"Bank 27 overflow at officer {i}"
            o_map[op] = o_cursor
            b27[o_cursor - 0x8000 : o_cursor - 0x8000 + len(enc)] = enc
            o_cursor += len(enc)
        np = o_map[op]
        b27[0x1E00 + i] = np & 0xFF
        b27[0x1F00 + i] = np >> 8

    # Preserve standalone 2-byte generic NPC sprite records ($BD4C..$BDBE) after packed officers,
    # and remap all 112 $A000/$A070 pointers (officer aliases -> o_map, generic pairs -> npc_tail_base).
    npc_tail_base = o_cursor
    assert npc_tail_base + len(npc_tail_blob) <= 0xC000, "Bank 27 overflow preserving NPC sprite table"
    b27[npc_tail_base - 0x8000 : npc_tail_base - 0x8000 + len(npc_tail_blob)] = npc_tail_blob
    o_cursor += len(npc_tail_blob)
    for i, op in enumerate(npc_orig):
        if op in o_map:
            np = o_map[op]
        else:
            assert npc_tail_start <= op < npc_tail_end - 1, f"Unexpected $A000 ptr[{i}]=${op:04X}"
            np = npc_tail_base + (op - npc_tail_start)
        b27[0x2000 + i] = np & 0xFF
        b27[0x2070 + i] = np >> 8

    b27[o_cursor - 0x8000 : 0x4000] = b"\xff" * (0xC000 - o_cursor)
    prg[0x6C000:0x70000] = b27

    # 4. Bank 28: Title Menu (0x712FE..0x7132F) & 57 Menus
    b28 = bytearray(prg[0x70000:0x74000])
    tm = json.loads((DATA_DIR / "title_menu.json").read_text(encoding="utf-8"))
    tm_cursor = 0x9306
    for i, row in enumerate(tm):
        enc = font_vi.encode_1tile(row["vi"]) + b"\xff"
        assert tm_cursor + len(enc) <= 0x9330, "Title menu overflow $9330"
        b28[0x12FE + i * 2] = tm_cursor & 0xFF
        b28[0x12FE + i * 2 + 1] = tm_cursor >> 8
        b28[tm_cursor - 0x8000 : tm_cursor - 0x8000 + len(enc)] = enc
        tm_cursor += len(enc)

    menus = json.loads((DATA_DIR / "menus.json").read_text(encoding="utf-8"))
    m_by_id = {m["id"]: m for m in menus}
    # Pack shared chains + unique roots cleanly across Bank 28's 3 menu regions:
    #   Region A: $87E1..$87FE (29B)
    #   Region B: $89BE..$8E83 (1221B)
    #   Region C: $BEA0..$C000 (352B)
    m_regions = [[0x87E1, 0x87FE], [0x89BE, 0x8E83], [0xBEA0, 0xC000]]
    m_addrs = {}

    def alloc_menu(blob: bytes) -> int:
        for reg in m_regions:
            if reg[0] + len(blob) <= reg[1]:
                addr = reg[0]
                b28[addr - 0x8000 : addr - 0x8000 + len(blob)] = blob
                reg[0] += len(blob)
                return addr
        raise RuntimeError(f"Bank 28 out of space allocating {len(blob)}B menu")

    # Chains:
    # [11] = hdr11 + m11_raw[3:9] + [12], [12] = hdr12 + m12_raw[3:9] + [13]
    b11 = bytes.fromhex(m_by_id[11]["vi_raw_hex"])
    a11 = alloc_menu(b11)
    m_addrs[11] = a11
    m_addrs[12] = a11 + 9
    m_addrs[13] = a11 + 18

    # [17] -> [18] -> [19]
    b17 = bytes.fromhex(m_by_id[17]["vi_raw_hex"])
    a17 = alloc_menu(b17)
    m_addrs[17] = a17
    m_addrs[18] = a17 + 9
    m_addrs[19] = a17 + 32

    # [30] == [31]
    b30 = bytes.fromhex(m_by_id[30]["vi_raw_hex"])
    m_addrs[30] = m_addrs[31] = alloc_menu(b30)

    # [38] shares tail [39] (last 9 bytes of [38])
    b38 = bytes.fromhex(m_by_id[38]["vi_raw_hex"])
    b39 = bytes.fromhex(m_by_id[39]["vi_raw_hex"])
    assert b38[-len(b39):] == b39
    a38 = alloc_menu(b38)
    m_addrs[38] = a38
    m_addrs[39] = a38 + len(b38) - len(b39)

    # [55] == [56]
    b55 = bytes.fromhex(m_by_id[55]["vi_raw_hex"])
    m_addrs[55] = m_addrs[56] = alloc_menu(b55)

    for m in menus:
        mid = m["id"]
        if mid not in m_addrs:
            m_addrs[mid] = alloc_menu(bytes.fromhex(m["vi_raw_hex"]))
        addr = m_addrs[mid]
        b28[0x0918 + mid] = addr & 0xFF
        b28[0x0951 + mid] = addr >> 8
    prg[0x70000:0x74000] = b28

    # 5. Intro Bios (Bank 24), HUD/Formations/Terrain/Icons (Bank 30), Ending (Bank 21)
    ic = json.loads((DATA_DIR / "intro_credits.json").read_text(encoding="utf-8"))
    for blk in ic["intro_blocks"]:
        off = int(blk["offset"], 16)
        raw = bytes.fromhex(blk["hex"])
        assert len(raw) <= 255
        prg[off : off + 256] = raw.ljust(256, b"\xff")

    for hp in ic["hud_patches"]:
        raw = bytes.fromhex(hp["hex"])
        if "offsets" in hp:
            for i, oh in enumerate(hp["offsets"]):
                prg[int(oh, 16)] = raw[i]
        else:
            off = int(hp["offset"], 16)
            prg[off : off + len(raw)] = raw

    for fp in ic["formations"]:
        off = int(fp["offset"], 16)
        raw = bytes.fromhex(fp["hex"])
        assert len(raw) == 8
        prg[off : off + 8] = raw

    for ep in ic["ending_patches"]:
        off = int(ep["offset"], 16)
        raw = bytes.fromhex(ep["hex"])
        prg[off : off + len(raw)] = raw


def main():
    raw = ORIG_ROM.read_bytes()
    header, prg = raw[:16], bytearray(raw[16:])
    assert len(prg) == 524288

    patch_font_and_asm(prg)
    patch_static_tables(prg)

    # Optional dialogue & dictionary packing if tools/pack_dialogues.py exists and VI dialogues exist
    try:
        import pack_dialogues
        if pack_dialogues.has_translations():
            pack_dialogues.pack_all_dialogues(prg)
            print("Packed Vietnamese dictionary + dialogues into Bank 14 & Banks 21..24!")
        else:
            print("NOTE: Dialogue VI translations not ready yet; skipped Banks 14/21..24.")
    except ImportError:
        print("NOTE: tools/pack_dialogues.py not yet created; built with static UI/ASM only.")

    import desc_viewer
    dv_info = desc_viewer.patch_desc_viewer(prg)
    print(
        f"Installed Press-SELECT desc viewer: "
        f"1F={dv_info['bank_1f_bytes']}B, 2B={dv_info['bank_2b_bytes']}B, "
        f"2D={dv_info['bank_2d_bytes']}B, 0E={dv_info['bank_0e_bytes']}B "
        f"({dv_info['bpe_tokens']} BPE tokens)"
    )

    OUT_ROM.write_bytes(header + bytes(prg))
    print(f"Built {OUT_ROM} ({len(header) + len(prg)} bytes) successfully!")


if __name__ == "__main__":
    main()
