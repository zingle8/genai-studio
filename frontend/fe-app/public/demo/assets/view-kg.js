/* 知识图谱视图 — 参考 Neo4j Bloom / NebulaGraph Studio / GraphXR 的界面范式
   范式：搜索栏 + 图例面板 + 图形场景(Scene) + 卡片列表(Inspector) + 布局菜单 + 小地图
   与本体视图的区别：这里放的是 ABox 实例数据（实体 / 三元组），不是 TBox 类与公理 */
(function () {
  'use strict';
  var W = window.UIWB, esc = W.esc;

  var STYLE = '<style>' +
    '.kg-map{width:100%;height:100%;display:block;cursor:grab}' +
    '.kg-map.dragging{cursor:grabbing}' +
    '.kg-node{cursor:pointer}' +
    '.kg-node circle{stroke:#fff;stroke-width:2;transition:opacity .15s}' +
    '.kg-node text{font-size:11px;fill:#26334a;font-weight:600;paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round;pointer-events:none}' +
    '.kg-node.dim{opacity:.22}' +
    '.kg-node.sel circle{stroke:#16223a;stroke-width:3}' +
    '.kg-edge{stroke:#c3cddd;stroke-width:1.3;transition:.15s}' +
    '.kg-edge.dim{opacity:.12}' +
    '.kg-edge.hot{stroke:#0d9488;stroke-width:2.4}' +
    '.kg-edge.path{stroke:#e0671b;stroke-width:3}' +
    '.kg-elabel{font-size:9.5px;fill:#7b8aa0;pointer-events:none;opacity:0;transition:.15s}' +
    '.kg-elabel.show{opacity:1}' +
    '.kg-legend-row{display:flex;align-items:center;gap:8px;padding:5px 12px;font-size:11.5px;cursor:pointer}' +
    '.kg-legend-row:hover{background:#f7fafe}' +
    '.kg-legend-row.off{opacity:.4}' +
    '.kg-legend-row .n{margin-left:auto;color:var(--faint);font-variant-numeric:tabular-nums}' +
    '.kg-minimap{position:absolute;right:12px;bottom:12px;width:150px;height:102px;background:rgba(255,255,255,.96);' +
      'border:1px solid var(--line);border-radius:8px;box-shadow:var(--shadow);padding:5px}' +
    '.kg-rel{display:flex;align-items:center;gap:7px;padding:6px 0;border-bottom:1px dashed var(--line2);font-size:11.5px;cursor:pointer}' +
    '.kg-rel:hover{color:var(--accent)}' +
    '.kg-rel:last-child{border-bottom:0}' +
    '.kg-rel .ar{color:var(--faint)}' +
    '</style>';

  var TYPES = [
    { key: 'person',  name: '客户 / 人',    color: '#e08a0c' },
    { key: 'service', name: '服务',         color: '#2563eb' },
    { key: 'product', name: '产品 / 药浴包', color: '#0d9488' },
    { key: 'state',   name: '状态 / 诉求',  color: '#dc4a63' },
    { key: 'concept', name: '概念 / 方案',  color: '#7c3aed' },
    { key: 'doc',     name: '文档 / 依据',  color: '#64748b' }
  ];
  var RELS = ['自述', '购买', '适配', '用于', '属于', '关联', '触发', '输出', '包含', '依据', '填写'];

  var NODES = [
    { id: 'n01', name: '张女士', type: 'person',  src: '问卷 Q1', conf: .99 },
    { id: 'n02', name: '李先生', type: 'person',  src: '问卷 Q1', conf: .98 },
    { id: 'n03', name: '泡脚药浴包', type: 'product', src: '产品库', conf: 1 },
    { id: 'n04', name: '泡澡药浴包', type: 'product', src: '产品库', conf: 1 },
    { id: 'n05', name: '睡前泡脚服务', type: 'service', src: '服务目录', conf: 1 },
    { id: 'n06', name: '付费咨询', type: 'service', src: '服务目录', conf: 1 },
    { id: 'n07', name: '付费课程', type: 'service', src: '服务目录', conf: 1 },
    { id: 'n08', name: '专属服务', type: 'service', src: '服务目录', conf: 1 },
    { id: 'n09', name: '不适合服务', type: 'service', src: '分层规则', conf: 1 },
    { id: 'n10', name: '入睡困难', type: 'state', src: '问卷 Q9', conf: .95 },
    { id: 'n11', name: '夜间易醒', type: 'state', src: '问卷 Q11', conf: .94 },
    { id: 'n12', name: '经期不适', type: 'state', src: '问卷 Q6B', conf: .92 },
    { id: 'n13', name: '日间困倦', type: 'state', src: '问卷 Q18', conf: .96 },
    { id: 'n14', name: '睡眠作息', type: 'concept', src: '本体映射', conf: 1 },
    { id: 'n15', name: '服务适配性判断', type: 'concept', src: '本体映射', conf: 1 },
    { id: 'n16', name: '四档分层', type: 'concept', src: '规则引擎', conf: 1 },
    { id: 'n17', name: '生活方式建议', type: 'concept', src: '方案库', conf: 1 },
    { id: 'n18', name: '睡眠评估说明.md', type: 'doc', src: '知识库', conf: 1 },
    { id: 'n19', name: '服务边界须知.docx', type: 'doc', src: '知识库', conf: 1 }
  ];
  var EDGES = [
    ['n01','n10','自述'], ['n01','n11','自述'], ['n01','n03','购买'], ['n01','n06','适配'], ['n01','n18','填写'],
    ['n02','n13','自述'], ['n02','n04','购买'], ['n02','n07','适配'],
    ['n03','n05','用于'], ['n04','n05','用于'], ['n05','n15','属于'],
    ['n10','n14','关联'], ['n11','n14','关联'], ['n13','n14','关联'], ['n12','n15','触发'],
    ['n15','n16','输出'], ['n16','n06','包含'], ['n16','n07','包含'], ['n16','n08','包含'],
    ['n16','n09','包含'], ['n15','n19','依据'], ['n17','n18','依据'], ['n15','n17','输出'],
    ['n06','n17','输出'], ['n08','n17','输出'], ['n14','n15','关联'], ['n18','n15','依据'], ['n02','n12','自述']
  ];

  var CUR_ST = null;
  function currentAsset(st) { return W.assetOf(st ? st.space : 0, 'kg', st ? st.asset : 0) || null; }
  function variantOf(st) { var a = currentAsset(st); return a ? (a.variant || 0) : 0; }
  function nodesOf(st) {
    st = st || CUR_ST;
    return NODES.slice(0, [NODES.length, 12, 16, 14][variantOf(st)] || NODES.length);
  }
  function edgesOf(st) {
    st = st || CUR_ST;
    var ids = {}; nodesOf(st).forEach(function (n) { ids[n.id] = 1; });
    return EDGES.filter(function (e) { return ids[e[0]] && ids[e[1]]; });
  }
  function assetsMarkup(st) {
    var list = W.assetsOf(st.space, 'kg');
    if (!list.length) return '<div class="empty" style="padding:14px 8px">该空间暂无图谱</div>';
    return list.map(function (a, i) {
      return '<div class="list-item' + (st.asset === i ? ' on' : '') + '" data-gasset="' + i + '">' +
        '<span class="dot" style="background:' + W.spacesOf('kg')[st.space].color + '"></span>' +
        '<div class="li-main"><div class="li-t">' + esc(a.name) + '</div>' +
        '<div class="li-s">' + esc(a.meta) + '</div></div></div>';
    }).join('');
  }
  function switchAsset(root, st, si, ai) {
    var a = W.assetOf(si, 'kg', ai);
    if (!a) {
      W.ctxSave('kg', st.space, st.asset, st);
      st.space = si; st.asset = 0;
      st.sel = ''; st.hidden = {}; st.path = null; st.query = ''; st.pos = null; st.spaceForm = null;
      CUR_ST = st;
      refreshKg(root, st);
      W.toast('空间「' + W.spacesOf('kg')[si].name + '」暂无图谱，可点上方「新建图谱名称」');
      return;
    }
    if (si === st.space && ai === st.asset) return;
    W.ctxSave('kg', st.space, st.asset, st);
    st.space = si; st.asset = ai;
    if (!W.ctxLoad('kg', si, ai, st)) {
      var d = { sel: 'n01', hidden: {}, layout: 'force', view: 'graph', zoom: 1,
        pan: { x: 0, y: 0 }, path: null, vb: { w: 900, h: 560 }, query: '' };
      for (var k in d) st[k] = W.clonePlain(d[k]);
    }
    st.space = si; st.asset = ai;
    st.pos = null; st.sel = nodesOf(st).some(function (n) { return n.id === st.sel; }) ? st.sel : (nodesOf(st)[0] || {}).id || '';
    CUR_ST = st;
    refreshKg(root, st);
    W.toast('空间「' + W.spacesOf('kg')[si].name + '」→ 图谱「' + a.name + '」');
  }
  function renderSpaceModal(root, st) {
    var m = W.$(root, '#kg-spacemodal');
    if (m) m.innerHTML = st.spaceForm ? W.spaceEditorMarkup('kg', st.spaceForm.si, st.spaceForm.mode) : '';
  }
  function refreshKg(root, st) {
    renderSpaceModal(root, st);
    var ctx = W.$(root, '#kg-ctx');
    if (ctx) ctx.innerHTML = W.contextBar('kg', st.space, st.asset, { kind: '图谱名称', icon: W.ICONS.kg });
    var as = W.$(root, '#kg-assets');
    if (as) as.innerHTML = assetsMarkup(st);
    var chip = W.$(root, '#kg-spacechip');
    if (chip) chip.innerHTML = '<span class="dot" style="background:' + W.spacesOf('kg')[st.space].color + '"></span> ' + esc(W.spacesOf('kg')[st.space].name);
    var txt = function (sel, v) { var e = W.$(root, sel); if (e) e.textContent = v; };
    txt('#kg-s-space', W.spacesOf('kg')[st.space].name);
    txt('#kg-s-name', (currentAsset(st) || {}).name || '');
    txt('#kg-s-n', nodesOf(st).length);
    txt('#kg-s-e', edgesOf(st).length);
    var leg = W.$(root, '#kg-legend'); if (leg) leg.innerHTML = legend(st);
    var insp = W.$(root, '#kg-inspector'); if (insp) insp.innerHTML = inspector(st);
    var body = W.$(root, '#kg-mainbody'); if (body) body.innerHTML = W.assetOf(st.space, 'kg', st.asset) ? mainBody(st) :
      '<div class="ctx-empty"><div class="ce-mark">' + W.ICONS.kg + '</div>' +
      '<div>当前空间「' + esc(W.spacesOf('kg')[st.space].name) + '」暂无图谱<br>' +
      '点击上方「新建图谱名称」导入节点与关系</div></div>';
    W.$$(root, '[data-layout]').forEach(function (x) { x.classList.toggle('on', x.getAttribute('data-layout') === st.layout); });
    redraw(root, st, true);
  }
  function typeOf(k) { return TYPES.filter(function (t) { return t.key === k; })[0] || TYPES[0]; }
  function nodeOf(id) { return NODES.filter(function (n) { return n.id === id; })[0]; }
  function deg(id) { return edgesOf().filter(function (e) { return e[0] === id || e[1] === id; }).length; }
  function seeded(i) { var x = Math.sin(i * 12.9898 + 3.17) * 43758.5453; return x - Math.floor(x); }

  function initialCtx() {
    var c = W.initialContext('kg');
    if (!c) return { space: 0, asset: 0 };
    var list = W.assetsOf(c.space, 'kg');
    return { space: c.space, asset: c.asset < list.length ? c.asset : 0 };
  }
  function stateOf(root) {
    if (!root._kg) {
      var c = initialCtx();
      root._kg = {
        space: c.space, asset: c.asset, spaceForm: null,
        sel: 'n01', hidden: {}, layout: 'force', view: 'graph', zoom: 1, pan: { x: 0, y: 0 },
        path: null, vb: { w: 900, h: 560 }, query: ''
      };
    }
    CUR_ST = root._kg;
    return root._kg;
  }

  function visibleNodes(st) {
    return nodesOf(st).filter(function (n) { return !st.hidden[n.type]; });
  }
  function visibleEdges(st) {
    var ids = {}; visibleNodes(st).forEach(function (n) { ids[n.id] = 1; });
    return edgesOf(st).filter(function (e) { return ids[e[0]] && ids[e[1]]; });
  }
  function neighbors(id) {
    var s = {}; edgesOf().forEach(function (e) { if (e[0] === id) s[e[1]] = 1; if (e[1] === id) s[e[0]] = 1; });
    return s;
  }
  function shortest(a, b) {
    var adj = {};
    edgesOf().forEach(function (e) {
      (adj[e[0]] = adj[e[0]] || []).push([e[1], e[2]]);
      (adj[e[1]] = adj[e[1]] || []).push([e[0], e[2]]);
    });
    var q = [[a]], seen = {}; seen[a] = 1;
    while (q.length) {
      var p = q.shift(), last = p[p.length - 1];
      if (last === b) return p;
      (adj[last] || []).forEach(function (nx) {
        if (!seen[nx[0]]) { seen[nx[0]] = 1; q.push(p.concat(nx[0])); }
      });
    }
    return null;
  }

  function layout(st) {
    var w = st.vb.w, h = st.vb.h, nodes = visibleNodes(st), edges = visibleEdges(st), i, j, e, a, b, dx, dy, d, f;
    var pos = {};
    nodes.forEach(function (n, k) {
      var ang = k / nodes.length * Math.PI * 2;
      pos[n.id] = { x: w / 2 + Math.cos(ang) * (w * .28) + (seeded(k) - .5) * 60,
                    y: h / 2 + Math.sin(ang) * (h * .30) + (seeded(k + 40) - .5) * 60,
                    vx: 0, vy: 0 };
    });
    if (st.layout === 'circular') {
      nodes.forEach(function (n, k) {
        var ang = k / nodes.length * Math.PI * 2;
        pos[n.id].x = w / 2 + Math.cos(ang) * Math.min(w, h) * .38;
        pos[n.id].y = h / 2 + Math.sin(ang) * Math.min(w, h) * .38;
      });
      return pos;
    }
    if (st.layout === 'hierarchy' || st.layout === 'grid') {
      var groups = {};
      nodes.forEach(function (n) { (groups[n.type] = groups[n.type] || []).push(n); });
      var keys = Object.keys(groups), cols = st.layout === 'grid' ? 5 : keys.length;
      if (st.layout === 'grid') {
        nodes.forEach(function (n, k) {
          pos[n.id].x = 90 + (k % cols) * ((w - 180) / (cols - 1));
          pos[n.id].y = 80 + Math.floor(k / cols) * ((h - 160) / Math.max(1, Math.ceil(nodes.length / cols) - 1));
        });
      } else {
        keys.forEach(function (key, ci) {
          groups[key].forEach(function (n, ri) {
            pos[n.id].x = 90 + ci * ((w - 180) / Math.max(1, keys.length - 1));
            pos[n.id].y = 80 + (ri + .5) * ((h - 160) / groups[key].length);
          });
        });
      }
      return pos;
    }
    // force-directed：斥力 + 弹簧 + 向心引力 + 阻尼
    var iters = 280, L = 118;
    for (var t = 0; t < iters; t++) {
      for (i = 0; i < nodes.length; i++) {
        a = pos[nodes[i].id];
        for (j = i + 1; j < nodes.length; j++) {
          b = pos[nodes[j].id];
          dx = a.x - b.x; dy = a.y - b.y; d = Math.max(12, Math.sqrt(dx * dx + dy * dy));
          f = 9000 / (d * d);
          a.vx += dx / d * f; a.vy += dy / d * f;
          b.vx -= dx / d * f; b.vy -= dy / d * f;
        }
      }
      for (i = 0; i < edges.length; i++) {
        e = edges[i]; a = pos[e[0]]; b = pos[e[1]];
        if (!a || !b) continue;
        dx = b.x - a.x; dy = b.y - a.y; d = Math.max(1, Math.sqrt(dx * dx + dy * dy));
        f = (d - L) * .012;
        a.vx += dx / d * f; a.vy += dy / d * f;
        b.vx -= dx / d * f; b.vy -= dy / d * f;
      }
      nodes.forEach(function (n) {
        var p = pos[n.id];
        p.vx += (w / 2 - p.x) * .0035; p.vy += (h / 2 - p.y) * .0035;
        p.vx *= .80; p.vy *= .80;
        p.x = Math.max(60, Math.min(w - 60, p.x + Math.max(-9, Math.min(9, p.vx))));
        p.y = Math.max(50, Math.min(h - 50, p.y + Math.max(-9, Math.min(9, p.vy))));
      });
    }
    return pos;
  }

  function graphMarkup(st, pos) {
    var nb = neighbors(st.sel), path = st.path || [];
    var pathEdges = {};
    for (var i = 0; i < path.length - 1; i++) pathEdges[[path[i], path[i + 1]].sort().join('|')] = 1;
    var edges = visibleEdges(st).map(function (e, k) {
      var a = pos[e[0]], b = pos[e[1]];
      if (!a || !b) return '';
      var hot = (e[0] === st.sel || e[1] === st.sel);
      var onPath = !!pathEdges[[e[0], e[1]].sort().join('|')];
      var cls = 'kg-edge' + (onPath ? ' path' : hot ? ' hot' : st.sel && !hot ? ' dim' : '');
      var mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      return '<line class="' + cls + '" x1="' + a.x + '" y1="' + a.y + '" x2="' + b.x + '" y2="' + b.y + '" marker-end="url(#kg-arrow)"/>' +
        '<text class="kg-elabel' + (hot || onPath ? ' show' : '') + '" x="' + mx + '" y="' + (my - 4) + '" text-anchor="middle">' + esc(e[2]) + '</text>';
    }).join('');
    var nodes = visibleNodes(st).map(function (n) {
      var p = pos[n.id], t = typeOf(n.type), r = 13 + Math.min(deg(n.id), 8) * 1.5;
      var dim = st.sel && n.id !== st.sel && !nb[n.id] && path.indexOf(n.id) < 0;
      var onPath = path.indexOf(n.id) >= 0;
      return '<g class="kg-node' + (n.id === st.sel ? ' sel' : '') + (dim ? ' dim' : '') + '" data-node="' + n.id + '" ' +
        'transform="translate(' + p.x + ',' + p.y + ')">' +
        '<circle r="' + r + '" fill="' + t.color + '"' + (onPath ? ' stroke="#e0671b" stroke-width="3"' : '') + '/>' +
        '<text y="' + (r + 14) + '" text-anchor="middle">' + esc(n.name) + '</text>' +
      '</g>';
    }).join('');
    var mm = visibleNodes(st).map(function (n) {
      var p = pos[n.id];
      return '<circle cx="' + (p.x / st.vb.w * 138) + '" cy="' + (p.y / st.vb.h * 90) + '" r="2.4" fill="' + typeOf(n.type).color + '"/>';
    }).join('');
    return {
      svg: '<defs><marker id="kg-arrow" markerWidth="7" markerHeight="7" refX="9" refY="3.5" orient="auto">' +
        '<path d="M0 0L7 3.5L0 7z" fill="#b7c3d6"/></marker></defs>' +
        '<g id="kg-cam" transform="translate(' + st.pan.x + ',' + st.pan.y + ') scale(' + st.zoom + ')">' + edges + nodes + '</g>',
      mini: '<svg viewBox="0 0 138 90" style="width:100%;height:100%">' +
        '<rect x="1" y="1" width="136" height="88" fill="#fbfcfe" stroke="#e3e9f1"/>' + mm +
        '<rect x="' + Math.max(2, 138 * (1 - st.zoom) / 2) + '" y="' + Math.max(2, 90 * (1 - st.zoom) / 2) +
        '" width="' + Math.max(20, 136 * st.zoom) + '" height="' + Math.max(14, 86 * st.zoom) +
        '" fill="none" stroke="#0d9488" stroke-width="1.4" rx="2"/></svg>'
    };
  }

  function inspector(st) {
    var n = nodeOf(st.sel) || nodesOf(st)[0], t = typeOf(n.type);
    var rels = edgesOf(st).filter(function (e) { return e[0] === n.id || e[1] === n.id; });
    var kv = [['实体 ID', n.id], ['类别 Label', t.name], ['名称 / Caption', n.name], ['数据来源', n.src],
      ['抽取置信度', n.conf.toFixed(2)], ['关系数（度）', String(deg(n.id))], ['更新时间', '2026-11-28 22:14']];
    var body = '<div class="pad">' +
      '<div class="row gap4" style="margin-bottom:10px"><span class="dot" style="background:' + t.color + ';width:10px;height:10px"></span>' +
        '<b style="font-size:14px">' + esc(n.name) + '</b><span class="grow"></span><span class="chip">' + esc(t.name) + '</span></div>' +
      '<div class="kv">' + kv.map(function (p) { return '<div>' + esc(p[0]) + '</div><div>' + esc(p[1]) + '</div>'; }).join('') + '</div>' +
      '<div class="sec-title" style="padding-left:0">关系与邻居 (' + rels.length + ')</div>' +
      rels.map(function (e) {
        var other = e[0] === n.id ? e[1] : e[0];
        return '<div class="kg-rel" data-node="' + other + '"><span class="ar">' + (e[0] === n.id ? '→' : '←') + '</span>' +
          '<span class="chip gray">' + esc(e[2]) + '</span><span class="grow">' + esc(nodeOf(other).name) + '</span>' +
          '<span class="faint">›</span></div>';
      }).join('') +
      '<div class="row gap4" style="margin-top:12px">' +
        '<button class="btn sm" data-act="expand">展开邻居</button>' +
        '<button class="btn sm" data-act="hide-node">隐藏该节点</button></div>' +
      (st.path ? '<div class="notice" style="margin-top:10px"><b>最短路径 · ' + st.path.length + ' 跳</b><br>' +
        st.path.map(function (id) { return esc(nodeOf(id).name); }).join(' → ') + '</div>' : '') +
    '</div>';
    return body;
  }

  function legend(st) {
    return TYPES.map(function (t) {
      var count = nodesOf(st).filter(function (n) { return n.type === t.key; }).length;
      return '<div class="kg-legend-row' + (st.hidden[t.key] ? ' off' : '') + '" data-legend="' + t.key + '">' +
        '<span class="dot" style="background:' + t.color + ';width:10px;height:10px"></span>' +
        '<span>' + esc(t.name) + '</span><span class="n">' + count + '</span></div>';
    }).join('');
  }

  function mainBody(st) {
    if (st.view === 'table') {
      return '<div class="scroll-y" style="background:#fff"><table class="tbl"><thead><tr>' +
        '<th>实体 ID</th><th>名称</th><th>类别</th><th>度数</th><th>来源</th><th>置信度</th></tr></thead><tbody>' +
        visibleNodes(st).map(function (n) {
          return '<tr class="click" data-node="' + n.id + '"><td class="mono">' + n.id + '</td><td><b>' + esc(n.name) +
            '</b></td><td><span class="chip gray">' + esc(typeOf(n.type).name) + '</span></td><td>' + deg(n.id) +
            '</td><td>' + esc(n.src) + '</td><td>' + n.conf.toFixed(2) + '</td></tr>';
        }).join('') + '</tbody></table></div>';
    }
    return '<div class="stage" id="kg-stage">' +
      '<div class="stage-toolbar">' +
        '<div class="float-card"><span class="chip">Scene</span><b>服务适配子图</b>' +
          '<span class="faint">' + visibleNodes(st).length + ' 节点 / ' + visibleEdges(st).length + ' 边</span></div>' +
        '<div class="sp"></div><div class="float-card gap4">' +
          '<button class="btn icon sm" data-act="zoom-out">−</button>' +
          '<span class="mono" id="kg-zoomval" style="min-width:36px;text-align:center">' + Math.round(st.zoom * 100) + '%</span>' +
          '<button class="btn icon sm" data-act="zoom-in">＋</button>' +
          '<button class="btn sm" data-act="fit">适应</button>' +
          '<button class="btn sm" data-act="relayout">重排</button>' +
        '</div>' +
      '</div>' +
      '<svg class="kg-map" id="kg-map" xmlns="http://www.w3.org/2000/svg"></svg>' +
      '<div class="kg-minimap"><div style="font-size:9px;color:#97a4b8;margin-bottom:2px">全图概览</div><div id="kg-mini" style="height:76px"></div></div>' +
      '<div class="overlay-note"><b>场景交互</b>：点击节点查看详情并高亮邻居；拖动节点调整位置，拖背景平移；' +
        '<b>Shift + 点击</b>另一个节点计算最短路径。左侧图例可临时隐藏类别，右下角布局菜单可切换排布方式。</div>' +
    '</div>';
  }

  W.register('kg', {
    name: '知识图谱',
    desc: '实体 / 关系 / 路径探索（ABox 实例）',
    refs: 'Neo4j Bloom · NebulaGraph Studio · GraphXR',
    accent: '#0d9488', soft: '#e2f6f2', icon: W.ICONS.kg,
    title: 'GraphScope · 知识图谱',
    subtitle: '场景探索 / 图例 / 检查器 · 参考 Neo4j Bloom · NebulaGraph Studio',
    setContext: function (root, si, ai) { switchAsset(root, stateOf(root), si, ai); },
    html: function () {
      var c = initialCtx();
      var st = { space: c.space, asset: c.asset, sel: 'n01', hidden: {}, layout: 'force', view: 'graph', zoom: 1, path: null };
      var sp = W.spacesOf('kg')[st.space];
      return STYLE + W.shell('kg', {
        topTools:
          '<span class="chip" id="kg-spacechip"><span class="dot" style="background:' + sp.color + '"></span> ' +
            esc(sp.name) + '</span>' +
          '<div style="position:relative;max-width:340px;flex:1"><input class="input search grow" id="kg-q" ' +
            'placeholder="搜索实体，或直接输入 MATCH (n) RETURN n LIMIT 10" style="min-width:220px"></div>' +
          '<button class="btn primary" data-act="query">' + W.ICONS.search + ' 查询</button>' +
          '<span class="faint">视角</span><select class="select" style="width:132px" data-act="perspective">' +
            '<option>全部视角</option><option>服务与客户</option><option>状态与方案</option></select>',
        topActions:
          '<div class="tabs" style="height:auto;background:transparent;border:0;padding:0">' +
            '<button class="tab on" data-view="graph">图谱</button><button class="tab" data-view="table">表格</button></div>' +
          '<button class="btn" data-act="export">' + W.ICONS.download + ' 导出场景</button>',
        left:
          '<div class="sec-title">当前空间 · 图谱名称</div>' +
          '<div id="kg-assets">' + assetsMarkup(st) + '</div>' +
          '<div class="sec-title">侧边栏抽屉</div>' +
          '<div class="list-item"><span class="chip gray">Perspective</span><div class="li-main"><div class="li-t">业务视角</div>' +
            '<div class="li-s">定义类别、颜色与 Caption</div></div></div>' +
          '<div class="list-item"><span class="chip gray">Saved</span><div class="li-main"><div class="li-t">已保存场景</div>' +
            '<div class="li-s">3 个视图可复用</div></div></div>' +
          '<div class="panel-h" style="margin-top:8px">图例 Legend <span class="hint">点击隐藏</span></div>' +
          '<div id="kg-legend">' + legend(st) + '</div>' +
          '<div class="panel-h" style="margin-top:8px">关系类型</div>' +
          '<div class="panel-b row wrap gap4">' + RELS.slice(0, 8).map(function (r) {
            return '<span class="chip line">' + esc(r) + '</span>'; }).join('') + '</div>' +
          '<div class="panel-h" style="margin-top:8px">布局</div>' +
          '<div class="panel-b">' +
            [['force', '力导向布局 1'], ['hierarchy', '层次布局'], ['circular', '圆形布局'], ['grid', '坐标 / 网格']]
              .map(function (m) {
                return '<div class="list-item' + (st.layout === m[0] ? ' on' : '') + '" data-layout="' + m[0] + '" style="padding-left:4px">' +
                  '<div class="li-main"><div class="li-t">' + m[1] + '</div></div></div>';
              }).join('') +
          '</div>' +
          '<div class="notice" style="margin:10px"><b>ABox 实例层</b>：这里的节点是真实存在的实体（某位客户、某份文档），边是事实三元组。类的定义与约束在「本体图谱」页。</div>',
        main:
          '<div id="kg-ctx">' + W.contextBar('kg', st.space, st.asset, { kind: '图谱名称', icon: W.ICONS.kg }) + '</div>' +
          '<div id="kg-mainbody" style="flex:1;min-height:0;display:flex;flex-direction:column">' + mainBody(st) + '</div>' +
          '<div id="kg-spacemodal"></div>',
        right:
          '<div class="panel-h">卡片列表 · Inspector <span class="hint">选中实体</span></div>' +
          '<div class="scroll-y" id="kg-inspector">' + inspector(st) + '</div>' +
          '<div class="panel-h" style="border-top:1px solid var(--line)">查询结果 <span class="hint" id="kg-qhint">Cypher / nGQL</span></div>' +
          '<div class="pad" id="kg-query-result"><pre class="code">MATCH (n:`服务适配性判断`)-[r]->(m)\nRETURN n, r, m LIMIT 10\n\n// 点击顶部「查询」执行</pre></div>',
        status: '<span>空间 <b id="kg-s-space">' + esc(W.spacesOf('kg')[st.space].name) + '</b></span>' +
          '<span>图谱 <b id="kg-s-name">' + esc((W.assetOf(st.space, 'kg', st.asset) || {}).name || '') + '</b></span>' +
          '<span>节点 <b id="kg-s-n">' + nodesOf(st).length + '</b></span>' +
          '<span>关系 <b id="kg-s-e">' + edgesOf(st).length + '</b></span>' +
          '<span>社群 <b>4</b></span><span>布局 <b id="kg-s-l">力导向</b></span>' +
          '<span class="sp"><span class="dot" style="background:#16a34a"></span> NebulaGraph 3.8 · 12 ms</span>'
      });
    },
    mount: function (root) {
      var st = stateOf(root);
      st.pos = null;
      W.delegate(root, 'click', '[data-gasset]', function (e, t) {
        switchAsset(root, st, st.space, +t.getAttribute('data-gasset'));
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
        W.manageOrNavigate(t.getAttribute('data-ctx-type') || 'kg', st.space, st.asset, act);
      });
      W.delegate(root, 'click', '[data-ctx-spaceact]', function (e, t) {
        st.spaceForm = { mode: t.getAttribute('data-ctx-spaceact') === 'new' ? 'new' : 'edit', si: st.space };
        renderSpaceModal(root, st);
      });
      W.bindSpaceEditor(root, {
        container: '#kg-spacemodal', type: 'kg',
        onClose: function () { st.spaceForm = null; renderSpaceModal(root, st); },
        onDone: function (si, mode) {
          st.spaceForm = null;
          if (mode === 'new') switchAsset(root, st, si, 0);
          else refreshKg(root, st);
        }
      });
      W.delegate(root, 'click', '[data-legend]', function (e, t) {
        var k = t.getAttribute('data-legend');
        st.hidden[k] = !st.hidden[k];
        W.$(root, '#kg-legend').innerHTML = legend(st);
        redraw(root, st, true);
      });
      W.delegate(root, 'click', '[data-layout]', function (e, t) {
        st.layout = t.getAttribute('data-layout');
        W.$$(root, '[data-layout]').forEach(function (x) { x.classList.toggle('on', x === t); });
        redraw(root, st, true);
        W.toast('布局切换：' + t.querySelector('.li-t').textContent);
      });
      W.delegate(root, 'click', '[data-view]', function (e, t) {
        st.view = t.getAttribute('data-view');
        W.$$(root, '[data-view]').forEach(function (x) { x.classList.toggle('on', x === t); });
        W.$('#kg-mainbody', root).innerHTML = mainBody(st);
        redraw(root, st, false);
      });
      W.delegate(root, 'click', '[data-node]', function (e, t) {
        var id = t.getAttribute('data-node');
        if (e.shiftKey && st.sel !== id) {
          var p = shortest(st.sel, id);
          st.path = p;
          W.toast(p ? '最短路径：' + p.length + ' 跳 · ' + p.map(function (x) { return nodeOf(x).name; }).join(' → ') : '两节点之间无可达路径');
        } else {
          st.sel = id; st.path = null;
        }
        redraw(root, st, false);
      });
      W.delegate(root, 'click', '[data-act]', function (e, t) {
        var a = t.getAttribute('data-act');
        if (a === 'zoom-in' || a === 'zoom-out' || a === 'fit') {
          st.zoom = a === 'fit' ? 1 : Math.min(1.8, Math.max(.6, st.zoom + (a === 'zoom-in' ? .15 : -.15)));
          if (a === 'fit') st.pan = { x: 0, y: 0 };
          redraw(root, st, false); return;
        }
        if (a === 'relayout') { redraw(root, st, true); W.toast('已按 ' + st.layout + ' 重新布局'); return; }
        if (a === 'expand') return W.toast('展开邻居：新增 ' + deg(st.sel) + ' 个关联节点（demo 场景已包含）');
        if (a === 'hide-node') { st.hidden[(nodeOf(st.sel) || {}).type] = true; W.$(root, '#kg-legend').innerHTML = legend(st); redraw(root, st, false); return; }
        if (a === 'export') return W.toast('场景已导出：PNG + CSV + 可共享场景链接');
        if (a === 'query') return runQuery(root, st);
      });
      W.delegate(root, 'change', '[data-act="perspective"]', function (e, t) {
        W.toast('切换视角：' + t.value + '（颜色与 Caption 规则随之变化）');
      });
      W.delegate(root, 'keydown', '#kg-q', function (e, t) { if (e.key === 'Enter') runQuery(root, st); });
      bindDrag(root, st);
      redraw(root, st, true);
    },
    onShow: function (root) { redraw(root, stateOf(root), true); }
  });

  function redraw(root, st, recompute) {
    var stage = W.$(root, '#kg-stage');
    if (!stage) return;
    var w = stage.clientWidth || 900, h = stage.clientHeight || 560;
    if (w < 120 || h < 120) { w = 900; h = 560; }
    if (st.vb.w !== w || st.vb.h !== h) { st.vb = { w: w, h: h }; recompute = true; }
    if (recompute || !st.pos) st.pos = layout(st);
    var svg = W.$(root, '#kg-map');
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    var g = graphMarkup(st, st.pos);
    svg.innerHTML = g.svg;
    var mini = W.$(root, '#kg-mini');
    if (mini) mini.innerHTML = g.mini;
    W.$(root, '#kg-inspector').innerHTML = inspector(st);
    var z = W.$(root, '#kg-zoomval'); if (z) z.textContent = Math.round(st.zoom * 100) + '%';
    var sn = W.$(root, '#kg-s-n'), se = W.$(root, '#kg-s-e'), sl = W.$(root, '#kg-s-l');
    if (sn) sn.textContent = visibleNodes(st).length;
    if (se) se.textContent = visibleEdges(st).length;
    if (sl) sl.textContent = { force: '力导向', hierarchy: '层次', circular: '圆形', grid: '网格' }[st.layout];
    // 过滤后若选中节点被隐藏，切换到第一个可见节点
    if (st.hidden[(nodeOf(st.sel) || {}).type]) {
      var vn = visibleNodes(st)[0];
      if (vn) { st.sel = vn.id; W.$(root, '#kg-inspector').innerHTML = inspector(st); }
    }
  }

  function bindDrag(root, st) {
    var svg, mode, id, start, orig;
    W.delegate(root, 'pointerdown', '#kg-map', function (e, t) {
      var n = e.target.closest && e.target.closest('[data-node]');
      svg = t;
      if (n) {
        mode = 'node'; id = n.getAttribute('data-node');
      } else {
        mode = 'pan'; orig = { x: st.pan.x, y: st.pan.y };
      }
      start = { x: e.clientX, y: e.clientY };
      svg.classList.add('dragging');
      if (svg.setPointerCapture) { try { svg.setPointerCapture(e.pointerId); } catch (err) {} }
    });
    root.addEventListener('pointermove', function (e) {
      if (!mode || !svg || !start) return;
      var rect = svg.getBoundingClientRect();
      var sx = (e.clientX - rect.left) / rect.width * st.vb.w;
      var sy = (e.clientY - rect.top) / rect.height * st.vb.h;
      var dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (mode === 'pan') {
        st.pan.x = orig.x + dx; st.pan.y = orig.y + dy;
      } else if (st.pos[id]) {
        st.pos[id].x = (sx - st.pan.x) / st.zoom;
        st.pos[id].y = (sy - st.pan.y) / st.zoom;
      }
      var cam = W.$(root, '#kg-cam');
      if (cam) cam.setAttribute('transform', 'translate(' + st.pan.x + ',' + st.pan.y + ') scale(' + st.zoom + ')');
      if (mode === 'node') {
        var g = W.$(root, '.kg-node[data-node="' + id + '"]');
        if (g) g.setAttribute('transform', 'translate(' + st.pos[id].x + ',' + st.pos[id].y + ')');
        // 同步该节点的连线端点
        W.$$(root, '#kg-cam .kg-edge').forEach(function (line) {
          var idx = W.$$(root, '#kg-cam .kg-edge').indexOf(line);
          var ed = visibleEdges(st)[idx];
          if (!ed) return;
          if (ed[0] === id) { line.setAttribute('x1', st.pos[id].x); line.setAttribute('y1', st.pos[id].y); }
          if (ed[1] === id) { line.setAttribute('x2', st.pos[id].x); line.setAttribute('y2', st.pos[id].y); }
        });
      }
    });
    function end() {
      if (svg) svg.classList.remove('dragging');
      mode = null; start = null; svg = null;
    }
    root.addEventListener('pointerup', end);
    root.addEventListener('pointerleave', end);
  }

  function runQuery(root, st) {
    var inp = W.$(root, '#kg-q'), q = inp ? inp.value.trim() : '';
    var box = W.$(root, '#kg-query-result');
    if (/^MATCH/i.test(q)) {
      box.innerHTML = '<div class="row gap4" style="margin-bottom:8px"><span class="chip green">执行成功</span>' +
        '<span class="faint">返回 ' + Math.min(10, nodesOf().length) + ' 行 · 14 ms</span></div>' +
        '<table class="tbl"><thead><tr><th>n</th><th>label</th><th>degree</th></tr></thead><tbody>' +
        nodesOf().slice(0, 10).map(function (n) {
          return '<tr class="click" data-node="' + n.id + '"><td>' + esc(n.name) + '</td><td>' +
            esc(typeOf(n.type).name) + '</td><td>' + deg(n.id) + '</td></tr>';
        }).join('') + '</tbody></table>';
      W.toast('Cypher 查询执行完成');
    } else if (q) {
      var hit = nodesOf().filter(function (n) { return n.name.indexOf(q) >= 0; })[0];
      if (hit) {
        st.sel = hit.id; st.path = null; st.pan = { x: 0, y: 0 };
        redraw(root, st, false);
        box.innerHTML = '<div class="notice"><b>定位实体：' + esc(hit.name) + '</b><br>已在场景中选中该节点， Inspector 显示其属性与 ' + deg(hit.id) + ' 条关系。</div>';
        W.toast('已定位：' + hit.name);
      } else {
        box.innerHTML = '<div class="notice">未找到匹配「' + esc(q) + '」的实体。可试试「泡脚」「四档分层」「张女士」，或输入 MATCH 开头的 Cypher。</div>';
      }
    } else W.toast('输入实体名或 Cypher 语句');
  }
})();
