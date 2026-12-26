#!/usr/bin/env python3
"""Giả lập mùa 2027 để thử toàn bộ quy trình mà không đụng sheet hay trang thật.

    python3 scripts/gia_lap.py --xlsx <bản tải của sheet 2026 hoặc 2027> --outdir <thư mục> [--tran 30]

Lấy danh sách đội từ sheet Info, bốc tỉ số ngẫu nhiên (seed cố định), đưa từng
tuần qua đúng nhap_tuan.py như ảnh thật, rồi dựng <outdir>/demo-2027.html.
"""
import argparse
import datetime as dt
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import nhap_tuan as nt

HERE = Path(__file__).resolve().parent
VENUES = ["Giga Arena"] * 4 + ["ĐH TDTT"] * 3 + ["Hồng Hà"] * 2 + ["Etihad Quận 12"]
TEAMS = ["Huda FC", "ĐH TDTT", "Thiện Hùng FC", "Samba FC", "DHL FC", "Hải Quan FC", "BK 98", "Skynet"]
HEAVY = {"ST": 6, "LW": 5, "RW": 5, "AM": 3, "CM": 2, "LM": 2, "RM": 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--tran", type=int, default=30)
    a = ap.parse_args()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(2027)

    wb = nt.load(a.xlsx)
    nt.write_log(wb["Log tuần"], [])
    for r in range(3, wb["Thống kê match"].max_row + 1):
        c = wb["Thống kê match"].cell(row=r, column=15)
        c.value = c.hyperlink = None  # còn hyperlink thì openpyxl tự dựng lại link 2026
    info = [r for r in wb["Info"].iter_rows(min_row=2, max_col=5, values_only=True) if r[2]]
    pos = {r[2]: r[4] or "" for r in info}
    main_ = [r[2] for r in info if r[0] != "Sub"]
    subs = [r[2] for r in info if r[0] == "Sub"]
    rate = {n: rnd.uniform(.5, .95) for n in main_}

    played = wk = 0
    while played < a.tran and wk < 52:
        wk += 1
        day = (dt.date(2027, 1, 3) + dt.timedelta(weeks=wk - 1)).isoformat()
        if wk in (5, 6, 7) or rnd.random() < .15:  # Tết và các tuần nghỉ lẻ
            _, err = nt.apply_week(wb, {"tuan": wk, "ngay": day, "nghi": True})
            assert not err, err
            continue
        dd = [n for n in main_ if rnd.random() < rate[n]] + rnd.sample(subs, rnd.randint(0, 3))
        dd += [n for n in main_ if n not in dd][: max(0, 11 - len(dd))]
        gk = next((n for n in dd if pos[n] == "GK"), rnd.choice(dd))
        field = [n for n in dd if n != gk]
        gf, ga = (min(8, int(rnd.expovariate(1 / m) + .6)) for m in (3.2, 1.9))
        goals = []
        for _ in range(gf):
            s = rnd.choices(field, [HEAVY.get(pos[n], 1) for n in field])[0]
            loai = rnd.choices(["Thường", "Pen (Vào)", "Sút Phạt"], [88, 7, 5])[0]
            ast = rnd.choice([n for n in field if n != s]) if loai == "Thường" and rnd.random() < .75 else None
            goals.append({"ghi": s, "kien_tao": ast, "hiep": rnd.choice(["H1", "H2"]), "loai": loai})
        # Bước 1: ảnh điểm danh. Bước 2: ảnh tỉ số, không lặp lại điểm danh.
        poll = {"tuan": wk, "ngay": day, "diem_danh": dd}
        game = {
            "tuan": wk, "ngay": day, "gio": "7h30", "doi_thu": rnd.choice(TEAMS), "svd": rnd.choice(VENUES),
            "loai_san": "Sân 7" if wk == 12 else "Sân 11", "gf": gf, "ga": ga,
            "ban_thang": sorted(goals, key=lambda g: g["hiep"]),
            "ban_thua": [{"hiep": rnd.choice(["H1", "H2"]),
                          "loai": "Pen" if rnd.random() < .1 else "Thường"} for _ in range(ga)],
            "pen_hong": [{"sut": rnd.choice(field), "hiep": "H2"}] if rnd.random() < .08 else [],
            "can_pen": [{"hiep": "H1"}] if rnd.random() < .1 else [],
        }
        if gk != nt.THU_MON:
            game["thu_mon"] = gk
        for step in (poll, game):
            _, err = nt.apply_week(wb, step)
            assert not err, (wk, err)
            (out / f"T{wk:02d}{'_diem_danh' if step is poll else ''}.json").write_text(
                json.dumps(step, ensure_ascii=False, indent=1), encoding="utf-8")
        if game["loai_san"] == "Sân 11":
            played += 1

    xlsx, html = out / "demo-2027.xlsx", out / "demo-2027.html"
    wb.save(xlsx)
    # dữ liệu đối chiếu cho tests/apps_script.test.js
    rows = [[v.strftime("%Y-%m-%d") if isinstance(v, dt.datetime) else v for v in r]
            for r in nt.read_log(wb["Log tuần"])]
    (out / "names.json").write_text(json.dumps(nt.roster_names(wb), ensure_ascii=False), encoding="utf-8")
    (out / "rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    shutil.copy(HERE.parent / "stats-2027.html", html)
    t = html.read_text(encoding="utf-8")
    assert "const DEMO=false;" in t
    html.write_text(t.replace("const DEMO=false;", "const DEMO=true;"), encoding="utf-8")
    for script in ("rebuild_data.py", "check_stats.py"):
        r = subprocess.run([sys.executable, str(HERE / script), "--season", "2027", "--xlsx", str(xlsx),
                            "--html", str(html)], capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stdout + r.stderr)
    print(f"{played} trận Sân 11, đến tuần {wk} -> {html}")


if __name__ == "__main__":
    main()
