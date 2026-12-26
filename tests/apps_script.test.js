// Chạy apps_script/S7CN_2027.gs với Google Sheet giả, đối chiếu từng dòng với nhap_tuan.py.
//   node tests/apps_script.test.js <thư mục gia_lap.py sinh ra>
const fs=require("fs"),path=require("path"),vm=require("vm"),assert=require("assert");
const dir=process.argv[2];
class Range{
  constructor(s,r,c,n=1,m=1){Object.assign(this,{s,r,c,n,m})}
  getValues(){return Array.from({length:this.n},(_,i)=>Array.from({length:this.m},(_,j)=>this.s.at(this.r+i,this.c+j)))}
  getValue(){return this.getValues()[0][0]}
  setValues(v){assert.equal(v.length,this.n);v.forEach((x,i)=>{assert.equal(x.length,this.m);x.forEach((y,j)=>this.s.put(this.r+i,this.c+j,y))})}
  setValue(v){this.s.put(this.r,this.c,v)}
  clearContent(){for(let i=0;i<this.n;i++)for(let j=0;j<this.m;j++)this.s.put(this.r+i,this.c+j,"")}
  uncheck(){for(let i=0;i<this.n;i++)if(this.s.at(this.r+i,this.c)===true)this.s.put(this.r+i,this.c,false)}
}
const col=s=>[...s].reduce((a,c)=>a*26+c.charCodeAt(0)-64,0);
class Sheet{
  constructor(max){this.d=new Map();this.max=max}
  at(r,c){return this.d.get(r+","+c)??""}
  put(r,c,v){assert(r<=this.max,"ghi quá dòng cuối");v===""||v===null?this.d.delete(r+","+c):this.d.set(r+","+c,v)}
  getMaxRows(){return this.max} insertRowsAfter(_,n){this.max+=n}
  getLastRow(){return Math.max(0,...[...this.d.keys()].map(k=>+k.split(",")[0]))}
  getRange(a,c,n,m){
    if(typeof a==="number")return new Range(this,a,c,n,m);
    const[x,y=x]=a.split(":").map(p=>p.match(/([A-Z]+)(\d+)/));
    return new Range(this,+x[2],col(x[1]),y[2]-x[2]+1,col(y[1])-col(x[1])+1);
  }
}
const names=JSON.parse(fs.readFileSync(path.join(dir,"names.json"),"utf8"));
const sheets={"Log tuần":new Sheet(40),"Info":new Sheet(80),"Nhập liệu":new Sheet(60),"Thống kê match":new Sheet(60),"DS 2024":new Sheet(5)};
names.forEach((n,i)=>{sheets.Info.put(i+2,1,i<18?i+1:"Sub");sheets.Info.put(i+2,3,n);sheets["Nhập liệu"].put(i+12,1,n);sheets["Nhập liệu"].put(i+12,2,false)});
const iso=d=>d.toISOString().slice(0,10);
let title="Thông tin S7CN 2026",answer="YES";const alerts=[],files=[];
const ss={getName:()=>title,getSheetByName:n=>sheets[n]||null,getSpreadsheetTimeZone:()=>"UTC",
  deleteSheet:s=>{for(const k in sheets)if(sheets[k]===s)delete sheets[k]}};
const ui={alert:(...a)=>{alerts.push(a.join("\n"));return answer},Button:{YES:"YES"},ButtonSet:{YES_NO:1}};
const sub={};const folder=n=>({getFoldersByName:k=>({hasNext:()=>!!sub[k],next:()=>sub[k]}),createFolder:k=>sub[k]={name:k,files:[]},
  isTrashed:()=>false,getOwner:()=>({getEmail:()=>n}),getFiles:()=>{let i=0;const l=files.filter(f=>!f.to);return{hasNext:()=>i<l.length,next:()=>l[i++]}}});
