/* 空间与资产管理中心 — KB / 本体 / 图谱各有独立空间，各管各的资产 */
(function () {
  'use strict';
  var W = window.UIWB;
  var TYPES = [
    { key: 'kb',   name: '知识库 KB', short: 'KB', color: '#db2777', soft: '#fdeef6', kind: '知识名称', spaceName: '知识库空间' },
    { key: 'onto', name: '本体 Ontology', short: 'ONTO', color: '#ea580c', soft: '#fff0e6', kind: '本体名称', spaceName: '本体空间' },
    { key: 'kg',   name: '知识图谱 KG', short: 'KG', color: '#0d9488', soft: '#e2f6f2', kind: '图谱名称', spaceName: '图谱空间' }
  ];
  var COLORS = ['#4338ca', '#db2777', '#2563eb', '#0d9488', '#ea580c', '#7c3aed', '#0f8a5f'];
  var T = {}; TYPES.forEach(function (t) { T[t.key] = t; });

  var st = {
    type: 'kb',
    spaceIdx: { kb: 0, onto: 0, kg: 0 },
    focus:    { kb: 0, onto: 0, kg: 0 },
    q: '', modal: null, draft: {},
    log: [{ t: '加载', s: '载入三套独立空间：KB / 本体 / 图谱各自管理' },
          { t: '提示', s: '切换上方类型 → 管理该类型空间 → 进入对应工作台' }]
  };

  function typeOf(k) { return T[k] || T.kb; }
  function spaces(type) { return W.spacesOf(type || st.type); }
  function idx(type) { type = type || st.type; return st.spaceIdx[type] || 0; }
  function space(type) { type = type || st.type; var a = spaces(type); return a[idx(type)] || a[0]; }
  function assets(type) { type = type || st.type; return W.assetsOf(idx(type), type); }
  function focusAsset(type) { type = type || st.type; var l = assets(type); return l[st.focus[type]] || null; }
  function countAssets(type) {
    return spaces(type).reduce(function (n, s) { return n + (s[type] || []).length; }, 0);
  }
  function totalSpaces() { return TYPES.reduce(function (n, t) { return n + spaces(t.key).length; }, 0); }
  function totalAssets() { return TYPES.reduce(function (n, t) { return n + countAssets(t.key); }, 0); }
  function log(action, text) { st.log.unshift({ t: action, s: text }); if (st.log.length > 14) st.log.pop(); }

  function shell() {
    var t = typeOf(st.type);
    return '<div class="hub" style="--accent:' + t.color + ';--soft:' + t.soft + '">' +
      '<header class="wb-top">' +
        '<div class="wb-brand"><div class="wb-mark">' + W.ICONS.manage + '</div>' +
          '<div class="wb-brand-txt"><strong>空间与资产管理中心</strong>' +
          '<span>KB / 本体 / 图谱各自独立空间 · 点击进入对应工作台</span></div></div>' +
        '<div class="wb-top-tools">' +
          '<span class="chip gray">独立空间 ' + totalSpaces() + '（KB ' + spaces('kb').length +
            ' / 本体 ' + spaces('onto').length + ' / 图谱 ' + spaces('kg').length + '）</span>' +
          '<span class="chip gray">资产 ' + totalAssets() + '</span>' +
          '<span class="faint" style="font-size:11px">三类空间互不影响 · 变更保存在本地</span>' +
        '</div>' +
        '<div class="wb-top-actions">' +
          '<button class="btn sm" data-back>' + W.ICONS.back + ' 返回总览</button>' +
          '<button class="btn primary sm" data-hact="newspace">' + W.ICONS.plus + ' 新建' + t.spaceName + '</button>' +
        '</div></header>' +
      '<div class="hub-body">' +
        '<aside class="hub-left" id="hub-left">' + leftMarkup() + '</aside>' +
        '<main class="hub-main" id="hub-main">' + mainMarkup() + '</main>' +
        '<aside class="hub-right" id="hub-right">' + rightMarkup() + '</aside>' +
      '</div>' +
      '<footer class="wb-status">' +
        '<span>当前类型 <b>' + t.name + '</b></span>' +
        '<span>空间 <b>' + W.esc(space().name) + '</b></span>' +
        '<span>该空间资产 <b>' + assets().length + '</b></span>' +
        '<span class="sp"><span class="chip green"><span class="dot" style="background:#16a34a"></span> 本地持久化已开启</span></span>' +
      '</footer>' + (st.modal ? modalMarkup() : '') + '</div>';
  }

  function leftMarkup() {
    return '<div class="sec-title">资产类型 · 各自独立空间</div>' +
      '<div style="padding:0 8px 6px;display:flex;flex-direction:column;gap:4px">' +
        TYPES.map(function (t) {
          return '<button class="hub-typebtn' + (st.type === t.key ? ' on' : '') + '" data-htype="' + t.key + '" ' +
            'style="justify-content:flex-start;gap:8px;' + (st.type === t.key ? 'border-color:' + t.color + ';color:' + t.color + ';background:' + t.soft : '') + '">' +
            W.ICONS[t.key] + '<span>' + t.name + '</span>' +
            '<span style="margin-left:auto;font-size:10px;color:var(--faint)">' + spaces(t.key).length + '空间 / ' + countAssets(t.key) + '资产</span></button>';
        }).join('') + '</div>' +
      '<div class="sec-title">' + typeOf(st.type).spaceName + ' · ' + spaces().length + '</div>' +
      spaces().map(function (s, i) {
        var n = (s[st.type] || []).length;
        return '<div class="hub-space' + (i === idx() ? ' on' : '') + '" data-space="' + i + '">' +
          '<span class="hs-dot" style="background:' + s.color + '"></span>' +
          '<div style="min-width:0;flex:1">' +
            '<div class="hs-t">' + W.esc(s.name) + (i === idx() ? '<span class="chip" style="height:16px;font-size:9px">当前</span>' : '') + '</div>' +
            '<div class="hs-s">' + W.esc(s.desc || '暂无描述') + '</div>' +
            '<div class="hs-n"><span>' + n + ' 个' + typeOf(st.type).kind + '</span><span class="mono">' + W.esc(s.id) + '</span></div>' +
          '</div>' +
          '<div class="hs-x">' +
            '<button title="编辑空间" data-space-edit="' + i + '">' + W.ICONS.edit + '</button>' +
            '<button title="删除空间" data-space-del="' + i + '">' + W.ICONS.trash + '</button>' +
          '</div></div>';
      }).join('') +
      '<button class="btn sm" style="margin:10px 12px" data-hact="newspace">' + W.ICONS.plus + ' 新建' + typeOf(st.type).spaceName + '</button>' +
      '<div class="hub-guide"><b>各管各的</b>' +
        'KB 空间只放知识库，本体空间只放 OWL 本体，图谱空间只放图数据。在 KB 里新建空间不会影响本体和图谱。</div>' +
      '<div class="sec-title">操作日志</div>';
  }

  function heroMarkup() {
    var s = space(), t = typeOf(st.type);
    return '<div class="hub-hero">' +
      '<div class="hub-crumb">' + t.name + ' <span class="ctx-slash">/</span> <b>' + W.esc(s.name) + '</b></div>' +
      '<div class="hub-hero-top">' +
        '<div class="hub-hero-mark" style="background:' + s.color + '">' + W.ICONS[st.type] + '</div>' +
        '<div style="min-width:0"><h2>' + W.esc(s.name) + '</h2><p>' + W.esc(s.desc || '暂无描述') + '</p></div>' +
        '<div class="hub-h-actions"><button class="btn sm" data-hact="editspace">' + W.ICONS.edit + ' 编辑空间</button></div>' +
      '</div>' +
      '<div class="hub-stats">' +
        '<div class="hub-stat"><b style="color:' + t.color + '">' + assets().length + '</b><span>本空间资产</span></div>' +
        '<div class="hub-stat"><b>' + spaces().length + '</b><span>' + t.name + '空间数</span></div>' +
        '<div class="hub-stat"><b>' + countAssets(st.type) + '</b><span>' + t.name + '资产总数</span></div>' +
        '<div class="hub-stat"><b>' + totalAssets() + '</b><span>全部类型资产</span></div>' +
      '</div></div>';
  }

  function barMarkup() {
    var t = typeOf(st.type);
    return '<div class="hub-bar">' +
      '<span class="chip" style="background:' + t.soft + ';color:' + t.color + '">' + t.name + ' · ' + t.kind + '</span>' +
      '<span class="faint" style="font-size:11px">仅显示「' + W.esc(space().name) + '」下的资产</span>' +
      '<div style="position:relative;margin-left:auto"><input class="input search" id="hub-q" value="' + W.esc(st.q) +
        '" placeholder="搜索资产名称" style="width:190px;padding-left:28px">' + W.ICONS.search + '</div>' +
      '<button class="btn primary sm" data-hact="newasset" data-type="' + st.type + '">' + W.ICONS.plus + ' 新建' + t.kind + '</button>' +
      '</div>';
  }

  function cardMarkup(type, a, i) {
    var t = typeOf(type);
    var on = st.type === type && st.focus[type] === i;
    var status = a.state || (a.meta && a.meta.indexOf('已发布') >= 0 ? '已发布' : '草稿');
    var statusCls = status === '已发布' ? 'green' : status === '受限' ? 'red' :
      status === '测试中' || status === '更新中' ? 'orange' : 'gray';
    return '<div class="hub-card' + (on ? ' on' : '') + '" data-card="' + type + '|' + i + '">' +
      '<div class="hub-card-top">' +
        '<div class="hub-card-mark" style="background:' + t.soft + ';color:' + t.color + '">' + W.ICONS[type] + '</div>' +
        '<div class="hub-card-tt"><b>' + W.esc(a.name) + '</b><span>' + t.name + ' · ' + t.kind + '</span></div>' +
        '<span class="chip ' + statusCls + '">' + W.esc(status) + '</span>' +
      '</div>' +
      '<div class="hub-card-desc">' + W.esc(a.desc || t.name + '，尚未填写描述') + '</div>' +
      '<div class="hub-card-meta">' +
        '<span class="chip line">' + W.esc(a.meta || '') + '</span>' +
        (a.ver ? '<span class="chip line">' + W.esc(a.ver) + '</span>' : '') +
        (a.file ? '<span class="chip line mono">' + W.esc(a.file) + '</span>' : '') +
      '</div>' +
      '<div class="hub-card-ops">' +
        '<button class="btn primary sm" data-enter="' + type + '|' + i + '">进入工作台 ' + W.ICONS.arrow + '</button>' +
        '<button class="btn icon sm" title="重命名 / 编辑属性" data-hact="editasset" data-type="' + type + '" data-i="' + i + '">' + W.ICONS.edit + '</button>' +
        '<button class="btn icon sm" title="复制资产" data-hact="dupasset" data-type="' + type + '" data-i="' + i + '">' + W.ICONS.copy + '</button>' +
        '<button class="btn icon sm" title="删除资产" data-hact="delasset" data-type="' + type + '" data-i="' + i + '">' + W.ICONS.trash + '</button>' +
      '</div></div>';
  }

  function mainMarkup() {
    var q = st.q.trim().toLowerCase();
    var cards = assets().map(function (a, i) {
      if (q && (a.name + ' ' + (a.desc || '') + ' ' + (a.meta || '')).toLowerCase().indexOf(q) < 0) return '';
      return cardMarkup(st.type, a, i);
    }).join('');
    if (!cards) {
      cards = '<div class="hub-empty">' + W.ICONS.manage +
        '<b>' + (st.q ? '没有匹配的资产' : '当前' + typeOf(st.type).spaceName + '下还没有资产') + '</b>' +
        '点击「新建' + typeOf(st.type).kind + '」创建后即可进入对应工作台。' +
        '</div>';
    }
    return heroMarkup() + barMarkup() + '<div class="hub-grid">' + cards + '</div>';
  }

  function rightMarkup() {
    var t = typeOf(st.type), s = space(), a = focusAsset();
    var inspector;
    if (a) {
      inspector = '<div class="panel-h">资产检查器 <span class="hint">' + t.name + '</span></div>' +
        '<div class="panel-b">' +
          '<div class="hub-kv" style="margin-bottom:10px">' +
            '<span>所属空间</span><b>' + W.esc(s.name) + '</b>' +
            '<span>资产类型</span><b>' + t.name + '</b>' +
            '<span>负责人</span><b>' + W.esc(a.owner || '—') + '</b>' +
            '<span>状态</span><b>' + W.esc(a.state || '草稿') + '</b>' +
            '<span>索引</span><b>' + W.esc(a.meta || '—') + '</b>' +
          '</div>' +
          '<button class="btn primary" style="width:100%" data-enter="' + st.type + '|' + st.focus[st.type] + '">' +
            '进入 ' + t.name + ' 工作台 ' + W.ICONS.arrow + '</button>' +
          '<div style="display:flex;gap:5px;margin-top:7px">' +
            '<button class="btn sm" style="flex:1" data-hact="editasset" data-type="' + st.type + '" data-i="' + st.focus[st.type] + '">' + W.ICONS.edit + ' 编辑属性</button>' +
            '<button class="btn sm" style="flex:1" data-hact="dupasset" data-type="' + st.type + '" data-i="' + st.focus[st.type] + '">' + W.ICONS.copy + ' 复制</button>' +
          '</div></div>';
    } else {
      inspector = '<div class="panel-h">' + t.spaceName + '检查器 <span class="hint">Space</span></div>' +
        '<div class="panel-b"><div class="hub-kv">' +
          '<span>空间名称</span><b>' + W.esc(s.name) + '</b>' +
          '<span>描述</span><b>' + W.esc(s.desc || '—') + '</b>' +
          '<span>标识</span><b class="mono">' + W.esc(s.id) + '</b>' +
          '<span>资产数</span><b>' + assets().length + '</b>' +
        '</div><button class="btn sm" style="margin-top:10px;width:100%" data-hact="editspace">' + W.ICONS.edit + ' 编辑空间</button></div>';
    }
    return inspector +
      '<div class="panel-h">三类空间一览 <span class="hint">点击切换类型</span></div>' +
      '<div class="panel-b">' + TYPES.map(function (x) {
        return '<button class="hub-typebtn' + (st.type === x.key ? ' on' : '') + '" data-htype="' + x.key + '" ' +
          'style="width:100%;justify-content:flex-start;gap:8px;margin-bottom:4px">' + W.ICONS[x.key] +
          '<span>' + x.spaceName + '</span><span style="margin-left:auto;font-size:10px">' + spaces(x.key).length + ' 个</span></button>';
      }).join('') + '</div>' +
      '<div class="hub-guide"><b>操作流程</b>① 选类型 → ② 新建 / 编辑该类型的空间 → ③ 在空间下新建资产 → ④ 点「进入工作台」。<br>' +
        '三类空间的名称、资产与编辑状态互不干扰。</div>' +
      '<div class="panel-h">变更日志 <span class="hint">最近 ' + st.log.length + ' 条</span></div>' +
      '<div class="hub-log">' + st.log.map(function (x) {
        return '<div><time>' + W.esc(x.t) + '</time>' + W.esc(x.s) + '</div>';
      }).join('') + '</div>';
  }

  function modalMarkup() {
    var m = st.modal, d = st.draft, title = '', body = '', submit = '保存';
    if (m.kind === 'newspace' || m.kind === 'editspace') {
      title = (m.kind === 'newspace' ? '新建' : '编辑') + typeOf(st.type).spaceName;
      submit = m.kind === 'newspace' ? '创建空间' : '保存修改';
      body = '<div class="hub-field"><label>空间名称</label><input class="hub-input" data-mfield="name" value="' + W.esc(d.name || '') + '" placeholder="例如：睡眠健康资料空间"></div>' +
        '<div class="hub-field"><label>描述</label><textarea class="hub-textarea" data-mfield="desc">' + W.esc(d.desc || '') + '</textarea></div>' +
        '<div class="hub-field"><label>标识色</label><div class="hub-swatches">' + COLORS.map(function (c) {
          return '<span class="hub-swatch' + (d.color === c ? ' on' : '') + '" data-mswatch="' + c + '" style="background:' + c + '"></span>';
        }).join('') + '</div></div>' +
        '<div class="hub-guide" style="margin:4px 0 0">该空间属于「' + typeOf(st.type).name + '」，只会容纳' + typeOf(st.type).kind + '，不会影响另外两类空间。</div>';
    } else if (m.kind === 'newasset') {
      title = '新建' + typeOf(d.type).name;
      submit = '创建资产';
      body = '<div class="hub-typepick">' + TYPES.map(function (t) {
        return '<button class="hub-typebtn' + (d.type === t.key ? ' on' : '') + '" data-mtype="' + t.key + '">' + W.ICONS[t.key] + t.name + '</button>';
      }).join('') + '</div>' +
        '<div class="hub-field"><label>' + typeOf(d.type).kind + '</label><input class="hub-input" data-mfield="name" value="' + W.esc(d.name || '') + '"></div>' +
        '<div class="hub-field"><label>描述</label><textarea class="hub-textarea" data-mfield="desc">' + W.esc(d.desc || '') + '</textarea></div>' +
        (d.type === 'onto' ? '<div class="hub-field"><label>OWL 文件名（不含扩展名）</label><input class="hub-input" data-mfield="file" value="' + W.esc(d.file || '') + '"></div>' : '') +
        '<div class="hub-guide" style="margin:4px 0 0">将创建到「' + typeOf(d.type).spaceName + '」下的当前空间。</div>';
    } else if (m.kind === 'editasset') {
      var a = W.assetOf(idx(d.type), d.type, d.i) || {};
      title = '编辑' + typeOf(d.type).name;
      submit = '保存修改';
      body = '<div class="hub-field"><label>' + typeOf(d.type).kind + '</label><input class="hub-input" data-mfield="name" value="' + W.esc(d.name || '') + '"></div>' +
        '<div class="hub-field"><label>描述</label><textarea class="hub-textarea" data-mfield="desc">' + W.esc(d.desc || '') + '</textarea></div>' +
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:9px">' +
          '<div class="hub-field"><label>负责人</label><input class="hub-input" data-mfield="owner" value="' + W.esc(d.owner || '') + '"></div>' +
          '<div class="hub-field"><label>状态</label><select class="hub-select" data-mfield="state">' +
            ['草稿', '更新中', '测试中', '已发布', '受限'].map(function (x) {
              return '<option' + (d.state === x ? ' selected' : '') + '>' + x + '</option>';
            }).join('') + '</select></div></div>' +
        (d.type === 'onto' ? '<div class="hub-field"><label>版本号</label><input class="hub-input" data-mfield="ver" value="' + W.esc(d.ver || '') + '"></div>' : '') +
        '<div class="hub-field"><label>标签（逗号分隔）</label><input class="hub-input" data-mfield="tags" value="' + W.esc(d.tags || '') + '"></div>' +
        '<div class="hub-guide" style="margin:4px 0 0">所属空间：<span class="mono">' + W.esc(space(d.type).name) + '</span></div>';
    } else if (m.kind === 'confirm') {
      title = m.title || '确认操作';
      submit = m.submit || '确认删除';
      body = '<div style="font-size:12.5px;line-height:1.8">' + m.message + '</div>' +
        '<div class="hub-guide" style="margin-top:12px;background:#fff6f6;border-color:#ffd9d9;color:#b91c1c">' +
        '删除后相关内容状态将一并清空，此操作不可撤销。</div>';
    }
    return '<div class="hub-mask" data-mask><div class="hub-modal">' +
      '<div class="hub-modal-h">' + W.esc(title) + '<button data-mclose title="关闭">×</button></div>' +
      '<div class="hub-modal-b">' + body + '</div>' +
      '<div class="hub-modal-f"><button class="btn" data-mclose>取消</button>' +
      '<button class="btn primary" data-msubmit>' + W.esc(submit) + '</button></div></div></div>';
  }

  function refresh() {
    var root = document.getElementById('hub-root');
    if (root) root.innerHTML = shell();
  }
  function openModal(kind, extra) {
    st.modal = Object.assign({ kind: kind }, extra || {});
    st.draft = Object.assign({}, extra && extra.draft ? extra.draft : {});
    refresh();
    var f = document.querySelector('[data-mfield="name"]'); if (f) f.focus();
  }
  function closeModal() { st.modal = null; st.draft = {}; refresh(); }
  function collect() {
    document.querySelectorAll('[data-mfield]').forEach(function (el) {
      st.draft[el.getAttribute('data-mfield')] = el.value;
    });
  }

  function doSubmit() {
    collect();
    var m = st.modal, d = st.draft;
    if (m.kind === 'newspace') {
      if (!d.name || !d.name.trim()) { W.toast('请填写空间名称'); return; }
      st.spaceIdx[st.type] = W.addSpace(st.type, d.name.trim(), d.desc, d.color || COLORS[0]);
      st.focus[st.type] = 0; st.q = '';
      log('新建空间', '在' + typeOf(st.type).name + '中创建空间「' + d.name.trim() + '」');
      W.toast(typeOf(st.type).spaceName + '已创建');
    } else if (m.kind === 'editspace') {
      W.renameSpace(st.type, idx(), d.name.trim(), d.desc, d.color);
      log('编辑空间', '更新' + typeOf(st.type).spaceName + '「' + d.name.trim() + '」');
      W.toast('空间属性已保存');
    } else if (m.kind === 'newasset') {
      if (!d.name || !d.name.trim()) { W.toast('请填写' + typeOf(d.type).kind); return; }
      var extra = d.type === 'onto' ? (d.file || 'ontology-' + (countAssets(d.type) + 1)) : '';
      st.type = d.type;
      var ai = W.addAsset(idx(d.type), d.type, d.name.trim(), d.desc, extra);
      st.focus[d.type] = ai; st.q = '';
      log('新建资产', '在' + typeOf(d.type).spaceName + '「' + space(d.type).name + '」创建「' + d.name.trim() + '」');
      W.toast(typeOf(d.type).name + '已创建，点「进入工作台」开始编辑');
    } else if (m.kind === 'editasset') {
      var patch = { name: d.name, desc: d.desc, owner: d.owner, state: d.state,
        tags: (d.tags || '').split(/[,，]/).map(function (x) { return x.trim(); }).filter(Boolean) };
      if (d.type === 'onto') patch.ver = d.ver;
      W.renameAsset(idx(d.type), d.type, d.i, patch);
      log('编辑资产', '更新「' + d.name + '」的属性');
      W.toast('资产属性已保存');
    } else if (m.kind === 'confirm') {
      if (m.target === 'space') {
        var nm = spaces(m.type)[m.i].name;
        W.removeSpace(m.type, m.i);
        st.spaceIdx[m.type] = Math.max(0, Math.min(st.spaceIdx[m.type], spaces(m.type).length - 1));
        st.focus[m.type] = 0;
        log('删除空间', '删除' + typeOf(m.type).spaceName + '「' + nm + '」');
        W.toast('空间已删除');
      } else {
        var name = (W.assetOf(idx(m.type), m.type, m.i) || {}).name || '';
        W.removeAsset(idx(m.type), m.type, m.i);
        var list = assets(m.type);
        st.focus[m.type] = Math.max(0, Math.min(st.focus[m.type], list.length - 1));
        log('删除资产', '删除' + typeOf(m.type).name + '「' + name + '」');
        W.toast('资产已删除');
      }
    }
    closeModal();
  }

  /* 工作台管理按钮：切类型 + 切空间 + 打开对应弹窗 */
  function openAction(type, si, ai, act) {
    type = type || 'kb';
    st.type = type; st.q = '';
    if (si != null && !isNaN(si) && si >= 0 && si < spaces(type).length) st.spaceIdx[type] = si;
    var list = assets(type);
    st.focus[type] = (ai != null && ai >= 0 && ai < list.length) ? ai : 0;
    if (act === 'newasset') openModal('newasset', { draft: { type: type, name: '', desc: '' } });
    else if (act === 'editasset' || act === 'delasset') {
      var a = focusAsset(type);
      if (!a) { refresh(); return; }
      if (act === 'editasset') {
        openModal('editasset', { draft: { type: type, i: st.focus[type], name: a.name, desc: a.desc || '',
          owner: a.owner || '我', state: a.state || '草稿', ver: a.ver || 'v1.0', tags: (a.tags || []).join(', ') } });
      } else {
        openModal('confirm', { target: 'asset', type: type, i: st.focus[type], title: '删除资产',
          submit: '确认删除', message: '确定删除「' + W.esc(a.name) + '」？该资产在工作台中的内容状态将一并清空。' });
      }
    } else refresh();
  }
  function bootAction() {
    try {
      var p = new URLSearchParams(location.search), act = p.get('act');
      if (!act) return;
      openAction(p.get('type'), parseInt(p.get('space'), 10), parseInt(p.get('asset'), 10), act);
      if (history.replaceState) history.replaceState(null, '', location.pathname);
    } catch (e) { /* 参数异常则普通打开 */ }
  }

  function inIndex() { return !!document.getElementById('land-nav'); }
  function enterWorkbench(type, si, ai) {
    if (inIndex()) window.dispatchEvent(new CustomEvent('uiwb:enter', { detail: { type: type, space: si, asset: ai } }));
    else W.hubEntry(type, si, ai);
  }
  function goBack() {
    if (document.getElementById('land-nav')) window.dispatchEvent(new CustomEvent('uiwb:goto', { detail: 'overview' }));
    else if (window.top && window.top !== window) {
      try { window.top.postMessage({ uiwb: 'overview' }, '*'); }
      catch (e) { window.location.href = 'index.html'; }
    } else window.location.href = 'index.html';
  }

  function mount() {
    var root = document.getElementById('hub-root');
    refresh();
    bootAction();

    root.addEventListener('click', function (e) {
      var t = e.target;
      function closest(sel) { return t.closest ? t.closest(sel) : null; }
      var el;

      if ((el = closest('[data-mask]')) && e.target === el) { closeModal(); return; }
      if (closest('[data-mclose]')) { closeModal(); return; }
      if (closest('[data-msubmit]')) { doSubmit(); return; }
      if ((el = closest('[data-mswatch]'))) { collect(); st.draft.color = el.getAttribute('data-mswatch'); refresh(); return; }
      if ((el = closest('[data-mtype]'))) { collect(); st.draft.type = el.getAttribute('data-mtype'); st.draft.file = ''; refresh(); return; }
      if (closest('[data-back]')) { goBack(); return; }

      if ((el = closest('[data-space-del]'))) {
        e.stopPropagation();
        var si = +el.getAttribute('data-space-del'), type = st.type, sp = spaces(type)[si];
        openModal('confirm', { kind: 'confirm', target: 'space', type: type, i: si, title: '删除空间',
          submit: '确认删除空间', message: '确定删除' + typeOf(type).spaceName + '「' + W.esc(sp.name) + '」？该空间下的 ' +
            (sp[type] || []).length + ' 个资产将一并移除。' });
        return;
      }
      if ((el = closest('[data-space-edit]'))) {
        e.stopPropagation();
        var s = spaces()[+el.getAttribute('data-space-edit')];
        openModal('editspace', { draft: { name: s.name, desc: s.desc, color: s.color } });
        return;
      }
      if ((el = closest('[data-htype]'))) {
        st.type = el.getAttribute('data-htype'); st.q = ''; refresh(); return;
      }
      if ((el = closest('[data-space]'))) {
        st.spaceIdx[st.type] = +el.getAttribute('data-space'); st.focus[st.type] = 0; st.q = '';
        refresh(); return;
      }
      if ((el = closest('[data-enter]'))) {
        var q = el.getAttribute('data-enter').split('|');
        enterWorkbench(q[0], idx(q[0]), +q[1]); return;
      }
      if ((el = closest('[data-hact]'))) {
        var a = el.getAttribute('data-hact'), type2 = el.getAttribute('data-type'), i = +el.getAttribute('data-i');
        if (a === 'newspace') openModal('newspace', { draft: { color: COLORS[0] } });
        else if (a === 'editspace') {
          var sp2 = space();
          openModal('editspace', { draft: { name: sp2.name, desc: sp2.desc, color: sp2.color } });
        } else if (a === 'newasset') openModal('newasset', { draft: { type: type2 || st.type, name: '', desc: '' } });
        else if (a === 'editasset') {
          var as = W.assetOf(idx(type2), type2, i);
          openModal('editasset', { draft: { type: type2, i: i, name: as.name, desc: as.desc || '', owner: as.owner || '我',
            state: as.state || '草稿', ver: as.ver || 'v1.0', tags: (as.tags || []).join(', ') } });
        } else if (a === 'dupasset') {
          var ni = W.duplicateAsset(idx(type2), type2, i);
          st.type = type2; st.focus[type2] = ni;
          log('复制资产', '复制「' + (W.assetOf(idx(type2), type2, ni) || {}).name + '」');
          W.toast('已复制，可继续编辑属性'); refresh();
        } else if (a === 'delasset') {
          var nm = (W.assetOf(idx(type2), type2, i) || {}).name;
          openModal('confirm', { target: 'asset', type: type2, i: i, title: '删除资产',
            submit: '确认删除', message: '确定删除「' + W.esc(nm) + '」？该资产在工作台中的内容状态将一并清空。' });
        }
        return;
      }
      if ((el = closest('[data-card]'))) {
        var p = el.getAttribute('data-card').split('|');
        st.type = p[0]; st.focus[p[0]] = +p[1]; refresh(); return;
      }
    });

    root.addEventListener('input', function (e) {
      if (e.target.id === 'hub-q') {
        st.q = e.target.value;
        var main = document.getElementById('hub-main');
        main.innerHTML = mainMarkup();
        var q = document.getElementById('hub-q');
        if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); }
      } else if (e.target.hasAttribute && e.target.hasAttribute('data-mfield')) {
        st.draft[e.target.getAttribute('data-mfield')] = e.target.value;
      }
    });
    root.addEventListener('change', function (e) {
      if (e.target.hasAttribute && e.target.hasAttribute('data-mfield')) {
        st.draft[e.target.getAttribute('data-mfield')] = e.target.value;
      }
    });
    window.addEventListener('message', function (e) {
      if (e.data && e.data.uiwb === 'overview') goBack();
    });
  }

  W.register('hub', {
    title: '空间与资产管理中心',
    subtitle: '三类空间各自独立 · 新建 / 管理资产 · 点击进入工作台',
    accent: '#4338ca', soft: '#eef0ff', icon: W.ICONS.manage,
    refs: 'Dify Workspace · Protégé Catalog · Neo4j Databases',
    html: function () { return '<div id="hub-root"></div>'; },
    mount: mount,
    openAction: openAction
  });
})();
