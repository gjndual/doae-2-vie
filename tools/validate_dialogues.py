#!/usr/bin/env python3
"""Validate translated Vietnamese dialogues in data/dialogues_b21..24.json."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# Control tags that MUST match exactly between en and vi (ignoring {BR} which can be re-wrapped)
KEEP_TAG_RE = re.compile(
    r"\{(?:OFF(?:_4A|_4B|_4C_4B_4A|:0x[0-9A-Fa-f]{2})"
    r"|ITEM(?:_4D|:0x[0-9A-Fa-f]{2})"
    r"|HERO_(?:PARTY|07|6078)"
    r"|ASM:\$[0-9A-Fa-f]{4}"
    r"|JMP:\$[0-9A-Fa-f]{4}"
    r"|CALL_(?:EE|EF|CE|CF):0x[0-9A-Fa-f]{2}"
    r"|END|END_FE)\}"
)

ALL_TAG_RE = re.compile(r"\{[^}]+\}|<[0-9A-Fa-f]{2}>|\n")


def validate_bank(bank: int) -> list:
    path = DATA_DIR / f"dialogues_b{bank}.json"
    obj = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    for idx, entry in enumerate(obj["entries"]):
        en = entry["en"]
        vi = entry.get("vi", "")
        addr = entry["addr"]
        if not vi.strip():
            errors.append(f"b{bank} {addr} (#{idx}): empty 'vi'")
            continue
        en_tags = KEEP_TAG_RE.findall(en)
        vi_tags = KEEP_TAG_RE.findall(vi)
        if en_tags != vi_tags:
            errors.append(f"b{bank} {addr} (#{idx}): tag mismatch EN={en_tags} VI={vi_tags}")
        # Check no leftover raw placeholders like <2C> <2E> <2F> <6C>
        for bad_hex in ("<2C>", "<2E>", "<2F>", "<6C>"):
            if bad_hex in vi:
                errors.append(f"b{bank} {addr} (#{idx}): unreplaced {bad_hex} in VI")
        # Strip tags and verify every printable character encodes cleanly with font_vi.encode_2row
        plain = ALL_TAG_RE.sub("", vi)
        try:
            font_vi.encode_2row(plain)
        except ValueError as e:
            errors.append(f"b{bank} {addr} (#{idx}): {e}")
    return errors


def main():
    banks = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else [21, 22, 23, 24]
    total_err = 0
    for bk in banks:
        errs = validate_bank(bk)
        total_err += len(errs)
        print(f"Bank {bk}: {len(errs)} errors")
        for e in errs[:20]:
            print(" ", e)
    sys.exit(1 if total_err else 0)


if __name__ == "__main__":
    main()
