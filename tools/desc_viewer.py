#!/usr/bin/env python3
"""Press-SELECT Item & Tactic Description Viewer for Destiny of an Emperor II (VI).

Supports all 120 items (0x08..0x7F) and 55 tactics/formations (0x00..0x36) across:
  - Hook A (Bank 31 $CF80 -> $FFE0 -> $D5B4):
      0x07 Shop Sell / Bag
      0x1A Shop Buy
      0x2F Supply / Storage (ignores "Next")
      0x1C Battle Bag (ignores "Next")
      0x31 Overworld Support Tactics
      0x32 Overworld Formations
      0x36 Battle Main Tactics (ignores row 2 "Array/Special")
      0x37 Battle Formations (ignores "Next")
      0x38 Battle Special Tactics (ignores "Next")
  - Hook B (Bank 0x3C $8983 -> Bank 0x3D $BFE4 -> $D5B4):
      0x07 General Bag
      0x08 General Equipped Gear

ROM layout (100% verified dead tails / Kanji free regions):
  - Bank 0x1F ($BBCF..$BFFF, 1,073B): 6502 viewer + header builder + BPE dict
  - Bank 0x2D ($B968..$BEEF, 1,415B): Compressed descriptions chunk 0 (Bank $2C)
  - Bank 0x0E ($9A98..$9FFF, 1,384B): Compressed descriptions chunk 1 (Bank $0E)
  - Bank 0x2B ($B715..$B9AF,   666B): Compressed descriptions chunk 2 (Bank $2A)
  - Bank 31 fixed hooks: $CF80..$CF8B, $FFE0..$FFEF (16B), $D5B4..$D5C5 (18B), $C2EE..$C2F9 (12B)
  - Bank 0x3C/0x3D hook: 0x3C $8983..$898E, 0x3D $BFE4..$BFFF (28B)
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# Free PRG regions
BANK_1F_CPU = 0xBBCF
BANK_1F_END = 0xC000  # 1,073B (PRG 0x3FBCF..0x40000, $A000..$BFFF via Bank $1E)

BANK_2D_CPU = 0xB968
BANK_2D_END = 0xBEEF  # 1,415B (PRG 0x5B968..0x5BEEF, $A000..$BFFF via Bank $2C)

BANK_0E_CPU = 0x9A98
BANK_0E_END = 0xA000  # 1,384B (PRG 0x1DA98..0x1E000, $8000..$9FFF via Bank $0E)

BANK_2B_CPU = 0xB715
BANK_2B_END = 0xB9AF  #   666B (PRG 0x57715..0x579AF, $A000..$BFFF via Bank $2A)

# Consumable/quest right-hand tag table (items 0x54..0x7F -> 0..5)
TAG_STRINGS = [
    "Hồi quân",   # 0
    "Hồi K.P",    # 1
    "Hồi sinh",   # 2
    "Công kích",  # 3
    "Đạo cụ",     # 4
    "Nhiệm vụ",   # 5
]


def item_tag_index(iid: int) -> int:
    if 0x54 <= iid <= 0x5A or iid == 0x65:
        return 0
    if 0x5F <= iid <= 0x61:
        return 1
    if iid == 0x62:
        return 2
    if iid in (0x66, 0x67, 0x68, 0x6A, 0x75):
        return 3
    if iid in (0x5B, 0x5C, 0x5D, 0x5E, 0x69, 0x72, 0x73, 0x74, 0x7C, 0x7D):
        return 4
    return 5


class Asm6502:
    """Compact two-pass 6502 assembler supporting standard addressing modes & local .labels."""

    OPCODES = {
        "BRK": {"imp": 0x00}, "NOP": {"imp": 0xEA}, "RTS": {"imp": 0x60}, "RTI": {"imp": 0x40},
        "PHA": {"imp": 0x48}, "PLA": {"imp": 0x68}, "PHP": {"imp": 0x08}, "PLP": {"imp": 0x28},
        "CLC": {"imp": 0x18}, "SEC": {"imp": 0x38}, "CLD": {"imp": 0xD8}, "SEI": {"imp": 0x78},
        "INX": {"imp": 0xE8}, "INY": {"imp": 0xC8}, "DEX": {"imp": 0xCA}, "DEY": {"imp": 0x88},
        "TAX": {"imp": 0xAA}, "TXA": {"imp": 0x8A}, "TAY": {"imp": 0xA8}, "TYA": {"imp": 0x98},
        "TSX": {"imp": 0xBA}, "TXS": {"imp": 0x9A},
        "ASL": {"imp": 0x0A, "zp": 0x06, "zpx": 0x16, "abs": 0x0E, "abx": 0x1E},
        "LSR": {"imp": 0x4A, "zp": 0x46, "zpx": 0x56, "abs": 0x4E, "abx": 0x5E},
        "ROL": {"imp": 0x2A, "zp": 0x26, "zpx": 0x36, "abs": 0x2E, "abx": 0x3E},
        "ROR": {"imp": 0x6A, "zp": 0x66, "zpx": 0x76, "abs": 0x6E, "abx": 0x7E},
        "LDA": {"imm": 0xA9, "zp": 0xA5, "zpx": 0xB5, "abs": 0xAD, "abx": 0xBD, "aby": 0xB9, "izx": 0xA1, "izy": 0xB1},
        "LDX": {"imm": 0xA2, "zp": 0xA6, "zpy": 0xB6, "abs": 0xAE, "aby": 0xBE},
        "LDY": {"imm": 0xA0, "zp": 0xA4, "zpx": 0xB4, "abs": 0xAC, "abx": 0xBC},
        "STA": {"zp": 0x85, "zpx": 0x95, "abs": 0x8D, "abx": 0x9D, "aby": 0x99, "izx": 0x81, "izy": 0x91},
        "STX": {"zp": 0x86, "zpy": 0x96, "abs": 0x8E},
        "STY": {"zp": 0x84, "zpx": 0x94, "abs": 0x8C},
        "ADC": {"imm": 0x69, "zp": 0x65, "zpx": 0x75, "abs": 0x6D, "abx": 0x7D, "aby": 0x79, "izy": 0x71},
        "SBC": {"imm": 0xE9, "zp": 0xE5, "zpx": 0xF5, "abs": 0xED, "abx": 0xFD, "aby": 0xF9, "izy": 0xF1},
        "AND": {"imm": 0x29, "zp": 0x25, "zpx": 0x35, "abs": 0x2D, "abx": 0x3D, "aby": 0x39, "izy": 0x31},
        "ORA": {"imm": 0x09, "zp": 0x05, "zpx": 0x15, "abs": 0x0D, "abx": 0x1D, "aby": 0x19, "izy": 0x11},
        "EOR": {"imm": 0x49, "zp": 0x45, "zpx": 0x55, "abs": 0x4D, "abx": 0x5D, "aby": 0x59, "izy": 0x51},
        "CMP": {"imm": 0xC9, "zp": 0xC5, "zpx": 0xD5, "abs": 0xCD, "abx": 0xDD, "aby": 0xD9, "izy": 0xD1},
        "CPX": {"imm": 0xE0, "zp": 0xE4, "abs": 0xEC},
        "CPY": {"imm": 0xC0, "zp": 0xC4, "abs": 0xCC},
        "BIT": {"zp": 0x24, "abs": 0x2C},
        "INC": {"zp": 0xE6, "zpx": 0xF6, "abs": 0xEE, "abx": 0xFE},
        "DEC": {"zp": 0xC6, "zpx": 0xD6, "abs": 0xCE, "abx": 0xDE},
        "JMP": {"abs": 0x4C, "ind": 0x6C},
        "JSR": {"abs": 0x20},
        "BCC": {"rel": 0x90}, "BCS": {"rel": 0xB0}, "BEQ": {"rel": 0xF0}, "BNE": {"rel": 0xD0},
        "BMI": {"rel": 0x30}, "BPL": {"rel": 0x10}, "BVC": {"rel": 0x50}, "BVS": {"rel": 0x70},
    }

    def __init__(self, org: int):
        self.org = org
        self.labels: dict[str, int] = {}
        self.scope = ""

    def _norm(self, name: str) -> str:
        name = name.strip()
        return f"{self.scope}{name}" if name.startswith(".") else name

    def _eval(self, expr: str, labels: dict[str, int], pass_no: int) -> int:
        expr = expr.strip()
        if expr.startswith("<"):
            return self._eval(expr[1:], labels, pass_no) & 0xFF
        if expr.startswith(">"):
            return (self._eval(expr[1:], labels, pass_no) >> 8) & 0xFF
        for op in ("+", "-"):
            idx = expr.rfind(op)
            if idx > 0 and not expr[:idx].strip().endswith(("(", ",")):
                lv = self._eval(expr[:idx], labels, pass_no)
                rv = self._eval(expr[idx + 1:], labels, pass_no)
                return lv + rv if op == "+" else lv - rv
        if expr.startswith("$"):
            return int(expr[1:], 16)
        if expr.isdigit():
            return int(expr, 10)
        key = self._norm(expr)
        if key in labels:
            return labels[key]
        if pass_no == 1:
            return 0x8000
        raise ValueError(f"Unresolved symbol: {expr!r} (scope={self.scope!r})")

    def _is_zp_expr(self, expr: str, labels: dict[str, int], pass_no: int) -> bool:
        e = expr.strip()
        if e.startswith("$") and len(e) <= 3 and "+" not in e and "-" not in e:
            return int(e[1:], 16) < 0x100
        if e.isdigit() and int(e) < 0x100:
            return True
        k = self._norm(e.split("+")[0].split("-")[0].strip())
        if k in labels and labels[k] < 0x100 and "+" not in e and "-" not in e:
            return True
        return False

    def assemble(self, src: str) -> tuple[bytes, dict[str, int]]:
        lines = []
        for raw in src.splitlines():
            code = raw.split(";", 1)[0].strip()
            if code:
                lines.append(code)

        labels: dict[str, int] = {}
        out = bytearray()
        for pass_no in (1, 2):
            pc = self.org
            out.clear()
            scope = ""
            self.scope = ""
            for line in lines:
                while ":" in line:
                    lbl, rest = line.split(":", 1)
                    lbl = lbl.strip()
                    if not lbl.startswith("."):
                        scope = lbl
                    self.scope = scope
                    labels[self._norm(lbl)] = pc
                    line = rest.strip()
                if not line:
                    continue
                if line.startswith(".byte"):
                    for v in line[5:].split(","):
                        v = v.strip()
                        if v:
                            out.append(self._eval(v, labels, pass_no) & 0xFF)
                            pc += 1
                    continue
                if line.startswith(".word"):
                    for v in line[5:].split(","):
                        v = v.strip()
                        if v:
                            val = self._eval(v, labels, pass_no) & 0xFFFF
                            out.extend((val & 0xFF, val >> 8))
                            pc += 2
                    continue
                parts = line.split(None, 1)
                mn = parts[0].upper()
                arg = parts[1].strip() if len(parts) > 1 else ""
                ops = self.OPCODES[mn]
                if not arg or arg.upper() == "A":
                    out.append(ops["imp"])
                    pc += 1
                    continue
                if "rel" in ops:
                    target = self._eval(arg, labels, pass_no)
                    diff = 0 if pass_no == 1 else target - (pc + 2)
                    if pass_no == 2 and not (-128 <= diff <= 127):
                        raise ValueError(f"Branch out of range for {line}: {diff}")
                    out.extend((ops["rel"], diff & 0xFF))
                    pc += 2
                    continue
                if arg.startswith("#"):
                    val = self._eval(arg[1:], labels, pass_no) & 0xFF
                    out.extend((ops["imm"], val))
                    pc += 2
                    continue
                arg_ns = arg.replace(" ", "")
                if arg_ns.startswith("(") and arg_ns.upper().endswith(",X)"):
                    val = self._eval(arg_ns[1:-3], labels, pass_no)
                    out.extend((ops["izx"], val & 0xFF))
                    pc += 2
                    continue
                if arg_ns.startswith("(") and arg_ns.upper().endswith("),Y"):
                    val = self._eval(arg_ns[1:-3], labels, pass_no)
                    out.extend((ops["izy"], val & 0xFF))
                    pc += 2
                    continue
                if arg_ns.startswith("(") and arg_ns.endswith(")"):
                    val = self._eval(arg_ns[1:-1], labels, pass_no)
                    out.extend((ops["ind"], val & 0xFF, (val >> 8) & 0xFF))
                    pc += 3
                    continue
                if arg_ns.upper().endswith(",X"):
                    base = arg_ns[:-2].strip()
                    if "zpx" in ops and self._is_zp_expr(base, labels, pass_no):
                        val = self._eval(base, labels, pass_no)
                        out.extend((ops["zpx"], val & 0xFF))
                        pc += 2
                    else:
                        val = self._eval(base, labels, pass_no)
                        out.extend((ops["abx"], val & 0xFF, (val >> 8) & 0xFF))
                        pc += 3
                    continue
                if arg_ns.upper().endswith(",Y"):
                    base = arg_ns[:-2].strip()
                    if "zpy" in ops and self._is_zp_expr(base, labels, pass_no):
                        val = self._eval(base, labels, pass_no)
                        out.extend((ops["zpy"], val & 0xFF))
                        pc += 2
                    else:
                        val = self._eval(base, labels, pass_no)
                        out.extend((ops["aby"], val & 0xFF, (val >> 8) & 0xFF))
                        pc += 3
                    continue
                if "zp" in ops and self._is_zp_expr(arg, labels, pass_no):
                    val = self._eval(arg, labels, pass_no)
                    out.extend((ops["zp"], val & 0xFF))
                    pc += 2
                else:
                    val = self._eval(arg, labels, pass_no)
                    out.extend((ops["abs"], val & 0xFF, (val >> 8) & 0xFF))
                    pc += 3

        self.labels = labels
        return bytes(out), labels


def _encode_desc_only(desc: str) -> bytes:
    """Encode 2 description lines cleanly (Line 1 + 0xFE + Line 2 + 0xFF)."""
    lines = desc.split("\n")
    l1 = font_vi.encode_2row(lines[0]).rstrip(b"\x0a") if len(lines) > 0 else b""
    l2 = font_vi.encode_2row(lines[1]).rstrip(b"\x0a") if len(lines) > 1 else b""
    assert len(l1) <= 18 and len(l2) <= 18
    return l1 + b"\xfe" + l2 + b"\xff"


def compress_entries():
    """Compress all 120 items + 55 tactics (lines 1-2 only) and pack across Bank 2D, Bank 0E, Bank 2B."""
    items = json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8"))
    tactics = json.loads((DATA_DIR / "tactics.json").read_text(encoding="utf-8"))

    by_item = {int(x["id"], 16) if isinstance(x["id"], str) else x["id"]: x for x in items}
    by_tac = {int(x["id"], 16) if isinstance(x["id"], str) else x["id"]: x for x in tactics}

    item_raws = [_encode_desc_only(by_item[i]["desc"]) for i in range(0x08, 0x80)]
    tac_raws = [_encode_desc_only(by_tac[i]["desc"]) for i in range(0x00, 0x37)]
    all_raws = item_raws + tac_raws

    used = {b for s in all_raws for b in s}
    best_s, best_e, cur_s = 0, 0, None
    for x in range(0xFB):
        if x not in used:
            if cur_s is None:
                cur_s = x
        else:
            if cur_s is not None and x - cur_s > best_e - best_s:
                best_s, best_e = cur_s, x
            cur_s = None
    if cur_s is not None and 0xFB - cur_s > best_e - best_s:
        best_s, best_e = cur_s, 0xFB
    assert best_s >= 0x80 and best_e <= 0xFB
    tok_base = best_s

    seqs = [list(s) for s in all_raws]
    pairs: list[tuple[int, int]] = []
    for tok in range(tok_base, best_e):
        counts = collections.Counter()
        for s in seqs:
            for j in range(len(s) - 1):
                if s[j] not in (0xFE, 0xFF) and s[j + 1] not in (0xFE, 0xFF):
                    counts[(s[j], s[j + 1])] += 1
        if not counts:
            break
        pair, cnt = counts.most_common(1)[0]
        if cnt <= 3:
            break
        pairs.append(pair)
        a, b = pair
        new_seqs = []
        for s in seqs:
            out, j = [], 0
            while j < len(s):
                if j + 1 < len(s) and s[j] == a and s[j + 1] == b:
                    out.append(tok)
                    j += 2
                else:
                    out.append(s[j])
                    j += 1
            new_seqs.append(out)
        seqs = new_seqs

    all_comp = [bytes(s) for s in seqs]
    for s in all_comp:
        assert len(s) <= 48, f"Compressed entry too long ({len(s)}B) for $0640..$066F buffer!"

    # Verify round-trip BPE decompression against lines 1 & 2 for all 175 entries
    def sim_expand_clean(comp: bytes) -> list[bytes]:
        lines_out: list[bytes] = []
        src = list(comp)
        pos = 0
        for _ in range(2):
            buf = [0x0A] * 18
            out_i = 0
            stk: list[int] = []
            while True:
                if stk:
                    ch = stk.pop()
                else:
                    ch = src[pos]
                    pos += 1
                if ch in (0xFE, 0xFF):
                    break
                if tok_base <= ch < tok_base + len(pairs):
                    a, b = pairs[ch - tok_base]
                    assert len(stk) + 2 <= 16, "BPE stack > 16"
                    stk.append(b)
                    stk.append(a)
                    continue
                if out_i < 18:
                    buf[out_i] = ch
                    out_i += 1
            lines_out.append(bytes(buf))
        return lines_out

    for idx, comp in enumerate(all_comp[:120]):
        ls = by_item[0x08 + idx]["desc"].split("\n")
        exp = [
            font_vi.encode_2row((ls[0] if len(ls) > 0 else "").ljust(18)[:18]),
            font_vi.encode_2row((ls[1] if len(ls) > 1 else "").ljust(18)[:18]),
        ]
        got = sim_expand_clean(comp)
        assert got == exp, f"Item 0x{0x08+idx:02X} mismatch"
    for idx, comp in enumerate(all_comp[120:]):
        ls = by_tac[idx]["desc"].split("\n")
        exp = [
            font_vi.encode_2row((ls[0] if len(ls) > 0 else "").ljust(18)[:18]),
            font_vi.encode_2row((ls[1] if len(ls) > 1 else "").ljust(18)[:18]),
        ]
        got = sim_expand_clean(comp)
        assert got == exp, f"Tactic 0x{idx:02X} mismatch"

    def fit_bank_count(entries: list[bytes], start_cpu: int, end_cpu: int) -> int:
        cap = end_cpu - start_cpu
        seen: set[bytes] = set()
        data_len = 0
        count = 0
        for blob in entries:
            add = 0 if blob in seen else len(blob)
            if 2 * (count + 1) + data_len + add > cap:
                break
            seen.add(blob)
            data_len += add
            count += 1
        return count

    def serialize_chunk(entries: list[bytes], start_cpu: int) -> bytes:
        n = len(entries)
        lo = bytearray(n)
        hi = bytearray(n)
        data = bytearray()
        seen: dict[bytes, int] = {}
        data_base = start_cpu + 2 * n
        for i, blob in enumerate(entries):
            if blob in seen:
                addr = seen[blob]
            else:
                addr = data_base + len(data)
                seen[blob] = addr
                data.extend(blob)
            lo[i] = addr & 0xFF
            hi[i] = addr >> 8
        return bytes(lo) + bytes(hi) + bytes(data)

    n_2d = fit_bank_count(all_comp, BANK_2D_CPU, BANK_2D_END)
    blob_2d = serialize_chunk(all_comp[:n_2d], BANK_2D_CPU)
    s1 = n_2d

    n_0e = fit_bank_count(all_comp[s1:], BANK_0E_CPU, BANK_0E_END)
    blob_0e = serialize_chunk(all_comp[s1 : s1 + n_0e], BANK_0E_CPU)
    s2 = s1 + n_0e

    n_2b = fit_bank_count(all_comp[s2:], BANK_2B_CPU, BANK_2B_END)
    blob_2b = serialize_chunk(all_comp[s2 : s2 + n_2b], BANK_2B_CPU)
    s3 = s2 + n_2b
    assert s3 == 175, f"Did not fit all 175 entries in 2D+0E+2B: fitted {s3}/175"

    return {
        "tok_base": tok_base,
        "pairs": pairs,
        "blob_2d": blob_2d,
        "blob_0e": blob_0e,
        "blob_2b": blob_2b,
        "chunks": [
            c for c in (
                (0x2C, BANK_2D_CPU, n_2d, 0, s1),
                (0x0E, BANK_0E_CPU, n_0e, s1, s2),
                (0x2A, BANK_2B_CPU, n_2b, s2, 175),
            )
            if c[2] > 0
        ],
    }


def _build_ram_snippets(b2b_entry: int) -> tuple[bytes, bytes, bytes, bytes, bytes, dict]:
    """Assemble position-dependent RAM trampolines using Asm6502 so branch offsets are always exact."""
    t_bin, t_lbl = Asm6502(0x0600).assemble("""
