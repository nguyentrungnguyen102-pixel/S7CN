#!/usr/bin/env python3
"""Regenerate the M / PM / P / MG data blocks in stats.html from the Google
Sheets export (Log tuần = event log, Info = canonical roster).

Usage:
    python3 scripts/rebuild_data.py --xlsx <path> [--season 2026|2027] [--html ...] [--dry-run]
"""
import argparse
import json
import re
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import openpyxl

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent

# Mỗi mùa một trang riêng, một sheet riêng. `prev` = trang mùa trước, dùng cho
# khối so sánh hai mùa (None = khối so sánh trong trang là số tĩnh).
SEASONS = {
    2026: {"html": "stats.html", "prev": None},
    2027: {"html": "stats-2027.html", "prev": "stats.html"},
}
DEFAULT_SEASON = 2026


class SheetError(Exception):
    """Sheet sai tới mức không được phép dựng trang từ nó."""

# Sheet name -> "Dương Chí Hoàng" is displayed elsewhere as "D.Chí Hoàng".
# "Khanh" là lỗi gõ thiếu dấu của "Khánh" (bạn Duyên) ở Tuần 30 — cùng một
# người, gộp lại để không tách thành hai cầu thủ.
# "Bạn Hoàng" (T19) chính là "Hoạt" — Info đã đổi sang tên thật nhưng Log tuần cũ vẫn ghi tên cũ.
DISPLAY = {"Dương Chí Hoàng": "D.Chí Hoàng", "Khanh": "Khánh", "Bạn Hoàng": "Hoạt"}

# Số áo trong Info cần bỏ qua: hai dòng này từng là dòng rác còn sót Số áo
# (3 trùng Tài Ba, 20), anh điền tên sub mới vào nên số cũ bị kéo theo.
NO_OVERRIDE = {"Bạn Cảm": "", "Cháu a Hòa": ""}

RESULT_MAP = {"Thắng": "W", "Hòa": "D", "Thua": "L"}
GOAL_TYPE_MAP = {"thường": "normal", "pen (vào)": "pen", "sút phạt": "fk", "phản lưới": "og"}
HALF_MAP = {"H1": 1, "H2": 2, None: None}


def goal_type(loai_ban):
    """Tra loại bàn thắng, không phân biệt hoa/thường — sheet gõ lệch case
    (vd 'Sút Phạt' vs 'Sút phạt') vẫn khớp đúng thay vì rơi về 'normal'."""
    return GOAL_TYPE_MAP.get(str(loai_ban or "").strip().lower(), "normal")


def disp(name):
    """Apply the display-name override, pass through everything else."""
    if name is None:
        return name
    return DISPLAY.get(name, name)


def fmt_no(value):
    """Số áo -> string without the trailing '.0' ('' if blank)."""
    if value is None or value == "":
        return ""
    if isinstance(value, float):
        if value == int(value):
            return str(int(value))
        return str(value)
    return str(value)


def load_roster(wb):
    """Read the canonical roster from the `Info` sheet.

    Row 0 is the header. col0 TT / col1 Họ và tên / col2 Biệt danh /
    col3 Số áo / col4 Vị trí (all 0-based).

    The sheet has rows with a leftover Số áo value but no Họ và tên /
    Biệt danh, and occasional fully-blank stray rows (a one-off gap
    between real players, not the true end of the roster) - scan to
    ws.max_row and skip any row lacking a Biệt danh instead of stopping
    at the first blank row, or a stray gap silently drops every real
    player listed after it (happened to "Hoàng Đại" once already).
    """
    ws = wb["Info"]
    main, subs = [], []
    for r in range(2, ws.max_row + 1):
        tt = ws.cell(row=r, column=1).value
        biet = ws.cell(row=r, column=3).value
        no = ws.cell(row=r, column=4).value
        pos = ws.cell(row=r, column=5).value

        if biet is None:
            continue  # orphan or blank row, no join key, not a real player

        name = disp(biet)
        entry = {"n": name, "p": pos or "", "no": NO_OVERRIDE.get(name, fmt_no(no))}
        if isinstance(tt, (int, float)):
            entry["_tt"] = int(tt)
            entry["t"] = "main"
            main.append(entry)
        elif tt == "Sub":
            entry["t"] = "sub"
            subs.append(entry)
        # else: unrecognised TT value, skip

    main.sort(key=lambda e: e["_tt"])
    for e in main:
        del e["_tt"]
    return main + subs  # canonical roster order: main by TT asc, then subs


