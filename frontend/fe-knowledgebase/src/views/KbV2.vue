<template>
<div class="kbv2" ref="rootEl" :style="shellH ? { height: shellH + 'px' } : null">
  <!-- ================= 页头 ================= -->
  <header class="kbv2-top">
    <div class="kbv2-brand">
      <div class="kbv2-mark">K</div>
      <div class="kbv2-brand-txt">
        <strong>KBase · 知识库管理台 <span class="kbv2-new">新版</span></strong>
        <span>文档资产 / 分块明细 / 元数据 / 版本权限 · 参考 Dify Knowledge · RAGFlow</span>
      </div>
    </div>
    <div class="kbv2-top-tools">
      <span class="kbv2-chip pink" v-if="kb">{{ kb.name }}</span>
      <span class="kbv2-chip green"><i class="kbv2-dot green"></i> 索引就绪</span>
      <span class="kbv2-chip gray">{{ (kb && kb.embedding_model) || 'bge-m3' }}</span>
    </div>
    <div class="kbv2-top-actions">
      <AiContextBar kind="kb" :embedding="(kb && kb.embedding_model) || ''" />
      <button class="kbv2-btn sm ghost" :title="leftCollapsed ? '展开左栏' : '收起左栏'" @click="togglePanel('left')">{{ leftCollapsed ? '»' : '«' }}</button>
      <button class="kbv2-btn sm ghost" :title="rightCollapsed ? '展开右栏' : '收起右栏'" @click="togglePanel('right')">{{ rightCollapsed ? '«' : '»' }}</button>
      <button class="kbv2-btn" @click="openLegalModal">⚖ 金融法律法规</button>
      <button class="kbv2-btn" @click="openMarriageModal">💍 婚姻法大全</button>
      <button class="kbv2-btn" disabled title="数据源同步尚未接入，请使用「上传文档」">数据源同步</button>
      <button class="kbv2-btn primary" @click="openUpload">＋ 上传文档</button>
    </div>
  </header>

  <!-- 全局错误提示 -->
  <div v-if="globalError" class="kbv2-banner">
    <span>请求失败：{{ globalError }}</span>
    <button class="kbv2-btn sm ghost" @click="globalError = ''">关闭</button>
  </div>

  <!-- ================= 上下文栏 ================= -->
  <div class="kbv2-ctx">
    <span class="kbv2-ctx-kind">知识名称</span>
    <select class="kbv2-sel" v-model.number="spaceId" aria-label="工作空间">
      <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
    </select>
    <span class="kbv2-slash">/</span>
    <select class="kbv2-sel main" v-model.number="kbId" aria-label="知识库">
      <option v-for="k in kbs" :key="k.id" :value="k.id">{{ k.name }}</option>
    </select>
    <span class="kbv2-badge" v-if="kb">{{ kb.docCount || 0 }} 篇 · v{{ kb.docCount || 0 }}</span>
    <span class="kbv2-ctx-meta">{{ currentSpace && currentSpace.description }}{{ kb && kb.description ? ' · ' + kb.description : '' }}</span>
    <span class="kbv2-ctx-acts">
      <button class="kbv2-btn sm" @click="openSpaceModal('new')">+ 空间</button>
      <button class="kbv2-btn sm" @click="openSpaceModal('edit')">编辑空间</button>
      <button class="kbv2-btn sm" @click="openKbModal('new')">＋ 新建</button>
      <button class="kbv2-btn sm" @click="openKbModal('rename')">重命名</button>
      <button class="kbv2-btn sm" @click="openKbModal('delete')">删除</button>
    </span>
  </div>

  <div class="kbv2-body" :class="{ 'hide-left': leftCollapsed, 'hide-right': rightCollapsed }">
    <!-- ================= 左栏 ================= -->
    <aside class="kbv2-left">
      <div class="kbv2-sec-h">当前空间 · 知识名称 <span class="hint">{{ kbs.length }}</span></div>
      <div class="kbv2-sec-b">
        <div v-if="kbsLoading" class="kbv2-loading">加载中…</div>
        <div v-else-if="!kbs.length" class="kbv2-empty small">该空间暂无知识库，点击上方「＋ 新建」创建</div>
        <div v-for="k in kbs" :key="k.id" class="kbv2-item" :class="{ on: k.id === kbId }" @click="kbId = k.id">
          <i class="kbv2-dot" :style="{ background: currentSpaceColor }"></i>
          <div class="kbv2-item-main">
            <b>{{ k.name }}</b>
            <span>{{ k.docCount || 0 }} 篇 · {{ k.chunkCount || 0 }} 分段</span>
          </div>
        </div>
      </div>

      <div class="kbv2-sec-h">目录分类 <span class="hint">{{ docFolder === 'all' ? '全部' : docFolder }}</span></div>
      <div class="kbv2-sec-b">
        <div class="kbv2-folder" :class="{ on: docFolder === 'all' }" @click="docFolder = 'all'">▸ 全部文档 <span>{{ allDocs.length }}</span></div>
        <div v-for="f in folders" :key="f" class="kbv2-folder" :class="{ on: docFolder === f }" @click="docFolder = f">▸ {{ f }} <span>{{ folderCount(f) }}</span></div>
      </div>

      <div class="kbv2-sec-h">数据源连接 <span class="hint">Datasource</span></div>
      <div class="kbv2-sec-b">
        <div class="kbv2-chips">
          <span class="kbv2-chip line on">本地文件</span>
          <span class="kbv2-chip line off" title="尚未接入">语雀</span>
          <span class="kbv2-chip line off" title="尚未接入">飞书</span>
          <span class="kbv2-chip line off" title="尚未接入">S3</span>
          <span class="kbv2-chip line off" title="尚未接入">网页抓取</span>
        </div>
        <div class="kbv2-kv">
          <div>存储</div><div>{{ (kb && kb.db_type) || '—' }}</div>
          <div>分块方式</div><div>{{ (kb && kb.chunk_mode) || '—' }}</div>
          <div>最近更新</div><div>{{ kb && kb.created_at ? fmt(kb.created_at) : '—' }}</div>
        </div>
      </div>
      <div class="kbv2-notice inset"><b>KB ≠ RAG</b>：这一页管的是「库」——文档、分段、元数据、版本、权限、命中统计；RAG 控制台才调 TopK / 阈值 / Rerank 做单次召回。</div>
    </aside>

    <!-- ================= 中栏 ================= -->
    <main class="kbv2-main">
      <div class="kbv2-tabs">
        <button v-for="t in tabs" :key="t[0]" class="kbv2-tab" :class="{ on: tab === t[0] }" @click="switchTab(t[0])">{{ t[1] }}</button>
        <span class="kbv2-grow"></span>
        <span class="kbv2-faint">{{ (kb && kb.name) || '未选择知识库' }}</span>
      </div>

      <!-- 文档管理工具栏 -->
      <div v-if="tab === 'docs'" class="kbv2-toolbar">
        <input class="kbv2-input search" v-model="docQ" placeholder="搜索文档名 / 标签…">
        <button v-if="isGoldenKb" class="kbv2-btn sm" style="border-color:#e5a8c6;color:#be185d" @click="openAnswerModal">★ 黄金问答管理</button>
        <select class="kbv2-select" v-model="docStatusFilter" aria-label="状态">
          <option value="">全部状态</option>
          <option v-for="f in docFilters" :key="f[0]" :value="f[0]">{{ f[1] }}（{{ statusCount(f[0]) }}）</option>
        </select>
        <select class="kbv2-select" v-model="docSourceFilter" aria-label="来源">
          <option value="">全部来源</option>
          <option v-for="s in docSourceOptions" :key="s" :value="s">{{ s }}（{{ docCountBy((d) => docSource(d) === s) }}）</option>
        </select>
        <select class="kbv2-select" v-model="docFolderFilter" aria-label="目录">
          <option value="">全部目录</option>
          <option v-for="f in docFolderOptions" :key="f" :value="f">{{ f }}（{{ docCountBy((d) => docDir(d) === f) }}）</option>
        </select>
        <select class="kbv2-select" v-model="docSensFilter" aria-label="密级">
          <option value="">全部密级</option>
          <option v-for="s in docSensOptions" :key="s" :value="s">{{ s }}（{{ docCountBy((d) => docSens(d) === s) }}）</option>
        </select>
        <select class="kbv2-select" v-model="docTagFilter" aria-label="标签">
          <option value="">全部标签</option>
          <option v-for="t in docTagOptions" :key="t" :value="t">{{ t }}（{{ docCountBy((d) => docTags(d).includes(t)) }}）</option>
        </select>
        <button class="kbv2-btn sm" @click="resetDocFilters">重置</button>
        <span class="kbv2-grow"></span>
        <span class="kbv2-faint">本页 {{ pagedDocs.length }} 篇 · 共 {{ filteredDocs.length }} 篇</span>
      </div>
      <div v-if="tab === 'docs' && checked.length" class="kbv2-batch">
        已选 <b>{{ checked.length }}</b> 篇文档
        <button class="kbv2-btn sm" @click="batchReparse">重新切分</button>
        <button class="kbv2-btn sm" @click="batchTag">打标签「已复核」</button>
        <button class="kbv2-btn sm" @click="batchRemove">移出知识库</button>
        <span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="checked = []">取消选择</button>
      </div>

      <div class="kbv2-content">
        <div v-if="!kbId" class="kbv2-empty big">请先在上方选择一个知识库</div>
        <div v-else-if="contentLoading" class="kbv2-loading">加载中…</div>

        <!-- ---------- Tab 1：文档管理 ---------- -->
        <template v-else-if="tab === 'docs'">
          <div class="kbv2-sumline">
            <span class="kbv2-chip pink">{{ allDocs.length }} 篇文档</span>
            <span class="kbv2-chip gray">{{ totalChunks }} 个分段</span>
            <span class="kbv2-chip gray">{{ statusStats.ready }} 就绪 · {{ statusStats.parsing }} 解析中 · {{ statusStats.error }} 异常 · {{ statusStats.off }} 停用</span>
          </div>
          <div v-if="!pagedDocs.length" class="kbv2-empty">没有符合条件的文档，换个搜索词或状态筛选试试。</div>
          <table v-else class="kbv2-table">
            <thead><tr>
              <th style="width:30px"><input type="checkbox" :checked="allChecked" @change="toggleCheckAll"></th>
              <th>文档名称</th><th style="width:88px">状态</th><th style="width:76px">来源</th><th style="width:60px">分段</th>
              <th style="width:60px">命中</th><th style="width:72px">大小</th><th style="width:112px">更新时间</th>
              <th style="width:58px">启用</th><th style="width:104px"></th>
            </tr></thead>
            <tbody>
              <tr v-for="d in pagedDocs" :key="d.id" :class="{ on: selectedDocId === d.id }" @click="selectDoc(d)">
                <td @click.stop><input type="checkbox" :checked="checked.includes(d.id)" @change="toggleCheck(d.id)"></td>
                <td>
                  <div class="kbv2-fname">
                    <span class="kbv2-ficon" :class="extClass(d.name)">{{ ext(d.name) }}</span>
                    <span class="kbv2-fname-txt"><b>{{ d.name }}</b><small>{{ meta(d).folder || '未分类' }} · {{ meta(d).owner || '—' }} · {{ meta(d).version || 'v1' }}</small></span>
                  </div>
                </td>
                <td><span class="kbv2-chip" :class="statusClass(d.status)"><i class="kbv2-dot" :class="statusClass(d.status)"></i>{{ statusText(d.status) }}</span></td>
                <td><span class="kbv2-chip line">{{ docSource(d) }}</span></td>
                <td class="mono">{{ d.chunks || '—' }}</td>
                <td class="mono">{{ hitMap[d.id] || '—' }}</td>
                <td class="faint">{{ fmtSize(d.size) }}</td>
                <td class="faint">{{ fmt(d.created_at) }}</td>
                <td @click.stop><label class="kbv2-switch"><input type="checkbox" :checked="d.status !== 'off'" @change="toggleDocStatus(d)"><i></i></label></td>
                <td @click.stop>
                  <button class="kbv2-btn sm ghost" @click="viewChunks(d)">分块</button>
                  <button class="kbv2-btn sm ghost" @click="openDocMenu(d)">···</button>
                </td>
              </tr>
            </tbody>
          </table>
          <div class="kbv2-pager">
            <button class="kbv2-btn sm" :disabled="docPage <= 1" @click="goDocPage(docPage - 1)">上一页</button>
            <span class="kbv2-faint">{{ docPage }} / {{ pageCount }}</span>
            <button class="kbv2-btn sm" :disabled="docPage >= pageCount" @click="goDocPage(docPage + 1)">下一页</button>
            <span class="kbv2-grow"></span>
            <span class="kbv2-faint">每页 {{ docSize }} 篇</span>
          </div>
          <div class="kbv2-notice"><b>批量操作与状态联动</b>：勾选行可重新解析 / 打标签 / 移出；关闭「启用」后文档进入 off 状态，仅退出召回范围，文件与分段仍保留在库内。</div>
        </template>

        <!-- ---------- Tab 2：分块明细 ---------- -->
        <template v-else-if="tab === 'chunks'">
          <div class="kbv2-sumline">
            <select class="kbv2-select" :value="inspectorDoc ? inspectorDoc.id : ''" aria-label="切换文档" @change="switchChunkDoc($event.target.value)">
              <option v-for="d in allDocs" :key="d.id" :value="d.id">{{ d.name }}（{{ d.chunks || 0 }} 段）</option>
            </select>
            <span class="kbv2-chip gray">{{ settings.chunkMode === 'parent' ? '父子模式 · 子块检索 / 父块补全' : '通用模式 · 分段即检索单位' }}</span>
            <span class="kbv2-grow"></span>
            <button class="kbv2-btn sm" @click="loadChunks(true)">按当前规则预览区块</button>
          </div>
          <div class="kbv2-chtoolbar">
            <input class="kbv2-input" v-model="chunkQ" placeholder="搜索索引名 / 分块名 / 问答内容…">
            <select class="kbv2-select" v-model="chunkTypeFilter" aria-label="分块类型">
              <option value="">全部分块类型</option>
              <option v-for="t in chunkTypeOptions" :key="t" :value="t">{{ t }}（{{ chunkCountBy((c) => chunkTypeName(c) === t) }}）</option>
            </select>
            <select class="kbv2-select" v-model="chunkStatusFilter" aria-label="分块状态">
              <option value="">全部分块状态</option>
              <option v-for="s in chunkStatusOptions" :key="s" :value="s">{{ chunkStatusText(s) }}（{{ chunkCountBy((c) => c.status === s) }}）</option>
            </select>
            <select class="kbv2-select" v-model="chunkTagFilter" aria-label="分块标签">
              <option value="">全部分块标签</option>
              <option v-for="t in chunkTagOptions" :key="t" :value="t">{{ t }}（{{ chunkCountBy((c) => (c.tags || []).includes(t)) }}）</option>
            </select>
            <button class="kbv2-btn sm" @click="resetChunkFilters">重置</button>
            <span class="kbv2-grow"></span><span class="kbv2-faint">点击行展开原文 · 点「详情」编辑问答</span>
          </div>
          <div class="kbv2-sumline">
            <span>共 <b>{{ filteredChunks.length }}</b> 个分块</span>
            <span>已索引 <b class="ok">{{ indexedChunks }}</b></span>
            <span>累计使用 <b class="pink">{{ sumUse }}</b> 次</span>
            <span>累计命中 <b class="pink">{{ sumHit }}</b> 次</span>
            <span>最大长度 {{ settings.chunkSize }} tok</span><span>重叠 {{ settings.overlap }} tok</span>
          </div>
          <div v-if="!filteredChunks.length" class="kbv2-empty">{{ inspectorDoc ? '没有符合条件的分块，换个筛选或搜索词试试。' : '当前知识库暂无文档，先上传文档完成解析。' }}</div>
          <table v-else class="kbv2-table kbv2-ch-tbl">
            <thead><tr>
              <th style="width:112px">索引名</th><th style="width:76px">分块类型</th><th style="width:146px">分块名</th>
              <th>问答内容</th><th style="width:160px">标签 & 分类</th><th style="width:86px">状态</th>
              <th style="width:84px">使用次数</th><th style="width:84px">命中次数</th><th style="width:52px"></th>
            </tr></thead>
            <tbody>
              <template v-for="c in filteredChunks" :key="c.id">
                <tr :class="{ on: expanded.includes(c.id) }" @click="toggleExpand(c.id)">
                  <td><span class="kbv2-idx">{{ c.key }}</span></td>
                  <td><span class="kbv2-ctype" :style="typeStyle(c.type)">{{ typeText(c.type) }}</span></td>
                  <td><b>{{ c.name }}</b><div class="kbv2-faint tiny">#{{ c.idx + 1 }} · {{ c.content.length }} chars</div></td>
                  <td class="kbv2-qacell">
                    <div v-if="c.qa.q"><b>Q</b> {{ c.qa.q }}</div>
                    <div class="kbv2-faint"><b>A</b> {{ clip(c.qa.a, 62) }}</div>
                  </td>
                  <td><div class="kbv2-chtags"><span class="kbv2-chip line">{{ meta(inspectorDoc).folder || '未分类' }}</span><span v-for="t in c.tags" :key="t" class="kbv2-chip line">{{ t }}</span></div></td>
                  <td><span class="kbv2-chip" :class="chunkStatusClass(c.status)"><i class="kbv2-dot" :class="chunkStatusClass(c.status)"></i>{{ chunkStatusText(c.status) }}</span></td>
                  <td class="kbv2-numcell">{{ c.useCount }}<i><b :style="{ width: barWidth(c.useCount, sumUse) }"></b></i></td>
                  <td class="kbv2-numcell">{{ c.hitCount }}<i><b :style="{ width: barWidth(c.hitCount, sumHit) }"></b></i></td>
                  <td @click.stop><button class="kbv2-btn sm ghost" @click="openChunkModal(c)">详情</button></td>
                </tr>
                <tr v-if="expanded.includes(c.id)" class="kbv2-expand-row"><td colspan="9">
                  <div class="kbv2-expand">
                    <template v-if="c.qa.q"><span class="lb">问题：</span>{{ c.qa.q }}<br></template>
                    <span class="lb">答案 / 原文：</span>{{ c.qa.a }}<br>
                    <span class="lb">索引信息：</span>{{ settings.emb }} · {{ settings.indexMethod === 'high' ? '向量 + 全文' : '仅倒排' }} · 重叠 {{ settings.overlap }} tok · {{ c.updatedAt }}
                  </div>
                </td></tr>
              </template>
            </tbody>
          </table>
          <div class="kbv2-notice"><b>分块是知识库里最小的可管理单元</b>：每个块有独立索引名、类型、问答、标签与状态。「使用」是送入模型生成答案的次数，「命中」是被检索召回的次数。编辑问答后需重新向量化才会影响检索。</div>
        </template>

        <!-- ---------- Tab 3：AI 语义检索（RAG） ---------- -->
        <template v-else-if="tab === 'search'">
          <div class="kbv2-search-panel">
            <div class="kbv2-sumline kbv2-search-sum">
              <span class="kbv2-chip pink">自然语言检索</span>
              <span class="kbv2-chip gray">{{ searchBackend || 'RAG' }}</span>
              <span class="kbv2-chip gray">命中 {{ searchHits.length }} 条</span>
              <span class="kbv2-grow"></span>
              <span class="kbv2-faint">TopK {{ searchTopK }} · 检索方式 {{ searchMode === 'rag' ? 'RAG（语义优先）' : (searchMode === 'semantic' ? '语义向量' : (searchMode === 'keyword' ? '关键词' : '全文倒排')) }}</span>
            </div>
            <div class="kbv2-sec-h flat">提问</div>
            <div class="row kbv2-search-bar">
              <input class="kbv2-input kbv2-search-input" v-model="searchQ" placeholder="用自然语言提问，例如：请假流程是怎样的？"
                     @keydown.enter="runSearch">
              <select class="kbv2-select kbv2-search-select" v-model="searchMode">
                <option value="fulltext">全文检索</option>
                <option value="semantic">语义检索</option>
                <option value="rag">RAG 检索</option>
                <option value="keyword">关键词检索</option>
              </select>
              <select class="kbv2-select kbv2-search-select" v-model.number="searchTopK">
                <option :value="5">Top 5</option><option :value="10">Top 10</option><option :value="20">Top 20</option>
              </select>
              <button class="kbv2-btn primary kbv2-search-btn" :disabled="searchBusy || !kbId || !searchQ.trim()" @click="runSearch">
                {{ searchBusy ? '检索中…' : '🔍 检索' }}
              </button>
              <button class="kbv2-btn kbv2-search-btn" :disabled="answerBusy || searchBusy || !kbId || !searchQ.trim()" @click="runAnswer"
                      title="先检索分块，再由顶栏选择的大模型基于片段作答">
                {{ answerBusy ? '生成中…' : '✦ AI 回答' }}
              </button>
            </div>
          </div>
          <div class="kbv2-row top">
            <div class="kbv2-col">
              <div v-if="searchAnswer" class="kbv2-answer">
                <div class="kbv2-row">
                  <span class="kbv2-chip pink">AI 回答</span>
                  <span class="kbv2-chip gray">{{ searchAnswerModel || '模型' }}</span>
                  <span class="kbv2-grow"></span>
                  <button class="kbv2-btn sm ghost" @click="searchAnswer = ''">清除</button>
                </div>
                <pre class="kbv2-answer-body">{{ searchAnswer }}</pre>
              </div>
              <div v-if="answerBusy" class="kbv2-empty">正在结合命中的分块生成回答…</div>
              <div v-if="!searchHits.length && !searchBusy" class="kbv2-empty">
                输入问题后检索当前知识库的分块内容，命中结果会显示来源文档、分块位置与相关度。
              </div>
              <div v-for="(h, i) in searchHits" :key="i" class="kbv2-hit-card">
                <div class="kbv2-row">
                  <span class="kbv2-chip pink">#{{ i + 1 }}</span>
                  <b>{{ h.title }}</b>
                  <span class="kbv2-chip line">{{ h.meta }}</span>
                  <span class="kbv2-grow"></span>
                  <span class="kbv2-faint tiny">score {{ fmtScore(h.score) }}</span>
                </div>
                <pre class="kbv2-hit-body">{{ h.content }}</pre>
                <div class="kbv2-row" v-if="h.docId">
                  <button class="kbv2-btn sm ghost" @click="gotoHitDoc(h)">定位到来源文档 →</button>
                </div>
              </div>
              <div v-if="searchBusy" class="kbv2-empty">检索中…</div>
              <div class="kbv2-notice"><b>统一检索入口</b>：<span class="mono">POST /api/rag/query</span>
                （source_type=kb，mode=fulltext / semantic / rag / keyword），四种模式均由后端分派。
                RAG 命中历史法规（如《婚姻法》）且问题涉及现行制度时，会自动补充同法域现行法（如《民法典》）并标注来源。</div>
            </div>
            <div class="kbv2-col">
              <div class="kbv2-sec-h flat">检索范围</div>
              <div class="kbv2-kv wide">
                <div>当前知识库</div><div>{{ (kb && kb.name) || '—' }}</div>
                <div>文档总数</div><div>{{ allDocs.length }} 篇</div>
                <div>分块总数</div><div>{{ totalChunks }} 个</div>
                <div>已索引</div><div>{{ statusStats.ready }} 篇</div>
                <div>检索后端</div><div>{{ searchBackend || '—' }}</div>
              </div>
              <div class="kbv2-sec-h flat">命中分布</div>
              <div v-if="!searchHits.length" class="kbv2-empty small">暂无命中数据</div>
              <div v-for="(h, i) in searchHits" :key="'d' + i" class="kbv2-hrow">
                <span class="nm" :title="h.title">{{ h.title }}</span>
                <span class="tr"><i :style="{ width: barWidth(h.score, searchMaxScore) }"></i></span>
                <span class="vl">{{ fmtScore(h.score) }}</span>
              </div>
              <div class="kbv2-notice inset">KB 管理台看的是「库」，RAG 控制台看的是「管道」。这里把召回入口直接放在知识库旁边，
                便于在同一个上下文里验证「切好的分块能不能被问出来」。</div>
            </div>
          </div>
        </template>

        <!-- ---------- Tab 4：元数据与标签 ---------- -->
        <template v-else-if="tab === 'meta'">
          <div class="kbv2-sumline">
            <span class="kbv2-chip pink">元数据字段 {{ metaFields.length }}</span>
            <span class="kbv2-chip gray">{{ settings.metaFilter ? '已启用按元数据过滤召回范围' : '未启用元数据过滤' }}</span>
          </div>
          <div class="kbv2-notice"><b>元数据过滤是一等公民</b>：给每个文档打上密级 / 生效日期 / 负责人，检索时先按条件裁剪候选集，再做向量召回——既降噪也是权限边界。下方构建器还原这一交互。</div>
          <div class="kbv2-sec-h flat">过滤条件构建器</div>
          <div class="kbv2-row">
            <select class="kbv2-select" style="width:150px" v-model="metaKey">
              <option value="sens">密级 sens</option><option value="owner">负责人 owner</option>
              <option value="folder">目录 folder</option><option value="version">版本 version</option>
            </select>
            <input class="kbv2-input grow" v-model="metaVal" placeholder="填写匹配值">
            <button class="kbv2-btn primary" @click="applyMeta">应用过滤</button>
          </div>
          <div class="kbv2-sumline">条件 <code class="mono">{{ metaKey }} contains "{{ metaVal }}"</code> → 命中 <b class="pink">{{ metaMatched }}</b> 篇文档（共 {{ allDocs.length }} 篇）</div>
          <div class="kbv2-sec-h flat">字段配置</div>
          <table class="kbv2-table"><thead><tr><th>字段键</th><th>类型</th><th>可作为过滤条件</th><th>示例值</th></tr></thead><tbody>
            <tr v-for="f in metaFields" :key="f[0]"><td class="mono">{{ f[0] }}</td><td class="faint">{{ f[1] }}</td><td><span class="kbv2-chip" :class="f[2] === '是' ? 'green' : 'gray'">{{ f[2] }}</span></td><td class="faint">{{ f[3] }}</td></tr>
          </tbody></table>
          <div class="kbv2-sec-h flat">文档元数据一览（点「编辑」修改并落库）</div>
          <table class="kbv2-table"><thead><tr><th>文档</th><th>密级</th><th>负责人</th><th>标签</th><th>版本</th><th style="width:64px"></th></tr></thead><tbody>
            <tr v-for="d in allDocs" :key="d.id">
              <td>{{ d.name }}</td>
              <td><span class="kbv2-chip" :class="sensClass(meta(d).sens)">{{ meta(d).sens || '—' }}</span></td>
              <td class="faint">{{ meta(d).owner || '—' }}</td>
              <td><span v-for="t in (meta(d).tags || [])" :key="t" class="kbv2-chip line">{{ t }}</span></td>
              <td class="mono">{{ meta(d).version || 'v1' }}</td>
              <td><button class="kbv2-btn sm ghost" @click="openMetaEdit(d)">编辑</button></td>
            </tr>
          </tbody></table>
        </template>

        <!-- ---------- Tab 5：版本与权限 ---------- -->
        <template v-else-if="tab === 'version'">
          <div class="kbv2-row top">
            <div class="kbv2-col">
              <div class="kbv2-sec-h flat">版本历史 · {{ kb && kb.name }} <button class="kbv2-btn sm primary right" @click="openVersionModal">+ 新建版本</button></div>
              <div v-if="!versions.length" class="kbv2-empty small">暂无版本记录，点击「新建版本」保存快照</div>
              <div v-else class="kbv2-tl">
                <div v-for="(v, i) in versions" :key="v.id" class="kbv2-tl-item">
                  <span class="v">{{ v.version }}</span>
                  <span v-if="i === 0" class="kbv2-chip green right-inline">当前</span>
                  <button v-else class="kbv2-btn sm ghost right-inline" @click="rollbackVersion(v)">回滚到此版本</button>
                  <div class="kbv2-faint">{{ fmt(v.createdAt) }} · {{ v.doc_count }} 篇 / {{ v.chunk_count }} 分段</div>
                  <div class="kbv2-faint">{{ v.remark || '—' }}</div>
                </div>
              </div>
              <div class="kbv2-notice"><b>版本记录</b>：文档不是一次性上传的文件，而是有版本、有 remark、可回滚的条目；回滚会生成一条新版本记录，不会删除历史。</div>
            </div>
            <div class="kbv2-col">
              <div class="kbv2-sec-h flat">权限矩阵</div>
              <table class="kbv2-table"><thead><tr><th>角色</th><th>读取</th><th>上传/编辑</th><th>发布</th><th>下载原件</th></tr></thead><tbody>
                <tr v-for="r in roleMatrix" :key="r[0]"><td>{{ r[0] }}</td><td v-for="(x, j) in r.slice(1)" :key="j" :class="x ? 'ok' : 'faint'">{{ x ? '✓ 允许' : '— 禁止' }}</td></tr>
              </tbody></table>
              <div class="kbv2-sec-h flat">同步策略</div>
              <div class="kbv2-kv wide"><div>同步方式</div><div>增量同步（按 mtime + hash）</div><div>源端删除</div><div>同步删除</div><div>更新后</div><div>自动重新切块与向量化</div></div>
            </div>
          </div>
        </template>

        <!-- ---------- Tab 6：命中分析 ---------- -->
        <template v-else-if="tab === 'hits'">
          <div class="kbv2-sumline">
            <span class="kbv2-chip pink">近 30 天命中 {{ hitData.total || 0 }} 次</span>
            <span class="kbv2-chip gray">零命中文档 {{ (hitData.zero || []).length }} 篇</span>
          </div>
          <div class="kbv2-row top">
            <div class="kbv2-col">
              <div class="kbv2-sec-h flat">文档命中排行</div>
              <div v-if="!(hitData.ranking || []).length" class="kbv2-empty small">暂无命中数据</div>
              <div v-for="d in (hitData.ranking || []).slice(0, 8)" :key="d.docId" class="kbv2-hrow">
                <span class="nm" :title="d.name">{{ d.name }}</span>
                <span class="tr"><i :style="{ width: barWidth(d.hits, hitData.total) }"></i></span>
                <span class="vl">{{ d.hits }}</span>
              </div>
            </div>
            <div class="kbv2-col">
              <div class="kbv2-sec-h flat">近 7 日引用趋势</div>
              <svg class="kbv2-trend" viewBox="0 0 380 96" preserveAspectRatio="none">
                <line x1="18" y1="80" x2="368" y2="80" stroke="#e3e9f1" stroke-width="1"/>
                <line x1="18" y1="45" x2="368" y2="45" stroke="#eef2f8" stroke-width="1" stroke-dasharray="3 3"/>
                <polyline :points="trendPoints" fill="none" stroke="#db2777" stroke-width="2.2" stroke-linejoin="round"/>
                <circle v-for="(n, i) in (hitData.trend || [])" :key="i" :cx="18 + i * (340 / Math.max(1, (hitData.trend || []).length - 1))" :cy="80 - n / Math.max(1, trendMax) * 62" r="3" fill="#fff" stroke="#db2777" stroke-width="1.8"/>
              </svg>
              <div class="kbv2-sec-h flat">需要关注的文档</div>
              <div v-if="!(hitData.zero || []).length" class="kbv2-empty small">全部文档都有命中记录。</div>
              <div v-for="d in (hitData.zero || [])" :key="d.docId" class="kbv2-hrow">
                <span class="nm">{{ d.name }}</span><span class="kbv2-chip orange">{{ statusText(d.status) }}</span><span class="vl">0</span>
              </div>
            </div>
          </div>
          <div class="kbv2-notice"><b>命中分析是「库」而不是「检索」的指标</b>：它回答哪些内容真正被用到、哪些长期零命中该归档；RAG 控制台的 TopK / 阈值调的是单次召回，两者不在一个层面。</div>
        </template>
      </div>
    </main>

    <!-- ================= 右栏 ================= -->
    <aside class="kbv2-right">
      <div class="kbv2-sec-h">入库流水线 <span class="hint">按文档状态推导</span></div>
      <div class="kbv2-sec-b">
        <div v-for="(p, i) in pipeSteps" :key="i" class="kbv2-pipe-step" :class="i < pipeStage ? 'done' : (i === pipeStage ? 'active' : '')">
          <span class="n">{{ i < pipeStage ? '✓' : i + 1 }}</span>
          <span class="t"><b>{{ p[0] }}</b><br><span class="kbv2-faint tiny">{{ p[1] }}</span></span>
          <span class="kbv2-faint tiny">{{ i < pipeStage ? '完成' : (i === pipeStage ? '进行中' : '等待') }}</span>
        </div>
        <div class="kbv2-bar"><i :style="{ width: (pipeStage / 4 * 100) + '%' }"></i></div>
        <div class="kbv2-row"><span class="kbv2-faint tiny">{{ pipeStage }}/4 阶段 · 按当前文档与分块状态推导，非实时任务进度</span><span class="kbv2-grow"></span><button class="kbv2-btn sm" @click="reindex" :disabled="!inspectorDoc">重新索引</button></div>
      </div>

      <div class="kbv2-sec-h">当前文档 <span class="hint">Inspector</span></div>
      <div class="kbv2-sec-b">
        <div v-if="!inspectorDoc" class="kbv2-empty small">该知识库还没有文档</div>
        <template v-else>
          <div class="kbv2-kv">
            <div>文档 ID</div><div class="mono">{{ inspectorDoc.id }}</div>
            <div>格式 / 大小</div><div>{{ ext(inspectorDoc.name) }} · {{ fmtSize(inspectorDoc.size) }}</div>
            <div>目录</div><div>{{ meta(inspectorDoc).folder || '未分类' }}</div>
            <div>负责人</div><div>{{ meta(inspectorDoc).owner || '—' }}</div>
            <div>密级</div><div>{{ meta(inspectorDoc).sens || '—' }}</div>
            <div>版本</div><div>{{ meta(inspectorDoc).version || 'v1' }} · {{ fmt(inspectorDoc.created_at) }}</div>
            <div>分段 / 命中</div><div>{{ inspectorDoc.chunks || 0 }} chunks · {{ hitMap[inspectorDoc.id] || 0 }} 次</div>
          </div>
          <div class="kbv2-sec-h flat">标签</div>
          <div class="kbv2-chips" style="margin-bottom:8px">
            <span v-for="t in (meta(inspectorDoc).tags || [])" :key="t" class="kbv2-chip pink">{{ t }}</span>
            <button class="kbv2-btn sm ghost" @click="openMetaEdit(inspectorDoc)">+ 编辑</button>
          </div>
          <div class="kbv2-row wrap gap4">
            <button class="kbv2-btn sm" @click="viewChunks(inspectorDoc)">查看分块明细</button>
            <button class="kbv2-btn sm" @click="reparseDoc(inspectorDoc)">按当前规则重新切分</button>
            <button class="kbv2-btn sm" @click="setDocStatus(inspectorDoc, inspectorDoc.status === 'off' ? 'ready' : 'off')">{{ inspectorDoc.status === 'off' ? '启用' : '停用' }}</button>
          </div>
        </template>
      </div>

      <template v-if="isGoldenKb">
        <div class="kbv2-sec-h">黄金答案库 <span class="hint">Golden Answer</span></div>
        <div class="kbv2-sec-b">
          <div class="kbv2-notice inset">每条问答独立成文档与分块，录入后即可被检索召回。共 {{ answerTotal }} 条问答。</div>
          <div class="kbv2-row" style="margin-top:8px"><button class="kbv2-btn primary block" @click="openAnswerModal">黄金问答管理</button></div>
        </div>
      </template>

      <div class="kbv2-sec-h">索引与分段设置</div>
      <div class="kbv2-sec-b">
        <div class="kbv2-field"><label>分段模式</label>
          <select class="kbv2-select" v-model="settings.chunkMode">
            <option value="paragraph">按段落 Paragraph</option>
            <option value="sentence">按句子 Sentence</option>
            <option value="fixed">固定长度 Fixed</option>
          </select>
        </div>
        <div class="kbv2-field"><label>分段最大长度 <b>{{ settings.chunkSize }} 字符</b></label><input type="range" min="128" max="1024" step="64" v-model.number="settings.chunkSize"></div>
        <div class="kbv2-field"><label>分段重叠 <b>{{ settings.overlap }} 字符</b></label><input type="range" min="0" max="200" step="10" v-model.number="settings.overlap"></div>
        <div class="kbv2-field"><label>Embedding 模型</label>
          <select class="kbv2-select" v-model="settings.emb"><option value="bge-m3">bge-m3</option><option value="text-embedding-ada-002">text-embedding-ada-002</option><option value="nomic-embed-text">nomic-embed-text</option><option value="bge-large-zh">bge-large-zh</option></select>
        </div>
        <div class="kbv2-field"><label>索引方法</label>
          <select class="kbv2-select" v-model="settings.indexMethod"><option value="high">高质量 · 向量 + 全文</option><option value="eco">经济 · 仅倒排</option></select>
        </div>
        <div class="kbv2-switch-row"><span>启用元数据过滤</span><label class="kbv2-switch"><input type="checkbox" v-model="settings.metaFilter"><i></i></label></div>
        <button class="kbv2-btn primary block" @click="saveSettings">保存设置</button>
        <div class="kbv2-notice inset">修改分段规则只影响<b>后续入库与重索引</b>；已生成的分段不会自动变化，需重新解析文档。</div>
      </div>
      <div class="kbv2-sec-h">向量覆盖（pgvector）</div>
      <div v-if="kb && kb.db_type === 'pg'" class="kbv2-sec-b">
        <div class="kbv2-row">
          <span class="kbv2-faint tiny">分块 {{ vectorStats?.total || 0 }} · q {{ vectorStats?.qVec || 0 }} · a {{ vectorStats?.aVec || 0 }} · reply {{ vectorStats?.replyVec || 0 }}</span>
          <span class="kbv2-grow"></span>
          <button class="kbv2-btn sm" :disabled="vectorBusy" @click="loadVectorStats">刷新</button>
        </div>
        <button class="kbv2-btn primary block" style="margin-top:6px" :disabled="vectorBusy" @click="runVectorize">
          {{ vectorBusy ? '向量化中…' : '生成 / 补齐向量' }}
        </button>
        <div class="kbv2-notice inset">真实调用 Embedding 服务写入 <b>kb_{{ kbId }}_vectors</b>，已存在的分块自动跳过。</div>
      </div>
      <div v-else class="kbv2-sec-b"><div class="kbv2-notice inset">当前存储不支持 pgvector 向量化，请切换到 PostgreSQL 存储。</div></div>
    </aside>
  </div>

  <footer class="kbv2-status">
    <span>空间 <b>{{ currentSpace && currentSpace.name || '—' }}</b></span>
    <span>知识库 <b>{{ (kb && kb.name) || '—' }}</b></span>
    <span>文档 <b>{{ allDocs.length }}</b></span><span>分段 <b>{{ totalChunks }}</b></span>
    <span class="kbv2-grow"></span>
    <span><i class="kbv2-dot green"></i> 后端已连接 · {{ (kb && kb.db_type) || 'genai_kb' }}</span>
  </footer>

  <!-- ================= 弹窗：空间 ================= -->
  <div v-if="spaceModal" class="kbv2-mask" @click.self="spaceModal = null">
    <div class="kbv2-modal">
      <div class="kbv2-modal-h"><b>{{ spaceModal === 'new' ? '新增空间' : '编辑空间' }}</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="spaceModal = null">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-field"><label>空间名称</label><input class="kbv2-input" v-model="spaceForm.name" placeholder="如：睡眠健康资料空间"></div>
        <div class="kbv2-field"><label>标识色</label><div class="kbv2-chips"><button v-for="c in spaceColors" :key="c" class="kbv2-swatch" :class="{ on: spaceForm.color === c }" :style="{ background: c, color: c }" @click="spaceForm.color = c"></button></div></div>
        <div class="kbv2-field"><label>空间描述</label><textarea class="kbv2-textarea" v-model="spaceForm.description" placeholder="这个空间放什么内容"></textarea></div>
        <div v-if="spaceModal === 'edit'" class="kbv2-notice inset">删除空间需先移除其下全部知识库；编辑名称与描述会同步到上下文栏。</div>
      </div>
      <div class="kbv2-modal-f">
        <button v-if="spaceModal === 'edit'" class="kbv2-btn danger" @click="deleteSpace">删除空间</button>
        <span class="kbv2-grow"></span>
        <button class="kbv2-btn" @click="spaceModal = null">取消</button>
        <button class="kbv2-btn primary" @click="submitSpace">{{ spaceModal === 'new' ? '创建空间' : '保存修改' }}</button>
      </div>
    </div>
  </div>

  <!-- ================= 弹窗：知识库 ================= -->
  <div v-if="kbModal" class="kbv2-mask" @click.self="kbModal = null">
    <div class="kbv2-modal">
      <div class="kbv2-modal-h"><b>{{ kbModal === 'new' ? '新建知识库' : kbModal === 'rename' ? '重命名知识库' : '删除知识库' }}</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="kbModal = null">×</button></div>
      <div class="kbv2-modal-b" v-if="kbModal !== 'delete'">
        <div class="kbv2-field"><label>知识库名称</label><input class="kbv2-input" v-model="kbForm.name" placeholder="如：睡眠健康知识库"></div>
        <div class="kbv2-field"><label>描述</label><textarea class="kbv2-textarea" v-model="kbForm.description"></textarea></div>
        <template v-if="kbModal === 'new'">
          <div class="kbv2-field"><label>知识库类型</label><select class="kbv2-select" v-model="kbForm.kb_type">
            <option value="golden_answer">黄金答案库（单条 / Excel 批量录入问答）</option>
            <option value="file">文件知识库（txt/json/html/excel/pdf 自动解析）</option>
            <option value="doc">文档知识库（兼容）</option>
          </select><div class="kbv2-form-help">类型决定入库与解析方式；创建后可在文档 Tab 使用专属管理入口。</div></div>
          <div class="kbv2-field"><label>存储类型</label><select class="kbv2-select" v-model="kbForm.db_type"><option value="pg">PostgreSQL</option><option value="es">Elasticsearch</option></select></div>
          <div class="kbv2-field"><label>连接配置（JSON）</label><textarea class="kbv2-textarea" v-model="kbForm.db_config"></textarea><div class="kbv2-form-help">创建时可先测试连接；PG 需 host/port/user/password/dbname，ES 需 url/user/password。</div><button class="kbv2-btn sm" style="margin-top:6px" :disabled="connBusy" @click="testConnection">{{ connBusy ? '测试中…' : '测试连接' }}</button></div>
        </template>
      </div>
      <div class="kbv2-modal-b" v-else><div class="kbv2-notice">确认删除知识库「{{ kb && kb.name }}」？其下文档与分块将一并删除，操作不可撤销。</div></div>
      <div class="kbv2-modal-f"><span class="kbv2-grow"></span><button class="kbv2-btn" @click="kbModal = null">取消</button><button class="kbv2-btn" :class="kbModal === 'delete' ? 'danger' : 'primary'" @click="submitKb">{{ kbModal === 'delete' ? '确认删除' : '保存' }}</button></div>
    </div>
  </div>

  <!-- ================= 弹窗：分块详情 ================= -->
  <div v-if="chunkModal" class="kbv2-mask" @click.self="chunkModal = null">
    <div class="kbv2-modal wide">
      <div class="kbv2-modal-h">
        <span class="kbv2-ctype" :style="typeStyle(chunkModal.chunk.type)">{{ typeText(chunkModal.chunk.type) }}</span>
        <b>{{ chunkModal.chunk.name }}</b><span class="kbv2-idx">{{ chunkModal.chunk.key }}</span>
        <span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="chunkModal = null">× 关闭</button>
      </div>
      <div class="kbv2-modal-b row top">
        <div class="kbv2-col">
          <div class="kbv2-sec-h flat">问答内容</div>
          <div class="kbv2-qabox"><div class="lb">问题 Question</div><textarea v-if="chunkModal.edit" v-model="chunkModal.form.q"></textarea><div v-else class="tx">{{ chunkModal.chunk.qa.q || '未填写' }}</div></div>
          <div class="kbv2-qabox"><div class="lb">答案 / 原文 Answer</div><textarea v-if="chunkModal.edit" v-model="chunkModal.form.a"></textarea><div v-else class="tx">{{ chunkModal.chunk.qa.a || '未填写' }}</div></div>
          <div class="kbv2-qabox" v-if="chunkModal.edit"><div class="lb">标签（逗号分隔）</div><input class="kbv2-input" v-model="chunkModal.form.tagsText"></div>
          <div class="kbv2-notice inset">这里的问答内容会作为召回后送入模型的上下文；编辑后需重新向量化才会影响检索结果。</div>
        </div>
        <div class="kbv2-col">
          <div class="kbv2-sec-h flat">索引与归属</div>
          <div class="kbv2-kv wide">
            <div>索引名</div><div class="mono">{{ chunkModal.chunk.key }}</div>
            <div>分块类型</div><div>{{ typeText(chunkModal.chunk.type) }}</div>
            <div>分块名</div><div>{{ chunkModal.chunk.name }}</div>
            <div>标签</div><div>{{ chunkModal.chunk.tags.join(' / ') || '—' }}</div>
            <div>状态</div><div>{{ chunkStatusText(chunkModal.chunk.status) }}</div>
            <div>使用次数</div><div>{{ chunkModal.chunk.useCount }} 次</div>
            <div>命中次数</div><div>{{ chunkModal.chunk.hitCount }} 次</div>
            <div>更新时间</div><div>{{ chunkModal.chunk.updatedAt }}</div>
          </div>
        </div>
      </div>
      <div class="kbv2-modal-f">
        <template v-if="chunkModal.edit">
          <button class="kbv2-btn primary" @click="saveChunk">保存问答</button><button class="kbv2-btn" @click="chunkModal.edit = false">取消</button>
        </template>
        <template v-else>
          <button class="kbv2-btn primary" @click="chunkModal.edit = true">编辑问答</button>
          <button class="kbv2-btn" @click="toggleChunkStatus(chunkModal.chunk)">{{ chunkModal.chunk.status === 'off' ? '启用此块' : '停用此块' }}</button>
          <button class="kbv2-btn" @click="revecChunk(chunkModal.chunk)">重新向量化</button>
          <button class="kbv2-btn danger" @click="deleteChunk(chunkModal.chunk)">删除</button>
        </template>
        <span class="kbv2-grow"></span><button class="kbv2-btn ghost" @click="copyText(chunkModal.chunk.key)">复制索引名</button>
      </div>
    </div>
  </div>

  <!-- ================= 弹窗：上传文档 ================= -->
  <div v-if="uploadModal" class="kbv2-mask" @click.self="uploadModal = null">
    <div class="kbv2-modal">
      <div class="kbv2-modal-h"><b>上传文档</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="uploadModal = null">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-field"><label>文档名称</label><input class="kbv2-input" v-model="uploadForm.name" placeholder="留空则使用文件名"></div>
        <div class="kbv2-field"><label>选择文件（可选）</label><input type="file" @change="onFileChange"></div>
        <div class="kbv2-field"><label>或直接粘贴文本</label><textarea class="kbv2-textarea" v-model="uploadForm.text" placeholder="不使用文件时，文本内容必填"></textarea></div>
        <div v-if="isFileKb" class="kbv2-notice inset">文件知识库：支持 txt / json / html / excel / pdf 自动解析为文本；缺依赖时优雅降级并在结果中标注解析方式。</div>
        <div class="kbv2-sec-h flat" style="margin-top:14px">切分参数与预览</div>
        <div class="kbv2-preview-form">
          <div class="kbv2-field"><label>分块方式</label>
            <select class="kbv2-input" v-model="previewForm.mode">
              <option value="paragraph">段落优先</option>
              <option value="sentence">按句切分</option>
              <option value="fixed">固定长度</option>
            </select>
          </div>
          <div class="kbv2-field"><label>最大长度（字）</label>
            <input class="kbv2-input" type="number" min="50" max="4000" step="50" v-model.number="previewForm.size">
          </div>
          <div class="kbv2-field"><label>重叠（字）</label>
            <input class="kbv2-input" type="number" min="0" max="2000" step="10" v-model.number="previewForm.overlap">
          </div>
          <button class="kbv2-btn" :disabled="previewBusy" @click="runPreview">{{ previewBusy ? '解析中…' : '预览切分' }}</button>
        </div>
        <div v-if="previewResult" class="kbv2-notice inset preview">
          <div class="kbv2-preview-sum">
            <b>{{ previewResult.chunk_count }}</b> 个分段 · 平均 {{ previewResult.avg_chars }} 字/段 · 解析方式 {{ previewResult.parse_type }}
            <span v-if="previewResult.parse_note">；{{ previewResult.parse_note }}</span>
          </div>
          <div class="kbv2-preview-list">
            <div v-for="p in previewResult.preview" :key="p.idx" class="kbv2-preview-item">
              <div class="kbv2-preview-h">#{{ p.idx + 1 }} · {{ p.chars }} 字</div>
              <div class="kbv2-preview-c">{{ p.content }}{{ p.chars > 400 ? '…' : '' }}</div>
            </div>
          </div>
          <div v-if="previewResult.truncated" class="kbv2-preview-more">仅展示前 {{ previewResult.preview.length }} 段，共 {{ previewResult.chunk_count }} 段</div>
        </div>
        <div class="kbv2-notice inset">「上传并入库」将按上方切分参数分段并向量化（仅对本文档生效，不改动知识库全局设置）；入库后可在「分块明细」中查看与编辑。</div>
      </div>
      <div class="kbv2-modal-f"><span class="kbv2-grow"></span><button class="kbv2-btn" @click="uploadModal = null">取消</button><button class="kbv2-btn primary" @click="submitUpload">上传并入库</button></div>
    </div>
  </div>

  <!-- ================= 弹窗：黄金问答管理 ================= -->
  <div v-if="answerModal" class="kbv2-mask" @click.self="closeAnswerModal">
    <div class="kbv2-modal wide" style="max-height:88vh;display:flex;flex-direction:column">
      <div class="kbv2-modal-h">
        <b>黄金问答管理 · {{ kb && kb.name }}</b><span class="kbv2-grow"></span>
        <button class="kbv2-btn sm ghost" @click="closeAnswerModal">×</button>
      </div>
      <div class="kbv2-modal-b" style="overflow:auto;flex:1">
        <div class="kbv2-sec-h flat">单条录入 <span v-if="answerForm.editingId" class="kbv2-chip pink">编辑中 #{{ answerForm.editingId }}</span></div>
        <div class="kbv2-field"><label>问题</label><input class="kbv2-input" v-model="answerForm.question" placeholder="如：睡眠不好应该如何调整？"></div>
        <div class="kbv2-field"><label>原因 / 参考文档</label><textarea class="kbv2-textarea" v-model="answerForm.reason" placeholder="选填，作为检索上下文一并入库"></textarea></div>
        <div class="kbv2-field"><label>回复（答案）</label><textarea class="kbv2-textarea" v-model="answerForm.answer" placeholder="标准回复内容"></textarea></div>
        <div class="kbv2-row">
          <button class="kbv2-btn primary" @click="saveAnswer">{{ answerForm.editingId ? '保存修改' : '＋ 单条录入' }}</button>
          <button v-if="answerForm.editingId" class="kbv2-btn" @click="resetAnswerForm">取消编辑</button>
          <span class="kbv2-grow"></span><span class="kbv2-faint tiny">每条问答独立成文档 + 分块，可直接检索</span>
        </div>

        <div class="kbv2-sec-h flat" style="margin-top:16px">Excel / CSV 批量上传</div>
        <div class="kbv2-row wrap gap4">
          <input type="file" accept=".xlsx,.xls,.csv,.txt,.json" @change="onAnswerFileChange">
          <button class="kbv2-btn" @click="downloadAnswerTemplate">下载 CSV 模板</button>
          <button class="kbv2-btn primary" :disabled="!answerFile" @click="uploadAnswerBatch">批量上传</button>
          <span class="kbv2-faint tiny">列：问题 / 原因或参考文档 / 回复</span>
        </div>
        <div v-if="answerBatchNote" class="kbv2-notice inset">{{ answerBatchNote }}</div>

        <div class="kbv2-sec-h flat" style="margin-top:16px">已录入问答（{{ answerTotal }} 条）</div>
        <div v-if="!answers.length" class="kbv2-empty small">暂无问答，先在上方录入单条或批量上传。</div>
        <table v-else class="kbv2-table">
          <thead><tr><th style="width:40px">#</th><th>问题</th><th>原因 / 参考文档</th><th>回复（答案）</th><th style="width:118px">创建时间</th><th style="width:92px"></th></tr></thead>
          <tbody>
            <tr v-for="(a, i) in answers" :key="a.id">
              <td class="mono">{{ (answerPage - 1) * answerSize + i + 1 }}</td>
              <td><b>{{ a.question }}</b></td>
              <td class="faint">{{ clip(a.reason, 56) || '—' }}</td>
              <td>{{ clip(a.answer, 72) }}</td>
              <td class="faint">{{ fmt(a.createdAt) }}</td>
              <td><button class="kbv2-btn sm ghost" @click="editAnswer(a)">编辑</button><button class="kbv2-btn sm ghost" @click="removeAnswer(a)">删除</button></td>
            </tr>
          </tbody>
        </table>
        <div class="kbv2-pager">
          <button class="kbv2-btn sm" :disabled="answerPage <= 1" @click="answerPage--; loadAnswers()">上一页</button>
          <span class="kbv2-faint">{{ answerPage }} / {{ answerPageCount }}</span>
          <button class="kbv2-btn sm" :disabled="answerPage >= answerPageCount" @click="answerPage++; loadAnswers()">下一页</button>
          <span class="kbv2-grow"></span><span class="kbv2-faint">每页 {{ answerSize }} 条</span>
        </div>
      </div>
      <div class="kbv2-modal-f"><span class="kbv2-grow"></span><button class="kbv2-btn" @click="closeAnswerModal">关闭</button></div>
    </div>
  </div>

  <!-- ================= 弹窗：元数据编辑 ================= -->
  <div v-if="metaEditModal" class="kbv2-mask" @click.self="metaEditModal = null">
    <div class="kbv2-modal">
      <div class="kbv2-modal-h"><b>编辑文档元数据 · {{ metaEditModal.doc.name }}</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="metaEditModal = null">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-field"><label>密级</label><select class="kbv2-select" v-model="metaEditModal.form.sens"><option>公开</option><option>内部</option><option>受限</option></select></div>
        <div class="kbv2-field"><label>负责人</label><input class="kbv2-input" v-model="metaEditModal.form.owner"></div>
        <div class="kbv2-field"><label>目录分类</label><input class="kbv2-input" v-model="metaEditModal.form.folder"></div>
        <div class="kbv2-field"><label>版本</label><input class="kbv2-input" v-model="metaEditModal.form.version"></div>
        <div class="kbv2-field"><label>生效日期</label><input class="kbv2-input" v-model="metaEditModal.form.effective_date" placeholder="2026-12-01"></div>
        <div class="kbv2-field"><label>标签（逗号分隔）</label><input class="kbv2-input" v-model="metaEditModal.form.tagsText"></div>
      </div>
      <div class="kbv2-modal-f"><span class="kbv2-grow"></span><button class="kbv2-btn" @click="metaEditModal = null">取消</button><button class="kbv2-btn primary" @click="saveMeta">保存元数据</button></div>
    </div>
  </div>

  <!-- ================= 弹窗：新建版本 ================= -->
  <div v-if="versionModal" class="kbv2-mask" @click.self="versionModal = null">
    <div class="kbv2-modal">
      <div class="kbv2-modal-h"><b>新建版本快照</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="versionModal = null">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-field"><label>版本号</label><input class="kbv2-input" v-model="versionForm.version" placeholder="如 v4（留空自动生成）"></div>
        <div class="kbv2-field"><label>变更说明</label><textarea class="kbv2-textarea" v-model="versionForm.remark" placeholder="本次变更了什么"></textarea></div>
        <div class="kbv2-notice inset">快照会记录当前文档数与分块数，便于后续回滚定位。</div>
      </div>
      <div class="kbv2-modal-f"><span class="kbv2-grow"></span><button class="kbv2-btn" @click="versionModal = null">取消</button><button class="kbv2-btn primary" @click="submitVersion">创建版本</button></div>
    </div>
  </div>

  <!-- ================= 弹窗：文档操作 ================= -->
  <div v-if="docMenu" class="kbv2-mask" @click.self="docMenu = null">
    <div class="kbv2-modal">
      <div class="kbv2-modal-h"><b>文档操作 · {{ docMenu.name }}</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="docMenu = null">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-notice inset">当前状态：{{ statusText(docMenu.status) }}。停用仅退出召回，不删除文件与分段。</div>
        <div class="kbv2-row wrap" style="margin-top:10px">
          <button class="kbv2-btn" @click="docAction('reparse')">按当前规则重新切分</button>
          <button class="kbv2-btn" @click="docAction('error')">标记为异常</button>
          <button class="kbv2-btn" @click="docAction('off')">停用</button>
          <button class="kbv2-btn" @click="docAction('ready')">启用 / 就绪</button>
          <button class="kbv2-btn" @click="docAction('meta')">编辑元数据</button>
          <button class="kbv2-btn danger" @click="docAction('delete')">移出知识库</button>
        </div>
      </div>
      <div class="kbv2-modal-f"><span class="kbv2-grow"></span><button class="kbv2-btn" @click="docMenu = null">关闭</button></div>
    </div>
  </div>

  <!-- ================= 弹窗：金融法律法规入库 ================= -->
  <div v-if="legalModal" class="kbv2-mask" @click.self="closeLegalModal">
    <div class="kbv2-modal wide">
      <div class="kbv2-modal-h"><b>金融法律法规 · 官方正文抓取入库</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="closeLegalModal">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-notice inset">
          正文均从官方网站实时抓取（人大网 / 政府网 / 各地金融监管局），按
          <b>地域 → 法律 → 章节 → 条款 → 正文</b> 分层切块，写入「金融法律法规」空间，
          知识库命名规则为 <b>地域_法律名</b>。重复执行会覆盖同名旧分块。
        </div>

        <div class="kbv2-field" style="margin-top:11px">
          <label>抓取范围</label>
          <div class="kbv2-row wrap">
            <label class="kbv2-check"><input type="radio" value="cn" v-model="legalScope" :disabled="legalBusy"><span>中国大陆（11 部）</span></label>
            <label class="kbv2-check"><input type="radio" value="tw" v-model="legalScope" :disabled="legalBusy"><span>台湾（6 部）</span></label>
            <label class="kbv2-check"><input type="radio" value="hk" v-model="legalScope" :disabled="legalBusy"><span>香港（6 部）</span></label>
            <label class="kbv2-check"><input type="radio" value="sg" v-model="legalScope" :disabled="legalBusy"><span>新加坡（6 部）</span></label>
            <label class="kbv2-check"><input type="radio" value="mo" v-model="legalScope" :disabled="legalBusy"><span>澳门</span></label>
            <label class="kbv2-check"><input type="radio" value="all" v-model="legalScope" :disabled="legalBusy"><span>全部法域</span></label>
          </div>
        </div>

        <div class="kbv2-field">
          <label>索引存储</label>
          <select class="kbv2-select" v-model="legalDbType" :disabled="legalBusy">
            <option value="pg">PostgreSQL（向量 + 全文）</option>
            <option value="es">Elasticsearch</option>
          </select>
        </div>

        <div class="kbv2-field">
          <label>来源清单</label>
          <div v-if="legalLoading" class="kbv2-loading">加载来源清单…</div>
          <div v-else-if="!legalGroups.length" class="kbv2-empty small">暂无来源清单</div>
          <table v-else class="kbv2-table">
            <thead><tr><th>法域</th><th>法律名称</th><th>条文数</th><th>官方来源</th></tr></thead>
            <tbody>
              <tr v-for="(g, gi) in legalGroups" :key="gi">
                <td><b>{{ g.jurisdiction }}</b></td>
                <td>{{ g.law }}</td>
                <td class="mono">{{ g.count }}</td>
                <td><a :href="g.sourceUrl" target="_blank" rel="noopener" class="kbv2-link">{{ g.sourceUrl }}</a></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="legalResult" class="kbv2-field">
          <label>入库结果</label>
          <div class="kbv2-notice">
            新建知识库 <b>{{ legalResult.kbCount }}</b> 个 · 写入分块 <b>{{ legalResult.totalChunks }}</b> 条
            <span v-if="legalResult.failed && legalResult.failed.length"> · 失败 <b>{{ legalResult.failed.length }}</b> 项</span>
          </div>
          <table v-if="legalResult.results && legalResult.results.length" class="kbv2-table" style="margin-top:7px">
            <thead><tr><th>知识库</th><th>分块数</th><th>存储</th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in legalResult.results" :key="i">
                <td>{{ r.kbName }}</td><td class="mono">{{ r.chunks }}</td><td>{{ r.backend }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="legalResult.failed && legalResult.failed.length" class="kbv2-notice inset" style="border-left-color:#c2620b">
            <b>失败项</b>
            <div v-for="(f, i) in legalResult.failed" :key="i" class="mono" style="font-size:10.5px">{{ Array.isArray(f) ? f.join(' / ') : f }}</div>
          </div>
        </div>
      </div>
      <div class="kbv2-modal-f">
        <span class="kbv2-grow"><span v-if="legalBusy" class="kbv2-loading">{{ legalProgressText }}</span></span>
        <button class="kbv2-btn" @click="closeLegalModal" :disabled="legalBusy">关闭</button>
        <button class="kbv2-btn primary" @click="runLegalIngest" :disabled="legalBusy || legalLoading">{{ legalBusy ? '入库中…' : '开始抓取入库' }}</button>
      </div>
    </div>
  </div>

  <!-- ================= 弹窗：婚姻法大全入库 ================= -->
  <div v-if="marriageModal" class="kbv2-mask" @click.self="closeMarriageModal">
    <div class="kbv2-modal wide">
      <div class="kbv2-modal-h"><b>婚姻法大全 · 官方正文抓取入库</b><span class="kbv2-grow"></span><button class="kbv2-btn sm ghost" @click="closeMarriageModal">×</button></div>
      <div class="kbv2-modal-b">
        <div class="kbv2-notice inset">
          收录 <b>中国 / 澳门 / 香港 / 台湾 / 法国 / 美国 / 德国 / 新加坡</b> 的婚姻家庭法律正文，
          全部从官方网站实时抓取（人大网 / 最高人民检察院 / 香港电子版香港法例 / 澳门印务局 /
          台湾全国法规资料库 / Legifrance 开放数据 / gesetze-im-internet.de / OLRC 美国法典 /
          Singapore Statutes Online），按 <b>地域 → 法律 → 章节 → 条款 → 正文</b> 分层切块，
          写入独立的「<b>婚姻法大全</b>」空间，命名规则为 <b>地域_法律名</b>。
          正文保留官方原文语言（未翻译），并为每个分块生成问题 / 原因 / 回复三个 1024 维向量。
        </div>

        <div class="kbv2-field" style="margin-top:11px">
          <label>索引存储</label>
          <select class="kbv2-select" v-model="marriageDbType" :disabled="marriageBusy">
            <option value="pg">PostgreSQL（向量 + 全文）</option>
            <option value="es">Elasticsearch</option>
          </select>
        </div>

        <div class="kbv2-field">
          <label>来源清单</label>
          <div v-if="marriageLoading" class="kbv2-loading">加载来源清单…</div>
          <div v-else-if="!marriageGroups.length" class="kbv2-empty small">暂无来源清单</div>
          <table v-else class="kbv2-table">
            <thead><tr><th>法域</th><th>法律名称</th><th>条文数</th><th>官方来源</th></tr></thead>
            <tbody>
              <tr v-for="(g, gi) in marriageGroups" :key="gi">
                <td><b>{{ g.jurisdiction }}</b></td>
                <td>{{ g.law }}</td>
                <td class="mono">{{ g.count }}</td>
                <td><a :href="g.sourceUrl" target="_blank" rel="noopener" class="kbv2-link">{{ g.sourceUrl }}</a></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="marriageResult" class="kbv2-field">
          <label>入库结果</label>
          <div class="kbv2-notice">
            新建知识库 <b>{{ marriageResult.kbCount }}</b> 个 · 写入分块 <b>{{ marriageResult.totalChunks }}</b> 条
            <span v-if="marriageResult.vectorCount"> · 写入向量 <b>{{ marriageResult.vectorCount }}</b> 条</span>
            <span v-if="marriageResult.failed && marriageResult.failed.length"> · 失败 <b>{{ marriageResult.failed.length }}</b> 项</span>
          </div>
          <table v-if="marriageResult.results && marriageResult.results.length" class="kbv2-table" style="margin-top:7px">
            <thead><tr><th>知识库</th><th>分块数</th><th>向量</th><th>存储</th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in marriageResult.results" :key="i">
                <td>{{ r.kbName }}</td><td class="mono">{{ r.chunks }}</td>
                <td class="mono">{{ r.vectors }}</td><td>{{ r.backend }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="marriageResult.failed && marriageResult.failed.length" class="kbv2-notice inset" style="border-left-color:#c2620b">
            <b>失败项</b>
            <div v-for="(f, i) in marriageResult.failed" :key="i" class="mono" style="font-size:10.5px">{{ Array.isArray(f) ? f.join(' / ') : f }}</div>
          </div>
        </div>
      </div>
      <div class="kbv2-modal-f">
        <span class="kbv2-grow"><span v-if="marriageBusy" class="kbv2-loading">{{ marriageProgressText }}</span></span>
        <button class="kbv2-btn" @click="closeMarriageModal" :disabled="marriageBusy">关闭</button>
        <button class="kbv2-btn primary" @click="runMarriageIngest" :disabled="marriageBusy || marriageLoading">{{ marriageBusy ? '入库中…' : '开始抓取入库' }}</button>
      </div>
    </div>
  </div>

  <!-- ================= 通用确认弹窗 ================= -->
  <div v-if="confirmState" class="kbv2-mask" @click.self="resolveConfirm(false)">
    <div class="kbv2-modal" style="max-width:420px">
      <div class="kbv2-modal-h">请确认
        <span class="kbv2-grow"></span>
        <button class="kbv2-btn sm ghost" @click="resolveConfirm(false)">×</button>
      </div>
      <div class="kbv2-modal-b">{{ confirmState.text }}</div>
      <div class="kbv2-modal-f">
        <span class="kbv2-grow"></span>
        <button class="kbv2-btn" @click="resolveConfirm(false)">取消</button>
        <button class="kbv2-btn" :class="confirmState.danger ? 'danger' : 'primary'" @click="resolveConfirm(true)">{{ confirmState.okText }}</button>
      </div>
    </div>
  </div>

  <!-- ================= Toast ================= -->
  <div class="kbv2-toasts">
    <div v-for="t in toasts" :key="t.id" class="kbv2-toast" :class="t.type">{{ t.msg }}</div>
  </div>
</div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import * as api from '../api'
import AiContextBar from '../components/AiContextBar.vue'
import { ctxState, setLlm } from '../utils/aiContext'

/* ---------------- 基础状态 ---------------- */
const tabs = [['docs', '文档管理'], ['chunks', '分块明细'], ['search', 'AI 语义检索'], ['meta', '元数据与标签'], ['version', '版本与权限'], ['hits', '命中分析']]
const docFilters = [['all', '全部'], ['ready', '已索引'], ['parsing', '解析中'], ['error', '异常'], ['off', '已停用']]
const chunkFilters = [['all', '全部'], ['qa', '问答块'], ['text', '文本/表格'], ['indexed', '已索引'], ['hit', '有命中']]
const pipeSteps = [['接收文件', '上传 / 增量同步'], ['解析与清洗', 'OCR / 版面 / 去重'], ['分段与向量化', 'chunk + embedding'], ['写入索引', '向量库 + 倒排']]
const metaFields = [
  ['doc_name', 'string', '否', '文档标题'], ['source', 'string', '是', '本地文件 / 语雀 / 飞书'],
  ['folder', 'string', '是', '目录分类'], ['sens', 'enum', '是', '公开 / 内部 / 受限'],
  ['owner', 'string', '是', '负责人'], ['effective_date', 'date', '是', '生效日期'], ['version', 'string', '是', 'v1…v9']
]
const roleMatrix = [['管理员', 1, 1, 1, 1], ['编辑者', 1, 1, 0, 1], ['只读成员', 1, 0, 0, 0], ['访客（公开链接）', 1, 0, 0, 0]]
const spaceColors = ['#db2777', '#2563eb', '#0d9488', '#ea580c', '#7c3aed', '#4338ca']
const CHUNK_TYPES = {
  qa: ['问答对', '#e8f0ff', '#2563eb'], general: ['文本块', '#f1f4f9', '#6b7a91'],
  table: ['表格块', '#fff2e6', '#c2620b'], parent: ['父块', '#f3e8ff', '#7c3aed'], child: ['子块', '#e2f6f2', '#0d9488']
}

const spaces = ref([])
const kbs = ref([])
const spaceId = ref(0)
const kbId = ref(0)
const kb = ref(null)
const options = ref({})
const kbsLoading = ref(false)
const globalError = ref('')
const tab = ref('docs')
/* 左右栏折叠（记忆用户偏好，看宽表格时一键收起） */
const leftCollapsed = ref(localStorage.getItem('kbv2_left_collapsed') === '1')
const rightCollapsed = ref(localStorage.getItem('kbv2_right_collapsed') === '1')
function togglePanel(side) {
  if (side === 'left') {
    leftCollapsed.value = !leftCollapsed.value
    localStorage.setItem('kbv2_left_collapsed', leftCollapsed.value ? '1' : '0')
  } else {
    rightCollapsed.value = !rightCollapsed.value
    localStorage.setItem('kbv2_right_collapsed', rightCollapsed.value ? '1' : '0')
  }
}

const allDocs = ref([])
const contentLoading = ref(false)
const docQ = ref('')
const docFilter = ref('all')
const docFolder = ref('all')
/* 文档下拉过滤：状态 / 来源 / 目录 / 密级 / 标签 */
const docStatusFilter = ref('')
const docSourceFilter = ref('')
const docFolderFilter = ref('')
const docSensFilter = ref('')
const docTagFilter = ref('')
const docPage = ref(1)
const docSize = ref(8)
const docTotal = ref(0)
const DOC_FETCH_LIMIT = 1000   // 单库一次拉取上限，超出提示改用服务端筛选
const vectorStats = ref(null), vectorBusy = ref(false)
const connBusy = ref(false)
let docFilterTimer = null
const checked = ref([])
const selectedDocId = ref(0)

const chunks = ref([])
const chunkQ = ref('')
const chunkFilter = ref('all')
const chunkTypeFilter = ref('')
const chunkStatusFilter = ref('')
const chunkTagFilter = ref('')
const chunkLoading = ref(false)
const loadedChunkDocId = ref(0)
const expanded = ref([])
const chunkModal = ref(null)
const hitData = ref({ ranking: [], trend: [], zero: [], total: 0, docCount: 0 })
const versions = ref([])
const toasts = ref([])

const settings = ref({ chunkMode: 'paragraph', chunkSize: 512, overlap: 50, emb: 'bge-m3', indexMethod: 'high', metaFilter: true })
const spaceModal = ref(null)
const spaceForm = ref({ name: '', description: '', color: '#db2777' })
const kbModal = ref(null)
const kbForm = ref({ name: '', description: '', db_type: 'pg', db_config: '{"host":"localhost","port":5432,"user":"postgres","password":"","dbname":"postgres"}', kb_type: 'doc' })
const uploadModal = ref(false)
const uploadForm = ref({ name: '', text: '', file: null })
const previewForm = ref({ mode: 'paragraph', size: 500, overlap: 0 })
const previewResult = ref(null)
const previewBusy = ref(false)
const metaEditModal = ref(null)
const versionModal = ref(false)
const versionForm = ref({ version: '', remark: '' })
const docMenu = ref(null)
const metaKey = ref('sens')
const metaVal = ref('内部')

/* AI 语义检索（RAG） */
const searchQ = ref('')
const searchMode = ref('rag')
const searchTopK = ref(10)
const searchHits = ref([])
const searchBackend = ref('')
const searchBusy = ref(false)
/* AI 回答（检索 + 大模型生成） */
const searchAnswer = ref('')
const searchAnswerModel = ref('')
const answerBusy = ref(false)

/* 黄金答案库 */
const answerModal = ref(false)
const answers = ref([])
const answerTotal = ref(0)
const answerPage = ref(1)
const answerSize = ref(10)
const answerForm = ref({ question: '', reason: '', answer: '', editingId: 0 })
const answerFile = ref(null)
const answerBatchNote = ref('')

/* ---------------- 工具 ---------------- */
const confirmState = ref(null)
function askConfirm(text, opts = {}) {
  return new Promise(resolve => {
    confirmState.value = { text, okText: opts.okText || '确认', danger: !!opts.danger, resolve }
  })
}
function resolveConfirm(ok) {
  const s = confirmState.value
  confirmState.value = null
  if (s) s.resolve(ok)
}
function toast(msg, type = 'info') {
  const id = Date.now() + Math.random()
  toasts.value.push({ id, msg, type })
  setTimeout(() => { toasts.value = toasts.value.filter(t => t.id !== id) }, 2600)
}
async function safe(fn, label) {
  try { return await fn() } catch (e) {
    const msg = (e && e.message) || label || '请求失败'
    globalError.value = msg
    toast(msg, 'error')
    return null
  }
}
function fmt(v) {
  if (!v) return '—'
  const s = String(v)
  return s.length > 16 ? s.slice(5, 16) : s
}
function fmtSize(n) {
  if (!n && n !== 0) return '—'
  if (n < 1024) return n + ' B'
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB'
  return (n / 1024 / 1024).toFixed(1) + ' MB'
}
function ext(name) {
  const m = /\.([^.]+)$/.exec(String(name || ''))
  return (m ? m[1] : 'TXT').toUpperCase().slice(0, 3)
}
function extClass(name) {
  const e = ext(name)
  if (e === 'MD' || e === 'TXT') return 'green'
  if (e === 'XLS' || e === 'CSV') return 'orange'
  if (e === 'HTM' || e === 'JSO') return 'gray'
  return 'pink'
}
function meta(d) {
  if (!d) return {}
  const m = d.metadata
  if (!m) return {}
  if (typeof m === 'object') return m
  try { return JSON.parse(m) || {} } catch { return {} }
}
function clip(s, n) { const t = String(s || ''); return t.length > n ? t.slice(0, n) + '…' : t }
function copyText(s) {
  if (navigator.clipboard) navigator.clipboard.writeText(s).then(() => toast('已复制索引名')).catch(() => toast(s))
  else toast(s)
}
function statusText(s) { return { ready: '已索引', parsing: '解析中', error: '解析失败', off: '已停用' }[s] || s || '待解析' }
function statusClass(s) { return { ready: 'green', parsing: 'orange', error: 'red', off: 'gray' }[s] || 'gray' }
function chunkStatusText(s) { return { indexed: '已索引', pending: '待向量化', error: '索引异常', off: '已停用' }[s] || s || '已停用' }
function chunkStatusClass(s) { return { indexed: 'green', pending: 'orange', error: 'red', off: 'gray' }[s] || 'gray' }
function typeText(t) { return (CHUNK_TYPES[t] || CHUNK_TYPES.general)[0] }
function typeStyle(t) { const v = CHUNK_TYPES[t] || CHUNK_TYPES.general; return { background: v[1], color: v[2] } }
function sensClass(s) { return s === '受限' ? 'red' : s === '内部' ? 'orange' : 'green' }
function barWidth(v, max) { return Math.min(100, Math.round((v || 0) / Math.max(1, max || 1) * 100)) + '%' }

/* ---------------- 文档下拉过滤：字段取值与选项 ---------------- */
const SOURCE_LABEL = { upload: '上传文档', answer: '黄金问答', sync: '数据源同步', file: '本地文件', api: 'API 推送' }
const PARSE_LABEL = { md: 'Markdown', txt: '纯文本', json: 'JSON', html: 'HTML', pdf: 'PDF', docx: 'Word', xlsx: 'Excel', csv: 'CSV' }
function docSource(d) {
  const m = meta(d)
  const src = m.source || d.source || 'upload'
  return SOURCE_LABEL[src] || src
}
function docDir(d) {
  const m = meta(d)
  return m.folder || '未分类'
}
function docSens(d) {
  const m = meta(d)
  return m.sens || '公开'
}
function docTags(d) {
  const m = meta(d)
  const t = m.tags
  if (Array.isArray(t)) return t
  if (typeof t === 'string') return t.split(/[,，;；\s]+/).filter(Boolean)
  return []
}
function docParseType(d) {
  const m = meta(d)
  const p = m.parse_type || (m.source === 'answer' ? 'answer' : '')
  return p ? (PARSE_LABEL[p] || p) : ''
}
const docSourceOptions = computed(() => [...new Set(allDocs.value.map(docSource))].filter(Boolean))
const docFolderOptions = computed(() => [...new Set(allDocs.value.map(docDir))].filter(Boolean))
const docSensOptions = computed(() => [...new Set(allDocs.value.map(docSens))].filter(Boolean))
const docTagOptions = computed(() => [...new Set(allDocs.value.flatMap(docTags))].filter(Boolean))
function statusCount(s) { return allDocs.value.filter(d => d.status === s).length }
function docCountBy(fn) { return allDocs.value.filter(fn).length }
function resetDocFilters() {
  docStatusFilter.value = ''; docSourceFilter.value = ''; docFolderFilter.value = ''
  docSensFilter.value = ''; docTagFilter.value = ''
  docQ.value = ''; docFolder.value = 'all'; docFilter.value = 'all'
  checked.value = []
}

/* ---------------- 分块下拉过滤：类型 / 状态 / 标签 ---------------- */
function chunkTypeName(c) { return typeText(c.type) }
const chunkTypeOptions = computed(() => [...new Set(chunks.value.map(chunkTypeName))].filter(Boolean))
const chunkStatusOptions = computed(() => [...new Set(chunks.value.map(c => c.status).filter(Boolean))])
const chunkTagOptions = computed(() => [...new Set(chunks.value.flatMap(c => c.tags || []))].filter(Boolean))
function chunkCountBy(fn) { return chunks.value.filter(fn).length }
function resetChunkFilters() {
  chunkTypeFilter.value = ''; chunkStatusFilter.value = ''; chunkTagFilter.value = ''
  chunkQ.value = ''; chunkFilter.value = 'all'
}

/* ---------------- 计算属性 ---------------- */
const currentSpace = computed(() => spaces.value.find(s => s.id === spaceId.value) || null)
const currentSpaceColor = computed(() => {
  const idx = spaces.value.findIndex(s => s.id === spaceId.value)
  return spaceColors[(idx < 0 ? 0 : idx) % spaceColors.length]
})
const inspectorDoc = computed(() => allDocs.value.find(d => d.id === selectedDocId.value) || allDocs.value[0] || null)
const folders = computed(() => {
  const set = new Set()
  allDocs.value.forEach(d => { const f = meta(d).folder; if (f) set.add(f) })
  return [...set]
})
function folderCount(f) { return allDocs.value.filter(d => meta(d).folder === f).length }
const filteredDocs = computed(() => {
  let list = allDocs.value
  if (docFolder.value !== 'all') list = list.filter(d => (meta(d).folder || '未分类') === docFolder.value)
  if (docStatusFilter.value) list = list.filter(d => d.status === docStatusFilter.value)
  if (docSourceFilter.value) list = list.filter(d => docSource(d) === docSourceFilter.value)
  if (docFolderFilter.value) list = list.filter(d => docDir(d) === docFolderFilter.value)
  if (docSensFilter.value) list = list.filter(d => docSens(d) === docSensFilter.value)
  if (docTagFilter.value) list = list.filter(d => docTags(d).includes(docTagFilter.value))
  const q = docQ.value.trim().toLowerCase()
  if (q) list = list.filter(d => (d.name + ' ' + JSON.stringify(meta(d))).toLowerCase().includes(q))
  const f = docFilter.value
  if (f !== 'all') list = list.filter(d => d.status === f)
  return list
})
const pageCount = computed(() => Math.max(1, Math.ceil(filteredDocs.value.length / docSize.value)))
const pagedDocs = computed(() => {
  const start = (Math.min(docPage.value, pageCount.value) - 1) * docSize.value
  return filteredDocs.value.slice(start, start + docSize.value)
})
const allChecked = computed(() => filteredDocs.value.length > 0 && filteredDocs.value.every(d => checked.value.includes(d.id)))
const statusStats = computed(() => {
  const s = { ready: 0, parsing: 0, error: 0, off: 0 }
  allDocs.value.forEach(d => { if (s[d.status] !== undefined) s[d.status]++ })
  return s
})
const totalChunks = computed(() => allDocs.value.reduce((a, d) => a + (d.chunks || 0), 0))
const hitMap = computed(() => {
  const m = {}
  ;(hitData.value.ranking || []).forEach(r => { m[r.docId] = r.hits })
  return m
})
const filteredChunks = computed(() => {
  let list = chunks.value
  const f = chunkFilter.value
  if (f === 'qa') list = list.filter(c => ['qa', 'parent', 'child'].includes(c.type))
  else if (f === 'text') list = list.filter(c => ['general', 'table'].includes(c.type))
  else if (f === 'indexed') list = list.filter(c => c.status === 'indexed')
  else if (f === 'hit') list = list.filter(c => c.hitCount > 0)
  if (chunkTypeFilter.value) list = list.filter(c => chunkTypeName(c) === chunkTypeFilter.value)
  if (chunkStatusFilter.value) list = list.filter(c => c.status === chunkStatusFilter.value)
  if (chunkTagFilter.value) list = list.filter(c => (c.tags || []).includes(chunkTagFilter.value))
  const q = chunkQ.value.trim().toLowerCase()
  if (q) list = list.filter(c => (c.key + c.name + (c.qa.q || '') + (c.qa.a || '') + (c.tags || []).join(' ') + (c.content || '')).toLowerCase().includes(q))
  return list
})
const indexedChunks = computed(() => chunks.value.filter(c => c.status === 'indexed').length)
const sumUse = computed(() => chunks.value.reduce((a, c) => a + (c.useCount || 0), 0))
const sumHit = computed(() => chunks.value.reduce((a, c) => a + (c.hitCount || 0), 0))
const metaMatched = computed(() => {
  const k = metaKey.value
  const v = metaVal.value.trim().toLowerCase()
  if (!v) return allDocs.value.length
  return allDocs.value.filter(d => String(meta(d)[k] || '').toLowerCase().includes(v)).length
})
const pipeStage = computed(() => {
  if (!kb.value) return 0
  if (statusStats.value.parsing || statusStats.value.error) return 2
  if (kb.value.docCount > 0 && kb.value.chunkCount > 0) return 4
  return kb.value.docCount > 0 ? 3 : 0
})
const trendMax = computed(() => Math.max(1, ...(hitData.value.trend || [1])))
const trendPoints = computed(() => {
  const v = hitData.value.trend || []
  if (!v.length) return ''
  const n = Math.max(1, v.length - 1)
  return v.map((x, i) => `${18 + i * (340 / n)},${80 - x / trendMax.value * 62}`).join(' ')
})

const isGoldenKb = computed(() => !!kb.value && kb.value.kb_type === 'golden_answer')
const isFileKb = computed(() => !!kb.value && kb.value.kb_type === 'file')
const answerPageCount = computed(() => Math.max(1, Math.ceil(answerTotal.value / answerSize.value)))
const searchMaxScore = computed(() => Math.max(1, ...searchHits.value.map(h => Number(h.score) || 0)))

/* ---------------- 金融法律法规入库 ---------------- */
const legalModal = ref(false)
const legalLoading = ref(false)
const legalBusy = ref(false)
const legalScope = ref('cn')
const legalDbType = ref('pg')
const legalSources = ref(null)
const legalResult = ref(null)
const legalProgress = ref(null)
let stopLegalPoll = null

/* 法规抓取进度文案（异步任务） */
const legalProgressText = computed(() => {
  const t = legalProgress.value
  return t ? fmtTaskProgress(t) : '任务已提交，正在抓取…'
})

/* 后端返回 { cn: [...], tw: [...], mo/hk_sg_mo: [...] }，各法域分组展示 */
const legalGroups = computed(() => {
  const src = legalSources.value
  if (!src) return []
  const out = []
  const push = (items, fallbackRegion) => {
    if (!Array.isArray(items)) return
    items.forEach(it => {
      out.push({
        jurisdiction: it.jurisdiction || fallbackRegion,
        law: it.law,
        count: it.expectArticles != null ? it.expectArticles : (it.articleCount != null ? it.articleCount : '—'),
        sourceUrl: it.sourceUrl || ''
      })
    })
  }
  push(src.cn, '中国')
  push(src.tw, '台湾')
  push(src.hk, '香港')
  push(src.sg, '新加坡')
  push(src.mo, '澳门')
  push(src.hk_sg_mo, '港澳新')
  return out
})

/* 异步任务轮询：1.5s 一次，status=done/failed 时停止；连续查询失败 5 次判定任务失联。
   返回 stop() 以便关窗/卸载时中止 */
function pollKbTask(tid, { onUpdate, onError, interval = 1500, maxErrors = 5 } = {}) {
  let stopped = false
  let errors = 0
  const tick = async () => {
    if (stopped) return
    let t = null
    try {
      t = await api.kbLegalTask(tid)
      errors = 0
    } catch (e) {
      errors += 1
      if (errors >= maxErrors) {
        stopped = true
        if (typeof onError === 'function') onError(e)
        return
      }
      setTimeout(tick, interval)
      return
    }
    if (stopped) return
    if (t && typeof onUpdate === 'function') onUpdate(t)
    if (t && (t.status === 'done' || t.status === 'failed')) return
    setTimeout(tick, interval)
  }
  setTimeout(tick, interval)
  return () => { stopped = true }
}
function fmtTaskProgress(t) {
  if (!t) return ''
  const total = Number(t.total) || 0
  const done = Number(t.done) || 0
  const parts = []
  if (t.stage) parts.push(t.stage)
  if (total) parts.push(`${done}/${total}（${Math.min(100, Math.round(done / total * 100))}%）`)
  else if (done) parts.push(`已处理 ${done}`)
  if (t.label) parts.push(t.label)
  if (t.elapsed != null) parts.push(`${t.elapsed}s`)
  return parts.join(' · ')
}

async function openLegalModal() {
  legalModal.value = true
  legalResult.value = null
  legalLoading.value = true
  const r = await safe(() => api.kbLegalSources(), '加载法规来源失败')
  legalLoading.value = false
  if (r) legalSources.value = r
}
function closeLegalModal() {
  if (legalBusy.value) return
  legalModal.value = false
}
async function runLegalIngest() {
  if (legalBusy.value) return
  legalBusy.value = true
  legalResult.value = null
  legalProgress.value = null
  try {
    const task = await api.kbLegalIngestAsync(legalScope.value, legalDbType.value)
    const tid = task && task.taskId
    if (!tid) throw new Error('任务创建失败，请稍后重试')
    // 后台线程执行抓取入库，这里轮询进度直到完成
    const r = await new Promise((resolve, reject) => {
      if (stopLegalPoll) stopLegalPoll()
      stopLegalPoll = pollKbTask(tid, {
        onUpdate: t => {
          legalProgress.value = t
          if (t.status === 'done') resolve(t.result || {})
          else if (t.status === 'failed') reject(new Error(t.error || '法规入库失败'))
        },
        onError: e => reject(new Error((e && e.message) || '无法获取任务进度，请稍后重试'))
      })
    })
    legalResult.value = r
    const failed = (r && r.failed && r.failed.length) || 0
    toast(failed ? `入库完成，但有 ${failed} 项失败` : `入库完成：${r.kbCount} 个知识库 / ${r.totalChunks} 条分块`,
      failed ? 'error' : 'info')
    // 刷新空间与知识库列表，便于直接查看新建的法规知识库
    await loadSpaces()
    const legalSpace = spaces.value.find(s => s.name === '金融法律法规')
    if (legalSpace) {
      spaceId.value = legalSpace.id
      await loadKbs()
    }
  } catch (e) {
    const msg = (e && e.message) || '法规入库失败'
    globalError.value = msg
    toast(msg, 'error')
  } finally {
    legalBusy.value = false
    legalProgress.value = null
    stopLegalPoll = null
  }
}

/* ---------------- 婚姻法大全入库（独立空间）---------------- */
const marriageModal = ref(false)
const marriageLoading = ref(false)
const marriageBusy = ref(false)
const marriageDbType = ref('pg')
const marriageSources = ref(null)
const marriageResult = ref(null)
const marriageProgress = ref(null)
let stopMarriagePoll = null

const marriageProgressText = computed(() => {
  const t = marriageProgress.value
  return t ? fmtTaskProgress(t) : '任务已提交，正在抓取…'
})

/* 后端返回 { spaceName, lawCount, articleCount, jurisdictions: {法域: [{law, articleCount, sourceUrl}]} } */
const marriageGroups = computed(() => {
  const src = marriageSources.value
  if (!src || !src.jurisdictions) return []
  const out = []
  Object.keys(src.jurisdictions).forEach(j => {
    ;(src.jurisdictions[j] || []).forEach(it => {
      out.push({
        jurisdiction: j,
        law: it.law,
        count: it.articleCount != null ? it.articleCount : '—',
        sourceUrl: it.sourceUrl || ''
      })
    })
  })
  return out
})

async function openMarriageModal() {
  marriageModal.value = true
  marriageResult.value = null
  marriageLoading.value = true
  const r = await safe(() => api.kbMarriageSources(), '加载婚姻法来源失败')
  marriageLoading.value = false
  if (r) marriageSources.value = r
}
function closeMarriageModal() {
  if (marriageBusy.value) return
  marriageModal.value = false
}
async function runMarriageIngest() {
  if (marriageBusy.value) return
  marriageBusy.value = true
  marriageResult.value = null
  marriageProgress.value = null
  try {
    const task = await api.kbMarriageIngestAsync(marriageDbType.value)
    const tid = task && task.taskId
    if (!tid) throw new Error('任务创建失败，请稍后重试')
    const r = await new Promise((resolve, reject) => {
      if (stopMarriagePoll) stopMarriagePoll()
      stopMarriagePoll = pollKbTask(tid, {
        onUpdate: t => {
          marriageProgress.value = t
          if (t.status === 'done') resolve(t.result || {})
          else if (t.status === 'failed') reject(new Error(t.error || '婚姻法入库失败'))
        },
        onError: e => reject(new Error((e && e.message) || '无法获取任务进度，请稍后重试'))
      })
    })
    marriageResult.value = r
    const failed = (r && r.failed && r.failed.length) || 0
    toast(failed ? `入库完成，但有 ${failed} 项失败` : `婚姻法入库完成：${r.kbCount} 个知识库 / ${r.totalChunks} 条分块`,
      failed ? 'error' : 'info')
    await loadSpaces()
    const ms = spaces.value.find(s => s.name === '婚姻法大全')
    if (ms) {
      spaceId.value = ms.id
      await loadKbs()
    }
  } catch (e) {
    const msg = (e && e.message) || '婚姻法入库失败'
    globalError.value = msg
    toast(msg, 'error')
  } finally {
    marriageBusy.value = false
    marriageProgress.value = null
    stopMarriagePoll = null
  }
}

/* ---------------- 数据加载 ---------------- */
async function loadSpaces() {
  const r = await safe(() => api.kbSpaces(), '加载空间失败')
  if (r) spaces.value = r
  return r
}
async function loadOptions() {
  const r = await safe(() => api.kbOptions(), '加载选项失败')
  if (r) options.value = r
}
async function loadKbs() {
  kbsLoading.value = true
  const r = await safe(() => api.kbList(spaceId.value), '加载知识库失败')
  kbsLoading.value = false
  if (r) kbs.value = r
  return r
}
async function loadKbDetail() {
  if (!kbId.value) { kb.value = null; return }
  const r = await safe(() => api.kbDetail(kbId.value), '加载知识库详情失败')
  if (r) {
    kb.value = r
    settings.value = {
      chunkMode: ['paragraph', 'sentence', 'fixed'].includes(r.chunk_mode) ? r.chunk_mode : 'paragraph',
      chunkSize: r.chunk_len || 512,
      overlap: r.overlap ?? 50,
      emb: r.embedding_model || 'bge-m3',
      indexMethod: r.index_method || 'high',
      metaFilter: r.meta_filter === undefined ? true : !!r.meta_filter
    }
  }
}
async function loadDocs() {
  if (!kbId.value) { allDocs.value = []; docTotal.value = 0; return }
  // 一次取全量：目录树计数、状态统计、元数据页与批量全选都需要全库视角，
  // 分页（docPage/docSize）在前端切片完成，避免"统计只算当前页"的错乱。
  const r = await safe(() => api.kbDocList(kbId.value, 1, DOC_FETCH_LIMIT, {}), '加载文档失败')
  if (r) {
    allDocs.value = r.list || []
    docTotal.value = r.total || allDocs.value.length
    if (r.total > DOC_FETCH_LIMIT) toast('该知识库文档超过 ' + DOC_FETCH_LIMIT + ' 篇，仅加载前 ' + DOC_FETCH_LIMIT + ' 篇', 'error')
    if (!allDocs.value.some(d => d.id === selectedDocId.value)) selectedDocId.value = allDocs.value[0] ? allDocs.value[0].id : 0
  }
}
async function loadVectorStats() {
  if (!kbId.value || !kb.value || kb.value.db_type !== 'pg') { vectorStats.value = null; return null }
  const r = await safe(() => api.kbVectors(kbId.value), '加载向量统计失败')
  if (r) vectorStats.value = r
  return r
}
async function runVectorize() {
  if (!kbId.value) return toast('请先选择知识库', 'error')
  vectorBusy.value = true
  try {
    const r = await safe(() => api.kbVectorize(kbId.value, 500, 0), '生成向量失败')
    if (!r) return
    const failed = Array.isArray(r.failed) ? r.failed.length : 0
    toast('向量化完成：新增 ' + (r.vectors || 0) + ' 条，跳过 ' + (r.skipped || 0) + ' 条' + (failed ? '，失败 ' + failed + ' 条' : ''))
    await Promise.all([loadVectorStats(), loadKbDetail()])
  } finally { vectorBusy.value = false }
}
async function loadHits() {
  if (!kbId.value) { hitData.value = { ranking: [], trend: [], zero: [], total: 0 }; return }
  const r = await safe(() => api.kbHits(kbId.value), '加载命中分析失败')
  if (r) hitData.value = r
}
async function loadVersions() {
  if (!kbId.value) { versions.value = []; return }
  const r = await safe(() => api.kbVersions(kbId.value), '加载版本失败')
  if (r) versions.value = r
}
async function loadChunks(force = false) {
  const d = inspectorDoc.value
  if (!d || !kbId.value) { chunks.value = []; return }
  if (!force && loadedChunkDocId.value === d.id && chunks.value.length) return
  chunkLoading.value = true
  const r = await safe(() => api.kbChunkListExt(kbId.value, d.id, '', 'all'), '加载分块失败')
  chunkLoading.value = false
  if (r) { chunks.value = r; loadedChunkDocId.value = d.id }
}
async function reloadContent() {
  if (!kbId.value) return
  contentLoading.value = true
  await Promise.all([loadKbDetail(), loadDocs(), loadHits(), loadVersions()])
  await loadVectorStats()
  chunks.value = []
  loadedChunkDocId.value = 0
  contentLoading.value = false
}

/* ---------------- 交互 ---------------- */
function switchTab(t) {
  tab.value = t
  checked.value = []
  if (t === 'chunks') loadChunks()
}
async function goDocPage(p) {
  const next = Math.max(1, Math.min(pageCount.value, p))
  if (next === docPage.value) return
  docPage.value = next
  checked.value = []
  await loadDocs()
}
/* ---------------- AI 语义检索（RAG） ---------------- */
function fmtScore(v) {
  const n = Number(v)
  if (!Number.isFinite(n)) return '—'
  return n.toFixed(3).replace(/0+$/, '').replace(/\.$/, '')
}
/* 网络层失败（服务未启动/被拒）与业务错误分开：前者可以降级到知识库内置检索 */
const NET_ERR_RE = /failed to fetch|network ?error|load failed|fetch failed/i
function isNetErr(e) {
  return e instanceof TypeError || NET_ERR_RE.test(String((e && e.message) || e))
}
async function kbLocalSearch(q) {
  const sem = searchMode.value === 'semantic'
  const list = sem
    ? await api.kbSemanticSearch(kbId.value, q, searchTopK.value)
    : await api.kbSearch(kbId.value, q, searchTopK.value)
  return (list || []).map(h => ({
    title: (h.doc || '') + (h.idx != null ? (' · 分块 #' + (h.idx + 1)) : ''),
    content: h.content, score: h.score, meta: h.doc || '', docId: h.docId || 0
  }))
}
async function runSearch() {
  const q = searchQ.value.trim()
  if (!q) { toast('请输入检索问题'); return }
  if (!kbId.value) { toast('请先选择知识库'); return }
  searchBusy.value = true
  let fallback = false
  try {
    let hits = [], backend = ''
    try {
      const r = await api.ragQuery({ source_type: 'kb', source_id: kbId.value, q,
                                     top_k: searchTopK.value, mode: searchMode.value })
      const d = r || {}
      backend = d.backend || searchMode.value
      hits = (d.hits || []).map(h => ({
        title: h.title, content: h.content, score: h.score, meta: h.meta,
        docId: allDocs.value.find(x => x.name === h.title)?.id || 0
      }))
    } catch (e) {
      if (!isNetErr(e)) throw e
      // RAG 服务（38109）未启动：用知识库自身的全文/语义检索顶上
      hits = await kbLocalSearch(q)
      backend = (searchMode.value === 'semantic' ? 'semantic' : 'fulltext') + ' · 本地'
      fallback = true
    }
    searchHits.value = hits
    searchBackend.value = backend
    toast((fallback ? '检索服务未启动，已改用知识库内置检索：' : '检索完成：')
      + (hits.length ? '命中 ' + hits.length + ' 条' : '无命中'), fallback ? 'error' : 'info')
  } catch (e) {
    toast('检索失败：' + (e.message || e))
    searchHits.value = []
  } finally { searchBusy.value = false }
}
function applyAnswer(r) {
  searchAnswer.value = r.answer || ''
  searchAnswerModel.value = r.model || ''
  if (Array.isArray(r.hits)) {
    searchHits.value = r.hits.map(h => ({
      title: (h.doc || '') + (h.idx != null ? (' · 分块 #' + (h.idx + 1)) : ''),
      content: h.content, score: h.score, meta: h.doc || '', docId: h.docId || 0
    }))
    searchBackend.value = r.backend || searchBackend.value
  }
}
/* 网关 404 会返回「Available models: a, b」，据此挑一个可用模型 */
function pickGatewayModel(msg) {
  const m = /Available models:\s*([^"}]+)/i.exec(String(msg || ''))
  if (!m) return ''
  const cands = m[1].split(',').map(s => s.trim()).filter(Boolean)
  if (!cands.length) return ''
  // 优先对话模型：排除 TTS / embedding / rerank 这类不能聊天的小模型
  const chat = cands.filter(c => !/tts|embed|rerank|whisper|bge/i.test(c))
  const pool = chat.length ? chat : cands
  // 网关卡报的是上游真实模型名，转回平台模型名（走平台的名称→realName 路由）
  const list = ctxState.models || []
  const byReal = new Map(list.map(x => [x.realName, x.name]))
  const byName = new Set(list.map(x => x.name))
  for (const c of pool) {
    if (byName.has(c)) return c
    if (byReal.has(c)) return byReal.get(c)
  }
  return pool[0]
}
/** 检索 + 大模型生成：命中分块作为上下文，回答带编号引用 */
async function runAnswer() {
  const q = searchQ.value.trim()
  if (!q) { toast('请输入问题'); return }
  if (!kbId.value) { toast('请先选择知识库'); return }
  answerBusy.value = true
  let switched = ''
  try {
    let r
    try {
      r = await api.kbAnswer(kbId.value, q, searchTopK.value)
    } catch (e) {
      const msg = String((e && e.message) || e)
      const pick = /not found/i.test(msg) ? pickGatewayModel(msg) : ''
      if (!pick) throw e
      // 已选模型在网关下线：切到网关卡实际可用的模型后重试一次
      setLlm(pick)
      window.dispatchEvent(new Event('genai-ctx-changed'))
      r = await api.kbAnswer(kbId.value, q, searchTopK.value)
      switched = pick
    }
    applyAnswer(r)
    toast(switched ? '原模型已下线，已自动切换到 ' + switched + ' 生成回答' : 'AI 回答已生成')
  } catch (e) {
    toast('AI 回答失败：' + (e.message || e))
  } finally { answerBusy.value = false }
}
function gotoHitDoc(h) {
  if (!h.docId) { toast('该命中没有关联文档'); return }
  const d = allDocs.value.find(x => x.id === h.docId)
  if (!d) { toast('来源文档不存在'); return }
  selectedDocId.value = d.id
  tab.value = 'docs'
  toast('已定位到文档：' + d.name)
}
function selectDoc(d) {
  selectedDocId.value = d.id
  if (tab.value === 'chunks') loadChunks(true)
}
/** 分块页顶部直接切换文档，无需退回文档管理 */
function switchChunkDoc(id) {
  const d = allDocs.value.find(x => String(x.id) === String(id))
  if (!d) return
  selectedDocId.value = d.id
  loadChunks(true)
}
function viewChunks(d) {
  selectedDocId.value = d.id
  tab.value = 'chunks'
  loadChunks(true)
}
function toggleCheck(id) {
  const i = checked.value.indexOf(id)
  if (i >= 0) checked.value.splice(i, 1)
  else checked.value.push(id)
}
function toggleCheckAll() {
  // 全选作用于当前筛选结果（跨页），批量操作按 id 执行，与当前页无关
  checked.value = allChecked.value ? [] : filteredDocs.value.map(d => d.id)
}
async function setDocStatus(d, status) {
  const r = await safe(() => api.kbDocStatus(kbId.value, d.id, status), '更新文档状态失败')
  if (r) { toast('文档状态已更新为「' + statusText(status) + '」'); await loadDocs(); await loadHits() }
}
async function reparseDoc(d) {
  if (!d) return
  const r = await safe(() => api.kbDocReparse(kbId.value, d.id), '重新切分失败')
  if (r) {
    toast('已按当前规则重新切分为 ' + r.chunks + ' 段')
    await loadDocs(); await loadKbDetail(); await loadHits()
    if (tab.value === 'chunks') await loadChunks(true)
  }
}
async function batchReparse() {
  const ids = checked.value.slice()
  if (!ids.length) return
  let ok = 0, fail = 0
  for (const id of ids) {
    const r = await safe(() => api.kbDocReparse(kbId.value, id), '批量重新切分失败')
    if (r) ok++; else fail++
  }
  checked.value = []
  toast('重新切分完成：成功 ' + ok + (fail ? '，失败 ' + fail : ''))
  await loadDocs(); await loadKbDetail()
}
function toggleDocStatus(d) { return setDocStatus(d, d.status === 'off' ? 'ready' : 'off') }
async function batchStatus(status) {
  for (const id of checked.value) await safe(() => api.kbDocStatus(kbId.value, id, status), '批量更新失败')
  checked.value = []; toast('批量状态更新完成'); await loadDocs(); await loadHits()
}
async function batchTag() {
  const ids = checked.value.slice()
  if (!ids.length) return
  // 先拉取最新文档元数据：避免基于旧快照整包写回，覆盖他人刚修改的 folder/owner/sens 等字段
  await loadDocs()
  let ok = 0, skip = 0
  for (const id of ids) {
    const d = allDocs.value.find(x => x.id === id)
    if (!d) continue
    const m = meta(d)
    if ((m.tags || []).includes('已复核')) { skip++; continue }
    m.tags = [...(m.tags || []), '已复核']
    const r = await safe(() => api.kbDocMetadata(kbId.value, id, m), '打标签失败')
    if (r !== null) ok++
  }
  checked.value = []
  toast(`已为 ${ok} 篇文档打标签「已复核」` + (skip ? `，${skip} 篇已有该标签` : ''))
  await loadDocs()
}
async function batchRemove() {
  if (!(await askConfirm('确认移出选中的 ' + checked.value.length + ' 篇文档？其分块与索引会一并删除，且不可撤销。', { danger: true, okText: '移出' }))) return
  for (const id of checked.value) await safe(() => api.kbDocDelete(kbId.value, id), '移出失败')
  checked.value = []; toast('已移出选中文档'); await reloadContent()
}
function openDocMenu(d) { docMenu.value = { id: d.id, name: d.name, status: d.status } }
async function docAction(act) {
  if (!docMenu.value) return
  const d = allDocs.value.find(x => x.id === docMenu.value.id)
  if (!d) { docMenu.value = null; return }
  if (act === 'delete') {
    if (!(await askConfirm('确认移出文档「' + d.name + '」？其分块与索引会一并删除，且不可撤销。', { danger: true, okText: '移出' }))) return
    const r = await safe(() => api.kbDocDelete(kbId.value, d.id), '移出失败')
    if (r !== null) toast('已移出文档')
  } else if (act === 'meta') {
    metaEditModal.value = buildMetaEdit(d)
  } else if (act === 'reparse') {
    docMenu.value = null
    await reparseDoc(d)
    return
  } else {
    const r = await safe(() => api.kbDocStatus(kbId.value, d.id, act), '更新失败')
    if (r) toast('状态已更新为「' + statusText(act) + '」')
  }
  docMenu.value = null
  await loadDocs(); await loadHits()
}
function toggleExpand(id) {
  const i = expanded.value.indexOf(id)
  if (i >= 0) expanded.value.splice(i, 1)
  else expanded.value.push(id)
}
function openChunkModal(c) {
  chunkModal.value = {
    chunk: c, edit: false,
    form: { q: c.qa.q || '', a: c.qa.a || '', tagsText: (c.tags || []).join(', ') }
  }
}
async function saveChunk() {
  const m = chunkModal.value
  if (!m) return
  const r = await safe(() => api.kbChunkUpdate(kbId.value, m.chunk.docId, m.chunk.id, {
    name: m.chunk.name, q: m.form.q, a: m.form.a,
    tags: m.form.tagsText.split(/[,，]/).map(s => s.trim()).filter(Boolean)
  }), '保存分块失败')
  if (r) { toast('分块问答已保存，建议重新向量化'); await loadChunks(true); chunkModal.value = null }
}
async function toggleChunkStatus(c) {
  const r = await safe(() => api.kbChunkStatus(kbId.value, c.docId, c.id, c.status === 'off' ? 'indexed' : 'off'), '更新分块状态失败')
  if (r) { toast('分块状态已更新'); await loadChunks(true); chunkModal.value = null }
}
async function revecChunk(c) {
  const r = await safe(() => api.kbChunkRevectorize(kbId.value, c.docId, c.id), '重新向量化失败')
  if (!r) return
  const v = r.vectorize
  if (v) {
    const failed = Array.isArray(v.failed) ? v.failed.length : 0
    toast(v.vectors ? '已重建向量 ' + v.vectors + ' 条' : failed ? '向量化失败 ' + failed + ' 条' : '向量已存在，无需重复生成')
  } else {
    toast('当前存储不支持 pgvector，已刷新索引状态')
  }
  await loadChunks(true)
  await loadVectorStats()
  chunkModal.value = null
}
async function deleteChunk(c) {
  if (!(await askConfirm('确认删除分块「' + c.name + '」？', { danger: true, okText: '删除' }))) return
  const r = await safe(() => api.kbChunkDelete(kbId.value, c.docId, c.id), '删除分块失败')
  if (r !== null) { toast('分块已删除'); await loadChunks(true); chunkModal.value = null; await loadKbDetail() }
}
async function reindex() {
  const d = inspectorDoc.value
  if (!d) return
  await loadChunks(true)
  const pg = kb.value && kb.value.db_type === 'pg'
  let done = 0, failed = 0
  for (const c of chunks.value) {
    const r = pg
      ? await safe(() => api.kbVectorize(kbId.value, 1, c.id), '重索引失败')
      : await safe(() => api.kbChunkRevectorize(kbId.value, d.id, c.id), '重索引失败')
    if (!r) { failed++; continue }
    const v = r.vectorize || r
    done += (v.vectors || 0) + (v.skipped || 0)
    failed += Array.isArray(v.failed) ? v.failed.length : 0
  }
  toast('已重新索引当前文档：' + done + ' 个分块' + (failed ? '，失败 ' + failed + ' 个' : ''))
  await loadChunks(true)
  await loadVectorStats()
}
function applyMeta() { toast('过滤条件已应用：命中 ' + metaMatched.value + ' 篇文档') }
function buildMetaEdit(d) {
  const m = meta(d)
  return { doc: d, form: {
    sens: m.sens || '内部', owner: m.owner || '', folder: m.folder || '',
    version: m.version || 'v1', effective_date: m.effective_date || '',
    tagsText: (m.tags || []).join(', ')
  } }
}
function openMetaEdit(d) { metaEditModal.value = buildMetaEdit(d) }
async function saveMeta() {
  const m = metaEditModal.value
  if (!m) return
  const payload = {
    sens: m.form.sens, owner: m.form.owner, folder: m.form.folder,
    version: m.form.version, effective_date: m.form.effective_date,
    tags: m.form.tagsText.split(/[,，]/).map(s => s.trim()).filter(Boolean)
  }
  const r = await safe(() => api.kbDocMetadata(kbId.value, m.doc.id, payload), '保存元数据失败')
  if (r) { toast('元数据已保存'); metaEditModal.value = null; await loadDocs() }
}
function openVersionModal() { versionForm.value = { version: '', remark: '' }; versionModal.value = true }
async function submitVersion() {
  const r = await safe(() => api.kbVersionCreate(kbId.value, versionForm.value.version, versionForm.value.remark), '创建版本失败')
  if (r) { toast('版本快照已创建'); versionModal.value = false; await loadVersions() }
}
async function rollbackVersion(v) {
  if (!(await askConfirm('确认回滚到版本「' + v.version + '」？将生成一条新的回滚记录，历史版本保留。', { okText: '回滚' }))) return
  const r = await safe(() => api.kbVersionRollback(kbId.value, v.id), '回滚失败')
  if (r) { toast('已回滚到 ' + v.version); await loadVersions() }
}
async function saveSettings() {
  if (!kb.value) return
  const s = settings.value
  const payload = {
    name: kb.value.name, description: kb.value.description || '', space_id: kb.value.space_id,
    db_type: kb.value.db_type, db_config: kb.value.db_config || '',
    kb_type: kb.value.kb_type || 'doc',
    chunk_mode: s.chunkMode,
    chunk_len: Number(s.chunkSize),
    overlap: Number(s.overlap),
    index_method: s.indexMethod,
    meta_filter: !!s.metaFilter,
    embedding_model: s.emb,
    reranker_model: kb.value.reranker_model || ''
  }
  const r = await safe(() => api.kbUpdate(kbId.value, payload), '保存设置失败')
  if (r) { toast('分段设置已保存，后续入库生效'); await loadKbDetail() }
}
function openSpaceModal(mode) {
  spaceModal.value = mode
  const s = currentSpace.value
  spaceForm.value = mode === 'edit' && s
    ? { name: s.name, description: s.description || '', color: currentSpaceColor.value }
    : { name: '', description: '', color: '#db2777' }
}
async function submitSpace() {
  if (!spaceForm.value.name.trim()) return toast('请填写空间名称', 'error')
  let r
  if (spaceModal.value === 'new') {
    r = await safe(() => api.kbSpaceCreate(spaceForm.value.name.trim(), spaceForm.value.description), '创建空间失败')
    if (r) { toast('空间已创建'); spaceId.value = r.id; await loadSpaces() }
  } else {
    r = await safe(() => api.kbSpaceUpdate(spaceId.value, spaceForm.value.name.trim(), spaceForm.value.description), '更新空间失败')
    if (r) { toast('空间已更新'); await loadSpaces() }
  }
  if (r) spaceModal.value = null
}
async function deleteSpace() {
  if (!(await askConfirm('确认删除空间「' + currentSpace.value.name + '」？需先移除其下全部知识库。', { danger: true, okText: '删除' }))) return
  const r = await safe(() => api.kbSpaceDelete(spaceId.value), '删除空间失败')
  if (r !== null) {
    toast('空间已删除'); spaceModal.value = null
    await loadSpaces()
    spaceId.value = spaces.value.length ? spaces.value[0].id : 0
    if (!spaces.value.length) kbs.value = []
  }
}
function openKbModal(mode) {
  kbModal.value = mode
  kbForm.value = mode === 'new'
    ? { name: '', description: '', db_type: 'pg', db_config: '{"host":"localhost","port":5432,"user":"postgres","password":"","dbname":"postgres"}', kb_type: 'doc' }
    : { name: (kb.value && kb.value.name) || '', description: (kb.value && kb.value.description) || '', db_type: (kb.value && kb.value.db_type) || 'pg', db_config: (kb.value && kb.value.db_config) || '', kb_type: (kb.value && kb.value.kb_type) || 'doc' }
}
async function testConnection() {
  const raw = (kbForm.value.db_config || '').trim()
  if (!raw) return toast('请填写连接配置 JSON', 'error')
  try { JSON.parse(raw) } catch (e) { return toast('连接配置不是合法 JSON：' + (e.message || e), 'error') }
  connBusy.value = true
  try {
    const r = await safe(() => api.kbPing(kbForm.value.db_type, raw, kbModal.value === 'edit' ? kbId.value : 0), '测试连接失败')
    if (r) toast(r.ok ? '连接成功' : '连接失败', r.ok ? 'info' : 'error')
  } finally { connBusy.value = false }
}
async function submitKb() {
  if (kbModal.value === 'delete') {
    if (!kbId.value) return
    const r = await safe(() => api.kbDelete(kbId.value), '删除知识库失败')
    if (r !== null) {
      toast('知识库已删除'); kbModal.value = null
      await loadKbs()
      kbId.value = kbs.value.length ? kbs.value[0].id : 0
    }
    return
  }
  if (!kbForm.value.name.trim()) return toast('请填写知识库名称', 'error')
  let r
  if (kbModal.value === 'new') {
    r = await safe(() => api.kbCreate({
      name: kbForm.value.name.trim(), description: kbForm.value.description, space_id: spaceId.value,
      db_type: kbForm.value.db_type, db_config: kbForm.value.db_config,
      kb_type: kbForm.value.kb_type || 'doc', chunk_mode: 'paragraph', chunk_len: 512,
      overlap: 50, index_method: 'high', meta_filter: true,
      embedding_model: 'bge-m3', reranker_model: ''
    }), '新建知识库失败（请检查存储连接配置）')
    if (r) {
      toast(r.kb_type === 'golden_answer' ? '黄金答案库已创建，可在「黄金问答管理」中录入问答' : '知识库已创建')
      await loadKbs(); kbId.value = r.id; kbModal.value = null
    }
  } else {
    const payload = {
      name: kbForm.value.name.trim(), description: kbForm.value.description, space_id: spaceId.value,
      db_type: kb.value.db_type, db_config: kb.value.db_config || '',
      kb_type: kb.value.kb_type || 'doc', chunk_mode: kb.value.chunk_mode || 'paragraph',
      chunk_len: kb.value.chunk_len || 500, overlap: kb.value.overlap ?? 50,
      index_method: kb.value.index_method || 'high', meta_filter: !!kb.value.meta_filter,
      embedding_model: kb.value.embedding_model || '', reranker_model: kb.value.reranker_model || ''
    }
    r = await safe(() => api.kbUpdate(kbId.value, payload), '重命名失败')
    if (r) { toast('知识库已更新'); await loadKbDetail(); await loadKbs(); kbModal.value = null }
  }
}
function openUpload() {
  uploadForm.value = { name: '', text: '', file: null }
  previewForm.value = {
    mode: (kb.value && kb.value.chunk_mode) || 'paragraph',
    size: (kb.value && kb.value.chunk_len) || 500,
    overlap: (kb.value && kb.value.overlap) || 0
  }
  previewResult.value = null
  uploadModal.value = true
}
function onFileChange(e) { uploadForm.value.file = (e.target.files && e.target.files[0]) || null; previewResult.value = null }
function uploadDocName() {
  return uploadForm.value.name.trim() || (uploadForm.value.file && uploadForm.value.file.name) || ''
}
async function runPreview() {
  const name = uploadDocName()
  if (!name) return toast('请填写文档名称或选择文件', 'error')
  if (!uploadForm.value.file && !uploadForm.value.text.trim()) return toast('请选择文件或填写文本内容', 'error')
  previewBusy.value = true
  const r = await safe(() => api.kbDocPreview(kbId.value, {
    name, text: uploadForm.value.text, file: uploadForm.value.file,
    chunkMode: previewForm.value.mode, chunkLen: Number(previewForm.value.size),
    overlap: Number(previewForm.value.overlap), limit: 8
  }), '切分预览失败')
  if (r) previewResult.value = r
  previewBusy.value = false
}
async function submitUpload() {
  const name = uploadDocName()
  if (!name) return toast('请填写文档名称或选择文件', 'error')
  if (!uploadForm.value.file && !uploadForm.value.text.trim()) return toast('请选择文件或填写文本内容', 'error')
  const r = await safe(() => api.kbDocUpload(kbId.value, name, uploadForm.value.text, uploadForm.value.file, {
    chunkMode: previewForm.value.mode, chunkLen: Number(previewForm.value.size),
    overlap: Number(previewForm.value.overlap)
  }), '上传失败')
  if (r) {
    const pt = r.parse_type ? '（解析方式：' + r.parse_type + '）' : ''
    toast('文档已上传并入库，共 ' + (r.chunks || 0) + ' 个分段' + pt + (r.parse_note ? '；' + r.parse_note : ''))
    uploadModal.value = false; await reloadContent()
  }
}

/* ---------------- 黄金答案库 ---------------- */
function openAnswerModal() {
  answerModal.value = true; answerPage.value = 1; answerBatchNote.value = ''
  resetAnswerForm(); loadAnswers()
}
function closeAnswerModal() { answerModal.value = false }
function resetAnswerForm() { answerForm.value = { question: '', reason: '', answer: '', editingId: 0 } }
async function loadAnswers() {
  const r = await safe(() => api.answerList(kbId.value, answerPage.value, answerSize.value), '加载问答失败')
  if (r) { answers.value = r.list || []; answerTotal.value = r.total || 0 }
}
async function saveAnswer() {
  const f = answerForm.value
  if (!f.question.trim() || !f.answer.trim()) return toast('请填写问题和回复（答案）', 'error')
  const payload = { question: f.question.trim(), reason: f.reason, answer: f.answer }
  const editing = f.editingId
  const r = await safe(() => editing
    ? api.answerUpdate(kbId.value, editing, payload)
    : api.answerCreate(kbId.value, payload), editing ? '更新问答失败' : '录入问答失败')
  if (r !== null) {
    toast(editing ? '问答已更新并重新切分入库' : '问答已录入并入库')
    resetAnswerForm(); answerPage.value = 1
    await loadAnswers(); await reloadContent()
  }
}
function editAnswer(a) {
  answerForm.value = { question: a.question || '', reason: a.reason || '', answer: a.answer || '', editingId: a.id }
  toast('已载入问答 #' + a.id + '，修改后点击「保存修改」')
}
async function removeAnswer(a) {
  if (!(await askConfirm('确认删除问答「' + clip(a.question, 30) + '」？其文档与分块会一并删除。', { danger: true, okText: '删除' }))) return
  const r = await safe(() => api.answerDelete(kbId.value, a.id), '删除问答失败')
  if (r !== null) {
    toast('问答已删除')
    if (answerForm.value.editingId === a.id) resetAnswerForm()
    await loadAnswers(); await reloadContent()
  }
}
function onAnswerFileChange(e) {
  answerFile.value = (e.target.files && e.target.files[0]) || null
  answerBatchNote.value = ''
}
function downloadAnswerTemplate() {
  const csv = '\ufeff问题,原因或参考文档,回复\n示例：睡眠不好怎么办？,参考《睡眠健康指南》,建议保持规律作息并避免睡前使用电子设备。\n'
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url; a.download = '黄金问答模板.csv'
  document.body.appendChild(a); a.click(); document.body.removeChild(a)
  URL.revokeObjectURL(url)
  toast('CSV 模板已下载')
}
async function uploadAnswerBatch() {
  if (!answerFile.value) return toast('请选择 Excel / CSV 文件', 'error')
  const r = await safe(() => api.answerBatch(kbId.value, answerFile.value), '批量上传失败')
  if (r) {
    answerBatchNote.value = '共解析 ' + (r.total || 0) + ' 条，成功 ' + (r.success || 0) + ' 条，失败 ' + (r.failed || 0) + ' 条' +
      (r.parse_note ? '；' + r.parse_note : '') + ((r.errors || []).length ? '；' + r.errors.slice(0, 3).join(' / ') : '')
    toast('批量上传完成：成功 ' + (r.success || 0) + ' 条，失败 ' + (r.failed || 0) + ' 条')
    answerFile.value = null; answerPage.value = 1
    await loadAnswers(); await reloadContent()
  }
}
/* ---------------- 监听与初始化 ---------------- */
watch([docQ, docStatusFilter, docSourceFilter, docFolderFilter, docSensFilter, docTagFilter], () => {
  // 全量数据已在本地，筛选即时生效，无需再请求后端
  docPage.value = 1
  checked.value = []
})
watch(spaceId, async () => {
  await loadKbs()
  kbId.value = kbs.value.length ? kbs.value[0].id : 0
  docFolder.value = 'all'; docPage.value = 1; checked.value = []
})
watch(kbId, async () => {
  chunks.value = []; loadedChunkDocId.value = 0; selectedDocId.value = 0
  tab.value = 'docs'; checked.value = []
  answerModal.value = false; answers.value = []; answerTotal.value = 0
  await reloadContent()
})
/* 铺满门户内容区剩余高度：100vh 在 qiankun 容器里含顶栏/公告，直接用会溢出被裁 */
const rootEl = ref(null)
const shellH = ref(0)
function fitShellHeight() {
  const el = rootEl.value
  if (!el) return
  const top = el.getBoundingClientRect().top + window.scrollY
  shellH.value = Math.max(320, Math.round(window.innerHeight - top - 8))
}

/* 窄屏默认收起侧栏：只自动收、不自动展，用户仍可手动切换 */
let lastWidth = 0
function autoCollapsePanel() {
  const w = window.innerWidth
  if (!lastWidth) {
    if (w < 1200) rightCollapsed.value = true
    if (w < 900) leftCollapsed.value = true
  } else {
    if (lastWidth >= 1200 && w < 1200) rightCollapsed.value = true
    if (lastWidth >= 900 && w < 900) leftCollapsed.value = true
  }
  lastWidth = w
  fitShellHeight()
}

let fitTimer = null
onMounted(async () => {
  autoCollapsePanel()
  window.addEventListener('resize', autoCollapsePanel)
  // 门户公告条开合不会触发 resize，低频校准一次高度即可
  fitTimer = setInterval(fitShellHeight, 800)
  const boot = async () => {
    await loadSpaces()
    await loadOptions()
    if (spaces.value.length) spaceId.value = spaces.value[0].id
    await loadKbs()
    if (!kbId.value && kbs.value.length) kbId.value = kbs.value[0].id
    await reloadContent()
  }
  await boot()
  fitShellHeight()
  setTimeout(async () => { if (!kbs.value.length) await boot(); fitShellHeight() }, 600)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', autoCollapsePanel)
  clearInterval(fitTimer)
  if (stopLegalPoll) { stopLegalPoll(); stopLegalPoll = null }
  if (stopMarriagePoll) { stopMarriagePoll(); stopMarriagePoll = null }
})
</script>

<style scoped>
.kbv2 {
  --accent: #db2777; --accent-hover: #be185d; --accent-soft: #fce7f0; --accent-soft-2: #fdf2f8;
  --soft: #fce7f0; --line: #e3e9f1; --line2: #eef2f8; --text: #16223a; --muted: #6b7a91;
  --faint: #97a4b8; --bg: #f3f6fb; --surface: #fff; --green: #16a34a; --orange: #c2620b; --red: #c0392b;
  --shadow: 0 1px 2px rgba(20,40,80,.04), 0 6px 18px rgba(20,40,80,.045);
  height: 100%; min-height: 320px; display: flex; flex-direction: column;
  background: var(--bg); color: var(--text); font-size: 12px; overflow: hidden;
}
.kbv2 button, .kbv2 input, .kbv2 select, .kbv2 textarea { font: inherit; color: inherit; }
.kbv2 .grow { flex: 1; min-width: 0; }
.kbv2 .faint { color: var(--faint); }
.kbv2 .tiny { font-size: 10px; }
.kbv2 .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; }
.kbv2 .pink { color: #be185d; }
.kbv2 .ok { color: var(--green); }
.kbv2 .row { display: flex; align-items: center; gap: 8px; }
.kbv2 .row.top { align-items: flex-start; }
.kbv2 .row.wrap { flex-wrap: wrap; }
.kbv2 .col { flex: 1; min-width: 280px; }
.kbv2 .gap4 { gap: 4px; }

/* AI 语义检索区：放大输入框与间距，独占整行空间 */
.kbv2-search-panel { flex: 0 0 auto; padding: 14px 16px 4px; border-bottom: 1px solid var(--line2); background: var(--surface); }
.kbv2-search-sum { margin-bottom: 14px; gap: 10px; }
.kbv2 .kbv2-search-bar { gap: 12px; margin: 10px 0 16px; flex-wrap: nowrap; }
.kbv2 .kbv2-search-input { height: 42px; font-size: 14px; padding: 0 14px; border-radius: 8px; min-width: 220px; flex: 1 1 auto; }
.kbv2 .kbv2-search-select { height: 42px; font-size: 13.5px; padding: 0 13px; border-radius: 8px; min-width: 132px; flex: 0 0 auto; }
.kbv2 .kbv2-search-btn { height: 42px; padding: 0 26px; font-size: 13.5px; border-radius: 8px; flex: 0 0 auto; }

/* 页头 */
.kbv2-top { height: 52px; flex: 0 0 52px; display: flex; align-items: center; gap: 16px; padding: 0 14px; background: var(--surface); border-bottom: 1px solid var(--line); }
.kbv2-brand { display: flex; align-items: center; gap: 10px; min-width: 250px; }
.kbv2-mark { width: 30px; height: 30px; border-radius: 8px; background: var(--accent); color: #fff; display: grid; place-items: center; font-weight: 700; font-size: 15px; }
.kbv2-brand-txt { display: flex; flex-direction: column; line-height: 1.3; min-width: 0; }
.kbv2-brand-txt strong { font-size: 13px; white-space: nowrap; }
.kbv2-brand-txt span { font-size: 10.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kbv2-new { font-size: 9px; color: #fff; background: var(--accent); border-radius: 4px; padding: 1px 5px; margin-left: 4px; vertical-align: middle; }
.kbv2-top-tools { display: flex; align-items: center; gap: 7px; flex: 1; min-width: 0; overflow: hidden; }
.kbv2-top-actions { display: flex; gap: 7px; margin-left: auto; }
.kbv2-banner { flex: 0 0 auto; display: flex; align-items: center; gap: 10px; padding: 7px 14px; background: #fdecec; color: #9d2020; border-bottom: 1px solid #f3c9c9; }

/* 上下文栏 */
.kbv2-ctx { height: 42px; flex: 0 0 42px; display: flex; align-items: center; gap: 7px; padding: 0 12px; background: var(--surface); border-bottom: 1px solid var(--line); }
.kbv2-ctx-kind { font-size: 10.5px; font-weight: 600; color: var(--accent); background: var(--soft); border-radius: 5px; padding: 4px 7px; white-space: nowrap; }
.kbv2-sel { height: 26px; max-width: 190px; border: 1px solid var(--line); border-radius: 6px; background: #fff; padding: 0 6px; font-size: 11.5px; outline: none; }
.kbv2-sel.main { font-weight: 600; min-width: 160px; border-color: #cbd8ea; }
.kbv2-sel:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--soft); }
.kbv2-slash { color: var(--faint); }
.kbv2-badge { font-size: 10px; border-radius: 4px; padding: 2px 6px; background: #f1f4f9; color: var(--muted); white-space: nowrap; }
.kbv2-ctx-meta { font-size: 10.5px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbv2-ctx-acts { display: flex; gap: 5px; margin-left: auto; flex: 0 0 auto; }

/* 三栏 */
.kbv2-body { flex: 1; display: flex; min-height: 0; }
.kbv2-body.hide-left .kbv2-left { display: none; }
.kbv2-body.hide-right .kbv2-right { display: none; }
.kbv2-left { flex: 0 0 200px; width: 200px; background: var(--surface); border-right: 1px solid var(--line); overflow-y: auto; }
.kbv2-main { flex: 1; min-width: 420px; display: flex; flex-direction: column; overflow: hidden; }
.kbv2-right { flex: 0 0 260px; width: 260px; background: var(--surface); border-left: 1px solid var(--line); overflow-y: auto; }
.kbv2-status { height: 30px; flex: 0 0 30px; display: flex; align-items: center; gap: 16px; padding: 0 14px; background: var(--surface); border-top: 1px solid var(--line); font-size: 10.5px; color: var(--muted); }
.kbv2-status b { color: var(--text); }

/* 通用控件 */
.kbv2-btn { height: 27px; padding: 0 10px; border: 1px solid var(--line); border-radius: 6px; background: #fff; display: inline-flex; align-items: center; justify-content: center; gap: 5px; font-size: 11px; white-space: nowrap; cursor: pointer; transition: .15s; }
.kbv2-btn:hover { border-color: #e5a8c6; color: var(--accent); }
.kbv2-btn.primary { background: var(--accent); border-color: var(--accent); color: #fff; box-shadow: 0 2px 6px rgba(219,39,119,.18); }
.kbv2-btn.primary:hover { filter: brightness(1.06); color: #fff; }
.kbv2-btn.ghost { background: transparent; border-color: transparent; color: var(--muted); }
.kbv2-btn.ghost:hover { background: var(--soft); color: var(--accent); }
.kbv2-btn.danger { background: #fff; border-color: #f0b8b8; color: var(--red); }
.kbv2-btn.danger:hover { background: #fdecec; }
.kbv2-btn.block { width: 100%; }
.kbv2-btn.sm { height: 23px; padding: 0 8px; font-size: 10.5px; }
.kbv2-btn:disabled { opacity: .5; cursor: default; }
.kbv2-input, .kbv2-select, .kbv2-textarea { height: 28px; border: 1px solid var(--line); border-radius: 6px; background: #fff; padding: 0 8px; font-size: 11.5px; outline: none; }
.kbv2-input:focus, .kbv2-select:focus, .kbv2-textarea:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--soft); }
.kbv2-input.search { padding-left: 26px; background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 16 16'><circle cx='7' cy='7' r='4.5' fill='none' stroke='%2397a4b8' stroke-width='1.4'/><path d='M10.5 10.5L14 14' stroke='%2397a4b8' stroke-width='1.4'/></svg>"); background-repeat: no-repeat; background-position: 8px center; }
.kbv2-textarea { height: auto; min-height: 64px; padding: 7px 8px; resize: vertical; line-height: 1.6; }
.kbv2-field { display: flex; flex-direction: column; gap: 5px; margin-bottom: 11px; }
.kbv2-field label { font-size: 10.5px; color: var(--muted); }
.kbv2-field label b { color: var(--text); font-variant-numeric: tabular-nums; }
.kbv2-form-help { font-size: 10px; color: var(--faint); line-height: 1.6; }
.kbv2-check { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; color: var(--text); cursor: pointer; }
.kbv2-check input { accent-color: var(--accent); }
.kbv2-link { color: var(--accent); text-decoration: none; word-break: break-all; font-size: 10.5px; }
.kbv2-link:hover { text-decoration: underline; }
.kbv2-chips { display: flex; flex-wrap: wrap; gap: 5px; }
.kbv2-chip { display: inline-flex; align-items: center; gap: 5px; height: 20px; padding: 0 7px; border-radius: 5px; background: var(--soft); color: var(--accent); font-size: 10px; font-weight: 600; white-space: nowrap; }
.kbv2-chip.green { background: #e8f7f0; color: var(--green); }
.kbv2-chip.orange { background: #fff2e6; color: var(--orange); }
.kbv2-chip.red { background: #fdecec; color: var(--red); }
.kbv2-chip.gray { background: #f1f4f9; color: var(--muted); }
.kbv2-chip.line { background: #fff; border: 1px solid var(--line); color: var(--muted); font-weight: 500; }
.kbv2-chip.on { background: var(--accent); color: #fff; }
.kbv2-chip.off { background: #f4f6fa; border: 1px dashed #dde4ee; color: var(--faint); font-weight: 500; cursor: not-allowed; }
.kbv2-chip.off::after { content: '未接入'; font-size: 9px; opacity: .75; margin-left: 2px; }
.kbv2-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; flex: 0 0 7px; background: var(--accent); }
.kbv2-dot.green { background: var(--green); }
.kbv2-dot.orange { background: var(--orange); }
.kbv2-dot.red { background: var(--red); }
.kbv2-dot.gray { background: var(--faint); }
.kbv2-swatch { width: 23px; height: 23px; border-radius: 50%; border: 2px solid #fff; box-shadow: 0 0 0 1px var(--line); cursor: pointer; }
.kbv2-swatch.on { box-shadow: 0 0 0 2px #fff, 0 0 0 4px currentColor; }
.kbv2-switch { position: relative; display: inline-flex; width: 28px; height: 16px; cursor: pointer; }
.kbv2-switch input { position: absolute; opacity: 0; pointer-events: none; }
.kbv2-switch i { width: 28px; height: 16px; border-radius: 9px; background: #d8e0ec; position: relative; transition: .18s; }
.kbv2-switch i:after { content: ''; position: absolute; left: 2px; top: 2px; width: 12px; height: 12px; border-radius: 50%; background: #fff; box-shadow: 0 1px 2px rgba(0,0,0,.15); transition: .18s; }
.kbv2-switch input:checked + i { background: var(--accent); }
.kbv2-switch input:checked + i:after { transform: translateX(12px); }
.kbv2-switch-row { display: flex; align-items: center; justify-content: space-between; padding: 6px 0; font-size: 11px; }

/* 左栏块 */
.kbv2-sec-h { display: flex; align-items: center; gap: 7px; height: 34px; padding: 0 12px; font-size: 11px; font-weight: 600; border-bottom: 1px solid var(--line2); }
.kbv2-sec-h .hint { font-weight: 400; color: var(--faint); font-size: 10px; margin-left: auto; }
.kbv2-sec-h.flat { height: 28px; padding: 0; border-bottom: 1px solid var(--line2); margin: 10px 0 8px; }
.kbv2-sec-h .right { margin-left: auto; }
.kbv2-sec-b { padding: 8px 10px; }
.kbv2-item { display: flex; align-items: center; gap: 8px; padding: 7px 9px; border-radius: 6px; cursor: pointer; min-height: 38px; }
.kbv2-item:hover { background: #f8fbff; }
.kbv2-item.on { background: var(--soft); box-shadow: inset 2px 0 0 var(--accent); }
.kbv2-item-main { min-width: 0; display: flex; flex-direction: column; }
.kbv2-item-main b { font-size: 11.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kbv2-item-main span { font-size: 10px; color: var(--faint); }
.kbv2-folder { display: flex; align-items: center; gap: 6px; padding: 5px 8px; border-radius: 5px; font-size: 11px; color: var(--muted); cursor: pointer; }
.kbv2-folder:hover { background: #f6f9ff; }
.kbv2-folder.on { background: var(--soft); color: var(--accent); font-weight: 700; }
.kbv2-folder .c, .kbv2-folder span { margin-left: auto; font-size: 10px; color: var(--faint); }
.kbv2-kv { display: grid; grid-template-columns: 78px 1fr; font-size: 10.5px; }
.kbv2-kv > div { padding: 4px 0; border-bottom: 1px dashed var(--line2); }
.kbv2-kv > div:nth-child(odd) { color: var(--muted); }
.kbv2-kv > div:nth-child(even) { word-break: break-all; }
.kbv2-kv.wide { grid-template-columns: 100px 1fr; }
.kbv2-notice { border: 1px solid var(--line); border-left: 3px solid var(--accent); background: #fbfcff; border-radius: 6px; padding: 8px 10px; font-size: 10.5px; color: var(--muted); line-height: 1.65; }
.kbv2-notice b { color: var(--text); }
.kbv2-notice.inset { margin: 8px 10px; }
.kbv2-preview-form { display: flex; align-items: flex-end; gap: 10px; flex-wrap: wrap; margin: 0 10px 8px; }
.kbv2-preview-form .kbv2-field { margin-bottom: 0; min-width: 108px; }
.kbv2-preview-form .kbv2-btn { height: 30px; margin-bottom: 1px; }
.kbv2-notice.preview { max-height: 260px; overflow: auto; background: #fcfcfd; }
.kbv2-preview-sum { font-size: 10.5px; margin-bottom: 6px; }
.kbv2-preview-list { display: flex; flex-direction: column; gap: 6px; }
.kbv2-preview-item { border: 1px solid var(--line); border-radius: 5px; padding: 6px 8px; background: #fff; }
.kbv2-preview-h { font-size: 9.5px; color: var(--faint); margin-bottom: 3px; font-variant-numeric: tabular-nums; }
.kbv2-preview-c { font-size: 10.5px; color: var(--text); white-space: pre-wrap; word-break: break-word; line-height: 1.6; }
.kbv2-preview-more { margin-top: 6px; font-size: 9.5px; color: var(--faint); }
.kbv2-empty { padding: 24px 12px; text-align: center; color: var(--faint); font-size: 11.5px; line-height: 1.7; }
.kbv2-empty.small { padding: 14px 8px; font-size: 10.5px; }
.kbv2-empty.big { padding: 60px 20px; font-size: 13px; }
.kbv2-loading { padding: 30px; text-align: center; color: var(--faint); font-size: 11px; }

/* 中栏 */
.kbv2-tabs { display: flex; align-items: center; gap: 2px; height: 38px; flex: 0 0 38px; padding: 0 12px; background: var(--surface); border-bottom: 1px solid var(--line); }
.kbv2-tab { height: 100%; padding: 0 11px; border: 0; background: transparent; color: var(--muted); font-size: 11.5px; border-bottom: 2px solid transparent; cursor: pointer; }
.kbv2-tab:hover { color: var(--text); }
.kbv2-tab.on { color: var(--accent); border-bottom-color: var(--accent); font-weight: 700; }
.kbv2-toolbar { display: flex; align-items: center; gap: 6px; padding: 8px 12px; background: var(--surface); border-bottom: 1px solid var(--line2); flex-wrap: wrap; }
.kbv2-toolbar .kbv2-input.search { width: 200px; }
.kbv2-fchip { height: 22px; padding: 0 8px; border: 1px solid var(--line); border-radius: 5px; background: #fff; font-size: 10.5px; color: var(--muted); cursor: pointer; }
.kbv2-fchip:hover { border-color: #e5a8c6; color: var(--accent); }
.kbv2-fchip.on { background: var(--soft); border-color: #f3bad4; color: var(--accent); font-weight: 700; }
.kbv2-batch { display: flex; align-items: center; gap: 7px; padding: 6px 12px; background: #fff6fa; border-bottom: 1px solid #f6d9e7; font-size: 11px; color: #9d174d; }
.kbv2-content { flex: 1; min-height: 0; overflow-y: auto; padding: 12px; }
.kbv2-sumline { display: flex; align-items: center; gap: 9px; margin-bottom: 10px; font-size: 10.5px; color: var(--muted); flex-wrap: wrap; }
.kbv2-sumline b { color: var(--text); }
.kbv2-sumline b.pink { color: var(--accent); }
.kbv2-table { width: 100%; border-collapse: collapse; font-size: 11px; }
.kbv2-table th { text-align: left; font-weight: 600; color: var(--muted); background: #f8fafc; padding: 7px 8px; border-bottom: 1px solid var(--line); white-space: nowrap; }
.kbv2-table td { padding: 7px 8px; border-bottom: 1px solid var(--line2); vertical-align: top; }
.kbv2-table tr:last-child td { border-bottom: 0; }
.kbv2-table tr.on { background: #fdf1f7; box-shadow: inset 2px 0 0 var(--accent); }
.kbv2-fname { display: flex; align-items: center; gap: 7px; min-width: 0; }
.kbv2-ficon { width: 22px; height: 22px; border-radius: 5px; display: grid; place-items: center; flex: 0 0 22px; font-size: 9px; font-weight: 700; background: #fce7f0; color: #be185d; }
.kbv2-ficon.green { background: #e2f6f2; color: #0d9488; }
.kbv2-ficon.orange { background: #fff2e6; color: var(--orange); }
.kbv2-ficon.gray { background: #f1f4f9; color: var(--muted); }
.kbv2-fname-txt { min-width: 0; }
.kbv2-fname-txt b { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px; }
.kbv2-fname-txt small { display: block; font-size: 9.5px; color: var(--faint); }
.kbv2-pager { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
.kbv2-chtoolbar { display: flex; align-items: center; gap: 6px; margin-bottom: 10px; flex-wrap: wrap; }
.kbv2-chtoolbar .kbv2-input { width: 190px; }
.kbv2-chk { height: 22px; padding: 0 8px; border: 1px solid var(--line); border-radius: 5px; background: #fff; font-size: 10px; color: var(--muted); cursor: pointer; }
.kbv2-chk:hover { border-color: #e5a8c6; color: var(--accent); }
.kbv2-chk.on { background: var(--soft); border-color: #f3bad4; color: var(--accent); font-weight: 700; }
.kbv2-idx { font-family: ui-monospace, Menlo, monospace; font-size: 10px; color: #9d174d; background: #fdf1f7; padding: 2px 5px; border-radius: 4px; white-space: nowrap; }
.kbv2-ctype { display: inline-block; height: 18px; line-height: 18px; padding: 0 6px; border-radius: 4px; font-size: 9.5px; font-weight: 700; white-space: nowrap; }
.kbv2-qacell { max-width: 300px; line-height: 1.55; }
.kbv2-qacell b { color: var(--accent); }
.kbv2-chtags { display: flex; flex-wrap: wrap; gap: 3px; max-width: 160px; }
.kbv2-numcell { white-space: nowrap; font-variant-numeric: tabular-nums; }
.kbv2-numcell i { display: inline-block; width: 22px; height: 4px; border-radius: 3px; background: #f6d9e7; margin-left: 5px; vertical-align: middle; overflow: hidden; }
.kbv2-numcell i b { display: block; height: 100%; background: var(--accent); }
.kbv2-expand-row td { padding: 0; }
.kbv2-expand { padding: 8px 12px; background: #fffafd; border-top: 1px dashed #f3bad4; font-size: 10.5px; line-height: 1.75; color: #4a3a48; }
.kbv2-expand .lb { font-weight: 700; color: var(--accent); }
.kbv2-tl { border-left: 2px solid #f3bad4; margin-left: 7px; padding-left: 13px; }
.kbv2-tl-item { position: relative; padding: 0 0 12px; font-size: 11px; }
.kbv2-tl-item:before { content: ''; position: absolute; left: -18px; top: 4px; width: 8px; height: 8px; border-radius: 50%; background: #fff; border: 2px solid var(--accent); }
.kbv2-tl-item .v { font-weight: 700; color: var(--accent); }
.kbv2-tl-item .right-inline { float: right; margin-top: -3px; }
.kbv2-hrow { display: flex; align-items: center; gap: 9px; padding: 5px 0; font-size: 11px; }
.kbv2-hrow .nm { width: 160px; flex: 0 0 160px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kbv2-hrow .tr { flex: 1; height: 9px; border-radius: 5px; background: #f4f6fa; overflow: hidden; }
.kbv2-hrow .tr i { display: block; height: 100%; border-radius: 5px; background: var(--accent); }
.kbv2-hrow .vl { width: 42px; text-align: right; font-variant-numeric: tabular-nums; color: var(--muted); }
.kbv2-trend { width: 100%; height: 96px; background: #fff; border: 1px solid var(--line); border-radius: 7px; }

/* AI 语义检索命中卡片 */
.kbv2-hit-card { border: 1px solid var(--line); border-left: 3px solid var(--accent); border-radius: 7px;
  background: #fff; padding: 9px 11px; margin-bottom: 8px; }
.kbv2-hit-card:hover { background: #fffdfd; }
.kbv2-hit-body { margin: 6px 0 0; white-space: pre-wrap; word-break: break-word;
  font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 10.5px; line-height: 1.65; color: var(--muted);
  max-height: 180px; overflow: auto; }

/* AI 回答卡片 */
.kbv2-answer { border: 1px solid #e5a8c6; border-radius: 8px; background: #fffafc;
  padding: 10px 12px; margin-bottom: 12px; }
.kbv2-answer-body { margin: 8px 0 0; white-space: pre-wrap; word-break: break-word;
  font-size: 12px; line-height: 1.75; color: var(--text); }

/* 右栏 */
.kbv2-pipe-step { display: flex; align-items: center; gap: 8px; padding: 5px 0; font-size: 11px; }
.kbv2-pipe-step .n { width: 19px; height: 19px; border-radius: 50%; flex: 0 0 19px; display: grid; place-items: center; font-size: 9px; font-weight: 700; background: #f1f4f9; color: var(--faint); border: 1px solid var(--line); }
.kbv2-pipe-step.done .n { background: var(--soft); border-color: #f3bad4; color: var(--accent); }
.kbv2-pipe-step.active .n { background: var(--accent); border-color: var(--accent); color: #fff; }
.kbv2-pipe-step .t { flex: 1; min-width: 0; }
.kbv2-pipe-step .t b { font-size: 11px; }
.kbv2-bar { height: 5px; border-radius: 4px; background: #eef2f7; overflow: hidden; margin-top: 6px; }
.kbv2-bar > i { display: block; height: 100%; border-radius: 4px; background: var(--accent); }
.kbv2-qabox { border: 1px solid var(--line); border-radius: 7px; padding: 8px 10px; margin-bottom: 8px; background: #fffdfd; }
.kbv2-qabox .lb { font-size: 9.5px; font-weight: 700; color: var(--accent); letter-spacing: .04em; margin-bottom: 5px; }
.kbv2-qabox .tx { font-size: 11px; line-height: 1.75; color: #33405a; }
.kbv2-qabox textarea { width: 100%; min-height: 66px; border: 1px solid var(--line); border-radius: 6px; padding: 7px 8px; font: inherit; font-size: 11px; line-height: 1.7; resize: vertical; outline: none; }
.kbv2-qabox textarea:focus { border-color: var(--accent); }

/* 弹窗 */
.kbv2-mask { position: fixed; inset: 0; background: rgba(18,28,46,.46); display: grid; place-items: center; z-index: 9999; padding: 18px; }
.kbv2-modal { width: min(480px, 96vw); max-height: 88vh; overflow-y: auto; background: #fff; border-radius: 10px; box-shadow: 0 18px 48px rgba(20,30,50,.26); }
.kbv2-modal.wide { width: min(880px, 96vw); }
.kbv2-modal-h { display: flex; align-items: center; gap: 9px; padding: 12px 15px; border-bottom: 1px solid var(--line2); font-size: 13px; }
.kbv2-modal-b { padding: 14px 15px; }
.kbv2-modal-f { padding: 10px 15px; border-top: 1px solid var(--line2); display: flex; gap: 7px; align-items: center; background: #fcfdff; }

/* Toast */
.kbv2-toasts { position: fixed; right: 18px; bottom: 18px; z-index: 10000; display: flex; flex-direction: column; gap: 7px; }
.kbv2-toast { background: #fff; border: 1px solid var(--line); border-left: 3px solid var(--accent); border-radius: 7px; box-shadow: 0 8px 24px rgba(20,40,80,.14); padding: 8px 13px; font-size: 11.5px; min-width: 180px; animation: kbv2in .2s ease-out; }
.kbv2-toast.error { border-left-color: var(--red); }
@keyframes kbv2in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }

/* ================= 响应式 ================= */
/* 中屏：主区不再强制 420px，避免左栏+主区+右栏挤爆横向滚动 */
@media (max-width: 1180px) {
  .kbv2-left { flex: 0 0 172px; width: 172px; }
  .kbv2-main { min-width: 0; }
  .kbv2-right { flex: 0 0 232px; width: 232px; }
}
/* 窄屏：页头/上下文栏换行，表格横向滚动 */
@media (max-width: 900px) {
  .kbv2 { min-height: 0; }
  .kbv2-top { height: auto; flex: 0 0 auto; flex-wrap: nowrap; padding: 6px 10px; gap: 6px; }
  .kbv2-brand { min-width: 0; flex: 0 1 auto; overflow: hidden; }
  .kbv2-brand-txt { min-width: 0; }
  .kbv2-brand-txt strong { overflow: hidden; text-overflow: ellipsis; display: block; }
  .kbv2-brand-txt span { display: none; }
  .kbv2-top-tools { display: none; }
  .kbv2-top-actions { flex: 1 1 auto; flex-wrap: nowrap; overflow-x: auto; margin-left: auto; }
  .kbv2-top-actions > * { flex: 0 0 auto; }
  .kbv2-ctx { height: auto; flex: 0 0 auto; flex-wrap: wrap; padding: 6px 10px; gap: 6px; }
  .kbv2-ctx-meta { width: 100%; }
  .kbv2-ctx-acts { margin-left: 0; flex-wrap: wrap; }
  .kbv2-sel { max-width: 150px; }
  .kbv2-sel.main { min-width: 120px; }
  .kbv2-tabs { overflow-x: auto; }
  .kbv2-tabs .kbv2-tab { white-space: nowrap; flex: 0 0 auto; }
  .kbv2-toolbar { flex-wrap: wrap; }
  .kbv2-toolbar .kbv2-input.search { width: 100%; }
  .kbv2-status { height: auto; flex: 0 0 auto; flex-wrap: wrap; gap: 8px; padding: 6px 10px; }
  .kbv2-table { font-size: 10.5px; }
  .kbv2-table th, .kbv2-table td { padding: 5px 4px; }
  .kbv2-empty { padding: 18px 12px; }
  .kbv2-modal { width: 96vw; }
  .kbv2-modal.wide { width: 96vw; }
}
/* 手机：主区内边距收紧，右栏明细纵向堆叠 */
@media (max-width: 640px) {
  .kbv2 { font-size: 11.5px; }
  .kbv2 .kbv2-toolbar { gap: 6px; }
  .kbv2 .kbv2-toolbar > * { flex: 1 1 auto; }
  .kbv2 .kbv2-search-panel { padding: 10px 10px 2px; }
  .kbv2 .kbv2-search-select, .kbv2 .kbv2-search-btn { min-width: 0; width: 100%; }
  .kbv2 .row.top { flex-direction: column; }
  .kbv2 .row.top > .kbv2-col { width: 100%; }
  .kbv2-modal-b { padding: 10px; }
}
</style>