call_cb4e:
    JSR $CB4E
    JMP restore_1e
call_c37c:
    JSR $C37C
restore_1e:
    LDA #$1E
    JMP $C6E5
ram_fetch:
    JSR $C6E5
    LDA ($00), Y
    TAX
    LDA ($02), Y
    STX $00
    STA $01
    LDY #$00
.rf_lp:
    LDA ($00), Y
    STA $0640, Y
    INY
    CMP #$FF
    BNE .rf_lp
    BEQ restore_1e
call_cf9e_6:
    JSR .do_cfa9
    JMP restore_1e
.do_cfa9:
    INC $61
    LDA $87
    PHA
    LDA #$00
    STA $87
    LDA #$06
    JMP $CFA9
""")
    assert len(t_bin) <= 0x40, f"RAM trampoline overflow: {len(t_bin)}B > 64B"

    c2b_bin, _ = Asm6502(0x0300).assemble(f"""
call_2b:
    LDA #$2A
    JSR $C6E5
    JSR ${b2b_entry:04X}
    LDA #$1E
    JMP $C6E5
""")
    assert len(c2b_bin) <= 0x10  # fits in $0300..$030F

    sr_bin, _ = Asm6502(0x0310).assemble("""
shop_rd:
    LDA #$34
    JSR $C6E5           ; map Bank 0x34/0x35 without clobbering $43 (preserves Y)
    LDY $5B
    LDA ($6E), Y        ; read shop item ID from Bank 0x35
    STA $04
    LDX #$00
    STX $038D
    RTS