def load_weeks(wb):
    """Group `Log tuần` rows by week number. Row order in the sheet is NOT
    reliable (a week's rows can be split across the file), so we group
    strictly by the `Tuần N` value in col0, not by row position.
    """
    ws = wb["Log tuần"]
    weeks = defaultdict(list)
    for r in range(2, ws.max_row + 1):
        wk = ws.cell(row=r, column=1).value
        if wk is None:
            continue
        row = [ws.cell(row=r, column=c).value for c in range(1, 15)]
        weeks[wk].append(row)
    return weeks


def wk_num(wk_label):
    return int(wk_label.split()[1])


def load_live_links(wb):
    """Đọc link xem lại trận từ cột O sheet 'Thống kê match'.

    Trả về {wk_num: url}. Chỉ nhận hàng có kết quả Thắng/Hòa/Thua — cột O
    từng có link nằm nhầm ở hàng tuần Nghỉ (Tuần 5), tuần đó không có trận
    nên không thể gắn link vào đâu.
    """
    if "Thống kê match" not in wb.sheetnames:
        return {}
    ws = wb["Thống kê match"]
    links = {}
    for r in range(1, ws.max_row + 1):
        wk_cell = ws.cell(row=r, column=1).value
        if not wk_cell or not str(wk_cell).strip().startswith("Tuần"):
            continue
        result = ws.cell(row=r, column=10).value  # J = Kết quả
        url = ws.cell(row=r, column=15).value     # O = link xem lại
        if not url or str(result).strip() not in RESULT_MAP:
            continue
        url = str(url).strip()
        if not url:
            continue
        if not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
        try:
            links[wk_num(str(wk_cell))] = url
        except Exception:
            continue
    return links


def check_year(weeks, season):
    """Chốt chặn: sheet mùa mới được clone từ mùa cũ, quên khởi tạo là số liệu
    năm cũ tràn vào trang năm mới. Có dòng nào sai năm thì dừng."""
    bad = defaultdict(set)
    for wk_label, rows in weeks.items():
        for r in rows:
            if getattr(r[1], "year", None) != season:
                bad[wk_label].add(getattr(r[1], "year", r[1]))
    if bad:
        eg = ", ".join(f"{w}: {sorted(map(str, y))}" for w, y in list(bad.items())[:5])
        raise SheetError(
            f"{len(bad)} tuần trong 'Log tuần' không có ngày thuộc năm {season} ({eg}). "
            f"Nhầm sheet, hoặc chưa bấm 'Khởi tạo mùa {season}'."
        )


def has_score(rows):
    """Tuần mới điểm danh, chưa có tỉ số thì chưa phải một trận."""
    return all(rows[0][i] not in (None, "") for i in (6, 7, 8))


