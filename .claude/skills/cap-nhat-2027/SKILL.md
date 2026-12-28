---
name: cap-nhat-2027
description: Cập nhật mùa 2027 của LAIRAI FC lên stats-2027.html. Dùng khi anh Nguyên gửi ảnh điểm danh (bình chọn Zalo) hoặc ảnh/tin nhắn tỉ số, bàn thắng, kiến tạo; khi anh nói "check số liệu", "cập nhật tuần X" cho trận từ 01/2027; hoặc khi chạy theo lịch hằng tuần. Trận năm 2026 thì dùng cap-nhat-so-lieu.
---

# Cập nhật mùa 2027

Mùa 2027 tách hẳn 2026: sheet riêng, trang riêng. **Không đụng `stats.html` và sheet 2026 khi cập nhật 2027.**

| | |
|---|---|
| Trang | `stats-2027.html` → https://s7cn.vercel.app/stats-2027.html |
| Sheet | tìm trên Drive: `title = 'Thông tin S7CN 2027'` và `owner = 'me'`. Không ghi ID vào repo (repo public) |
| Hộp nhận | thư mục Drive `S7CN 2027 - Hộp nhận` (`owner = 'me'`), Apps Script quét mỗi 5 phút |
| Bí danh Zalo | file `bi_danh_zalo.json` trong Hộp nhận (lấy bản mới nhất). Không chép vào repo |
| Lịch | Tuần 1 = CN 03/01/2027, tuần N = 03/01/2027 + 7×(N−1) ngày |

Có hai đường vào, đều đi tới cùng một chỗ là `Log tuần`:

- **Anh gửi ảnh** → làm A rồi B.
- **Anh tự nhập sheet** (menu ⚽ S7CN 2027 > Ghi vào Log tuần), hoặc chạy theo lịch → làm B.

## A. Từ ảnh vào sheet

1. **Tải sheet** như Bước 1 của skill `cap-nhat-so-lieu` (xuất xlsx, đọc bằng openpyxl; các điều cấm ở đó vẫn áp dụng).
2. **Đọc ảnh ra JSON**, định dạng ở đầu `scripts/nhap_tuan.py`. Tên phải đúng cột *Biệt danh* của sheet `Info`, tra qua `bi_danh_zalo.json`.
   - Ảnh bình chọn: chỉ lấy khối **Tham gia**. Bình chọn là ý định, không phải kết quả: tin nhắn sau trận có người ghi bàn/kiến tạo không nằm trong bình chọn thì thêm người đó vào `diem_danh`.
   - Mới có ảnh điểm danh, chưa đá: gửi JSON chỉ có `tuan`, `ngay`, `diem_danh`. Khi có tỉ số gửi tiếp, không cần lặp lại điểm danh.
   - Cách anh viết: `H1: Khâm- Cảm` = Khâm ghi, Cảm kiến tạo. `Tĩnh Khánh` = Tĩnh ghi, Khánh kiến tạo. `Chung Pen` = pen vào. `(sút phạt)` = `Sút Phạt`. `A Hoàng lớn` = Nguyễn Hoàng. `b Cảm` = Bạn Cảm. Số đứng trước (`GF1`, `2`, `3`) là thứ tự bàn.
3. **Thiếu thì hỏi, đừng đoán.** Gộp mọi thứ thiếu vào MỘT câu. Hay thiếu nhất: hiệp của bàn thua, sân, đối thủ. Được phép tự suy: ngày (theo số tuần), `loai_san` = `Sân 11`. Suy cái gì thì nói lại cho anh cái đó.
   - **Thủ môn:** Đức Khoa có điểm danh thì mặc định Khoa bắt, không cần ghi `thu_mon`. Khoa không điểm danh mà anh chưa nói ai bắt thì **phải hỏi**, kể cả trận sạch lưới, kể cả khi có thủ môn khác điểm danh. Anh trả lời thì ghi `"thu_mon": "<biệt danh>"`; đổi thủ môn giữa trận thì ghi `thu_mon` ở từng bàn thua.
4. **Kiểm tra:** `python3 scripts/nhap_tuan.py --json T01.json --xlsx sheet.xlsx --out nhap.xlsx`. Báo `[DỪNG]` thì sửa JSON, không lách.
5. **Thả JSON vào Hộp nhận** bằng `create_file` (`contentMimeType: application/json`, `disableConversionToGoogleType: true`). Tên phải dạng `T01.json` hoặc `T01_diem_danh.json`, sai tên script bỏ qua. Muốn thay tuần đã có kết quả: chỉ khi anh bảo sửa, thêm `"ghi_de": true`.
6. Làm tiếp B với **`nhap.xlsx`**, không cần chờ 5 phút.
7. **Cuối cùng xác nhận sheet đã nhận:** file đã chuyển vào thư mục con `Đã nhận`. Nằm trong `Lỗi` thì đọc phần mô tả của file. Quá 10 phút vẫn ở ngoài nghĩa là trigger chưa bật, nhờ anh bấm "Nhận file từ Claude ngay". Chưa xác nhận được thì nói rõ là trang đã lên nhưng sheet chưa.