""")
    assert len(sr_bin) <= 0x20  # fits in $0310..$032F

    rh_bin, _ = Asm6502(0x0310).assemble("""
ram_hdr:
    LDA #$34
    JSR $C6E5
    LDX $0683           ; SV_ORIG_ID
    LDA $0682           ; SV_TYPE (0=item, 1=tactic)
    BNE .rh_tac
    LDA $8100, X
    STA $00
    LDA $8180, X
    STA $01
    LDA $B320, X
    STA $0386           ; SV_PW
    LDA $B420, X
    STA $0387           ; SV_EQ
    LDY #$02
    BNE .rh_cpy
.rh_tac:
    LDA $8640, X
    STA $00
    LDA $8678, X
    STA $01
    LDY #$00
.rh_cpy:
    LDX #$00
.rh_lp:
    LDA ($00), Y
    CMP #$FF
    BEQ .rh_done
    CMP #$0E
    BEQ .rh_skip
    STA $0370, X
    INX
.rh_skip:
    INY
    CPX #$09
    BCC .rh_lp
.rh_done:
    LDA $0682
    BEQ .rh_ret
    LDA #$3C
    JSR $C6E5
    LDX $0683
    LDA $BB66, X
    STA $0386           ; SV_PW = TP cost
.rh_ret:
    LDA #$2A
    JMP $C6E5           ; return cleanly to Bank 0x2B!
