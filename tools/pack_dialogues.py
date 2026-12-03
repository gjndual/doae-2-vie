#!/usr/bin/env python3
"""Wrap Vietnamese dialogues to 18 tiles, build optimal Bank 14 dictionary (1,024 slots),
pack Banks 21..24 with pointer updates, and run full round-trip verification.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

MAX_LINE_WIDTH = 18

# Safe bank upper limits (CPU addresses in $8400..$C000)
BANK_LIMITS = {
    21: 0xB9B0,  # $B9E0..$BFFF holds Ending/Credits 6502 code & tables
    22: 0xBEF0,  # $BEF0..$BFFF holds tail strings/footer
    23: 0xB440,  # $B44B..$BFFF holds cutscene/graphics data
    24: 0xB720,  # $B740..$BFEF holds Intro screen PPU/6502 renderer & Intro Bios
}

DICT_POOL_START = 0xAC00
DICT_POOL_LIMIT = 0xC000  # 5,120 bytes in Bank 14 ($AC00..$BFFF)
DICT_BANKS = [0xED, 0xEC, 0xEB, 0xEA]  # 256 slots each = 1,024 total

TOKEN_RE = re.compile(r"(\{[^}]+\}|<[0-9A-Fa-f]{2}>|\n)")


def has_translations() -> bool:
    for bk in (21, 22, 23, 24):
        p = DATA_DIR / f"dialogues_b{bk}.json"
        if not p.exists():
            return False
        obj = json.loads(p.read_text(encoding="utf-8"))
        if any(not e.get("vi", "").strip() for e in obj["entries"]):
            return False
    return True


def _load_name_lengths():
    offs = json.loads((DATA_DIR / "officers.json").read_text(encoding="utf-8"))
    items = json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8"))
    off_len = {int(o["id"], 16): len(font_vi.encode_2row(o["vi"])) for o in offs}
    item_len = {int(it["id"], 16): len(font_vi.encode_1tile(it["vi"])) for it in items}
    return off_len, item_len


def _tok_visual_len(tok: str, off_len: dict, item_len: dict) -> int:
    if tok.startswith("{OFF:0x"):
        oid = int(tok[7:9], 16)
        return off_len.get(oid, 10)
    if tok.startswith("{ITEM:0x"):
        iid = int(tok[8:10], 16)
        return item_len.get(iid, 10)
    if tok in ("{OFF_4A}", "{OFF_4B}", "{OFF_4C_4B_4A}", "{ITEM_4D}"):
        return 10
    if tok in ("{HERO_PARTY}", "{HERO_07}", "{HERO_6078}"):
        return 8
    if tok.startswith("{ASM:"):
        # Numeric ($C27F, $8F7A, $A7CA, $A7D0, $1E70, $18E3) vs string ($8341, $C10E, $C0DC)
        addr = tok[5:-1].upper()
        if addr in ("$8341", "$C10E", "$C0DC", "$C0C0"):
            return 10
        return 5
    if tok.startswith("{CALL_") or tok in ("{BR}", "{END}", "{END_FE}", "\n") or tok.startswith("{JMP:"):
        return 0
    return len(tok)


def wrap_dialogue_vi(vi: str, off_len: dict, item_len: dict) -> list:
    """Parse a Vietnamese dialogue string into a list of IR items:
       ('TEXT', bytes_00_BF) or ('OP', bytes_control)
    with greedy 18-tile line wrapping ({BR} = 0xFB) respecting \\n (0xFD), {CALL_*}, {ASM:*}, {JMP:*}, {END*}.
    """
    # Split off trailing terminator/JMP, preserving any explicit newline/BR right before JMP
    raw_tokens = [t for t in TOKEN_RE.split(vi) if t]

    # Convert to word-wrap chunks separated by hard breaks (\n, {JMP}, {END}, {END_FE})
    ir = []

    def emit_op(bs: bytes):
        ir.append(("OP", bs))

    def emit_text_bytes(bs: bytes):
        if not bs:
            return
        if ir and ir[-1][0] == "TEXT":
            ir[-1] = ("TEXT", ir[-1][1] + bs)
        else:
            ir.append(("TEXT", bs))

    # Build logical lines/paragraphs split on \n, {END}, {END_FE}, {JMP:...}
    # Within each paragraph, {CALL_...} stays attached as zero-width inline token at current spot,
    # while {BR} becomes a soft word-space so we can cleanly re-wrap to MAX_LINE_WIDTH=18.
    cur_col = 0
    at_line_start = True

    def encode_tok_ir(tok: str):
        if tok == "\n":
            return b"\xfd"
        if tok == "{BR}":
            return b"\xfb"
        if tok == "{END}":
            return b"\xff"
        if tok == "{END_FE}":
            return b"\xfe"
        if tok == "{HERO_PARTY}":
            return b"\xf7"
        if tok == "{OFF_4C_4B_4A}":
            return b"\xf6"
        if tok == "{OFF_4A}":
            return b"\xf5"
        if tok == "{OFF_4B}":
            return b"\xf4"
        if tok == "{ITEM_4D}":
            return b"\xf3"
        if tok == "{HERO_07}":
            return b"\xe8"
        if tok == "{HERO_6078}":
            return b"\xe9"
        if tok.startswith("{OFF:0x"):
            return bytes([0xF2, int(tok[7:9], 16)])
        if tok.startswith("{ITEM:0x"):
            return bytes([0xF1, int(tok[8:10], 16)])
        if tok.startswith("{CALL_"):
            op = int(tok[6:8], 16)
            arg = int(tok[11:13], 16)
            return bytes([op, arg])
        if tok.startswith("{ASM:$"):
            v = int(tok[6:10], 16)
            return bytes([0xF8, v & 0xFF, v >> 8])
        if tok.startswith("{JMP:$"):
            v = int(tok[6:10], 16)
            return bytes([0xF9, v & 0xFF, v >> 8])
        raise ValueError(f"Unknown control token {tok!r}")

    # Break raw stream into visual units ("words" separated by spaces, preserving attached punctuation/tags)
    # First normalize {BR} inside plain narrative into spaces ONLY IF not immediately before {JMP:...} or \n
    norm = []
    for idx, t in enumerate(raw_tokens):
        if t == "{BR}":
            nxt = raw_tokens[idx + 1] if idx + 1 < len(raw_tokens) else ""
            if nxt.startswith("{JMP:") or nxt in ("{END}", "{END_FE}", "\n"):
                norm.append(t)
            else:
                norm.append(" ")
        else:
            norm.append(t)

    # Split into paragraphs delimited by '\n', '{END}', '{END_FE}', '{JMP:...}', or kept '{BR}' before JMP
    # Then pack word-by-word onto lines <= MAX_LINE_WIDTH!
    def flush_word(pieces):
        nonlocal cur_col, at_line_start
        if not pieces:
            return
        w_vis = sum(_tok_visual_len(p, off_len, item_len) for p in pieces)
        # Need space or {BR} if not at_line_start
        need = w_vis if at_line_start else (1 + w_vis)
        if not at_line_start and cur_col + need > MAX_LINE_WIDTH:
            emit_op(b"\xfb")
            cur_col = 0
            at_line_start = True
        elif not at_line_start:
            emit_text_bytes(b"\x0a")
            cur_col += 1
        for p in pieces:
            if p.startswith("{"):
                emit_op(encode_tok_ir(p))
            elif p.startswith("<") and p.endswith(">"):
                emit_text_bytes(bytes([int(p[1:3], 16)]))
            else:
                emit_text_bytes(font_vi.encode_2row(p))
        cur_col += w_vis
        at_line_start = False

    cur_word = []
    for t in norm:
        if t in ("\n", "{BR}", "{END}", "{END_FE}") or t.startswith("{JMP:"):
            flush_word(cur_word)
            cur_word = []
            emit_op(encode_tok_ir(t))
            cur_col = 0
            at_line_start = True
        elif t.startswith("{CALL_"):
            flush_word(cur_word)
            cur_word = []
            emit_op(encode_tok_ir(t))
            # {CALL_EE/EF} draws portrait & continues on current/fresh line; reset col cleanly if at start
        elif t.startswith("{") or (t.startswith("<") and t.endswith(">")):
            cur_word.append(t)
        else:
            # Plain text: split by whitespace keeping leading/trailing spaces cleanly
            parts = re.split(r"( +)", t)
            for part in parts:
                if not part:
                    continue
                if part.startswith(" "):
                    flush_word(cur_word)
                    cur_word = []
                else:
                    cur_word.append(part)
    flush_word(cur_word)
    return ir


def build_dictionary_and_compress(all_irs: dict):
    """Build up to 1,024 substrings in Bank 14 ($AC00..$BFFF, 5,120B max) using iterative
    ROI mining on TEXT runs, supporting leading-space tokens 0xCA..0xCD (`0x0A` + substr).
    Returns (dict_bytes, bank_entries_bytes).
    """
    # Flatten current TEXT segments across all banks for fast substring counting
    # Each TEXT byte stream becomes a list of ints (0..191 for raw chars, >= 256 reserved for replaced tokens? No, keep bytes!)
    # Better: represent compressed TEXT segments as list of ints where:
    #   0x00..0xBF = literal char
    #   0x10000 + (tbl_idx << 8) + sub_id  (leading space=0 -> 0xEA..0xED, leading space=1 -> 0xCA..0xCD)
    streams = {}
    for bk, entries in all_irs.items():
        streams[bk] = []
        for ir in entries:
            seq = []
            for kind, bs in ir:
                if kind == "TEXT":
                    seq.append(("T", list(bs)))
                else:
                    seq.append(("O", bs))
            streams[bk].append(seq)

    dict_entries = []  # list of bytes (without FF terminator)
    pool_used = 0

    # Fast C-speed iterative batch dictionary miner:
    # Represent chunks by separating runs with 0xFF/0xFE (unused in TEXT < 0xC0).
    # Wait: use 0xFE as token-separator / replaced-slot sentinel inside bytearray streams!
    # Check candidate bytes using fast C-level bytes.count() on joined buffer!
    # Weight tight banks (b23 x6, b24 x4) higher so Bank 14 dictionary prioritizes their space!
    BANK_WEIGHTS = {21: 1, 22: 1, 23: 6, 24: 4}
    chunks_b = []
    chunks_w = []
    for bk, ents in streams.items():
        w = BANK_WEIGHTS.get(bk, 1)
        for seq in ents:
            for kind, val in seq:
                if kind == "T":
                    chunks_b.append(bytearray(val))
                    chunks_w.append((bk, w))

    while len(dict_entries) < 1024 and pool_used + 4 <= 5120:
        cand_scores = Counter()
        for ch, (_bk, w) in zip(chunks_b, chunks_w):
            n = len(ch)
            i = 0
            while i < n:
                if ch[i] >= 0xC0:
                    i += 1
                    continue
                j = i
                while j < n and ch[j] < 0xC0:
                    j += 1
                run = bytes(ch[i:j])
                m = len(run)
                for s in range(m):
                    if run[s] == 0x0A:
                        continue
                    lead = 1 if (s > 0 and run[s - 1] == 0x0A) else 0
                    max_l = min(14, m - s)
                    min_l = 2 if lead else 3
                    for ln in range(min_l, max_l + 1):
                        sub = run[s : s + ln]
                        cand_scores[sub] += w * ((ln - 1) if lead else (ln - 2))
                i = j

        if not cand_scores:
            break

        # Build weighted joined byte buffers per bank weight for fast C-level gain calculation
        joined_by_bk = {}
        for bk in (21, 22, 23, 24):
            joined_by_bk[bk] = b"\xff".join(bytes(c) for c, (cbk, _) in zip(chunks_b, chunks_w) if cbk == bk)
        picked_this_round = []
        used_subs = set()
        for sub, _ in cand_scores.most_common(300):
            if len(dict_entries) >= 1024:
                break
            cost = len(sub) + 1
            if pool_used + cost > 5120:
                continue
            L = len(sub)
            spc_sub = b"\x0a" + sub
            total_gain = 0
            weighted_gain = 0
            for bk, jbuf in joined_by_bk.items():
                if sub not in jbuf:
                    continue
                c_spc = jbuf.count(spc_sub)
                c_all = jbuf.count(sub)
                c_plain = max(0, c_all - c_spc)
                g = c_spc * (L - 1) + c_plain * (L - 2)
                total_gain += g
                weighted_gain += BANK_WEIGHTS[bk] * g
            if total_gain < 2 or weighted_gain < 3:
                continue
            # Skip if overlaps with already-picked candidate in this mini-batch
            if any(sub in p or p in sub for p in used_subs):
                continue
            used_subs.add(sub)

            sid = len(dict_entries)
            tbl_idx = sid >> 8
            sub_idx = sid & 0xFF
            tok_plain = DICT_BANKS[tbl_idx]
            tok_space = tok_plain & 0xDF
            dict_entries.append(sub)
            pool_used += cost
            picked_this_round.append((sub, bytes([tok_space, sub_idx]), bytes([tok_plain, sub_idx])))
            if len(picked_this_round) >= 16:
                break

        if not picked_this_round:
            break

        # Apply all picked substitutions to BOTH chunks_b (marked with 0xFE placeholders) AND streams
        for sub, rep_spc, rep_pln in picked_this_round:
            L = len(sub)
            sub_spc = b"\x0a" + sub
            mark_spc = b"\xfe" * (L + 1)
            mark_pln = b"\xfe" * L
            for ch in chunks_b:
                if sub not in ch:
                    continue
                s_bytes = bytes(ch)
                if sub_spc in s_bytes:
                    s_bytes = s_bytes.replace(sub_spc, mark_spc)
                if sub in s_bytes:
                    s_bytes = s_bytes.replace(sub, mark_pln)
                ch[:] = s_bytes

            sub_list = list(sub)
            tok_sp_val = 0x10000 | (rep_spc[0] << 8) | rep_spc[1]
            tok_pl_val = 0x10000 | (rep_pln[0] << 8) | rep_pln[1]
            for bk, ents in streams.items():
                for seq in ents:
                    for s_i, (kind, val) in enumerate(seq):
                        if kind != "T":
                            continue
                        out = []
                        k = 0
                        vlen = len(val)
                        while k < vlen:
                            if k <= vlen - L and val[k : k + L] == sub_list:
                                if out and out[-1] == 0x0A:
                                    out[-1] = tok_sp_val
                                else:
                                    out.append(tok_pl_val)
                                k += L
                            else:
                                out.append(val[k])
                                k += 1
                        seq[s_i] = ("T", out)

    # Materialize final bytes for each dialogue entry
    final_banks = {}
    for bk, ents in streams.items():
        bank_blobs = []
        for seq in ents:
            blob = bytearray()
            for kind, val in seq:
                if kind == "O":
                    blob.extend(val)
                else:
                    for item in val:
                        if item >= 0x10000:
                            blob.append((item >> 8) & 0xFF)
                            blob.append(item & 0xFF)
                        else:
                            blob.append(item)
            bank_blobs.append(bytes(blob))
        final_banks[bk] = bank_blobs

    return dict_entries, final_banks


def decode_verify_entry(blob: bytes, dict_entries: list) -> bytes:
    """Expand dictionary tokens (0xEA..0xED and 0xCA..0xCD) back into flat IR stream
    so we can verify 100% lossless round-trip vs uncompressed IR!"""
    out = bytearray()
    i = 0
    n = len(blob)
    while i < n:
        b = blob[i]
        if b == 0xF8 or b == 0xF9:
            out.extend(blob[i : i + 3])
            i += 3
        elif b in (0xEE, 0xEF, 0xCE, 0xCF, 0xF1, 0xF2, 0xD1, 0xD2):
            out.extend(blob[i : i + 2])
            i += 2
        elif b in (0xEA, 0xEB, 0xEC, 0xED):
            tbl_idx = DICT_BANKS.index(b)
            sid = (tbl_idx << 8) | blob[i + 1]
            out.extend(dict_entries[sid])
            i += 2
        elif b in (0xCA, 0xCB, 0xCC, 0xCD):
            tbl_idx = DICT_BANKS.index(b | 0x20)
            sid = (tbl_idx << 8) | blob[i + 1]
            out.append(0x0A)
            out.extend(dict_entries[sid])
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out)


def pack_all_dialogues(prg: bytearray):
    off_len, item_len = _load_name_lengths()
    all_irs = {}
    bank_objs = {}
    for bk in (21, 22, 23, 24):
        obj = json.loads((DATA_DIR / f"dialogues_b{bk}.json").read_text(encoding="utf-8"))
        bank_objs[bk] = obj
        all_irs[bk] = [wrap_dialogue_vi(e["vi"], off_len, item_len) for e in obj["entries"]]

    dict_entries, final_banks = build_dictionary_and_compress(all_irs)

    # 1. Verify lossless round-trip of EVERY single dialogue!
    for bk in (21, 22, 23, 24):
        for idx, (ir, comp_blob) in enumerate(zip(all_irs[bk], final_banks[bk])):
            expected = b"".join(bs for _, bs in ir)
            decoded = decode_verify_entry(comp_blob, dict_entries)
            assert decoded == expected, (
                f"Round-trip mismatch in Bank {bk} entry #{idx}: "
                f"exp={expected.hex()} got={decoded.hex()}"
            )

    # 2. Write Bank 14 dictionary tables ($A400..$ABFF) and string pool ($AC00..$BFFF)
    b14 = bytearray(prg[0x38000:0x3C000])
    b14[0x2400:0x4000] = b"\xff" * (0x4000 - 0x2400)
    pool_cursor = DICT_POOL_START
    for sid, sub in enumerate(dict_entries):
        tbl_idx = sid >> 8
        sub_idx = sid & 0xFF
        tok = DICT_BANKS[tbl_idx]
        # Bank 14 table CPU offsets: 0xED->$A400, 0xEC->$A600, 0xEB->$A800, 0xEA->$AA00
        tbl_off = (0xED - tok) * 0x200 + 0x2400
        b14[tbl_off + sub_idx] = pool_cursor & 0xFF
        b14[tbl_off + 256 + sub_idx] = pool_cursor >> 8
        b14[pool_cursor - 0x8000 : pool_cursor - 0x8000 + len(sub)] = sub
        b14[pool_cursor - 0x8000 + len(sub)] = 0xFF
        pool_cursor += len(sub) + 1
    assert pool_cursor <= DICT_POOL_LIMIT
    prg[0x38000:0x3C000] = b14
    print(f"Bank 14 dictionary: {len(dict_entries)}/1024 entries, pool ${DICT_POOL_START:04X}..${pool_cursor:04X} ({pool_cursor - DICT_POOL_START}/5120B)")

    # 3. Pack Banks 21..24 with exact suffix deduplication + remap all 512 pointers per bank
    for bk in (21, 22, 23, 24):
        base = bk * 0x4000
        b = bytearray(prg[base : base + 0x4000])
        obj = bank_objs[bk]
        old_to_new = {}
        cursor = 0x8400
        limit = BANK_LIMITS[bk]
        # Place longest blobs first so any shorter blob that is an exact suffix can share its tail!
        indexed = sorted(zip(obj["entries"], final_banks[bk]), key=lambda x: (-len(x[1]), x[0]["addr"]))
        placed_list = []  # list of (addr, blob)
        reused_bytes = 0
        for e, blob in indexed:
            found_addr = None
            for p_addr, p_blob in placed_list:
                if len(blob) <= len(p_blob) and p_blob.endswith(blob):
                    found_addr = p_addr + len(p_blob) - len(blob)
                    break
            if found_addr is not None:
                old_to_new[e["addr"]] = found_addr
                reused_bytes += len(blob)
            else:
                assert cursor + len(blob) <= limit, (
                    f"Bank {bk} overflow! cursor=${cursor:04X} + {len(blob)} > limit ${limit:04X}"
                )
                old_to_new[e["addr"]] = cursor
                b[cursor - 0x8000 : cursor - 0x8000 + len(blob)] = blob
                placed_list.append((cursor, blob))
                cursor += len(blob)
        if cursor < limit:
            b[cursor - 0x8000 : limit - 0x8000] = b"\xff" * (limit - cursor)

        # Update all 512 pointers (leaving null/out-of-range $0000/$FFFF pointers unchanged)
        for ptr in obj["pointers"]:
            pid = ptr["id"]
            oa = ptr["addr"]
            half = pid >> 8
            idx = pid & 0xFF
            lo_off = half * 0x100 + idx
            hi_off = 0x200 + half * 0x100 + idx
            if oa in old_to_new:
                na = old_to_new[oa]
                b[lo_off] = na & 0xFF
                b[hi_off] = na >> 8

        prg[base : base + 0x4000] = b
        print(f"Bank {bk}: packed {len(final_banks[bk])} entries (saved {reused_bytes}B via suffix sharing) into $8400..${cursor:04X} (free before ${limit:04X}: {limit - cursor}B)")


def main():
    if not has_translations():
        print("Some dialogue banks still lack 'vi' translations.")
        sys.exit(1)
    from build_rom import ORIG_ROM, OUT_ROM, patch_font_and_asm, patch_static_tables
    raw = ORIG_ROM.read_bytes()
    hdr, prg = raw[:16], bytearray(raw[16:])
    patch_font_and_asm(prg)
    patch_static_tables(prg)
    pack_all_dialogues(prg)
    OUT_ROM.write_bytes(hdr + bytes(prg))
    print(f"Built full localized ROM: {OUT_ROM}")


if __name__ == "__main__":
    main()
