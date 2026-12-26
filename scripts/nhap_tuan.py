#!/usr/bin/env python3
"""Kiểm tra file JSON một tuần (Claude đọc từ ảnh Zalo) và ghi vào bản xlsx cục bộ.

Cùng một file JSON này được thả vào thư mục Drive "S7CN 2027 - Hộp nhận" để
Apps Script ghi vào Google Sheet thật; luật ở đây phải khớp apps_script/S7CN_2027.gs.

    python3 scripts/nhap_tuan.py --json T01.json --xlsx sheet.xlsx --out nhap.xlsx

File JSON (khoá nào không có thì bỏ):
  {"tuan":1, "ngay":"2027-01-03", "gio":"7h30", "doi_thu":"...", "svd":"...",
   "loai_san":"Sân 11", "gf":3, "ga":1,
   "diem_danh":["Cảm", ...],
   "ban_thang":[{"ghi":"Khâm","kien_tao":"Cảm","hiep":"H1","loai":"Thường"}],
   "ban_thua":[{"thu_mon":"Đức Khoa","hiep":"H2","loai":"Thường"}],
   "pen_hong":[{"sut":"Cảm","hiep":"H1"}], "can_pen":[{"thu_mon":"Đức Khoa","hiep":"H2"}],
   "thu_mon":"Thủ môn mới",
   "ghi_de":false}
  Thủ môn: Đức Khoa có điểm danh thì mặc định Khoa bắt, bỏ được "thu_mon".
  Khoa vắng thì phải có "thu_mon" (cả trận) hoặc ghi riêng từng bàn thua.
  Tuần nghỉ:              {"tuan":5, "ngay":"...", "nghi":true}
  Mới có ảnh điểm danh:   {"tuan":1, "ngay":"...", "diem_danh":[...]}   (không gf/ga)
  Gửi tỉ số sau:          không cần lặp lại "diem_danh", lấy từ lần điểm danh trước.
"""
import argparse
import datetime as dt
import json
import sys
import warnings

import openpyxl

COLS = 14
LOAI_THANG = ["Thường", "Pen (Vào)", "Sút Phạt", "Phản lưới"]
LOAI_THUA = ["Thường", "Pen"]
SAN = ["Sân 11", "Sân 7"]
THU_MON = "Đức Khoa"  # có điểm danh thì mặc định bắt chính


def read_log(ws):
    rows = []
    for r in ws.iter_rows(min_row=2, max_col=COLS, values_only=True):
        if r[0]:
            rows.append(list(r))
    return rows


def roster_names(wb):
    return [str(r[2]).strip() for r in wb["Info"].iter_rows(min_row=2, max_col=5, values_only=True) if r[2]]