""")
    assert len(rh_bin) <= 0x60  # fits in $0310..$036F

    cclose_bin, _ = Asm6502(0x03D0).assemble("""
call_cb4e_close:
    JSR $CB4E
    LDA #$1E
    JMP $C6E5
""")
    assert len(cclose_bin) == 8  # $03D0..$03D7 (untouched by $CB4E/$C759/$DDDE/$CFA9)
    return t_bin, c2b_bin, rh_bin, sr_bin, cclose_bin, t_lbl


def _build_bank2b_line0_source(rh_bin: bytes, sr_bin: bytes) -> str:
    lbl_cong = ", ".join(f"${b:02X}" for b in font_vi.encode_2row("Công:"))
    lbl_thu = ", ".join(f"${b:02X}" for b in font_vi.encode_2row("Thủ:"))
    lbl_muu = ", ".join(f"${b:02X}" for b in font_vi.encode_2row("Mưu:"))
    lbl_phu = ", ".join(f"${b:02X}" for b in font_vi.encode_2row("Phụ kiện"))

    tag_bytes, tag_offs = [], []
    for s in TAG_STRINGS:
        tag_offs.append(len(tag_bytes))
        tag_bytes.extend(font_vi.encode_2row(s))
        tag_bytes.append(0xFF)
    tag_pool_s = ", ".join(f"${b:02X}" for b in tag_bytes)
    tag_offs_s = ", ".join(f"${o:02X}" for o in tag_offs)
    item_tags_s = ", ".join(f"${item_tag_index(i):02X}" for i in range(0x54, 0x80))
    rh_hex_s = ", ".join(f"${b:02X}" for b in rh_bin)
    sr_hex_s = ", ".join(f"${b:02X}" for b in sr_bin)

    return f"""
; --- Bank 0x2B Tail: Line 0 Header Formatter (writes $0370..$0381) + Battle 20x8 box + Shop reader ---
build_line0_2b:
    BIT $038D
    BPL .chk_shop_2b
    JMP .box8_2b
.chk_shop_2b:
    BVC .do_hdr
    LDX #${len(sr_bin)-1:02X}
.cp_sr:
    LDA shop_rd_bytes, X
    STA $0310, X
    DEX
    BPL .cp_sr
    JMP $0310
.do_hdr:
    LDX #${len(rh_bin)-1:02X}
.cp_hdr:
    LDA ram_hdr_bytes, X
    STA $0310, X
    DEX
    BPL .cp_hdr
    JSR $0310           ; reads Bank 0x34 name + stats, returns to Bank 0x2B!

    LDA $0682           ; 0=item, 1=tac
    BNE .hdr_tactic
    LDA $0683           ; item_id
    CMP #$4E
    BCS .hdr_item_noneq
    LDA $0387           ; eq_type
    BMI .hdr_def
    LDX #$05            ; "Công:" (5B)
    LDY #$00
    BEQ .hdr_num_lbl
.hdr_def:
    LDX #$04            ; "Thủ:" (4B)
    LDY #lbl_thu-lbl_cong
    BNE .hdr_num_lbl
.hdr_tactic:
    LDX #$04            ; "Mưu:" (4B)
    LDY #lbl_muu-lbl_cong
.hdr_num_lbl:
    JSR .emit_right_num
    JMP .prefix_push
.hdr_item_noneq:
    CMP #$54
    BCS .hdr_item_use
    LDX #$07
