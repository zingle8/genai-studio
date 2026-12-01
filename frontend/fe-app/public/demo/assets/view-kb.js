/* 知识库 KB 视图 — 参考 Dify Knowledge / RAGFlow 数据集 / AnythingLLM / Wiki.js · Outline
   范式：左侧知识库空间 + 目录树 + 数据源｜中间文档资产表格与多页签｜右侧入库流水线 + 文档详情 + 索引设置
   与 RAG 的分工：这里管理「内容资产」（入库、解析、分段、元数据、版本、权限、命中统计），
   不做问答与召回调参；分块规则改动会真实反映到「分块明细」。 */
(function () {
  'use strict';
  var W = window.UIWB, esc = W.esc;

  var STYLE = '<style>' +
    '.kb-main{flex:1;min-height:0;display:flex;flex-direction:column}' +
    '.kb-toolbar{display:flex;align-items:center;gap:7px;padding:9px 12px;background:#fff;' +
      'border-bottom:1px solid var(--line2);flex:0 0 auto;flex-wrap:wrap}' +
    '.kb-toolbar .input.search{width:206px;flex:0 0 206px}' +
    '.kb-fchip{height:24px;padding:0 9px;border:1px solid var(--line);border-radius:5px;background:#fff;' +
      'font-size:11px;color:var(--muted);display:inline-flex;align-items:center;cursor:pointer}' +
    '.kb-fchip:hover{border-color:#e5a8c6;color:#be185d}' +
    '.kb-fchip.on{background:#fce7f0;border-color:#f3bad4;color:#be185d;font-weight:700}' +
    '.kb-content{flex:1;min-height:0;overflow-y:auto;padding:12px}' +
    '.kb-sumline{display:flex;align-items:center;gap:10px;margin-bottom:10px;font-size:11px;color:var(--muted);flex-wrap:wrap}' +
    '.kb-tbl tr.on{background:#fdf1f7;box-shadow:inset 2px 0 0 #db2777}' +
    '.kb-tbl td .fname{display:flex;align-items:center;gap:7px;min-width:0}' +
    '.kb-ficon{width:22px;height:22px;border-radius:5px;display:grid;place-items:center;flex:0 0 22px;' +
      'font-size:9px;font-weight:700;background:#fce7f0;color:#be185d}' +
    '.kb-ficon.blue{background:#e8f0ff;color:#2563eb}.kb-ficon.green{background:#e2f6f2;color:#0d9488}' +
    '.kb-ficon.orange{background:#fff2e6;color:#c2620b}.kb-ficon.gray{background:#f1f4f9;color:#6b7a91}' +
    '.kb-batch{display:flex;align-items:center;gap:7px;padding:7px 12px;background:#fff6fa;' +
      'border-bottom:1px solid #f6d9e7;font-size:11.5px;color:#9d174d}' +
    '.kb-batch.hide{display:none}' +
    '.kb-pipe-step{display:flex;align-items:center;gap:9px;padding:6px 0;font-size:11.5px}' +
    '.kb-pipe-step .n{width:19px;height:19px;border-radius:50%;flex:0 0 19px;display:grid;place-items:center;' +
      'font-size:10px;font-weight:700;background:#f1f4f9;color:#97a4b8;border:1px solid var(--line)}' +
    '.kb-pipe-step.done .n{background:#fce7f0;border-color:#f3bad4;color:#be185d}' +
    '.kb-pipe-step.active .n{background:#db2777;border-color:#db2777;color:#fff}' +
    '.kb-pipe-step.done .t{color:var(--text)}.kb-pipe-step.active .t{color:#be185d;font-weight:700}' +
    '.kb-pipe-step .t{flex:1;min-width:0}.kb-pipe-step .s{font-size:10px;color:var(--faint)}' +
    '.kb-chunk{border:1px solid var(--line);border-radius:7px;background:#fff;margin-bottom:8px;overflow:hidden}' +
    '.kb-chunk-h{display:flex;align-items:center;gap:8px;padding:8px 10px;cursor:pointer;font-size:11.5px}' +
    '.kb-chunk-h .idx{width:20px;height:20px;border-radius:5px;background:#fce7f0;color:#be185d;' +
      'font-size:10px;font-weight:700;display:grid;place-items:center;flex:0 0 20px}' +
    '.kb-chunk-h .n{margin-left:auto;color:var(--faint);font-size:10.5px;font-variant-numeric:tabular-nums}' +
    '.kb-chunk-b{padding:9px 11px;border-top:1px dashed var(--line2);font-size:12px;line-height:1.75;' +
      'color:#3a4861;background:#fffdfd;display:none}' +
    '.kb-chunk.open .kb-chunk-b{display:block}' +
    '.kb-child{margin:6px 0 0 14px;padding:6px 9px;border-left:2px solid #f3bad4;background:#fff7fb;' +
      'border-radius:0 5px 5px 0;font-size:11px;color:#7a4560;line-height:1.6}' +
    '.kb-hrow{display:flex;align-items:center;gap:9px;padding:5px 0;font-size:11.5px}' +
    '.kb-hrow .nm{width:170px;flex:0 0 170px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '.kb-hrow .tr{flex:1;height:9px;border-radius:5px;background:#f4f6fa;overflow:hidden}' +
    '.kb-hrow .tr i{display:block;height:100%;border-radius:5px;background:#db2777}' +
    '.kb-hrow .vl{width:42px;text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)}' +
    '.kb-tl{border-left:2px solid #f3bad4;margin-left:7px;padding-left:13px}' +
    '.kb-tl-item{position:relative;padding:0 0 13px;font-size:11.5px}' +
    '.kb-tl-item:before{content:"";position:absolute;left:-18px;top:4px;width:8px;height:8px;' +
      'border-radius:50%;background:#fff;border:2px solid #db2777}' +
    '.kb-tl-item .v{font-weight:700;color:#be185d}.kb-tl-item .d{color:var(--muted);font-size:10.5px;margin-top:2px}' +
    '.kb-qlist{display:flex;flex-direction:column;gap:4px;font-size:11px}' +
    '.kb-qlist div{display:flex;align-items:center;gap:6px}' +
    '.kb-qlist .ok{color:#0f8a5f}.kb-qlist .warn{color:#c2620b}' +
    '.kb-dist{display:flex;align-items:flex-end;gap:3px;height:34px;margin-top:6px}' +
    '.kb-dist i{flex:1;border-radius:3px 3px 0 0;background:#f3bad4;display:block}' +
    '.kb-dist i.hot{background:#db2777}' +
    '.kb-tagx{display:inline-flex;align-items:center;gap:4px;height:21px;padding:0 7px;border-radius:5px;' +
      'background:#fce7f0;color:#be185d;font-size:10.5px;cursor:pointer}' +
    '.kb-tagx:hover{background:#f9d3e4}' +
    '.kb-folder{display:flex;align-items:center;gap:6px;padding:5px 9px;border-radius:5px;' +
      'font-size:11.5px;cursor:pointer;color:var(--muted)}' +
    '.kb-folder:hover{background:#f6f9ff}.kb-folder.on{background:#fce7f0;color:#be185d;font-weight:700}' +
    '.kb-folder .c{margin-left:auto;font-size:10px;color:var(--faint)}' +
    '.kb-trend{width:100%;height:96px;background:#fff;border:1px solid var(--line);border-radius:7px}' +
    /* 分块明细列表 */
    '.kb-chtoolbar{display:flex;align-items:center;gap:6px;margin-bottom:10px;flex-wrap:wrap}' +
    '.kb-chtoolbar .input{width:188px}' +
    '.kb-chk{height:23px;padding:0 9px;border:1px solid var(--line);border-radius:5px;background:#fff;' +
      'font-size:10.5px;color:var(--muted);display:inline-flex;align-items:center;cursor:pointer}' +
    '.kb-chk:hover{border-color:#e5a8c6;color:#be185d}' +
    '.kb-chk.on{background:#fce7f0;border-color:#f3bad4;color:#be185d;font-weight:700}' +
    '.kb-ch-tbl td{vertical-align:top}' +
    '.kb-ch-tbl tr.on{background:#fdf1f7}' +
    '.kb-idx{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:10.5px;' +
      'color:#9d174d;background:#fdf1f7;padding:2px 5px;border-radius:4px;white-space:nowrap}' +
    '.kb-ctype{display:inline-block;height:19px;padding:0 6px;border-radius:4px;font-size:10px;' +
      'font-weight:700;white-space:nowrap;line-height:19px}' +
    '.kb-qacell{max-width:300px;line-height:1.55}' +
    '.kb-qacell .q{color:#3a4861}.kb-qacell .a{color:var(--muted);font-size:10.5px;margin-top:2px}' +
    '.kb-qacell b{color:#be185d;font-weight:700}' +
    '.kb-chtags{display:flex;flex-wrap:wrap;gap:3px;max-width:172px}' +
    '.kb-numcell{white-space:nowrap;font-variant-numeric:tabular-nums}' +
    '.kb-numcell i{display:inline-block;width:24px;height:4px;border-radius:3px;background:#f6d9e7;' +
      'margin-left:5px;vertical-align:middle;overflow:hidden}' +
    '.kb-numcell i b{display:block;height:100%;background:#db2777}' +
    '.kb-chexpand{padding:9px 12px;background:#fffafd;border-top:1px dashed #f3bad4;' +
      'font-size:11px;line-height:1.75;color:#4a3a48}' +
    '.kb-chexpand .lb{font-weight:700;color:#be185d}' +
    /* 分块详情弹窗 */
    '.kb-mask{position:fixed;inset:0;background:rgba(18,28,46,.46);display:grid;place-items:center;' +
      'z-index:9999;padding:18px}' +
    '.kb-modal{width:min(900px,96vw);max-height:88vh;overflow:auto;background:#fff;border-radius:10px;' +
      'box-shadow:0 18px 48px rgba(20,30,50,.26)}' +
    '.kb-modal-h{display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--line2)}' +
    '.kb-modal-h .mt{font-weight:700;font-size:14px}' +
    '.kb-modal-h .grow{flex:1}' +
    '.kb-modal-b{padding:15px 16px;display:flex;gap:18px;flex-wrap:wrap}' +
    '.kb-modal-b>div{flex:1;min-width:290px}' +
    '.kb-modal-f{padding:11px 16px;border-top:1px solid var(--line2);display:flex;gap:7px;' +
      'align-items:center;background:#fcfdff}' +
    '.kb-qabox{border:1px solid var(--line);border-radius:7px;padding:10px 11px;margin-bottom:9px;' +
      'background:#fffdfd}' +
    '.kb-qabox .lb{font-size:10px;font-weight:700;color:#be185d;letter-spacing:.04em;margin-bottom:5px}' +
    '.kb-qabox .tx{font-size:12px;line-height:1.8;color:#33405a}' +
    '.kb-qabox textarea{width:100%;min-height:74px;border:1px solid var(--line);border-radius:6px;' +
      'padding:8px 9px;font:inherit;font-size:12px;line-height:1.7;color:#33405a;resize:vertical;background:#fff}' +
    '</style>';

  /* 知识库资产来自公共空间模型：空间 → 知识名称（知识库资产） */
  var KBS = [];
  W.spacesOf('kb').forEach(function (s, si) {
    (s.kb || []).forEach(function (a, ai) {
      KBS.push({ name: a.name, color: s.color, desc: a.desc, src: a.meta, space: si, asset: ai, group: a.group });
    });
  });
  function kbIndexOf(st) {
    for (var i = 0; i < KBS.length; i++) {
      if (KBS[i].space === st.space && KBS[i].asset === st.asset) return i;
    }
    return -1;
  }
  function currentAsset(st) { return W.assetOf(st.space, 'kb', st.asset) || null; }
  var FOLDERS = ['评估与问卷', '服务规范', '产品手册', '合规边界', '待归档'];
  var DOCS = [
    { id: 'd101', kb: 0, name: '睡眠评估说明.md', type: 'MD', folder: '评估与问卷', state: 'done', chunks: 38, hits: 412, size: '24 KB', updated: '11-26 14:20', enabled: true, tags: ['评估', '问卷', '四档分层'], owner: '万增贵', ver: 'v3', sens: '内部', warn: [] },
    { id: 'd102', kb: 0, name: '药浴包使用指南.pdf', type: 'PDF', folder: '产品手册', state: 'done', chunks: 126, hits: 986, size: '2.4 MB', updated: '11-24 09:12', enabled: true, tags: ['产品', '使用规范'], owner: '产品组', ver: 'v5', sens: '公开', warn: ['表格结构保留'] },
    { id: 'd103', kb: 0, name: '服务边界与合规须知.docx', type: 'DOCX', folder: '合规边界', state: 'done', chunks: 44, hits: 322, size: '186 KB', updated: '11-23 16:45', enabled: true, tags: ['合规', '服务边界'], owner: '合规组', ver: 'v2', sens: '受限', warn: [] },
    { id: 'd104', kb: 0, name: '常见问答汇总.xlsx', type: 'XLSX', folder: '评估与问卷', state: 'parsing', chunks: 88, hits: 0, size: '92 KB', updated: '11-28 08:31', enabled: true, tags: ['FAQ'], owner: '客服组', ver: 'v1', sens: '内部', warn: ['空分块已清理'] },
    { id: 'd105', kb: 0, name: '2026 回访记录.txt', type: 'TXT', folder: '待归档', state: 'wait', chunks: 0, hits: 0, size: '12 KB', updated: '11-28 07:02', enabled: true, tags: ['回访'], owner: '客服组', ver: 'v1', sens: '受限', warn: ['敏感信息已脱敏'] },
    { id: 'd106', kb: 0, name: '睡眠作息科普汇编.pdf', type: 'PDF', folder: '评估与问卷', state: 'done', chunks: 210, hits: 154, size: '3.1 MB', updated: '11-20 11:08', enabled: true, tags: ['科普'], owner: '内容组', ver: 'v1', sens: '公开', warn: [] },
    { id: 'd107', kb: 0, name: '女性生理期注意事项.md', type: 'MD', folder: '合规边界', state: 'error', chunks: 0, hits: 0, size: '18 KB', updated: '11-27 19:33', enabled: true, tags: ['专项', '合规'], owner: '万增贵', ver: 'v1', sens: '受限', warn: ['文档编码识别'] },
    { id: 'd108', kb: 0, name: '门店服务 SOP.docx', type: 'DOCX', folder: '服务规范', state: 'done', chunks: 96, hits: 77, size: '320 KB', updated: '11-18 10:26', enabled: false, tags: ['SOP'], owner: '运营组', ver: 'v4', sens: '内部', warn: [] },
    { id: 'd201', kb: 1, name: '药浴包成分表 v2.pdf', type: 'PDF', folder: '产品手册', state: 'done', chunks: 62, hits: 528, size: '1.1 MB', updated: '11-25 15:40', enabled: true, tags: ['成分', '规格'], owner: '产品组', ver: 'v2', sens: '受限', warn: ['表格结构保留'] },
    { id: 'd202', kb: 1, name: '泡脚与泡澡操作说明.docx', type: 'DOCX', folder: '使用说明', state: 'done', chunks: 74, hits: 604, size: '410 KB', updated: '11-22 13:11', enabled: true, tags: ['操作', '水温'], owner: '产品组', ver: 'v3', sens: '公开', warn: [] },
    { id: 'd203', kb: 1, name: '包装与贮存规范.pdf', type: 'PDF', folder: '产品手册', state: 'done', chunks: 30, hits: 96, size: '640 KB', updated: '11-15 09:50', enabled: true, tags: ['贮存'], owner: '供应链', ver: 'v1', sens: '内部', warn: [] },
    { id: 'd204', kb: 1, name: '批次质检记录.xlsx', type: 'XLSX', folder: '待归档', state: 'wait', chunks: 0, hits: 0, size: '76 KB', updated: '11-28 06:20', enabled: true, tags: ['质检'], owner: '供应链', ver: 'v1', sens: '受限', warn: [] },
    { id: 'd205', kb: 1, name: '旧版说明书（已作废）.pdf', type: 'PDF', folder: '待归档', state: 'done', chunks: 58, hits: 3, size: '980 KB', updated: '09-02 17:22', enabled: false, tags: ['归档'], owner: '产品组', ver: 'v1', sens: '内部', warn: ['重复分块'] },
    { id: 'd301', kb: 2, name: '客服标准问答对.csv', type: 'CSV', folder: '问答库', state: 'done', chunks: 248, hits: 1204, size: '156 KB', updated: '11-27 10:05', enabled: true, tags: ['FAQ', '话术'], owner: '客服组', ver: 'v6', sens: '内部', warn: [] },
    { id: 'd302', kb: 2, name: '异议处理话术.docx', type: 'DOCX', folder: '话术', state: 'done', chunks: 86, hits: 342, size: '128 KB', updated: '11-21 14:18', enabled: true, tags: ['话术'], owner: '客服组', ver: 'v2', sens: '内部', warn: [] },
    { id: 'd303', kb: 2, name: '服务适配边界 FAQ.md', type: 'MD', folder: '合规边界', state: 'done', chunks: 42, hits: 288, size: '22 KB', updated: '11-19 11:44', enabled: true, tags: ['合规', 'FAQ'], owner: '合规组', ver: 'v2', sens: '受限', warn: [] },
    { id: 'd304', kb: 2, name: '官网帮助中心抓取.html', type: 'HTML', folder: '问答库', state: 'parsing', chunks: 0, hits: 0, size: '64 KB', updated: '11-28 08:02', enabled: true, tags: ['网页同步'], owner: '系统', ver: 'v1', sens: '公开', warn: ['URL 已剔除'] },
    { id: 'd305', kb: 2, name: '历史聊天归档.json', type: 'JSON', folder: '待归档', state: 'error', chunks: 0, hits: 0, size: '2.8 MB', updated: '11-26 20:15', enabled: true, tags: ['归档'], owner: '系统', ver: 'v1', sens: '受限', warn: ['JSON Schema 不合法'] }
  ];
  /* 为后三个空间的资产补充分组数据：结构同源，但名称、状态、命中与负责人独立 */
  (function () {
    var specs = [
      { g: 3, from: 1, pre: '批次·', tags: ['供应链', '质检'], owner: '供应链' },
      { g: 4, from: 2, pre: '客服·', tags: ['FAQ', '话术'], owner: '客服组' },
      { g: 5, from: 2, pre: '归档·', tags: ['归档', '脱敏'], owner: '系统' }
    ];
    specs.forEach(function (sp) {
      DOCS.filter(function (d) { return d.kb === sp.from; }).forEach(function (d, i) {
        var c = W.clonePlain(d);
        c.id = 'd' + (sp.g * 100 + 101 + i);
        c.kb = sp.g;
        c.name = sp.pre + d.name;
        c.tags = sp.tags.concat(d.tags.slice(0, 1));
        c.owner = sp.owner;
        c.hits = Math.round(d.hits * (0.4 + sp.g * 0.08));
        c.updated = '11-2' + (6 - (i % 7)) + ' 10:1' + (i % 9);
        c.enabled = i !== 1;
        c.state = i === 1 ? 'parsing' : 'done';
        DOCS.push(c);
      });
    });
  })();

  var CHUNK_TEXT = [
    '问卷结果按四档分层：不适合服务 / 适合付费课程 / 适合付费咨询 / 适合专属服务，分层结论仅用于服务适配性判断，不构成任何医学诊断。',
    '泡脚建议水温 38–42℃，单次时长 15–25 分钟，以微微出汗为宜；饭后 1 小时内、空腹及饮酒后不建议使用。',
    '孕期、经期量多、发热或皮肤破损者建议暂缓使用药浴类服务；任何对外表述不得涉及诊断、治疗或疗效承诺。',
    '使用前先做小面积皮肤测试，出现刺痛、红斑应立即停用并以清水冲洗；成分明细与批号见附录 A。',
    '核心筛选模块含 6 项，覆盖睡眠作息、日间功能与女性生理状态专项（Q6 / Q6B / Q18B），用于识别需要先暂停服务的情形。',
    '输出建议统一采用「生活方式调整 / 服务适配」措辞，避免使用「改善失眠」「治疗」等医疗化表述。',
    '包装规格：每袋 30g，阴凉干燥处保存，保质期 18 个月；开封后建议 7 日内用完，并观察皮肤与睡眠主观感受变化。',
    '文档变更后需重新执行分段与向量化，元数据字段（密级 / 生效日期 / 负责人）随版本一并记录，便于按条件过滤召回范围。'
  ];

  /* 分块明细模板：索引名 / 类型 / 名称 / 问答内容 / 标签分类 的示例来源 */
  var CHUNK_TEMPLATES = [
    { name: '四档分层判定口径', type: 'qa', q: '问卷结果如何分层？', a: '按四档：不适合服务 / 适合付费课程 / 适合付费咨询 / 适合专属服务。分层结论仅用于服务适配性判断，不构成任何医学诊断。', tags: ['四档分层', '评估'] },
    { name: '药浴水温与时长', type: 'qa', q: '泡脚建议水温和时长是多少？', a: '水温 38–42℃，单次 15–25 分钟，以微微出汗为宜；饭后 1 小时内、空腹及饮酒后不建议使用。', tags: ['水温', '操作规范'] },
    { name: '禁忌人群与暂停服务', type: 'qa', q: '哪些情况需要暂缓药浴服务？', a: '孕期、经期量多、发热或皮肤破损者建议暂缓使用；任何对外表述不得涉及诊断、治疗或疗效承诺。', tags: ['禁忌', '合规'] },
    { name: '皮肤测试与不良反应', type: 'qa', q: '使用前需要做皮肤测试吗？', a: '先做小面积皮肤测试，出现刺痛、红斑应立即停用并以清水冲洗；成分明细与批号见附录 A。', tags: ['安全', '成分'] },
    { name: '核心筛选模块构成', type: 'general', q: '', a: '核心筛选模块含 6 项，覆盖睡眠作息、日间功能与女性生理状态专项（Q6 / Q6B / Q18B），用于识别需要先暂停服务的情形。', tags: ['问卷', '专项'] },
    { name: '对外措辞规范', type: 'qa', q: '建议输出该用哪些措辞？', a: '统一采用「生活方式调整 / 服务适配」措辞，避免使用「改善失眠」「治疗」等医疗化表述。', tags: ['合规', '话术'] },
    { name: '包装规格与保存条件', type: 'table', q: '包装规格和保质期是什么？', a: '每袋 30g，阴凉干燥处保存，保质期 18 个月；开封后建议 7 日内用完，并观察皮肤与睡眠主观感受变化。', tags: ['规格', '贮存'] },
    { name: '元数据与重索引规则', type: 'general', q: '', a: '文档变更后需重新执行分段与向量化，元数据字段（密级 / 生效日期 / 负责人）随版本一并记录，便于按条件过滤召回范围。', tags: ['元数据', '索引'] }
  ];
  var CHUNK_TYPES = {
    qa: ['问答对', '#e8f0ff', '#2563eb'],
    general: ['文本块', '#f1f4f9', '#6b7a91'],
    table: ['表格块', '#fff2e6', '#c2620b'],
    parent: ['父块', '#f3e8ff', '#7c3aed'],
    child: ['子块', '#e2f6f2', '#0d9488']
  };
  var CHUNK_STATES = {
    indexed: ['已索引', 'green', '#16a34a'],
    pending: ['待向量化', 'orange', '#c2620b'],
    error: ['索引异常', 'red', '#c0392b'],
    off: ['已停用', 'gray', '#97a4b8']
  };

  var PIPE = [
    ['接收文件', '上传 / 增量同步'],
    ['解析与清洗', 'OCR / 版面 / 去重'],
    ['分段与向量化', 'chunk + embedding'],
    ['写入索引', '向量库 + 倒排']
  ];
  var CHECKS = ['文档编码识别', '重复分块', '表格结构保留', '敏感信息已脱敏', '空分块已清理'];
  var TABS = [['docs', '文档管理'], ['chunks', '分块明细'], ['meta', '元数据与标签'], ['version', '版本与权限'], ['hits', '命中分析']];
  var FILTERS = [['all', '全部'], ['indexed', '已索引'], ['parsing', '解析中'], ['error', '异常'], ['off', '已停用']];

  function defaults() {
    var d = {
      space: 0, asset: 0, kb: 0, tab: 'docs', q: '', filter: 'all', folder: 'all', sel: 'd101',
      checked: {}, chunkMode: 'general', chunkSize: 512, overlap: 50,
      emb: 'bge-m3', indexMethod: 'high', metaFilter: true, openChunk: null,
      chunkFilter: 'all', chunkQ: '', chunkExp: null, chunkSel: null, chunkEditMode: false, chunkEdits: {},
      spaceForm: null,
      pipe: 4, pipeRunning: false, uploadN: 0, metaKey: 'sens', metaVal: '内部'
    };
    var c = W.initialContext('kb');
    if (c) {
      var list = W.assetsOf(c.space, 'kb');
      d.space = c.space;
      d.asset = c.asset < list.length ? c.asset : 0;
      var k = kbIndexOf(d);
      if (k >= 0) d.kb = k;
    }
    return d;
  }
  function stateOf(root) { if (!root._kb) root._kb = defaults(); return root._kb; }
  function docsOf(st) { return DOCS.filter(function (d) { return d.kb === st.kb; }); }

  /* 空间 / 知识名称切换：编辑状态按 空间×知识库 隔离保存 */
  function switchAsset(root, st, si, ai) {
    var a = W.assetOf(si, 'kb', ai);
    if (!a) {
      /* 新增的空空间：允许进入，显示空状态而不是拒绝切换 */
      W.ctxSave('kb', st.space, st.asset, st);
      st.space = si; st.asset = 0; st.kb = -1;
      st.sel = ''; st.tab = 'docs'; st.folder = 'all'; st.q = ''; st.filter = 'all';
      st.checked = {}; st.chunkSel = null; st.chunkExp = null; st.spaceForm = null;
      refresh(root, st, true); syncStatus(root, st); rebuildFolders(root, st);
      W.toast('空间「' + W.spacesOf('kb')[si].name + '」暂无知识库，可点上方「新建知识名称」');
      return;
    }
    if (si === st.space && ai === st.asset) return;
    W.ctxSave('kb', st.space, st.asset, st);
    st.space = si; st.asset = ai;
    if (!W.ctxLoad('kb', si, ai, st)) {
      var d = defaults();
      for (var k in d) if (k !== 'space' && k !== 'asset') st[k] = W.clonePlain(d[k]);
      st.sel = '';
    }
    st.space = si; st.asset = ai; st.kb = a.group;
    st.chunkSel = null; st.chunkExp = null; st.chunkEditMode = false;
    var docs = docsOf(st);
    if (!docs.some(function (x) { return x.id === st.sel; })) st.sel = (docs[0] || {}).id || '';
    refresh(root, st, true); syncStatus(root, st); rebuildFolders(root, st);
    W.toast('空间「' + W.spacesOf('kb')[si].name + '」→ 知识库「' + a.name + '」');
  }

  function assetsMarkup(st) {
    var list = W.assetsOf(st.space, 'kb');
    if (!list.length) return '<div class="empty" style="padding:14px 8px">该空间暂无知识库</div>';
    return list.map(function (a, i) {
      var n = DOCS.filter(function (d) { return d.kb === a.group; }).length;
      return '<div class="list-item' + (st.asset === i ? ' on' : '') + '" data-kb="' + i + '">' +
        '<span class="dot" style="background:' + W.spacesOf('kb')[st.space].color + '"></span>' +
        '<div class="li-main"><div class="li-t">' + esc(a.name) + '</div>' +
        '<div class="li-s">' + n + ' 篇 · ' + esc(a.desc) + '</div></div></div>';
    }).join('');
  }
  function currentDoc(st) {
    var all = docsOf(st);
    return all.filter(function (d) { return d.id === st.sel; })[0] || all[0] || null;
  }
  function visibleDocs(st) {
    return docsOf(st).filter(function (d) {
      if (st.folder !== 'all' && d.folder !== st.folder) return false;
      if (st.q && (d.name + ' ' + d.tags.join(' ')).toLowerCase().indexOf(st.q.toLowerCase()) < 0) return false;
      if (st.filter === 'indexed' && !(d.state === 'done' && d.enabled)) return false;
      if (st.filter === 'parsing' && d.state !== 'parsing') return false;
      if (st.filter === 'error' && d.state !== 'error') return false;
      if (st.filter === 'off' && d.enabled) return false;
      return true;
    });
  }
  function allFolders(st) {
    var out = [], seen = {};
    docsOf(st).forEach(function (d) { if (!seen[d.folder]) { seen[d.folder] = 1; out.push(d.folder); } });
    return out;
  }
  function typeClass(t) {
    if (t === 'PDF') return '';
    if (t === 'MD' || t === 'TXT') return 'green';
    if (t === 'XLSX' || t === 'CSV') return 'orange';
    if (t === 'HTML' || t === 'JSON') return 'gray';
    return 'blue';
  }
  function statusChip(d) {
    if (!d.enabled) return '<span class="chip gray">已停用</span>';
    if (d.state === 'done') return '<span class="chip green"><span class="dot" style="background:#16a34a"></span> 已索引</span>';
    if (d.state === 'parsing') return '<span class="chip orange">解析中 68%</span>';
    if (d.state === 'error') return '<span class="chip red">解析失败</span>';
    return '<span class="chip gray">待解析</span>';
  }

  /* ---------------- 中间内容区 ---------------- */
  function filtersMarkup(st) {
    return FILTERS.map(function (f) {
      return '<button class="kb-fchip' + (st.filter === f[0] ? ' on' : '') + '" data-filter="' + f[0] + '">' + f[1] + '</button>';
    }).join('');
  }
  function countMarkup(st) {
    var all = docsOf(st), vis = visibleDocs(st);
    return '显示 <b style="color:var(--text)">' + vis.length + '</b> / ' + all.length + ' 篇 · ' +
      esc((currentAsset(st) || {}).name || '');
  }
  function batchMarkup(st) {
    var ids = Object.keys(st.checked).filter(function (k) { return st.checked[k]; });
    if (!ids.length) return '';
    return '<span>已选 <b>' + ids.length + '</b> 篇文档</span>' +
      '<button class="btn sm" data-batch="reparse">重新解析</button>' +
      '<button class="btn sm" data-batch="tag">打标签「已复核」</button>' +
      '<button class="btn sm" data-batch="remove">移出知识库</button>' +
      '<span class="grow"></span><button class="btn sm ghost" data-batch="clear">取消选择</button>';
  }
  function tableMarkup(st) {
    if (!currentAsset(st)) {
      return '<div class="ctx-empty"><div class="ce-mark">' + W.ICONS.kb + '</div>' +
        '<div>当前空间「' + esc(W.spacesOf('kb')[st.space].name) + '」暂无知识库<br>' +
        '点击上方「新建知识名称」创建后即可上传文档与编辑</div></div>';
    }
    var rows = visibleDocs(st), totalChunks = 0, totalHits = 0;
    docsOf(st).forEach(function (d) { totalChunks += d.chunks; totalHits += d.hits; });
    var head = '<div class="kb-sumline">' +
      '<span class="chip" style="background:#fce7f0;color:#be185d">' + docsOf(st).length + ' 篇文档</span>' +
      '<span class="chip gray">' + totalChunks.toLocaleString() + ' 个分段</span>' +
      '<span class="chip gray">近 30 天命中 ' + totalHits.toLocaleString() + ' 次</span>' +
      '<span class="grow"></span><span>解析队列 <b style="color:var(--text)">' +
        docsOf(st).filter(function (d) { return d.state === 'parsing'; }).length + '</b> · 异常 <b style="color:#c0392b">' +
        docsOf(st).filter(function (d) { return d.state === 'error'; }).length + '</b></span></div>';
    if (!rows.length) return head + '<div class="empty">没有符合条件的文档。<br>换个搜索词、状态筛选或目录试试。</div>';
    var tbl = '<table class="tbl kb-tbl"><thead><tr>' +
      '<th style="width:28px"><input type="checkbox" data-checkall></th>' +
      '<th>文档名称</th><th style="width:88px">状态</th><th style="width:64px">分段</th>' +
      '<th style="width:60px">命中</th><th style="width:68px">大小</th><th style="width:90px">更新时间</th>' +
      '<th style="width:56px">启用</th><th style="width:92px"></th></tr></thead><tbody>' +
      rows.map(function (d) {
        return '<tr class="click' + (st.sel === d.id ? ' on' : '') + '" data-doc="' + d.id + '">' +
          '<td><input type="checkbox" data-check="' + d.id + '"' + (st.checked[d.id] ? ' checked' : '') + '></td>' +
          '<td><div class="fname"><span class="kb-ficon ' + typeClass(d.type) + '">' + esc(d.type.slice(0, 3)) + '</span>' +
            '<span style="min-width:0"><span style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + esc(d.name) + '</span>' +
            '<span style="display:block;font-size:10px;color:var(--faint)">' + esc(d.folder) + ' · ' + esc(d.owner) + ' · ' + esc(d.ver) + '</span></span></div></td>' +
          '<td>' + statusChip(d) + '</td>' +
          '<td class="mono">' + (d.chunks || '—') + '</td>' +
          '<td class="mono">' + (d.hits ? d.hits.toLocaleString() : '—') + '</td>' +
          '<td class="faint">' + esc(d.size) + '</td>' +
          '<td class="faint">' + esc(d.updated) + '</td>' +
          '<td><label class="switch"><input type="checkbox" data-enable="' + d.id + '"' + (d.enabled ? ' checked' : '') + '><i></i></label></td>' +
          '<td><button class="btn sm ghost" data-act="docchunks" data-id="' + d.id + '">分块</button>' +
          '<button class="btn sm ghost" data-act="docmenu" data-id="' + d.id + '">···</button></td></tr>';
      }).join('') + '</tbody></table>';
    return head + tbl +
      '<div class="notice" style="margin-top:12px;border-left-color:#db2777"><b>批量操作与状态联动</b>：勾选行可重新解析 / 打标签 / 移出；关闭「启用」后文档不再参与召回，但文件与分段仍保留在库内（AnythingLLM 的 pin、Dify 的启用开关都是这个语义）。</div>';
  }

  function chunkCount(st) {
    return Math.max(2, Math.min(8, Math.round(2048 / st.chunkSize)));
  }
  /* 按当前文档 + 分段规则生成分块明细；编辑覆盖（问答 / 状态 / 标签）按 空间×知识库 保存 */
  function chunksOf(st) {
    var d = currentDoc(st);
    if (!d) return [];
    var n = chunkCount(st), out = [], edits = st.chunkEdits || {};
    for (var i = 0; i < n; i++) {
      var t = CHUNK_TEMPLATES[i % CHUNK_TEMPLATES.length];
      var type = st.chunkMode === 'parent' ? (i % 3 === 0 ? 'parent' : 'child') : t.type;
      var key = d.id + '_c' + ('00' + (i + 1)).slice(-3);
      var chars = Math.round(st.chunkSize * (0.62 + (i % 4) * 0.09));
      var base = Math.max(1, Math.round(d.hits / n) + (i * 7) % 13);
      var c = {
        key: key, seq: i + 1, type: type,
        name: t.name + (i >= CHUNK_TEMPLATES.length ? ' · ' + (Math.floor(i / CHUNK_TEMPLATES.length) + 1) : ''),
        q: t.q, a: t.a,
        tags: t.tags.slice(), category: d.folder,
        status: !d.enabled ? 'off' : (d.state === 'error' ? 'error' : (d.state !== 'done' || i % 9 === 0 ? 'pending' : 'indexed')),
        use: Math.round(base * 2.4), hits: base,
        chars: chars, tokens: Math.round(chars / 1.6),
        updated: d.updated, embed: st.emb, indexMethod: st.indexMethod, doc: d.name
      };
      if (edits[key]) {
        var ov = edits[key];
        for (var k in ov) if (Object.prototype.hasOwnProperty.call(ov, k)) c[k] = ov[k];
      }
      out.push(c);
    }
    return out;
  }
  function typeChip(t) {
    var v = CHUNK_TYPES[t] || CHUNK_TYPES.general;
    return '<span class="kb-ctype" style="background:' + v[1] + ';color:' + v[2] + '">' + v[0] + '</span>';
  }
  function chunkStateChip(s) {
    var v = CHUNK_STATES[s] || CHUNK_STATES.off;
    return '<span class="chip ' + v[1] + '"><span class="dot" style="background:' + v[2] + '"></span> ' + v[0] + '</span>';
  }
  function filteredChunks(st) {
    var q = (st.chunkQ || '').toLowerCase();
    return chunksOf(st).filter(function (c) {
      if (st.chunkFilter === 'qa' && c.type !== 'qa' && c.type !== 'parent' && c.type !== 'child') return false;
      if (st.chunkFilter === 'text' && c.type !== 'general' && c.type !== 'table') return false;
      if (st.chunkFilter === 'indexed' && c.status !== 'indexed') return false;
      if (st.chunkFilter === 'hit' && !(c.hits > 0)) return false;
      if (q && (c.key + ' ' + c.name + ' ' + c.q + ' ' + c.a + ' ' + c.tags.join(' ')).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }
  function chunkTable(st) {
    var all = chunksOf(st), list = filteredChunks(st);
    if (!all.length) return '<div class="empty">当前文档没有分块，先完成解析与索引。</div>';
    if (!list.length) return '<div class="empty">没有符合条件的分块，换个筛选或搜索词试试。</div>';
    var maxUse = Math.max.apply(null, all.map(function (c) { return c.use; }).concat([1]));
    var maxHit = Math.max.apply(null, all.map(function (c) { return c.hits; }).concat([1]));
    var rows = list.map(function (c) {
      var preview = c.a.length > 62 ? c.a.slice(0, 62) + '…' : c.a;
      var extra = st.chunkExp === c.key
        ? '<tr><td colspan="9"><div class="kb-chexpand">' +
            (c.q ? '<span class="lb">问题：</span>' + esc(c.q) + '<br>' : '') +
            '<span class="lb">答案 / 原文：</span>' + esc(c.a) +
            (st.chunkMode === 'parent'
              ? '<br><span class="lb">子块：</span>Child #' + c.seq + '-1（精确检索） · Child #' + c.seq + '-2（上下文补全）' : '') +
            '<br><span class="lb">索引信息：</span>' + esc(c.embed) + ' · ' + (c.indexMethod === 'high' ? '向量 + 全文' : '仅倒排') +
            ' · 重叠 ' + st.overlap + ' tok · ' + esc(c.updated) +
            '</div></td></tr>'
        : '';
      return '<tr class="click' + (st.chunkExp === c.key ? ' on' : '') + '" data-chrow="' + c.key + '">' +
        '<td><span class="kb-idx">' + esc(c.key) + '</span></td>' +
        '<td>' + typeChip(c.type) + '</td>' +
        '<td><b>' + esc(c.name) + '</b><div class="faint" style="font-size:10px">#' + c.seq + ' · ' + c.chars + ' chars / ' + c.tokens + ' tok</div></td>' +
        '<td class="kb-qacell">' + (c.q ? '<div class="q"><b>Q</b> ' + esc(c.q) + '</div>' : '') +
          '<div class="a"><b>A</b> ' + esc(preview) + '</div></td>' +
        '<td><div class="kb-chtags"><span class="chip line">' + esc(c.category) + '</span>' +
          c.tags.map(function (x) { return '<span class="chip line">' + esc(x) + '</span>'; }).join('') + '</div></td>' +
        '<td>' + chunkStateChip(c.status) + '</td>' +
        '<td class="kb-numcell">' + c.use.toLocaleString() + '<i><b style="width:' + (c.use / maxUse * 100).toFixed(0) + '%"></b></i></td>' +
        '<td class="kb-numcell">' + c.hits.toLocaleString() + '<i><b style="width:' + (c.hits / maxHit * 100).toFixed(0) + '%"></b></i></td>' +
        '<td><button class="btn sm ghost" data-chopen="' + c.key + '">详情</button></td></tr>' + extra;
    }).join('');
    return '<table class="tbl kb-ch-tbl"><thead><tr>' +
      '<th style="width:118px">索引名</th><th style="width:80px">分块类型</th><th style="width:152px">分块名</th>' +
      '<th>问答内容</th><th style="width:176px">标签 & 分类</th><th style="width:88px">状态</th>' +
      '<th style="width:88px">使用次数</th><th style="width:88px">命中次数</th><th style="width:50px"></th>' +
      '</tr></thead><tbody>' + rows + '</tbody></table>';
  }
  function chunksMarkup(st) {
    var d = currentDoc(st);
    if (!d) return '<div class="empty">当前知识库暂无文档。</div>';
    var all = chunksOf(st), n = all.length;
    var sumUse = all.reduce(function (a, c) { return a + c.use; }, 0);
    var sumHit = all.reduce(function (a, c) { return a + c.hits; }, 0);
    var indexed = all.filter(function (c) { return c.status === 'indexed'; }).length;
    var filters = [['all', '全部'], ['qa', '问答块'], ['text', '文本/表格'], ['indexed', '已索引'], ['hit', '有命中']];
    return '<div class="row wrap gap12" style="margin-bottom:10px">' +
      '<span class="chip" style="background:#fce7f0;color:#be185d">当前文档：' + esc(d.name) + '</span>' +
      '<span class="chip gray">' + (st.chunkMode === 'parent' ? '父子模式 · 子块检索 / 父块补全' : '通用模式 · 分段即检索单位') + '</span>' +
      '<span class="grow"></span><button class="btn sm" data-act="preview">按新规则预览区块</button></div>' +
      '<div class="kb-chtoolbar">' +
        '<input class="input" data-chsearch value="' + esc(st.chunkQ || '') + '" placeholder="搜索索引名 / 分块名 / 问答内容…">' +
        filters.map(function (f) {
          return '<button class="kb-chk' + (st.chunkFilter === f[0] ? ' on' : '') + '" data-chfilter="' + f[0] + '">' + f[1] + '</button>';
        }).join('') +
        '<span class="grow"></span><span class="faint" style="font-size:11px">点击行展开原文 · 点「详情」编辑问答</span></div>' +
      '<div class="kb-sumline"><span>共 <b style="color:var(--text)">' + n + '</b> 个分块</span>' +
        '<span>已索引 <b style="color:#0f8a5f">' + indexed + '</b></span>' +
        '<span>累计使用 <b style="color:#be185d">' + sumUse.toLocaleString() + '</b> 次</span>' +
        '<span>累计命中 <b style="color:#be185d">' + sumHit.toLocaleString() + '</b> 次</span>' +
        '<span>最大长度 ' + st.chunkSize + ' tok</span><span>重叠 ' + st.overlap + ' tok</span>' +
        '<span class="grow"></span><span class="faint">' + esc(st.emb) + ' · ' + (st.indexMethod === 'high' ? '向量 + 全文' : '仅倒排') + '</span></div>' +
      '<div id="kb-chunk-body">' + chunkTable(st) + '</div>' +
      '<div class="notice" style="margin-top:12px;border-left-color:#db2777"><b>分块是知识库里最小的可管理单元</b>：每个块有独立索引名、类型、问答内容、标签分类与状态；「使用」是送入模型生成答案的次数，「命中」是被检索召回的次数。改右侧 Chunk Size / Overlap / 分段模式会重建这里的分块明细，编辑过的问答与状态会按当前资产保留。</div>';
  }

  function chunkModalMarkup(st) {
    if (!st.chunkSel) return '';
    var c = chunksOf(st).filter(function (x) { return x.key === st.chunkSel; })[0];
    if (!c) return '';
    var edit = st.chunkEditMode;
    var qa = function (label, field, text) {
      return '<div class="kb-qabox"><div class="lb">' + label + '</div>' +
        (edit
          ? '<textarea data-chfield="' + field + '">' + esc(text || '') + '</textarea>'
          : '<div class="tx">' + (text ? esc(text) : '<span class="faint">未填写</span>') + '</div>') +
        '</div>';
    };
    return '<div class="kb-mask" data-chmask>' +
      '<div class="kb-modal">' +
        '<div class="kb-modal-h">' + typeChip(c.type) +
          '<span class="mt">' + esc(c.name) + '</span>' +
          '<span class="kb-idx">' + esc(c.key) + '</span>' +
          '<span class="grow"></span>' +
          '<button class="btn sm ghost" data-chclose>× 关闭</button></div>' +
        '<div class="kb-modal-b">' +
          '<div>' +
            '<div class="sec-title" style="padding:0 0 7px">问答内容 <span class="hint">Q&A Content</span></div>' +
            qa('问题 Question', 'q', c.q) + qa('答案 / 原文 Answer', 'a', c.a) +
            (st.chunkMode === 'parent'
              ? '<div class="kb-qabox"><div class="lb">子块 Child Chunks</div><div class="tx">' +
                'Child #' + c.seq + '-1 · 精确检索用<br>Child #' + c.seq + '-2 · 上下文补全用</div></div>' : '') +
            '<div class="notice" style="font-size:10.5px;border-left-color:#db2777">这里的问答内容会作为召回后送入模型的上下文；编辑后需重新向量化才会影响检索结果。</div>' +
          '</div>' +
          '<div>' +
            '<div class="sec-title" style="padding:0 0 7px">索引与归属 <span class="hint">Metadata</span></div>' +
            '<div class="kv">' +
              '<div>索引名</div><div class="mono">' + esc(c.key) + '</div>' +
              '<div>分块类型</div><div>' + typeChip(c.type) + '</div>' +
              '<div>分块名</div><div>' + esc(c.name) + '</div>' +
              '<div>所属文档</div><div>' + esc(c.doc) + '</div>' +
              '<div>标签 & 分类</div><div><span class="chip line">' + esc(c.category) + '</span>' +
                c.tags.map(function (x) { return '<span class="chip line">' + esc(x) + '</span>'; }).join(' ') + '</div>' +
              '<div>状态</div><div>' + chunkStateChip(c.status) + '</div>' +
              '<div>使用次数</div><div>' + c.use.toLocaleString() + ' 次 · 送入模型生成答案</div>' +
              '<div>命中次数</div><div>' + c.hits.toLocaleString() + ' 次 · 被检索召回</div>' +
              '<div>长度</div><div>' + c.chars + ' chars / ' + c.tokens + ' tok</div>' +
              '<div>Embedding</div><div>' + esc(c.embed) + ' · ' + (c.indexMethod === 'high' ? '向量 + 全文' : '仅倒排') + '</div>' +
              '<div>更新时间</div><div>' + esc(c.updated) + '</div>' +
            '</div>' +
          '</div>' +
        '</div>' +
        '<div class="kb-modal-f">' +
          (edit
            ? '<button class="btn primary" data-chsave>保存问答</button><button class="btn" data-chcancel>取消</button>'
            : '<button class="btn primary" data-chedit>编辑问答</button>' +
              '<button class="btn" data-chstatus>' + (c.status === 'off' ? '启用此块' : '停用此块') + '</button>' +
              '<button class="btn" data-chrevec>重新向量化</button>') +
          '<span class="grow"></span><button class="btn ghost" data-chcopy>复制索引名</button>' +
        '</div>' +
      '</div></div>';
  }
  function renderChunkModal(root, st) {
    var m = W.$(root, '#kb-modal');
    if (m) m.innerHTML = chunkModalMarkup(st);
  }
  function renderSpaceModal(root, st) {
    var m = W.$(root, '#kb-spacemodal');
    if (m) m.innerHTML = st.spaceForm ? W.spaceEditorMarkup('kb', st.spaceForm.si, st.spaceForm.mode) : '';
  }

  function metaMarkup(st) {
    var docs = docsOf(st);
    var fields = [
      ['doc_name', 'string', '否', '文档标题'],
      ['source', 'string', '是', '本地文件 / 语雀 / 飞书'],
      ['folder', 'string', '是', '目录分类'],
      ['sens', 'enum', '是', '公开 / 内部 / 受限'],
      ['owner', 'string', '是', '负责人'],
      ['effective_date', 'date', '是', '生效日期'],
      ['version', 'string', '是', 'v1…v6']
    ];
    var m = st.metaKey === 'sens' ? 'sens' : st.metaKey;
    var matched = docs.filter(function (d) { return String(d[m] || '').indexOf(st.metaVal) >= 0; }).length;
    return '<div class="kb-sumline"><span class="chip" style="background:#fce7f0;color:#be185d">元数据字段 ' + fields.length + '</span>' +
      '<span class="chip gray">已启用按元数据过滤召回范围</span></div>' +
      '<div class="notice" style="margin-bottom:12px;border-left-color:#db2777"><b>Dify v1.1 起把「元数据过滤」做成一等公民</b>：管理员给每个文档打上密级 / 生效日期 / 负责人，检索时先按条件裁剪候选集，再做向量召回——既降噪也是权限边界。下方构建器是这一交互的最小还原。</div>' +
      '<div class="panel-h" style="margin:-12px -12px 10px">过滤条件构建器</div>' +
      '<div class="row gap4" style="margin-bottom:12px">' +
        '<select class="select" style="width:150px" data-meta-key>' +
          [['sens', '密级 sens'], ['owner', '负责人 owner'], ['folder', '目录 folder'], ['ver', '版本 version']]
            .map(function (x) { return '<option value="' + x[0] + '"' + (st.metaKey === x[0] ? ' selected' : '') + '>' + x[1] + '</option>'; }).join('') +
        '</select>' +
        '<input class="input grow" data-meta-val value="' + esc(st.metaVal) + '" placeholder="填写匹配值">' +
        '<button class="btn primary" data-act="apply-meta">应用过滤</button></div>' +
      '<div class="kb-sumline" style="margin-bottom:12px">条件 <code class="mono">' + esc(st.metaKey) + ' contains "' + esc(st.metaVal) + '"</code>' +
        ' → 命中 <b style="color:#be185d">' + matched + '</b> 篇文档（共 ' + docs.length + ' 篇）</div>' +
      '<div class="panel-h" style="margin:0 -12px 8px">字段配置</div>' +
      '<table class="tbl"><thead><tr><th>字段键</th><th>类型</th><th>可作为过滤条件</th><th>示例值</th></tr></thead><tbody>' +
      fields.map(function (f) {
        return '<tr><td class="mono">' + esc(f[0]) + '</td><td class="faint">' + esc(f[1]) + '</td>' +
          '<td>' + (f[2] === '是' ? '<span class="chip green">是</span>' : '<span class="chip gray">否</span>') + '</td>' +
          '<td class="faint">' + esc(f[3]) + '</td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="panel-h" style="margin:14px -12px 8px">文档元数据一览</div>' +
      '<table class="tbl"><thead><tr><th>文档</th><th>密级</th><th>负责人</th><th>标签</th><th>版本</th></tr></thead><tbody>' +
      docs.map(function (d) {
        return '<tr class="click" data-doc="' + d.id + '"><td>' + esc(d.name) + '</td>' +
          '<td><span class="chip ' + (d.sens === '受限' ? 'red' : d.sens === '内部' ? 'orange' : 'green') + '">' + esc(d.sens) + '</span></td>' +
          '<td class="faint">' + esc(d.owner) + '</td>' +
          '<td>' + d.tags.map(function (t) { return '<span class="chip line">' + esc(t) + '</span>'; }).join(' ') + '</td>' +
          '<td class="mono">' + esc(d.ver) + '</td></tr>';
      }).join('') + '</tbody></table>';
  }

  function versionMarkup(st) {
    var vers = [
      ['v3 · 当前版本', '2026-11-26 14:20 · 万增贵', '新增女性生理期专项说明；合并 Q6B / Q18B 条目；重跑 38 → 38 分段'],
      ['v2', '2026-11-12 10:08 · 内容组', '补充四档分层判定口径；修正合规措辞；分段 31 → 36'],
      ['v1', '2026-10-28 09:41 · 万增贵', '初版上传，通用分段模式，31 个分段']
    ];
    var roles = [
      ['管理员', 1, 1, 1, 1], ['编辑者', 1, 1, 0, 1], ['只读成员', 1, 0, 0, 0], ['访客（公开链接）', 1, 0, 0, 0]
    ];
    return '<div class="row gap12" style="align-items:flex-start;flex-wrap:wrap">' +
      '<div style="flex:1;min-width:290px">' +
        '<div class="panel-h" style="margin:-12px -12px 10px">版本历史 · ' + esc((currentDoc(st) || {}).name || '') + '</div>' +
        '<div class="kb-tl">' + vers.map(function (v, i) {
          return '<div class="kb-tl-item"><span class="v">' + esc(v[0]) + '</span>' +
            (i ? '<button class="btn sm ghost" style="float:right;margin-top:-4px" data-ver="' + esc(v[0].split(' ')[0]) + '">回滚到此版本</button>' : '<span class="chip green" style="float:right">当前</span>') +
            '<div class="d">' + esc(v[1]) + '</div><div class="d">' + esc(v[2]) + '</div></div>';
        }).join('') + '</div>' +
        '<div class="notice" style="margin-top:10px;border-left-color:#db2777"><b>Wiki.js / Outline 的经典界面</b>：文档不是一次性上传的文件，而是有版本、有 diff、可回滚的条目；RAGFlow 近期的 Wiki 产物也补上了版本记录与导航树。</div>' +
      '</div>' +
      '<div style="flex:1;min-width:290px">' +
        '<div class="panel-h" style="margin:-12px -12px 10px">权限矩阵</div>' +
        '<table class="tbl"><thead><tr><th>角色</th><th>读取</th><th>上传/编辑</th><th>发布</th><th>下载原件</th></tr></thead><tbody>' +
        roles.map(function (r) {
          return '<tr><td>' + esc(r[0]) + '</td>' + r.slice(1).map(function (x) {
            return '<td style="color:' + (x ? '#0f8a5f' : '#97a4b8') + '">' + (x ? '✓ 允许' : '— 禁止') + '</td>';
          }).join('') + '</tr>';
        }).join('') + '</tbody></table>' +
        '<div class="panel-h" style="margin:14px -12px 8px">同步策略</div>' +
        '<div class="kv"><div>同步方式</div><div>增量同步（按 mtime + hash）</div>' +
          '<div>源端删除</div><div>同步删除（RAGFlow 0.25+）</div>' +
          '<div>更新后</div><div>自动重新切块与向量化</div>' +
          '<div>最近同步</div><div>2026-11-28 08:31</div></div>' +
      '</div></div>';
  }

  function hitsMarkup(st) {
    var docs = docsOf(st).slice().sort(function (a, b) { return b.hits - a.hits; });
    var max = Math.max.apply(null, docs.map(function (d) { return d.hits; }).concat([1]));
    var zero = docs.filter(function (d) { return !d.hits; });
    var vals = [42, 58, 51, 73, 66, 89, 96];
    var pts = vals.map(function (v, i) {
      return (18 + i * 58) + ',' + (80 - v * 0.62);
    }).join(' ');
    return '<div class="kb-sumline"><span class="chip" style="background:#fce7f0;color:#be185d">近 30 天命中统计</span>' +
      '<span class="chip gray">零命中文档 ' + zero.length + ' 篇</span></div>' +
      '<div class="row gap12" style="align-items:flex-start;flex-wrap:wrap">' +
        '<div style="flex:1;min-width:300px">' +
          '<div class="panel-h" style="margin:-12px -12px 10px">文档命中排行</div>' +
          docs.slice(0, 8).map(function (d) {
            return '<div class="kb-hrow"><span class="nm" title="' + esc(d.name) + '">' + esc(d.name) + '</span>' +
              '<span class="tr"><i style="width:' + (d.hits / max * 100).toFixed(1) + '%"></i></span>' +
              '<span class="vl">' + d.hits.toLocaleString() + '</span></div>';
          }).join('') +
        '</div>' +
        '<div style="flex:1;min-width:300px">' +
          '<div class="panel-h" style="margin:-12px -12px 10px">近 7 日引用趋势</div>' +
          '<svg class="kb-trend" viewBox="0 0 380 96" preserveAspectRatio="none">' +
            '<line x1="18" y1="80" x2="368" y2="80" stroke="#e3e9f1" stroke-width="1"/>' +
            '<line x1="18" y1="45" x2="368" y2="45" stroke="#eef2f8" stroke-width="1" stroke-dasharray="3 3"/>' +
            '<polyline points="' + pts + '" fill="none" stroke="#db2777" stroke-width="2.2" stroke-linejoin="round"/>' +
            vals.map(function (v, i) { return '<circle cx="' + (18 + i * 58) + '" cy="' + (80 - v * 0.62) + '" r="3" fill="#fff" stroke="#db2777" stroke-width="1.8"/>'; }).join('') +
            '<text x="18" y="94" font-size="9" fill="#97a4b8">11-22</text>' +
            '<text x="330" y="94" font-size="9" fill="#97a4b8">11-28</text></svg>' +
          '<div class="panel-h" style="margin:12px -12px 8px">需要关注的文档</div>' +
          (zero.length ? zero.map(function (d) {
            return '<div class="kb-hrow"><span class="nm">' + esc(d.name) + '</span>' +
              '<span class="chip ' + (d.state === 'error' ? 'red' : 'orange') + '">' +
              (d.state === 'error' ? '解析失败' : d.state === 'wait' ? '待解析' : d.state === 'parsing' ? '尚未入库' : '已停用') + '</span>' +
              '<span class="vl">0</span></div>';
          }).join('') : '<div class="empty">全部文档都有命中记录。</div>') +
        '</div></div>' +
      '<div class="notice" style="margin-top:12px;border-left-color:#db2777"><b>命中分析是「库」而不是「检索」的指标</b>：它回答的是哪些内容真正被用到、哪些长期零命中该归档；RAG 控制台里的 TopK / 阈值调的是单次召回，两者不在一个层面上。</div>';
  }

  function contentMarkup(st) {
    if (st.tab === 'chunks') return chunksMarkup(st);
    if (st.tab === 'meta') return metaMarkup(st);
    if (st.tab === 'version') return versionMarkup(st);
    if (st.tab === 'hits') return hitsMarkup(st);
    return tableMarkup(st);
  }

  /* ---------------- 右栏 ---------------- */
  function pipeMarkup(st) {
    var s = PIPE.map(function (p, i) {
      var cls = i < st.pipe ? 'done' : (i === st.pipe ? 'active' : 'wait');
      var tail = i < st.pipe ? '完成' : (i === st.pipe ? '进行中' : '等待');
      return '<div class="kb-pipe-step ' + cls + '"><span class="n">' + (i < st.pipe ? '✓' : i + 1) + '</span>' +
        '<span class="t"><b>' + esc(p[0]) + '</b><br><span class="s">' + esc(p[1]) + '</span></span>' +
        '<span class="s">' + tail + '</span></div>';
    }).join('');
    return s + '<div class="bar" style="margin-top:8px"><i style="width:' + (st.pipe / 4 * 100) + '%"></i></div>' +
      '<div class="row" style="margin-top:9px"><span class="faint" style="font-size:10.5px">' +
        (st.pipe >= 4 ? '4 / 4 阶段 · 索引就绪' : st.pipe + ' / 4 阶段 · 处理中') + '</span>' +
        '<span class="grow"></span><button class="btn sm" data-act="reindex"' + (st.pipeRunning ? ' disabled' : '') + '>重新索引</button></div>';
  }
  function detailMarkup(st) {
    var d = currentDoc(st);
    if (!d) return '<div class="empty">该知识库还没有文档。</div>';
    var checks = CHECKS.map(function (c) {
      var bad = d.warn.indexOf(c) >= 0;
      return '<div class="' + (bad ? 'warn' : 'ok') + '"><b>' + (bad ? '⚠' : '✓') + '</b> ' + esc(c) +
        (bad ? ' · 需复核' : ' · 通过') + '</div>';
    }).join('');
    var dist = [42, 68, 91, 74, 55, 38, 62, 47];
    return '<div class="kv" style="margin-bottom:10px">' +
      '<div>文档 ID</div><div class="mono">' + esc(d.id) + '</div>' +
      '<div>格式 / 大小</div><div>' + esc(d.type) + ' · ' + esc(d.size) + '</div>' +
      '<div>目录</div><div>' + esc(d.folder) + '</div>' +
      '<div>负责人</div><div>' + esc(d.owner) + '</div>' +
      '<div>密级</div><div>' + esc(d.sens) + '</div>' +
      '<div>版本</div><div>' + esc(d.ver) + ' · ' + esc(d.updated) + '</div>' +
      '<div>分段 / 命中</div><div>' + d.chunks + ' chunks · ' + d.hits.toLocaleString() + ' 次</div></div>' +
      '<div class="sec-title" style="padding:2px 0 5px">标签（点击可移除）</div>' +
      '<div class="row wrap gap4" style="margin-bottom:10px">' +
        (d.tags.length ? d.tags.map(function (t) { return '<span class="kb-tagx" data-rmtag="' + esc(t) + '">' + esc(t) + ' ×</span>'; }).join('')
          : '<span class="faint" style="font-size:11px">暂无标签</span>') +
        '<button class="btn sm ghost" data-act="addtag">+ 添加</button></div>' +
      '<div class="sec-title" style="padding:2px 0 5px">入库质量校验</div>' +
      '<div class="kb-qlist" style="margin-bottom:10px">' + checks + '</div>' +
      '<div class="sec-title" style="padding:2px 0 3px">分段长度分布</div>' +
      '<div class="kb-dist">' + dist.map(function (v, i) {
        return '<i class="' + (v > 80 ? 'hot' : '') + '" style="height:' + v + '%" title="块 ' + (i + 1) + '：' + v + '%"></i>';
      }).join('') + '</div>' +
      '<div class="faint" style="font-size:10px;margin-top:4px">按分段 token 数归一化 · 高亮为接近上限的块</div>' +
      '<div class="row wrap gap4" style="margin-top:11px">' +
        '<button class="btn sm" data-act="viewchunks">查看分块明细</button>' +
        '<button class="btn sm" data-act="reparse-one">重新解析</button>' +
        '<button class="btn sm" data-act="toggle-one">' + (d.enabled ? '停用' : '启用') + '</button></div>';
  }

  function settingsMarkup(st) {
    return '<div class="field"><label>分段模式</label><select class="select" data-kparam="chunkMode">' +
        '<option value="general"' + (st.chunkMode === 'general' ? ' selected' : '') + '>通用模式 General</option>' +
        '<option value="parent"' + (st.chunkMode === 'parent' ? ' selected' : '') + '>父子模式 Parent-child</option></select></div>' +
      '<div class="field"><label>分段最大长度 <b id="kb-v-c">' + st.chunkSize + ' tok</b></label>' +
        '<input type="range" min="128" max="1024" step="64" value="' + st.chunkSize + '" data-kparam="chunkSize"></div>' +
      '<div class="field"><label>分段重叠 <b id="kb-v-o">' + st.overlap + ' tok</b></label>' +
        '<input type="range" min="0" max="200" step="10" value="' + st.overlap + '" data-kparam="overlap"></div>' +
      '<div class="field"><label>Embedding 模型</label><select class="select" data-kparam="emb">' +
        '<option value="bge-m3"' + (st.emb === 'bge-m3' ? ' selected' : '') + '>bge-m3</option>' +
        '<option value="text-embedding-3"' + (st.emb === 'text-embedding-3' ? ' selected' : '') + '>text-embedding-3</option>' +
        '<option value="nomic-embed"' + (st.emb === 'nomic-embed' ? ' selected' : '') + '>nomic-embed-text</option></select></div>' +
      '<div class="field"><label>索引方法</label><select class="select" data-kparam="indexMethod">' +
        '<option value="high"' + (st.indexMethod === 'high' ? ' selected' : '') + '>高质量 · 向量 + 全文</option>' +
        '<option value="eco"' + (st.indexMethod === 'eco' ? ' selected' : '') + '>经济 · 仅倒排索引</option></select></div>' +
      '<div class="switch-row"><span>启用元数据过滤</span><label class="switch"><input type="checkbox" data-kparam="metaFilter"' +
        (st.metaFilter ? ' checked' : '') + '><i></i></label></div>' +
      '<div class="notice" style="font-size:10.5px;border-left-color:#db2777">修改分段规则只影响<b>后续入库与重索引</b>；已生成的分段不会自动变化，需重新解析文档。</div>';
  }

  /* ---------------- 刷新 ---------------- */
  function refresh(root, st, full) {
    var content = W.$(root, '#kb-content'), filters = W.$(root, '#kb-filters'),
      batch = W.$(root, '#kb-batch'), detail = W.$(root, '#kb-detail'),
      pipe = W.$(root, '#kb-pipe'), count = W.$(root, '#kb-count'),
      title = W.$(root, '#kb-kbname');
    if (content) content.innerHTML = contentMarkup(st);
    if (filters) filters.innerHTML = filtersMarkup(st);
    if (count) count.innerHTML = countMarkup(st);
    if (batch) {
      batch.innerHTML = batchMarkup(st);
      batch.classList.toggle('hide', !batch.innerHTML.trim());
    }
    if (detail) detail.innerHTML = detailMarkup(st);
    if (pipe) pipe.innerHTML = pipeMarkup(st);
    renderChunkModal(root, st);
    renderSpaceModal(root, st);
    if (title) title.textContent = (currentAsset(st) || {}).name || '';
    var tb = W.$(root, '#kb-toolbar');
    if (tb) tb.style.display = st.tab === 'docs' ? '' : 'none';
    var bd = W.$(root, '#kb-batch');
    if (bd && st.tab !== 'docs') bd.classList.add('hide');
    if (full) {
      var ctx = W.$(root, '#kb-ctx');
      if (ctx) ctx.innerHTML = W.contextBar('kb', st.space, st.asset, { kind: '知识名称', icon: W.ICONS.kb });
      var as = W.$(root, '#kb-assets');
      if (as) as.innerHTML = assetsMarkup(st);
      var sp = W.$(root, '#kb-s-space');
      if (sp) sp.textContent = W.spacesOf('kb')[st.space].name;
      var chip = W.$(root, '#kb-spacechip');
      if (chip) chip.innerHTML = '<span class="dot" style="background:' + W.spacesOf('kb')[st.space].color + '"></span> ' + esc(W.spacesOf('kb')[st.space].name);
      var q = W.$(root, '#kb-q');
      if (q) q.value = st.q;
      W.$$(root, '[data-ktab]').forEach(function (x) { x.classList.toggle('on', x.getAttribute('data-ktab') === st.tab); });
      W.$$(root, '[data-folder]').forEach(function (x) { x.classList.toggle('on', x.getAttribute('data-folder') === st.folder); });
    }
  }
  function refreshPipe(root, st) {
    var p = W.$(root, '#kb-pipe');
    if (p) p.innerHTML = pipeMarkup(st);
  }

  /* ---------------- 注册 ---------------- */
  W.register('kb', {
    name: '知识库 KB',
    desc: '文档资产 / 分段 / 元数据 / 版本',
    refs: 'Dify Knowledge · RAGFlow 数据集 · AnythingLLM · Wiki.js / Outline',
    accent: '#db2777', soft: '#fce7f0', icon: W.ICONS.kb,
    title: 'KBase · 知识库管理台',
    subtitle: '文档资产 / 分块明细 / 元数据 / 版本权限 · 参考 Dify Knowledge · RAGFlow',
    setContext: function (root, si, ai) { switchAsset(root, stateOf(root), si, ai); },
    html: function () {
      var st = defaults();
      var folders = allFolders(st);
      return STYLE + W.shell('kb', {
        topTools:
          '<span class="chip" id="kb-spacechip"><span class="dot" style="background:' + W.spacesOf('kb')[st.space].color + '"></span> ' +
            esc(W.spacesOf('kb')[st.space].name) + '</span>' +
          '<span class="chip green"><span class="dot" style="background:#16a34a"></span> 索引就绪</span>' +
          '<span class="chip gray">bge-m3 · 1024 dim</span>',
        topActions:
          '<button class="btn" data-act="sync">' + W.ICONS.download + ' 数据源同步</button>' +
          '<button class="btn primary" data-act="upload">' + W.ICONS.plus + ' 上传文档</button>',
        left:
          '<div class="sec-title">当前空间 · 知识名称</div>' +
          '<div id="kb-assets">' + assetsMarkup(st) + '</div>' +
          '<div class="panel-h" style="margin-top:8px">目录分类 <span class="hint" id="kb-folder-hint">全部</span></div>' +
          '<div style="padding:4px 4px 8px">' +
            '<div class="kb-folder on" data-folder="all">▸ 全部文档 <span class="c">' + docsOf(st).length + '</span></div>' +
            folders.map(function (f) {
              var n = docsOf(st).filter(function (d) { return d.folder === f; }).length;
              return '<div class="kb-folder" data-folder="' + esc(f) + '">▸ ' + esc(f) + ' <span class="c">' + n + '</span></div>';
            }).join('') + '</div>' +
          '<div class="panel-h">数据源连接</div>' +
          '<div class="panel-b row wrap gap4">' +
            '<span class="chip line">本地文件</span><span class="chip line">语雀</span>' +
            '<span class="chip line">飞书多维表</span><span class="chip line">S3</span>' +
            '<span class="chip line">网页抓取</span></div>' +
          '<div class="panel-b" style="padding-top:0"><div class="kv">' +
            '<div>同步方式</div><div>增量 · 按 mtime + hash</div>' +
            '<div>最近同步</div><div>11-28 08:31</div>' +
            '<div>源端删除</div><div>同步删除</div></div></div>' +
          '<div class="notice" style="margin:10px;border-left-color:#db2777"><b>KB ≠ RAG</b>：这一页管的是「库」——文档、分段、元数据、版本、权限、命中统计；下一站 RAG 控制台才调 TopK / 阈值 / Rerank 做单次召回。</div>',
        main:
          '<div id="kb-ctx">' + W.contextBar('kb', st.space, st.asset, { kind: '知识名称', icon: W.ICONS.kb }) + '</div>' +
          '<div class="kb-main">' +
            '<div class="tabs">' +
              TABS.map(function (t) {
                return '<button class="tab' + (st.tab === t[0] ? ' on' : '') + '" data-ktab="' + t[0] + '">' + t[1] + '</button>';
              }).join('') +
              '<span class="grow"></span><span class="faint" style="font-size:11px" id="kb-kbname">' + esc((currentAsset(st) || {}).name || '') + '</span>' +
            '</div>' +
            '<div class="kb-toolbar" id="kb-toolbar">' +
              '<input class="input search" id="kb-q" data-ksearch placeholder="搜索文档名 / 标签…">' +
              '<span class="row gap4" id="kb-filters">' + filtersMarkup(st) + '</span>' +
              '<span class="grow"></span><span class="faint" style="font-size:11px" id="kb-count">' + countMarkup(st) + '</span>' +
            '</div>' +
            '<div class="kb-batch hide" id="kb-batch"></div>' +
            '<div class="kb-content" id="kb-content">' + contentMarkup(st) + '</div>' +
          '</div>' +
          '<div id="kb-modal"></div>' +
          '<div id="kb-spacemodal"></div>',
        right:
          '<div class="panel-h">入库流水线 <span class="hint">Ingestion</span></div>' +
            '<div class="panel-b" id="kb-pipe">' + pipeMarkup(st) + '</div>' +
          '<div class="panel-h">当前文档 <span class="hint" id="kb-doc-hint">Inspector</span></div>' +
            '<div class="panel-b" id="kb-detail">' + detailMarkup(st) + '</div>' +
          '<div class="panel-h">索引与分段设置</div>' +
            '<div class="panel-b" id="kb-settings">' + settingsMarkup(st) + '</div>',
        status:
          '<span>空间 <b id="kb-s-space">' + esc(W.spacesOf('kb')[st.space].name) + '</b></span>' +
          '<span>知识库 <b id="kb-s-kb">' + esc((currentAsset(st) || {}).name || '') + '</b></span>' +
          '<span>文档 <b id="kb-s-docs">8</b></span><span>分段 <b id="kb-s-chunks">642</b></span>' +
          '<span>向量库 <b>Milvus 2.5</b></span><span>存储 <b>7.8 MB</b></span>' +
          '<span class="sp"><span class="dot" style="background:#16a34a"></span> 同步正常 · 索引延迟 0.4 s</span>'
      });
    },
    mount: function (root) {
      var st = stateOf(root);

      W.delegate(root, 'click', '[data-ktab]', function (e, t) {
        st.tab = t.getAttribute('data-ktab'); st.chunkSel = null; st.chunkEditMode = false;
        W.$$(root, '[data-ktab]').forEach(function (x) { x.classList.toggle('on', x === t); });
        refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-kb]', function (e, t) {
        switchAsset(root, st, st.space, +t.getAttribute('data-kb'));
      });
      W.delegate(root, 'change', '[data-ctx-space]', function (e, t) {
        switchAsset(root, st, +t.value, 0);
      });
      W.delegate(root, 'change', '[data-ctx-asset]', function (e, t) {
        switchAsset(root, st, st.space, +t.value);
      });
      W.delegate(root, 'click', '[data-ctx-act]', function (e, t) {
        var a = t.getAttribute('data-ctx-act');
        var act = a === 'new' ? 'newasset' : a === 'rename' ? 'editasset' : 'delasset';
        W.manageOrNavigate(t.getAttribute('data-ctx-type') || 'kb', st.space, st.asset, act);
      });
      W.delegate(root, 'click', '[data-ctx-spaceact]', function (e, t) {
        var a = t.getAttribute('data-ctx-spaceact');
        st.spaceForm = { mode: a === 'new' ? 'new' : 'edit', si: st.space };
        renderSpaceModal(root, st);
      });
      W.bindSpaceEditor(root, {
        container: '#kb-spacemodal', type: 'kb',
        onClose: function () { st.spaceForm = null; renderSpaceModal(root, st); },
        onDone: function (si, mode) {
          st.spaceForm = null;
          if (mode === 'new') switchAsset(root, st, si, 0);
          else { refresh(root, st, true); syncStatus(root, st); }
        }
      });
      W.delegate(root, 'click', '[data-folder]', function (e, t) {
        st.folder = t.getAttribute('data-folder');
        W.$$(root, '[data-folder]').forEach(function (x) { x.classList.toggle('on', x === t); });
        var hint = W.$(root, '#kb-folder-hint');
        if (hint) hint.textContent = st.folder === 'all' ? '全部' : st.folder;
        refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-filter]', function (e, t) {
        st.filter = t.getAttribute('data-filter'); refresh(root, st, false);
      });
      W.delegate(root, 'input', '[data-ksearch]', function (e, t) {
        st.q = t.value; refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-doc]', function (e, t) {
        // 行内开关 / 复选框 / 按钮不能触发整表重绘，否则 change 事件会随节点一起被移除
        if (e.target && e.target.closest && e.target.closest('input,label,button')) return;
        st.sel = t.getAttribute('data-doc'); st.chunkSel = null; st.chunkExp = null;
        refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-chunk-toggle]', function (e, t) {
        var i = +t.getAttribute('data-chunk-toggle');
        st.openChunk = st.openChunk === i ? null : i;
        refresh(root, st, false);
      });
      /* 分块明细：类型 / 状态筛选、搜索、展开、详情弹窗 */
      W.delegate(root, 'click', '[data-chfilter]', function (e, t) {
        st.chunkFilter = t.getAttribute('data-chfilter');
        W.$$(root, '[data-chfilter]').forEach(function (x) { x.classList.toggle('on', x === t); });
        var b = W.$(root, '#kb-chunk-body'); if (b) b.innerHTML = chunkTable(st);
      });
      W.delegate(root, 'input', '[data-chsearch]', function (e, t) {
        st.chunkQ = t.value;
        var b = W.$(root, '#kb-chunk-body'); if (b) b.innerHTML = chunkTable(st);
      });
      W.delegate(root, 'click', '[data-chrow]', function (e, t) {
        if (e.target && e.target.closest && e.target.closest('button,input')) return;
        var k = t.getAttribute('data-chrow');
        st.chunkExp = st.chunkExp === k ? null : k;
        var b = W.$(root, '#kb-chunk-body'); if (b) b.innerHTML = chunkTable(st);
      });
      W.delegate(root, 'click', '[data-chopen]', function (e, t) {
        st.chunkSel = t.getAttribute('data-chopen'); st.chunkEditMode = false;
        renderChunkModal(root, st);
      });
      W.delegate(root, 'click', '[data-chclose]', function () {
        st.chunkSel = null; st.chunkEditMode = false; renderChunkModal(root, st);
      });
      W.delegate(root, 'click', '[data-chmask]', function (e, t) {
        if (e.target !== t) return;
        st.chunkSel = null; st.chunkEditMode = false; renderChunkModal(root, st);
      });
      W.delegate(root, 'click', '[data-chedit]', function () {
        st.chunkEditMode = true; renderChunkModal(root, st);
      });
      W.delegate(root, 'click', '[data-chcancel]', function () {
        st.chunkEditMode = false; renderChunkModal(root, st);
      });
      W.delegate(root, 'click', '[data-chsave]', function () {
        var key = st.chunkSel, patch = {};
        W.$$(root, '[data-chfield]').forEach(function (x) { patch[x.getAttribute('data-chfield')] = x.value; });
        if (!st.chunkEdits[key]) st.chunkEdits[key] = {};
        for (var f in patch) st.chunkEdits[key][f] = patch[f];
        st.chunkEditMode = false;
        var b = W.$(root, '#kb-chunk-body'); if (b) b.innerHTML = chunkTable(st);
        renderChunkModal(root, st);
        W.toast('问答已保存 · 需重新向量化后影响检索');
      });
      W.delegate(root, 'click', '[data-chstatus]', function () {
        var c = chunksOf(st).filter(function (x) { return x.key === st.chunkSel; })[0];
        if (!c) return;
        var next = c.status === 'off' ? 'indexed' : 'off';
        if (!st.chunkEdits[c.key]) st.chunkEdits[c.key] = {};
        st.chunkEdits[c.key].status = next;
        var b = W.$(root, '#kb-chunk-body'); if (b) b.innerHTML = chunkTable(st);
        renderChunkModal(root, st);
        W.toast(next === 'off' ? '分块已停用 · 不再参与召回' : '分块已启用 · 参与召回');
      });
      W.delegate(root, 'click', '[data-chrevec]', function () {
        W.toast('已提交重新向量化：' + st.chunkSel + ' · ' + st.emb);
      });
      W.delegate(root, 'click', '[data-chcopy]', function () {
        var key = st.chunkSel;
        try { if (navigator.clipboard) navigator.clipboard.writeText(key); } catch (err) { /* file:// 下可能受限 */ }
        W.toast('已复制索引名：' + key);
      });
      W.delegate(root, 'click', '[data-rmtag]', function (e, t) {
        var d = currentDoc(st), tag = t.getAttribute('data-rmtag');
        if (!d) return;
        d.tags = d.tags.filter(function (x) { return x !== tag; });
        refresh(root, st, false); W.toast('已移除标签：' + tag);
      });
      W.delegate(root, 'click', '[data-ver]', function (e, t) {
        W.toast('已创建回滚任务：' + t.getAttribute('data-ver') + '（demo 模拟）');
      });

      W.delegate(root, 'change', '[data-enable]', function (e, t) {
        var id = t.getAttribute('data-enable');
        var d = DOCS.filter(function (x) { return x.id === id; })[0];
        if (!d) return;
        d.enabled = t.checked; syncStatus(root, st); refresh(root, st, false);
        W.toast(esc(d.name) + (d.enabled ? ' 已启用，参与召回' : ' 已停用，保留分段但不参与召回'));
      });
      W.delegate(root, 'change', '[data-check]', function (e, t) {
        st.checked[t.getAttribute('data-check')] = t.checked; refresh(root, st, false);
      });
      W.delegate(root, 'change', '[data-checkall]', function (e, t) {
        visibleDocs(st).forEach(function (d) { st.checked[d.id] = t.checked; });
        refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-batch]', function (e, t) {
        var a = t.getAttribute('data-batch');
        var ids = Object.keys(st.checked).filter(function (k) { return st.checked[k]; });
        if (a === 'clear') { st.checked = {}; refresh(root, st, false); return; }
        if (!ids.length) return;
        if (a === 'remove') {
          DOCS = DOCS.filter(function (d) { return ids.indexOf(d.id) < 0; });
          st.checked = {};
          if (ids.indexOf(st.sel) >= 0) st.sel = (docsOf(st)[0] || {}).id || '';
          W.toast('已移出 ' + ids.length + ' 篇文档');
        } else if (a === 'tag') {
          DOCS.forEach(function (d) {
            if (ids.indexOf(d.id) >= 0 && d.tags.indexOf('已复核') < 0) d.tags.push('已复核');
          });
          W.toast('已为 ' + ids.length + ' 篇文档打上「已复核」');
        } else {
          DOCS.forEach(function (d) {
            if (ids.indexOf(d.id) >= 0) { d.state = 'done'; d.chunks = d.chunks || 36; d.enabled = true; }
          });
          W.toast('已提交重新解析任务：' + ids.length + ' 篇');
        }
        syncStatus(root, st); rebuildFolders(root, st); refresh(root, st, false);
      });

      W.delegate(root, 'change', '[data-kparam]', function (e, t) {
        applyParam(root, st, t);
      });
      W.delegate(root, 'input', '[data-kparam]', function (e, t) {
        if (t.type === 'range') applyParam(root, st, t);
      });
      W.delegate(root, 'change', '[data-meta-key]', function (e, t) {
        st.metaKey = t.value; refresh(root, st, false);
      });
      W.delegate(root, 'input', '[data-meta-val]', function (e, t) { st.metaVal = t.value; });

      W.delegate(root, 'click', '[data-act]', function (e, t) {
        var a = t.getAttribute('data-act');
        if (a === 'kb' || a === 'newkb') return;
        if (a === 'sync') return W.toast('数据源增量同步已触发 · 3 个来源 · 检测到 1 处变更');
        if (a === 'preview') { refresh(root, st, false); return W.toast('已按新规则重新分段：' + chunkCount(st) + ' 块 · ' + st.chunkSize + ' tok'); }
        if (a === 'viewchunks' || a === 'docchunks') {
          if (a === 'docchunks') st.sel = t.getAttribute('data-id');
          st.tab = 'chunks'; st.chunkSel = null;
          W.$$(root, '[data-ktab]').forEach(function (x) { x.classList.toggle('on', x.getAttribute('data-ktab') === 'chunks'); });
          refresh(root, st, false); return;
        }
        if (a === 'addtag') {
          var d = currentDoc(st);
          if (!d) return;
          if (d.tags.indexOf('待复核') < 0) d.tags.push('待复核');
          refresh(root, st, false); return W.toast('已添加标签「待复核」');
        }
        if (a === 'reparse-one') {
          var d2 = currentDoc(st);
          if (!d2) return;
          d2.state = 'done'; d2.chunks = d2.chunks || 36; d2.warn = [];
          syncStatus(root, st); refresh(root, st, false); return W.toast('重新解析完成 · ' + d2.chunks + ' 个分段');
        }
        if (a === 'toggle-one') {
          var d3 = currentDoc(st);
          if (!d3) return;
          d3.enabled = !d3.enabled; syncStatus(root, st); refresh(root, st, false);
          return W.toast(d3.enabled ? '已启用' : '已停用');
        }
        if (a === 'docmenu') return W.toast('文档操作：预览 / 下载原件 / 查看解析日志 / 删除');
        if (a === 'apply-meta') {
          var key = st.metaKey === 'sens' ? 'sens' : st.metaKey;
          var n = docsOf(st).filter(function (d) { return String(d[key] || '').indexOf(st.metaVal) >= 0; }).length;
          refresh(root, st, false);
          return W.toast('元数据过滤已应用 · 候选文档从 ' + docsOf(st).length + ' 收敛到 ' + n + ' 篇');
        }
        if (a === 'reindex') {
          if (st.pipeRunning) return;
          st.pipeRunning = true; st.pipe = 0; refreshPipe(root, st);
          var timer = setInterval(function () {
            if (!root.isConnected) { clearInterval(timer); st.pipeRunning = false; return; }
            st.pipe++; refreshPipe(root, st);
            if (st.pipe >= 4) {
              clearInterval(timer); st.pipeRunning = false;
              W.toast('重新索引完成 · 4 / 4 阶段 · 索引已更新');
            }
          }, 300);
          return;
        }
        if (a === 'upload') {
          st.uploadN++;
          var id = 'd_new' + st.uploadN;
          DOCS.push({
            id: id, kb: st.kb, name: '新建文档_' + st.uploadN + '.pdf', type: 'PDF', folder: '待归档',
            state: 'parsing', chunks: 0, hits: 0, size: '318 KB', updated: '刚刚', enabled: true,
            tags: ['新导入'], owner: '我', ver: 'v1', sens: '内部', warn: []
          });
          st.sel = id; st.filter = 'all'; st.q = ''; st.folder = 'all';
          syncStatus(root, st); rebuildFolders(root, st); refresh(root, st, true);
          W.toast('已上传 1 篇文档，进入解析队列');
          setTimeout(function () {
            if (!root.isConnected) return;
            var nd = DOCS.filter(function (x) { return x.id === id; })[0];
            if (nd) { nd.state = 'done'; nd.chunks = 42; syncStatus(root, st); refresh(root, st, false); }
            W.toast('解析完成 · 42 个分段已写入索引');
          }, 850);
          return;
        }
      });
      syncStatus(root, st);
    },
    onShow: function (root) { refresh(root, stateOf(root), true); }
  });

  function applyParam(root, st, t) {
    var k = t.getAttribute('data-kparam');
    if (k === 'metaFilter') { st.metaFilter = t.checked; W.toast('元数据过滤已' + (st.metaFilter ? '开启' : '关闭')); return; }
    if (k === 'chunkSize' || k === 'overlap') { st[k] = +t.value; }
    else st[k] = t.value;
    var c = W.$(root, '#kb-v-c'), o = W.$(root, '#kb-v-o');
    if (c) c.textContent = st.chunkSize + ' tok';
    if (o) o.textContent = st.overlap + ' tok';
    refresh(root, st, false);
  }
  function syncStatus(root, st) {
    var set = function (sel, v) { var e = W.$(root, sel); if (e) e.textContent = v; };
    var all = docsOf(st), chunks = 0;
    all.forEach(function (d) { chunks += d.chunks; });
    set('#kb-s-space', W.spacesOf('kb')[st.space].name);
    set('#kb-s-kb', (currentAsset(st) || {}).name || '');
    set('#kb-s-docs', all.length);
    set('#kb-s-chunks', chunks.toLocaleString());
  }
  function rebuildFolders(root, st) {
    var box = W.$(root, '[data-folder="all"]');
    if (!box || !box.parentNode) return;
    var folders = allFolders(st);
    box.parentNode.innerHTML =
      '<div class="kb-folder' + (st.folder === 'all' ? ' on' : '') + '" data-folder="all">▸ 全部文档 <span class="c">' + docsOf(st).length + '</span></div>' +
      folders.map(function (f) {
        var n = docsOf(st).filter(function (d) { return d.folder === f; }).length;
        return '<div class="kb-folder' + (st.folder === f ? ' on' : '') + '" data-folder="' + esc(f) + '">▸ ' + esc(f) + ' <span class="c">' + n + '</span></div>';
      }).join('');
    var hint = W.$(root, '#kb-folder-hint');
    if (hint) hint.textContent = st.folder === 'all' ? '全部' : st.folder;
  }
})();