def week_rows(d, names, old):
    """Trả về (rows, errors). old = các dòng đang có của tuần này trong Log tuần."""
    err = []
    known = set(names)

    def ten(v, where, required=True):
        v = (v or "").strip()
        if not v:
            if required:
                err.append(f"{where}: thiếu tên")
        elif v not in known:
            err.append(f"{where}: '{v}' không có trong cột Biệt danh của sheet Info")
        return v or None

    def hiep(e, where):
        if e.get("hiep") not in ("H1", "H2"):
            err.append(f"{where}: hiệp phải là H1 hoặc H2")
        return e.get("hiep")

    def loai(e, ok, where):
        v = e.get("loai") or "Thường"
        if v not in ok:
            err.append(f"{where}: loại '{v}' không hợp lệ, chỉ nhận {ok}")
        return v

    wk = d.get("tuan")
    if not isinstance(wk, int) or not 1 <= wk <= 53:
        return [], ["'tuan' phải là số 1-53"]
    try:
        ngay = dt.datetime.strptime(d.get("ngay") or "", "%Y-%m-%d")
    except ValueError:
        return [], ["'ngay' phải dạng YYYY-MM-DD"]
    if ngay.year != 2027:
        err.append(f"ngày {d['ngay']} không thuộc năm 2027")
    label = f"Tuần {wk}"

    old_done = any(r[8] not in (None, "") for r in old)
    if old_done and not d.get("ghi_de"):
        err.append(f"{label} đã có kết quả trong sheet; muốn thay thì thêm \"ghi_de\": true")

    if d.get("nghi"):
        return [[label, ngay] + [None] * 6 + ["Nghỉ", "Nghỉ"] + [None] * 4], err

    dd = d.get("diem_danh")
    if dd is None:
        dd = [r[10] for r in old if r[9] == "Điểm danh"]
    if not dd:
        err.append("chưa có điểm danh")
    if len(set(dd)) != len(dd):
        err.append("điểm danh bị trùng tên")
    dd = [ten(n, "điểm danh") for n in dd]

    gf, ga = d.get("gf"), d.get("ga")
    if gf is None and ga is None:
        if any(d.get(k) for k in ("ban_thang", "ban_thua", "pen_hong", "can_pen")):
            err.append("có bàn thắng/bàn thua mà thiếu tỉ số gf/ga")
        base = [label, ngay, d.get("gio"), d.get("doi_thu"), d.get("svd"), d.get("loai_san"), None, None, None]
        return [base + ["Điểm danh", n, None, None, None] for n in dd], err

    if not (isinstance(gf, int) and isinstance(ga, int) and gf >= 0 and ga >= 0):
        return [], err + ["gf và ga phải là số nguyên, đủ cả hai"]
    for k, vn in (("doi_thu", "đối thủ"), ("svd", "sân")):
        if not d.get(k):
            err.append(f"thiếu {vn} ('{k}')")
    if d.get("loai_san") not in SAN:
        err.append(f"'loai_san' phải là một trong {SAN}")
    bt, bth = d.get("ban_thang") or [], d.get("ban_thua") or []
    pens = d.get("can_pen") or []
    tm = d.get("thu_mon") or (THU_MON if THU_MON in dd else None)
    if not tm and (ga == 0 or any(not e.get("thu_mon") for e in bth + pens)):
        err.append(f"{THU_MON} không điểm danh, cần cho biết ai bắt chính")
    if len(bt) != gf:
        err.append(f"tỉ số ghi {gf} bàn thắng nhưng liệt kê {len(bt)}")
    if len(bth) != ga:
        err.append(f"tỉ số ghi {ga} bàn thua nhưng liệt kê {len(bth)}")

    kq = "Thắng" if gf > ga else "Thua" if gf < ga else "Hòa"
    base = [label, ngay, d.get("gio"), d.get("doi_thu"), d.get("svd"), d.get("loai_san"), gf, ga, kq]
    rows = [base + ["Điểm danh", n, None, None, None] for n in dd]
    for i, e in enumerate(bt, 1):
        w = f"bàn thắng {i}"
        ghi, kt = ten(e.get("ghi"), w), ten(e.get("kien_tao"), w + " (kiến tạo)", False)
        if ghi and ghi == kt:
            err.append(f"{w}: người ghi và kiến tạo là một")
        rows.append(base + ["Bàn thắng", ghi, kt, hiep(e, w), loai(e, LOAI_THANG, w)])
    for i, e in enumerate(bth, 1):
        w = f"bàn thua {i}"
        rows.append(base + ["Bàn thua", None, ten(e.get("thu_mon") or tm, w, False), hiep(e, w), loai(e, LOAI_THUA, w)])
    if ga == 0:  # sạch lưới: không có dòng bàn thua nào mang tên thủ môn
        rows.append(base + ["Thủ môn", None, ten(tm, "thủ môn", False), None, None])
    for i, e in enumerate(d.get("pen_hong") or [], 1):
        w = f"pen hỏng {i}"
        rows.append(base + ["Pen hỏng", ten(e.get("sut"), w), None, hiep(e, w), "Pen (Hỏng)"])
    for i, e in enumerate(pens, 1):
        w = f"cản pen {i}"
        rows.append(base + ["Cản Pen", None, ten(e.get("thu_mon") or tm, w, False), hiep(e, w), "Pen (Cản)"])
    return rows, err


def write_log(ws, rows):
    for r in ws.iter_rows(min_row=2, max_col=COLS):
        for c in r:
            c.value = None
    for i, row in enumerate(rows, 2):
        for j, v in enumerate(row, 1):
            ws.cell(row=i, column=j, value=v)


def apply_week(wb, d):
    ws = wb["Log tuần"]
    log = read_log(ws)
    label = f"Tuần {d.get('tuan')}"
    old = [r for r in log if r[0] == label]
    rows, err = week_rows(d, roster_names(wb), old)
    if not err:
        write_log(ws, [r for r in log if r[0] != label] + rows)
    return rows, err


def load(path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # data_only: giữ giá trị đã tính của 'Thống kê match' (link xem lại).
        # Bản lưu ra chỉ để dựng trang, KHÔNG tải ngược lên Drive.
        return openpyxl.load_workbook(path, data_only=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.json, encoding="utf-8") as f:
        d = json.load(f)
    wb = load(a.xlsx)
    rows, err = apply_week(wb, d)
    if err:
        print("[DỪNG] chưa ghi gì:")
        for e in err:
            print("  -", e)
        sys.exit(1)
    wb.save(a.out)
    print(f"Tuần {d['tuan']}: {len(rows)} dòng -> {a.out}")


if __name__ == "__main__":
    main()