.hphu:
    LDA lbl_phu, X
    STA $037A, X
    DEX
    BPL .hphu
    RTS
.hdr_item_use:
    SEC
    SBC #$54
    TAX
    LDA item_tag_tbl, X
    TAX
    LDY tag_offs, X
    STY $04
    LDX #$00
.tlen:
    LDA tag_pool, Y
    CMP #$FF
    BEQ .tgot_len
    INY
    INX
    BNE .tlen
.tgot_len:
    STX $05
    LDA #$12
    SEC
    SBC $05
    TAX
    LDY $04
.tcpy:
    LDA tag_pool, Y
    CMP #$FF
    BEQ .done
    STA $0370, X
    INX
    INY
    BNE .tcpy
.done:
    RTS

.prefix_push:
    STY $04
    STX $05
    LDA $06
    SEC
    SBC $05
    TAX
    LDY $04
.px_lp:
    LDA lbl_cong, Y
    STA $0370, X
    INX
    INY
    DEC $05
    BNE .px_lp
    RTS

.emit_right_num:
    STX $05
    STY $04
    LDA $0386
    LDX #$11
    LDY #$00
    CMP #$64
    BCC .rn_tens
.rn_h:
    CMP #$64
    BCC .rn_tens_put
    SBC #$64
    INY
    BNE .rn_h
.rn_tens_put:
    STA $07
    TYA
    PHA
    LDA $07
    LDY #$00
.rn_tens:
    CMP #$0A
    BCC .rn_ones
    SBC #$0A
    INY
    BNE .rn_tens
.rn_ones:
    STA $0370, X
    DEX
    TYA
    BNE .rn_put_t
    LDA $0386
    CMP #$64
    BCC .rn_done
    LDA #$00
.rn_put_t:
    STA $0370, X
    DEX
    LDA $0386
    CMP #$64
    BCC .rn_done
    PLA
    STA $0370, X
    DEX
.rn_done:
    INX
    STX $06
    LDX $05
    LDY $04
    RTS

.box8_2b:
    ; Draw 20x8 popup box in Battle Tactics ($264A..$273D = R18..R25, cols 10..29)
    ; without touching rows 26..27 (Battle terrain). Uses $0318..$032B ($56=1) so $0300 call_2b stays intact!
    LDA #$05
    STA $038A
    LDA #$01
    STA $038B
    STA $56
    LDA #$09
    STA $0388
    LDA #$00
    STA $0389
    STA $038D           ; reset for Line 0 after return
    LDA #$80
    STA $58
    LDA #$14
    STA $55
    LDA #$4A
    STA $68
    LDA #$26
    STA $69
    LDX #$00            ; row index 0..7 in $04
.b8_row:
    STX $04
    LDY #$01
    TXA
    BEQ .b8_y
    CMP #$07
    BNE .b8_fill
    INY
    BNE .b8_fill
.b8_y:
    DEY
.b8_fill:
    LDA .b8_l, Y
    STA $0318
    LDA .b8_r, Y
    STA $032B
    LDA .b8_m, Y
    LDX #$11
.b8_mid:
    STA $0319, X
    DEX
    BPL .b8_mid
    JSR $DDDE
    LDA $68
    CLC
    ADC #$20
    STA $68
    BCC .b8_nc
    INC $69
.b8_nc:
    LDA $04
    AND #$01
    BEQ .b8_next
    JSR $C37C           ; flush NMI every 2 rows (~46B/frame)
.b8_next:
    LDX $04
    INX
    CPX #$08
    BCC .b8_row
    RTS
.b8_l:
    .byte $6D, $7D, $0B
.b8_m:
    .byte $0C, $0A, $0D
.b8_r:
    .byte $6E, $7E, $6F

ram_hdr_bytes:
    .byte {rh_hex_s}
shop_rd_bytes:
    .byte {sr_hex_s}
lbl_cong:
    .byte {lbl_cong}
lbl_thu:
    .byte {lbl_thu}
lbl_muu:
    .byte {lbl_muu}
lbl_phu:
    .byte {lbl_phu}
tag_offs:
    .byte {tag_offs_s}
tag_pool:
    .byte {tag_pool_s}
item_tag_tbl:
    .byte {item_tags_s}
"""


def _build_bank1f_source(pack: dict, t_bin: bytes, c2b_bin: bytes, cclose_bin: bytes, t_lbl: dict) -> str:
    pairs = pack["pairs"]
    dict_a = ", ".join(f"${a:02X}" for a, _ in pairs)
    dict_b = ", ".join(f"${b:02X}" for _, b in pairs)

    chunks = pack["chunks"]
    c_ends = ", ".join(f"${e:02X}" for _, _, _, _, e in chunks)
    c_starts = ", ".join(f"${s:02X}" for _, _, _, s, _ in chunks)
    c_banks = ", ".join(f"${b:02X}" for b, _, _, _, _ in chunks)
    c_lo_l = ", ".join(f"<${cpu:04X}" for _, cpu, _, _, _ in chunks)
    c_lo_h = ", ".join(f">${cpu:04X}" for _, cpu, _, _, _ in chunks)
    c_hi_l = ", ".join(f"<${cpu + n:04X}" for _, cpu, n, _, _ in chunks)
    c_hi_h = ", ".join(f">${cpu + n:04X}" for _, cpu, n, _, _ in chunks)
    tramp_s = ", ".join(f"${b:02X}" for b in t_bin)
    c2b_s = ", ".join(f"${b:02X}" for b in c2b_bin)
    cclose_s = ", ".join(f"${b:02X}" for b in cclose_bin)

    # RAM scratch map (outside $0100..$01FF coroutine stacks and $0700..$07FF sound/OAM):
    #   $0600..$063F (<=64B): trampolines (used before outer-menu CB4E/$C759 runs on .close)
    #   $0640..$066F (48B): fetched compressed desc (<= 48B)
    #   $0670..$0683 (20B): SV_HOOK, SV_ZP[16] ($0671..$0680), SV_SRC_BANK, SV_TYPE, SV_ORIG_ID
    #   $0310..$036B (<=60B): ram_hdr temp routine (before BPE stack uses $0360)
    #   $03D0..$03D7 (8B): call_cb4e_close on .close (Task 0 stack holds SV_HOOK/ZP via TSX)
    #   $0360..$036F (16B): BPE recursion stack
    #   $0370..$0381 (18B): current line char buffer (Line 0, 1, 2)
    #   $0386..$038D (8B): SV_PW($0386), SV_EQ($0387), SV_ROW_LO..SV_COL_HI($0388..$038B), src_off($038C), cur_line($038D)
    return f"""
; --- Bank 0x1F ($BBCF..$BFFF) Press-SELECT Item/Tactic Description Viewer ---
; Input: A = hook_id (0 = Hook A $CF75, 1 = Hook B $8983)

desc_entry:
    STA $0670           ; SV_HOOK
    LDX #$0F
