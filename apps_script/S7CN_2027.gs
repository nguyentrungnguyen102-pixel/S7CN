/***********************************************************************
 * S7CN 2027 — APPS SCRIPT v5
 * Dán đè toàn bộ Code.gs của sheet "Thông tin S7CN 2027", lưu, tải lại sheet,
 * rồi bấm menu ⚽ S7CN 2027 > Khởi tạo mùa 2027 (chỉ một lần).
 *
 * Hai đường nhập, chung một luật kiểm tra (khớp scripts/nhap_tuan.py):
 *  1. Tự nhập: sheet "Nhập liệu" > menu "Ghi vào Log tuần"
 *  2. Gửi ảnh cho Claude: Claude thả file T<tuần>.json vào thư mục Drive
 *     "S7CN 2027 - Hộp nhận", script tự nhận mỗi 5 phút.
 *     File Info*.json thì sửa danh sách đội (loại sub, thêm sub, sửa họ tên).
 *
 * Log tuần 14 cột: Tuần | Ngày | Giờ | Đối thủ | SVĐ | Loại sân | GF | GA |
 *  Kết quả | Loại bản ghi | Cầu thủ | Kiến tạo/Thủ môn | Hiệp | Loại bàn
 ***********************************************************************/
var NAM = 2027;
var CHU_NHAT_DAU = [2027, 1, 3];
var SH_NHAP = "Nhập liệu", SH_LOG = "Log tuần", SH_INFO = "Info", SH_MATCH = "Thống kê match";
var HOP_NHAN = "S7CN 2027 - Hộp nhận", DA_NHAN = "Đã nhận", BI_LOI = "Lỗi";
var SO_COT = 14;
var THU_MON = "Đức Khoa";   // có điểm danh thì mặc định bắt chính
var LOAI_THANG = ["Thường", "Pen (Vào)", "Sút Phạt", "Phản lưới"];
var LOAI_THUA = ["Thường", "Pen"];
var LOAI_SAN = ["Sân 11", "Sân 7"];
var SHEET_CU = ["Info 2025", "DS 2024", "Thống kê 2024", "Thống kê 2025", "DS tham gia giải"];

function onOpen() {
  SpreadsheetApp.getUi().createMenu("⚽ S7CN 2027")
    .addItem("Ghi vào Log tuần", "ghiLogTuan")
    .addItem("Xóa form nhập liệu", "xoaForm")
    .addSeparator()
    .addItem("Nhận file từ Claude ngay", "nhanTuClaude")
    .addSeparator()
    .addItem("Khởi tạo mùa 2027 (một lần)", "khoiTaoMua2027")
    .addToUi();
}

/* ================= KHỞI TẠO ================= */

function khoiTaoMua2027() {
  var ui = SpreadsheetApp.getUi();
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  if (ss.getName().indexOf(String(NAM)) < 0) {
    ui.alert("DỪNG: file này tên '" + ss.getName() + "', không phải sheet 2027. Không xoá gì.");
    return;
  }
  var log = ss.getSheetByName(SH_LOG);
  var tz = ss.getSpreadsheetTimeZone();
  var coSoLieuMoi = docLog(log).some(function (r) { return namCua(r[1], tz) === NAM; });
  if (coSoLieuMoi) {
    ui.alert("DỪNG: Log tuần đã có số liệu 2027. Không khởi tạo lại.");
    return;
  }
  var ok = ui.alert("Khởi tạo mùa 2027",
    "Xoá toàn bộ số liệu 2026 trong BẢN CLONE này (sheet 2026 gốc không bị đụng) và bật nhận file tự động. Tiếp tục?",
    ui.ButtonSet.YES_NO);
  if (ok !== ui.Button.YES) return;

  ghiLaiLog(log, []);
  var mt = ss.getSheetByName(SH_MATCH);
  mt.getRange(3, 15, mt.getMaxRows() - 2, 1).clearContent();           // link xem lại 2026

  var info = ss.getSheetByName(SH_INFO), ngay = [];
  for (var i = 0; i < 52; i++) ngay.push([ngayTuan(i + 1, tz)]);
  info.getRange(2, 13, 52, 1).setValues(ngay);                          // M: lịch chủ nhật 2027
  info.getRange(4, 25, info.getMaxRows() - 3, 9).clearContent();        // Y:AG: bảng tổng kết 2026

  SHEET_CU.forEach(function (n) { var s = ss.getSheetByName(n); if (s) ss.deleteSheet(s); });
  ss.getSheetByName(SH_NHAP).getRange("B1").setValue("Tuần 1");
  xoaForm();
  batTuDong();
  nhanTuClaude();                                                       // danh sách đội 2027 đang chờ sẵn
  ui.alert("Xong. Sheet 2027 đã trống, lịch tuần bắt đầu 03/01/2027, tự nhận file từ Claude mỗi 5 phút.");
}