def build(xlsx_path, season=DEFAULT_SEASON):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # harmless pivotCache UserWarning
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)

    roster = load_roster(wb)
    weeks = load_weeks(wb)
    live_links = load_live_links(wb)
    check_year(weeks, season)

    played = []  # (wk_num, rows) for weeks that were actually played
    skipped_other_court = []  # (wk_num, court) for weeks excluded — not Sân 11
    for wk_label, rows in weeks.items():
        if all(r[9] == "Nghỉ" for r in rows):
            continue  # week off, skip entirely
        if not has_score(rows):
            print(f"{wk_label}: đã điểm danh, CHƯA có tỉ số — chưa đưa lên trang")
            continue
        court = rows[0][5]
        if court != "Sân 11":
            skipped_other_court.append((wk_num(wk_label), court))
            continue  # trận sân khác (vd Sân 7) — chỉ tham khảo, không tính vào số liệu Sân 11
        played.append((wk_num(wk_label), rows))
    played.sort(key=lambda t: t[0])
    skipped_other_court.sort(key=lambda t: t[0])

    # ---- M7 : trận sân khác, chỉ để hiển thị tham khảo, KHÔNG vào M/PM/MG ----
    M7 = []
    for wn, _court in skipped_other_court:
        rows = weeks[f"Tuần {wn}"]
        head = rows[0]
        names = set()
        for r in rows:
            if r[9] == "Điểm danh" and r[10]:
                names.add(disp(r[10]))
            elif r[9] == "Bàn thắng":
                names.update(disp(x) for x in (r[10], r[11]) if x)
            elif r[9] in ("Bàn thua", "Cản Pen", "Thủ môn") and r[11]:
                names.add(disp(r[11]))
        dt_val = head[1]
        M7.append({
            "wk": wn, "dt": f"{dt_val.day:02d}/{dt_val.month:02d}", "vs": head[3],
            "gf": int(head[6]), "ga": int(head[7]), "r": RESULT_MAP[head[8]],
            "v": head[4], "san": head[5], "att": len(names),
        })

    # ---- M ----
    M = []
    for wn, rows in played:
        head = rows[0]
        dt_val = head[1]
        dt = f"{dt_val.day:02d}/{dt_val.month:02d}"
        entry = {
            "wk": wn,
            "dt": dt,
            "vs": head[3],
            "gf": int(head[6]),
            "ga": int(head[7]),
            "r": RESULT_MAP[head[8]],
            "v": head[4],
        }
        if wn in live_links:
            entry["lv"] = live_links[wn]
        M.append(entry)
    week_order = [m["wk"] for m in M]

    # ---- attendance + goals-per-player-per-week (for PM) + MG ----
    # "Implied attendance": the sheet has weeks where a player has a
    # Bàn thắng / assist / Bàn thua(gk) record but NO Điểm danh row. You
    # cannot score, assist or keep goal without playing, so such a
    # player is treated as present that week even without an explicit
    # attendance row (e.g. T20 "Lâm" scored with no Điểm danh row; T19
    # "Thủ môn mới" conceded 3 as GK with no Điểm danh row).
    attendance = defaultdict(set)  # wk -> set(player names)
    implied_attendance = defaultdict(list)  # wk -> [(name, role)] implied-only cases
    goals_by_player = defaultdict(lambda: defaultdict(int))  # wk -> name -> count
    MG = {}
    for wn, rows in played:
        s_list, c_list, ps_list, ms_list, keeper = [], [], [], [], None
        for row in rows:
            kind = row[9]
            if kind == "Điểm danh":
                attendance[wn].add(disp(row[10]))
            elif kind == "Bàn thắng":
                name = disp(row[10])
                goals_by_player[wn][name] += 1
                entry = {"sc": name}
                if row[11]:
                    entry["as"] = disp(row[11])
                entry["t"] = goal_type(row[13])
                entry["h"] = HALF_MAP.get(row[12], None)
                s_list.append(entry)
            elif kind == "Bàn thua":
                entry = {"gk": disp(row[11]), "h": HALF_MAP.get(row[12], None)}
                if str(row[13] or "").strip().lower() in ("pen", "pen (vào)"):
                    entry["pen"] = True
                c_list.append(entry)
            elif kind == "Cản Pen":
                ps_list.append({"n": disp(row[11]), "h": HALF_MAP.get(row[12], None)})
            elif kind == "Thủ môn" and row[11]:  # người bắt chính trận sạch lưới (từ 2027)
                keeper = disp(row[11])
            elif kind == "Pen hỏng":
                ms_list.append({"sc": disp(row[10]), "h": HALF_MAP.get(row[12], None)})
        MG[wn] = {"s": s_list, "c": c_list, "ps": ps_list}
        if ms_list:
            MG[wn]["ms"] = ms_list
        if keeper:
            MG[wn]["k"] = keeper

    # Apply the implied-attendance union: scorer / assist / conceding GK
    # each imply presence, even without a Điểm danh row. Track which ones
    # were NOT already covered by an explicit attendance row, for the
    # warning report in check_stats.py.
    for wn, mg in MG.items():
        for g in mg["s"]:
            for role, key in (("ghi bàn", "sc"), ("kiến tạo", "as")):
                name = g.get(key)
                if not name:
                    continue
                if name not in attendance[wn]:
                    implied_attendance[wn].append((name, role))
                attendance[wn].add(name)
        for c in mg["c"]:
            name = c["gk"]
            if name not in attendance[wn]:
                implied_attendance[wn].append((name, "thủ môn"))
            attendance[wn].add(name)
        for ev in mg["ps"]:
            name = ev["n"]
            if name not in attendance[wn]:
                implied_attendance[wn].append((name, "cản pen"))
            attendance[wn].add(name)
        if mg.get("k") and mg["k"] not in attendance[wn]:
            implied_attendance[wn].append((mg["k"], "thủ môn"))
            attendance[wn].add(mg["k"])
        for ev in mg.get("ms", []):
            name = ev["sc"]
            if name not in attendance[wn]:
                implied_attendance[wn].append((name, "sút hỏng pen"))
            attendance[wn].add(name)

    # ---- P : roster players with >=1 match, in canonical roster order ----
    P = []
    for entry in roster:
        name = entry["n"]
        if any(name in attendance[wn] for wn in week_order):
            P.append({"n": name, "p": entry["p"], "no": entry["no"], "t": entry["t"]})

    # Khách chỉ có trong 'Log tuần' mà chưa có dòng nào trong 'Info' (ví dụ
    # 'Bạn mới' ghi bàn ở T14). Bỏ họ đi thì bàn thắng nằm trong MG nhưng
    # không quy được cho ai trong P/PM -> lệch tổng bàn. Đưa vào cuối roster
    # dạng sub, không số áo / không vị trí, và báo ra để anh bổ sung vào Info.
    known = {p["n"] for p in P} | {e["n"] for e in roster}
    log_only = []
    for wn in week_order:
        for name in sorted(attendance[wn]):
            if name not in known:
                known.add(name)
                log_only.append(name)
                P.append({"n": name, "p": "", "no": "", "t": "sub"})

    # ---- PM ----
    PM = {}
    for p in P:
        name = p["n"]
        arr = []
        for wn in week_order:
            if name not in attendance[wn]:
                arr.append(None)
            else:
                arr.append(goals_by_player[wn].get(name, 0))
        PM[name] = arr

    return M, PM, P, MG, implied_attendance, log_only, skipped_other_court, M7