.save_zp:
    LDY .sv_zp_tbl, X
    LDA $00, Y
    STA $0671, X
    DEX
    BPL .save_zp

    LDA $50
    LDX #$09
.disp_lp:
    CMP .disp_ids, X
    BEQ .disp_hit
    DEX
    BPL .disp_lp
.bail_early:
    LDA $0670
    RTS
.disp_hit:
    LDA .disp_hi, X
    PHA
    LDA .disp_lo, X
    PHA
    RTS
.sv_zp_tbl:
    .byte $50, $54, $56, $58, $5B, $5C, $4A, $6E, $6F, $7B, $96, $55, $60, $61, $62, $63
.disp_ids:
    .byte $07, $08, $1A, $2F, $1C, $31, $32, $36, $37, $38
.disp_lo:
    .byte <.menu_07-1, <.menu_08-1, <.menu_1a-1, <.menu_2f-1, <.menu_1c-1, <.menu_31-1, <.menu_32-1, <.menu_36-1, <.menu_37-1, <.menu_38-1
.disp_hi:
    .byte >.menu_07-1, >.menu_08-1, >.menu_1a-1, >.menu_2f-1, >.menu_1c-1, >.menu_31-1, >.menu_32-1, >.menu_36-1, >.menu_37-1, >.menu_38-1

.menu_07:
    LDX $4A
    LDA $FF60, X
    CLC
    ADC $5B
    TAX
    LDA $60CC, X
    JMP .got_item_mask

.menu_08:
    LDA $4A
    ASL A
    ASL A
    JSR .add_5bc
    LDA $6174, X
    JMP .got_item_mask

.menu_1a:
    LDA #$40            ; $6E/$6F points into Bank 0x35 ($A000..$BFFF), so read via Bank 0x2B -> RAM stub
    STA $038D
    JSR .run_2b
    LDA $04
    JMP .got_item_mask

.menu_2f:
    LDA $6548
    JSR .page8_idx
    LDA $6540, X
    JMP .got_item_mask

.menu_1c:
    LDA $6038
    JSR .page8_idx
    LDA $6030, X
    JMP .got_item_mask

.page8_idx:
    BEQ .p8_ok
    LDA $54
    SEC
    SBC #$01
    CMP $5B
    BNE .p8_ok
    PLA
    PLA
    JMP .bail_early
.p8_ok:
    LDA $6E
    ASL A
    ASL A
    ASL A
    CLC
    ADC $5B
    TAX
    RTS

.got_item_mask:
    AND #$7F
    CMP #$08
    BCC .bail_item
    STA $0683           ; SV_ORIG_ID
    LDX #$00
    STX $0682           ; SV_TYPE = 0 (Item)
    SEC
    SBC #$08
.got_unified:
    LDX #$00
.chk_chunk:
    CMP .chunk_end, X
    BCC .found_chunk
    INX
    BNE .chk_chunk
.found_chunk:
    SEC
    SBC .chunk_start, X
    TAY
    LDA .chunk_lo_l, X
    STA $00
    LDA .chunk_lo_h, X
    STA $01
    LDA .chunk_hi_l, X
    STA $02
    LDA .chunk_hi_h, X
    STA $03
    LDA .chunk_bank, X
    JMP .open_and_show

.bail_item:
    JMP .bail_early

.chunk_end:
    .byte {c_ends}
.chunk_start:
    .byte {c_starts}
.chunk_bank:
    .byte {c_banks}
.chunk_lo_l:
    .byte {c_lo_l}
.chunk_lo_h:
    .byte {c_lo_h}
.chunk_hi_l:
    .byte {c_hi_l}
.chunk_hi_h:
    .byte {c_hi_h}

.menu_31:
    LDX $5B
    LDA $670D, X
    JMP .got_tac

.menu_32:
    LDX $5B
    LDA $66CD, X
    JMP .got_tac

.menu_36:
    LDA $5B
    CMP #$02
    BEQ .bail_item
    ASL A
    CLC
    ADC $5C
    TAX
    LDA $66C9, X
    JMP .got_tac

.menu_37:
    LDA $66D3
    JSR .page5_chk
    LDA $66CD, X
    JMP .got_tac

.menu_38:
    LDA $6719
    JSR .page5_chk
    LDA $6713, X

.got_tac:
    BEQ .bail_item
    CMP #$37
    BCS .bail_item
    STA $0683           ; SV_ORIG_ID
    LDX #$01
    STX $0682           ; SV_TYPE = 1 (Tactic)
    CLC
    ADC #$78
    JMP .got_unified

.page5_chk:
    BEQ .p5_ok
    LDA $5B
    CMP #$02
    BNE .p5_ok
    LDA $5C
    CMP #$01
    BNE .p5_ok
    PLA
    PLA
    JMP .bail_early
.p5_ok:
    LDA $6E
    ASL A
    ASL A
    CLC
    ADC $6E
.add_5bc:
    STA $00
    LDA $5B
    ASL A
    CLC
    ADC $5C
    ADC $00
    TAX
    RTS

.open_and_show:
    PHA
    TYA
    PHA
    LDA #$2C
    JSR $C746

    ; Install RAM trampolines at $0600..$063F (safe until outer menus redraw via $C759)
    LDX #${len(t_bin)-1:02X}
.cp_tramp:
    LDA ram_tramp_tpl, X
    STA $0600, X
    DEX
    BPL .cp_tramp

    ; Fetch compressed desc from source bank into $0640..$066F
    PLA
    TAY
    PLA
    JSR ${t_lbl['ram_fetch']:04X}

    ; Open popup box:
    ; - Overworld: Menu 0x01 ($58=0)
    ; - Battle Items (0x1C): Menu 0x15 ($58=$88, rows 18..27)
    ; - Battle Tactics (0x36/0x37/0x38): Bank 0x2B 20x8 box (rows 18..25), preserving rows 26..27
    LDA $73
    BNE .box_battle
    LDA #$00
    STA $58
    LDX #$01
    BNE .do_box         ; LDX #$01 clears Z, so BNE branches unconditionally!
.box_battle:
    LDA $50
    CMP #$1C
    BEQ .box_15
    LDA #$80
    STA $038D
    JSR .run_2b
    BEQ .start_lines    ; Bank 0x2B clears $038D=0 and $C6E5 returns with A=0 (Z=1)
.box_15:
    LDA #$88
    STA $58
    LDX #$15
.do_box:
    JSR ${t_lbl['call_cb4e']:04X}

    ; Save left column ($0E, $0F) in $038A/$038B, compute top ($0C, $0D) = base + 2 in $0388/$0389
    LDA $0E
    STA $038A
    LDA $0F
    STA $038B
    JSR $D425
    LDA #$02
    JSR $D7B5
    LDA $0C
    STA $0388
    LDA $0D
    STA $0389

.start_lines:
    LDA #$00
    STA $038C           ; compressed src offset
    STA $038D           ; current line (0, 1, 2)

