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
3. **Thiếu thì hỏi, đừng đoán.** Gộp mọi thứ thiếu vào MỘT câu. Hay thiếu nhất: thủ môn của từng bàn thua, hiệp của bàn thua, sân, đối thủ. Được phép tự suy: ngày (theo số tuần), `loai_san` = `Sân 11`, thủ môn khi chỉ có đúng một người vị trí GK có mặt. Suy cái gì thì nói lại cho anh cái đó.
4. **Kiểm tra:** `python3 scripts/nhap_tuan.py --json T01.json --xlsx sheet.xlsx --out nhap.xlsx`. Báo `[DỪNG]` thì sửa JSON, không lách.
5. **Thả JSON vào Hộp nhận** bằng `create_file` (`contentMimeType: application/json`, `disableConversionToGoogleType: true`). Tên phải dạng `T01.json` hoặc `T01_diem_danh.json`, sai tên script bỏ qua. Muốn thay tuần đã có kết quả: chỉ khi anh bảo sửa, thêm `"ghi_de": true`.
6. Làm tiếp B với **`nhap.xlsx`**, không cần chờ 5 phút.
7. **Cuối cùng xác nhận sheet đã nhận:** file đã chuyển vào thư mục con `Đã nhận`. Nằm trong `Lỗi` thì đọc phần mô tả của file. Quá 10 phút vẫn ở ngoài nghĩa là trigger chưa bật, nhờ anh bấm "Nhận file từ Claude ngay". Chưa xác nhận được thì nói rõ là trang đã lên nhưng sheet chưa.

JSON và xlsx để trong scratchpad, **không commit**.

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

## Chạy theo lịch (không có anh ở đó)

Chỉ làm B. Có `[DỪNG]` hoặc `[FAIL]` thì không push, báo anh đúng lỗi. Không đoán số, không `--force`.

## Thử nghiệm

```
python3 scripts/gia_lap.py --xlsx <xlsx> --outdir <scratchpad>/demo     # dựng demo-2027.html có băng "DỮ LIỆU GIẢ LẬP"
```

Đừng bao giờ đưa trang giả lập vào repo. Luật kiểm tra nằm ở hai nơi, `scripts/nhap_tuan.py` và `apps_script/S7CN_2027.gs`: sửa một bên thì sửa bên kia rồi chạy lại `tests/apps_script.test.js`. Test cần `names.json`, `rows.json` trong thư mục demo; `gia_lap.py` tự ghi ra. Sửa `.gs` xong phải nhờ anh dán lại vào sheet, repo không tự đẩy sang.