function batTuDong() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === "nhanTuClaude") ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger("nhanTuClaude").timeBased().everyMinutes(5).create();
  hopNhan();
}

/* ================= ĐƯỜNG 1: TỰ NHẬP ================= */

function ghiLogTuan() {
  var ui = SpreadsheetApp.getUi();
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var s = ss.getSheetByName(SH_NHAP);
  var tz = ss.getSpreadsheetTimeZone();
  var tuan = parseInt(String(s.getRange("B1").getValue()).replace(/\D/g, ""), 10);
  if (!tuan) { ui.alert("Thiếu 'Tuần' (ô B1)."); return; }
  var v = function (a) { var x = s.getRange(a).getValue(); return x === "" ? null : x; };
  var ngay = v("B2") || ngayTuan(tuan, tz);                             // để trống = chủ nhật của tuần đó
  var d = {
    tuan: tuan,
    ngay: ngay instanceof Date ? Utilities.formatDate(ngay, tz, "yyyy-MM-dd") : String(ngay),
    gio: v("B3"), doi_thu: v("B4"), svd: v("B5"), loai_san: v("B6") || "Sân 11",
    gf: v("B7"), ga: v("B8"), nghi: v("B9") === true
  };
  var bang = function (a, keys) {
    return s.getRange(a).getValues().filter(function (r) { return r.some(function (x) { return x !== ""; }); })
      .map(function (r) { var o = {}; keys.forEach(function (k, i) { o[k] = String(r[i]).trim() || null; }); return o; });
  };
  // Đọc đến hết sheet. Bản cũ dừng ở dòng 46 nên người từ dòng 47 trở đi tick cũng mất.
  var dd = s.getRange(12, 1, s.getMaxRows() - 11, 2).getValues()
    .filter(function (r) { return String(r[0]).trim() && r[1] === true; })
    .map(function (r) { return String(r[0]).trim(); });
  if (dd.length) d.diem_danh = dd;
  d.ban_thang = bang("D12:G26", ["ghi", "kien_tao", "hiep", "loai"]);
  d.ban_thua = bang("I12:K21", ["thu_mon", "hiep", "loai"]);
  // Trận sạch lưới: chọn tên ở cột Thủ môn, bỏ trống hiệp = người bắt chính.
  if (d.ga === 0 && d.ban_thua.length === 1 && !d.ban_thua[0].hiep) d.thu_mon = d.ban_thua.pop().thu_mon;
  d.pen_hong = bang("L12:M18", ["sut", "hiep"]);
  d.can_pen = bang("O12:P18", ["thu_mon", "hiep"]);

  var kq = ghiTuan(ss, d);
  if (kq.canGhiDe && kq.loi.length === 1) {
    var tl = ui.alert("Tuần " + tuan + " đã có kết quả", "Ghi đè bằng số liệu trên form?", ui.ButtonSet.YES_NO);
    if (tl !== ui.Button.YES) return;
    d.ghi_de = true;
    kq = ghiTuan(ss, d);
  }
  if (kq.loi.length) { ui.alert("CHƯA GHI. Sửa các chỗ này rồi bấm lại:\n\n- " + kq.loi.join("\n- ")); return; }
  xoaForm();
  ui.alert("Đã ghi " + kq.soDong + " dòng cho Tuần " + tuan + ".");
}

function xoaForm() {
  var s = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SH_NHAP);
  s.getRange("B2:B8").clearContent();
  s.getRange("B9").setValue(false);
  s.getRange(12, 2, s.getMaxRows() - 11, 1).uncheck();
  ["D12:G26", "I12:K21", "L12:M18", "O12:P18"].forEach(function (a) { s.getRange(a).clearContent(); });
}

/* ================= ĐƯỜNG 2: FILE TỪ CLAUDE ================= */