# ---------------------------------------------------------------------------
# JS rendering
# ---------------------------------------------------------------------------

def js_str(s):
    return json.dumps(s, ensure_ascii=False)


def render_M(M):
    lines = ["const M=["]
    for m in M:
        lv = ",lv:" + js_str(m["lv"]) if m.get("lv") else ""
        lines.append(
            "  {{wk:{wk},dt:{dt},vs:{vs},gf:{gf},ga:{ga},r:{r},v:{v}{lv}}},".format(
                wk=m["wk"],
                dt=js_str(m["dt"]),
                vs=js_str(m["vs"]),
                gf=m["gf"],
                ga=m["ga"],
                r=js_str(m["r"]),
                v=js_str(m["v"]),
                lv=lv,
            )
        )
    lines.append("];")
    return "\n".join(lines)


def render_M7(M7):
    lines = ["const M7=["]
    for m in M7:
        lines.append(
            "  {{wk:{wk},dt:{dt},vs:{vs},gf:{gf},ga:{ga},r:{r},v:{v},san:{san},att:{att}}},".format(
                wk=m["wk"], dt=js_str(m["dt"]), vs=js_str(m["vs"]), gf=m["gf"], ga=m["ga"],
                r=js_str(m["r"]), v=js_str(m["v"]), san=js_str(m["san"]), att=m["att"],
            )
        )
    lines.append("];")
    return "\n".join(lines)


def render_MG(MG):
    lines = ["const MG={"]
    for wn in sorted(MG.keys()):
        mg = MG[wn]
        s_parts = []
        for g in mg["s"]:
            fields = [f"sc:{js_str(g['sc'])}"]
            if "as" in g:
                fields.append(f"as:{js_str(g['as'])}")
            fields.append(f"t:{js_str(g['t'])}")
            fields.append(f"h:{'null' if g['h'] is None else g['h']}")
            s_parts.append("{" + ",".join(fields) + "}")
        c_parts = []
        for c in mg["c"]:
            h = "null" if c["h"] is None else c["h"]
            pen = ",pen:true" if c.get("pen") else ""
            c_parts.append(f"{{gk:{js_str(c['gk'])},h:{h}{pen}}}")
        ps_parts = []
        for ev in mg["ps"]:
            h = "null" if ev["h"] is None else ev["h"]
            ps_parts.append(f"{{n:{js_str(ev['n'])},h:{h}}}")
        ms_parts = []
        for ev in mg.get("ms", []):
            h = "null" if ev["h"] is None else ev["h"]
            ms_parts.append(f"{{sc:{js_str(ev['sc'])},h:{h}}}")
        ms = f",ms:[{','.join(ms_parts)}]" if ms_parts else ""
        k = f",k:{js_str(mg['k'])}" if mg.get("k") else ""
        lines.append(
            "  {wn}:{{s:[{s}],c:[{c}],ps:[{ps}]{ms}{k}}},".format(
                wn=wn, s=",".join(s_parts), c=",".join(c_parts), ps=",".join(ps_parts), ms=ms, k=k
            )
        )
    lines.append("};")
    return "\n".join(lines)


