#!/usr/bin/env python3
"""Populate concise Vietnamese descriptions (<= 18 tiles/line, 3 lines total)
into data/items.json (128 items) and data/tactics.json (55 tactics).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_vi

ROOT = Path(__file__).resolve().parent.parent
ROM_PATH = ROOT / "Destiny of an Emperor II (VI).nes"
DATA_DIR = ROOT / "data"

# Custom 2-line descriptions (<= 18 chars per line) for every item
ITEM_DESC_OVERRIDES = {
    0x08: ("Đoản Kiếm", "Công:10", "Vũ khí hệ Kiếm."),
    0x09: ("Kiếm Đồng", "Công:20", "Vũ khí hệ Kiếm."),
    0x0A: ("Kiếm Sắt", "Công:40", "Vũ khí hệ Kiếm."),
    0x0B: ("Kiếm Sấm", "Công:80", "Vũ khí hệ Kiếm."),
    0x0C: ("Long Kiếm", "Công:120", "Vũ khí hệ Kiếm."),
    0x0D: ("Phủ Đá", "Công:10", "Vũ khí hệ Rìu."),
    0x0E: ("Phủ Đồng", "Công:20", "Vũ khí hệ Rìu."),
    0x0F: ("Phủ Sắt", "Công:40", "Vũ khí hệ Rìu."),
    0x10: ("Phủ Cương", "Công:80", "Vũ khí hệ Rìu."),
    0x11: ("Hỏa Phủ", "Công:120", "Vũ khí hệ Rìu."),
    0x12: ("Thương Gỗ", "Công:10", "Vũ khí hệ Thương."),
    0x13: ("Th.Đồng", "Công:20", "Vũ khí hệ Thương."),
    0x14: ("Thương Sắt", "Công:40", "Vũ khí hệ Thương."),
    0x15: ("Th.Cương", "Công:80", "Vũ khí hệ Thương."),
    0x16: ("Hàn Mâu", "Công:120", "Vũ khí hệ Thương."),
    0x17: ("Cung Đá", "Công:6", "Vũ khí hệ Cung."),
    0x18: ("Cung Đồng", "Công:12", "Vũ khí hệ Cung."),
    0x19: ("Cung Sắt", "Công:24", "Vũ khí hệ Cung."),
    0x1A: ("Cung Cương", "Công:50", "Vũ khí hệ Cung."),
    0x1B: ("Hỏa Cung", "Công:70", "Vũ khí hệ Cung."),
    0x1C: ("Đao Đá", "Công:10", "Vũ khí hệ Đao."),
    0x1D: ("Đao Đồng", "Công:20", "Vũ khí hệ Đao."),
    0x1E: ("Đao Sắt", "Công:40", "Vũ khí hệ Đao."),
    0x1F: ("Đao Cương", "Công:80", "Vũ khí hệ Đao."),
    0x20: ("Thanh Long", "C:120", "Thanh Long Yển Đao\nuy lực cực mạnh."),
    0x21: ("Thanh Công", "C:235", "Thần kiếm cực mạnh"),
    0x22: ("Đế Đao", "Công:150", "Vũ khí hệ Đao."),
    0x23: ("Thôn Vũ", "Công:200", "Thần đao cực mạnh."),
    0x24: ("Bào Vải", "Thủ:5", "Áo giáp tăng Thủ."),
    0x25: ("Giáp Da", "Thủ:10", "Áo giáp tăng Thủ."),
    0x26: ("Giáp Đồng", "Thủ:15", "Áo giáp tăng Thủ."),
    0x27: ("Giáp Sắt", "Thủ:25", "Áo giáp tăng Thủ."),
    0x28: ("Giáp Cương", "Thủ:40", "Áo giáp tăng Thủ."),
    0x29: ("Giáp Hỏa", "Thủ:60", "Áo giáp tăng Thủ."),
    0x2A: ("Long Giáp", "Thủ:65", "Áo giáp tăng Thủ."),
    0x2B: ("Giáp Mây", "Thủ:75", "Đằng Giáp tối ưu\nThủ cao nhất game."),
    0x2C: ("Khăn Vải", "Thủ:5", "Mũ giáp tăng Thủ."),
    0x2D: ("Mũ Da", "Thủ:10", "Mũ giáp tăng Thủ."),
    0x2E: ("Mũ Đồng", "Thủ:15", "Mũ giáp tăng Thủ."),
    0x2F: ("Mũ Sắt", "Thủ:20", "Mũ giáp tăng Thủ."),
    0x30: ("Mũ Cương", "Thủ:30", "Mũ giáp tăng Thủ."),
    0x31: ("Khiên Gỗ", "Thủ:5", "Khiên tăng Thủ."),
    0x32: ("Khiên Da", "Thủ:10", "Khiên tăng Thủ."),
    0x33: ("Khiên Vảy", "Thủ:15", "Khiên tăng Thủ."),
    0x34: ("Khiên Đồng", "Thủ:25", "Khiên tăng Thủ."),
    0x35: ("Khiên Sắt", "Thủ:40", "Khiên tăng Thủ."),
    0x36: ("Khiên Cương", "Thủ:50", "Khiên tăng Thủ."),
    0x37: ("Khiên Hỏa", "Thủ:60", "Khiên tăng Thủ."),
    0x38: ("Nộ Long", "Công:200", "Thần kiếm cực mạnh"),
    0x39: ("Thiên Kiếm", "C:220", "Thần kiếm cực mạnh"),
    0x3A: ("Hổ Phủ", "Công:150", "Thần phủ cực mạnh."),
    0x3B: ("Liên Kiếm", "Công:90", "Kiếm liên hoàn\nđánh 2 lần 1 lượt."),
    0x3C: ("Chính Tông", "C:235", "Thần đao cực mạnh."),
    0x3D: ("Song Phủ", "Công:120", "Song phủ cực mạnh\nđánh 2 lần 1 lượt."),
    0x3E: ("Lôi Phủ", "Công:235", "Thần phủ cực mạnh."),
    0x3F: ("Nỏ Liên", "Công:60", "Nỏ liên hoàn bắn\ntoàn đội địch."),
    0x40: ("Long Mâu", "Công:220", "Thần mâu cực mạnh."),
    0x41: ("Lạc Mâu", "Công:150", "Thần mâu cực mạnh."),
    0x42: ("Cường Mâu", "Công:200", "Thần mâu cực mạnh."),
    0x43: ("Xà Mâu", "Công:235", "Bát Xà Mâu\nuy lực cực mạnh."),
    0x44: ("Nguyệt Đao", "C:220", "Thần đao cực mạnh."),
    0x45: ("Hàn Cung", "Công:90", "Thần cung cực mạnh"),
    0x46: ("Do Cơ", "Công:132", "Thần cung cực mạnh"),
    0x47: ("Lý Quảng", "Công:140", "Thần cung cực mạnh"),
    0x48: ("Mũ Gió", "Thủ:40", "Mũ giáp tăng Thủ."),
    0x49: ("Mũ Trời", "Thủ:50", "Mũ giáp tăng Thủ."),
    0x4A: ("Phúc Khiên", "Thủ:110", "Khiên tăng Thủ."),
    0x4B: ("Lôi Khiên", "Thủ:80", "Khiên tăng Thủ."),
    0x4C: ("Bán Nguyệt", "C:120", "Vũ khí hệ Cung."),
    0x4D: ("Tế Phủ", "Công:220", "Thần phủ cực mạnh."),
    0x4E: ("Binh Thư", "Phụ kiện", "Mạnh Đức Tân Thư\ntăng Trí và kế."),
    0x4F: ("Hồng Báo", "Báu vật", "Giáp da báo quý\nphòng ngự ẩn giấu."),
    0x50: ("Xích Thố", "Phụ kiện", "Thần mã ngàn dặm\ntăng Nhanh tối đa."),
    0x51: ("Tuấn Mã", "Phụ kiện", "Ngựa chiến khỏe\ntăng Nhanh rõ rệt."),
    0x52: ("Hài Gió", "Phụ kiện", "Đi trên bản đồ\nnhanh gấp đôi."),
    0x53: ("Hộ Uyển", "Phụ kiện", "Đeo vào tăng mạnh\ntỉ lệ đánh trúng."),
    0x54: ("Đan Thảo", "Hồi quân", "Hồi tầm 100 quân\ncho 1 tướng ta."),
    0x55: ("Đan Đồng", "Hồi quân", "Hồi tầm 300 quân\ncho 1 tướng ta."),
    0x56: ("Đan Bạc", "Hồi quân", "Hồi tầm 800 quân\ncho 1 tướng ta."),
    0x57: ("Đan Vàng", "Hồi quân", "Hồi tầm 2000 quân\ncho 1 tướng ta."),
    0x58: ("Thần Đan", "Hồi quân", "Hồi đầy toàn bộ\nquân cho 1 tướng."),
    0x59: ("Ngân Thư", "Hồi đội", "Hồi một lượng quân\ncho toàn đội ta."),
    0x5A: ("Kim Thư", "Hồi đội", "Hồi đầy toàn bộ\nquân cho cả đội."),
    0x5B: ("Trí Đan", "Tăng lực", "Thuốc quý tăng sức\nđánh cho tướng ta."),
    0x5C: ("Cánh Hạc", "Di chuyển", "Bay ngay về thành\nđã từng ghé qua."),
    0x5D: ("Trướng", "Nghỉ ngơi", "Dựng trại hồi đầy\ncả đội ngoài map."),
    0x5E: ("Đạn Khói", "Tránh", "Tạm tránh gặp địch\ntrên bản đồ."),
    0x5F: ("Mưu Đan", "Hồi K.P", "Hồi điểm Kế Sách\ncho quân sư ta."),
    0x60: ("Mưu Đan", "Hồi K.P", "Hồi điểm Kế Sách\ncho quân sư ta."),
    0x61: ("Mưu Đan", "Hồi K.P", "Hồi điểm Kế Sách\ncho quân sư ta."),
    0x62: ("Hoàn Hồn", "Hồi sinh", "Cứu sống 1 tướng\nbị hạ trong trận."),
    0x63: ("Thư Trịnh", "Nhiệm vụ", "Thư Trịnh Huyền\ngửi Viên Thiệu."),
    0x64: ("Thư Trịnh", "Nhiệm vụ", "Thư Trịnh Huyền\ngửi Viên Thiệu."),
    0x65: ("Tiên Đan", "Cực phẩm", "Hồi đầy quân và\nKế Sách cho tướng."),
    0x66: ("Hỏa Thư", "Công kích", "Gọi lửa lớn đánh\ntoàn bộ quân địch."),
    0x67: ("Thủy Thư", "Công kích", "Gọi nước lũ đánh\ntoàn bộ quân địch."),
    0x68: ("Sách Đá", "Công kích", "Gọi đá rơi xuống\ntoàn bộ quân địch."),
    0x69: ("Binh Thư", "Trận đồ", "Sách binh pháp\ndùng trong trận."),
    0x6A: ("Phù Chú", "Công kích", "Phóng bùa chú đánh\ntoàn bộ quân địch."),
    0x6B: ("Trà Thơm", "Nhiệm vụ", "Trà ngon dùng tiếp\nkhách hoặc nhiệm."),
    0x6C: ("Bình Nước", "Nhiệm vụ", "Bình đựng nước\nđể pha trà thơm."),
    0x6D: ("Bình Trà", "Nhiệm vụ", "Bình pha trà quý\ndùng cho nhiệm vụ."),
    0x6E: ("Bản Đồ", "Nhiệm vụ", "Bản đồ địa hình\nmở đường đi tiếp."),
    0x6F: ("Đồ Thục", "Nhiệm vụ", "Bản đồ Tây Thục\nTrương Tùng tặng."),
    0x70: ("Thư Hồ Ban", "Đạo cụ", "Thư gửi Hồ Ban\nxin mở đường ải."),
    0x71: ("Gió Đông", "Nhiệm vụ", "Gọi gió Đông thổi\ntại Xích Bích."),
    0x72: ("Diêm Tiêu", "Chế nổ", "Dùng kết hợp với\nCành Khô chế nổ."),
    0x73: ("Cành Khô", "Chế nổ", "Dùng kết hợp với\nDiêm Tiêu chế nổ."),
    0x74: ("Thuốc Nổ", "Phá đá", "Đặt nổ phá tảng đá\nchắn đường đi."),
    0x75: ("Mưa Tên", "Công kích", "Bắn mưa tên xuống\ntoàn bộ quân địch."),
    0x76: ("Binh Phù", "Nhiệm vụ", "Tín vật điều binh\nqua cửa ải lớn."),
    0x77: ("Túi Gấm", "Nhiệm vụ", "Túi gấm kế sách\nmở khi nguy cấp."),
    0x78: ("Do Cơ", "Báu vật", "Vật phẩm cổ truyền\ncó uy lực riêng."),
    0x79: ("Rượu", "Nhiệm vụ", "Bình rượu ngon\ndùng cho nhiệm vụ."),
    0x7A: ("Thư Lưu Bị", "Đạo cụ", "Thư tay của Lưu Bị\ngửi các đồng minh."),
    0x7B: ("Huyết Thư", "Nhiệm vụ", "Mật thư viết bằng\nmáu gửi cầu viện."),
    0x7C: ("Khóa Đồng", "Mở khóa", "Chìa khóa đồng mở\ncổng, rương báu."),
    0x7D: ("Hỏa Dược", "Phá tường", "Thuốc nổ mạnh phá\nđá tảng cản lối."),
    0x7E: ("Thư Tiến", "Nhiệm vụ", "Thư tiến cử hiền\ntài Gia Cát Lượng."),
    0x7F: ("Lệnh Bài", "Chứng thư", "Lệnh bài thông\nhành qua cửa ải."),
}

TACTIC_DESC = {
    0x00: ("Liên Hỏa", "Gây sát thương lửa\nnhẹ lên 1 địch."),
    0x01: ("Liên Hỏa", "Gây sát thương lửa\nnhẹ lên 1 địch."),
    0x02: ("Hỏa Ngục", "Gây sát thương lửa\nvừa lên 1 địch."),
    0x03: ("Viêm Hỏa", "Thiêu đốt mạnh mẽ\n1 quân địch."),
    0x04: ("Đại Nhiệt", "Lửa lớn thiêu rụi\n1 quân địch."),
    0x05: ("Hỏa Thần", "Biển lửa thiêu rụi\ntoàn bộ quân địch."),
    0x06: ("Thủy Đồ", "Gần sông: đánh\nnước nhẹ 1 địch."),
    0x07: ("Thủy Tinh", "Gần sông: đánh\nnước vừa 1 địch."),
    0x08: ("Thủy Lôi", "Gần sông: nước lớn\nđánh 1 quân địch."),
    0x09: ("Hồng Thủy", "Gần sông: lũ lớn\ncuốn 1 quân địch."),
    0x0A: ("Thủy Long", "Gọi rồng nước đánh\ntoàn bộ quân địch."),
    0x0B: ("Lạc Mộc", "Ném gỗ đá đánh nhẹ\n1 quân địch."),
    0x0C: ("Lưu Mộc", "Lao gỗ đá đánh vừa\n1 quân địch."),
    0x0D: ("Lạc Thạch", "Đá rơi gây sát th.\nmạnh lên 1 địch."),
    0x0E: ("Đầu Thạch", "Ném đá tảng gây\nsát thương lớn."),
    0x0F: ("Tập Thạch", "Mưa đá giáng xuống\ntoàn bộ quân địch."),
    0x10: ("Xích Tâm", "Hồi một ít quân số\ncho 1 tướng ta."),
    0x11: ("Đồng Tiên", "Hồi lượng quân vừa\ncho 1 tướng ta."),
    0x12: ("Ngân Tiên", "Hồi nhiều quân số\ncho 1 tướng ta."),
    0x13: ("Hoàn Phục", "Hồi phục quân số\nlớn cho cả đội."),
    0x14: ("Kim Tiên", "Hồi đầy toàn bộ\nquân cho 1 tướng."),
    0x15: ("Tản Khai", "Trận hình cơ bản\ncân bằng chỉ số."),
    0x16: ("Hạc Dực", "Tăng Công nhưng\ngiảm Thủ hàng sau."),
    0x17: ("Bạch Mã", "Tăng Nhanh và tỉ\nlệ đánh 2 lần."),
    0x18: ("H.Phương", "Tăng Công cho giữa\nvà Thủ hàng đầu."),
    0x19: ("Ngư Lân", "Giảm sát thương kế\nsách từ quân địch."),
    0x1A: ("Phong Thỉ", "Mũi nhọn tăng Công\nđánh mạnh giữa."),
    0x1B: ("Đồng Tâm", "Cân bằng Công Thủ\ncho cả đội hình."),
    0x1C: ("Bối Thủy", "Tăng Công cực mạnh\nnhưng giảm Thủ."),
    0x1D: ("Vô Hình", "Giấu quân tránh né\nđòn đánh vật lý."),
    0x1E: ("Bát Quái", "Trận pháp tối cao\nphản và né mạnh."),
    0x1F: ("Sách Giảm", "Giảm nửa sát th.\nmưu kế toàn đội."),
    0x20: ("Chặn Đánh", "Cấm 1 địch đánh\nvật lý trong trận."),
    0x21: ("Kháng Kế", "Kháng mọi mưu kế\ncho 1 tướng ta."),
    0x22: ("Giải Sách", "Hóa giải hiệu ứng\nmưu kế lên đội ta."),
    0x23: ("Thích Sát", "Ám sát tiêu diệt\nngay 1 quân địch."),
    0x24: ("Nghi Tâm", "Làm 1 địch rối\nloạn mất lượt."),
    0x25: ("Ly Gián", "Khiến 1 địch tự\nđánh vào phe mình."),
    0x26: ("Ly Phản", "Lừa nhiều địch tự\nđánh lẫn nhau."),
    0x27: ("Phược Sát", "Trói chân 1 quân\nđịch bất động."),
    0x28: ("Bội Kích", "Nhân đôi sức đánh\ncho 1 tướng ta."),
    0x29: ("Trào Mạ", "Khiêu khích phá vỡ\nphòng ngự địch."),
    0x2A: ("Ngụy Thối", "Giả rút lui nhử\nđịch vào bẫy."),
    0x2B: ("Huyết Lộ", "Đảm bảo rút lui an\ntoàn khỏi trận."),
    0x2C: ("Tỉnh Loạn", "Giúp 1 tướng ta\nhết rối loạn."),
    0x2D: ("Xích Phúc", "Tăng khả năng hồi\nvà né cho đội ta."),
    0x2E: ("Sách Phản", "Phản lại mưu kế\ncủa địch tung ra."),
    0x2F: ("Hãm Tỉnh", "Đặt bẫy gây thương\ntích cho địch."),
    0x30: ("Giải Trận", "Phá giải trận hình\nđang bày của địch."),
    0x31: ("Sát Độc", "Ngoài map: bảo vệ\nđội khỏi đầm độc."),
    0x32: ("Yên Độn", "Ngoài map: tránh\ngặp địch tạm thời."),
    0x33: ("Súc Địa", "Ngoài map: bay về\nthành đã từng đến."),
    0x34: ("Chiêu Hồn", "Hồi sinh 1 tướng\nta bị hạ gục."),
    0x35: ("Quy Hoàn", "Rời khỏi trạng\nthái đấu hiện tại."),
    0x36: ("Quy Hoàn", "Rời khỏi trạng\nthái đấu hiện tại."),
}


def check_line(label: str, text: str):
    enc = font_vi.encode_2row(text)
    assert len(enc) <= 18, f"{label}: '{text}' is {len(enc)} tiles (> 18)"


def main():
    rom = ROM_PATH.read_bytes()[16:]
    tp_tbl = rom[0x7A000 + 0x1B66 : 0x7A000 + 0x1B66 + 55]

    items = json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8"))
    for idx, it in enumerate(items):
        if idx in ITEM_DESC_OVERRIDES:
            name_clean, tag, desc = ITEM_DESC_OVERRIDES[idx]
            pad = 18 - len(font_vi.encode_2row(name_clean)) - len(font_vi.encode_2row(tag))
            header = f"{name_clean}{' ' * max(1, pad)}{tag}"
            check_line(f"Item 0x{idx:02X} hdr", header)
            lines = desc.split("\n")
            assert 1 <= len(lines) <= 2
            for li, ln in enumerate(lines, 1):
                check_line(f"Item 0x{idx:02X} L{li}", ln)
            it["desc_header"] = header
            it["desc"] = desc
        else:
            it.pop("desc_header", None)
            it.pop("desc", None)

    tactics = json.loads((DATA_DIR / "tactics.json").read_text(encoding="utf-8"))
    for idx, t in enumerate(tactics):
        name_clean, desc = TACTIC_DESC[idx]
        tp = tp_tbl[idx]
        tag = f"Mưu:{tp}"
        pad = 18 - len(font_vi.encode_2row(name_clean)) - len(font_vi.encode_2row(tag))
        if pad < 1:
            tag = f"MP:{tp}"
            pad = 18 - len(font_vi.encode_2row(name_clean)) - len(font_vi.encode_2row(tag))
        header = f"{name_clean}{' ' * max(1, pad)}{tag}"
        check_line(f"Tactic 0x{idx:02X} hdr", header)
        lines = desc.split("\n")
        assert len(lines) == 2
        check_line(f"Tactic 0x{idx:02X} L1", lines[0])
        check_line(f"Tactic 0x{idx:02X} L2", lines[1])
        t["desc_header"] = header
        t["desc"] = desc

    (DATA_DIR / "items.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "tactics.json").write_text(json.dumps(tactics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Populated & validated {len(ITEM_DESC_OVERRIDES)} item descs and {len(TACTIC_DESC)} tactic descs (all <= 18 tiles/line)!")


if __name__ == "__main__":
    main()
