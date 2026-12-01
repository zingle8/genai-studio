/* RAG 视图 — 参考 RAGFlow / Dify / FastGPT / AnythingLLM 的界面范式
   范式：左侧知识库与文档｜中间检索测试 / 对话 / 分块 / 工作流｜右侧可调参数与指标
   核心交互：TopK / 阈值 / 混合权重 / Rerank 变化会实时重算召回结果 */
(function () {
  'use strict';
  var W = window.UIWB, esc = W.esc;

  var STYLE = '<style>' +
    '.rag-query{display:flex;gap:8px;padding:12px;background:#fff;border-bottom:1px solid var(--line2)}' +
    '.rag-pipe{display:flex;align-items:center;gap:6px;padding:9px 12px;background:#fbfcff;border-bottom:1px solid var(--line2);flex-wrap:wrap;font-size:11px}' +
    '.rag-pipe .p{background:#fff;border:1px solid var(--line);border-radius:5px;padding:4px 8px;color:var(--muted)}' +
    '.rag-pipe .arw{color:var(--faint)}' +
    '.rag-pipe .ms{margin-left:auto;color:var(--faint);font-variant-numeric:tabular-nums}' +
    '.rag-hit{border:1px solid var(--line);border-radius:8px;background:#fff;margin-bottom:9px;transition:.15s;overflow:hidden}' +
    '.rag-hit:hover{border-color:#c6b8ef;box-shadow:var(--shadow)}' +
    '.rag-hit-h{display:flex;align-items:center;gap:8px;padding:9px 11px;cursor:pointer}' +
    '.rag-hit-h .rank{width:20px;height:20px;border-radius:5px;background:#f1eaff;color:#7c3aed;font-size:11px;font-weight:700;display:grid;place-items:center;flex:0 0 20px}' +
    '.rag-hit-h .sc{margin-left:auto;font-weight:700;color:#7c3aed;font-variant-numeric:tabular-nums}' +
    '.rag-hit-b{padding:0 11px 10px;font-size:12px;line-height:1.7;color:#3a4861;border-top:1px dashed var(--line2);padding-top:9px;display:none}' +
    '.rag-hit.open .rag-hit-b{display:block}' +
    '.rag-hit-b .scores{display:flex;gap:14px;margin-top:9px;font-size:10.5px;color:var(--muted);font-variant-numeric:tabular-nums}' +
    '.rag-seg{display:inline-block;border-radius:3px;padding:0 3px;margin:0 1px}' +
    '.rag-chat{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:14px}' +
    '.rag-msg{display:flex;gap:10px;max-width:86%}' +
    '.rag-msg .av{width:26px;height:26px;border-radius:7px;flex:0 0 26px;display:grid;place-items:center;font-size:11px;font-weight:700}' +
    '.rag-msg.u .av{background:#e8f0ff;color:#2563eb}.rag-msg.a .av{background:#f1eaff;color:#7c3aed}' +
    '.rag-msg .bub{background:#fff;border:1px solid var(--line);border-radius:9px;padding:10px 12px;font-size:12.5px;line-height:1.75}' +
    '.rag-msg.u{align-self:flex-end;flex-direction:row-reverse}.rag-msg.u .bub{background:#eef4ff;border-color:#dce8ff}' +
    '.rag-cite{display:inline-block;background:#f1eaff;color:#7c3aed;border-radius:4px;padding:0 5px;font-size:10.5px;font-weight:700;cursor:pointer;margin:0 2px}' +
    '.rag-cite-card{border-left:2px solid #7c3aed;background:#faf7ff;padding:8px 10px;font-size:11.5px;line-height:1.65;color:#4a4266;margin-top:8px;border-radius:0 6px 6px 0}' +
    '.rag-chunkbar{display:flex;flex-wrap:wrap;gap:2px;line-height:1.9;font-size:12px;color:#3a4861}' +
    '.rag-chunkbar span{border-radius:3px;padding:1px 0;transition:.2s}' +
    '.rag-wf{width:100%;height:100%;min-height:300px}' +
    '.rag-wf .node{cursor:pointer}' +
    '.rag-wf .node rect{transition:.15s}' +
    '.rag-wf .node:hover rect{stroke:#7c3aed;stroke-width:2}' +
    '.rag-wf .node.on rect{stroke:#7c3aed;stroke-width:2.4;fill:#f7f2ff}' +
    '.rag-wf .edge{stroke:#b7c3d6;stroke-width:1.6;fill:none}' +
    '.rag-wf .lbl{fill:#eaf6ff}' +
    '</style>';

  var KBS = [
    { name: '睡眠健康知识库', docs: 12, chunks: 1842, color: '#7c3aed' },
    { name: '产品与药浴包手册', docs: 8,  chunks: 936,  color: '#2563eb' },
    { name: '客服 FAQ 与话术', docs: 23, chunks: 2104, color: '#0d9488' }
  ];
  var DOCS = [
    { name: '睡眠评估说明.md', type: 'MD', chunks: 38, state: 'done' },
    { name: '药浴包使用指南.pdf', type: 'PDF', chunks: 126, state: 'done' },
    { name: '服务边界与合规须知.docx', type: 'DOCX', chunks: 44, state: 'done' },
    { name: '常见问答汇总.xlsx', type: 'XLSX', chunks: 88, state: 'parsing' },
    { name: '2026 回访记录.txt', type: 'TXT', chunks: 0, state: 'wait' }
  ];
  var CHUNKS = [
    { id: 'c_0142', doc: '药浴包使用指南.pdf', page: 12, tok: 186, kw: .91, vec: .88, rr: .95, text: '泡脚建议水温 38–42℃，单次时长 15–25 分钟，以微微出汗为宜；饭后 1 小时内、空腹及饮酒后不建议使用。' },
    { id: 'c_0187', doc: '睡眠评估说明.md', page: 3, tok: 142, kw: .86, vec: .93, rr: .92, text: '问卷结果按四档分层：不适合服务 / 适合付费课程 / 适合付费咨询 / 适合专属服务，分层结论仅用于服务适配性判断。' },
    { id: 'c_0203', doc: '服务边界与合规须知.docx', page: 7, tok: 164, kw: .94, vec: .79, rr: .90, text: '孕期、经期量多、发热或皮肤破损者建议暂缓使用药浴类服务；任何表述不得涉及诊断、治疗或疗效承诺。' },
    { id: 'c_0061', doc: '药浴包使用指南.pdf', page: 5, tok: 118, kw: .72, vec: .84, rr: .81, text: '使用前先做小面积皮肤测试，出现刺痛、红斑应立即停用并以清水冲洗；成分表见附录 A。' },
    { id: 'c_0311', doc: '睡眠评估说明.md', page: 9, tok: 205, kw: .68, vec: .90, rr: .86, text: '核心筛选模块含 6 项，覆盖睡眠作息、日间功能、女性生理状态专项（Q6 / Q6B / Q18B），用于识别需要先暂停服务的情形。' },
    { id: 'c_0248', doc: '常见问答汇总.xlsx', page: 2, tok: 96, kw: .83, vec: .71, rr: .78, text: '问：可以天天泡吗？答：建议按生活方式评估结果安排频次，连续使用期间注意观察皮肤与睡眠主观感受变化。' },
    { id: 'c_0098', doc: '药浴包使用指南.pdf', page: 18, tok: 132, kw: .61, vec: .76, rr: .70, text: '包装规格：每袋 30g，阴凉干燥处保存，保质期 18 个月；开封后建议 7 日内用完。' },
    { id: 'c_0356', doc: '服务边界与合规须知.docx', page: 11, tok: 154, kw: .55, vec: .80, rr: .66, text: '输出建议时统一采用「生活方式调整 / 服务适配」措辞，避免使用「改善失眠」「治疗」等医疗化表述。' }
  ];

  function stateOf(root) {
    if (!root._rag) root._rag = {
      kb: 0, tab: 'retrieval', q: '经期可以泡脚吗？需要注意什么？',
      topK: 5, threshold: .62, weight: .6, rerank: true, rrf: true,
      chunkSize: 512, overlap: 64, emb: 'bge-m3', open: null, cite: null, wfNode: 'retrieve'
    };
    return root._rag;
  }

  function compute(st) {
    var w = st.weight;
    return CHUNKS.map(function (c) {
      var base = c.kw * (1 - w) + c.vec * w;
      var score = st.rerank ? (base * .72 + c.rr * .28) : base;
      var fusion = st.rrf ? score + .012 : score;
      return { c: c, base: base, score: Math.min(.995, fusion), kw: c.kw, vec: c.vec };
    }).filter(function (x) { return x.score >= st.threshold; })
      .sort(function (a, b) { return b.score - a.score; })
      .slice(0, st.topK);
  }

  function hl(text, q) {
    var keys = ['泡脚', '经期', '水温', '服务', '适配', '孕期', '建议', '问卷'];
    var out = esc(text);
    keys.forEach(function (k) {
      if (q.indexOf(k) < 0) return;
      out = out.replace(new RegExp(k, 'g'), '<mark>' + k + '</mark>');
    });
    return out;
  }

  function hitsMarkup(st) {
    var hits = compute(st);
    if (!hits.length) return '<div class="empty">当前阈值 ' + st.threshold.toFixed(2) + ' 下没有命中的分块。<br>降低「相似度阈值」或调低混合检索权重试试。</div>';
    return hits.map(function (h, i) {
      var c = h.c, open = st.open === c.id;
      return '<div class="rag-hit' + (open ? ' open' : '') + '" data-hit="' + c.id + '">' +
        '<div class="rag-hit-h" data-hit-toggle="' + c.id + '">' +
          '<span class="rank">' + (i + 1) + '</span>' +
          '<span class="chip gray">' + esc(c.doc) + ' · P' + c.page + '</span>' +
          '<span class="mono faint">#' + c.id + ' · ' + c.tok + ' tok</span>' +
          '<span class="grow"></span>' +
          '<span class="bar" style="width:64px"><i style="width:' + (h.score * 100) + '%"></i></span>' +
          '<span class="sc">' + h.score.toFixed(3) + '</span>' +
        '</div>' +
        '<div class="rag-hit-b">' +
          '<div>' + hl(c.text, st.q) + '</div>' +
          '<div class="scores"><span>向量分 ' + h.vec.toFixed(2) + '</span><span>关键词分 ' + h.kw.toFixed(2) + '</span>' +
            '<span>融合 ' + (st.rrf ? 'RRF' : '加权') + '</span><span>' + (st.rerank ? 'Rerank 已启用' : '未重排') + '</span>' +
            '<span class="grow"></span><button class="btn sm" data-act="cite">引用此块</button></div>' +
        '</div></div>';
    }).join('');
  }

  function metricsMarkup(st) {
    var h = compute(st);
    var avg = h.length ? h.reduce(function (s, x) { return s + x.score; }, 0) / h.length : 0;
    return '<div class="stat"><b>' + h.length + '</b><span>命中分块 / TopK ' + st.topK + '</span></div>' +
      '<div class="stat"><b>' + (avg ? avg.toFixed(3) : '—') + '</b><span>平均相关度</span></div>' +
      '<div class="stat"><b>' + (58 + h.length * 7) + ' ms</b><span>召回耗时</span></div>' +
      '<div class="stat"><b>' + h.reduce(function (s, x) { return s + x.c.tok; }, 0) + '</b><span>送入上下文 Token</span></div>';
  }

  function pipeMarkup(st) {
    var names = ['Query', 'Embedding · ' + st.emb, st.rrf ? '混合召回 · RRF' : '混合召回 · 加权',
      st.rerank ? 'Rerank · bge-reranker' : '跳过 Rerank', 'TopK = ' + st.topK];
    return '<div class="rag-pipe">' + names.map(function (n, i) {
      return (i ? '<span class="arw">→</span>' : '') + '<span class="p">' + esc(n) + '</span>';
    }).join('') + '<span class="ms">pipeline 128 ms · 索引 1,842 chunks</span></div>';
  }

  function retrievalBody(st) {
    return '<div class="rag-query">' +
        '<input class="input grow" id="rag-q" value="' + esc(st.q) + '" placeholder="输入测试问题，检验召回质量…">' +
        '<button class="btn primary" data-act="search">' + W.ICONS.search + ' 检索测试</button>' +
      '</div>' +
      '<div class="row gap4 pad" style="background:#fff;border-bottom:1px solid var(--line2);padding-top:8px;padding-bottom:8px">' +
        '<span class="faint" style="font-size:11px">示例</span>' +
        ['经期可以泡脚吗？需要注意什么？', '水温多少合适？', '哪些情况不建议服务？', '四档分层怎么判定？']
          .map(function (q) { return '<button class="chip line" data-q="' + esc(q) + '" style="cursor:pointer">' + esc(q) + '</button>'; }).join('') +
      '</div>' +
      '<div id="rag-pipe">' + pipeMarkup(st) + '</div>' +
      '<div class="scroll-y pad" style="background:#fafbfe" id="rag-hits">' + hitsMarkup(st) + '</div>';
  }

  function chatBody(st) {
    var c1 = CHUNKS[0], c2 = CHUNKS[2];
    return '<div class="rag-chat" id="rag-chat">' +
      '<div class="rag-msg u"><div class="av">我</div><div class="bub">经期可以泡脚吗？需要注意什么？</div></div>' +
      '<div class="rag-msg a"><div class="av">AI</div><div class="bub">' +
        '按现有知识库，建议先区分经期状态与个体感受，再做<b>生活方式与服务适配性判断</b>：' +
        '① 经期量多或明显不适时建议暂缓使用药浴类服务 <span class="rag-cite" data-cite="c_0203">[1]</span>；' +
        '② 若选择泡脚，水温控制在 38–42℃、时长 15–25 分钟，避免饭后或空腹 <span class="rag-cite" data-cite="c_0142">[2]</span>。' +
        '以上为生活方式建议，不构成诊断或治疗意见。' +
        (st.cite ? '<div class="rag-cite-card"><b>引用原文 · ' + (st.cite === 'c_0203' ? c2 : c1).doc + ' P' +
          (st.cite === 'c_0203' ? c2.page : c1.page) + '</b><br>' + esc(st.cite === 'c_0203' ? c2.text : c1.text) + '</div>' : '') +
      '</div></div>' +
      '<div class="row" style="gap:6px;align-self:flex-start;margin-left:36px">' +
        '<span class="faint" style="font-size:11px">接地引用：2 条 · 置信度 0.92 · 未命中时拒答</span></div>' +
      '</div>' +
      '<div class="rag-query" style="border-top:1px solid var(--line);border-bottom:0">' +
        '<input class="input grow" id="rag-chat-q" placeholder="继续提问…（回车发送）">' +
        '<button class="btn primary" data-act="send">发送</button></div>';
  }

  var SEG_COLORS = ['#ede4ff', '#dff0ff', '#e4f7ee', '#fff0d9'];
  function chunkBody(st) {
    var src = '本问卷用于评估生活方式与服务适配性，不构成医学诊断或治疗建议。问卷结果按四档分层，分别对应不适合服务、适合付费课程、适合付费咨询与适合专属服务。';
    src += '核心筛选模块包含睡眠作息、日间功能与女性生理状态专项问题，用于识别需要先暂停服务的情形。';
    src += '泡脚建议水温 38–42℃，单次时长 15–25 分钟，以微微出汗为宜；使用后注意观察皮肤与睡眠主观感受变化。';
    var size = Math.max(12, Math.round(st.chunkSize / 12));
    var segs = '', idx = 0;
    for (var i = 0; i < src.length; i += size) {
      segs += '<span style="background:' + SEG_COLORS[idx % 4] + ';box-shadow:inset 0 -2px 0 ' +
        ['#7c3aed', '#2563eb', '#0d9488', '#d98a0b'][idx % 4] + '" title="chunk ' + (idx + 1) + '">' +
        esc(src.slice(i, i + size)) + '</span>';
      idx++;
    }
    return '<div class="scroll-y pad" style="background:#fff">' +
      '<div class="row" style="margin-bottom:10px"><b class="grow">分块可视化 · 睡眠评估说明.md</b>' +
        '<span class="faint">chunk size ' + st.chunkSize + ' tok · overlap ' + st.overlap + ' tok · 共 ' + idx + ' 块</span></div>' +
      '<div class="rag-chunkbar" style="border:1px solid var(--line);border-radius:7px;padding:11px;margin-bottom:14px">' + segs + '</div>' +
      '<div class="notice" style="margin-bottom:12px"><b>为什么分块可干预</b>：RAGFlow / FastGPT 都把切分结果暴露出来，让人检查关键信息是否被切断。拖动右侧「Chunk Size」滑块，上面的色块会实时重新切分。</div>' +
      '<table class="tbl"><thead><tr><th>Chunk ID</th><th>文档</th><th>Tokens</th><th>策略</th><th>状态</th></tr></thead><tbody>' +
      CHUNKS.slice(0, 6).map(function (c) {
        return '<tr class="click" data-chunkrow="' + c.id + '"><td class="mono">#' + c.id + '</td><td>' + esc(c.doc) +
          '</td><td>' + c.tok + '</td><td>语义切分</td><td><span class="chip green">已索引</span></td></tr>';
      }).join('') + '</tbody></table><div id="rag-chunk-detail"></div></div>';
  }

  var WF_NODES = [
    { id: 'start', x: 24, y: 118, w: 108, h: 48, t: '开始', s: '用户输入' },
    { id: 'rewrite', x: 158, y: 118, w: 118, h: 48, t: '问题改写', s: 'LLM · 多轮指代' },
    { id: 'retrieve', x: 302, y: 118, w: 130, h: 48, t: '知识库检索', s: '混合召回 TopK' },
    { id: 'rerank', x: 458, y: 118, w: 118, h: 48, t: 'Rerank', s: 'bge-reranker' },
    { id: 'llm', x: 602, y: 118, w: 120, h: 48, t: 'LLM 生成', s: '带引用约束' },
    { id: 'end', x: 330, y: 232, w: 130, h: 42, t: '结束 / 输出', s: '答案 + 引用' }
  ];
  var WF_CFG = {
    start: ['输入变量', 'query: string · 必填', '会话变量', 'history: array'],
    rewrite: ['模型', 'qwen2.5-7b-instruct', '提示词', '结合 history 补全指代，输出独立问题', '失败策略', '回退原始 query'],
    retrieve: ['知识库', '睡眠健康知识库 + 产品与药浴包手册', '检索模式', '语义 + 关键词（RRF 融合）', 'TopK', '5', '相似度阈值', '0.62'],
    rerank: ['模型', 'bge-reranker-v2-m3', '输入', '召回 chunk 列表', '输出', '按相关度重排后的前 N 条'],
    llm: ['模型', 'deepseek-chat', '温度', '0.2', '约束', '仅依据召回片段作答，必须标注引用编号', '拒答', '无命中时输出「知识库中未找到依据」'],
    end: ['输出字段', 'answer / citations / confidence', '后处理', '合规词表过滤（诊断、疗效类措辞）']
  };

  function wfBody(st) {
    var edges = [
      [132, 142, 158, 142], [276, 142, 302, 142], [432, 142, 458, 142], [576, 142, 602, 142], [662, 166, 662, 253, 460, 253]
    ];
    var paths = edges.map(function (e) {
      return '<path class="edge" d="M' + e[0] + ' ' + e[1] + ' L' + e[2] + ' ' + e[3] +
        (e.length > 4 ? ' L' + e[4] + ' ' + e[5] : '') + '" marker-end="url(#rag-arrow)"/>';
    }).join('');
    var nodes = WF_NODES.map(function (n) {
      return '<g class="node' + (st.wfNode === n.id ? ' on' : '') + '" data-wf="' + n.id + '">' +
        '<rect x="' + n.x + '" y="' + n.y + '" width="' + n.w + '" height="' + n.h + '" rx="8" fill="#fff" stroke="#d7dfec" stroke-width="1.4"/>' +
        '<rect x="' + n.x + '" y="' + n.y + '" width="4" height="' + n.h + '" rx="2" fill="#7c3aed"/>' +
        '<text x="' + (n.x + 13) + '" y="' + (n.y + 21) + '" font-size="12.5" font-weight="600" fill="#16223a">' + esc(n.t) + '</text>' +
        '<text x="' + (n.x + 13) + '" y="' + (n.y + 37) + '" font-size="10.5" fill="#6b7a91">' + esc(n.s) + '</text>' +
      '</g>';
    }).join('');
    var cfg = WF_CFG[st.wfNode] || [];
    var kv = '';
    for (var i = 0; i < cfg.length; i += 2) kv += '<div>' + esc(cfg[i]) + '</div><div>' + esc(cfg[i + 1]) + '</div>';
    return '<div class="stage" style="flex:1"><div class="stage-toolbar"><div class="float-card">' +
        '<span class="chip">工作流</span><b>知识库问答 · v3</b><span class="faint">拖拽节点可编排（demo 支持点击配置）</span></div>' +
        '<div class="sp"></div><button class="btn sm" data-act="wf-run">▶ 调试运行</button></div>' +
        '<svg class="rag-wf" viewBox="0 0 760 300" preserveAspectRatio="xMidYMid meet">' +
        '<defs><marker id="rag-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">' +
        '<path d="M0 0L8 4L0 8z" fill="#b7c3d6"/></marker></defs>' + paths + nodes + '</svg></div>' +
      '<div style="flex:0 0 128px;background:#fff;border-top:1px solid var(--line);padding:10px 14px;overflow:auto">' +
        '<div class="row" style="margin-bottom:6px"><b style="font-size:12px">节点配置 · ' +
          esc((WF_NODES.filter(function (n) { return n.id === st.wfNode; })[0] || {}).t) + '</b>' +
          '<span class="grow"></span><span class="chip gray">点击画布节点切换</span></div>' +
        '<div class="kv">' + kv + '</div></div>';
  }

  function mainBody(st) {
    if (st.tab === 'retrieval') return retrievalBody(st);
    if (st.tab === 'chat') return chatBody(st);
    if (st.tab === 'chunks') return chunkBody(st);
    return wfBody(st);
  }

  W.register('rag', {
    name: 'RAG 检索增强',
    desc: '文档→分块→召回→接地引用',
    refs: 'RAGFlow · Dify · FastGPT · AnythingLLM',
    accent: '#7c3aed', soft: '#f1eaff', icon: W.ICONS.rag,
    title: 'ContextFlow · RAG 控制台',
    subtitle: '检索测试 / 分块干预 / 引用溯源 · 参考 RAGFlow · Dify · FastGPT',
    html: function () {
      var st = { kb: 0, tab: 'retrieval', q: '经期可以泡脚吗？需要注意什么？', topK: 5, threshold: .62,
        weight: .6, rerank: true, rrf: true, chunkSize: 512, overlap: 64, emb: 'bge-m3', open: null, cite: null, wfNode: 'retrieve' };
      return STYLE + W.shell('rag', {
        topTools:
          '<span class="faint">知识库</span><select class="select" style="width:172px" data-act="kb">' +
            KBS.map(function (k, i) { return '<option value="' + i + '">' + esc(k.name) + '</option>'; }).join('') + '</select>' +
          '<span class="chip green"><span class="dot" style="background:#16a34a"></span> 索引就绪</span>' +
          '<span class="chip gray">Embedding · bge-m3</span>' +
          '<button class="btn" data-act="ingest">' + W.ICONS.plus + ' 导入数据</button>',
        topActions: '<button class="btn" data-act="log">调用日志</button><button class="btn primary" data-act="publish">发布为 API</button>',
        left:
          '<div class="sec-title">知识库</div>' +
          KBS.map(function (k, i) {
            return '<div class="list-item' + (st.kb === i ? ' on' : '') + '" data-kb="' + i + '">' +
              '<span class="dot" style="background:' + k.color + '"></span>' +
              '<div class="li-main"><div class="li-t">' + esc(k.name) + '</div>' +
              '<div class="li-s">' + k.docs + ' 文档 · ' + k.chunks.toLocaleString() + ' chunks</div></div></div>';
          }).join('') +
          '<div class="panel-h" style="margin-top:8px">数据集 <span class="hint">' + DOCS.length + ' 个文件</span></div>' +
          DOCS.map(function (d) {
            var c = d.state === 'done' ? '<span class="chip green">已解析</span>' :
              d.state === 'parsing' ? '<span class="chip orange">解析中</span>' : '<span class="chip gray">待处理</span>';
            return '<div class="list-item" data-rdoc="' + esc(d.name) + '"><div class="li-main">' +
              '<div class="li-t">' + esc(d.name) + '</div><div class="li-s">' + d.type + ' · ' + d.chunks + ' chunks</div></div>' + c + '</div>';
          }).join('') +
          '<div class="panel-h" style="margin-top:8px">数据源</div>' +
          '<div class="panel-b row wrap gap4">' +
            '<span class="chip line">本地文件</span><span class="chip line">网页链接</span>' +
            '<span class="chip line">API 数据集</span><span class="chip line">飞书 / 语雀</span></div>' +
          '<div class="notice" style="margin:10px;border-left-color:#7c3aed"><b>接地引用</b>：生成答案时把结论绑定到原始文档片段，每个角标都能回看出处，这是 RAG 界面区别于普通聊天框的关键。</div>',
        main:
          '<div class="tabs">' +
            [['retrieval', '检索测试'], ['chat', '对话问答'], ['chunks', '分块管理'], ['workflow', '工作流编排']]
              .map(function (t) { return '<button class="tab' + (st.tab === t[0] ? ' on' : '') + '" data-mtab="' + t[0] + '">' + t[1] + '</button>'; }).join('') +
            '<span class="grow"></span><span class="faint" style="font-size:11px">知识库：' + esc(KBS[st.kb].name) + '</span>' +
          '</div>' +
          '<div id="rag-mainbody" style="flex:1;min-height:0;display:flex;flex-direction:column">' + mainBody(st) + '</div>',
        right:
          '<div class="panel-h">检索参数 <span class="hint">实时生效</span></div>' +
          '<div class="panel-b">' +
            '<div class="field"><label>Embedding 模型</label><select class="select" data-param="emb">' +
              '<option value="bge-m3">bge-m3</option><option value="text-embedding-3">text-embedding-3</option>' +
              '<option value="nomic-embed">nomic-embed-text</option></select></div>' +
            '<div class="field"><label>语义 / 关键词权重 <b id="rag-v-w">向量 60%</b></label>' +
              '<input type="range" min="0" max="100" value="60" data-param="weight"></div>' +
            '<div class="field"><label>TopK <b id="rag-v-k">5</b></label>' +
              '<input type="range" min="1" max="8" value="5" data-param="topK"></div>' +
            '<div class="field"><label>相似度阈值 <b id="rag-v-t">0.62</b></label>' +
              '<input type="range" min="30" max="95" value="62" data-param="threshold"></div>' +
            '<div class="field"><label>Chunk Size <b id="rag-v-c">512 tok</b></label>' +
              '<input type="range" min="128" max="1024" step="64" value="512" data-param="chunkSize"></div>' +
            '<div class="field"><label>Overlap <b id="rag-v-o">64 tok</b></label>' +
              '<input type="range" min="0" max="256" step="16" value="64" data-param="overlap"></div>' +
            '<div class="switch-row"><span>Rerank 重排</span><label class="switch"><input type="checkbox" checked data-param="rerank"><i></i></label></div>' +
            '<div class="switch-row"><span>RRF 多路融合</span><label class="switch"><input type="checkbox" checked data-param="rrf"><i></i></label></div>' +
            '<div class="switch-row"><span>无命中时拒答</span><label class="switch"><input type="checkbox" checked><i></i></label></div>' +
          '</div>' +
          '<div class="panel-h">本次召回指标</div>' +
          '<div class="panel-b"><div class="stat-grid" id="rag-metrics">' + metricsMarkup(st) + '</div></div>' +
          '<div class="panel-h">链路位置</div>' +
          '<div class="panel-b"><div class="notice" style="border-left-color:#0d9488">' +
            'RAG 处理的是<b>非结构化文档片段</b>；若需要跨文档的实体关系推理，下一步接入<b>知识图谱</b>，用本体层约束图谱的类别与关系。' +
          '</div></div>',
        status:
          '<span>向量库 <b>Milvus 2.5</b></span><span>索引 <b>1,842 chunks</b></span>' +
          '<span>混合检索 <b>BM25 + HNSW</b></span><span>解析队列 <b>1 / 0</b></span>' +
          '<span class="sp"><span class="dot" style="background:#16a34a"></span> 服务正常 · 平均 128 ms</span>'
      });
    },
    mount: function (root) {
      var st = stateOf(root);

      W.delegate(root, 'click', '[data-mtab]', function (e, t) {
        st.tab = t.getAttribute('data-mtab');
        W.$$(root, '[data-mtab]').forEach(function (x) { x.classList.toggle('on', x === t); });
        W.$('#rag-mainbody', root).innerHTML = mainBody(st);
      });
      W.delegate(root, 'click', '[data-kb]', function (e, t) {
        st.kb = +t.getAttribute('data-kb');
        W.$$(root, '[data-kb]').forEach(function (x) { x.classList.toggle('on', x === t); });
        W.$(root, '[data-act="kb"]').value = st.kb;
        W.toast('切换知识库：' + KBS[st.kb].name);
      });
      W.delegate(root, 'click', '[data-q]', function (e, t) {
        st.q = t.getAttribute('data-q');
        W.$(root, '#rag-q').value = st.q;
        refresh(root, st); W.toast('已重新召回');
      });
      W.delegate(root, 'click', '[data-hit-toggle]', function (e, t) {
        var id = t.getAttribute('data-hit-toggle');
        st.open = st.open === id ? null : id;
        W.$(root, '#rag-hits').innerHTML = hitsMarkup(st);
      });
      W.delegate(root, 'click', '[data-cite]', function (e, t) {
        st.cite = st.cite === t.getAttribute('data-cite') ? null : t.getAttribute('data-cite');
        W.$('#rag-mainbody', root).innerHTML = mainBody(st);
      });
      W.delegate(root, 'click', '[data-chunkrow]', function (e, t) {
        var id = t.getAttribute('data-chunkrow');
        var c = CHUNKS.filter(function (x) { return x.id === id; })[0];
        var box = W.$(root, '#rag-chunk-detail');
        if (box) box.innerHTML = '<div class="notice" style="margin-top:10px"><b>#' + id + ' · ' + esc(c.doc) + ' P' + c.page +
          '</b><br>' + esc(c.text) + '</div>';
      });
      W.delegate(root, 'click', '[data-wf]', function (e, t) {
        st.wfNode = t.getAttribute('data-wf');
        W.$('#rag-mainbody', root).innerHTML = mainBody(st);
      });

      W.delegate(root, 'input', '[data-param]', function (e, t) {
        var k = t.getAttribute('data-param');
        if (t.type === 'checkbox') st[k] = t.checked;
        else {
          var v = +t.value;
          if (k === 'weight') st.weight = v / 100;
          else if (k === 'threshold') st.threshold = v / 100;
          else if (k === 'emb') st.emb = t.value;
          else st[k] = v;
        }
        syncLabels(root, st); refresh(root, st);
      });
      W.delegate(root, 'change', '[data-param="emb"]', function (e, t) { st.emb = t.value; refresh(root, st); });
      W.delegate(root, 'change', '[data-act="kb"]', function (e, t) { st.kb = +t.value; W.toast('知识库：' + KBS[st.kb].name); });

      W.delegate(root, 'click', '[data-act]', function (e, t) {
        var a = t.getAttribute('data-act');
        if (a === 'search') {
          var q = W.$(root, '#rag-q');
          if (q) st.q = q.value || st.q;
          refresh(root, st); W.toast('检索完成 · 命中 ' + compute(st).length + ' 个分块'); return;
        }
        if (a === 'send') {
          var inp = W.$(root, '#rag-chat-q');
          if (inp && inp.value.trim()) {
            var chat = W.$(root, '#rag-chat');
            var d = document.createElement('div');
            d.className = 'rag-msg u'; d.innerHTML = '<div class="av">我</div><div class="bub">' + esc(inp.value.trim()) + '</div>';
            chat.appendChild(d);
            var a2 = document.createElement('div');
            a2.className = 'rag-msg a';
            a2.innerHTML = '<div class="av">AI</div><div class="bub">已基于知识库召回 ' + compute(st).length +
              ' 个片段生成回答（demo 模拟）。实际系统会把引用编号 <span class="rag-cite">[1]</span> 绑定到原文分块。</div>';
            chat.appendChild(a2); inp.value = ''; chat.scrollTop = chat.scrollHeight; return;
          }
          return;
        }
        if (a === 'cite') return W.toast('已插入引用角标到答案');
        if (a === 'wf-run') return W.toast('工作流调试完成 · 6 节点 · 312 ms');
        if (a === 'ingest') return W.toast('打开数据导入向导（支持 PDF / DOCX / XLSX / 网页）');
        if (a === 'publish') return W.toast('已生成 API Endpoint：/v1/chat/completions');
        if (a === 'log') return W.toast('调用日志：近 24h 1,284 次 · 平均 128 ms');
      });
    },
    onShow: function (root) { refresh(root, stateOf(root)); }
  });

  function syncLabels(root, st) {
    var map = {
      '#rag-v-w': '向量 ' + Math.round(st.weight * 100) + '%',
      '#rag-v-k': st.topK, '#rag-v-t': st.threshold.toFixed(2),
      '#rag-v-c': st.chunkSize + ' tok', '#rag-v-o': st.overlap + ' tok'
    };
    Object.keys(map).forEach(function (k) { var e = W.$(root, k); if (e) e.textContent = map[k]; });
  }

  function refresh(root, st) {
    var hits = W.$(root, '#rag-hits'), pipe = W.$(root, '#rag-pipe'), met = W.$(root, '#rag-metrics');
    if (hits) hits.innerHTML = hitsMarkup(st);
    if (pipe) pipe.innerHTML = pipeMarkup(st);
    if (met) met.innerHTML = metricsMarkup(st);
    if (st.tab === 'chunks' && W.$(root, '#rag-chunk-detail')) W.$('#rag-mainbody', root).innerHTML = mainBody(st);
  }
})();