.line_loop:
    LDX #$11
    LDA #$0A
.clr_lbuf:
    STA $0370, X
    DEX
    BPL .clr_lbuf

    LDA $038D
    BNE .decode_desc_line

.do_line0:
    JSR .run_2b         ; maps $2A -> calls build_line0_2b -> restores $1E!
    JMP .prep_2row
.run_2b:
    LDX #${len(c2b_bin)-1:02X}
.cp_c2b:
    LDA call_2b_tpl, X
    STA $0300, X
    DEX
    BPL .cp_c2b
    JMP $0300

    ; --- Lines 1 & 2: Decode compressed BPE description into $0370..$0381 ---
.decode_desc_line:
    LDA #$00
    STA $05             ; bpe stack len
    STA $04             ; out_i (0..18)
.dec_next:
    LDX $05
    BEQ .read_src
    DEX
    STX $05
    LDA $0360, X
    JMP .got_sym
.read_src:
    LDX $038C
    LDA $0640, X
    INC $038C
.got_sym:
    CMP #$FE
    BCS .prep_2row
    CMP #${pack['tok_base']:02X}
    BCC .emit_char
    SEC
    SBC #${pack['tok_base']:02X}
    TAY
    LDX $05
    LDA dict_b, Y
    STA $0360, X
    INX
    LDA dict_a, Y
    STA $0360, X
    INX
    STX $05
    BPL .dec_next
.emit_char:
    LDX $04
    CPX #$12
    BCS .dec_next
    STA $0370, X
    INC $04
    BPL .dec_next

.prep_2row:
    LDX #$11
    LDA #$0A
.clr_r03:
    STA $0300, X
    STA $0318, X
    DEX
    BPL .clr_r03

    LDY #$00
    LDX #$00
.conv_loop:
    LDA $0370, Y
    JSR $D5AD
    INY
    CPY #$12
    BNE .conv_loop

    LDX #$03
.ld_coords:
    LDA $0388, X
    STA $0C, X
    DEX
    BPL .ld_coords
    LDA $038D
    BEQ .skip_add_y
    JSR $D7B5
.skip_add_y:
    JSR $D7ED
    LDA $68
    CLC
    ADC #$21
    STA $68

    LDA #$12
    STA $55
    LDA #$00
    STA $56
    JSR $DDDE
    LDA $68
    CLC
    ADC #$20
    STA $68
    BCC .no_c
    INC $69
.no_c:
    LDA $69
    AND #$03
    CMP #$03
    BNE .no_vwrap
    LDA $68
    CMP #$C0
    BCC .no_vwrap
    AND #$1F
    STA $68
    LDA $69
    AND #$FC
    STA $69
.no_vwrap:
    LDA #$01
    STA $56
    JSR $DDDE
    JSR ${t_lbl['call_c37c']:04X}

    INC $038D
    LDA $038D
    CMP #$03
    BCS .wait_close
    JMP .line_loop

.wait_close:
    JSR ${t_lbl['call_c37c']:04X}
    LDA $F5
    AND #$E0
    BEQ .wait_close
    LDA #$2C
    JSR $C746

    ; Restore ZP (including $60..$63) while $0671..$0680 is still intact
    LDX #$0F
.rz0_lp:
    LDY .sv_zp_tbl, X
    LDA $0671, X
    STA $00, Y
    DEX
    BPL .rz0_lp

    LDA $73
    BNE .prep_close_stub
    JSR ${t_lbl['call_cf9e_6']:04X}  ; restore OW map rows 18..29 (never calls $C759)
    LDX #$03
.rst_60:
    LDA $067D, X
    STA $60, X
    DEX
    BPL .rst_60

.prep_close_stub:
    ; Install call_cb4e_close at $03D0..$03D7 (outside $0300..$035F & $0600..$06FF)
    LDX #${len(cclose_bin)-1:02X}
.cp_cclose:
    LDA call_close_tpl, X
    STA $03D0, X
    DEX
    BPL .cp_cclose

    ; Preserve SV_HOOK + SV_ZP[0..15] on Task 0's stack across $CB4E/$C759
    ; Stack: $0111,X=SV_HOOK, $0110,X=SV_50, $010D,X=SV_58
    LDX #$00
.psh_sv:
    LDA $0670, X
    PHA
    INX
    CPX #$11
    BCC .psh_sv

    LDA #$00
    STA $7B             ; Battle Tactics ($36/$37/$38) & Hook B (0x08/0x07) index from $7B=0 during CB4E
    TSX
    LDA $73
    BEQ .close_ow

    LDA $0110, X        ; SV_50
    CMP #$1C
    BNE .close_btl_rest
    LDA #$88
    STA $58
    LDX #$15
    JSR $03D0           ; call_cb4e_close
    TSX
.close_btl_rest:
    LDA $010D, X        ; SV_58
    STA $58
    JMP .close_ow_single
.close_ow:
    LDA $0111, X        ; SV_HOOK
    BEQ .chk_2f
    LDX #$2E            ; Hook B: redraw Công/Thủ (bottom-right)
    JSR $03D0
    TSX
    LDA $0110, X        ; SV_50 (0x07 or 0x08)
    EOR #$0F            ; 0x07 <-> 0x08
    TAX
    JSR $03D0
    JMP .close_ow_single
.chk_2f:
    LDA $0110, X        ; SV_50
    CMP #$2F
    BNE .close_ow_single
    LDX #$24            ; Storage: redraw Leave/Get (bottom-right)
    JSR $03D0
.close_ow_single:
    TSX
    LDA $0110, X        ; SV_50
    TAX
    JSR $03D0           ; call_cb4e_close

.restore_done:
    LDX #$0F
.rz_lp:
    LDY .sv_zp_tbl, X
    PLA
    STA $00, Y
    DEX
    BPL .rz_lp
    LDX #$00
    STX $F5             ; clear edge-triggered button bits so popup close doesn't leak
    PLA                 ; A = SV_HOOK
    RTS

ram_tramp_tpl:
    .byte {tramp_s}
call_2b_tpl:
    .byte {c2b_s}
call_close_tpl:
    .byte {cclose_s}
dict_a:
    .byte {dict_a}
dict_b:
    .byte {dict_b}