def render_P(P):
    lines = ["const P=["]
    for p in P:
        lines.append(
            "  {{n:{n},p:{p},no:{no},t:{t}}},".format(
                n=js_str(p["n"]), p=js_str(p["p"]), no=js_str(p["no"]), t=js_str(p["t"])
            )
        )
    lines.append("];")
    return "\n".join(lines)


def render_PM(PM):
    lines = ["const PM={"]
    items = list(PM.items())
    for i, (name, arr) in enumerate(items):
        arr_str = ",".join("null" if v is None else str(v) for v in arr)
        comma = "," if i < len(items) - 1 else ""
        lines.append(f"  {js_str(name)}:[{arr_str}]{comma}")
    lines.append("};")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# stats.html rewriting
# ---------------------------------------------------------------------------

def find_block(text, const_name):
    """Find `const <name>=...;` where the value is a [...] or {...} literal,
    scanning by bracket/brace depth from the opening char. Returns
    (start_index, end_index_exclusive) spanning the whole statement
    including the trailing ';'.
    """
    pattern = re.compile(r"^const " + re.escape(const_name) + r"=", re.MULTILINE)
    m = pattern.search(text)
    if not m:
        raise ValueError(f"const {const_name}= not found in html")
    start = m.start()
    open_pos = m.end()
    open_ch = text[open_pos]
    if open_ch == "[":
        close_ch = "]"
    elif open_ch == "{":
        close_ch = "}"
    else:
        raise ValueError(f"Unexpected literal opening for {const_name}: {open_ch!r}")

    depth = 0
    i = open_pos
    in_str = None
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_str = ch
            i += 1
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                # expect a ';' right after
                j = i + 1
                if j < len(text) and text[j] == ";":
                    return start, j + 1
                return start, j
        i += 1
    raise ValueError(f"Unterminated literal for {const_name}")


def replace_block(text, const_name, new_block):
    start, end = find_block(text, const_name)
    return text[:start] + new_block + text[end:]