function nhanTuClaude() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var tz = ss.getSpreadsheetTimeZone();
  if (docLog(ss.getSheetByName(SH_LOG)).some(function (r) { return namCua(r[1], tz) !== NAM; }))
    throw new Error("Log tuần còn số liệu năm khác. Bấm 'Khởi tạo mùa 2027' trước.");
  var hop = hopNhan(), it = hop.getFiles(), ds = [];
  while (it.hasNext()) { var f = it.next(); if (/^(T\d{1,2}|Info).*\.json$/i.test(f.getName())) ds.push(f); }
  // Cũ trước mới sau: điểm danh phải vào trước tỉ số.
  ds.sort(function (a, b) { return a.getDateCreated() - b.getDateCreated(); });
  ds.forEach(function (f) {
    var loi, laInfo = /^Info/i.test(f.getName());
    if (laInfo && dangTick(ss)) return;                                 // form nhập dở: để lượt sau
    try {
      var d = JSON.parse(f.getBlob().getDataAsString("UTF-8"));
      loi = laInfo ? suaInfo(ss, d) : ghiTuan(ss, d).loi;
    }
    catch (e) { loi = [String(e)]; }
    if (loi.length) f.setDescription("LỖI: " + loi.join(" | "));
    f.moveTo(thuMucCon(hop, loi.length ? BI_LOI : DA_NHAN));
  });
}

/** Danh sách trên form lấy theo thứ tự Info, đổi Info lúc đang tick thì dấu tick nhảy sang người khác. */
function dangTick(ss) {
  var s = ss.getSheetByName(SH_NHAP);
  return s.getRange(12, 2, s.getMaxRows() - 11, 1).getValues().some(function (r) { return r[0] === true; });
}

/** {"loai":[biệt danh], "them":[{biet_danh, ho_ten, so_ao, vi_tri, size}], "ho_ten":{biệt danh: họ tên}}
 *  Chỉ loại được Sub chưa có số liệu mùa này. Có lỗi thì không sửa gì. */
function suaInfo(ss, d) {
  var khoa = LockService.getScriptLock();
  khoa.waitLock(30000);
  try {
    var info = ss.getSheetByName(SH_INFO), loi = [], dong = {}, dauSub = 0, cuoi = 1;
    var bang = info.getRange(2, 1, info.getMaxRows() - 1, 10).getValues();
    bang.forEach(function (r, i) {
      var n = String(r[2]).trim();
      if (!n) return;
      dong[n] = i + 2; cuoi = i + 2;
      if (r[0] === "Sub" && !dauSub) dauSub = i + 2;
    });
    var loai = d.loai || [], them = d.them || [], hoTen = d.ho_ten || {}, daDa = {};
    docLog(ss.getSheetByName(SH_LOG)).forEach(function (r) { daDa[r[10]] = daDa[r[11]] = true; });
    loai.forEach(function (n) {
      if (!dong[n]) loi.push("loại '" + n + "': không có trong Info");
      else if (bang[dong[n] - 2][0] !== "Sub") loi.push("loại '" + n + "': không phải Sub");
      else if (daDa[n]) loi.push("loại '" + n + "': đã có số liệu mùa này, loại sẽ lệch thống kê");
    });
    them.forEach(function (e) {
      if (!e.biet_danh) loi.push("thêm: thiếu biet_danh");
      else if (dong[e.biet_danh]) loi.push("thêm '" + e.biet_danh + "': đã có trong Info");
    });
    Object.keys(hoTen).forEach(function (n) { if (!dong[n]) loi.push("sửa tên '" + n + "': không có trong Info"); });
    if (loi.length) return loi;

    Object.keys(hoTen).forEach(function (n) { info.getRange(dong[n], 2).setValue(hoTen[n]); });
    if (!loai.length && !them.length) return loi;
    if (!dauSub) dauSub = cuoi + 1;
    var cu = cuoi - dauSub + 1;
    var moi = (cu ? info.getRange(dauSub, 1, cu, 10).getValues() : [])
      .filter(function (r) { return loai.indexOf(String(r[2]).trim()) < 0; })
      .concat(them.map(function (e) {
        return ["Sub", e.ho_ten || e.biet_danh, e.biet_danh, e.so_ao || "", e.vi_tri || "", e.size || "", "", "", "", ""];
      }))
      .map(function (r) { return r.map(function (x) { return /^0\d+$/.test(x) ? "'" + x : x; }); });   // giữ số 0 đầu SĐT
    if (moi.length) info.getRange(dauSub, 1, moi.length, 10).setValues(moi);
    if (cu > moi.length) info.getRange(dauSub + moi.length, 1, cu - moi.length, 10).clearContent();
    SpreadsheetApp.flush();
    return loi;
  } finally { khoa.releaseLock(); }
}

