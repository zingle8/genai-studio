/* OCR 视图 — 参考 Umi-OCR / PaddleOCR / MinerU / TextIn 的界面范式
   范式：左侧功能标签 + 任务队列｜中间图像预览 + 文本框叠加｜右侧可编辑结果 + 置信度 + 导出设置 */
(function () {
  'use strict';
  var W = window.UIWB, esc = W.esc;

  var STYLE = '<style>' +
    '.ocr-stage{align-items:flex-start;justify-content:center;overflow:auto!important;padding:22px}' +
    '.ocr-zoom{flex:0 0 auto;transition:transform .18s;transform-origin:top center}' +
    '.ocr-zoom svg{width:560px!important;height:740px!important;box-shadow:0 8px 30px rgba(20,40,80,.16);border-radius:3px}' +
    '.ocr-txt{font-family:"PingFang SC","Microsoft YaHei",sans-serif;fill:#2b3648;pointer-events:none}' +
    '.ocr-box{fill:rgba(37,99,235,.045);stroke:#2563eb;stroke-width:1.1;rx:3;transition:.12s}' +
    '.ocr-g:hover .ocr-box{fill:rgba(37,99,235,.16);stroke-width:1.7}' +
    '.ocr-g.on .ocr-box{fill:rgba(37,99,235,.20);stroke:#1d4ed8;stroke-width:2}' +
    '.ocr-tag{fill:#2563eb}' +
    '.ocr-g.on .ocr-tag{fill:#1d4ed8}' +
    '.ocr-tag-t{fill:#fff;font-size:10px;font-weight:700;font-family:ui-monospace,monospace}' +
    '.ocr-ignore{fill:rgba(220,38,38,.045);stroke:#dc2626;stroke-width:1.3;stroke-dasharray:6 4}' +
    '.ocr-wm{fill:#9aa7b8;font-size:12px;letter-spacing:2px}' +
    '.ocr-prog{height:3px;background:#e8eef7;border-radius:3px;overflow:hidden;margin-top:8px}' +
    '.ocr-prog i{display:block;height:100%;width:0;background:var(--accent);transition:width .12s linear}' +
    '.ocr-blockcard{border:1px solid var(--line);border-radius:7px;padding:8px 9px;margin-bottom:7px;cursor:pointer;transition:.14s;background:#fff}' +
    '.ocr-blockcard:hover{border-color:#bcd0ec}' +
    '.ocr-blockcard.on{border-color:var(--accent);box-shadow:0 0 0 2px var(--soft)}' +
    '.ocr-blockcard .txt{font-size:12px;line-height:1.6;outline:none;border-radius:3px;padding:1px 2px;margin:5px 0}' +
    '.ocr-blockcard .txt:focus{background:#f5f9ff;box-shadow:0 0 0 1px #bcd0ec}' +
    '.ocr-layout-row{display:flex;gap:9px;padding:7px 10px;border-bottom:1px solid var(--line2);font-size:11.5px;align-items:center;cursor:pointer}' +
    '.ocr-layout-row:hover{background:#f8fbff}' +
    '</style>';

  // x,y,w,h 均为 560×740 viewBox 坐标；一份数据同时驱动 SVG 框与右侧结果列表，保证联动一致
  var BLOCKS = [
    { id: 1,  type: 'title',   label: '标题',   x: 70, y: 66,  w: 420, h: 34, size: 20, bold: 1, conf: 0.99, text: '睡眠健康生活方式评估问卷' },
    { id: 2,  type: 'meta',    label: '页眉',   x: 70, y: 108, w: 420, h: 20, size: 12, conf: 0.98, text: '编号 SL-2026-0118   ·   扫描件  ·  第 1 / 4 页' },
    { id: 3,  type: 'section', label: '小节',   x: 70, y: 146, w: 420, h: 26, size: 15, bold: 1, conf: 0.99, text: '一、基本信息' },
    { id: 4,  type: 'para',    label: '正文',   x: 70, y: 178, w: 420, h: 22, size: 13, conf: 0.97, text: '姓名：张××      性别：女      年龄：34' },
    { id: 5,  type: 'para',    label: '正文',   x: 70, y: 206, w: 420, h: 22, size: 13, conf: 0.96, text: '联系方式：138****6621      填写日期：2026-11-20' },
    { id: 6,  type: 'section', label: '小节',   x: 70, y: 246, w: 420, h: 26, size: 15, bold: 1, conf: 0.99, text: '二、睡眠作息' },
    { id: 7,  type: 'para',    label: '正文',   x: 70, y: 278, w: 420, h: 22, size: 13, conf: 0.94, text: '近两周平均入睡时间 23:40，夜间醒来 1–2 次，' },
    { id: 8,  type: 'para',    label: '正文',   x: 70, y: 306, w: 420, h: 22, size: 13, conf: 0.98, text: '晨起时间 07:10，日间困倦程度自评 6 / 10。' },
    { id: 9,  type: 'table',   label: '表格',   x: 70, y: 346, w: 420, h: 28, size: 12.5, bold: 1, conf: 0.95, text: '项目                 选项                     记录' },
    { id: 10, type: 'table',   label: '表格',   x: 70, y: 378, w: 420, h: 28, size: 12.5, conf: 0.91, text: '入睡前习惯      泡脚 / 阅读 / 手机        泡脚' },
    { id: 11, type: 'section', label: '小节',   x: 70, y: 428, w: 420, h: 26, size: 15, bold: 1, conf: 0.99, text: '三、生活方式与适配性说明' },
    { id: 12, type: 'para',    label: '正文',   x: 70, y: 460, w: 420, h: 22, size: 13, conf: 0.97, text: '本问卷用于评估生活方式与服务适配性，不构成' },
    { id: 13, type: 'para',    label: '正文',   x: 70, y: 488, w: 420, h: 22, size: 13, conf: 0.96, text: '医学诊断或治疗建议，请按实际感受填写。' },
    { id: 14, type: 'formula', label: '公式',  x: 70, y: 532, w: 420, h: 28, size: 14, mono: 1, conf: 0.88, text: 'SR = Σ ( wᵢ · sᵢ ) / n     ( 加权适配指数 )' },
    { id: 15, type: 'note',    label: '脚注',   x: 70, y: 578, w: 420, h: 22, size: 12, conf: 0.93, text: '备注：孕期、经期等特殊生理状态请在专项模块填写。' }
  ];

  var DOCS = [
    { name: '问卷_第01页.png', size: '1.8 MB · 2480×3508', state: 'done',  blocks: 15 },
    { name: '服务说明_scan.pdf', size: '3.2 MB · 4 页',     state: 'done',  blocks: 62 },
    { name: '回访记录_03.jpg', size: '920 KB · 1600×1200', state: 'run',   blocks: 0 },
    { name: '手写备注_04.png', size: '640 KB · 1200×900',  state: 'wait',  blocks: 0 }
  ];

  var TYPE_COLOR = { title: '', section: '', para: 'gray', table: 'green', formula: 'orange', meta: 'gray', note: 'gray' };

  function stateOf(root) {
    var s = root._ocr;
    if (!s) {
      s = root._ocr = { doc: 0, zoom: 1, boxes: true, ignore: true, sel: 1, tab: 'overlay', mode: 'batch', scheme: 'multi', fmt: 'md', running: false };
    }
    return s;
  }

  function svgMarkup(st) {
    var paper = '<rect x="0" y="0" width="560" height="740" fill="#fff"/>' +
      '<rect x="40" y="24" width="480" height="692" fill="#fff" stroke="#e6eaf0"/>' +
      '<line x1="70" y1="126" x2="490" y2="126" stroke="#e8edf4" stroke-width="1"/>' +
      '<line x1="70" y1="336" x2="490" y2="336" stroke="#f0f3f8" stroke-width="1"/>' +
      '<line x1="70" y1="340" x2="490" y2="340" stroke="#dfe6ef" stroke-width="1"/>' +
      '<line x1="70" y1="410" x2="490" y2="410" stroke="#dfe6ef" stroke-width="1"/>' +
      '<text x="70" y="694" class="ocr-wm">INTERNAL USE ONLY · CONFIDENTIAL</text>';

    var texts = BLOCKS.map(function (b) {
      return '<text x="' + (b.x + 4) + '" y="' + (b.y + b.h * 0.72) + '" class="ocr-txt" ' +
        'font-size="' + b.size + '"' + (b.bold ? ' font-weight="700"' : '') +
        (b.mono ? ' font-family="ui-monospace,Menlo,monospace"' : '') +
        '>' + esc(b.text) + '</text>';
    }).join('');

    var boxes = st.boxes ? BLOCKS.map(function (b) {
      var on = st.sel === b.id ? ' on' : '';
      return '<g class="ocr-g' + on + '" data-block="' + b.id + '" style="cursor:pointer">' +
        '<rect class="ocr-box" x="' + b.x + '" y="' + b.y + '" width="' + b.w + '" height="' + b.h + '"/>' +
        '<rect class="ocr-tag" x="' + (b.x - 1) + '" y="' + (b.y - 13) + '" width="17" height="13" rx="2"/>' +
        '<text class="ocr-tag-t" x="' + (b.x + 2) + '" y="' + (b.y - 3) + '">' + b.id + '</text>' +
        '</g>';
    }).join('') : '';

    var ignore = st.ignore ? '<rect class="ocr-ignore" x="64" y="674" width="432" height="30" rx="3"/>' +
      '<text x="70" y="664" font-size="10" fill="#dc2626">忽略区域 · 页脚水印（识别时自动剔除）</text>' : '';

    return '<svg viewBox="0 0 560 740" xmlns="http://www.w3.org/2000/svg">' + paper + texts + ignore + boxes + '</svg>';
  }

  function resultCards(st) {
    return BLOCKS.map(function (b) {
      var chip = TYPE_COLOR[b.type] || '';
      return '<div class="ocr-blockcard' + (st.sel === b.id ? ' on' : '') + '" data-block="' + b.id + '">' +
        '<div class="row gap4">' +
          '<span class="mono faint">#' + b.id + '</span>' +
          '<span class="chip ' + chip + '" style="height:18px;font-size:10px">' + b.label + '</span>' +
          '<span class="grow"></span>' +
          '<span class="mono" style="font-size:10.5px;color:' + (b.conf < .92 ? '#c2620b' : '#0f8a5f') + '">' + b.conf.toFixed(2) + '</span>' +
        '</div>' +
        '<div class="txt" contenteditable="true" spellcheck="false" data-edit="' + b.id + '">' + esc(b.text) + '</div>' +
        '<div class="bar"><i style="width:' + (b.conf * 100) + '%;background:' + (b.conf < .92 ? '#e59a3b' : '#2563eb') + '"></i></div>' +
        '</div>';
    }).join('');
  }

  function mainBody(st) {
    if (st.tab === 'overlay') {
      return '<div class="stage ocr-stage" id="ocr-stage">' +
        '<div class="stage-toolbar">' +
          '<div class="float-card"><span class="faint">当前文档</span><b>' + esc(DOCS[st.doc].name) + '</b>' +
            '<span class="chip gray">1 / 4 页</span></div>' +
          '<div class="sp"></div>' +
          '<div class="float-card gap4">' +
            '<button class="btn icon sm" data-act="zoom-out" title="缩小">−</button>' +
            '<span class="mono" id="ocr-zoomval" style="min-width:38px;text-align:center">' + Math.round(st.zoom * 100) + '%</span>' +
            '<button class="btn icon sm" data-act="zoom-in" title="放大">＋</button>' +
            '<button class="btn sm" data-act="zoom-fit">适应</button>' +
            '<button class="btn sm" data-act="toggle-boxes">' + (st.boxes ? '隐藏识别框' : '显示识别框') + '</button>' +
          '</div>' +
        '</div>' +
        '<div class="ocr-zoom" id="ocr-zoom" style="transform:scale(' + st.zoom + ')">' + svgMarkup(st) + '</div>' +
        '<div class="overlay-note"><b>原文 ↔ 识别框联动</b>：点击纸面上的编号框，右侧对应结果会高亮；点击右侧结果卡片，纸面框同步高亮。虚线红框为「忽略区域」，用于排除页眉页脚水印。</div>' +
      '</div>';
    }
    if (st.tab === 'layout') {
      return '<div class="scroll-y" style="background:#fff">' +
        '<div class="row pad" style="border-bottom:1px solid var(--line2)">' +
          '<b class="grow">版面结构与阅读顺序</b>' +
          '<span class="faint">排版方案：' + (st.scheme === 'multi' ? '多栏 · 按自然段换行' : st.scheme === 'code' ? '单栏 · 保留缩进' : '引擎原始输出') + '</span>' +
        '</div>' +
        BLOCKS.map(function (b, i) {
          return '<div class="ocr-layout-row" data-block="' + b.id + '">' +
            '<span class="mono faint" style="width:26px">' + String(i + 1).padStart(2, '0') + '</span>' +
            '<span class="chip ' + (TYPE_COLOR[b.type] || '') + '" style="width:52px;justify-content:center">' + b.label + '</span>' +
            '<span class="grow">' + esc(b.text) + '</span>' +
            '<span class="mono faint">x' + b.x + ' y' + b.y + '</span>' +
          '</div>';
        }).join('') +
      '</div>';
    }
    var plain = BLOCKS.map(function (b) { return b.text; }).join('\n');
    return '<div class="scroll-y pad" style="background:#fff"><div class="row" style="margin-bottom:10px">' +
      '<b class="grow">纯文本输出</b><span class="chip gray">txt</span>' +
      '<button class="btn sm" data-act="copy-plain">复制全文</button></div>' +
      '<pre class="code" id="ocr-plain" style="max-height:none">' + esc(plain) + '</pre></div>';
  }

  function rightBody(st) {
    if (st.rtab === 'json') {
      var obj = {
        engine: 'PaddleOCR', page: 1, width: 2480, height: 3508,
        layout_scheme: st.scheme, blocks: BLOCKS.slice(0, 3).map(function (b) {
          return { id: b.id, type: b.type, text: b.text, confidence: b.conf, bbox: [b.x, b.y, b.w, b.h] };
        })
      };
      return '<div class="row" style="margin-bottom:8px"><span class="chip gray">JSONL / 结构化输出</span>' +
        '<span class="grow"></span><button class="btn sm" data-act="copy-json">复制</button></div>' +
        '<pre class="code" id="ocr-json">' + esc(JSON.stringify(obj, null, 2)) + '</pre>' +
        '<div class="notice" style="margin-top:10px"><b>导出设置</b><br>格式决定下游消费方式：txt / md 给人工阅读，jsonl 给程序解析，csv 给表格，双层 PDF 保留原图 + 可搜索文本层。</div>';
    }
    return resultCards(st);
  }

  W.register('ocr', {
    name: 'OCR 文档识别',
    desc: '图像→文本 · 框选、置信度、版面还原',
    refs: 'Umi-OCR · PaddleOCR · MinerU · TextIn',
    accent: '#2563eb', soft: '#e8f0ff', icon: W.ICONS.ocr,
    title: 'TextLens · OCR 工作台',
    subtitle: '离线识别 / 版面还原 · 参考 Umi-OCR · PaddleOCR · MinerU',
    html: function () {
      var st = { zoom: 1, boxes: true, ignore: true, sel: 1, tab: 'overlay', rtab: 'text', doc: 0, mode: 'batch', scheme: 'multi', fmt: 'md', running: false };
      return STYLE + W.shell('ocr', {
        topTools:
          '<span class="faint">引擎</span><select class="select" style="width:118px" data-act="engine">' +
            '<option>PaddleOCR</option><option>RapidOCR</option><option>MinerU-DeepDoc</option></select>' +
          '<span class="faint">识别语言</span><select class="select" style="width:112px"><option>中英混合</option><option>简体中文</option><option>English</option></select>' +
          '<label class="switch"><input type="checkbox" checked data-act="ignore-toggle"><i></i><span>忽略区域</span></label>' +
          '<button class="btn primary" data-act="run">' + W.ICONS.play + ' 开始识别</button>',
        topActions:
          '<button class="btn" data-act="import">' + W.ICONS.plus + ' 导入文件</button>' +
          '<select class="select" style="width:104px" data-act="fmt"><option value="md">导出 Markdown</option><option value="txt">导出 TXT</option><option value="jsonl">导出 JSONL</option><option value="csv">导出 CSV</option><option value="pdf">双层 PDF</option></select>' +
          '<button class="btn primary" data-act="export">' + W.ICONS.download + ' 导出</button>',
        left:
          '<div class="sec-title">功能标签</div>' +
          [['shot', '截图识别', '全局快捷键 ⌥+Q'], ['batch', '批量识别', '当前 4 个任务'], ['doc', '文档识别', 'PDF / EPUB → 双层 PDF'], ['qr', '二维码', '19 种协议']]
            .map(function (m) {
              return '<div class="list-item' + (st.mode === m[0] ? ' on' : '') + '" data-mode="' + m[0] + '">' +
                '<div class="li-main"><div class="li-t">' + m[1] + '</div><div class="li-s">' + m[2] + '</div></div></div>';
            }).join('') +
          '<div class="panel-h" style="margin-top:8px">任务队列 <span class="hint">4 项</span></div>' +
          DOCS.map(function (d, i) {
            var chip = d.state === 'done' ? '<span class="chip green">完成</span>' :
              d.state === 'run' ? '<span class="chip orange">识别中</span>' : '<span class="chip gray">待处理</span>';
            return '<div class="list-item' + (st.doc === i ? ' on' : '') + '" data-doc="' + i + '">' +
              '<div class="li-main"><div class="li-t">' + esc(d.name) + '</div><div class="li-s">' + d.size + ' · ' + d.blocks + ' 文本块</div></div>' + chip + '</div>';
          }).join('') +
          '<div class="panel-h" style="margin-top:8px">识别设置</div>' +
          '<div class="panel-b">' +
            '<div class="field"><label>排版解析方案</label><select class="select" data-act="scheme">' +
              '<option value="multi">多栏 · 按自然段换行</option><option value="code">单栏 · 保留缩进</option><option value="raw">不做处理（原始输出）</option></select></div>' +
            '<div class="field"><label>限制图像边长 <b>4000 px</b></label><input type="range" min="1600" max="8000" value="4000"></div>' +
            '<div class="switch-row"><span>自动纠正文本方向</span><label class="switch"><input type="checkbox" checked><i></i></label></div>' +
            '<div class="switch-row"><span>表格识别 → Excel</span><label class="switch"><input type="checkbox" checked><i></i></label></div>' +
            '<div class="switch-row"><span>公式识别 → LaTeX</span><label class="switch"><input type="checkbox"><i></i></label></div>' +
          '</div>',
        main:
          '<div class="tabs">' +
            '<button class="tab on" data-mtab="overlay">识别结果叠加</button>' +
            '<button class="tab" data-mtab="layout">版面结构</button>' +
            '<button class="tab" data-mtab="plain">纯文本</button>' +
            '<span class="grow"></span>' +
            '<span class="faint" style="font-size:11px" id="ocr-runstate">就绪 · 离线引擎</span>' +
          '</div>' +
          '<div id="ocr-mainbody" style="flex:1;min-height:0;display:flex;flex-direction:column">' + mainBody(st) + '</div>' +
          '<div class="ocr-prog" id="ocr-prog-wrap" style="margin:0 12px 8px"><i id="ocr-prog"></i></div>',
        right:
          '<div class="panel-h">识别结果 <span class="hint" id="ocr-cnt">15 个文本块</span></div>' +
          '<div class="tabs" style="height:34px;flex:0 0 34px;padding:0 8px">' +
            '<button class="tab on" data-rtab="text" style="font-size:11.5px">文本块</button>' +
            '<button class="tab" data-rtab="json" style="font-size:11.5px">结构化输出</button>' +
          '</div>' +
          '<div class="scroll-y pad" id="ocr-result-body" style="background:#fbfcfe">' + resultCards(st) + '</div>' +
          '<div class="panel" style="border-top:1px solid var(--line);border-bottom:0">' +
            '<div class="panel-b">' +
              '<div class="stat-grid">' +
                '<div class="stat"><b>0.96</b><span>平均置信度</span></div>' +
                '<div class="stat"><b>1.42 s</b><span>单页耗时</span></div>' +
                '<div class="stat wide"><span>低置信块（&lt; 0.92）建议人工复核：#10 ' +
                  '<span class="chip orange" style="height:17px">表格</span> · #14 <span class="chip orange" style="height:17px">公式</span></span></div>' +
              '</div>' +
            '</div>' +
          '</div>',
        status:
          '<span>引擎 <b>PaddleOCR v2.9</b></span><span>本地运行 · 数据不出机</span>' +
          '<span>版面 <b>4 类</b></span><span>文本块 <b>15</b></span>' +
          '<span class="sp"><span class="dot" style="background:#16a34a"></span> 空闲 · GPU 未调用</span>'
      });
    },
    mount: function (root) {
      var st = stateOf(root);

      W.delegate(root, 'click', '[data-mtab]', function (e, t) {
        st.tab = t.getAttribute('data-mtab');
        W.$$(root, '[data-mtab]').forEach(function (x) { x.classList.toggle('on', x === t); });
        W.$('#ocr-mainbody', root).innerHTML = mainBody(st);
        applyZoom(root, st);
      });
      W.delegate(root, 'click', '[data-rtab]', function (e, t) {
        st.rtab = t.getAttribute('data-rtab');
        W.$$(root, '[data-rtab]').forEach(function (x) { x.classList.toggle('on', x === t); });
        W.$('#ocr-result-body', root).innerHTML = rightBody(st);
      });
      W.delegate(root, 'click', '[data-mode]', function (e, t) {
        st.mode = t.getAttribute('data-mode');
        W.$$(root, '[data-mode]').forEach(function (x) { x.classList.toggle('on', x === t); });
        W.toast('已切换到「' + t.querySelector('.li-t').textContent + '」标签页');
      });
      W.delegate(root, 'click', '[data-doc]', function (e, t) {
        st.doc = +t.getAttribute('data-doc');
        W.$$(root, '[data-doc]').forEach(function (x) { x.classList.toggle('on', x === t); });
        if (st.tab === 'overlay') W.$('#ocr-mainbody', root).innerHTML = mainBody(st);
        W.toast('预览文档：' + DOCS[st.doc].name);
      });
      W.delegate(root, 'click', '[data-block]', function (e, t) {
        if (e.target && e.target.closest && e.target.closest('[data-edit]')) return;
        selectBlock(root, st, +t.getAttribute('data-block'));
      });
      W.delegate(root, 'input', '[data-edit]', function (e, t) {
        var b = BLOCKS.filter(function (x) { return x.id === +t.getAttribute('data-edit'); })[0];
        if (b) b.text = t.textContent;
      });
      W.delegate(root, 'change', '[data-act="scheme"]', function (e, t) {
        st.scheme = t.value; W.toast('排版方案已切换：' + t.options[t.selectedIndex].text);
        if (st.tab === 'layout') W.$('#ocr-mainbody', root).innerHTML = mainBody(st);
      });
      W.delegate(root, 'change', '[data-act="engine"]', function (e, t) { W.toast('识别引擎切换为 ' + t.value); });
      W.delegate(root, 'change', '[data-act="fmt"]', function (e, t) { st.fmt = t.value; });
      W.delegate(root, 'change', '[data-act="ignore-toggle"]', function (e, t) {
        st.ignore = t.checked;
        if (st.tab === 'overlay') W.$('#ocr-mainbody', root).innerHTML = mainBody(st);
      });

      W.delegate(root, 'click', '[data-act]', function (e, t) {
        var a = t.getAttribute('data-act');
        if (a === 'run') return runOCR(root, st);
        if (a === 'zoom-in' || a === 'zoom-out' || a === 'zoom-fit') {
          st.zoom = a === 'zoom-fit' ? 1 : Math.min(1.6, Math.max(0.7, st.zoom + (a === 'zoom-in' ? .1 : -.1)));
          applyZoom(root, st); return;
        }
        if (a === 'toggle-boxes') {
          st.boxes = !st.boxes; W.$('#ocr-mainbody', root).innerHTML = mainBody(st); applyZoom(root, st); return;
        }
        if (a === 'import') return W.toast('已加入 2 个文件到任务队列（demo）');
        if (a === 'export') return W.toast('已导出 ' + DOCS[st.doc].name + ' → ' + st.fmt.toUpperCase());
        if (a === 'copy-plain' || a === 'copy-json') return copyText(root, a === 'copy-json' ? '#ocr-json' : '#ocr-plain');
      });

      applyZoom(root, st);
    }
  });

  function applyZoom(root, st) {
    var z = W.$(root, '#ocr-zoom');
    if (z) z.style.transform = 'scale(' + st.zoom + ')';
    var v = W.$(root, '#ocr-zoomval');
    if (v) v.textContent = Math.round(st.zoom * 100) + '%';
  }

  function selectBlock(root, st, id) {
    st.sel = id;
    W.$$(root, '[data-block]').forEach(function (x) {
      x.classList.toggle('on', +x.getAttribute('data-block') === id);
    });
    var card = W.$(root, '.ocr-blockcard[data-block="' + id + '"]');
    if (card && card.scrollIntoView) card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  function runOCR(root, st) {
    if (st.running) return;
    st.running = true;
    var btn = W.$(root, '[data-act="run"]'), label = W.$(root, '#ocr-runstate');
    btn.disabled = true; btn.textContent = '识别中…';
    var bar = W.$(root, '#ocr-prog'), pct = 0;
    var timer = setInterval(function () {
      pct += 8 + Math.random() * 9;
      if (pct >= 100) {
        pct = 100; clearInterval(timer);
        bar.style.width = '100%';
        setTimeout(function () {
          st.running = false; btn.disabled = false; btn.innerHTML = W.ICONS.play + ' 开始识别';
          label.textContent = '完成 · 15 文本块 · 1.42s';
          bar.style.width = '0';
          W.toast('识别完成：15 个文本块，平均置信度 0.96');
        }, 220);
      } else bar.style.width = pct + '%';
      label.textContent = '版面分析 + 文字识别 ' + Math.round(pct) + '%';
    }, 110);
  }

  function copyText(root, sel) {
    var el = W.$(root, sel);
    if (!el) return;
    var txt = el.textContent;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(function () { W.toast('已复制到剪贴板'); },
        function () { W.toast('复制失败，请手动选中文本'); });
    } else W.toast('已选中内容（浏览器限制自动复制）');
  }
})();