def prev_block(season):
    """Danh sách trận mùa trước, lấy thẳng từ trang mùa trước nên không bao giờ lệch."""
    prev = SEASONS[season]["prev"]
    if not prev:
        return None
    text = (REPO_ROOT / prev).read_text(encoding="utf-8")
    start, end = find_block(text, "M")
    return text[start:end].replace("const M=", "const MPREV=", 1)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--season", type=int, choices=sorted(SEASONS), default=DEFAULT_SEASON)
    ap.add_argument("--html", default=None, help="mặc định: trang của mùa đã chọn")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="ghi đè kể cả khi phát hiện link xem lại / trận sẽ bị mất")
    args = ap.parse_args()
    if args.html is None:
        args.html = str(REPO_ROOT / SEASONS[args.season]["html"])

    try:
        M, PM, P, MG, implied_attendance, log_only, skipped_other_court, M7 = build(args.xlsx, args.season)
    except SheetError as e:
        sys.exit(f"[DỪNG] {e}")

    block_M = render_M(M)
    block_M7 = render_M7(M7)
    block_MG = render_MG(MG)
    block_P = render_P(P)
    block_PM = render_PM(PM)

    # ---- summary ----
    n_main = sum(1 for p in P if p["t"] == "main")
    n_sub = sum(1 for p in P if p["t"] == "sub")
    total_pm_goals = sum(v for arr in PM.values() for v in arr if v)
    total_mg_goals = sum(len(mg["s"]) for mg in MG.values())

    mismatches = []
    m_by_wk = {m["wk"]: m for m in M}
    for wn, mg in MG.items():
        m = m_by_wk.get(wn)
        if m is None:
            continue
        if len(mg["s"]) != m["gf"]:
            mismatches.append(f"  wk{wn}: len(MG.s)={len(mg['s'])} != M.gf={m['gf']}")
        if len(mg["c"]) != m["ga"]:
            mismatches.append(f"  wk{wn}: len(MG.c)={len(mg['c'])} != M.ga={m['ga']}")

    print(f"Matches: {len(M)}")
    if skipped_other_court:
        print("Trận KHÔNG tính vào số liệu (không phải Sân 11 — chỉ tham khảo):")
        for wn, court in skipped_other_court:
            print(f"  T{wn}: {court!r}")
    print(f"Players: {len(P)} (main={n_main}, sub={n_sub})")
    print(f"Total goals in PM: {total_pm_goals}")
    print(f"Total goals in MG: {total_mg_goals}")
    total_gf = sum(m["gf"] for m in M)
    total_ga = sum(m["ga"] for m in M)
    print(f"Total M.gf: {total_gf}  Total M.ga: {total_ga}")
    if mismatches:
        print("Per-week len(MG.s)/len(MG.c) vs M.gf/M.ga mismatches:")
        print("\n".join(mismatches))
    else:
        print("No per-week MG/M count mismatches.")

    if log_only:
        print("Cầu thủ chỉ có trong 'Log tuần', CHƯA có dòng trong sheet 'Info'"
              " (đã tự thêm vào cuối roster dạng sub, nên bổ sung vào Info):")
        for name in log_only:
            print(f"  {name}")

    if implied_attendance:
        print("Implied-attendance warnings (no Điểm danh row, inferred from goal/assist/GK record):")
        for wn in sorted(implied_attendance):
            for name, role in implied_attendance[wn]:
                print(f"  T{wn} {name} ({role}) thiếu dòng điểm danh")

    if args.dry_run:
        print("\n--- const M ---")
        print(block_M)
        print("\n--- const MG ---")
        print(block_MG)
        print("\n--- const P ---")
        print(block_P)
        print("\n--- const PM ---")
        print(block_PM)
        return

    html_path = Path(args.html)
    text = html_path.read_text(encoding="utf-8")
    # Chốt chặn: không được âm thầm làm mất link xem lại đang có trong html.
    # Xảy ra khi file xlsx cũ hơn sheet thật (link đã được dời sang tuần khác).
    old_links = dict(re.findall(r'\{wk:(\d+),[^}]*lv:"([^"]+)"', text[slice(*find_block(text, "M"))]))
    new_links = {str(m["wk"]): m["lv"] for m in M if m.get("lv")}
    lost = {w: u for w, u in old_links.items() if new_links.get(w) != u}
    if lost:
        print("\n[CẢNH BÁO] link xem lại trong stats.html sẽ bị thay đổi/mất:")
        for w, u in sorted(lost.items(), key=lambda x: int(x[0])):
            print(f"  T{w}: {u}  ->  {new_links.get(w, 'KHÔNG CÒN')}")
        print(f"  html đang có {len(old_links)} link, sheet cho ra {len(new_links)} link.")
        print("  Nếu không cố ý: file xlsx có thể cũ hơn sheet thật. Tải lại sheet rồi chạy lại.")
        if not args.force:
            sys.exit("  Đã DỪNG, chưa ghi gì. Thêm --force nếu chắc chắn muốn ghi đè.")

    # Chốt chặn thứ hai: trận đang có trên trang mà sheet không cho ra. Gặp khi
    # sheet chưa kịp nhận file từ Hộp nhận, hoặc ai đó lỡ xoá dòng trong Log tuần.
    old_wks = {int(w) for name in ("M", "M7")
               for w in re.findall(r"\{wk:(\d+),", text[slice(*find_block(text, name))])}
    lost_wks = sorted(old_wks - {m["wk"] for m in M} - {m["wk"] for m in M7})
    if lost_wks and not args.force:
        sys.exit("\n[DỪNG] trang đang có trận mà sheet KHÔNG có: "
                 + ", ".join(f"T{w}" for w in lost_wks)
                 + ". Chưa ghi gì. Kiểm tra Log tuần / Hộp nhận; --force nếu cố ý xoá.")

    text = replace_block(text, "M", block_M)
    text = replace_block(text, "M7", block_M7)
    text = replace_block(text, "MG", block_MG)
    text = replace_block(text, "P", block_P)
    text = replace_block(text, "PM", block_PM)
    block_prev = prev_block(args.season)
    if block_prev:
        text = replace_block(text, "MPREV", block_prev)
    html_path.write_text(text, encoding="utf-8")
    print(f"\nWrote updated blocks to {html_path}")


if __name__ == "__main__":
    main()