JSON và xlsx để trong scratchpad, **không commit**.

## Sửa danh sách đội

Thả `Info_<gì đó>.json` vào Hộp nhận, cùng cách như trên. Khoá nào không cần thì bỏ:

```json
{"loai":["Biệt danh"], "them":[{"biet_danh":"...","ho_ten":"...","so_ao":9,"vi_tri":"CB","size":"L"}], "ho_ten":{"Biệt danh":"Họ tên mới"}}
```

- Chỉ loại được Sub chưa có số liệu mùa này. Script chờ nếu anh đang tick dở trên form.
- Có người mới thì thả file Info trước file `T<tuần>.json`, và thêm tên Zalo vào `bi_danh_zalo.json`.
- Đầu mùa 2027 đã loại 12 sub vắng hơn 8 trận liên tiếp của 2026. Người cũ quay lại thì thêm bằng `them`, vị trí và số áo tra ở sheet 2026.
- Không ghi họ tên đầy đủ của thành viên vào repo.

## B. Từ sheet lên trang

```
python3 scripts/rebuild_data.py --season 2027 --xlsx <xlsx>
python3 scripts/check_stats.py  --season 2027 --xlsx <xlsx>
```

Sau đó commit, push, deploy, xác minh production như Bước 4–6 của `cap-nhat-so-lieu`, thay `stats.html` bằng `stats-2027.html`. Trang không đổi thì không commit.

Script tự dừng, không ghi gì, khi:
- có dòng không thuộc năm 2027: nhầm sheet, hoặc chưa bấm *Khởi tạo mùa 2027*;
- trang đang có trận mà sheet không có: Hộp nhận chưa vào sheet, hoặc lỡ xoá. Chỉ `--force` khi anh xác nhận xoá thật;
- link xem lại bị mất.

Tuần mới điểm danh, chưa có tỉ số được bỏ qua tới khi có tỉ số. Khối so sánh hai mùa tự lấy trận 2026 từ `stats.html`.

## Luật thưởng và lịch nghỉ

Trang tự tính tiền thưởng, mốc thắng và chuyên cần từ `M`/`MG`/`PM`. Muốn đổi thì chỉ sửa hai hằng số đầu script trong `stats-2027.html`, script cập nhật tuần không đụng tới chúng:

- `LUAT`: mức tiền (nghìn đồng), mốc tỉ lệ thắng, mốc bàn thắng/bàn thua, ngưỡng chuyên cần, nhà tài trợ. Đá phạt là thưởng thêm ngoài tiền bàn; bàn phản lưới không tính tiền.
- `LUAT.thuMon`: người mặc định bắt gôn trong đội hình gợi ý.
- `NGHI`: Chủ nhật đội nghỉ sắp tới. Tuần đã qua không đá thì tự trừ.

Tiền bàn thắng, kiến tạo và hàng thủ chỉ chi khi quý đó thắng từ 60% số trận Sân 11 (anh Nguyên chốt 28/12/2026). Đá phạt, cản pen, hỏng pen tính không cần mốc. Quý chưa ngã ngũ thì trang ghi "chờ mốc".

Đang chờ đội chốt, trang dùng tạm: 30% hàng thủ chia cho GK + DF theo số trận ra sân trong quý; chuyên cần từ 50%, tính từ trận đầu tham gia.

## Trang tự viết nhận định

Tiêu đề trận (`loi`), "việc cho Chủ nhật tới" (`viec`), điều kiện thắng (`dieuKien`) và đội hình gợi ý (`xi`) đều tính từ số liệu mỗi lần mở trang, không ai gõ tay. Sau khi cập nhật, đọc lại mục Báo cáo: câu nào sai hoặc vô lý thì sửa luật trong hàm đó, không sửa số. Màu: xanh = tốt, cam = cần sửa, đỏ chỉ là màu đội.

## Chạy theo lịch (không có anh ở đó)

Chỉ làm B. Có `[DỪNG]` hoặc `[FAIL]` thì không push, báo anh đúng lỗi. Không đoán số, không `--force`.

## Thử nghiệm

```
python3 scripts/gia_lap.py --xlsx <xlsx> --outdir <scratchpad>/demo     # dựng demo-2027.html có băng "DỮ LIỆU GIẢ LẬP"
```

Đừng bao giờ đưa trang giả lập vào repo. Luật kiểm tra nằm ở hai nơi, `scripts/nhap_tuan.py` và `apps_script/S7CN_2027.gs`: sửa một bên thì sửa bên kia rồi chạy lại `tests/apps_script.test.js`. Test cần `names.json`, `rows.json` trong thư mục demo; `gia_lap.py` tự ghi ra. Sửa `.gs` xong phải nhờ anh dán lại vào sheet, repo không tự đẩy sang.