/** Chỉ nhận thư mục do chính chủ sheet tạo, không nhận thư mục trùng tên người khác chia sẻ. */
function hopNhan() {
  var toi = Session.getEffectiveUser().getEmail(), it = DriveApp.getFoldersByName(HOP_NHAN);
  while (it.hasNext()) {
    var f = it.next(), chu = f.getOwner();
    if (!f.isTrashed() && chu && chu.getEmail() === toi) return f;
  }
  return DriveApp.createFolder(HOP_NHAN);
}

function thuMucCon(cha, ten) {
  var it = cha.getFoldersByName(ten);
  return it.hasNext() ? it.next() : cha.createFolder(ten);
}

/* ================= LÕI CHUNG ================= */

/** Kiểm tra và ghi một tuần. Có lỗi thì không ghi gì. */
function ghiTuan(ss, d) {
  var khoa = LockService.getScriptLock();
  khoa.waitLock(30000);
  try {
    var log = ss.getSheetByName(SH_LOG), nhan = "Tuần " + d.tuan;
    var tatCa = docLog(log);
    var cu = tatCa.filter(function (r) { return r[0] === nhan; });
    var ten = ss.getSheetByName(SH_INFO).getRange(2, 3, ss.getSheetByName(SH_INFO).getMaxRows() - 1, 1).getValues()
      .map(function (r) { return String(r[0]).trim(); }).filter(String);
    var kq = dongCuaTuan(d, ten, cu, ss.getSpreadsheetTimeZone());
    if (!kq.loi.length && !kq.canGhiDe) {
      ghiLaiLog(log, tatCa.filter(function (r) { return r[0] !== nhan; }).concat(kq.dong));
      SpreadsheetApp.flush();
    }
    return { loi: kq.canGhiDe ? [nhan + " đã có kết quả, cần ghi_de"].concat(kq.loi) : kq.loi,
             canGhiDe: kq.canGhiDe, soDong: kq.dong.length };
  } finally { khoa.releaseLock(); }
}

