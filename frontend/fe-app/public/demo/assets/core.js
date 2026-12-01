/* UI Workbench core — 共享样式、外壳、注册与工具函数
   所有 demo 页面共用这一份，避免五套 UI 出现两份不一致的实现。*/
(function () {
  'use strict';

  var CSS = `
:root{
  --bg:#f3f6fb; --surface:#fff; --line:#e3e9f1; --line2:#eef2f8;
  --text:#16223a; --muted:#6b7a91; --faint:#97a4b8;
  --shadow:0 1px 2px rgba(20,40,80,.04),0 6px 18px rgba(20,40,80,.045);
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--text);
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",Segoe UI,sans-serif;
  font-size:13px;line-height:1.5;-webkit-font-smoothing:antialiased}
button,input,select,textarea{font:inherit;color:inherit}
button{cursor:pointer}
::-webkit-scrollbar{width:8px;height:8px}
::-webkit-scrollbar-thumb{background:#cbd5e3;border-radius:8px;border:2px solid transparent;background-clip:padding-box}
::-webkit-scrollbar-track{background:transparent}

/* ---------- shell ---------- */
.wb{height:100%;min-height:620px;display:flex;flex-direction:column;background:var(--bg);overflow:hidden;
  --accent:#2563eb;--soft:#eaf1ff}
.wb-top{height:52px;flex:0 0 52px;display:flex;align-items:center;gap:18px;padding:0 16px;
  background:var(--surface);border-bottom:1px solid var(--line);position:relative;z-index:5}
.wb-brand{display:flex;align-items:center;gap:10px;min-width:228px}
.wb-mark{width:30px;height:30px;border-radius:8px;display:grid;place-items:center;
  background:var(--accent);color:#fff;flex:0 0 30px}
.wb-mark svg{width:17px;height:17px}
.wb-brand-txt{display:flex;flex-direction:column;line-height:1.25;min-width:0}
.wb-brand-txt strong{font-size:14px;letter-spacing:.1px;white-space:nowrap}
.wb-brand-txt span{font-size:11px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:270px}
.wb-top-tools{display:flex;align-items:center;gap:8px;flex:1;min-width:0;overflow:hidden}
.wb-top-actions{display:flex;align-items:center;gap:8px;margin-left:auto;flex:0 0 auto}
.wb-body{flex:1;display:flex;min-height:0}
.wb-left{flex:0 0 232px;width:232px;background:var(--surface);border-right:1px solid var(--line);
  overflow-y:auto;display:flex;flex-direction:column}
.wb-main{flex:1;min-width:0;display:flex;flex-direction:column;overflow:hidden;background:var(--bg)}
.wb-right{flex:0 0 296px;width:296px;background:var(--surface);border-left:1px solid var(--line);
  overflow-y:auto;display:flex;flex-direction:column}
.wb-status{height:30px;flex:0 0 30px;display:flex;align-items:center;gap:18px;padding:0 16px;
  background:var(--surface);border-top:1px solid var(--line);font-size:11px;color:var(--muted)}
.wb-status b{color:var(--text);font-weight:600}
.wb-status .sp{margin-left:auto;display:flex;gap:14px;align-items:center}

/* ---------- generic ---------- */
.panel{background:var(--surface);border-bottom:1px solid var(--line)}
.panel:last-child{border-bottom:0}
.panel-h{display:flex;align-items:center;gap:8px;height:36px;padding:0 12px;
  font-size:12px;font-weight:600;color:var(--text);border-bottom:1px solid var(--line2)}
.panel-h .hint{font-weight:400;color:var(--faint);font-size:11px;margin-left:auto}
.panel-b{padding:10px 12px}
.sec-title{font-size:10px;font-weight:700;letter-spacing:1px;color:var(--faint);text-transform:uppercase;
  padding:12px 12px 6px}
.muted{color:var(--muted)}.faint{color:var(--faint)}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11.5px}

.btn{height:29px;padding:0 11px;border:1px solid var(--line);border-radius:6px;background:#fff;
  display:inline-flex;align-items:center;justify-content:center;gap:6px;white-space:nowrap;
  font-size:12px;color:var(--text);transition:.15s}
.btn:hover{border-color:#bcc9dc;background:#fafcff}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff;box-shadow:0 2px 6px rgba(37,99,235,.16)}
.btn.primary:hover{filter:brightness(1.07);background:var(--accent)}
.btn.ghost{background:transparent;border-color:transparent;color:var(--muted)}
.btn.ghost:hover{background:var(--soft);color:var(--accent)}
.btn.sm{height:25px;padding:0 9px;font-size:11px}
.btn.icon{width:29px;padding:0}
.btn.icon.sm{width:25px}
.btn:disabled{opacity:.55;cursor:default}
.btn svg{width:13px;height:13px}

.chip{display:inline-flex;align-items:center;gap:5px;height:21px;padding:0 8px;border-radius:5px;
  background:var(--soft);color:var(--accent);font-size:11px;font-weight:600;white-space:nowrap}
.chip.gray{background:#f1f4f9;color:var(--muted)}
.chip.green{background:#e8f7f0;color:#0f8a5f}
.chip.orange{background:#fff2e6;color:#c2620b}
.chip.red{background:#fdecec;color:#c0392b}
.chip.line{background:#fff;border:1px solid var(--line);color:var(--muted);font-weight:500}
.dot{width:7px;height:7px;border-radius:50%;display:inline-block;flex:0 0 7px}

.field{display:flex;flex-direction:column;gap:5px;margin-bottom:12px}
.field label{font-size:11px;color:var(--muted);display:flex;justify-content:space-between;gap:8px}
.field label b{color:var(--text);font-weight:600;font-variant-numeric:tabular-nums}
.input,.select,.textarea{height:30px;border:1px solid var(--line);border-radius:6px;background:#fff;
  padding:0 9px;font-size:12px;outline:none;width:100%;transition:.15s}
.textarea{height:auto;padding:8px 9px;resize:vertical;line-height:1.6}
.input:focus,.select:focus,.textarea:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--soft)}
.select{appearance:none;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 10 10'><path d='M2 4l3 3 3-3' fill='none' stroke='%236b7a91' stroke-width='1.4'/></svg>");
  background-repeat:no-repeat;background-position:right 8px center;padding-right:24px}
.input.search{padding-left:28px;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='13' height='13' viewBox='0 0 16 16'><circle cx='7' cy='7' r='4.5' fill='none' stroke='%2397a4b8' stroke-width='1.4'/><path d='M10.5 10.5L14 14' stroke='%2397a4b8' stroke-width='1.4'/></svg>");
  background-repeat:no-repeat;background-position:9px center}

.tabs{display:flex;align-items:center;gap:2px;height:38px;padding:0 12px;background:var(--surface);
  border-bottom:1px solid var(--line);flex:0 0 38px}
.tab{height:100%;padding:0 12px;border:0;background:transparent;color:var(--muted);font-size:12px;
  border-bottom:2px solid transparent;display:inline-flex;align-items:center;gap:6px}
.tab:hover{color:var(--text)}
.tab.on{color:var(--accent);border-bottom-color:var(--accent);font-weight:600}

.list-item{display:flex;align-items:center;gap:9px;padding:8px 12px;border-bottom:1px solid var(--line2);
  cursor:pointer;transition:.12s;min-height:38px}
.list-item:last-child{border-bottom:0}
.list-item:hover{background:#f8fbff}
.list-item.on{background:var(--soft);box-shadow:inset 2px 0 0 var(--accent)}
.list-item .li-main{flex:1;min-width:0}
.list-item .li-t{font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.list-item .li-s{font-size:10.5px;color:var(--faint);margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}

.kv{display:grid;grid-template-columns:96px 1fr;gap:0;font-size:11.5px}
.kv>div{padding:5px 0;border-bottom:1px dashed var(--line2)}
.kv>div:nth-child(odd){color:var(--muted)}
.kv>div:nth-child(even){word-break:break-all}
.kv>div:last-child,.kv>div:nth-last-child(2){border-bottom:0}

.bar{height:5px;border-radius:4px;background:#eef2f7;overflow:hidden}
.bar>i{display:block;height:100%;border-radius:4px;background:var(--accent)}
.stat-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.stat{border:1px solid var(--line);border-radius:7px;padding:8px 10px;background:#fcfdff}
.stat b{display:block;font-size:17px;line-height:1.25;font-variant-numeric:tabular-nums}
.stat span{font-size:10.5px;color:var(--muted)}
.stat.wide{grid-column:1/-1}

.switch{display:inline-flex;align-items:center;gap:8px;cursor:pointer;font-size:11.5px;user-select:none}
.switch input{position:absolute;opacity:0;pointer-events:none}
.switch i{width:28px;height:16px;border-radius:9px;background:#d8e0ec;position:relative;transition:.18s;flex:0 0 28px}
.switch i:after{content:"";position:absolute;left:2px;top:2px;width:12px;height:12px;border-radius:50%;
  background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.15);transition:.18s}
.switch input:checked+i{background:var(--accent)}
.switch input:checked+i:after{transform:translateX(12px)}
.switch-row{display:flex;align-items:center;justify-content:space-between;padding:6px 0}
input[type=range]{width:100%;accent-color:var(--accent);height:16px;cursor:pointer}

.stage{position:relative;flex:1;min-height:0;overflow:hidden;background-color:#f7f9fc;
  background-image:radial-gradient(#dce4ef 1px,transparent 1px);background-size:18px 18px;
  display:flex;align-items:center;justify-content:center}
.stage svg{display:block;width:100%;height:100%}
.stage-toolbar{position:absolute;left:12px;top:12px;right:12px;display:flex;align-items:center;gap:6px;
  z-index:2;pointer-events:none}
.stage-toolbar>*{pointer-events:auto}
.stage-toolbar .sp{margin-left:auto}
.float-card{background:rgba(255,255,255,.96);border:1px solid var(--line);border-radius:8px;
  box-shadow:var(--shadow);padding:6px 8px;display:flex;align-items:center;gap:6px;font-size:11px}
.overlay-note{position:absolute;left:12px;bottom:12px;background:rgba(255,255,255,.94);
  border:1px solid var(--line);border-radius:7px;padding:7px 10px;font-size:11px;color:var(--muted);
  box-shadow:var(--shadow);max-width:330px;line-height:1.55}
.overlay-note b{color:var(--text)}

.scroll-y{flex:1;min-height:0;overflow-y:auto}
.pad{padding:12px}
.row{display:flex;align-items:center;gap:8px}
.row.wrap{flex-wrap:wrap}
.gap4{gap:4px}.gap12{gap:12px}
.grow{flex:1;min-width:0}
.divider{height:1px;background:var(--line2);margin:10px 0}
.empty{padding:26px 16px;text-align:center;color:var(--faint);font-size:12px;line-height:1.7}
.notice{border:1px solid var(--line);border-left:3px solid var(--accent);background:#fbfcff;
  border-radius:6px;padding:9px 11px;font-size:11.5px;color:var(--muted);line-height:1.65}
.notice b{color:var(--text)}
pre.code{margin:0;background:#f8fafc;border:1px solid var(--line);border-radius:7px;padding:10px;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11px;line-height:1.65;
  color:#33445f;white-space:pre-wrap;word-break:break-all;max-height:260px;overflow:auto}
mark{background:#fff0b8;color:#7a5200;padding:0 2px;border-radius:2px}

table.tbl{width:100%;border-collapse:collapse;font-size:11.5px}
table.tbl th{text-align:left;font-weight:600;color:var(--muted);background:#f8fafc;
  padding:7px 9px;border-bottom:1px solid var(--line);white-space:nowrap}
table.tbl td{padding:7px 9px;border-bottom:1px solid var(--line2);vertical-align:top}
table.tbl tr:last-child td{border-bottom:0}
table.tbl tr.click{cursor:pointer}
table.tbl tr.click:hover{background:#f8fbff}

.tree-node{display:flex;align-items:center;gap:6px;padding:4px 8px 4px 0;border-radius:5px;
  cursor:pointer;font-size:12px;white-space:nowrap}
.tree-node:hover{background:#f4f7fc}
.tree-node.on{background:var(--soft);color:var(--accent);font-weight:600}
.tree-arrow{width:12px;text-align:center;color:var(--faint);font-size:10px;flex:0 0 12px}
.tree-node.inferred{font-style:italic;color:#7c5cbf}
.tree-node .tag{font-style:normal;font-size:9px;border:1px dashed #c6b6ec;color:#7c5cbf;
  border-radius:4px;padding:0 4px;margin-left:auto}

.toast-wrap{position:fixed;right:18px;bottom:18px;z-index:9999;display:flex;flex-direction:column;gap:8px}
.toast{background:#fff;border:1px solid var(--line);border-left:3px solid var(--accent,#2563eb);
  border-radius:8px;box-shadow:0 8px 28px rgba(20,40,80,.14);padding:9px 14px;font-size:12px;
  color:var(--text);min-width:190px;animation:tin .2s ease-out}
@keyframes tin{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}

.card{border:1px solid var(--line);border-radius:8px;background:#fff;padding:10px 11px;
  transition:.15s;cursor:pointer}
.card:hover{border-color:#c6d4e8;box-shadow:var(--shadow)}
.card.on{border-color:var(--accent);box-shadow:0 0 0 2px var(--soft)}
.card-h{display:flex;align-items:center;gap:7px;margin-bottom:6px}
.card-h .rank{width:18px;height:18px;border-radius:5px;background:var(--soft);color:var(--accent);
  font-size:10px;font-weight:700;display:grid;place-items:center;flex:0 0 18px}
.card-h .src{font-size:10.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.card-h .score{margin-left:auto;font-size:11px;font-weight:700;font-variant-numeric:tabular-nums;color:var(--accent)}
.card-txt{font-size:12px;line-height:1.65;color:#3a4861}

/* landing / 整合工作台 */
.land{height:100%;display:flex;flex-direction:column;background:var(--bg)}
.land-top{height:56px;flex:0 0 56px;background:#fff;border-bottom:1px solid var(--line);
  display:flex;align-items:center;gap:14px;padding:0 20px}
.land-body{flex:1;display:flex;min-height:0}
.land-nav{flex:0 0 254px;width:254px;background:#fff;border-right:1px solid var(--line);
  padding:14px 12px;overflow-y:auto}
.land-stage{flex:1;min-width:0;position:relative;overflow:hidden}
.land-stage>.view-slot{position:absolute;inset:0;display:none}
.land-stage>.view-slot.on{display:block}
.nav-item{width:100%;display:flex;align-items:center;gap:11px;text-align:left;padding:10px 11px;
  border:1px solid transparent;border-radius:9px;background:transparent;margin-bottom:6px;transition:.15s}
.nav-item:hover{background:#f6f9ff}
.nav-item.on{background:var(--soft);border-color:var(--line);box-shadow:inset 3px 0 0 var(--accent)}
.nav-item .ni-icon{width:34px;height:34px;border-radius:9px;display:grid;place-items:center;
  color:#fff;flex:0 0 34px}
.nav-item .ni-icon svg{width:18px;height:18px}
.nav-item .ni-t{font-size:13px;font-weight:600;line-height:1.3}
.nav-item .ni-s{font-size:10.5px;color:var(--muted);line-height:1.4;margin-top:2px}
.nav-item .ni-num{margin-left:auto;font-size:10px;color:var(--faint);font-variant-numeric:tabular-nums}
.flowline{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:12px;border:1px solid var(--line);
  border-radius:9px;background:#fbfcff;margin-top:10px}
.flowline .fnode{font-size:10.5px;border-radius:5px;padding:4px 7px;background:#fff;border:1px solid var(--line)}
.flowline .farr{color:var(--faint);font-size:11px}

/* ---------- 空间 / 资产上下文栏 ---------- */
.ctxbar{height:42px;flex:0 0 42px;display:flex;align-items:center;gap:8px;padding:0 12px;
  background:var(--surface);border-bottom:1px solid var(--line);position:relative;z-index:4}
.ctx-kind{display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:600;color:var(--accent);
  background:var(--soft);border-radius:5px;padding:4px 7px;white-space:nowrap;flex:0 0 auto}
.ctx-kind svg{width:12px;height:12px}
.ctx-path{display:flex;align-items:center;gap:5px;min-width:0}
.ctx-sel{height:26px;max-width:210px;border:1px solid var(--line);border-radius:6px;background:#fff;
  padding:0 22px 0 8px;font-size:12px;outline:none;appearance:none;cursor:pointer;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 10 10'><path d='M2 4l3 3 3-3' fill='none' stroke='%236b7a91' stroke-width='1.4'/></svg>");
  background-repeat:no-repeat;background-position:right 7px center}
.ctx-sel[data-ctx-asset]{font-weight:600;border-color:#cbd8ea;min-width:170px}
.ctx-sel:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--soft)}
.ctx-slash{color:var(--faint);font-size:12px}
.ctx-badge{font-size:10px;border-radius:4px;padding:2px 6px;background:#f1f4f9;color:var(--muted);white-space:nowrap}
.ctx-meta{font-size:10.5px;color:var(--faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.ctx-acts{display:flex;gap:5px;margin-left:auto;flex:0 0 auto}
.ctx-empty{flex:1;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px;
  color:var(--faint);font-size:13px;text-align:center;padding:40px 20px;line-height:1.8}
.ctx-empty .ce-mark{width:44px;height:44px;border-radius:12px;display:grid;place-items:center;
  background:var(--soft);color:var(--accent)}
.ctx-empty .ce-mark svg{width:22px;height:22px}
/* ---------- 工作台内空间编辑弹窗 ---------- */
.sp-mask{position:fixed;inset:0;background:rgba(18,28,46,.46);display:grid;place-items:center;
  z-index:9999;padding:18px}
.sp-modal{width:min(480px,96vw);background:#fff;border-radius:10px;box-shadow:0 18px 48px rgba(20,30,50,.26);overflow:hidden}
.sp-h{display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--line2);font-size:14px}
.sp-h .grow{flex:1}
.sp-b{padding:15px 16px;display:flex;flex-direction:column;gap:12px}
.sp-b .field label{font-size:11.5px;font-weight:600;color:var(--muted)}
.sp-b textarea{min-height:62px;resize:vertical;line-height:1.6}
.sp-colors{display:flex;gap:7px;margin-top:7px}
.sp-sw{width:25px;height:25px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px var(--line);
  cursor:pointer;transition:transform .12s}
.sp-sw:hover{transform:scale(1.12)}
.sp-sw.on{box-shadow:0 0 0 2px #fff,0 0 0 4px currentColor}
.sp-f{padding:11px 16px;border-top:1px solid var(--line2);display:flex;gap:7px;align-items:center;background:#fcfdff}
.sp-f .grow{flex:1}
.sp-tip{font-size:10.5px;color:var(--faint);line-height:1.6}
`;

  var HUB_CSS = `
/* ---------- 空间与资产管理中心 ---------- */
.hub{height:100%;min-height:620px;display:flex;flex-direction:column;background:var(--bg);overflow:hidden;--accent:#4338ca;--soft:#eef0ff}
.hub-body{flex:1;display:flex;min-height:0}
.hub-left{flex:0 0 252px;width:252px;background:var(--surface);border-right:1px solid var(--line);overflow-y:auto;display:flex;flex-direction:column}
.hub-main{flex:1;min-width:0;display:flex;flex-direction:column;overflow:hidden}
.hub-right{flex:0 0 318px;width:318px;background:var(--surface);border-left:1px solid var(--line);overflow-y:auto;display:flex;flex-direction:column}
.hub-space{position:relative;display:flex;gap:9px;align-items:flex-start;padding:10px 12px;margin:0 8px 4px;border:1px solid transparent;
  border-radius:8px;cursor:pointer}
.hub-space:hover{background:#f8faff}
.hub-space.on{background:var(--soft);border-color:#d7dcff}
.hub-space .hs-dot{width:9px;height:9px;border-radius:50%;margin-top:5px;flex:0 0 9px}
.hub-space .hs-t{font-size:12.5px;font-weight:600;display:flex;align-items:center;gap:5px}
.hub-space .hs-s{font-size:10.5px;color:var(--faint);margin-top:2px;line-height:1.55}
.hub-space .hs-n{font-size:10px;color:var(--muted);margin-top:5px;display:flex;gap:9px}
.hub-space .hs-x{position:absolute;right:6px;top:6px;display:none;gap:2px}
.hub-space:hover .hs-x,.hub-space.on .hs-x{display:flex}
.hub-space .hs-x button{width:20px;height:20px;border:0;background:#fff;border-radius:5px;color:var(--muted);padding:0;display:grid;place-items:center}
.hub-space .hs-x button:hover{color:var(--accent);background:var(--soft)}
.hub-space .hs-x svg{width:11px;height:11px}
.hub-hero{padding:18px 22px 14px;background:linear-gradient(135deg,#fff 40%,#f7f8ff);border-bottom:1px solid var(--line)}
.hub-crumb{font-size:11px;color:var(--faint);margin-bottom:10px}
.hub-crumb b{color:var(--text)}
.hub-hero-top{display:flex;align-items:flex-start;gap:12px}
.hub-hero-mark{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;color:#fff;flex:0 0 38px}
.hub-hero-mark svg{width:20px;height:20px}
.hub-hero h2{margin:0;font-size:18px;letter-spacing:.2px}
.hub-hero p{margin:3px 0 0;font-size:11.5px;color:var(--muted)}
.hub-hero .hub-h-actions{margin-left:auto;display:flex;gap:6px}
.hub-stats{display:flex;gap:22px;margin-top:14px}
.hub-stat{display:flex;flex-direction:column;gap:1px}
.hub-stat b{font-size:17px;line-height:1.1}
.hub-stat span{font-size:10px;color:var(--faint)}
.hub-bar{height:40px;flex:0 0 40px;display:flex;align-items:center;gap:8px;padding:0 20px;background:var(--surface);border-bottom:1px solid var(--line)}
.hub-tabs{display:flex;gap:3px}
.hub-tab{height:27px;padding:0 11px;border:0;background:transparent;border-radius:6px;font-size:11.5px;color:var(--muted)}
.hub-tab.on{background:var(--soft);color:var(--accent);font-weight:600}
.hub-grid{flex:1;overflow-y:auto;padding:16px 20px 26px;display:grid;grid-template-columns:repeat(auto-fill,minmax(292px,1fr));gap:13px;align-content:start}
.hub-card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px;position:relative}
.hub-card:hover{border-color:#cbd4ea;box-shadow:0 3px 14px rgba(20,40,80,.08)}
.hub-card.on{border-color:var(--accent);box-shadow:0 0 0 2px var(--soft)}
.hub-card-top{display:flex;align-items:flex-start;gap:10px}
.hub-card-mark{width:31px;height:31px;border-radius:8px;display:grid;place-items:center;flex:0 0 31px}
.hub-card-mark svg{width:16px;height:16px}
.hub-card-tt{min-width:0;flex:1}
.hub-card-tt b{font-size:13px;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hub-card-tt span{font-size:10.5px;color:var(--faint);display:block;margin-top:2px}
.hub-card-desc{font-size:11px;color:var(--muted);line-height:1.65;min-height:36px}
.hub-card-meta{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.hub-card-ops{display:flex;gap:5px;border-top:1px solid var(--line2);padding-top:10px;margin-top:auto}
.hub-card-ops .btn{flex:1}
.hub-card-ops .btn.icon{flex:0 0 29px}
.hub-empty{grid-column:1/-1;border:1px dashed #cbd5e3;border-radius:10px;background:#fff;padding:46px 20px;text-align:center;color:var(--muted)}
.hub-empty svg{width:28px;height:28px;color:var(--faint)}
.hub-empty b{display:block;color:var(--text);margin:8px 0 3px;font-size:13px}
.hub-field{display:flex;flex-direction:column;gap:4px;margin-bottom:9px}
.hub-field label{font-size:10.5px;color:var(--muted)}
.hub-input,.hub-select,.hub-textarea{width:100%;border:1px solid var(--line);border-radius:6px;background:#fff;padding:6px 8px;font-size:12px;outline:none}
.hub-input:focus,.hub-select:focus,.hub-textarea:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--soft)}
.hub-textarea{resize:vertical;min-height:52px;line-height:1.6}
.hub-swatches{display:flex;gap:6px}
.hub-swatch{width:20px;height:20px;border-radius:50%;border:2px solid transparent;cursor:pointer}
.hub-swatch.on{border-color:var(--text);box-shadow:0 0 0 2px #fff inset}
.hub-kv{display:grid;grid-template-columns:78px 1fr;gap:5px 8px;font-size:11px;line-height:1.6}
.hub-kv span:nth-child(odd){color:var(--faint)}
.hub-log{padding:2px 12px 12px;font-size:10.5px;color:var(--muted);line-height:1.9}
.hub-log div{border-bottom:1px dashed var(--line2);padding:3px 0}
.hub-log time{color:var(--faint);font-family:ui-monospace,Menlo,monospace;margin-right:5px}
.hub-guide{margin:8px 12px 12px;border:1px solid #e7e2ff;background:#faf9ff;border-radius:8px;padding:10px 11px;font-size:10.5px;color:#5b4bc4;line-height:1.8}
.hub-guide b{display:block;color:#4338ca;font-size:11.5px;margin-bottom:3px}
.hub-mask{position:fixed;inset:0;background:rgba(16,26,45,.42);display:grid;place-items:center;z-index:50}
.hub-modal{width:470px;max-width:calc(100vw - 32px);background:#fff;border-radius:12px;box-shadow:0 20px 60px rgba(10,20,50,.24);overflow:hidden}
.hub-modal-h{height:46px;display:flex;align-items:center;padding:0 16px;border-bottom:1px solid var(--line);font-weight:600;font-size:13px}
.hub-modal-h button{margin-left:auto;border:0;background:transparent;font-size:18px;color:var(--faint);line-height:1}
.hub-modal-b{padding:16px;max-height:60vh;overflow:auto}
.hub-modal-f{display:flex;justify-content:flex-end;gap:7px;padding:12px 16px;background:#f8fafc;border-top:1px solid var(--line)}
.hub-typepick{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px}
.hub-typebtn{border:1px solid var(--line);border-radius:8px;background:#fff;padding:10px 6px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:5px;font-size:11px;color:var(--muted)}
.hub-typebtn svg{width:19px;height:19px}
.hub-typebtn.on{border-color:var(--accent);background:var(--soft);color:var(--accent);font-weight:600}
`;
CSS += HUB_CSS;

  var ICONS = {
    ocr: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 8V5a1 1 0 011-1h3M16 4h3a1 1 0 011 1v3M20 16v3a1 1 0 01-1 1h-3M8 20H5a1 1 0 01-1-1v-3"/><path d="M7 12h10M9 9v6M15 9v6"/></svg>',
    kb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M5 4.5A1.5 1.5 0 016.5 3H19a1 1 0 011 1v15.5"/><path d="M6.5 17H20v3H6.5A1.5 1.5 0 015 18.5v-14"/><path d="M9 7.5h7M9 11h5"/><path d="M16.5 3v6l2-1.6 2 1.6V3"/></svg>',
    rag: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><ellipse cx="12" cy="5.5" rx="7.5" ry="3"/><path d="M4.5 5.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6M4.5 11.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/></svg>',
    kg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M7 7.5L12 4.5l5.5 4M7 7.5l-3 8M7 7.5l10.5 9M17.5 11.5L21 15.5"/><circle cx="12" cy="4.5" r="2" fill="currentColor" stroke="none"/><circle cx="7" cy="7.5" r="2.3" fill="currentColor" stroke="none"/><circle cx="4" cy="15.5" r="2" fill="currentColor" stroke="none"/><circle cx="17.5" cy="11.5" r="2" fill="currentColor" stroke="none"/><circle cx="21" cy="15.5" r="1.7" fill="currentColor" stroke="none"/><circle cx="17.5" cy="16.5" r="2.4" fill="currentColor" stroke="none"/></svg>',
    onto: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="8.5" y="16" width="7" height="5" rx="1.5"/><path d="M6.5 8v3h11V8M12 11v5M8.5 18.5h7"/></svg>',
    plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>',
    play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5l11 7-11 7z"/></svg>',
    download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v3h16v-3"/></svg>',
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 00-2-2H6a2 2 0 00-2 2v8a2 2 0 002 2h2"/></svg>',
    layers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 3l9 5-9 5-9-5 9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/></svg>',
    manage: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
    edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 20h4l11-11-4-4L4 16v4zM14 6l4 4"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/></svg>',
    arrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M5 12h13m-5-5l5 5-5 5"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 12.5l4.5 4.5L19 7"/></svg>',
    back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M19 12H6m5-5l-5 5 5 5"/></svg>'
  };

  /* 三套彼此独立的工作空间：KB / 本体 / 图谱各管各的空间与资产。
     group → KB 文档分组；variant → 本体 / 图谱的数据变体编号。 */
  var SPACE_SETS = {
    kb: [
      { id: 'kb0', name: '睡眠健康资料空间', desc: '评估问卷 · 作息科普 · 服务规范', color: '#db2777',
        kb: [
          { name: '睡眠健康知识库', desc: '评估问卷 / 作息科普 / 服务规范', meta: '8 篇 · v3 · 已发布', group: 0, owner: '我', state: '已发布', tags: ['睡眠', '问卷'] },
          { name: '服务合规与边界', desc: '合规须知 / 话术 / 回访记录', meta: '5 篇 · v2 · 更新中', group: 2, owner: '我', state: '更新中', tags: ['合规'] }
        ] },
      { id: 'kb1', name: '产品文档空间', desc: '药浴产品 · 成分规格 · 供应链', color: '#2563eb',
        kb: [
          { name: '药浴包手册', desc: '成分 / 规格 / 使用指南', meta: '5 篇 · v5 · 已发布', group: 1, owner: '我', state: '已发布', tags: ['产品'] },
          { name: '供应链与质检', desc: '批次 / 贮存 / 质检记录', meta: '5 篇 · v1 · 草稿', group: 3, owner: '我', state: '草稿', tags: ['供应链'] }
        ] },
      { id: 'kb2', name: '客服资料空间', desc: 'FAQ · 话术 · 回访 · 工单', color: '#0d9488',
        kb: [
          { name: '客服 FAQ 与话术', desc: '问答对 / 话术 / 回访记录', meta: '5 篇 · v6 · 已发布', group: 4, owner: '我', state: '已发布', tags: ['客服'] },
          { name: '历史工单归档', desc: '工单 / 聊天归档 / 敏感脱敏', meta: '5 篇 · v1 · 受限', group: 5, owner: '我', state: '受限', tags: ['归档'] }
        ] }
    ],
    onto: [
      { id: 'on0', name: '睡眠健康建模空间', desc: '服务本体 · 问卷本体 · OWL 2 DL', color: '#ea580c',
        onto: [
          { name: '睡眠健康本体', file: 'sleep-service.owl', ver: 'v3.2', meta: '15 类 · 4 规则 · 已发布', variant: 0, owner: '我', state: '已发布', tags: ['OWL'] },
          { name: '评估问卷本体', file: 'assessment.owl', ver: 'v1.5', meta: '9 类 · 2 规则 · 测试中', variant: 1, owner: '我', state: '测试中', tags: ['问卷'] }
        ] },
      { id: 'on1', name: '产品建模空间', desc: '药浴产品概念模型与规则', color: '#c2620b',
        onto: [
          { name: '药浴产品本体', file: 'product.owl', ver: 'v1.4', meta: '11 类 · 3 规则 · 已发布', variant: 2, owner: '我', state: '已发布', tags: ['产品'] }
        ] },
      { id: 'on2', name: '客服建模空间', desc: '话术本体 · 意图与本体的映射', color: '#b45309',
        onto: [
          { name: '客服话术本体', file: 'service-dialog.owl', ver: 'v2.0', meta: '8 类 · 5 规则 · 测试中', variant: 3, owner: '我', state: '测试中', tags: ['客服'] }
        ] }
    ],
    kg: [
      { id: 'kg0', name: '睡眠健康图谱空间', desc: '实体 · 关系 · 方案路径', color: '#0d9488',
        kg: [
          { name: '睡眠健康图谱', meta: '19 节点 · 28 关系 · NebulaGraph', variant: 0, owner: '我', state: '已发布', tags: ['健康'] },
          { name: '客户与方案图谱', meta: '12 节点 · 17 关系 · 生产', variant: 1, owner: '我', state: '已发布', tags: ['客户'] }
        ] },
      { id: 'kg1', name: '产品图谱空间', desc: '成分 · 功效 · 供应链关系', color: '#0f766e',
        kg: [
          { name: '成分关系图谱', meta: '16 节点 · 21 关系 · 生产', variant: 2, owner: '我', state: '已发布', tags: ['成分'] }
        ] },
      { id: 'kg2', name: '客服图谱空间', desc: '问答对 · 意图 · 话术实例', color: '#14b8a6',
        kg: [
          { name: '问答知识图谱', meta: '14 节点 · 19 关系 · 测试', variant: 3, owner: '我', state: '测试中', tags: ['问答'] }
        ] }
    ]
  };

  function spacesOf(type) { return SPACE_SETS[type] || SPACE_SETS.kb; }
  function assetsOf(si, type) {
    var sp = spacesOf(type)[si];
    return sp && sp[type] ? sp[type] : [];
  }
  function assetOf(si, type, ai) { return assetsOf(si, type)[ai] || null; }

  function clonePlain(o) {
    if (o == null || typeof o !== 'object') return o;
    if (Object.prototype.toString.call(o) === '[object Date]') return new Date(o.getTime());
    var out = Array.isArray(o) ? [] : {};
    for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) out[k] = clonePlain(o[k]);
    return out;
  }

  var ctxStores = {};
  function ctxKey(type, si, ai) { return type + '|' + si + '|' + ai; }
  function ctxSave(type, si, ai, st) {
    var c = {};
    for (var k in st) if (Object.prototype.hasOwnProperty.call(st, k) && k !== 'stores') c[k] = clonePlain(st[k]);
    ctxStores[ctxKey(type, si, ai)] = c;
  }
  function ctxLoad(type, si, ai, st) {
    var c = ctxStores[ctxKey(type, si, ai)];
    if (!c) return false;
    for (var k in c) st[k] = clonePlain(c[k]);
    return true;
  }
  function ctxClear(type) {
    Object.keys(ctxStores).forEach(function (k) { if (k.indexOf(type + '|') === 0) delete ctxStores[k]; });
  }

  /* ---------- 空间 / 资产持久化与 CRUD ---------- */
  var STORE_KEY = 'uiwb.spaces.v2';
  function persistSpaces() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(SPACE_SETS)); } catch (e) { /* file:// 下可能被禁用 */ }
  }
  function restoreSpaces() {
    try {
      var raw = localStorage.getItem(STORE_KEY);
      if (!raw) return false;
      var data = JSON.parse(raw);
      if (!data || !Array.isArray(data.kb) || !Array.isArray(data.onto) || !Array.isArray(data.kg)) return false;
      Object.keys(SPACE_SETS).forEach(function (k) {
        var arr = data[k];
        if (!Array.isArray(arr)) return;
        for (var i = 0; i < arr.length; i++) {
          if (!arr[i] || !arr[i].name || !Array.isArray(arr[i][k])) return;
        }
        SPACE_SETS[k] = arr;
      });
      return true;
    } catch (e) { return false; }
  }
  restoreSpaces();

  function newAsset(type, name, desc, source) {
    var used = {}, groups = {};
    spacesOf(type).forEach(function (s) {
      (s[type] || []).forEach(function (a) {
        if (a.variant != null) used[a.variant] = 1;
        if (a.group != null) groups[a.group] = 1;
      });
    });
    var v = 0; while (used[v]) v++;
    if (type === 'kb') {
      var g = 0; while (groups[g]) g++;
      return { name: name, desc: desc || '', meta: '0 篇 · v1 · 草稿', group: g % 6, owner: '我', state: '草稿', tags: [] };
    }
    if (type === 'onto') {
      var slug = source || ('ontology-' + (v + 1));
      return { name: name, file: slug + '.owl', ver: 'v1.0', meta: '0 类 · 0 规则 · 草稿', variant: v,
        owner: '我', state: '草稿', tags: [] };
    }
    return { name: name, meta: '0 节点 · 0 关系 · 草稿', variant: v,
      owner: '我', state: '草稿', tags: [] };
  }
  function addSpace(type, name, desc, color) {
    var arr = spacesOf(type);
    var s = { id: type + Date.now(), name: name, desc: desc || '', color: color || '#4338ca' };
    s[type] = [];
    arr.push(s); persistSpaces(); return arr.length - 1;
  }
  function renameSpace(type, si, name, desc, color) {
    var s = spacesOf(type)[si]; if (!s) return false;
    s.name = name; if (desc != null) s.desc = desc; if (color) s.color = color;
    persistSpaces(); return true;
  }
  function removeSpace(type, si) {
    var arr = spacesOf(type);
    if (!arr[si] || arr.length <= 1) return false;
    arr.splice(si, 1); ctxClear(type); persistSpaces(); return true;
  }
  function addAsset(si, type, name, desc, extra) {
    var s = spacesOf(type)[si]; if (!s || !s[type]) return -1;
    var a = newAsset(type, name, desc);
    if (type === 'onto' && extra) a.file = String(extra).replace(/\.owl$/i, '') + '.owl';
    s[type].push(a); persistSpaces(); return s[type].length - 1;
  }
  function duplicateAsset(si, type, ai) {
    var s = spacesOf(type)[si], a = s && s[type] && s[type][ai]; if (!a) return -1;
    var c = clonePlain(a); c.name = a.name + ' 副本';
    if (c.state) c.state = '草稿';
    s[type].push(c); persistSpaces(); return s[type].length - 1;
  }
  function renameAsset(si, type, ai, patch) {
    var a = assetOf(si, type, ai); if (!a) return false;
    if (patch.name != null) a.name = patch.name;
    if (patch.desc != null) a.desc = patch.desc;
    if (patch.owner != null) a.owner = patch.owner;
    if (patch.state != null) a.state = patch.state;
    if (patch.ver != null) a.ver = patch.ver;
    if (patch.tags != null) a.tags = patch.tags;
    if (patch.meta != null) a.meta = patch.meta;
    persistSpaces(); return true;
  }
  function removeAsset(si, type, ai) {
    var s = spacesOf(type)[si]; if (!s || !s[type] || !s[type][ai]) return false;
    s[type].splice(ai, 1); ctxClear(type); persistSpaces(); return true;
  }
  function hubEntry(type, si, ai) {
    var files = { kb: 'kb.html', onto: 'ontology.html', kg: 'knowledge-graph.html' };
    var url = (files[type] || 'kb.html') + '?space=' + si + '&asset=' + ai;
    if (window.top && window.top !== window) window.top.location.href = url;
    else window.location.href = url;
  }
  function manageEntry(type, si, ai, act) {
    var url = 'hub.html?act=' + encodeURIComponent(act) + '&type=' + encodeURIComponent(type) + '&space=' + si + '&asset=' + ai;
    if (window.top && window.top !== window) window.top.location.href = url;
    else window.location.href = url;
  }
  function manageOrNavigate(type, si, ai, act) {
    if (document.getElementById('land-nav')) {
      window.dispatchEvent(new CustomEvent('uiwb:manage', {
        detail: { type: type, space: si, asset: ai, act: act }
      }));
    } else manageEntry(type, si, ai, act);
  }
  function initialContext(type) {
    try {
      var p = new URLSearchParams(location.search);
      if (!p.has('space')) return null;
      var si = parseInt(p.get('space'), 10), ai = parseInt(p.get('asset'), 10);
      if (isNaN(si) || si < 0 || si >= spacesOf(type).length) return null;
      var list = assetsOf(si, type);
      if (!list.length) return { space: si, asset: 0 };
      if (isNaN(ai) || ai < 0 || ai >= list.length) ai = 0;
      return { space: si, asset: ai };
    } catch (e) { return null; }
  }

  /* 上下文栏：空间 ▾ / 资产 ▾ + 资产元信息 + 管理动作 */
  function contextBar(type, si, ai, opts) {
    opts = opts || {};
    var list = assetsOf(si, type);
    var a = assetOf(si, type, ai);
    return '<div class="ctxbar">' +
      '<span class="ctx-kind">' + (opts.icon || '') + esc(opts.kind || '资产') + '</span>' +
      '<span class="ctx-path">' +
        '<select class="ctx-sel" data-ctx-space aria-label="工作空间">' +
          spacesOf(type).map(function (s, i) {
            return '<option value="' + i + '"' + (i === si ? ' selected' : '') + '>' + esc(s.name) + '</option>';
          }).join('') +
        '</select>' +
        '<span class="ctx-slash">/</span>' +
        '<select class="ctx-sel" data-ctx-asset aria-label="' + esc(opts.kind || '资产') + '">' +
          list.map(function (x, i) {
            return '<option value="' + i + '"' + (i === ai ? ' selected' : '') + '>' + esc(x.name) + '</option>';
          }).join('') +
        '</select>' +
      '</span>' +
      (a ? '<span class="ctx-badge">' + esc(a.ver || a.meta || '') + '</span>' : '') +
      '<span class="ctx-meta">' + esc((spacesOf(type)[si] || {}).desc || '') + (a && a.desc ? ' · ' + esc(a.desc) : '') + '</span>' +
      '<span class="ctx-acts">' +
        '<button class="btn sm" data-ctx-spaceact="new" data-ctx-type="' + esc(type) + '" title="在当前模块新增空间">+ 新增空间</button>' +
        '<button class="btn sm" data-ctx-spaceact="edit" data-ctx-type="' + esc(type) + '" title="编辑当前空间名称与描述">编辑空间</button>' +
        '<button class="btn sm" data-ctx-act="new" data-ctx-type="' + esc(type) + '">' + ICONS.plus + ' 新建' + esc(opts.kind || '资产') + '</button>' +
        '<button class="btn sm" data-ctx-act="rename" data-ctx-type="' + esc(type) + '">重命名</button>' +
        '<button class="btn sm" data-ctx-act="remove" data-ctx-type="' + esc(type) + '">删除</button>' +
      '</span>' +
    '</div>';
  }

  function emptyAsset(icon, kind, type, si) {
    return '<div class="ctx-empty"><div class="ce-mark">' + (icon || ICONS.plus) + '</div>' +
      '<div>当前空间「' + esc((spacesOf(type)[si] || {}).name || '') + '」下还没有' + esc(kind) + '<br>' +
      '点击上方「新建' + esc(kind) + '」创建后即可编辑与操作</div></div>';
  }

  /* 工作台内的空间新增 / 编辑弹窗（三个模块共用，数据各自隔离） */
  var SPACE_COLORS = ['#db2777', '#2563eb', '#0d9488', '#ea580c', '#7c3aed', '#4338ca'];
  var SPACE_KIND = { kb: '知识库空间', onto: '本体空间', kg: '图谱空间' };
  function spaceEditorMarkup(type, si, mode) {
    var arr = spacesOf(type), sp = mode === 'edit' ? arr[si] : null;
    var color = sp ? sp.color : SPACE_COLORS[arr.length % SPACE_COLORS.length];
    var name = sp ? sp.name : '', desc = sp ? sp.desc || '' : '';
    return '<div class="sp-mask" data-spmask data-spmode="' + mode + '" data-spsi="' + si + '">' +
      '<div class="sp-modal">' +
        '<div class="sp-h"><b>' + (mode === 'new' ? '新增' : '编辑') + '空间</b>' +
          '<span class="chip gray">' + esc(SPACE_KIND[type] || type) + '</span>' +
          '<span class="grow"></span><button class="btn sm ghost" data-spact="cancel">×</button></div>' +
        '<div class="sp-b">' +
          '<div class="field"><label>空间名称</label>' +
            '<input class="input" data-spfield="name" value="' + esc(name) + '" placeholder="如：睡眠健康资料空间"></div>' +
          '<div class="field"><label>标识色</label><div class="sp-colors">' +
            SPACE_COLORS.map(function (c) {
              return '<button class="sp-sw' + (c === color ? ' on' : '') + '" data-spcolor="' + c + '"' +
                ' style="background:' + c + ';color:' + c + '" aria-label="标识色"></button>';
            }).join('') +
            '<input type="hidden" data-spfield="color" value="' + esc(color) + '"></div></div>' +
          '<div class="field"><label>空间描述</label>' +
            '<textarea class="input" data-spfield="desc" placeholder="这个空间放什么内容">' + esc(desc) + '</textarea></div>' +
          '<div class="sp-tip">新增的空间只属于当前模块，不会出现在另外两个模块；编辑名称与描述后，工作台与资产管理中心同步更新。</div>' +
        '</div>' +
        '<div class="sp-f"><span class="grow"></span>' +
          '<button class="btn" data-spact="cancel">取消</button>' +
          '<button class="btn primary" data-spact="save">' + (mode === 'new' ? '创建空间' : '保存修改') + '</button>' +
        '</div>' +
      '</div></div>';
  }
  function bindSpaceEditor(root, opt) {
    delegate(root, 'click', '[data-spcolor]', function (e, t) {
      var mask = t.closest('[data-spmask]');
      if (!mask) return;
      $$(mask, '[data-spcolor]').forEach(function (x) { x.classList.toggle('on', x === t); });
      var hid = $(mask, '[data-spfield="color"]');
      if (hid) hid.value = t.getAttribute('data-spcolor');
    });
    delegate(root, 'click', '[data-spact="cancel"]', function () { opt.onClose(); });
    delegate(root, 'click', '[data-spmask]', function (e, t) {
      if (e.target === t) opt.onClose();
    });
    delegate(root, 'click', '[data-spact="save"]', function () {
      var box = $(root, opt.container); if (!box) return;
      var mask = $(box, '[data-spmask]'); if (!mask) return;
      var val = function (f) { var el = $(mask, '[data-spfield="' + f + '"]'); return el ? el.value : ''; };
      var name = String(val('name') || '').trim();
      if (!name) { toast('请填写空间名称'); return; }
      var desc = String(val('desc') || '').trim(), color = val('color') || '#4338ca';
      var mode = mask.getAttribute('data-spmode'), si = parseInt(mask.getAttribute('data-spsi'), 10);
      if (mode === 'new') {
        var n = addSpace(opt.type, name, desc, color);
        toast('已新增空间「' + name + '」');
        opt.onDone(n, mode);
      } else {
        renameSpace(opt.type, si, name, desc, color);
        toast('空间「' + name + '」已更新');
        opt.onDone(si, mode);
      }
    });
  }

  var registry = {};

  function injectCSS() {
    if (document.getElementById('uiwb-css')) return;
    var s = document.createElement('style');
    s.id = 'uiwb-css';
    s.textContent = CSS;
    document.head.appendChild(s);
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  // 容错：允许 $(root, sel) 与 $(sel, root) 两种写法
  function norm(root, sel) {
    if (typeof root === 'string' && sel && typeof sel.querySelector === 'function') {
      var tmp = root; root = sel; sel = tmp;
    }
    return [root, sel];
  }
  function $(root, sel) { var p = norm(root, sel); return p[0].querySelector(p[1]); }
  function $$(root, sel) { var p = norm(root, sel); return Array.prototype.slice.call(p[0].querySelectorAll(p[1])); }

  function bind(root, sel, evt, fn) {
    $$(root, sel).forEach(function (el) { el.addEventListener(evt, fn); });
  }
  function delegate(root, evt, sel, fn) {
    root.addEventListener(evt, function (e) {
      var t = e.target && e.target.closest && e.target.closest(sel);
      if (t && root.contains(t)) fn(e, t);
    });
  }

  var toastBox;
  function toast(msg, color) {
    if (!toastBox) {
      toastBox = document.createElement('div');
      toastBox.className = 'toast-wrap';
      document.body.appendChild(toastBox);
    }
    var d = document.createElement('div');
    d.className = 'toast';
    if (color) d.style.borderLeftColor = color;
    d.textContent = msg;
    toastBox.appendChild(d);
    setTimeout(function () {
      d.style.transition = '.25s'; d.style.opacity = '0'; d.style.transform = 'translateY(6px)';
      setTimeout(function () { d.remove(); }, 260);
    }, 2100);
  }

  function shell(key, o) {
    o = o || {};
    var def = registry[key] || {};
    return '<div class="wb" data-view="' + key + '" style="--accent:' + (o.accent || def.accent || '#2563eb') +
      ';--soft:' + (o.soft || def.soft || '#eaf1ff') + '">' +
      '<header class="wb-top">' +
        '<div class="wb-brand"><div class="wb-mark">' + (o.icon || def.icon || '') + '</div>' +
          '<div class="wb-brand-txt"><strong>' + (o.title || def.title || '') + '</strong>' +
          '<span>' + (o.subtitle || def.subtitle || '') + '</span></div></div>' +
        '<div class="wb-top-tools">' + (o.topTools || '') + '</div>' +
        '<div class="wb-top-actions">' + (o.topActions || '') + '</div>' +
      '</header>' +
      '<div class="wb-body">' +
        (o.left ? '<aside class="wb-left">' + o.left + '</aside>' : '') +
        '<main class="wb-main">' + (o.main || '') + '</main>' +
        (o.right ? '<aside class="wb-right">' + o.right + '</aside>' : '') +
      '</div>' +
      '<footer class="wb-status">' + (o.status || '') + '</footer>' +
    '</div>';
  }

  function panel(title, body, hint) {
    return '<section class="panel"><div class="panel-h">' + title +
      (hint ? '<span class="hint">' + hint + '</span>' : '') + '</div>' +
      (body ? '<div class="panel-b">' + body + '</div>' : '') + '</section>';
  }

  function render(key, root) {
    injectCSS();
    var def = registry[key];
    if (!def) throw new Error('未注册的视图: ' + key);
    root.innerHTML = def.html();
    if (def.mount) def.mount(root);
    return def;
  }

  window.UIWB = {
    ICONS: ICONS, CSS: CSS, esc: esc, $: $, $$: $$, bind: bind, delegate: delegate,
    spaceSets: SPACE_SETS, spacesOf: spacesOf, assetsOf: assetsOf, assetOf: assetOf,
    contextBar: contextBar, emptyAsset: emptyAsset,
    spaceEditorMarkup: spaceEditorMarkup, bindSpaceEditor: bindSpaceEditor,
    ctxSave: ctxSave, ctxLoad: ctxLoad, ctxClear: ctxClear, clonePlain: clonePlain,
    addSpace: addSpace, renameSpace: renameSpace, removeSpace: removeSpace,
    addAsset: addAsset, duplicateAsset: duplicateAsset, renameAsset: renameAsset, removeAsset: removeAsset,
    persistSpaces: persistSpaces, initialContext: initialContext, hubEntry: hubEntry, manageEntry: manageEntry,
    manageOrNavigate: manageOrNavigate,
    toast: toast, shell: shell, panel: panel, render: render, injectCSS: injectCSS,
    register: function (key, def) { def.key = key; registry[key] = def; },
    meta: function (key) { return registry[key]; },
    keys: function () { return Object.keys(registry); },
    onShow: function (key, root) { var d = registry[key]; if (d && d.onShow) d.onShow(root); }
  };
})();