"""


def _assemble_all(pack: dict):
    """Build Bank 0x2B header formatter + RAM snippets + Bank 0x1F core."""
    assert len(pack["blob_2b"]) == 0, "Expected 2D + 0E to fit all 175 entries before Bank 2B!"
    _, _, rh_bin, sr_bin, _, _ = _build_ram_snippets(BANK_2B_CPU)
    b2b_bin, b2b_lbl = Asm6502(BANK_2B_CPU).assemble(_build_bank2b_line0_source(rh_bin, sr_bin))
    assert len(b2b_bin) <= BANK_2B_END - BANK_2B_CPU, (
        f"Bank 0x2B overflow: {len(b2b_bin)}B > {BANK_2B_END - BANK_2B_CPU}B"
    )
    t_bin, c2b_bin, _, _, cclose_bin, t_lbl = _build_ram_snippets(b2b_lbl["build_line0_2b"])
    b1f_bin, b1f_lbl = Asm6502(BANK_1F_CPU).assemble(_build_bank1f_source(pack, t_bin, c2b_bin, cclose_bin, t_lbl))
    assert len(b1f_bin) <= BANK_1F_END - BANK_1F_CPU, (
        f"Bank 0x1F overflow: {len(b1f_bin)}B > {BANK_1F_END - BANK_1F_CPU}B"
    )
    return b1f_bin, b1f_lbl, b2b_bin, rh_bin


def patch_desc_viewer(prg: bytearray, skip_check_overlap: bool = False):
    """Assemble and install the Press-SELECT description viewer into PRG ROM."""
    pack = compress_entries()

    off_2d = 0x2D * 0x2000 + (BANK_2D_CPU - 0xA000)
    off_2b = 0x2B * 0x2000 + (BANK_2B_CPU - 0xA000)
    if not skip_check_overlap:
        assert all(b == 0xFF for b in prg[off_2d : off_2d + (BANK_2D_END - BANK_2D_CPU)]), \
            "Bank 0x2D target region is not all 0xFF (overlap with packed dialogues?)"
        assert all(b == 0xFF for b in prg[off_2b : off_2b + (BANK_2B_END - BANK_2B_CPU)]), \
            "Bank 0x2B target region is not all 0xFF (overlap with packed dialogues?)"

    b1f_bin, labels, b2b_bin, rh_bin = _assemble_all(pack)
    desc_entry = labels["desc_entry"]

    # 1. Bank 0x1F core handler + BPE dict ($BBCF..$BFFF)
    b1f_off = 0x1F * 0x2000 + (BANK_1F_CPU - 0xA000)
    prg[b1f_off : b1f_off + len(b1f_bin)] = b1f_bin

    # 2. Bank 0x2B dynamic Line 0 header builder ($B715..$B9AF)
    off_2b = 0x2B * 0x2000 + (BANK_2B_CPU - 0xA000)
    prg[off_2b : off_2b + len(b2b_bin)] = b2b_bin

    # 3. Compressed desc chunks in Bank 0x2D and Bank 0x0E
    off_2d = 0x2D * 0x2000 + (BANK_2D_CPU - 0xA000)
    prg[off_2d : off_2d + len(pack["blob_2d"])] = pack["blob_2d"]

    off_0e = 0x0E * 0x2000 + (BANK_0E_CPU - 0x8000)
    prg[off_0e : off_0e + len(pack["blob_0e"])] = pack["blob_0e"]

    # 4. Hook A: Bank 31 $CF80..$CF8B -> $FFE0 -> $D5B4
    orig_cf80 = bytes.fromhex("a5 f5 29 80 d0 09 a5 f5 29 40 f0 e9")
    assert prg[0x7CF80:0x7CF8C] == orig_cf80, f"Unexpected bytes at $CF80: {prg[0x7CF80:0x7CF8C].hex()}"
    prg[0x7CF80:0x7CF8C] = bytes([
        0x24, 0xF5, 0x30, 0x0B, 0x70, 0x06, 0x4C, 0xE0, 0xFF, 0xEA, 0xEA, 0xEA,
    ])
    assert prg[0x7FFE0:0x7FFF0] == b"\x00" * 16
    prg[0x7FFE0:0x7FFEE] = bytes([
        0xA5, 0xF5, 0x29, 0x20, 0xD0, 0x03, 0x4C, 0x75, 0xCF, 0xA9, 0x00, 0x4C, 0xB4, 0xD5,
    ])

    assert prg[0x7D5B4:0x7D5C6] == b"\xEA" * 18
    prg[0x7D5B4:0x7D5C6] = bytes([
        0x48, 0xA9, 0x1E, 0x20, 0xE5, 0xC6, 0x68,
        0x20, desc_entry & 0xFF, desc_entry >> 8,
        0xD0, 0x03, 0x4C, 0x75, 0xCF, 0x4C, 0xEE, 0xC2,
    ])

    assert prg[0x7C2EE:0x7C2FA] == b"\xEA" * 12
    prg[0x7C2EE:0x7C2F6] = bytes([0xA9, 0x3C, 0x20, 0xE5, 0xC6, 0x4C, 0x72, 0x89])

    # 5. Hook B: Bank 0x3C $8983..$898E -> Bank 0x3D $BFE4 -> $D5B4
    orig_8983 = bytes.fromhex("a5 f5 29 80 d0 3b a5 f5 29 40 f0 0a")
    off_8983 = 0x3C * 0x2000 + (0x8983 - 0x8000)
    assert prg[off_8983 : off_8983 + 12] == orig_8983
    prg[off_8983 : off_8983 + 12] = bytes([
        0x24, 0xF5, 0x30, 0x3D, 0x70, 0x06, 0x4C, 0xE4, 0xBF, 0xEA, 0xEA, 0xEA,
    ])
    off_bfe4 = 0x3D * 0x2000 + (0xBFE4 - 0xA000)
    assert prg[off_bfe4 : off_bfe4 + 28] == b"\xFF" * 28
    prg[off_bfe4 : off_bfe4 + 14] = bytes([
        0xA5, 0xF5, 0x29, 0x20, 0xD0, 0x03, 0x4C, 0x99, 0x89, 0xA9, 0x01, 0x4C, 0xB4, 0xD5,
    ])

    return {
        "bank_1f_bytes": len(b1f_bin),
        "bank_2b_bytes": len(b2b_bin),
        "bank_2d_bytes": len(pack["blob_2d"]),
        "bank_0e_bytes": len(pack["blob_0e"]),
        "bpe_tokens": len(pack["pairs"]),
    }


if __name__ == "__main__":
    p = compress_entries()
    b1f, lbl, b2b, rh = _assemble_all(p)
    print(f"Round-trip OK! BPE tokens={len(p['pairs'])} (base=0x{p['tok_base']:02X}), ram_hdr={len(rh)}B")
    print(f"Bank 0x1F ASM+dict:  {len(b1f)} / {BANK_1F_END - BANK_1F_CPU} B (desc_entry=${lbl['desc_entry']:04X})")
    print(f"Bank 0x2B Line0 fmt: {len(b2b)} / {BANK_2B_END - BANK_2B_CPU} B")
    print(f"Bank 0x2D desc 1:    {len(p['blob_2d'])} / {BANK_2D_END - BANK_2D_CPU} B")
    print(f"Bank 0x0E desc 2:    {len(p['blob_0e'])} / {BANK_0E_END - BANK_0E_CPU} B")
    for ch in p["chunks"]:
        print(f"  chunk bank=${ch[0]:02X} base=${ch[1]:04X} cnt={ch[2]} range=[{ch[3]}..{ch[4]})")