const hop=[folder("nguoi-la@x"),folder("me@x")];
const ctx={Date,JSON,SpreadsheetApp:{getUi:()=>ui,getActiveSpreadsheet:()=>ss,flush(){}},
  LockService:{getScriptLock:()=>({waitLock(){},releaseLock(){}})},Session:{getEffectiveUser:()=>({getEmail:()=>"me@x"})},
  Utilities:{parseDate:s=>new Date(s+"T00:00:00Z"),formatDate:(d,_,f)=>f==="yyyy"?iso(d).slice(0,4):iso(d)},
  DriveApp:{getFoldersByName:()=>{let i=0;return{hasNext:()=>i<hop.length,next:()=>hop[i++]}},createFolder(){throw Error("không được tạo")}},
  ScriptApp:{getProjectTriggers:()=>[],newTrigger:()=>({timeBased:()=>({everyMinutes:()=>({create(){}})})})}};
vm.createContext(ctx);vm.runInContext(fs.readFileSync(path.join(__dirname,"../apps_script/S7CN_2027.gs"),"utf8"),ctx);
const log=sheets["Log tuần"];
const rows=()=>ctx.docLog(log).map(r=>r.map(x=>x instanceof Date?iso(x):x===""?null:x));
const file=(name,obj,t)=>files.push({getName:()=>name,getDateCreated:()=>t,getBlob:()=>({getDataAsString:()=>typeof obj==="string"?obj:JSON.stringify(obj)}),
  setDescription(s){this.desc=s},moveTo(f){this.to=f.name}});

// khởi tạo: từ chối nhầm sheet 2026, xoá đúng số liệu cũ, không chạy lần hai
log.getRange(2,1,1,14).setValues([["Tuần 1",new Date("2026-01-04"),"","","","","","","Nghỉ","Nghỉ","","","",""]]);
ctx.khoiTaoMua2027();assert.equal(rows().length,1);assert(sheets["DS 2024"]);
title="Thông tin S7CN 2027";ctx.khoiTaoMua2027();
assert.equal(rows().length,0);assert(!sheets["DS 2024"]);
assert.equal(iso(sheets.Info.at(2,13)),"2027-01-03");assert.equal(iso(sheets.Info.at(53,13)),"2027-12-26");

// hộp nhận: đưa đủ file giả lập vào, điểm danh trước, tỉ số sau
const js=fs.readdirSync(dir).filter(f=>/^T\d+.*json$/.test(f));
js.forEach(f=>file(f,JSON.parse(fs.readFileSync(path.join(dir,f),"utf8")),f.includes("diem_danh")?1:2));
ctx.nhanTuClaude();
assert(files.every(f=>f.to==="Đã nhận"),files.map(f=>f.desc).filter(Boolean).join());
const want=JSON.parse(fs.readFileSync(path.join(dir,"rows.json"),"utf8"));
const key=r=>JSON.stringify(r),played=want.filter(r=>r[8]!=="Nghỉ");
assert.deepEqual(rows().map(key).sort(),played.map(key).sort());

// file lỗi: không đổi gì trong Log, vào thư mục Lỗi, có lý do
const before=JSON.stringify(rows()),g=JSON.parse(fs.readFileSync(path.join(dir,"T01.json"),"utf8"));
file("T01_lai.json",g,3);file("T50.json",{...g,tuan:50,ngay:"2027-12-12",diem_danh:["Người lạ"]},3);
file("T51.json","{hỏng",3);file("T52.json",{...g,tuan:52,ngay:"2026-12-27",diem_danh:[names[0]]},3);
file("T49.json",{...g,tuan:49,ngay:"2027-12-05",diem_danh:[names[0]],gf:g.gf+1},3);
ctx.nhanTuClaude();assert.equal(JSON.stringify(rows()),before);
files.slice(-5).forEach(f=>{assert.equal(f.to,"Lỗi");assert(f.desc)});
ctx.khoiTaoMua2027();assert.equal(JSON.stringify(rows()),before,"khởi tạo lần hai không được xoá số liệu 2027");

