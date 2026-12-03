#!/usr/bin/env python3
"""Extract all text tables, menus, officers, items, tactics, cities, substrings,
intro/credits, and dialogues from Destiny of an Emperor II (English v1.10) into data/."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROM_PATH = ROOT / "Destiny_of_an_Emperor_2_-_The_Story_of_Zhuge_Liang_(Tr).nes"
DATA_DIR = ROOT / "data"

# Base character map for English v1.10 ROM (PRG 0x1D400..0x1D7FF)
TILE_TO_CHAR = {i: chr(ord("0") + i) for i in range(10)}
TILE_TO_CHAR[0x0A] = " "
for i in range(26):
    TILE_TO_CHAR[0x10 + i] = chr(ord("A") + i)
    TILE_TO_CHAR[0x30 + i] = chr(ord("a") + i)
TILE_TO_CHAR.update({
    0x4A: "{4A}",  # multi-char 'in'/'i'
    0x4B: "{4B}",  # multi-char 'ng'
    0x4C: "{4C}",  # multi-char 'ia'
    0x4D: "{4D}",  # multi-char 'n'
    0x5E: ";",
    0x5F: "{5F}",  # multi-char 'ia'
    0x60: '"',
    0x61: "'",
    0x62: ",",
    0x63: ".",
    0x64: ":",
    0x65: "li",
    0x66: "il",
    0x67: "ll",
    0x68: "Ta",
    0x69: "ct",
    0x6A: "ic",
    0x6B: "s",
    0x74: "&",
    0x75: "J",
    0x76: "X",
    0x78: "-",
    0x79: "_",
    0x7A: "!",
    0x7B: "?",
    0x7C: "/",
    0x7F: "ly",
})

# Keep raw tile tokens for icons & UI borders
ICON_AND_UI = {
    0x0B, 0x0C, 0x0D, 0x0E, 0x0F,
    0x2D,
    0x4E, 0x4F, 0x50, 0x51, 0x52, 0x53, 0x54, 0x55,
    0x56, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D,
    0x6C, 0x6D, 0x6E, 0x6F, 0x70, 0x71, 0x77, 0x7D, 0x7E,
}


def decode_tiles(bs: bytes, keep_icons: bool = False) -> str:
    out = []
    for b in bs:
        if keep_icons and b in ICON_AND_UI:
            out.append(f"<{b:02X}>")
        elif b in TILE_TO_CHAR:
            out.append(TILE_TO_CHAR[b])
        else:
            out.append(f"<{b:02X}>")
    return "".join(out)


def read_ff(prg: bytes, off: int, max_len: int = 128, stop_ge: int = 0xFF) -> bytes:
    out = []
    for _ in range(max_len):
        b = prg[off]
        if b >= stop_ge:
            break
        out.append(b)
        off += 1
    return bytes(out)


def load_substrings(prg: bytes):
    # Bank 14 (0x38000): 4 tables at $A400 (0xED), $A600 (0xEC), $A800 (0xEB), $AA00 (0xEA)
    groups = [(0xED, 0x3A400), (0xEC, 0x3A600), (0xEB, 0x3A800), (0xEA, 0x3AA00)]
    subs = {}
    subs_json = {}
    for tok, base in groups:
        subs[tok] = {}
        rows = []
        for idx in range(256):
            addr = prg[base + idx] | (prg[base + 256 + idx] << 8)
            if 0xAC00 <= addr < 0xC000:
                off = 0x38000 + (addr - 0x8000)
                raw = read_ff(prg, off, 64, 0xFF)
                txt = decode_tiles(raw, keep_icons=True)
            else:
                txt = ""
            subs[tok][idx] = txt
            rows.append({"id": idx, "addr": f"${addr:04X}", "text": txt})
        subs_json[f"0x{tok:02X}"] = rows
    return subs, subs_json


def decode_dialogue_bytes(prg: bytes, base: int, start_off: int, subs: dict) -> tuple:
    """Decode one dialogue entry from `start_off` inside 16KB bank `base`.
    Returns (decoded_text, byte_length).
    """
    i = start_off
    out = []
    bank_end = base + 0x4000
    while i < bank_end:
        b = prg[i]
        if b == 0xFF:
            out.append("{END}")
            i += 1
            break
        elif b == 0xFE:
            out.append("{END_FE}")
            i += 1
            break
        elif b == 0xFD:
            out.append("\n")
            i += 1
        elif b == 0xFC:
            out.append("\n{IND}")
            i += 1
        elif b == 0xFB:
            out.append("{BR}")
            i += 1
        elif b == 0xFA:
            out.append("{SPACE_FA}")
            i += 1
        elif b == 0xF9:
            lo = prg[i + 1]
            hi = prg[i + 2]
            out.append(f"{{JMP:${hi:02X}{lo:02X}}}")
            i += 3
            break
        elif b == 0xF8:
            lo = prg[i + 1]
            hi = prg[i + 2]
            out.append(f"{{ASM:${hi:02X}{lo:02X}}}")
            i += 3
        elif b in (0xF7, 0xD7):
            pfx = " " if b == 0xD7 else ""
            out.append(f"{pfx}{{HERO_PARTY}}")
            i += 1
        elif b in (0xF6, 0xD6):
            pfx = " " if b == 0xD6 else ""
            out.append(f"{pfx}{{OFF_4C_4B_4A}}")
            i += 1
        elif b in (0xF5, 0xD5):
            pfx = " " if b == 0xD5 else ""
            out.append(f"{pfx}{{OFF_4A}}")
            i += 1
        elif b in (0xF4, 0xD4):
            pfx = " " if b == 0xD4 else ""
            out.append(f"{pfx}{{OFF_4B}}")
            i += 1
        elif b in (0xF3, 0xD3):
            pfx = " " if b == 0xD3 else ""
            out.append(f"{pfx}{{ITEM_4D}}")
            i += 1
        elif b in (0xF2, 0xD2):
            pfx = " " if b == 0xD2 else ""
            arg = prg[i + 1]
            out.append(f"{pfx}{{OFF:0x{arg:02X}}}")
            i += 2
        elif b in (0xF1, 0xD1):
            pfx = " " if b == 0xD1 else ""
            arg = prg[i + 1]
            out.append(f"{pfx}{{ITEM:0x{arg:02X}}}")
            i += 2
        elif b in (0xEF, 0xEE, 0xCF, 0xCE):
            arg = prg[i + 1]
            out.append(f"{{CALL_{b:02X}:0x{arg:02X}}}")
            i += 2
        elif b in (0xEA, 0xEB, 0xEC, 0xED):
            arg = prg[i + 1]
            out.append(subs[b][arg])
            i += 2
        elif b in (0xCA, 0xCB, 0xCC, 0xCD):
            arg = prg[i + 1]
            out.append(" " + subs[b | 0x20][arg])
            i += 2
        elif b in (0xE8, 0xC8):
            pfx = " " if b == 0xC8 else ""
            out.append(f"{pfx}{{HERO_07}}")
            i += 1
        elif b in (0xE9, 0xC9):
            pfx = " " if b == 0xC9 else ""
            out.append(f"{pfx}{{HERO_6078}}")
            i += 1
        else:
            out.append(TILE_TO_CHAR.get(b, f"<{b:02X}>"))
            i += 1
    return "".join(out), i - start_off


def clean_multi_tiles(s: str) -> str:
    return (
        s.replace("{4A}{4B}", "ing")
        .replace("{4C}{4D}", "ian")
        .replace("{5F}ly", "ially")
        .replace("{5F}", "ia")
    )


def main():
    DATA_DIR.mkdir(exist_ok=True)
    prg = ROM_PATH.read_bytes()[16:]

    subs, subs_json = load_substrings(prg)
    (DATA_DIR / "substrings.json").write_text(
        json.dumps(subs_json, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 1. Officers (Bank 27 $9E00/$9F00 = PRG 0x6DE00/0x6DF00)
    officers = []
    for i in range(256):
        addr = prg[0x6DE00 + i] | (prg[0x6DF00 + i] << 8)
        off = 0x6C000 + (addr - 0x8000)
        stats = prg[off : off + 22]
        raw = read_ff(prg, off + 22, 40, 0xFE)
        term = prg[off + 22 + len(raw)]
        name = clean_multi_tiles(decode_tiles(raw, keep_icons=True))
        officers.append({
            "id": f"0x{i:02X}",
            "addr": f"${addr:04X}",
            "stats_hex": stats.hex(),
            "term": f"0x{term:02X}",
            "en": name,
            "vi": "",
        })
    (DATA_DIR / "officers.json").write_text(
        json.dumps(officers, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 2. Items (Bank 26 $8100/$8180 = PRG 0x68100/0x68180)
    items = []
    for i in range(128):
        addr = prg[0x68100 + i] | (prg[0x68180 + i] << 8)
        off = 0x68000 + (addr - 0x8000)
        hdr = prg[off : off + 2]
        raw = read_ff(prg, off + 2, 40, 0xFF)
        name = clean_multi_tiles(decode_tiles(raw, keep_icons=True))
        items.append({
            "id": f"0x{i:02X}",
            "addr": f"${addr:04X}",
            "hdr_hex": hdr.hex(),
            "en": name,
            "vi": "",
        })
    (DATA_DIR / "items.json").write_text(
        json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Tactics (Bank 26 $8640/$8678 = PRG 0x68640/0x68678, 55 tactics 0x00..0x36)
    tactics = []
    for i in range(55):
        addr = prg[0x68640 + i] | (prg[0x68678 + i] << 8)
        off = 0x68000 + (addr - 0x8000)
        raw = read_ff(prg, off, 40, 0xFF)
        tactics.append({
            "id": f"0x{i:02X}",
            "addr": f"${addr:04X}",
            "en": clean_multi_tiles(decode_tiles(raw, keep_icons=True)),
            "vi": "",
        })
    (DATA_DIR / "tactics.json").write_text(
        json.dumps(tactics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 4. Cities (Bank 20 fixed 8-byte slots at 0x50467..0x50526 and 0x50537..0x50576)
    cities = []
    for idx, off in enumerate(list(range(0x50467, 0x50527, 8)) + list(range(0x50537, 0x50577, 8))):
        raw = prg[off : off + 8]
        cities.append({
            "id": idx,
            "prg": f"0x{off:05X}",
            "en": clean_multi_tiles(decode_tiles(raw, keep_icons=True)).rstrip(),
            "vi": "",
        })
    (DATA_DIR / "cities.json").write_text(
        json.dumps(cities, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 5. Bank 28 Menus ($8918/$8951 = 57 entries) + Title Menu
    menus = []
    for i in range(57):
        addr = prg[0x70918 + i] | (prg[0x70951 + i] << 8)
        off = 0x70000 + (addr - 0x8000)
        raw = bytearray(prg[off : off + 3])
        k = 3
        while k < 256:
            b = prg[off + k]
            raw.append(b)
            k += 1
            if b == 0xFF:
                break
        menus.append({
            "id": i,
            "addr": f"${addr:04X}",
            "hdr_hex": raw[:3].hex(),
            "raw_hex": raw.hex(),
            "en": clean_multi_tiles(decode_tiles(bytes(raw[3:-1]), keep_icons=True)),
        })
    (DATA_DIR / "menus.json").write_text(
        json.dumps(menus, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 6. Title Menu (Bank 28 0x712FE..0x71330)
    title_menu = []
    for i in range(4):
        addr = prg[0x712FE + i * 2] | (prg[0x712FE + i * 2 + 1] << 8)
        off = 0x70000 + (addr - 0x8000)
        raw = read_ff(prg, off, 32, 0xFF)
        title_menu.append({"id": i, "addr": f"${addr:04X}", "en": decode_tiles(raw), "vi": ""})
    (DATA_DIR / "title_menu.json").write_text(
        json.dumps(title_menu, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 7. Dialogues in Banks 21..24 (512 ptrs per bank)
    total_unique = 0
    for bank in (21, 22, 23, 24):
        base = bank * 0x4000
        ptrs = []
        unique_addrs = {}
        for half in (0, 1):
            lo_b = base + half * 0x100
            hi_b = base + 0x200 + half * 0x100
            for idx in range(256):
                addr = prg[lo_b + idx] | (prg[hi_b + idx] << 8)
                pid = half * 256 + idx
                ptrs.append({"id": pid, "addr": f"${addr:04X}"})
                if 0x8400 <= addr < 0xC000 and addr not in unique_addrs:
                    off = base + (addr - 0x8000)
                    txt, blen = decode_dialogue_bytes(prg, base, off, subs)
                    unique_addrs[addr] = {
                        "addr": f"${addr:04X}",
                        "len": blen,
                        "en": clean_multi_tiles(txt),
                        "vi": "",
                    }
        entries = [unique_addrs[a] for a in sorted(unique_addrs)]
        total_unique += len(entries)
        out_obj = {"bank": bank, "pointers": ptrs, "entries": entries}
        (DATA_DIR / f"dialogues_b{bank}.json").write_text(
            json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Bank {bank}: {len(entries)} unique dialogues extracted")

    print(f"Total unique dialogues: {total_unique}")
    print(f"Extracted officers={len(officers)}, items={len(items)}, tactics={len(tactics)}, cities={len(cities)}, menus={len(menus)}")


if __name__ == "__main__":
    main()