function dongCuaTuan(d, dsTen, cu, tz) {
  var loi = [], co = {};
  dsTen.forEach(function (n) { co[n] = true; });
  var ten = function (v, cho, batBuoc) {
    v = String(v || "").trim();
    if (!v) { if (batBuoc) loi.push(cho + ": thiếu tên"); }
    else if (!co[v]) loi.push(cho + ": '" + v + "' không có trong cột Biệt danh của sheet Info");
    return v;
  };
  var hiep = function (e, cho) {
    if (e.hiep !== "H1" && e.hiep !== "H2") loi.push(cho + ": hiệp phải là H1 hoặc H2");
    return e.hiep || "";
  };
  var loai = function (e, ds, cho) {
    var v = e.loai || "Thường";
    if (ds.indexOf(v) < 0) loi.push(cho + ": loại '" + v + "' không hợp lệ");
    return v;
  };
  var trong = function (x) { return x === null || x === undefined || x === ""; };
  var soNguyen = function (x) { return typeof x === "number" && x >= 0 && x % 1 === 0; };

  if (!(soNguyen(d.tuan) && d.tuan >= 1 && d.tuan <= 53)) return { loi: ["'tuan' phải là số 1-53"], dong: [] };
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d.ngay || "")) return { loi: ["'ngay' phải dạng YYYY-MM-DD"], dong: [] };
  if (Number(d.ngay.slice(0, 4)) !== NAM) loi.push("ngày " + d.ngay + " không thuộc năm " + NAM);
  var ngay = Utilities.parseDate(d.ngay, tz, "yyyy-MM-dd"), nhan = "Tuần " + d.tuan;
  var canGhiDe = !d.ghi_de && cu.some(function (r) { return !trong(r[8]); });
  var ra = function (dong) { return { loi: loi, dong: dong, canGhiDe: canGhiDe }; };

  if (d.nghi) return ra([[nhan, ngay, "", "", "", "", "", "", "Nghỉ", "Nghỉ", "", "", "", ""]]);

  var dd = d.diem_danh || cu.filter(function (r) { return r[9] === "Điểm danh"; }).map(function (r) { return r[10]; });
  if (!dd.length) loi.push("chưa có điểm danh");
  if (dd.some(function (n, i) { return dd.indexOf(n) !== i; })) loi.push("điểm danh bị trùng tên");

  var bt = d.ban_thang || [], bth = d.ban_thua || [], ph = d.pen_hong || [], cp = d.can_pen || [];
  var chuaDa = trong(d.gf) && trong(d.ga);
  var kq = "", tm = d.thu_mon || (dd.indexOf(THU_MON) >= 0 ? THU_MON : "");
  if (chuaDa) {
    if (bt.length + bth.length + ph.length + cp.length) loi.push("có bàn thắng/bàn thua mà thiếu tỉ số");
  } else {
    if (!soNguyen(d.gf) || !soNguyen(d.ga)) { loi.push("GF và GA phải là số nguyên, đủ cả hai"); return ra([]); }
    if (trong(d.doi_thu)) loi.push("thiếu đối thủ");
    if (trong(d.svd)) loi.push("thiếu sân");
    if (LOAI_SAN.indexOf(d.loai_san) < 0) loi.push("loại sân phải là Sân 11 hoặc Sân 7");
    if (bt.length !== d.gf) loi.push("tỉ số ghi " + d.gf + " bàn thắng nhưng liệt kê " + bt.length);
    if (bth.length !== d.ga) loi.push("tỉ số ghi " + d.ga + " bàn thua nhưng liệt kê " + bth.length + " ");
    if (!tm && (d.ga === 0 || bth.concat(cp).some(function (e) { return !e.thu_mon; })))
      loi.push(THU_MON + " không điểm danh, cần cho biết ai bắt chính");
    kq = d.gf > d.ga ? "Thắng" : d.gf < d.ga ? "Thua" : "Hòa";
  }
  var goc = [nhan, ngay, d.gio || "", d.doi_thu || "", d.svd || "", d.loai_san || "",
             chuaDa ? "" : d.gf, chuaDa ? "" : d.ga, kq];
  var dong = dd.map(function (n) { return goc.concat(["Điểm danh", ten(n, "điểm danh", true), "", "", ""]); });
  bt.forEach(function (e, i) {
    var c = "bàn thắng " + (i + 1), g = ten(e.ghi, c, true), k = ten(e.kien_tao, c + " (kiến tạo)", false);
    if (g && g === k) loi.push(c + ": người ghi và kiến tạo là một");
    dong.push(goc.concat(["Bàn thắng", g, k, hiep(e, c), loai(e, LOAI_THANG, c)]));
  });
  bth.forEach(function (e, i) {
    var c = "bàn thua " + (i + 1);
    dong.push(goc.concat(["Bàn thua", "", ten(e.thu_mon || tm, c, false), hiep(e, c), loai(e, LOAI_THUA, c)]));
  });
  // Sạch lưới không có dòng bàn thua nào mang tên thủ môn nên ghi riêng một dòng.
  if (!chuaDa && d.ga === 0) dong.push(goc.concat(["Thủ môn", "", ten(tm, "thủ môn", false), "", ""]));
  ph.forEach(function (e, i) {
    var c = "pen hỏng " + (i + 1);
    dong.push(goc.concat(["Pen hỏng", ten(e.sut, c, true), "", hiep(e, c), "Pen (Hỏng)"]));
  });
  cp.forEach(function (e, i) {
    var c = "cản pen " + (i + 1);
    dong.push(goc.concat(["Cản Pen", "", ten(e.thu_mon || tm, c, false), hiep(e, c), "Pen (Cản)"]));
  });
  return ra(dong);
}

function docLog(log) {
  var cuoi = log.getLastRow();
  if (cuoi < 2) return [];
  return log.getRange(2, 1, cuoi - 1, SO_COT).getValues().filter(function (r) { return r[0] !== ""; });
}

/** Ghi lại cả bảng thay vì deleteRow: xoá dòng làm co vùng tham chiếu của mọi công thức thống kê. */
function ghiLaiLog(log, dong) {
  if (log.getMaxRows() < dong.length + 1) log.insertRowsAfter(log.getMaxRows(), dong.length + 1 - log.getMaxRows());
  var cu = Math.max(log.getLastRow() - 1, 0);
  if (dong.length) log.getRange(2, 1, dong.length, SO_COT).setValues(dong);
  if (cu > dong.length) log.getRange(2 + dong.length, 1, cu - dong.length, SO_COT).clearContent();
}

function ngayTuan(tuan, tz) {
  var d = new Date(Date.UTC(CHU_NHAT_DAU[0], CHU_NHAT_DAU[1] - 1, CHU_NHAT_DAU[2] + 7 * (tuan - 1)));
  return Utilities.parseDate(d.toISOString().slice(0, 10), tz, "yyyy-MM-dd");
}

function namCua(v, tz) {
  return v instanceof Date ? Number(Utilities.formatDate(v, tz, "yyyy")) : null;
}