// form tự nhập: người ở dòng cuối danh sách (bản v3 bỏ sót), ngày để trống, ghi đè có hỏi
const nh=sheets["Nhập liệu"],last=names.length-1;
let keeper="Thủ môn mới";
const fill=(ga)=>{nh.put(1,2,"Tuần 48");nh.put(4,2,"Đội thử");nh.put(5,2,"Giga Arena");nh.put(7,2,1);nh.put(8,2,ga);
  nh.put(12,2,true);nh.put(12+last,2,true);if(!ga)nh.put(12,9,keeper);nh.getRange("D12:G12").setValues([[names[0],names[last],"H1","Thường"]])};
fill(0);ctx.ghiLogTuan();
let w=rows().filter(r=>r[0]==="Tuần 48");
assert.equal(w.length,4);assert.deepEqual(w[3].slice(9,12),["Thủ môn",null,"Thủ môn mới"]);assert.equal(w[1][10],names[last]);assert.equal(w[0][1],"2027-11-28");assert.equal(nh.at(12,2),false);
fill(2);ctx.ghiLogTuan();assert(alerts.at(-1).startsWith("CHƯA GHI"));assert.equal(nh.at(8,2),2,"lỗi thì giữ nguyên form");
fill(0);answer="NO";ctx.ghiLogTuan();assert.equal(rows().filter(r=>r[0]==="Tuần 48").length,4);
answer="YES";ctx.xoaForm();

// thủ môn: Khoa điểm danh thì mặc định Khoa, vắng thì phải khai, khai thì thắng mặc định
const tm=o=>ctx.dongCuaTuan({tuan:47,ngay:"2027-11-21",doi_thu:"X",svd:"Y",loai_san:"Sân 11",gf:0,ga:1,ban_thua:[{hiep:"H1"}],...o},names,[],"UTC");
let k=tm({diem_danh:["Đức Khoa"]});assert.equal(k.loi.length,0);assert.equal(k.dong[1][11],"Đức Khoa");
assert.equal(tm({diem_danh:["Đức Khoa","Thủ môn mới"],thu_mon:"Thủ môn mới"}).dong[2][11],"Thủ môn mới");
for(const o of[{},{ga:0,ban_thua:[]}])assert(tm({diem_danh:["Cảm"],...o}).loi.join().includes("ai bắt chính"));

// sửa danh sách: chờ khi form đang tick, chặn loại nhầm, loại/thêm/đổi tên đúng dòng
const info=()=>sheets.Info.getRange(2,1,70,10).getValues().filter(r=>r[2]);
const main=JSON.stringify(info().slice(0,18));
const used=new Set(rows().flatMap(r=>[r[10],r[11]])),out=["Phú Bình","An"];
used.has(out[0])&&log.getRange(2,1,rows().length,14).setValues(ctx.docLog(log).map(r=>r.map(x=>out.includes(x)?"Cảm":x)));
file("Info_1.json",{loai:out,them:[{biet_danh:"Tân Binh",vi_tri:"CB"}],ho_ten:{"Tiến":"Trần Tiến"}},4);
nh.put(12,2,true);ctx.nhanTuClaude();assert(!files.at(-1).to,"form nhập dở thì chờ");
nh.put(12,2,false);ctx.nhanTuClaude();assert.equal(files.at(-1).to,"Đã nhận",files.at(-1).desc);
assert.equal(JSON.stringify(info().slice(0,18)),main);
assert.deepEqual(info().map(r=>r[2]),names.filter(n=>!out.includes(n)).concat("Tân Binh"));
assert.equal(info().find(r=>r[2]==="Tiến")[1],"Trần Tiến");
const inf=JSON.stringify(info());
for(const o of[{loai:["Cảm"]},{loai:["Không Có"]},{them:[{biet_danh:"Tĩnh"}]},{ho_ten:{"Lạ":"x"}},{loai:["Tiến"]}]){
  log.getRange(log.getLastRow(),11,1,1).setValue("Tiến");file("Info_2.json",o,5);ctx.nhanTuClaude();
  assert.equal(files.at(-1).to,"Lỗi");assert.equal(JSON.stringify(info()),inf);}
console.log(`OK: ${js.length} file, ${played.length} dòng khớp Python`);
