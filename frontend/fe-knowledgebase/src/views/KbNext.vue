<template>
<div class="kbw">
  <!-- ================= 紧凑单行顶栏：标题 + 一级分段导航 + AI 上下文 + 主操作 ================= -->
  <header class="kbw-topbar">
    <div class="kbw-brand">
      <h1>知识库</h1>
      <span class="kbw-brand-meta">{{ spaces.length }} 空间 · {{ kbs.length }} 库 · {{ totalDocs.toLocaleString() }} 文档</span>
    </div>

    <div class="kbw-seg">
      <button v-for="t in tabs" :key="t.key" :class="{ on: tab === t.key }" @click="switchTab(t.key)">
        {{ t.label }}<i v-if="tabBadges[t.key]">{{ tabBadges[t.key] }}</i>
      </button>
    </div>

    <span class="kbw-grow-gap"></span>

    <div class="kbw-page-acts">
      <AiContextBar kind="kb" :embedding="lockedEmbedding" @change="onCtxChange" />
      <button class="kbw-btn sm" :disabled="refreshing" title="刷新当前数据" @click="refreshAll">
        {{ refreshing ? '刷新中…' : '↻ 刷新' }}
      </button>
      <button class="kbw-btn sm primary" @click="openCreateKbModal()">＋ 新建知识库</button>
    </div>
  </header>

  <main class="kbw-main">
    <!-- ---------------- 0. 概览 ---------------- -->
    <section v-show="tab === 'overview'" class="kbw-pane">
      <div class="kbw-ov-cards">
        <div class="kbw-ovx dark" @click="switchTab('manage')">
          <span class="kbw-ovx-label">知识库运行总览</span>
          <b class="kbw-ovx-value">{{ kbs.length }}<em>个知识库</em></b>
          <span class="kbw-ovx-sub">就绪率 {{ ovReadyPct }}% · {{ ovReadyCount }} 个在线可用</span>
          <button v-if="ovErrorCount" class="kbw-ovx-alert" :title="ovErrorTitle" @click.stop="goManageError()">
            <span v-html="icons.alert"></span>{{ ovErrorCount }} 个索引异常 · 去处理 ›
          </button>
          <span v-else class="kbw-ovx-ok"><i class="kbw-dot live"></i>全部知识库运行正常</span>
        </div>

        <div class="kbw-ovx" @click="switchTab('assets')">
          <span class="kbw-ovx-label">知识资产规模</span>
          <b class="kbw-ovx-value">{{ totalDocs.toLocaleString() }}<em>篇文档</em></b>
          <span class="kbw-ovx-sub">{{ spaces.length }} 个知识空间 · {{ totalPaths }} 条目录路径</span>
          <span class="kbw-ovx-delta">近 7 日新增 +{{ docWeeklyNew }} 篇</span>
        </div>

        <div class="kbw-ovx" @click="switchTab('manage')">
          <span class="kbw-ovx-label">向量分块与存储分布</span>
          <b class="kbw-ovx-value">{{ totalChunks.toLocaleString() }}<em>块</em></b>
          <span class="kbw-ovx-sub">{{ fmtSize(totalBytes) }} · PG {{ ovStorage[0].pct }}% / ES {{ ovStorage[1].pct }}%</span>
          <span class="kbw-ovx-delta">平均 {{ avgChunks }} 块/篇</span>
        </div>

        <div class="kbw-ovx" @click="switchTab('query')">
          <span class="kbw-ovx-label">近 7 日检索调用</span>
          <b class="kbw-ovx-value">{{ ovWeekQueries.toLocaleString() }}<em>次</em></b>
          <span class="kbw-ovx-sub">支持 RRF 混合召回 + Rerank 精排</span>
          <span class="kbw-ovx-delta">{{ ovMom ? ovMom.text : '实时命中统计已开启' }}</span>
        </div>
      </div>

      <div class="kbw-ov2">
        <div class="kbw-card kbw-ov2-trend">
          <div class="kbw-card-h kbw-ov-trend-h">
            <span>活动趋势</span>
            <div class="kbw-ov-tabs">
              <button v-for="d in ovLineDefs" :key="d.key" :class="{ on: ovMetric === d.key }"
                      @click="ovMetric = d.key">
                <i :style="{ background: d.color }"></i>{{ d.label }}
              </button>
            </div>
            <span class="kbw-grow-gap"></span>
            <div class="kbw-ov-range">
              <button :class="{ on: ovRange === 7 }" @click="ovRange = 7">7 天</button>
              <button :class="{ on: ovRange === 30 }" @click="ovRange = 30">30 天</button>
            </div>
          </div>
          <div class="kbw-ov-trend-sum">
            <b>{{ ovSummary.main }}</b>
            <span>{{ ovDef.unit }}</span>
            <i>{{ ovSummary.sub }}</i>
            <span v-if="ovMom" class="kbw-ov-mom" :class="ovMom.cls">{{ ovMom.text }}</span>
          </div>
          <div class="kbw-chart">
            <div class="kbw-chart-y">
              <span v-for="t in ovYTicks" :key="t">{{ t.toLocaleString() }}</span>
            </div>
            <div class="kbw-chart-plot" @mousemove="ovHoverAt" @mouseleave="ovHover = -1">
              <div class="kbw-chart-grid"><i></i><i></i><i></i></div>
              <div class="kbw-chart-avg" :style="{ top: ovSeries.avgY + '%' }"><span>日均</span></div>
              <div v-if="ovHover >= 0 && ovTrend[ovHover]" class="kbw-chart-guide" :style="{ left: ovSeries.xs[ovHover] + '%' }"></div>
              <svg class="kbw-chart-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                <defs>
                  <linearGradient id="kbwAreaFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" :stop-color="ovDef.color" stop-opacity=".16"></stop>
                    <stop offset="100%" :stop-color="ovDef.color" stop-opacity="0"></stop>
                  </linearGradient>
                </defs>
                <polygon v-if="ovSeries.area" :points="ovSeries.area" fill="url(#kbwAreaFill)"></polygon>
                <polyline v-for="(seg, si) in ovSeries.segments" :key="si" :points="seg" fill="none" :stroke="ovDef.color" stroke-width="2"
                          vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke-linecap="round"></polyline>
              </svg>
              <div v-if="ovTrend.length <= 14" class="kbw-chart-dots">
                <i v-for="d in ovDots" :key="d.i"
                   :class="{ on: ovHover === d.i }"
                   :style="{ left: d.x + '%', top: d.y + '%', borderColor: ovDef.color }"></i>
              </div>
              <i v-if="ovHover >= 0 && ovTrend.length > 14 && ovSeries.ys[ovHover] !== null" class="kbw-chart-anchor"
                 :style="{ left: ovSeries.xs[ovHover] + '%', top: ovSeries.ys[ovHover] + '%', borderColor: ovDef.color }"></i>
              <div v-if="ovHover >= 0 && ovTrend[ovHover]" class="kbw-chart-tip"
                   :style="{ left: ovSeries.xs[ovHover] + '%', transform: ovTipShift(ovHover) }">
                <b>{{ ovTrend[ovHover].label }}</b>
                <div>
                  <i :style="{ background: ovDef.color }"></i>
                  <span>{{ ovDef.label }}</span>
                  <em>{{ ovFmtNum(ovSeries.values[ovHover]) }}<small v-if="ovSeries.values[ovHover] !== null">{{ ovDef.unit }}</small></em>
                </div>
              </div>
            </div>
            <div class="kbw-chart-x">
              <span v-for="(d, i) in ovXLabels" :key="i" v-show="d.show">{{ d.label }}</span>
            </div>
          </div>
        </div>

        <div class="kbw-card kbw-ov2-kb">
          <div class="kbw-card-h">
            <span>知识库类型与规模排行</span><i>Top 6</i>
            <span class="kbw-grow-gap"></span>
            <button class="kbw-link" @click="switchTab('manage')">管理全部</button>
          </div>
          <div class="kbw-type-inline">
            <div v-for="t in ovTypeDist" :key="t.key" class="kbw-type-inline-row is-link"
                 @click="goManageFilter({ type: t.key })">
              <i :style="{ background: t.color }"></i>
              <span>{{ t.name }}</span>
              <b>{{ t.count }}</b>
            </div>
          </div>
          <div class="kbw-type-bar kbw-type-bar-sm">
            <span v-for="t in ovTypeDist" :key="t.key"
                  :style="{ width: t.pct + '%', background: t.color }"></span>
          </div>
          <div class="kbw-ov-rank">
            <div v-if="!ovTopKbs.length" class="kbw-empty">暂无知识库，点击右上角「新建知识库」开始</div>
            <div v-for="(k, i) in ovTopKbs" :key="k.id" class="kbw-ov-rank-row is-link"
                 :title="`点击进入「${k.name}」管理`" @click="openEditorByKb(k)">
              <span class="kbw-rank">{{ i + 1 }}</span>
              <i class="kbw-dot" :class="k.status" :title="k.statusText"></i>
              <span class="kbw-ov-rank-name">{{ k.name }}</span>
              <span class="kbw-badge mini" :class="k.typeClass">{{ k.shortType }}</span>
              <span class="kbw-ov-rank-track"><i :style="{ width: Math.round(k.docs / ovTopMax * 100) + '%' }"></i></span>
              <b>{{ k.docs }} 篇</b>
              <em>{{ k.chunks.toLocaleString() }} 块</em>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ---------------- 1. 资产管理 ---------------- -->
    <section v-show="tab === 'assets'" class="kbw-pane kbw-pane-fill">
      <div class="kbw-assets">
        <div class="kbw-assets-left">
          <div class="kbw-card kbw-col-nav">
            <div class="kbw-space-switch">
              <span class="kbw-space-ava" :style="{ background: currentSpace.color + '16', color: currentSpace.color }">
                {{ (currentSpace.name || '空').slice(0, 1) }}
              </span>
              <div class="kbw-space-switch-main">
                <select class="kbw-space-select" :value="String(spaceId)" @change="selectSpace(Number($event.target.value))">
                  <option v-for="s in spaces" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
                </select>
                <i>{{ spaceAssetDocs.length }} 篇文档 · {{ currentPaths.length }} 条路径</i>
              </div>
              <button class="kbw-icon-btn" title="编辑当前空间" @click="askEditSpace()" v-html="icons.pen"></button>
              <button class="kbw-icon-btn" title="新建空间" @click="askCreateSpace()" v-html="icons.plus"></button>
            </div>

            <div class="kbw-card-h kbw-tree-head">
              <span>目录路径</span><i>{{ currentPaths.length }}</i>
              <span class="kbw-grow-gap"></span>
              <button class="kbw-icon-btn" :class="{ on: pathSearchOpen }" title="搜索路径"
                      @click="togglePathSearch" v-html="icons.query"></button>
              <button class="kbw-btn sm" @click="askCreatePath()">新建</button>
            </div>
            <div v-if="pathSearchOpen" class="kbw-tree-search">
              <input v-model="pathQ" class="kbw-input sm" placeholder="搜索路径名称" />
              <button v-if="pathQ" class="kbw-chip-x" title="清空" @click="pathQ = ''">×</button>
            </div>

            <div ref="pathListRef" class="kbw-path-list" @scroll.passive="updateListHints">
              <div v-if="!visiblePaths.length" class="kbw-tree-empty">没有匹配的路径</div>
              <button v-for="p in visiblePaths" :key="p.id" class="kbw-path-row"
                      :class="{ active: p.id === pathId }" :style="{ paddingLeft: 6 + (p.depth || 0) * 14 + 'px' }"
                      @click="selectPath(p.id)">
                <span class="kbw-path-caret" :class="{ open: !collapsedPaths.includes(p.id) }"
                      @click.stop="hasChildren(p) && togglePath(p.id)"
                      v-html="hasChildren(p) ? (collapsedPaths.includes(p.id) ? icons.caretRight : icons.caretDown) : ''"></span>
                <span class="kbw-path-ico" v-html="icons.folder"></span>
                <b class="kbw-path-name">{{ p.name }}</b>
                <span class="kbw-path-count">{{ countDocsForPath(p) }}</span>
                <span class="kbw-path-add" title="在此路径下新建子目录" @click.stop="askCreatePath(p)" v-html="icons.plus"></span>
              </button>
            </div>
            <div v-show="pathMore" class="kbw-list-fade"></div>
          </div>
        </div>

        <div class="kbw-card kbw-col-detail">
          <div class="kbw-detail-head">
            <div class="kbw-detail-title">
              <span class="kbw-detail-crumb">
                <span>{{ currentSpace.name }}</span>
                <template v-for="anc in pathTrail.slice(0, -1)" :key="anc.id">
                  <span class="kbw-crumb-sep">/</span>
                  <b class="kbw-crumb-link" @click="selectPath(anc.id)">{{ anc.name }}</b>
                </template>
              </span>
              <div class="kbw-title-line">
                <b>{{ currentPath.name }}</b>
                <span class="kbw-title-meta">
                  {{ assetDocs.length }} 篇 · 所属空间共 {{ spaceKbs.length }} 个知识库 · 更新于 {{ currentPath.updated || '今日' }}
                </span>
              </div>
            </div>
            <button class="kbw-btn sm ghost danger" v-if="spaces.length > 1" title="删除当前空空间" @click="askDeleteSpace">删除空间</button>
            <button class="kbw-icon-btn" title="路径操作" @click.stop="togglePathMenu($event)" v-html="icons.more"></button>
          </div>

          <div class="kbw-detail-links">
            <span class="kbw-links-t">路径关联知识库</span>
            <button v-for="n in (currentPath.links || [])" :key="n" class="kbw-kb-pill"
                    :class="{ active: assetKb === n }"
                    @click="assetKb = (assetKb === n ? '' : n)">
              <span v-html="icons.manage"></span>{{ n }}
              <i class="kbw-pill-x" title="解除挂接" @click.stop="unlinkKb(n)">×</i>
            </button>
            <button class="kbw-kb-pill add" @click.stop="toggleKbLinkMenu($event)">＋ 关联知识库</button>
          </div>

          <!-- 工具栏：右侧在选中文档时平滑切换为批量操作条，表头不再折行跳动 -->
          <div class="kbw-toolbar kbw-detail-bar">
            <div class="kbw-seg sm">
              <button v-for="s in assetStatusDefs" :key="s.value" :class="{ on: assetStatus === s.value }"
                      @click="assetStatus = s.value">{{ s.label }}</button>
            </div>
            <input v-model="assetQ" class="kbw-input" placeholder="搜索文档名称或标签…" />
            <select v-model="assetKb" class="kbw-select sm">
              <option value="">全部归属知识库</option>
              <option v-for="k in spaceKbs" :key="k.id" :value="k.name">{{ k.name }}</option>
            </select>
            <select v-model="assetType" class="kbw-select sm">
              <option value="">全部格式</option>
              <option>PDF</option>
              <option>Word</option>
              <option>Markdown</option>
              <option>Excel</option>
              <option>其他</option>
            </select>

            <span class="kbw-grow-gap"></span>

            <template v-if="selectedDocIds.length">
              <div class="kbw-batch-bar">
                <span class="kbw-batch-n">已选 {{ selectedDocIds.length }} 篇</span>
                <button class="kbw-btn sm" @click="askDeliver(selectedDocIds)">同步至其他库</button>
                <button class="kbw-btn sm" @click="askMove(selectedDocIds)">移动路径</button>
                <button class="kbw-btn sm danger" @click="askDeleteDocs(selectedDocIds)">批量删除</button>
                <button class="kbw-link" @click="selectedDocIds = []">取消</button>
              </div>
            </template>
            <template v-else>
              <button class="kbw-btn sm primary" @click="openUploadModal()">↑ 上传并入库</button>
            </template>
            <input ref="fileInputRef" type="file" multiple hidden @change="onPickFiles" />
          </div>

          <div class="kbw-table-wrap" :class="{ 'is-drag': dragActive }"
               @dragover.prevent="onDragOver" @dragenter.prevent="onDragEnter"
               @dragleave.prevent="onDragLeave" @drop.prevent="onDropFiles">
            <table class="kbw-table kbw-doc-table">
              <thead>
                <tr>
                  <th class="w-check"><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th>
                  <th>文档名称</th>
                  <th class="num th-sort" @click="toggleAssetSort('chunks')">
                    分块 <i v-if="assetSort.key === 'chunks'">{{ assetSort.dir === 'asc' ? '↑' : '↓' }}</i>
                  </th>
                  <th class="num th-sort" @click="toggleAssetSort('bytes')">
                    大小 <i v-if="assetSort.key === 'bytes'">{{ assetSort.dir === 'asc' ? '↑' : '↓' }}</i>
                  </th>
                  <th>所属知识库</th>
                  <th>状态</th>
                  <th class="w-act">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="assetsLoading">
                  <td colspan="7" class="kbw-loading">正在加载空间资产…</td>
                </tr>
                <tr v-else-if="!assetDocs.length">
                  <td colspan="7">
                    <div class="kbw-empty kbw-empty-drop" @click="openUploadModal()">
                      当前路径暂无匹配文档
                      <span class="kbw-empty-hint">点击「上传并入库」或直接将 PDF / Excel / MD / TXT 拖拽到此处上传</span>
                    </div>
                  </td>
                </tr>
                <tr v-else v-for="d in assetDocs" :key="d.id" :class="{ 'is-sel': selectedDocIds.includes(d.id) }">
                  <td class="w-check">
                    <input type="checkbox" :checked="selectedDocIds.includes(d.id)" @change="toggleDoc(d.id)" />
                  </td>
                  <td>
                    <div class="kbw-doc-cell">
                      <span class="kbw-file">{{ d.ext }}</span>
                      <span class="kbw-doc-name">
                        <b>{{ d.name }}</b>
                        <i>{{ d.folder ? `/${d.folder} · ` : '' }}{{ d.sens || '内部' }} · {{ d.updated }}</i>
                      </span>
                    </div>
                  </td>
                  <td class="num">{{ d.chunks || '0' }}</td>
                  <td class="num">{{ d.size }}</td>
                  <td>
                    <span class="kbw-badge blue is-link" @click="goManageKb(d.kbName)">{{ d.kbName || '—' }}</span>
                  </td>
                  <td>
                    <span class="kbw-badge" :class="docStatusClass(d.statusLabel)">{{ d.statusLabel }}</span>
                  </td>
                  <td class="w-act">
                    <button class="kbw-link" @click="previewAssetDoc(d)">原文</button>
                    <button class="kbw-link" @click="openChunks(d)">分块</button>
                    <button class="kbw-more" title="更多操作" @click.stop="toggleDocMenu($event, d)" v-html="icons.more"></button>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="dragActive" class="kbw-drop">
              <b>松开鼠标即可上传并切分入库</b>
              <span>自动解析 PDF / Excel / CSV / Markdown / HTML / JSON / TXT</span>
            </div>
          </div>

          <div class="kbw-detail-foot">
            空间共 {{ spaceAssetDocs.length }} 篇文档 · 当前筛选展示 {{ assetDocs.length }} 篇
            <span v-if="assetSort.key" class="kbw-foot-sort">
              · 按{{ assetSort.key === 'chunks' ? '分块数' : '大小' }}{{ assetSort.dir === 'asc' ? '升序' : '降序' }}
            </span>
          </div>
        </div>
      </div>
    </section>

    <!-- ---------------- 2. 知识库管理列表 ---------------- -->
    <section v-show="tab === 'manage' && !editorOpen" class="kbw-pane">
      <div class="kbw-card kbw-grow kbw-flow">
        <div class="kbw-flow-head">
          <b>知识库列表</b><i>共 {{ filteredKbs.length }} 个</i>
          <span class="kbw-grow-gap"></span>
          <button class="kbw-btn sm" @click="legalIngestOpen = true">📚 官方法规入库</button>
          <button class="kbw-btn sm" @click="exportKbList">导出清单</button>
          <button class="kbw-btn sm primary" @click="openCreateKbModal()">＋ 新建知识库</button>
        </div>

        <div class="kbw-toolbar">
          <select v-model.number="kbSpaceFilter" class="kbw-select sm">
            <option :value="0">全部空间</option>
            <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
          </select>

          <div class="kbw-seg sm">
            <button v-for="t in kbTypeDefs" :key="t.value" :class="{ on: kbType === t.value }"
                    @click="kbType = t.value">{{ t.label }}</button>
          </div>

          <select v-model="kbStore" class="kbw-select sm">
            <option value="">全部存储</option>
            <option value="PostgreSQL">PostgreSQL</option>
            <option value="Elasticsearch">Elasticsearch</option>
          </select>

          <select v-model="kbStatus" class="kbw-select sm">
            <option value="">全部状态</option>
            <option value="ready">在线就绪</option>
            <option value="error">连接异常</option>
          </select>

          <input v-model="kbQ" class="kbw-input" placeholder="搜索知识库名称 / 描述" />

          <span v-for="c in kbFilterChips" :key="c.key" class="kbw-chip mini kbw-filter-chip">
            {{ c.label }}
            <button class="kbw-chip-x" @click="c.clear()">×</button>
          </span>
          <button v-if="kbFilterChips.length > 1" class="kbw-filter-clear" @click="clearKbFilters">清空筛选</button>
        </div>

        <div class="kbw-table-wrap">
          <table class="kbw-table">
            <thead>
              <tr>
                <th class="w-name">知识库名称与描述</th>
                <th>所属空间</th>
                <th>知识库类型</th>
                <th>存储与检索模型</th>
                <th class="num">规模</th>
                <th>状态 / 向量</th>
                <th class="w-act-wide">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="k in pagedKbs" :key="k.id">
                <td class="w-name">
                  <div class="kbw-kb-name is-link" @click="openEditorByKb(k)">{{ k.name }}</div>
                  <div class="kbw-kb-desc">{{ k.desc || '暂无描述' }}</div>
                </td>
                <td class="kbw-muted">{{ k.space || '默认空间' }}</td>
                <td>
                  <span class="kbw-badge" :class="k.typeClass">{{ k.type }}</span>
                </td>
                <td class="kbw-mono">
                  {{ k.store }} · {{ k.model }}
                  <span v-if="k.reranker" class="kbw-faint"> + {{ k.reranker }}</span>
                </td>
                <td class="num">
                  <template v-if="k.typeKey === 'golden_answer'">
                    {{ k.answerCount || k.docs }} 条问答
                  </template>
                  <template v-else>
                    {{ k.docs }} 篇 / {{ k.chunks.toLocaleString() }} 块
                  </template>
                </td>
                <td>
                  <div class="kbw-status-col">
                    <span class="kbw-status" :class="k.status">
                      <i class="kbw-dot"></i>{{ k.statusText }}
                    </span>
                    <button v-if="k.dbType === 'pg' && k.chunks > 0" class="kbw-vec-pill"
                            :disabled="vecBusyId === k.id"
                            title="一键增量生成/补齐 pgvector 1024 维向量"
                            @click="vectorizeKb(k)">
                      {{ vecBusyId === k.id ? '生成中…' : '⚡ 补齐向量' }}
                    </button>
                  </div>
                </td>
                <td class="w-act-wide">
                  <button class="kbw-link" @click="openEditorByKb(k)">
                    {{ k.typeKey === 'golden_answer' ? '问答管理' : '文档分块' }}
                  </button>
                  <button class="kbw-link" @click="goQueryKb(k)">检索</button>
                  <button class="kbw-link" @click="govDrawerKb = k">治理</button>
                  <button class="kbw-link" @click="openEditKbModal(k)">编辑</button>
                  <button class="kbw-link danger" @click="askDeleteKb(k)">删除</button>
                </td>
              </tr>
              <tr v-if="!filteredKbs.length">
                <td colspan="7" class="kbw-empty">没有匹配的知识库，可调整筛选条件或点击「新建知识库」</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="kbw-pager">
          <span>共 {{ filteredKbs.length }} 个知识库</span>
          <span class="kbw-grow-gap"></span>
          <button class="kbw-btn sm ghost" :disabled="kbPage <= 1" @click="kbPage--">上一页</button>
          <span class="kbw-page-no">{{ kbPage }} / {{ kbPageCount }}</span>
          <button class="kbw-btn sm ghost" :disabled="kbPage >= kbPageCount" @click="kbPage++">下一页</button>
        </div>
      </div>
    </section>

    <!-- ---------------- 3. 知识编辑与黄金问答工作台（下钻视图） ---------------- -->
    <section v-show="tab === 'manage' && editorOpen" class="kbw-pane">
      <div class="kbw-editor-bar">
        <button class="kbw-back" @click="editorOpen = false">← 返回列表</button>
        <select class="kbw-select sm" :value="editKbId" @change="switchEditorKb(Number($event.target.value))">
          <option v-for="k in kbs" :key="k.id" :value="k.id">{{ k.name }}（{{ k.shortType }}）</option>
        </select>
        <span v-if="editingKb" class="kbw-badge" :class="editingKb.typeClass">{{ editingKb.type }}</span>
        <span class="kbw-editor-crumb" v-if="editingKb && editingKb.typeKey !== 'golden_answer' && currentEditDoc">
          / {{ currentEditDoc.name }}
        </span>
        <span class="kbw-grow-gap"></span>
        <button v-if="editingKb" class="kbw-btn sm" @click="govDrawerKb = editingKb">📊 版本与命中</button>
        <button v-if="editingKb" class="kbw-btn sm" @click="openEditKbModal(editingKb)">⚙ 库类型与配置</button>
        <template v-if="editingKb && editingKb.typeKey !== 'golden_answer'">
          <button v-if="editingKb.dbType === 'pg'" class="kbw-btn sm" :disabled="vecBusyId === editingKb.id"
                  @click="vectorizeKb(editingKb)">
            {{ vecBusyId === editingKb.id ? '向量化中…' : '⚡ 整库补齐向量' }}
          </button>
          <button class="kbw-btn sm" :disabled="!currentEditDoc" @click="reparseCurrentDoc">重新切分当前文档</button>
          <button class="kbw-btn sm primary" @click="openUploadModal(editingKb.id)">↑ 上传文档</button>
        </template>
      </div>

      <!-- 3A. 黄金答案库专属管理面板 -->
      <KbGoldenPanel v-if="editingKb && editingKb.typeKey === 'golden_answer'"
                     :kb-id="editingKb.id"
                     @toast="toast"
                     @changed="loadOverviewAndKbs" />

      <!-- 3B. 文件知识库 / 文档知识库：左文档树 + 右分块/原文双模编辑 -->
      <div v-else class="kbw-editor">
        <div class="kbw-card kbw-edit-tree">
          <div class="kbw-card-h">
            <span>库内文档</span><i>{{ editDocs.length }}</i>
            <span class="kbw-grow-gap"></span>
            <button class="kbw-icon-btn" title="上传文档" @click="openUploadModal(editKbId)" v-html="icons.plus"></button>
          </div>
          <div class="kbw-edit-kb">
            <input v-model="editDocQ" class="kbw-input sm full-w" placeholder="筛选文档…" />
          </div>
          <div class="kbw-tree">
            <div v-if="editDocsLoading" class="kbw-tree-empty">加载文档中…</div>
            <div v-else-if="!filteredEditDocs.length" class="kbw-tree-empty">暂无文档，点击右上角上传</div>
            <button v-for="d in filteredEditDocs" :key="d.id" class="kbw-tree-row"
                    :class="{ active: d.id === editDocId }" @click="selectEditDoc(d.id)">
              <span class="kbw-tree-caret" v-html="icons.doc"></span>
              <span class="kbw-tree-name" :title="d.name">{{ d.name }}</span>
              <span class="kbw-tree-count">{{ d.chunks }}</span>
            </button>
          </div>
        </div>

        <div class="kbw-card kbw-edit-main">
          <div class="kbw-edit-head" v-if="currentEditDoc">
            <div>
              <b>{{ currentEditDoc.name }}</b>
              <span class="kbw-muted">
                {{ currentEditDoc.chunks }} 个分块 · {{ fmtSize(currentEditDoc.size || 0) }} · {{ (currentEditDoc.created_at || '').slice(0, 16) }}
              </span>
            </div>
            <div class="kbw-edit-head-acts">
              <span class="kbw-status" :class="currentEditDoc.status === 'off' ? 'parsing' : 'ready'">
                <i class="kbw-dot"></i>{{ currentEditDoc.status === 'off' ? '已停用' : '已索引' }}
              </span>
              <button class="kbw-btn sm" @click="toggleCurrentDocStatus">
                {{ currentEditDoc.status === 'off' ? '启用文档' : '停用文档' }}
              </button>
              <button class="kbw-btn sm" :class="{ on: propsOpen }" @click="openDocPropsDrawer">⚙ 切分与元数据</button>
              <button class="kbw-btn sm danger" @click="deleteCurrentEditDoc">删除文档</button>
            </div>
          </div>

          <div class="kbw-chunkbar">
            <button type="button" class="kbw-view-tab" :class="{ active: chunkViewMode === 'chunks' }"
                    @click="chunkViewMode = 'chunks'">分块视图</button>
            <button type="button" class="kbw-view-tab" :class="{ active: chunkViewMode === 'raw' }"
                    @click="chunkViewMode = 'raw'">原文对照</button>
            <input v-model="chunkSearchQ" class="kbw-input sm" style="width: 170px" placeholder="检索分块内容或标签…" />
            <select v-model="chunkFilter" class="kbw-select sm" @change="loadEditChunks">
              <option value="all">全部分块</option>
              <option value="indexed">启用中</option>
              <option value="qa">含问答</option>
              <option value="hit">有命中</option>
            </select>
            <span class="kbw-grow-gap"></span>
            <span class="kbw-faint">共 {{ displayedChunks.length }} 块 · 支持正文编辑与单块重向量化</span>
          </div>

          <div v-if="editChunksLoading" class="kbw-loading">正在加载分块明细…</div>
          <div v-else-if="!currentEditDoc" class="kbw-empty tall">请先在左侧选择或上传一篇文档</div>
          <div v-else-if="!displayedChunks.length" class="kbw-empty tall">没有匹配的分块内容</div>

          <!-- 原文对照视图 -->
          <div v-else-if="chunkViewMode === 'raw'" class="kbw-raw-view">
            <div v-for="c in displayedChunks" :key="c.id" class="kbw-raw-para" @click="chunkViewMode = 'chunks'; chunkIdx = c.idx">
              <span class="kbw-raw-badge">#{{ c.idx + 1 }}</span>
              <span>{{ c.content }}</span>
            </div>
          </div>

          <!-- 分块卡片视图 -->
          <div v-else class="kbw-chunk-list">
            <div v-for="c in displayedChunks" :key="c.id" class="kbw-chunk"
                 :class="{ active: c.idx === chunkIdx, off: c.status === 'off' }"
                 @click="chunkIdx = c.idx">
              <div class="kbw-chunk-side">
                <span class="kbw-chunk-idx">#{{ c.idx + 1 }}</span>
                <span class="kbw-chunk-score">{{ (c.content || '').length }} 字</span>
                <span v-if="c.hitCount" class="kbw-chunk-hit">命中 {{ c.hitCount }}</span>
                <span v-if="c.status === 'off'" class="kbw-badge warn">已停用</span>
              </div>
              <div class="kbw-chunk-body">
                <div class="kbw-chunk-title">{{ c.name || `分块 #${c.idx + 1}` }}</div>
                <p>{{ c.content }}</p>
                <div v-if="c.qa && (c.qa.q || c.qa.a)" class="kbw-chunk-qa">
                  <div v-if="c.qa.q"><b>Q：</b>{{ c.qa.q }}</div>
                  <div v-if="c.qa.a"><b>A：</b>{{ c.qa.a }}</div>
                </div>
                <div v-if="c.tags && c.tags.length" class="kbw-chunk-tags">
                  <span v-for="t in c.tags" :key="t" class="kbw-tag">{{ t }}</span>
                </div>
              </div>
              <div class="kbw-chunk-acts" @click.stop>
                <button class="kbw-icon-btn" title="编辑分块正文与问答" @click="openChunkEditModal(c)" v-html="icons.pen"></button>
                <button class="kbw-icon-btn" title="重新生成向量" @click="revectorizeSingleChunk(c)" v-html="icons.vector"></button>
                <button class="kbw-icon-btn" :class="{ on: c.status === 'off' }"
                        :title="c.status === 'off' ? '启用该分块' : '停用该分块'"
                        @click="toggleChunkOff(c)" v-html="icons.off"></button>
                <button class="kbw-icon-btn danger" title="彻底删除该分块" @click="askRemoveChunk(c)" v-html="icons.trash"></button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 切分与文档元数据抽屉 -->
      <div v-if="propsOpen" class="kbw-drawer-mask" @click="propsOpen = false"></div>
      <aside v-if="propsOpen" class="kbw-drawer">
        <div class="kbw-drawer-head">
          <b>切分参数与文档元数据</b>
          <button class="kbw-drawer-x" @click="propsOpen = false">×</button>
        </div>
        <div class="kbw-drawer-body">
          <div class="kbw-prop">
            <label>知识库切分方式</label>
            <select class="kbw-select" v-model="docPropsForm.mode">
              <option value="paragraph">按段落优先</option>
              <option value="sentence">按句子边界</option>
              <option value="fixed">固定字符长度</option>
            </select>
          </div>
          <div class="kbw-prop">
            <label>分块长度 <b>{{ docPropsForm.size }} 字符</b></label>
            <input type="range" min="120" max="2000" step="40" v-model.number="docPropsForm.size" />
          </div>
          <div class="kbw-prop">
            <label>重叠长度 <b>{{ docPropsForm.overlap }} 字符</b></label>
            <input type="range" min="0" max="300" step="10" v-model.number="docPropsForm.overlap" />
          </div>
          <div class="kbw-sub-h">当前文档元数据</div>
          <div class="kbw-prop">
            <label>归属目录路径</label>
            <input class="kbw-input" v-model="docPropsForm.folder" placeholder="如：产品手册/版本说明" />
          </div>
          <div class="kbw-prop">
            <label>密级</label>
            <select class="kbw-select" v-model="docPropsForm.sens">
              <option>公开</option>
              <option>内部</option>
              <option>受限</option>
            </select>
          </div>
          <div class="kbw-prop">
            <label>负责人</label>
            <input class="kbw-input" v-model="docPropsForm.owner" placeholder="负责人姓名或团队" />
          </div>
          <div class="kbw-prop">
            <label>文档标签</label>
            <div class="kbw-tag-edit">
              <span v-for="t in docPropsForm.tags" :key="t" class="kbw-tag">{{ t }}<i @click="removeDocTag(t)">×</i></span>
              <input v-model="tagDraft" class="kbw-tag-input" placeholder="+ 回车添加" @keydown.enter.prevent="addDocTag" />
            </div>
          </div>
        </div>
        <div class="kbw-drawer-foot">
          <button class="kbw-btn sm" @click="propsOpen = false">取消</button>
          <button class="kbw-btn sm primary" :disabled="propsSaving" @click="saveDocProps">
            {{ propsSaving ? '保存中…' : '保存并应用' }}
          </button>
        </div>
      </aside>
    </section>

    <!-- ---------------- 4. 检索与评估 ---------------- -->
    <section v-show="tab === 'query'" class="kbw-pane">
      <div class="kbw-subbar">
        <div class="kbw-seg sm">
          <button :class="{ on: querySub === 'search' }" @click="querySub = 'search'">检索与问答</button>
          <button :class="{ on: querySub === 'eval' }" @click="querySub = 'eval'; loadEvalData()">质量评估集</button>
        </div>
        <span class="kbw-grow-gap"></span>
        <template v-if="querySub === 'search'">
          <button class="kbw-btn sm" :disabled="!query.q.trim()" @click="openSaveEvalCaseModal">＋ 保存为评估用例</button>
        </template>
        <template v-else>
          <button class="kbw-btn sm" @click="openEvalSetModal(null)">＋ 新建评估集</button>
          <button class="kbw-btn sm primary" :disabled="!evalSets.length || evalRunning" @click="runSelectedOrFirstEval">
            {{ evalRunning ? '评估运行中…' : '▶ 运行最新评估集' }}
          </button>
        </template>
      </div>

      <!-- 4A. 检索与问答（搜索引擎式界面 + 右侧进度阶段） -->
      <template v-if="querySub === 'search'">
        <!-- 首屏：居中大搜索框 -->
        <div v-if="!searchStarted" class="kbw-se-hero">
          <div class="kbw-se-brand">
            <span class="kbw-se-mark" v-html="icons.query"></span>
            <h2>知识库检索</h2>
            <p>{{ spaces.length }} 个知识空间 · {{ kbs.length }} 个知识库 · 混合检索 + Rerank 精排 + AI 综述</p>
          </div>

          <div class="kbw-se-box">
            <span class="kbw-se-box-ico" v-html="icons.query"></span>
            <input v-model="query.q" class="kbw-se-input" placeholder="输入你的问题，回车开始检索…"
                   @keydown.enter="runQuery()" />
            <button class="kbw-se-go" :disabled="queryBusy || !query.q.trim()" @click="runQuery()">
              {{ queryBusy ? '检索中…' : '检索' }}
            </button>
          </div>

          <div class="kbw-se-scope">
            <select v-model.number="query.spaceId" class="kbw-select sm" @change="query.kbId = 0">
              <option :value="0">全部空间</option>
              <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
            <select v-model.number="query.kbId" class="kbw-select sm">
              <option :value="0">全部知识库</option>
              <option v-for="k in querySelectableKbs" :key="k.id" :value="k.id">{{ k.name }}（{{ k.shortType }}）</option>
            </select>
            <select v-model.number="query.topK" class="kbw-select sm" title="本次检索返回的分块条数">
              <option :value="5">检索条数 Top 5</option>
              <option :value="10">Top 10</option>
              <option :value="20">Top 20</option>
              <option :value="50">Top 50</option>
              <option :value="100">Top 100</option>
              <option :value="200">Top 200</option>
            </select>
            <span class="kbw-se-scope-sep"></span>
            <div class="kbw-seg sm">
              <button v-for="m in searchModeDefs" :key="m.value" :class="{ on: query.mode === m.value }"
                      @click="query.mode = m.value">{{ m.short }}</button>
            </div>
          </div>

          <div class="kbw-se-tips">
            <span>试试</span>
            <button v-for="t in queryExamples" :key="t" @click="runExampleQuery(t)">{{ t }}</button>
          </div>
        </div>

        <!-- 结果页 -->
        <div v-else class="kbw-se">
          <div class="kbw-se-top">
            <div class="kbw-se-box sm">
              <span class="kbw-se-box-ico" v-html="icons.query"></span>
              <input v-model="query.q" class="kbw-se-input" placeholder="继续检索…" @keydown.enter="runQuery()" />
              <button class="kbw-se-go" :disabled="queryBusy || !query.q.trim()" @click="runQuery()">
                {{ queryBusy ? '…' : '检索' }}
              </button>
            </div>
            <button class="kbw-se-home" title="返回检索首页" @click="searchStarted = false">首页</button>
          </div>

          <div class="kbw-se-stat">
            <template v-if="queryBusy">正在检索「{{ query.q.trim() }}」…</template>
            <template v-else>
              找到 <b>{{ results.length }}</b> 条相关分块
              <span v-if="queryLatency"> · 检索耗时 {{ queryLatency }} ms</span>
              <span v-if="backend"> · 链路 {{ backend }}</span>
              <span v-if="query.q.trim()"> · 关键词「{{ query.q.trim() }}」</span>
            </template>
          </div>

          <!-- 降级或大模型未选提示条（告别静默黑盒） -->
          <div v-if="degradeNotice" class="kbw-degrade-bar">
            <b>检索链路提示：</b>{{ degradeNotice }}
          </div>

          <div class="kbw-se-body">
            <main class="kbw-se-main">
              <!-- AI 概览 -->
              <div v-if="answer || answerError" class="kbw-se-ai">
                <div class="kbw-se-ai-head">
                  <span class="kbw-se-ai-badge" v-html="icons.spark"></span>
                  <b>AI 概览</b>
                  <span class="kbw-chip mini">{{ activeLlmLabel }}</span>
                  <span class="kbw-grow-gap"></span>
                  <span class="kbw-se-ai-hint">基于召回分块生成，请核对引用</span>
                </div>
                <p v-if="answerError" class="kbw-ans-warn">{{ answerError }}</p>
                <p v-else class="kbw-ans-txt">{{ answer }}</p>
                <div v-if="results.length" class="kbw-cites">
                  <div v-for="(c, i) in results.slice(0, 5)" :key="i" class="kbw-cite is-link"
                       :class="{ on: activeCite === i }" @click="activeCite = i">
                    <span class="kbw-cite-no">[{{ i + 1 }}]</span>
                    <span class="kbw-cite-name">{{ c.kbName ? `${c.kbName} / ` : '' }}{{ c.title }} · {{ c.chunk }}</span>
                  </div>
                </div>
              </div>

              <div v-if="queryBusy" class="kbw-se-skel">
                <div v-for="n in 3" :key="n" class="kbw-se-skel-item">
                  <span class="l1"></span><span class="l2"></span><span class="l3"></span>
                </div>
              </div>
              <div v-else-if="queryError" class="kbw-se-none is-error">
                <b>检索失败</b>
                <span>{{ queryError }}</span>
              </div>
              <div v-else-if="!results.length" class="kbw-se-none">
                <b>未找到匹配的分块</b>
                <span>可以换个问法、切换检索策略，或在右侧把「最低相关度」调低后重新检索</span>
              </div>
              <article v-else v-for="(h, i) in results" :key="i" class="kbw-se-res"
                       :class="{ on: activeCite === i }" @click="activeCite = i">
                <div class="kbw-se-res-src">
                  <span class="kbw-se-fav">{{ (h.kbName || 'K').slice(0, 1) }}</span>
                  <span class="kbw-se-res-kb">{{ h.kbName || '知识库' }}</span>
                  <span class="kbw-se-res-sep">›</span>
                  <span>{{ h.chunk }}</span>
                </div>
                <h3 class="kbw-se-res-title">{{ h.title }}</h3>
                <p class="kbw-se-res-text">{{ h.text }}</p>
                <div class="kbw-se-res-foot">
                  <span class="kbw-se-score">相关度 {{ h.score }}</span>
                  <span v-if="h.rerankScore !== undefined && h.rerankScore !== null" class="kbw-se-mini">
                    精排 {{ fmtScore(h.rerankScore) }}
                  </span>
                  <span v-if="h.vecScore !== undefined && h.vecScore !== null" class="kbw-se-mini">
                    向量 {{ fmtScore(h.vecScore) }}
                  </span>
                  <span v-if="h.meta" class="kbw-se-mini">{{ h.meta }}</span>
                  <span class="kbw-grow-gap"></span>
                  <button class="kbw-link" @click.stop="openHitPreview(h)">查看原文</button>
                  <button v-if="h.kbId && h.docId" class="kbw-link" @click.stop="jumpToChunkEditor(h)">定位编辑</button>
                </div>
              </article>
            </main>

            <aside class="kbw-se-side">
              <!-- 检索进度与阶段 -->
              <div class="kbw-se-side-card kbw-prog">
                <div class="kbw-prog-head">
                  <span class="kbw-se-side-h">检索进度</span>
                  <span class="kbw-prog-chip" :class="searchPhase">{{ searchPhaseText }}</span>
                </div>
                <div class="kbw-prog-bar">
                  <i :class="searchPhase" :style="{ width: searchPct + '%' }"></i>
                </div>
                <div class="kbw-prog-meta">
                  <b>{{ searchPct }}%</b>
                  <span>{{ progressTimeText }}</span>
                </div>
                <ul class="kbw-steps">
                  <li v-for="s in searchStages" :key="s.key" :class="s.state">
                    <span class="kbw-step-logo" v-html="icons[s.icon]"></span>
                    <div class="kbw-step-main">
                      <b>{{ s.label }}</b>
                      <small>{{ s.hint }}</small>
                    </div>
                    <span class="kbw-step-flag"><i></i>{{ stageStateText[s.state] }}</span>
                  </li>
                </ul>
              </div>

              <div class="kbw-se-side-card">
                <div class="kbw-se-side-h">检索范围</div>
                <div class="kbw-se-side-row">
                  <span>知识空间</span>
                  <select v-model.number="query.spaceId" class="kbw-select sm" @change="query.kbId = 0; rerunIfSearched()">
                    <option :value="0">全部空间</option>
                    <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
                  </select>
                </div>
                <div class="kbw-se-side-row">
                  <span>知识库</span>
                  <select v-model.number="query.kbId" class="kbw-select sm" @change="rerunIfSearched()">
                    <option :value="0">全部知识库</option>
                    <option v-for="k in querySelectableKbs" :key="k.id" :value="k.id">{{ k.name }}</option>
                  </select>
                </div>
              </div>

              <div class="kbw-se-side-card">
                <div class="kbw-se-side-h">检索策略</div>
                <button v-for="m in searchModeDefs" :key="m.value" class="kbw-se-radio"
                        :class="{ on: query.mode === m.value }"
                        @click="query.mode = m.value; rerunIfSearched()">
                  <i></i>{{ m.label }}
                </button>
              </div>

              <div class="kbw-se-side-card">
                <div class="kbw-se-side-h">结果处理</div>
                <label class="kbw-check" title="调用 38104 bge-reranker-v2-m3 进行 Cross-Encoder 精排">
                  <input type="checkbox" v-model="query.rerank" @change="rerunIfSearched()" />Rerank 精排
                </label>
                <label class="kbw-check" title="调用顶栏所选大模型基于召回片段生成带引用编号的综述">
                  <input type="checkbox" v-model="aiAnswer" @change="rerunIfSearched()" />AI 综述作答
                </label>
                <div class="kbw-se-side-row">
                  <span>最低相关度</span>
                  <select v-model.number="query.threshold" class="kbw-select sm" @change="rerunIfSearched()">
                    <option :value="0">不限</option>
                    <option :value="0.25">0.25 宽松</option>
                    <option :value="0.4">0.40 推荐</option>
                    <option :value="0.55">0.55 严格</option>
                  </select>
                </div>
                <div class="kbw-se-side-row">
                  <span>召回数量</span>
                  <select v-model.number="query.topK" class="kbw-select sm" @change="rerunIfSearched()">
                    <option :value="5">Top 5</option>
                    <option :value="10">Top 10</option>
                    <option :value="20">Top 20</option>
                    <option :value="50">Top 50</option>
                    <option :value="100">Top 100</option>
                    <option :value="200">Top 200</option>
                  </select>
                </div>
              </div>
            </aside>
          </div>
        </div>
      </template>

      <!-- 4B. 评估集与历次运行记录 -->
      <template v-else>
        <div class="kbw-stats">
          <div v-for="s in evalStatsCards" :key="s.label" class="kbw-stat">
            <div class="kbw-stat-top">
              <span class="kbw-stat-label">{{ s.label }}</span>
              <span class="kbw-stat-ico" :class="s.tone" v-html="icons[s.icon]"></span>
            </div>
            <b class="kbw-stat-value">{{ s.value }}</b>
            <span class="kbw-stat-sub" :class="s.tone">{{ s.sub }}</span>
          </div>
        </div>

        <div class="kbw-card kbw-grow">
          <div class="kbw-card-h">
            <span>评估集列表</span><i>{{ evalSets.length }}</i>
            <span class="kbw-grow-gap"></span>
            <span class="kbw-faint">点击评估集可查看逐题命中明细或编辑测试用例</span>
          </div>
          <div class="kbw-table-wrap">
            <table class="kbw-table">
              <thead>
                <tr>
                  <th class="w-name">评估集名称</th>
                  <th>目标知识库</th>
                  <th>检索模式</th>
                  <th class="num">用例数</th>
                  <th>最近运行时间</th>
                  <th>命中通过率 (Hit@K)</th>
                  <th>MRR</th>
                  <th class="w-act-wide">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!evalSets.length">
                  <td colspan="8" class="kbw-empty">暂无评估集，可点击右上角「新建评估集」或在检索页将问题保存为评估用例</td>
                </tr>
                <tr v-for="e in evalSets" :key="e.id" class="is-link" @click="openEvalDrawer(e)">
                  <td class="w-name"><b>{{ e.name }}</b></td>
                  <td class="kbw-muted">{{ e.kbName || '全部知识库' }}</td>
                  <td><span class="kbw-badge soft">{{ e.mode || 'hybrid' }}</span></td>
                  <td class="num">{{ e.caseCount }}</td>
                  <td class="kbw-muted">{{ e.lastRunAt }}</td>
                  <td>
                    <div class="kbw-progress">
                      <span class="kbw-progress-bar" :style="{ width: (e.passRate || 0) + '%' }"></span>
                      <b>{{ e.passRate || 0 }}%</b>
                    </div>
                  </td>
                  <td class="kbw-mono">{{ e.mrr || '—' }}</td>
                  <td class="w-act-wide" @click.stop>
                    <button class="kbw-link" :disabled="evalRunningId === e.id" @click="runEvalSet(e)">
                      {{ evalRunningId === e.id ? '运行中…' : '运行' }}
                    </button>
                    <button class="kbw-link" @click="openEvalSetModal(e)">编辑</button>
                    <button class="kbw-link" @click="openEvalDrawer(e)">明细</button>
                    <button class="kbw-link danger" @click="removeEvalSet(e)">删除</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- 评估明细抽屉 -->
        <div v-if="evalDetail" class="kbw-drawer-mask" @click="evalDetail = null"></div>
        <aside v-if="evalDetail" class="kbw-drawer wide">
          <div class="kbw-drawer-head">
            <b>{{ evalDetail.name }} · 评估明细</b>
            <button class="kbw-drawer-x" @click="evalDetail = null">×</button>
          </div>
          <div class="kbw-drawer-body">
            <div class="kbw-drawer-sec">
              <div class="kbw-sub-h">概览指标（{{ evalDetail.kbName }} · Top {{ evalDetail.topK || 5 }}）</div>
              <div class="kbw-eval-mini-row">
                <div><span>通过率</span><b>{{ evalDetail.passRate || 0 }}%</b></div>
                <div><span>MRR</span><b>{{ evalDetail.mrr || 0 }}</b></div>
                <div><span>用例总数</span><b>{{ evalDetail.caseCount }}</b></div>
              </div>
            </div>
            <div class="kbw-drawer-sec">
              <div class="kbw-sub-h">逐题检索命中记录</div>
              <div v-if="!evalRunQuestions.length" class="kbw-empty">尚未运行，点击下方「立即运行评估」生成逐题报告</div>
              <div v-for="(q, i) in evalRunQuestions" :key="i" class="kbw-q-row">
                <i :class="q.hit ? 'ok' : 'miss'">{{ q.hit ? '✓' : '✕' }}</i>
                <div class="kbw-q-main">
                  <b>{{ q.q }}</b>
                  <small v-if="q.expect">期望包含：{{ q.expect }} · {{ q.rank ? `第 ${q.rank} 位命中` : '未命中' }} · {{ q.latencyMs }}ms</small>
                </div>
                <em>{{ q.score }}</em>
              </div>
            </div>
          </div>
          <div class="kbw-drawer-foot">
            <button class="kbw-btn sm" @click="evalDetail = null">关闭</button>
            <button class="kbw-btn sm primary" :disabled="evalRunningId === evalDetail.id" @click="runEvalSet(evalDetail)">
              {{ evalRunningId === evalDetail.id ? '运行中…' : '立即运行评估' }}
            </button>
          </div>
        </aside>
      </template>
    </section>
  </main>

  <!-- ================= 新建 / 编辑知识库结构化配置弹窗 ================= -->
  <KbConfigModal
    :visible="kbConfigModal.visible"
    :mode="kbConfigModal.mode"
    :initial="kbConfigModal.initial"
    :spaces="spaces"
    :default-space-id="spaceId"
    :options="kbMetaOptions"
    @close="kbConfigModal.visible = false"
    @saved="onSaveKbConfig"
  />

  <!-- ================= 单库版本快照、命中治理与官方法规抓取入库 ================= -->
  <KbGovernanceDrawer
    :gov-kb="govDrawerKb"
    :legal-open="legalIngestOpen"
    @close-gov="govDrawerKb = null"
    @close-legal="legalIngestOpen = false"
    @open-doc="({ kb, docId }) => { govDrawerKb = null; openEditorByKb(kb, docId, 0) }"
    @toast="toast"
    @ingested="loadOverviewAndKbs"
  />

  <!-- ================= 上传文档并试切分预览弹窗 ================= -->
  <div v-if="uploadModal" class="kbw-modal-mask" @click.self="uploadModal = null">
    <div class="kbw-modal wide">
      <div class="kbw-modal-head">
        <b>上传文档入库</b>
        <button class="kbw-drawer-x" @click="uploadModal = null">×</button>
      </div>
      <div class="kbw-grid2">
        <div class="kbw-field">
          <label>目标知识库</label>
          <select v-model.number="uploadModal.kbId" class="kbw-select">
            <option v-for="k in kbs" :key="k.id" :value="k.id">{{ k.name }}（{{ k.space }}）</option>
          </select>
        </div>
        <div class="kbw-field">
          <label>目录路径（选填）</label>
          <input v-model="uploadModal.folder" class="kbw-input" placeholder="如：产品手册/常见问题" />
        </div>
      </div>

      <div class="kbw-upload-pick" @click="triggerModalFileInput">
        <input ref="modalFileInput" type="file" multiple hidden @change="onModalFilesPicked" />
        <b v-if="!uploadModal.files.length">点击选择本地文件（支持多选 PDF / Excel / CSV / MD / HTML / JSON / TXT）</b>
        <b v-else>已选择 {{ uploadModal.files.length }} 个文件：{{ uploadModal.files.map(f => f.name).join('、') }}</b>
        <span>上传后自动按知识库规则解析切分，PG 存储自动异步构建 1024 维向量索引</span>
      </div>

      <div v-if="!uploadModal.files.length" class="kbw-field">
        <label>或直接粘贴文本内容入库</label>
        <input v-model="uploadModal.docName" class="kbw-input" placeholder="文档标题（粘贴文本时必填）" style="margin-bottom: 6px" />
        <textarea v-model="uploadModal.text" class="kbw-textarea" rows="4" placeholder="粘贴规章条款或文档正文…"></textarea>
      </div>

      <!-- 试切分预览区 -->
      <div v-if="uploadModal.preview" class="kbw-preview-box">
        <div class="kbw-preview-head">
          试切分结果：共 <b>{{ uploadModal.preview.chunk_count }}</b> 块（平均 {{ uploadModal.preview.avg_chars }} 字/块，解析引擎：{{ uploadModal.preview.parse_type }}）
        </div>
        <div class="kbw-preview-list">
          <div v-for="p in uploadModal.preview.preview" :key="p.idx" class="kbw-preview-item">
            <b>#{{ p.idx + 1 }}（{{ p.chars }}字）</b> {{ p.content }}
          </div>
        </div>
      </div>

      <div class="kbw-modal-acts">
        <button class="kbw-btn sm" :disabled="uploadBusy" @click="previewUploadSplit">试切分预览</button>
        <span class="kbw-grow-gap"></span>
        <button class="kbw-btn sm" :disabled="uploadBusy" @click="uploadModal = null">取消</button>
        <button class="kbw-btn sm primary" :disabled="uploadBusy" @click="confirmUploadModal">
          {{ uploadBusy ? '正在解析入库…' : '确认上传入库' }}
        </button>
      </div>
    </div>
  </div>

  <!-- ================= 单分块编辑弹窗（标题 + 正文 + QA + 标签） ================= -->
  <div v-if="chunkEditModal" class="kbw-modal-mask" @click.self="chunkEditModal = null">
    <div class="kbw-modal wide">
      <div class="kbw-modal-head">
        <b>编辑分块 #{{ chunkEditModal.idx + 1 }}</b>
        <button class="kbw-drawer-x" @click="chunkEditModal = null">×</button>
      </div>
      <div class="kbw-field">
        <label>分块标题</label>
        <input v-model="chunkEditModal.name" class="kbw-input" />
      </div>
      <div class="kbw-field">
        <label>分块正文（修改后将同步更新索引并自动重算向量）</label>
        <textarea v-model="chunkEditModal.content" class="kbw-textarea" rows="5"></textarea>
      </div>
      <div class="kbw-grid2">
        <div class="kbw-field">
          <label>关联衍生问题（Q，选填）</label>
          <input v-model="chunkEditModal.q" class="kbw-input" placeholder="用于增强问题向量召回" />
        </div>
        <div class="kbw-field">
          <label>标签（逗号分隔）</label>
          <input v-model="chunkEditModal.tagsStr" class="kbw-input" placeholder="如：法规, 资本充足率" />
        </div>
      </div>
      <div class="kbw-field">
        <label>关联标准答案摘要（A，选填）</label>
        <textarea v-model="chunkEditModal.a" class="kbw-textarea" rows="2"></textarea>
      </div>
      <div class="kbw-modal-acts">
        <button class="kbw-btn sm" @click="chunkEditModal = null">取消</button>
        <button class="kbw-btn sm primary" :disabled="chunkSaving" @click="saveChunkEdit">
          {{ chunkSaving ? '保存并更新向量…' : '保存修改' }}
        </button>
      </div>
    </div>
  </div>

  <!-- ================= 新建 / 编辑评估集弹窗 ================= -->
  <div v-if="evalSetModal" class="kbw-modal-mask" @click.self="evalSetModal = null">
    <div class="kbw-modal wide">
      <div class="kbw-modal-head">
        <b>{{ evalSetModal.id ? '编辑评估集' : '新建评估集' }}</b>
        <button class="kbw-drawer-x" @click="evalSetModal = null">×</button>
      </div>
      <div class="kbw-grid2">
        <div class="kbw-field">
          <label>评估集名称</label>
          <input v-model="evalSetModal.name" class="kbw-input" placeholder="如：金融法规回归基线" />
        </div>
        <div class="kbw-field">
          <label>目标知识库</label>
          <select v-model.number="evalSetModal.kbId" class="kbw-select">
            <option :value="0">全部知识库</option>
            <option v-for="k in kbs" :key="k.id" :value="k.id">{{ k.name }}</option>
          </select>
        </div>
      </div>
      <div class="kbw-field">
        <label>评估用例（每行一条，格式：问题 :: 期望命中关键词，多个关键词用 | 分隔）</label>
        <textarea v-model="evalSetModal.rawCases" class="kbw-textarea mono" rows="7"
                  placeholder="财务公司设立由谁许可？ :: 行政长官|金融管理局&#10;商业银行资本充足率要求 :: 资本充足"></textarea>
      </div>
      <div class="kbw-modal-acts">
        <button class="kbw-btn sm" @click="evalSetModal = null">取消</button>
        <button class="kbw-btn sm primary" @click="saveEvalSetModal">保存评估集</button>
      </div>
    </div>
  </div>

  <!-- ================= 原文预览侧滑抽屉 ================= -->
  <div v-if="previewDrawer" class="kbw-drawer-mask" @click="previewDrawer = null"></div>
  <aside v-if="previewDrawer" class="kbw-drawer wide">
    <div class="kbw-drawer-head">
      <b>{{ previewDrawer.title }}</b>
      <button class="kbw-drawer-x" @click="previewDrawer = null">×</button>
    </div>
    <div class="kbw-drawer-body kbw-preview-drawer-body">
      <div v-if="previewDrawer.loading" class="kbw-loading">正在读取原文分块…</div>
      <div v-else-if="!previewDrawer.chunks.length" class="kbw-empty">暂无分块正文</div>
      <div v-else v-for="c in previewDrawer.chunks" :key="c.idx" class="kbw-raw-para"
           :class="{ highlight: c.idx === previewDrawer.highlightIdx }">
        <span class="kbw-raw-badge">#{{ c.idx + 1 }}</span>
        <span>{{ c.content }}</span>
      </div>
    </div>
    <div class="kbw-drawer-foot">
      <button class="kbw-btn sm" @click="previewDrawer = null">关闭</button>
      <button v-if="previewDrawer.kbId && previewDrawer.docId" class="kbw-btn sm primary"
              @click="jumpToChunkEditor({ kbId: previewDrawer.kbId, docId: previewDrawer.docId, idx: previewDrawer.highlightIdx }); previewDrawer = null">
        在分块工作台中编辑
      </button>
    </div>
  </aside>

  <!-- ================= 轻量通用输入/选择/确认弹框 ================= -->
  <div v-if="dialog" class="kbw-modal-mask" @click.self="closeDialog">
    <div class="kbw-modal">
      <b>{{ dialog.title }}</b>
      <p v-if="dialog.hint" class="kbw-modal-hint">{{ dialog.hint }}</p>
      <input v-if="dialog.kind === 'input'" ref="dialogInput" v-model="dialog.value" class="kbw-input"
             :placeholder="dialog.placeholder" @keyup.enter="confirmDialog" />
      <input v-if="dialog.extraPlaceholder" v-model="dialog.extraValue" class="kbw-input"
             :placeholder="dialog.extraPlaceholder" @keyup.enter="confirmDialog" />
      <select v-if="dialog.kind === 'select'" v-model="dialog.value" class="kbw-select">
        <option v-for="o in dialog.options" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <div class="kbw-modal-acts">
        <button class="kbw-btn sm" @click="closeDialog">取消</button>
        <button class="kbw-btn sm" :class="dialog.danger ? 'danger' : 'primary'" @click="confirmDialog">确定</button>
      </div>
    </div>
  </div>

  <transition name="kbw-fade">
    <div v-if="tip" class="kbw-tip">{{ tip }}</div>
  </transition>

  <!-- 浮动操作菜单 -->
  <div v-if="docMenu" class="kbw-doc-menu" :style="{ left: docMenu.x + 'px', top: docMenu.y + 'px' }" @click.stop>
    <b>{{ docMenu.doc.name }}</b>
    <button @click="docMenuAction('move')">移动到路径</button>
    <button @click="docMenuAction('deliver')">同步至其他知识库</button>
    <button @click="docMenuAction('reparse')">重新切分索引</button>
    <button class="danger" @click="docMenuAction('delete')">删除文档</button>
  </div>

  <div v-if="kbLinkMenu" class="kbw-link-menu" :style="{ left: kbLinkMenu.x + 'px', top: kbLinkMenu.y + 'px' }" @click.stop>
    <b>关联知识库至当前路径</b>
    <button v-for="k in linkableKbs" :key="k.id" @click="linkKb(k.name)">{{ k.name }}</button>
    <span v-if="!linkableKbs.length" class="kbw-link-empty">空间内知识库已全部关联</span>
  </div>

  <div v-if="pathMenu" class="kbw-doc-menu" :style="{ left: pathMenu.x + 'px', top: pathMenu.y + 'px' }" @click.stop>
    <b>{{ currentPath.name }}</b>
    <button @click="pathMenuAction('rename')">重命名路径</button>
    <button @click="pathMenuAction('create')">新建子目录</button>
    <button class="danger" @click="pathMenuAction('delete')">删除路径</button>
  </div>
</div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, watch, onBeforeUnmount } from 'vue'
import AiContextBar from '../components/AiContextBar.vue'
import KbConfigModal from '../components/KbConfigModal.vue'
import KbGoldenPanel from '../components/KbGoldenPanel.vue'
import KbGovernanceDrawer from '../components/KbGovernanceDrawer.vue'
import { currentLlm } from '../utils/aiContext'
import {
  kbOptions, kbOverview, kbSpaces, kbSpaceCreate, kbSpaceUpdate, kbSpaceDelete,
  kbSpaceAssets, kbSpaceFolders, kbList, kbCreate, kbUpdate, kbDelete,
  kbDocList, kbDocUpload, kbDocPreview, kbDocDelete, kbDocStatus, kbDocReparse, kbDocMetadata,
  kbDocsDeliver, kbChunkListExt, kbChunkUpdate, kbChunkStatus, kbChunkRevectorize, kbChunkDelete,
  kbVectorize, kbQueryUnified,
  ragEvalSets, ragEvalSetCreate, ragEvalSetUpdate, ragEvalSetDelete,
  ragEvaluate, ragEvalHistory, ragEvalDetail
} from '../api'

/* ================= 顶部页签与全局状态 ================= */
const tabs = [
  { key: 'overview', label: '概览' },
  { key: 'assets', label: '资产管理' },
  { key: 'manage', label: '知识库' },
  { key: 'query', label: '检索与评估' }
]
const tab = ref('overview')
const editorOpen = ref(false)
const refreshing = ref(false)
const kbMetaOptions = ref({})
const activeLlm = ref(currentLlm() || '')

function onCtxChange(payload) {
  if (payload && payload.llm !== undefined) activeLlm.value = payload.llm
  else activeLlm.value = currentLlm() || ''
}
const activeLlmLabel = computed(() => activeLlm.value || currentLlm() || '未选择大模型')
const lockedEmbedding = computed(() => {
  if (editorOpen.value && editingKb.value) return editingKb.value.model || ''
  if (tab.value === 'query' && query.value.kbId) {
    const found = kbs.value.find(x => x.id === query.value.kbId)
    return (found && found.model) || ''
  }
  return ''
})

function switchTab(key) {
  if (tab.value === key) { editorOpen.value = false; return }
  tab.value = key
  editorOpen.value = false
  propsOpen.value = false
  evalDetail.value = null
  closeDocMenu()
  if (key === 'assets' && spaceId.value) loadSpaceAssets(spaceId.value)
  if (key === 'query' && querySub.value === 'eval') loadEvalData()
  nextTick(() => {
    const main = document.querySelector('.kbw-main')
    if (main) main.scrollTop = 0
    updateListHints()
  })
}

/* ================= 轻提示 ================= */
const tip = ref('')
let tipTimer = null
function toast(msg) {
  tip.value = msg
  clearTimeout(tipTimer)
  tipTimer = setTimeout(() => { tip.value = '' }, 2600)
}
onBeforeUnmount(() => clearTimeout(tipTimer))

/* ================= 图标 ================= */
const icons = {
  manage: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="5" rx="1.5"/><rect x="3" y="15" width="18" height="5" rx="1.5"/><path d="M7 6.5h.01M7 17.5h.01"/></svg>',
  query: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4-4"/></svg>',
  folder: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2h9l5 5v15H6z"/><path d="M14 2v6h6M9 13h8M9 17h8"/></svg>',
  pen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
  vector: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8.2 7.5 10 16m6-8.5L14 16M8.5 6h7"/></svg>',
  off: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12h8"/></svg>',
  trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>',
  alert: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4 2.8 20h18.4z"/><path d="M12 10v4.5M12 17.5h.01"/></svg>',
  target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/></svg>',
  trend: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m3 16 5.5-5.5 4 4L21 6"/><path d="M15 6h6v6"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>',
  list: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6h12M9 12h12M9 18h12"/><path d="M4 6h.01M4 12h.01M4 18h.01"/></svg>',
  caretDown: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
  caretRight: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>',
  more: '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg>',
  plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5l1.8 4.7L18.5 10l-4.7 1.8L12 16.5l-1.8-4.7L5.5 10l4.7-1.8z"/><path d="M18 16.5l.9 2.1 2.1.9-2.1.9-.9 2.1-.9-2.1-2.1-.9 2.1-.9z"/></svg>',
  merge: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3v4a5 5 0 0 0 5 5h7"/><path d="M6 21v-4a5 5 0 0 1 5-5h2"/><path d="m15 9 3 3-3 3"/></svg>'
}

/* ================= 工具格式化函数 ================= */
const palette = ['#0052d9', '#0d9488', '#2563eb', '#d97706', '#7c3aed', '#0ea5e9', '#e34d59']
const fmtSize = n => {
  const b = Number(n || 0)
  if (b >= 1073741824) return `${(b / 1073741824).toFixed(2)} GB`
  if (b >= 1048576) return `${(b / 1048576).toFixed(1)} MB`
  if (b >= 1024) return `${Math.round(b / 1024)} KB`
  return `${b} B`
}
const fmtScore = v => {
  const num = Number(v)
  return Number.isFinite(num) ? num.toFixed(3) : '—'
}
const extOf = name => {
  const m = /\.([a-z0-9]+)$/i.exec(name || '')
  const map = { pdf: 'PDF', doc: 'DOC', docx: 'DOC', md: 'MD', markdown: 'MD', xls: 'XLS', xlsx: 'XLS', xlsm: 'XLS', csv: 'CSV', html: 'HTML', htm: 'HTML', json: 'JSON', txt: 'TXT' }
  return (m && map[m[1].toLowerCase()]) || 'DOC'
}
const docType = ext => ({ PDF: 'PDF', DOC: 'Word', MD: 'Markdown', XLS: 'Excel', CSV: 'Excel' }[ext] || '其他')

function mapKbRow(r) {
  const tk = r.kb_type || 'doc'
  const typeMeta = {
    file: { label: '文件知识库', short: '文件库', cls: 'blue' },
    golden_answer: { label: '黄金答案库', short: '黄金库', cls: 'gold' },
    doc: { label: '文档知识库', short: '文档库', cls: 'soft' },
    qa: { label: 'QA 问答库', short: 'QA库', cls: 'pink' },
    faq: { label: 'FAQ 知识库', short: 'FAQ', cls: 'pink' }
  }[tk] || { label: tk, short: tk, cls: 'soft' }
  const dbOk = r.dbOk !== false
  return {
    id: r.id,
    name: r.name,
    spaceId: r.space_id || 0,
    space: r.spaceName || '默认空间',
    desc: r.description || '',
    typeKey: tk,
    type: typeMeta.label,
    shortType: typeMeta.short,
    typeClass: typeMeta.cls,
    dbType: r.db_type || 'pg',
    store: r.db_type === 'es' ? 'Elasticsearch' : 'PostgreSQL',
    docs: Number(r.docCount || 0),
    chunks: Number(r.chunkCount || 0),
    answerCount: Number(r.answerCount || 0),
    bytes: Number(r.totalBytes || 0),
    model: r.embedding_model || 'bge-m3',
    reranker: r.reranker_model || '',
    status: dbOk ? 'ready' : 'error',
    statusText: dbOk ? '在线就绪' : '存储异常',
    updated: (r.created_at || '').slice(0, 16),
    raw: r
  }
}

/* ================= 核心业务数据状态 ================= */
const spaces = ref([])
const kbs = ref([])
const ovRawTrend = ref([])
const totalBytesServer = ref(0)

async function loadOverviewAndKbs() {
  try {
    const [optRes, ovRes] = await Promise.all([
      kbOptions().catch(() => null),
      kbOverview(30).catch(() => null)
    ])
    if (optRes) kbMetaOptions.value = optRes
    if (ovRes) {
      spaces.value = (ovRes.spaces || []).map((s, idx) => ({
        id: s.id,
        name: s.name,
        desc: s.description || '',
        kbCount: s.kbCount || 0,
        color: palette[idx % palette.length],
        foldersJson: s.folders_json || ''
      }))
      kbs.value = (ovRes.kbs || []).map(mapKbRow)
      totalBytesServer.value = Number(ovRes.totalBytes || 0)
      ovRawTrend.value = ovRes.trend || []
    } else {
      const [spList, kbRows] = await Promise.all([kbSpaces(), kbList(0)])
      spaces.value = (spList || []).map((s, idx) => ({
        id: s.id,
        name: s.name,
        desc: s.description || '',
        kbCount: s.kbCount || 0,
        color: palette[idx % palette.length]
      }))
      kbs.value = (kbRows || []).map(mapKbRow)
    }
    if (spaces.value.length && !spaces.value.some(s => s.id === spaceId.value)) {
      spaceId.value = spaces.value[0].id
    }
  } catch (e) {
    toast((e && e.message) || '连接知识库后端失败，请确认 38126 服务已启动')
  }
}

async function refreshAll() {
  refreshing.value = true
  try {
    await loadOverviewAndKbs()
    if (tab.value === 'assets' && spaceId.value) await loadSpaceAssets(spaceId.value)
    if (editorOpen.value && editKbId.value) await loadEditDocs(editKbId.value)
    if (tab.value === 'query' && querySub.value === 'eval') await loadEvalData()
    toast('数据已刷新')
  } finally {
    refreshing.value = false
  }
}

/* ================= 0. 概览计算指标 ================= */
const totalDocs = computed(() => kbs.value.reduce((n, k) => n + k.docs, 0))
const totalChunks = computed(() => kbs.value.reduce((n, k) => n + k.chunks, 0))
const totalBytes = computed(() => totalBytesServer.value || kbs.value.reduce((n, k) => n + (k.bytes || 0), 0))
const avgChunks = computed(() => (totalDocs.value ? (totalChunks.value / totalDocs.value).toFixed(1) : '0.0'))

const ovDayLabel = offset => {
  const d = new Date()
  d.setDate(d.getDate() - offset)
  return `${d.getMonth() + 1}/${d.getDate()}`
}
const ovLineDefs = [
  { key: 'queries', label: '检索次数', unit: '次', color: '#0052d9' },
  { key: 'hitRate', label: '检索命中率', unit: '%', color: '#2ba471', pct: true },
  { key: 'hitCount', label: '检索命中条数', unit: '条', color: '#e37318' },
  { key: 'docs', label: '新增文档', unit: '篇', color: '#2563eb' },
  { key: 'chunks', label: '新增分块', unit: '块', color: '#0d9488' }
]
const ovAll = computed(() => {
  if (ovRawTrend.value && ovRawTrend.value.length) {
    return ovRawTrend.value.map(r => ({
      label: r.label,
      queries: Number(r.queries || 0),
      hitRate: (r.hitRate === null || r.hitRate === undefined) ? null : Number(r.hitRate),
      hitCount: Number(r.hitCount || 0),
      docs: Number(r.docs || 0),
      chunks: Number(r.chunks || 0)
    }))
  }
  return Array.from({ length: 30 }, (_, i) => ({
    label: ovDayLabel(29 - i), queries: 0, hitRate: null, hitCount: 0, docs: 0, chunks: 0
  }))
})
const ovRange = ref(7)
const ovMetric = ref('queries')
const ovTrend = computed(() => ovAll.value.slice(-ovRange.value))
const ovDef = computed(() => ovLineDefs.find(d => d.key === ovMetric.value) || ovLineDefs[0])
const niceMax = v => {
  if (v <= 10) return Math.max(4, Math.ceil(v / 2) * 2)
  const p = Math.pow(10, Math.floor(Math.log10(v)))
  const candidates = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]
  return (candidates.find(c => v / p <= c) || 10) * p
}
const ovSeries = computed(() => {
  const pct = !!ovDef.value.pct
  const values = ovTrend.value.map(d => {
    const v = d[ovMetric.value]
    return (v === null || v === undefined || v === '') ? null : Number(v)
  })
  const nums = values.filter(v => v !== null)
  const maxVal = Math.max(...nums, 0)
  const max = pct ? 100 : niceMax(Math.max(maxVal, 1))
  const n = values.length || 1
  const xs = values.map((_, i) => n > 1 ? i / (n - 1) * 100 : 50)
  const ys = values.map(v => v === null ? null : 100 - v / max * 100)
  // 空值（如当天没有检索）断开折线，不做 0% 处理
  const segments = []
  let cur = []
  values.forEach((v, i) => {
    if (v === null) {
      if (cur.length) { segments.push(cur.join(' ')); cur = [] }
    } else {
      cur.push(`${xs[i].toFixed(2)},${ys[i].toFixed(2)}`)
    }
  })
  if (cur.length) segments.push(cur.join(' '))
  const sum = nums.reduce((a, b) => a + b, 0)
  const total = pct ? (nums.length ? sum / nums.length : 0) : sum
  return {
    values, max, maxVal, xs, ys, pct, segments,
    points: segments[0] || '',
    area: (!pct && segments.length === 1) ? `0,100 ${segments[0]} 100,100` : '',
    total,
    avgY: 100 - (total / max) * 100
  }
})
const ovFmtNum = v => (v === null || v === undefined) ? '—' : (ovSeries.value.pct ? Number(v).toFixed(1) : Number(v).toLocaleString())
const ovDots = computed(() => ovSeries.value.ys
  .map((y, i) => ({ i, x: ovSeries.value.xs[i], y, v: ovSeries.value.values[i] }))
  .filter(d => d.y !== null))
const ovSummary = computed(() => {
  const s = ovSeries.value
  const n = ovTrend.value.length || 1
  if (s.pct) {
    const days = s.values.filter(v => v !== null).length
    return { main: s.total.toFixed(1), sub: `平均 · 峰值 ${s.maxVal.toFixed(1)} ${ovDef.value.unit} · 有效 ${days} 天` }
  }
  return {
    main: s.total.toLocaleString(),
    sub: `合计 · 日均 ${Math.round(s.total / n).toLocaleString()} ${ovDef.value.unit} · 峰值 ${s.maxVal.toLocaleString()} ${ovDef.value.unit}`
  }
})
const ovYTicks = computed(() => ovSeries.value.pct ? [100, 50, 0] : [ovSeries.value.max, Math.round(ovSeries.value.max / 2), 0])
const ovXLabels = computed(() => {
  const n = ovTrend.value.length
  const step = n > 14 ? Math.ceil(n / 7) : 1
  return ovTrend.value.map((d, i) => ({ label: d.label, show: i % step === 0 || i === n - 1 }))
})
const ovHover = ref(-1)
watch([ovMetric, ovRange], () => { ovHover.value = -1 })
function ovHoverAt(e) {
  const el = e.currentTarget || e.target
  if (!el) return
  const rect = el.getBoundingClientRect()
  const n = ovTrend.value.length
  if (!n) return
  const ratio = rect.width ? (e.clientX - rect.left) / rect.width : 0
  ovHover.value = Math.max(0, Math.min(n - 1, Math.round(ratio * (n - 1))))
}
const ovTipShift = i =>
  i <= 0 ? 'translateX(4px)'
    : i >= ovTrend.value.length - 2 ? 'translateX(calc(-100% - 4px))'
      : 'translateX(-50%)'

const ovReadyCount = computed(() => kbs.value.filter(k => k.status === 'ready').length)
const ovErrorCount = computed(() => kbs.value.filter(k => k.status === 'error').length)
const ovErrorTitle = computed(() => ovErrorCount.value ? `${ovErrorCount.value} 个知识库连接异常` : '')
const ovReadyPct = computed(() => (kbs.value.length ? Math.round(ovReadyCount.value / kbs.value.length * 100) : 100))
const ovWeekQueries = computed(() => ovAll.value.slice(-7).reduce((n, d) => n + d.queries, 0))
const docWeeklyNew = computed(() => ovAll.value.slice(-7).reduce((n, d) => n + d.docs, 0))
const ovMom = computed(() => {
  const key = ovMetric.value
  const agg = arr => {
    const sum = arr.reduce((n, d) => n + (d[key] || 0), 0)
    return ovDef.value.pct ? (arr.length ? sum / arr.length : 0) : sum
  }
  const cur = agg(ovAll.value.slice(-7))
  const prev = agg(ovAll.value.slice(-14, -7))
  if (!prev) return null
  const pct = (cur - prev) / prev * 100
  const up = pct >= 0
  return { cls: up ? 'up' : 'down', text: `较前 7 天 ${up ? '↑' : '↓'} ${Math.abs(pct).toFixed(1)}%` }
})

const ovTypeDefs = [
  { key: 'file', name: '文件知识库', color: '#0052d9' },
  { key: 'golden_answer', name: '黄金答案库', color: '#d97706' },
  { key: 'doc', name: '文档与其他库', color: '#64748b' }
]
const ovTypeDist = computed(() => {
  const total = kbs.value.length || 1
  return ovTypeDefs.map(def => {
    const list = def.key === 'doc'
      ? kbs.value.filter(k => !['file', 'golden_answer'].includes(k.typeKey))
      : kbs.value.filter(k => k.typeKey === def.key)
    return { ...def, count: list.length, pct: Math.round(list.length / total * 1000) / 10 }
  })
})
const ovTopKbs = computed(() => [...kbs.value].sort((a, b) => (b.chunks || b.docs) - (a.chunks || a.docs)).slice(0, 6))
const ovTopMax = computed(() => Math.max(...ovTopKbs.value.map(k => k.docs), 1))
const ovStorage = computed(() => {
  const pg = kbs.value.filter(k => k.store === 'PostgreSQL').length
  const es = kbs.value.filter(k => k.store === 'Elasticsearch').length
  const tot = pg + es || 1
  const p1 = Math.round(pg / tot * 100)
  return [
    { name: 'PostgreSQL', count: pg, pct: p1 },
    { name: 'Elasticsearch', count: es, pct: 100 - p1 }
  ]
})

/* ================= 1. 资产管理（真实空间 + 持久路径树 + 跨库文档） ================= */
const spaceId = ref(0)
const currentPaths = ref([])
const pathId = ref('')
const spaceAssetDocs = ref([])
const assetsLoading = ref(false)
const assetQ = ref('')
const assetType = ref('')
const assetStatus = ref('')
const assetKb = ref('')
const assetSort = ref({ key: '', dir: 'desc' })
const assetStatusDefs = [
  { value: '', label: '全部' },
  { value: '已索引', label: '已索引' },
  { value: '已停用', label: '已停用' },
  { value: '异常', label: '异常' }
]
const selectedDocIds = ref([])
const collapsedPaths = ref([])
const pathQ = ref('')
const pathSearchOpen = ref(false)

const currentSpace = computed(() =>
  spaces.value.find(s => s.id === spaceId.value) || spaces.value[0] || { id: 0, name: '默认空间', color: '#0052d9' }
)
const spaceKbs = computed(() => kbs.value.filter(k => k.spaceId === spaceId.value))
const totalPaths = computed(() => Math.max(spaces.value.length, currentPaths.value.length))

function normalizeTreeDepth(list) {
  const map = new Map(list.map(p => [p.id, p]))
  return list.map(p => {
    let d = 0
    let cur = p
    const guard = new Set()
    while (cur && cur.parentId && map.has(cur.parentId) && !guard.has(cur.parentId)) {
      guard.add(cur.parentId)
      d++
      cur = map.get(cur.parentId)
    }
    // 计算完整目录 path（根节点 path 为空表示全部资产）
    const segs = []
    cur = p
    const g2 = new Set()
    while (cur && cur.parentId && map.has(cur.parentId) && !g2.has(cur.id)) {
      g2.add(cur.id)
      segs.unshift(cur.name)
      cur = map.get(cur.parentId)
    }
    return {
      ...p,
      parent: p.parentId || null,
      depth: d,
      path: p.parentId ? (p.path || segs.join('/')) : ''
    }
  })
}

async function loadSpaceAssets(sid) {
  if (!sid) return
  assetsLoading.value = true
  try {
    const r = await kbSpaceAssets(sid)
    const folders = normalizeTreeDepth((r && r.folders && r.folders.length) ? r.folders : [{
      id: `s${sid}-all`, parentId: null, name: '全部资产', path: '', owner: '系统', updated: '今日', links: []
    }])
    currentPaths.value = folders
    if (!folders.some(f => f.id === pathId.value)) {
      pathId.value = folders[0].id
    }
    spaceAssetDocs.value = ((r && r.list) || []).map(d => {
      const stMap = { ready: '已索引', parsing: '解析中', off: '已停用', error: '异常' }
      return {
        id: d.id,
        kbId: d.kbId,
        kbName: d.kbName,
        ext: extOf(d.name),
        name: d.name,
        chunks: Number(d.chunks || 0),
        bytes: Number(d.size || 0),
        size: fmtSize(d.size || 0),
        folder: d.folder || '',
        sens: d.sens || '内部',
        owner: d.owner || '系统',
        tags: d.tags || [],
        status: d.status || 'ready',
        statusLabel: stMap[d.status] || '已索引',
        updated: (d.createdAt || '').slice(0, 10) || '今日',
        metadata: d.metadata || {}
      }
    })
  } catch (e) {
    toast((e && e.message) || '加载空间资产失败')
  } finally {
    assetsLoading.value = false
    nextTick(updateListHints)
  }
}

async function persistSpaceFolders(nextFolders) {
  if (!spaceId.value) return
  const normalized = normalizeTreeDepth(nextFolders)
  currentPaths.value = normalized
  try {
    await kbSpaceFolders(spaceId.value, normalized)
  } catch (e) {
    toast((e && e.message) || '保存目录树失败')
  }
}

const currentPath = computed(() =>
  currentPaths.value.find(p => p.id === pathId.value) || currentPaths.value[0] || { id: '', name: '全部资产', path: '', links: [] }
)

function countDocsForPath(p) {
  if (!p || !p.parentId) return spaceAssetDocs.value.length
  const target = p.path || p.name
  return spaceAssetDocs.value.filter(d => d.folder === target || d.folder.startsWith(target + '/')).length
}

function togglePathSearch() {
  pathSearchOpen.value = !pathSearchOpen.value
  if (!pathSearchOpen.value) pathQ.value = ''
}
const hasChildren = p => currentPaths.value.some(c => c.parentId === p.id)
function togglePath(id) {
  const i = collapsedPaths.value.indexOf(id)
  if (i >= 0) collapsedPaths.value.splice(i, 1)
  else collapsedPaths.value.push(id)
}
const visiblePaths = computed(() => {
  const list = currentPaths.value
  const q = pathQ.value.trim().toLowerCase()
  if (q) {
    const hit = new Set()
    list.forEach(p => {
      if (!p.name.toLowerCase().includes(q)) return
      let cur = p
      while (cur) {
        hit.add(cur.id)
        cur = cur.parentId ? list.find(x => x.id === cur.parentId) : null
      }
    })
    return list.filter(p => hit.has(p.id))
  }
  const hidden = new Set(collapsedPaths.value)
  return list.filter(p => {
    let cur = p
    while (cur && cur.parentId) {
      if (hidden.has(cur.parentId)) return false
      cur = list.find(x => x.id === cur.parentId)
    }
    return true
  })
})
const pathTrail = computed(() => {
  const list = currentPaths.value
  const out = []
  let cur = currentPath.value
  const guard = new Set()
  while (cur && !guard.has(cur.id)) {
    guard.add(cur.id)
    out.unshift(cur)
    cur = cur.parentId ? list.find(p => p.id === cur.parentId) : null
  }
  return out
})

function resetAssetFilters() {
  assetQ.value = ''
  assetType.value = ''
  assetStatus.value = ''
  assetKb.value = ''
  selectedDocIds.value = []
}
async function selectSpace(id) {
  spaceId.value = id
  collapsedPaths.value = []
  resetAssetFilters()
  await loadSpaceAssets(id)
}
function selectPath(id) {
  pathId.value = id
  selectedDocIds.value = []
}

const docStatusClass = s =>
  s === '已索引' ? 'ok' : s === '解析中' ? 'warn' : s === '异常' ? 'danger' : 'soft'

const assetDocs = computed(() => {
  const p = currentPath.value
  const targetFolder = p && p.parentId ? (p.path || p.name) : ''
  const q = assetQ.value.trim().toLowerCase()
  let list = spaceAssetDocs.value.filter(d => {
    if (targetFolder && d.folder !== targetFolder && !d.folder.startsWith(targetFolder + '/')) return false
    if (q && !d.name.toLowerCase().includes(q) && !(d.tags || []).join(' ').toLowerCase().includes(q)) return false
    if (assetType.value && docType(d.ext) !== assetType.value) return false
    if (assetStatus.value && d.statusLabel !== assetStatus.value) return false
    if (assetKb.value && d.kbName !== assetKb.value) return false
    return true
  })
  const { key, dir } = assetSort.value
  if (key) {
    const mul = dir === 'asc' ? 1 : -1
    list = [...list].sort((a, b) => ((key === 'bytes' ? a.bytes - b.bytes : a.chunks - b.chunks)) * mul)
  }
  return list
})

function toggleAssetSort(key) {
  assetSort.value = { key, dir: assetSort.value.key === key && assetSort.value.dir === 'desc' ? 'asc' : 'desc' }
}
const allSelected = computed(() =>
  assetDocs.value.length > 0 && assetDocs.value.every(d => selectedDocIds.value.includes(d.id))
)
function toggleDoc(id) {
  const i = selectedDocIds.value.indexOf(id)
  if (i >= 0) selectedDocIds.value.splice(i, 1)
  else selectedDocIds.value.push(id)
}
function toggleAll() {
  selectedDocIds.value = allSelected.value ? [] : assetDocs.value.map(d => d.id)
}

/* 空间增删改与路径持久化操作 */
function askCreateSpace() {
  openDialog({
    title: '新建知识空间',
    placeholder: '空间名称，如：合规与法务空间',
    extraPlaceholder: '空间描述（选填）',
    apply: async (name, desc) => {
      try {
        const s = await kbSpaceCreate(name, desc || '')
        await loadOverviewAndKbs()
        await selectSpace(s.id)
        toast(`已创建知识空间「${name}」`)
      } catch (e) {
        toast((e && e.message) || '创建空间失败')
        return false
      }
    }
  })
}
function askEditSpace() {
  const sp = currentSpace.value
  if (!sp || !sp.id) return
  openDialog({
    title: '编辑知识空间',
    value: sp.name,
    extraValue: sp.desc || '',
    placeholder: '空间名称',
    extraPlaceholder: '空间描述（选填）',
    apply: async (name, desc) => {
      try {
        await kbSpaceUpdate(sp.id, name, desc || '')
        await loadOverviewAndKbs()
        toast('空间信息已更新')
      } catch (e) {
        toast((e && e.message) || '更新空间失败')
        return false
      }
    }
  })
}
function askDeleteSpace() {
  const sp = currentSpace.value
  if (!sp || !sp.id) return
  openDialog({
    title: '删除知识空间',
    kind: 'confirm',
    danger: true,
    hint: `确认删除空间「${sp.name}」？（若空间下仍有知识库，需先迁移或删除知识库）`,
    apply: async () => {
      try {
        await kbSpaceDelete(sp.id)
        await loadOverviewAndKbs()
        if (spaces.value.length) await selectSpace(spaces.value[0].id)
        toast('空间已删除')
      } catch (e) {
        toast((e && e.message) || '删除空间失败')
      }
    }
  })
}

let pathSeq = 1
function askCreatePath(parent = null) {
  const baseParent = parent || (currentPath.value && currentPath.value.id ? currentPath.value : currentPaths.value[0])
  openDialog({
    title: parent ? '新建子目录' : '新建目录路径',
    placeholder: '目录名称，如：监管细则',
    hint: baseParent ? `将创建在「${baseParent.name}」下并持久化保存` : '',
    apply: async name => {
      const pid = baseParent ? baseParent.id : (currentPaths.value[0] && currentPaths.value[0].id) || null
      if (currentPaths.value.some(x => x.name === name && (x.parentId || null) === pid)) {
        toast('同级已存在同名路径')
        return false
      }
      const nextId = `s${spaceId.value}-p${Date.now()}${pathSeq++}`
      const next = [...currentPaths.value, {
        id: nextId,
        parentId: pid,
        name,
        owner: '当前用户',
        updated: '刚刚',
        links: []
      }]
      await persistSpaceFolders(next)
      if (pid) collapsedPaths.value = collapsedPaths.value.filter(x => x !== pid)
      pathId.value = nextId
      toast(`已创建路径「${name}」`)
    }
  })
}
function askRenamePath() {
  const p = currentPath.value
  if (!p || !p.parentId) { toast('根目录「全部资产」不可重命名'); return }
  openDialog({
    title: '重命名路径',
    value: p.name,
    apply: async name => {
      const oldPath = p.path || p.name
      const next = currentPaths.value.map(item => item.id === p.id ? { ...item, name, path: '' } : item)
      await persistSpaceFolders(next)
      const updatedNode = currentPaths.value.find(item => item.id === p.id)
      const newPath = (updatedNode && updatedNode.path) || name
      // 同步更新该路径下文档的 folder 元数据
      for (const d of spaceAssetDocs.value) {
        if (d.folder === oldPath) {
          const meta = { ...(d.metadata || {}), folder: newPath }
          await kbDocMetadata(d.kbId, d.id, meta).catch(() => null)
        }
      }
      await loadSpaceAssets(spaceId.value)
      toast(`已重命名为「${name}」`)
    }
  })
}
function askDeletePath() {
  const p = currentPath.value
  if (!p || !p.parentId) { toast('根目录不可删除'); return }
  openDialog({
    title: '删除路径',
    kind: 'confirm',
    danger: true,
    hint: `将移除目录「${p.name}」（目录内已入库文档将保留在原知识库中，不会误删索引）。`,
    apply: async () => {
      const removeIds = new Set([p.id])
      let changed = true
      while (changed) {
        changed = false
        currentPaths.value.forEach(item => {
          if (item.parentId && removeIds.has(item.parentId) && !removeIds.has(item.id)) {
            removeIds.add(item.id)
            changed = true
          }
        })
      }
      const rest = currentPaths.value.filter(item => !removeIds.has(item.id))
      await persistSpaceFolders(rest)
      pathId.value = rest[0] ? rest[0].id : ''
      toast('目录路径已移除')
    }
  })
}

/* 关联知识库与跨库同步、移动、删除 */
const linkableKbs = computed(() =>
  spaceKbs.value.filter(k => !(currentPath.value.links || []).includes(k.name))
)
async function linkKb(name) {
  const next = currentPaths.value.map(p =>
    p.id === currentPath.value.id ? { ...p, links: [...new Set([...(p.links || []), name])] } : p
  )
  await persistSpaceFolders(next)
  kbLinkMenu.value = null
  toast(`已关联知识库「${name}」`)
}
async function unlinkKb(name) {
  const next = currentPaths.value.map(p =>
    p.id === currentPath.value.id ? { ...p, links: (p.links || []).filter(x => x !== name) } : p
  )
  await persistSpaceFolders(next)
  if (assetKb.value === name) assetKb.value = ''
  toast(`已解除关联「${name}」`)
}

function askDeliver(docIds) {
  const ids = (docIds || []).filter(Boolean)
  if (!ids.length) return
  if (!kbs.value.length) { toast('请先创建目标知识库'); return }
  const options = kbs.value.map(k => ({ value: String(k.id), label: `${k.name}（${k.space}）` }))
  openDialog({
    title: `同步 ${ids.length} 篇文档至其他知识库`,
    kind: 'select',
    value: options[0].value,
    options,
    hint: '将按目标知识库的分段规则重新切分并异步构建向量索引',
    apply: async targetVal => {
      try {
        const r = await kbDocsDeliver(Number(targetVal), ids, currentPath.value.path || '')
        selectedDocIds.value = []
        await Promise.all([loadOverviewAndKbs(), loadSpaceAssets(spaceId.value)])
        toast(`同步完成：成功投递 ${r.delivered || 0} 篇` + (r.skipped ? `，跳过同库 ${r.skipped} 篇` : ''))
      } catch (e) {
        toast((e && e.message) || '投递失败')
      }
    }
  })
}

function askMove(docIds) {
  const ids = (docIds || []).filter(Boolean)
  if (!ids.length) return
  const targets = currentPaths.value.filter(p => p.id !== currentPath.value.id)
  if (!targets.length) { toast('请先在左侧新建目标目录路径'); return }
  openDialog({
    title: `移动 ${ids.length} 篇文档至目录`,
    kind: 'select',
    value: targets[0].id,
    options: targets.map(p => ({ value: p.id, label: p.path ? `/${p.path}` : '根目录（全部资产）' })),
    apply: async targetId => {
      const toNode = currentPaths.value.find(p => p.id === targetId)
      if (!toNode) return
      const newFolder = toNode.parentId ? (toNode.path || toNode.name) : ''
      let ok = 0
      for (const did of ids) {
        const doc = spaceAssetDocs.value.find(x => x.id === did)
        if (!doc) continue
        const meta = { ...(doc.metadata || {}), folder: newFolder }
        await kbDocMetadata(doc.kbId, doc.id, meta).then(() => { ok++ }).catch(() => null)
      }
      selectedDocIds.value = []
      await loadSpaceAssets(spaceId.value)
      toast(`已移动 ${ok} 篇文档至「${toNode.name}」`)
    }
  })
}

function askDeleteDocs(docIds) {
  const ids = (docIds || []).filter(Boolean)
  if (!ids.length) return
  openDialog({
    title: '删除文档与索引',
    kind: 'confirm',
    danger: true,
    hint: `确认删除选中的 ${ids.length} 篇文档？其所属分块与底层 PG/ES 向量索引将同步清理，不可撤销。`,
    apply: async () => {
      let ok = 0
      for (const did of ids) {
        const doc = spaceAssetDocs.value.find(x => x.id === did)
        if (!doc) continue
        await kbDocDelete(doc.kbId, doc.id).then(() => { ok++ }).catch(() => null)
      }
      selectedDocIds.value = []
      await Promise.all([loadOverviewAndKbs(), loadSpaceAssets(spaceId.value)])
      toast(`已彻底删除 ${ok} 篇文档及其索引`)
    }
  })
}

async function reparseAssetDoc(d) {
  try {
    const r = await kbDocReparse(d.kbId, d.id)
    toast(`已重新切分「${d.name}」为 ${r.chunks} 块并触发异步向量化`)
    await Promise.all([loadOverviewAndKbs(), loadSpaceAssets(spaceId.value)])
  } catch (e) {
    toast((e && e.message) || '重新切分失败')
  }
}

/* 上传弹窗与拖拽上传 */
const uploadModal = ref(null)
const uploadBusy = ref(false)
const modalFileInput = ref(null)
const fileInputRef = ref(null)

function openUploadModal(preferredKbId = 0, initialFiles = []) {
  if (!kbs.value.length) {
    toast('当前暂无知识库，请先新建一个知识库承载文档')
    openCreateKbModal()
    return
  }
  const linkedName = (currentPath.value.links || [])[0]
  const linkedKb = linkedName ? kbs.value.find(k => k.name === linkedName) : null
  const defKb = preferredKbId
    || (linkedKb && linkedKb.id)
    || (spaceKbs.value[0] && spaceKbs.value[0].id)
    || kbs.value[0].id
  uploadModal.value = {
    kbId: defKb,
    folder: (tab.value === 'assets' && currentPath.value.parentId) ? (currentPath.value.path || currentPath.value.name) : '',
    files: [...initialFiles],
    docName: '',
    text: '',
    preview: null
  }
}
function triggerModalFileInput() {
  modalFileInput.value?.click()
}
function onModalFilesPicked(e) {
  const files = Array.from(e.target.files || [])
  if (files.length && uploadModal.value) {
    uploadModal.value.files = files
    uploadModal.value.preview = null
  }
  e.target.value = ''
}
async function previewUploadSplit() {
  const m = uploadModal.value
  if (!m || !m.kbId) return
  const firstFile = m.files[0] || null
  if (!firstFile && !m.text.trim()) {
    toast('请先选择文件或粘贴文本后再试切分')
    return
  }
  uploadBusy.value = true
  try {
    m.preview = await kbDocPreview(m.kbId, {
      name: firstFile ? firstFile.name : (m.docName || '粘贴文档'),
      text: firstFile ? '' : m.text,
      file: firstFile,
      limit: 6
    })
  } catch (e) {
    toast((e && e.message) || '试切分预览失败')
  } finally {
    uploadBusy.value = false
  }
}
async function confirmUploadModal() {
  const m = uploadModal.value
  if (!m || !m.kbId) return
  if (!m.files.length && !m.text.trim()) {
    toast('请选择要上传的文件或粘贴正文内容')
    return
  }
  uploadBusy.value = true
  try {
    let ok = 0
    if (m.files.length) {
      for (const f of m.files) {
        await kbDocUpload(m.kbId, f.name, '', f, { folder: m.folder })
        ok++
      }
    } else {
      const title = m.docName.trim() || `手工录入-${new Date().toISOString().slice(0, 10)}.txt`
      await kbDocUpload(m.kbId, title, m.text, null, { folder: m.folder })
      ok = 1
    }
    const targetKbId = m.kbId
    uploadModal.value = null
    await loadOverviewAndKbs()
    if (tab.value === 'assets' && spaceId.value) await loadSpaceAssets(spaceId.value)
    if (editorOpen.value && editKbId.value === targetKbId) await loadEditDocs(targetKbId)
    toast(`已成功解析入库 ${ok} 篇文档，向量索引正在后台自动生成`)
  } catch (e) {
    toast((e && e.message) || '上传入库失败')
  } finally {
    uploadBusy.value = false
  }
}

const dragActive = ref(false)
const dragDepth = ref(0)
const hasFiles = e => Array.from(e.dataTransfer?.types || []).includes('Files')
function onDragOver(e) { if (hasFiles(e)) dragActive.value = true }
function onDragEnter(e) { if (hasFiles(e)) { dragDepth.value++; dragActive.value = true } }
function onDragLeave() { dragDepth.value = Math.max(0, dragDepth.value - 1); if (!dragDepth.value) dragActive.value = false }
function onDropFiles(e) {
  dragDepth.value = 0
  dragActive.value = false
  const files = Array.from(e.dataTransfer?.files || [])
  if (files.length) openUploadModal(0, files)
}
function onPickFiles(e) {
  const files = Array.from(e.target.files || [])
  if (files.length) openUploadModal(0, files)
  e.target.value = ''
}

/* 浮动菜单 */
const docMenu = ref(null)
const kbLinkMenu = ref(null)
const pathMenu = ref(null)
function closeDocMenu() {
  docMenu.value = null
  kbLinkMenu.value = null
  pathMenu.value = null
}
function toggleDocMenu(e, d) {
  if (docMenu.value?.doc?.id === d.id) { docMenu.value = null; return }
  const r = e.currentTarget.getBoundingClientRect()
  docMenu.value = {
    doc: d,
    x: Math.max(8, Math.min(r.right - 156, window.innerWidth - 164)),
    y: Math.min(r.bottom + 4, window.innerHeight - 160)
  }
}
function docMenuAction(kind) {
  const d = docMenu.value?.doc
  docMenu.value = null
  if (!d) return
  if (kind === 'move') askMove([d.id])
  else if (kind === 'deliver') askDeliver([d.id])
  else if (kind === 'reparse') reparseAssetDoc(d)
  else if (kind === 'delete') askDeleteDocs([d.id])
}
function toggleKbLinkMenu(e) {
  if (kbLinkMenu.value) { kbLinkMenu.value = null; return }
  const r = e.currentTarget.getBoundingClientRect()
  kbLinkMenu.value = {
    x: Math.max(8, Math.min(r.left, window.innerWidth - 190)),
    y: Math.min(r.bottom + 4, window.innerHeight - 200)
  }
}
function togglePathMenu(e) {
  if (pathMenu.value) { pathMenu.value = null; return }
  const r = e.currentTarget.getBoundingClientRect()
  pathMenu.value = {
    x: Math.max(8, Math.min(r.right - 150, window.innerWidth - 158)),
    y: Math.min(r.bottom + 4, window.innerHeight - 150)
  }
}
function pathMenuAction(kind) {
  pathMenu.value = null
  if (kind === 'rename') askRenamePath()
  else if (kind === 'create') askCreatePath(currentPath.value)
  else if (kind === 'delete') askDeletePath()
}

const pathListRef = ref(null)
const pathMore = ref(false)
function updateListHints() {
  const el = pathListRef.value
  pathMore.value = !!el && el.scrollHeight - el.scrollTop - el.clientHeight > 4
}

/* ================= 2. 知识库管理（含类型创建/编辑、空间筛选、向量补齐） ================= */
const kbSpaceFilter = ref(0)
const kbQ = ref('')
const kbType = ref('')
const kbStore = ref('')
const kbStatus = ref('')
const kbPage = ref(1)
const kbPageSize = 12
const vecBusyId = ref(0)

const kbTypeDefs = [
  { value: '', label: '全部类型' },
  { value: 'file', label: '文件库' },
  { value: 'golden_answer', label: '黄金答案' },
  { value: 'doc', label: '文档库' }
]

const filteredKbs = computed(() => {
  const q = kbQ.value.trim().toLowerCase()
  return kbs.value.filter(k => {
    if (kbSpaceFilter.value && k.spaceId !== kbSpaceFilter.value) return false
    if (kbType.value) {
      if (kbType.value === 'doc' && !['doc', 'qa', 'faq'].includes(k.typeKey)) return false
      if (kbType.value !== 'doc' && k.typeKey !== kbType.value) return false
    }
    if (kbStore.value && k.store !== kbStore.value) return false
    if (kbStatus.value && k.status !== kbStatus.value) return false
    if (q && !k.name.toLowerCase().includes(q) && !k.desc.toLowerCase().includes(q)) return false
    return true
  })
})
watch([kbSpaceFilter, kbQ, kbType, kbStore, kbStatus], () => { kbPage.value = 1 })
const kbPageCount = computed(() => Math.max(1, Math.ceil(filteredKbs.value.length / kbPageSize)))
const pagedKbs = computed(() => {
  const start = (kbPage.value - 1) * kbPageSize
  return filteredKbs.value.slice(start, start + kbPageSize)
})

const kbFilterChips = computed(() => {
  const out = []
  if (kbSpaceFilter.value) {
    const sp = spaces.value.find(s => s.id === kbSpaceFilter.value)
    out.push({ key: 'space', label: `空间：${sp ? sp.name : kbSpaceFilter.value}`, clear: () => { kbSpaceFilter.value = 0 } })
  }
  if (kbType.value) {
    const t = kbTypeDefs.find(x => x.value === kbType.value)
    out.push({ key: 'type', label: `类型：${t ? t.label : kbType.value}`, clear: () => { kbType.value = '' } })
  }
  if (kbStore.value) out.push({ key: 'store', label: `存储：${kbStore.value}`, clear: () => { kbStore.value = '' } })
  if (kbStatus.value) out.push({ key: 'status', label: `状态：${kbStatus.value === 'error' ? '异常' : '就绪'}`, clear: () => { kbStatus.value = '' } })
  if (kbQ.value) out.push({ key: 'q', label: `搜索：${kbQ.value}`, clear: () => { kbQ.value = '' } })
  return out
})
function clearKbFilters() {
  kbSpaceFilter.value = 0
  kbQ.value = ''
  kbType.value = ''
  kbStore.value = ''
  kbStatus.value = ''
}
function goManageFilter({ q = '', type = '', store = '', status = '' } = {}) {
  clearKbFilters()
  kbQ.value = q
  kbType.value = type
  kbStore.value = store
  kbStatus.value = status
  switchTab('manage')
}
function goManageKb(name) { goManageFilter({ q: name }) }
function goManageError() { goManageFilter({ status: 'error' }) }

/* 新建 / 编辑知识库弹窗与治理抽屉对接 */
const kbConfigModal = ref({ visible: false, mode: 'create', initial: null })
const govDrawerKb = ref(null)
const legalIngestOpen = ref(false)
function openCreateKbModal() {
  kbConfigModal.value = { visible: true, mode: 'create', initial: null }
}
function openEditKbModal(k) {
  kbConfigModal.value = { visible: true, mode: 'edit', initial: k }
}
async function onSaveKbConfig({ id, isEdit, payload, done }) {
  try {
    if (isEdit && id) {
      await kbUpdate(id, payload)
      toast(`知识库「${payload.name}」配置已更新`)
    } else {
      const created = await kbCreate(payload)
      toast(`已创建${payload.kb_type === 'golden_answer' ? '黄金答案库' : '知识库'}「${created.name}」`)
    }
    kbConfigModal.value.visible = false
    done()
    await loadOverviewAndKbs()
  } catch (e) {
    done((e && e.message) || '保存知识库失败')
  }
}

function askDeleteKb(k) {
  openDialog({
    title: '删除知识库',
    kind: 'confirm',
    danger: true,
    hint: `确认彻底删除知识库「${k.name}」？其下 ${k.docs} 篇文档、${k.chunks} 个分块及底层 PG/ES 向量表将一并清理，不可恢复。`,
    apply: async () => {
      try {
        await kbDelete(k.id)
        if (editKbId.value === k.id) editorOpen.value = false
        await loadOverviewAndKbs()
        toast(`已删除知识库「${k.name}」`)
      } catch (e) {
        toast((e && e.message) || '删除知识库失败')
      }
    }
  })
}

async function vectorizeKb(k) {
  if (!k || k.dbType !== 'pg') return
  vecBusyId.value = k.id
  try {
    const r = await kbVectorize(k.id, 300, 0)
    const failLen = (r.failed && r.failed.length) || 0
    toast(`向量补齐完成：新增 ${r.vectors || 0} 块，已存在 ${r.skipped || 0} 块` + (failLen ? `（失败 ${failLen} 批）` : ''))
  } catch (e) {
    toast((e && e.message) || '向量生成失败，请确认 38103 向量服务在线')
  } finally {
    vecBusyId.value = 0
  }
}

function exportKbList() {
  const rows = [['ID', '名称', '空间', '类型', '存储', '向量模型', '文档数', '分块数']]
  filteredKbs.value.forEach(k => {
    rows.push([k.id, k.name, k.space, k.type, k.store, k.model, k.docs, k.chunks])
  })
  const csv = '\uFEFF' + rows.map(r => r.map(v => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `知识库清单_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  URL.revokeObjectURL(a.href)
  toast('已导出知识库清单 CSV')
}

/* ================= 3. 知识编辑与问答工作台 ================= */
const editKbId = ref(0)
const editDocs = ref([])
const editDocsLoading = ref(false)
const editDocQ = ref('')
const editDocId = ref(0)
const editChunks = ref([])
const editChunksLoading = ref(false)
const chunkIdx = ref(0)
const chunkViewMode = ref('chunks') // chunks | raw
const chunkSearchQ = ref('')
const chunkFilter = ref('all')

const editingKb = computed(() => kbs.value.find(k => k.id === editKbId.value) || null)
const filteredEditDocs = computed(() => {
  const kw = editDocQ.value.trim().toLowerCase()
  if (!kw) return editDocs.value
  return editDocs.value.filter(d => String(d.name || '').toLowerCase().includes(kw))
})
const currentEditDoc = computed(() => editDocs.value.find(d => d.id === editDocId.value) || null)
const displayedChunks = computed(() => {
  const kw = chunkSearchQ.value.trim().toLowerCase()
  if (!kw) return editChunks.value
  return editChunks.value.filter(c =>
    String(c.content || '').toLowerCase().includes(kw) ||
    String(c.name || '').toLowerCase().includes(kw) ||
    (c.tags || []).join(' ').toLowerCase().includes(kw)
  )
})

async function openEditorByKb(k, targetDocId = 0, targetChunkIdx = 0) {
  if (!k) return
  editKbId.value = k.id
  tab.value = 'manage'
  editorOpen.value = true
  propsOpen.value = false
  if (k.typeKey !== 'golden_answer') {
    await loadEditDocs(k.id, targetDocId, targetChunkIdx)
  }
}
async function switchEditorKb(kid) {
  const k = kbs.value.find(x => x.id === kid)
  if (k) await openEditorByKb(k)
}
async function openChunks(assetDoc) {
  const k = kbs.value.find(x => x.id === assetDoc.kbId) || kbs.value.find(x => x.name === assetDoc.kbName)
  if (!k) { toast('未找到所属知识库'); return }
  await openEditorByKb(k, assetDoc.id, 0)
}

async function loadEditDocs(kid, preferredDocId = 0, preferredChunkIdx = 0) {
  if (!kid) return
  editDocsLoading.value = true
  try {
    const r = await kbDocList(kid, 1, 200)
    editDocs.value = (r && r.list) || []
    if (preferredDocId && editDocs.value.some(d => d.id === preferredDocId)) {
      editDocId.value = preferredDocId
    } else if (editDocs.value.length && !editDocs.value.some(d => d.id === editDocId.value)) {
      editDocId.value = editDocs.value[0].id
    } else if (!editDocs.value.length) {
      editDocId.value = 0
      editChunks.value = []
    }
    if (editDocId.value) {
      await loadEditChunks(preferredChunkIdx)
    }
  } catch (e) {
    toast((e && e.message) || '加载文档列表失败')
  } finally {
    editDocsLoading.value = false
  }
}

async function selectEditDoc(did) {
  editDocId.value = did
  await loadEditChunks(0)
}

async function loadEditChunks(focusIdx = 0) {
  if (!editKbId.value || !editDocId.value) { editChunks.value = []; return }
  editChunksLoading.value = true
  try {
    const list = await kbChunkListExt(editKbId.value, editDocId.value, '', chunkFilter.value)
    editChunks.value = Array.isArray(list) ? list : []
    chunkIdx.value = typeof focusIdx === 'number' ? focusIdx : 0
  } catch (e) {
    toast((e && e.message) || '加载分块失败')
  } finally {
    editChunksLoading.value = false
  }
}

async function reparseCurrentDoc() {
  if (!currentEditDoc.value || !editKbId.value) return
  try {
    const r = await kbDocReparse(editKbId.value, currentEditDoc.value.id)
    toast(`已按最新规则重切分为 ${r.chunks} 块并触发向量更新`)
    await loadEditDocs(editKbId.value, currentEditDoc.value.id)
    await loadOverviewAndKbs()
  } catch (e) {
    toast((e && e.message) || '重新切分失败')
  }
}

async function toggleCurrentDocStatus() {
  const d = currentEditDoc.value
  if (!d || !editKbId.value) return
  const next = d.status === 'off' ? 'ready' : 'off'
  try {
    await kbDocStatus(editKbId.value, d.id, next)
    d.status = next
    toast(next === 'off' ? '文档已停用（退出检索召回）' : '文档已恢复启用')
  } catch (e) {
    toast((e && e.message) || '状态切换失败')
  }
}

async function deleteCurrentEditDoc() {
  const d = currentEditDoc.value
  if (!d || !editKbId.value) return
  openDialog({
    title: '删除文档',
    kind: 'confirm',
    danger: true,
    hint: `确认删除文档「${d.name}」及其全部分块与向量索引？`,
    apply: async () => {
      try {
        await kbDocDelete(editKbId.value, d.id)
        await loadEditDocs(editKbId.value)
        await loadOverviewAndKbs()
        toast('文档已删除')
      } catch (e) {
        toast((e && e.message) || '删除文档失败')
      }
    }
  })
}

/* 单分块编辑 / 重向量化 / 启停 */
const chunkEditModal = ref(null)
const chunkSaving = ref(false)
function openChunkEditModal(c) {
  chunkEditModal.value = {
    id: c.id,
    idx: c.idx,
    name: c.name || `分块 #${c.idx + 1}`,
    content: c.content || '',
    q: (c.qa && c.qa.q) || '',
    a: (c.qa && c.qa.a) || '',
    tagsStr: (c.tags || []).join(', ')
  }
}
async function saveChunkEdit() {
  const m = chunkEditModal.value
  if (!m || !editKbId.value || !editDocId.value) return
  chunkSaving.value = true
  try {
    const tags = m.tagsStr.split(/[,，]/).map(s => s.trim()).filter(Boolean)
    await kbChunkUpdate(editKbId.value, editDocId.value, m.id, {
      name: m.name.trim(),
      content: m.content,
      q: m.q.trim(),
      a: m.a.trim(),
      tags
    })
    chunkEditModal.value = null
    await loadEditChunks(m.idx)
    toast('分块已更新并自动刷新向量索引')
  } catch (e) {
    toast((e && e.message) || '保存分块失败')
  } finally {
    chunkSaving.value = false
  }
}
async function revectorizeSingleChunk(c) {
  try {
    await kbChunkRevectorize(editKbId.value, editDocId.value, c.id)
    toast(`分块 #${c.idx + 1} 向量已重建`)
  } catch (e) {
    toast((e && e.message) || '分块重算向量失败')
  }
}
async function toggleChunkOff(c) {
  const next = c.status === 'off' ? 'indexed' : 'off'
  try {
    await kbChunkStatus(editKbId.value, editDocId.value, c.id, next)
    c.status = next
    toast(next === 'off' ? `分块 #${c.idx + 1} 已停用` : `分块 #${c.idx + 1} 已启用`)
  } catch (e) {
    toast((e && e.message) || '操作失败')
  }
}
function askRemoveChunk(c) {
  openDialog({
    title: `删除分块 #${c.idx + 1}`,
    kind: 'confirm',
    danger: true,
    hint: '将从知识库元数据与底层 PG/ES 存储索引中同步移除该分块，不可恢复。',
    apply: async () => {
      try {
        await kbChunkDelete(editKbId.value, editDocId.value, c.id)
        await loadEditChunks(Math.max(0, c.idx - 1))
        await loadOverviewAndKbs()
        toast(`已删除分块 #${c.idx + 1}`)
      } catch (e) {
        toast((e && e.message) || '删除分块失败')
      }
    }
  })
}

/* 切分参数与文档元数据抽屉 */
const propsOpen = ref(false)
const propsSaving = ref(false)
const tagDraft = ref('')
const docPropsForm = ref({ mode: 'paragraph', size: 500, overlap: 50, folder: '', sens: '内部', owner: '', tags: [] })

function openDocPropsDrawer() {
  const k = editingKb.value
  const d = currentEditDoc.value
  if (!k || !d) return
  let meta = {}
  try { meta = typeof d.metadata === 'string' ? JSON.parse(d.metadata || '{}') : (d.metadata || {}) } catch {}
  docPropsForm.value = {
    mode: (k.raw && k.raw.chunk_mode) || 'paragraph',
    size: Number((k.raw && k.raw.chunk_len) || 500),
    overlap: Number((k.raw && k.raw.overlap) ?? 50),
    folder: meta.folder || '',
    sens: meta.sens || '内部',
    owner: meta.owner || '',
    tags: Array.isArray(meta.tags) ? [...meta.tags] : []
  }
  propsOpen.value = true
}
function addDocTag() {
  const t = tagDraft.value.trim()
  if (t && !docPropsForm.value.tags.includes(t)) docPropsForm.value.tags.push(t)
  tagDraft.value = ''
}
function removeDocTag(t) {
  docPropsForm.value.tags = docPropsForm.value.tags.filter(x => x !== t)
}
async function saveDocProps() {
  const k = editingKb.value
  const d = currentEditDoc.value
  if (!k || !d) return
  propsSaving.value = true
  try {
    const raw = k.raw || {}
    await kbUpdate(k.id, {
      name: k.name,
      description: k.desc || '',
      space_id: k.spaceId,
      db_type: k.dbType,
      db_config: raw.db_config || '',
      kb_type: k.typeKey,
      chunk_mode: docPropsForm.value.mode,
      chunk_len: Number(docPropsForm.value.size),
      overlap: Number(docPropsForm.value.overlap),
      index_method: raw.index_method || 'high',
      meta_filter: raw.meta_filter !== undefined ? Boolean(raw.meta_filter) : true,
      embedding_model: k.model || 'bge-m3',
      reranker_model: k.reranker || ''
    })
    let oldMeta = {}
    try { oldMeta = typeof d.metadata === 'string' ? JSON.parse(d.metadata || '{}') : (d.metadata || {}) } catch {}
    const nextMeta = {
      ...oldMeta,
      folder: docPropsForm.value.folder.trim(),
      sens: docPropsForm.value.sens,
      owner: docPropsForm.value.owner.trim(),
      tags: docPropsForm.value.tags
    }
    await kbDocMetadata(k.id, d.id, nextMeta)
    d.metadata = JSON.stringify(nextMeta)
    propsOpen.value = false
    await loadOverviewAndKbs()
    toast('切分规则与文档元数据已保存（点击「重新切分当前文档」可按新规则重切存量块）')
  } catch (e) {
    toast((e && e.message) || '保存配置失败')
  } finally {
    propsSaving.value = false
  }
}

/* 原文抽屉预览 */
const previewDrawer = ref(null)
async function previewAssetDoc(d) {
  previewDrawer.value = { title: d.name, kbId: d.kbId, docId: d.id, highlightIdx: -1, loading: true, chunks: [] }
  try {
    const list = await kbChunkListExt(d.kbId, d.id, '', 'all')
    previewDrawer.value.chunks = Array.isArray(list) ? list : []
  } catch (e) {
    toast((e && e.message) || '读取原文失败')
  } finally {
    if (previewDrawer.value) previewDrawer.value.loading = false
  }
}

/* ================= 4. 检索与评估（RRF混合检索 + Rerank精排 + 真实评估集） ================= */
const querySub = ref('search')
const aiAnswer = ref(false)
const activeCite = ref(-1)
const query = ref({
  spaceId: 0,
  kbId: 0,
  q: '',
  mode: 'hybrid',
  rerank: true,
  threshold: 0,
  topK: 5
})
const searchModeDefs = [
  { value: 'hybrid', label: '混合检索 (推荐)', short: '混合' },
  { value: 'rag', label: 'RAG 增强', short: 'RAG' },
  { value: 'semantic', label: '语义向量', short: '语义' },
  { value: 'fulltext', label: '全文匹配', short: '全文' },
  { value: 'keyword', label: '结构化关键词', short: '关键词' }
]
/* 搜索引擎式首屏：是否已发起过检索（false=居中大搜索框，true=结果页） */
const searchStarted = ref(false)
const queryExamples = ['财务公司如何设立', '最低资本额是多少', '强制保险的承保范围', '婚姻财产如何分割']
const querySelectableKbs = computed(() =>
  query.value.spaceId ? kbs.value.filter(k => k.spaceId === query.value.spaceId) : kbs.value
)

const queryBusy = ref(false)
const results = ref([])
const backend = ref('')
const queryLatency = ref(0)
const degradeNotice = ref('')
const answer = ref('')
const answerError = ref('')
const queryError = ref('')

/* ===== 检索进度与阶段 =====
   HTTP 单次请求无法回传中间态：请求飞行中按阶段顺序推进（估算），
   拿到响应后依据 backend / degraded / answer 真实结果校正各阶段终态。 */
const STAGE_DEFS = {
  scope: { key: 'scope', label: '解析检索范围', hint: '定位空间、知识库与生效文档', icon: 'target' },
  vector: { key: 'vector', label: '向量召回', hint: 'bge-m3 语义相似度检索', icon: 'vector' },
  keyword: { key: 'keyword', label: '关键词召回', hint: '全文与结构化字段匹配', icon: 'list' },
  fusion: { key: 'fusion', label: 'RRF 融合排序', hint: '多路召回结果加权融合', icon: 'merge' },
  rerank: { key: 'rerank', label: 'Rerank 精排', hint: 'bge-reranker 交叉编码重排', icon: 'trend' },
  ai: { key: 'ai', label: 'AI 综述作答', hint: '大模型基于召回片段生成引用', icon: 'spark' }
}
const stageStateText = { todo: '未开始', doing: '进行中', done: '已完成', skip: '已跳过', fail: '未完成' }
const searchStages = ref([])
const searchPct = ref(0)
const searchElapsedMs = ref(0)
const searchPhase = ref('idle') // idle | running | done | error
let stageTimer = 0
let stageT0 = 0

const searchPhaseText = computed(() => ({ idle: '待检索', running: '进行中', done: '已完成', error: '失败' }[searchPhase.value]))
const fmtDur = ms => (ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms || 0)} ms`)
const progressTimeText = computed(() => {
  if (searchPhase.value === 'running') return `已用时 ${fmtDur(searchElapsedMs.value)}`
  if (searchPhase.value === 'done' || searchPhase.value === 'error') return `总耗时 ${fmtDur(searchElapsedMs.value)}`
  return '—'
})

/* 按当前模式与开关，生成本次真实会执行的阶段序列 */
function buildStages() {
  const list = [STAGE_DEFS.scope]
  const mode = query.value.mode
  if (mode === 'hybrid' || mode === 'rag') {
    list.push(STAGE_DEFS.vector, STAGE_DEFS.keyword, STAGE_DEFS.fusion)
  } else if (mode === 'semantic') {
    list.push(STAGE_DEFS.vector)
  } else if (mode === 'keyword') {
    list.push(STAGE_DEFS.keyword)
  } else {
    list.push({ ...STAGE_DEFS.keyword, label: '全文召回', hint: '正文全文匹配与打分' })
  }
  if (query.value.rerank) list.push(STAGE_DEFS.rerank)
  if (aiAnswer.value) list.push(STAGE_DEFS.ai)
  return list.map(s => ({ ...s, state: 'todo' }))
}

function stopProgress() {
  if (stageTimer) { window.clearInterval(stageTimer); stageTimer = 0 }
}

/* 按本次检索范围的知识库数量估算总耗时（单库约 2s，全库 84 个约 50s；开启 AI 综述再加约 6s） */
function estimateTotalMs() {
  const n = query.value.kbId
    ? 1
    : (query.value.spaceId ? querySelectableKbs.value.length : kbs.value.length)
  return 1200 + Math.max(1, n) * 560 + (aiAnswer.value ? 6000 : 0)
}

function startProgress() {
  stopProgress()
  searchPhase.value = 'running'
  searchPct.value = 0
  searchElapsedMs.value = 0
  searchStages.value = buildStages()
  const tau = Math.max(1500, estimateTotalMs() * 0.5)
  stageT0 = Date.now()
  stageTimer = window.setInterval(() => {
    const el = Date.now() - stageT0
    searchElapsedMs.value = el
    // 渐近曲线：按估算总时长推进，长耗时查询不会过早顶到 95%
    searchPct.value = Math.min(95, Math.round(95 * (1 - Math.exp(-el / tau))))
    const n = searchStages.value.length
    const idx = Math.min(n - 1, Math.floor(searchPct.value / (95 / n)))
    searchStages.value.forEach((s, i) => {
      s.state = i < idx ? 'done' : (i === idx ? 'doing' : 'todo')
    })
  }, 120)
}

function finishProgress(res) {
  stopProgress()
  const tag = String((res && res.backend) || '')
  const degraded = !!(res && res.degraded)
  searchPct.value = 100
  searchPhase.value = 'done'
  // 用实测墙钟时间：后端 latencyMs 不含 AI 综述生成耗时
  searchElapsedMs.value = stageT0 ? (Date.now() - stageT0) : ((res && res.latencyMs) || 0)
  searchStages.value.forEach(s => {
    if (s.key === 'rerank') s.state = tag.includes('rerank') ? 'done' : 'skip'
    else if (s.key === 'vector') s.state = degraded ? 'fail' : 'done'
    else if (s.key === 'ai') s.state = (res && res.answer) ? 'done' : ((res && res.answerError) ? 'fail' : 'skip')
    else s.state = 'done'
  })
}

function failProgress() {
  stopProgress()
  searchPhase.value = 'error'
  searchStages.value.forEach(s => { if (s.state === 'doing') s.state = 'fail' })
}

onBeforeUnmount(stopProgress)

function goQueryKb(k) {
  switchTab('query')
  querySub.value = 'search'
  query.value.spaceId = 0
  query.value.kbId = k.id
}

async function runQuery() {
  const qText = query.value.q.trim()
  if (!qText) { toast('请先输入要检索的问题'); return }
  if (queryBusy.value) return
  searchStarted.value = true
  queryBusy.value = true
  activeCite.value = -1
  answer.value = ''
  answerError.value = ''
  degradeNotice.value = ''
  queryError.value = ''
  results.value = []
  startProgress()
  try {
    const r = await kbQueryUnified({
      space_id: query.value.spaceId || 0,
      kb_id: query.value.kbId || 0,
      q: qText,
      mode: query.value.mode,
      top_k: query.value.topK,
      rerank: query.value.rerank,
      score_threshold: query.value.threshold || 0,
      with_answer: aiAnswer.value
    })
    backend.value = r.backend || query.value.mode
    queryLatency.value = r.latencyMs || 0
    if (r.degradeNote) degradeNotice.value = r.degradeNote
    results.value = (r.hits || []).map(h => ({
      kbId: h.kbId || query.value.kbId || 0,
      kbName: h.kbName || '',
      docId: h.docId || 0,
      chunkId: h.chunkId,
      idx: Number(h.idx || 0),
      title: h.doc || h.title || '未命名文档',
      chunk: `分块 #${Number(h.idx || 0) + 1}`,
      score: fmtScore(h.score),
      rerankScore: h.rerankScore,
      vecScore: h.vecScore,
      kwScore: h.kwScore,
      meta: h.meta || '',
      text: h.content || ''
    }))
    if (aiAnswer.value) {
      answer.value = r.answer || ''
      answerError.value = r.answerError || ''
      if (r.model) activeLlm.value = r.model
    }
    finishProgress(r)
  } catch (e) {
    queryError.value = (e && e.message) || '检索执行失败'
    failProgress()
    toast(queryError.value)
  } finally {
    queryBusy.value = false
  }
}

/* 已进入结果页时，切换筛选条件自动重跑，避免界面与结果不一致 */
function rerunIfSearched() {
  if (searchStarted.value && query.value.q.trim()) runQuery()
}
function runExampleQuery(t) {
  query.value.q = t
  runQuery()
}

async function openHitPreview(h) {
  if (!h.kbId || !h.docId) {
    toast('该条目为结构化问答摘要，无独立长文档上下文')
    return
  }
  previewDrawer.value = {
    title: `${h.title}（定位至 #${h.idx + 1}）`,
    kbId: h.kbId,
    docId: h.docId,
    highlightIdx: h.idx,
    loading: true,
    chunks: []
  }
  try {
    const list = await kbChunkListExt(h.kbId, h.docId, '', 'all')
    previewDrawer.value.chunks = Array.isArray(list) ? list : []
  } catch (e) {
    toast((e && e.message) || '加载文档上下文失败')
  } finally {
    if (previewDrawer.value) previewDrawer.value.loading = false
  }
}

async function jumpToChunkEditor(h) {
  const k = kbs.value.find(x => x.id === h.kbId)
  if (!k) return
  await openEditorByKb(k, h.docId, h.idx || 0)
}

/* 评估集管理与真实运行 */
const evalSets = ref([])
const evalHistory = ref([])
const evalDetail = ref(null)
const evalRunQuestions = ref([])
const evalSetModal = ref(null)
const evalRunningId = ref(0)
const evalRunning = computed(() => Boolean(evalRunningId.value))

const evalStatsCards = computed(() => {
  const runs = evalHistory.value
  const totalCases = evalSets.value.reduce((n, s) => n + (s.caseCount || 0), 0)
  if (!runs.length) {
    return [
      { label: '最近命中率 (Hit@K)', value: '—', sub: '运行评估集后生成', tone: '', icon: 'target' },
      { label: '平均倒数秩 (MRR)', value: '—', sub: '衡量首位命中质量', tone: '', icon: 'trend' },
      { label: '平均检索延迟', value: '—', sub: '端到端混合检索耗时', tone: '', icon: 'clock' },
      { label: '评估用例总量', value: String(totalCases), sub: `${evalSets.value.length} 个评估集`, tone: '', icon: 'list' }
    ]
  }
  const latest = runs[0]
  return [
    { label: '最近命中率 (Hit@K)', value: `${Math.round((latest.hitRate || 0) * 100)}%`, sub: `最近运行 ${latest.cases || 0} 题`, tone: 'up', icon: 'target' },
    { label: '平均倒数秩 (MRR)', value: String(latest.mrr ?? '0'), sub: `来源：${latest.sourceName || '知识库'}`, tone: '', icon: 'trend' },
    { label: '平均检索延迟', value: `${latest.avgLatencyMs || 0} ms`, sub: '含向量 + Rerank', tone: '', icon: 'clock' },
    { label: '评估用例总量', value: String(totalCases), sub: `${evalSets.value.length} 个评估集`, tone: '', icon: 'list' }
  ]
})

async function loadEvalData() {
  try {
    const [sets, hist] = await Promise.all([
      ragEvalSets().catch(() => []),
      ragEvalHistory(20).catch(() => [])
    ])
    evalSets.value = Array.isArray(sets) ? sets : []
    evalHistory.value = Array.isArray(hist) ? hist : []
  } catch {}
}

function openEvalSetModal(item = null) {
  if (item) {
    const raw = (item.cases || []).map(c => c.expect ? `${c.q} :: ${c.expect}` : c.q).join('\n')
    evalSetModal.value = { id: item.id, name: item.name, kbId: item.kbId || 0, mode: item.mode || 'hybrid', rawCases: raw }
  } else {
    evalSetModal.value = {
      id: 0,
      name: '',
      kbId: query.value.kbId || (kbs.value[0] && kbs.value[0].id) || 0,
      mode: 'hybrid',
      rawCases: query.value.q ? `${query.value.q} :: ` : ''
    }
  }
}

async function saveEvalSetModal() {
  const m = evalSetModal.value
  if (!m || !m.name.trim()) { toast('请填写评估集名称'); return }
  const cases = m.rawCases.split('\n').map(line => line.trim()).filter(Boolean).map(line => {
    const parts = line.split('::')
    return { q: (parts[0] || '').trim(), expect: (parts.slice(1).join('::') || '').trim() }
  }).filter(c => c.q)
  if (!cases.length) { toast('请至少填写 1 条评估问题'); return }
  const kbObj = kbs.value.find(k => k.id === m.kbId)
  const payload = {
    name: m.name.trim(),
    kb_id: m.kbId || 0,
    kb_name: kbObj ? kbObj.name : '全部知识库',
    mode: m.mode || 'hybrid',
    top_k: 5,
    cases
  }
  try {
    if (m.id) await ragEvalSetUpdate(m.id, payload)
    else await ragEvalSetCreate(payload)
    evalSetModal.value = null
    await loadEvalData()
    toast('评估集已保存')
  } catch (e) {
    toast((e && e.message) || '保存评估集失败（请确认 38109 服务已启动）')
  }
}

function openSaveEvalCaseModal() {
  const qText = query.value.q.trim()
  if (!qText) return
  openDialog({
    title: '保存为评估用例',
    value: qText,
    extraPlaceholder: '期望命中的关键词（多个用 | 分隔，选填）',
    hint: evalSets.value.length ? `将追加至评估集「${evalSets.value[0].name}」` : '将自动创建默认评估集并保存该问题',
    apply: async (qVal, expectVal) => {
      try {
        if (evalSets.value.length) {
          const target = evalSets.value[0]
          const nextCases = [...(target.cases || []), { q: qVal, expect: expectVal || '' }]
          await ragEvalSetUpdate(target.id, {
            name: target.name, kb_id: target.kbId, kb_name: target.kbName,
            mode: target.mode || 'hybrid', top_k: target.topK || 5, cases: nextCases
          })
        } else {
          const kbObj = kbs.value.find(k => k.id === query.value.kbId) || kbs.value[0]
          await ragEvalSetCreate({
            name: `${kbObj ? kbObj.name : '默认'}回归评估集`,
            kb_id: kbObj ? kbObj.id : 0,
            kb_name: kbObj ? kbObj.name : '全部知识库',
            mode: 'hybrid',
            top_k: 5,
            cases: [{ q: qVal, expect: expectVal || '' }]
          })
        }
        await loadEvalData()
        toast('已保存至评估集')
      } catch (e) {
        toast((e && e.message) || '保存用例失败')
      }
    }
  })
}

async function runEvalSet(e) {
  if (!e || evalRunningId.value) return
  evalRunningId.value = e.id
  try {
    const r = await ragEvaluate({
      source_type: 'kb',
      source_id: e.kbId || 0,
      source_name: e.kbName || e.name,
      eval_set_id: e.id,
      mode: e.mode || 'hybrid',
      top_k: e.topK || 5,
      cases: e.cases || []
    })
    await loadEvalData()
    const refreshed = evalSets.value.find(x => x.id === e.id) || e
    evalDetail.value = refreshed
    evalRunQuestions.value = r.details || []
    toast(`评估完成：通过率 ${Math.round((r.summary?.hitRate || 0) * 100)}%，MRR ${r.summary?.mrr || 0}`)
  } catch (err) {
    toast((err && err.message) || '运行评估失败')
  } finally {
    evalRunningId.value = 0
  }
}
function runSelectedOrFirstEval() {
  if (evalSets.value.length) runEvalSet(evalSets.value[0])
}
async function openEvalDrawer(e) {
  evalDetail.value = e
  evalRunQuestions.value = []
  if (e.lastRunId) {
    try {
      evalRunQuestions.value = await ragEvalDetail(e.lastRunId)
    } catch {}
  } else {
    evalRunQuestions.value = (e.cases || []).map(c => ({ q: c.q, expect: c.expect, hit: false, rank: 0, score: '—', latencyMs: 0 }))
  }
}
function removeEvalSet(e) {
  openDialog({
    title: '删除评估集',
    kind: 'confirm',
    danger: true,
    hint: `确认删除评估集「${e.name}」？`,
    apply: async () => {
      try {
        await ragEvalSetDelete(e.id)
        if (evalDetail.value?.id === e.id) evalDetail.value = null
        await loadEvalData()
        toast('评估集已删除')
      } catch (err) {
        toast((err && err.message) || '删除失败')
      }
    }
  })
}

/* ================= 通用轻量弹窗 ================= */
const dialog = ref(null)
const dialogInput = ref(null)
function openDialog(opts) {
  dialog.value = {
    kind: 'input', value: '', extraValue: '', placeholder: '', extraPlaceholder: '',
    hint: '', danger: false, options: [], ...opts
  }
  nextTick(() => dialogInput.value?.focus())
}
function closeDialog() { dialog.value = null }
async function confirmDialog() {
  const d = dialog.value
  if (!d) return
  if (d.kind !== 'confirm' && !String(d.value ?? '').trim()) {
    toast('请填写必填内容')
    return
  }
  const ret = d.apply ? await d.apply(String(d.value ?? '').trim(), String(d.extraValue ?? '').trim()) : undefined
  if (ret === false) return
  closeDialog()
}

/* ================= 页签数量徽标与生命周期 ================= */
const tabBadges = computed(() => ({
  overview: '',
  assets: spaceAssetDocs.value.length ? `${spaceAssetDocs.value.length}` : '',
  manage: `${kbs.value.length}`,
  query: evalSets.value.length ? `${evalSets.value.length}` : ''
}))

function onGlobalCtxSync() { activeLlm.value = currentLlm() || '' }

onMounted(async () => {
  window.addEventListener('resize', updateListHints)
  window.addEventListener('genai-ctx-changed', onGlobalCtxSync)
  document.addEventListener('click', closeDocMenu)
  await loadOverviewAndKbs()
  if (spaceId.value) loadSpaceAssets(spaceId.value)
  loadEvalData()
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', updateListHints)
  window.removeEventListener('genai-ctx-changed', onGlobalCtxSync)
  document.removeEventListener('click', closeDocMenu)
})
</script>

<style scoped>
.kbw {
  --accent: #0052d9; --accent-dark: #003cab; --soft: #ecf2fe; --soft-2: #f4f8ff;
  --line: #e7e7e7; --line2: #f0f0f0; --text: #1d2129; --muted: #4e5969; --faint: #86909c;
  --bg: transparent; --surface: #fff; --green: #2ba471; --orange: #e37318; --red: #e34d59; --blue: #0052d9;
  --shadow: 0 1px 2px rgba(16, 24, 40, .04), 0 1px 3px rgba(16, 24, 40, .03);
  height: 100%; min-height: 0; display: flex; flex-direction: column; position: relative;
  background: transparent; color: var(--text); font-size: 12.5px; overflow: hidden;
}

/* ---------- 紧凑单行顶栏 ---------- */
.kbw-topbar {
  flex: none; display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
  padding-bottom: 10px;
}
.kbw-brand { display: flex; align-items: baseline; gap: 8px; }
.kbw-brand h1 { margin: 0; font-size: 17px; font-weight: 700; letter-spacing: .1px; }
.kbw-brand-meta { font-size: 11.5px; color: var(--faint); font-variant-numeric: tabular-nums; }
.kbw-page-acts { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; min-width: 0; }

.kbw-seg {
  display: inline-flex; align-items: center; gap: 2px; padding: 3px;
  border-radius: 8px; background: #f2f3f5;
}
.kbw-seg button {
  display: inline-flex; align-items: center; gap: 5px; height: 28px; padding: 0 13px;
  border: 0; border-radius: 6px; background: transparent; color: var(--muted);
  font-size: 12.5px; cursor: pointer; white-space: nowrap;
  transition: background .15s, color .15s;
}
.kbw-seg button:hover { color: var(--text); }
.kbw-seg button.on { background: #fff; color: var(--text); font-weight: 600; box-shadow: 0 1px 3px rgba(16, 24, 40, .1); }
.kbw-seg button i {
  font-style: normal; font-size: 10.5px; color: var(--faint);
  background: #f2f3f5; border-radius: 8px; padding: 1px 5px; font-variant-numeric: tabular-nums;
}
.kbw-seg button.on i { background: var(--soft); color: var(--accent); }
.kbw-seg.sm { padding: 2px; border-radius: 7px; }
.kbw-seg.sm button { height: 24px; padding: 0 10px; font-size: 11.5px; }

.kbw-chip {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px;
  border-radius: 6px; font-size: 11px; border: 1px solid var(--line); background: #fff; color: var(--muted);
}
.kbw-chip.mini { height: 20px; font-size: 10.5px; }
.kbw-chip.blue { background: var(--soft); border-color: #c9dcff; color: var(--accent); }
.kbw-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; display: inline-block; flex: none; }
.kbw-dot.live { background: #34d399; box-shadow: 0 0 0 3px rgba(52, 211, 153, .2); }
.kbw-dot.ready { background: var(--green); }
.kbw-dot.parsing { background: var(--orange); }
.kbw-dot.error { background: var(--red); }

/* ---------- 按钮 ---------- */
.kbw-btn {
  height: 30px; padding: 0 12px; border-radius: 7px; border: 1px solid #dcdcdc;
  background: #fff; color: var(--text); font-size: 12px; font-weight: 500; cursor: pointer; white-space: nowrap;
  transition: border-color .15s, background .15s, color .15s;
}
.kbw-btn:hover:not(:disabled) { border-color: #b5c7ff; color: var(--accent); background: #fafcff; }
.kbw-btn.primary { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
.kbw-btn.primary:hover:not(:disabled) { background: var(--accent-dark); border-color: var(--accent-dark); color: #fff; }
.kbw-btn.on { background: var(--soft); border-color: #b5c7ff; color: var(--accent); }
.kbw-btn.sm { height: 26px; padding: 0 10px; font-size: 11.5px; border-radius: 6px; }
.kbw-btn.ghost { border-color: transparent; background: transparent; }
.kbw-btn.ghost:hover:not(:disabled) { background: var(--soft-2); }
.kbw-btn.danger { color: var(--red); border-color: #f5c2c7; background: #fff; }
.kbw-btn.danger:hover:not(:disabled) { color: #fff; background: var(--red); border-color: var(--red); }
.kbw-btn:disabled { opacity: .5; cursor: not-allowed; }
.kbw-link {
  border: 0; background: transparent; padding: 0; color: var(--accent); font-size: 12px;
  cursor: pointer; margin-right: 9px;
}
.kbw-link:last-child { margin-right: 0; }
.kbw-link:hover:not(:disabled) { text-decoration: underline; }
.kbw-link.danger { color: var(--red); }
.kbw-link:disabled { opacity: .45; cursor: not-allowed; }

/* ---------- 主画布与卡片 ---------- */
.kbw-main { flex: 1; min-width: 0; min-height: 0; overflow: auto; }
.kbw-pane { display: flex; flex-direction: column; gap: 10px; min-height: 100%; }
.kbw-pane-fill { height: 100%; min-height: 0; overflow: hidden; }
.kbw-card {
  background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
  box-shadow: var(--shadow); display: flex; flex-direction: column; min-width: 0;
}
.kbw-card-h {
  display: flex; align-items: center; gap: 7px; padding: 10px 14px; border-bottom: 1px solid var(--line2);
  font-size: 12.5px; font-weight: 600;
}
.kbw-card-h i {
  font-style: normal; font-size: 10.5px; color: var(--muted); background: #f2f3f5;
  border-radius: 9px; padding: 1px 6px;
}
.kbw-grow { flex: 1; min-height: 0; }
.kbw-grow-gap { flex: 1; }

/* ---------- 概览指标卡与趋势图 ---------- */
.kbw-ov-cards { display: grid; grid-template-columns: 1.3fr 1fr 1fr 1fr; gap: 10px; }
.kbw-ovx {
  display: flex; flex-direction: column; gap: 4px; min-width: 0;
  padding: 13px 16px; background: #fff; border: 1px solid var(--line); border-radius: 12px;
  box-shadow: var(--shadow); cursor: pointer; transition: border-color .16s, box-shadow .16s;
}
.kbw-ovx:hover { border-color: #c9dcff; box-shadow: 0 6px 16px rgba(16, 24, 40, .06); }
.kbw-ovx-label { font-size: 12px; color: var(--muted); }
.kbw-ovx-value {
  display: flex; align-items: baseline; gap: 4px;
  font-size: 25px; font-weight: 700; letter-spacing: -.5px; line-height: 1.15; font-variant-numeric: tabular-nums;
}
.kbw-ovx-value em { font-style: normal; font-size: 11px; font-weight: 500; color: var(--faint); }
.kbw-ovx-sub { font-size: 11.5px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-ovx-delta { margin-top: auto; font-size: 11px; color: var(--green); font-variant-numeric: tabular-nums; }
.kbw-ovx.dark { background: #181c24; border-color: #181c24; color: #fff; }
.kbw-ovx.dark .kbw-ovx-label { color: #a9adb5; }
.kbw-ovx.dark .kbw-ovx-sub { color: #8b909a; }
.kbw-ovx.dark .kbw-ovx-value em { color: #9aa0a8; }
.kbw-ovx-ok { margin-top: auto; display: inline-flex; align-items: center; gap: 6px; font-size: 11px; color: #6ee7b7; }
.kbw-ovx-alert {
  margin-top: auto; align-self: flex-start; display: inline-flex; align-items: center; gap: 6px;
  height: 24px; padding: 0 9px; border: 0; border-radius: 6px; cursor: pointer;
  background: rgba(227, 77, 89, .2); color: #ff9aa2; font-size: 11px;
}
.kbw-ovx-alert :deep(svg) { width: 12px; height: 12px; }

.kbw-ov2 { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr); gap: 10px; }
.kbw-ov2-trend, .kbw-ov2-kb { min-height: 290px; }
.kbw-ov-trend-h { flex-wrap: wrap; row-gap: 6px; }
.kbw-ov-tabs, .kbw-ov-range { display: flex; align-items: center; gap: 2px; padding: 2px; border-radius: 7px; background: #f2f3f5; }
.kbw-ov-tabs { flex-wrap: wrap; }
.kbw-ov-tabs button, .kbw-ov-range button {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px;
  border: 0; border-radius: 5px; background: transparent; color: var(--muted); font-size: 11px; cursor: pointer;
  white-space: nowrap;
}
.kbw-ov-tabs button i { width: 5px; height: 5px; border-radius: 50%; opacity: .55; }
.kbw-ov-tabs button.on, .kbw-ov-range button.on { background: #fff; color: var(--accent); font-weight: 600; box-shadow: 0 1px 2px rgba(0, 0, 0, .08); }
.kbw-ov-tabs button.on i { opacity: 1; }
.kbw-ov-trend-sum { display: flex; align-items: baseline; gap: 4px; padding: 8px 14px 0; font-variant-numeric: tabular-nums; }
.kbw-ov-trend-sum b { font-size: 19px; font-weight: 700; }
.kbw-ov-trend-sum span, .kbw-ov-trend-sum i { font-style: normal; font-size: 11px; color: var(--faint); }
.kbw-ov-mom { margin-left: auto; font-size: 10.5px; font-weight: 700; padding: 1px 6px; border-radius: 9px; }
.kbw-ov-mom.up { color: var(--green); background: #e8f8f1; }
.kbw-ov-mom.down { color: var(--red); background: #fdecee; }

.kbw-chart {
  flex: 1; min-height: 0; display: grid;
  grid-template-columns: 34px minmax(0, 1fr); grid-template-rows: minmax(0, 1fr) 16px;
  gap: 2px 6px; padding: 10px 14px 6px;
}
.kbw-chart-y { display: flex; flex-direction: column; justify-content: space-between; align-items: flex-end; font-size: 10.5px; color: var(--faint); font-variant-numeric: tabular-nums; }
.kbw-chart-plot { position: relative; min-height: 0; }
.kbw-chart-grid { position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: space-between; }
.kbw-chart-grid i { display: block; border-top: 1px dashed #edf0f5; }
.kbw-chart-svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.kbw-chart-dots { position: absolute; inset: 0; }
.kbw-chart-dots i, .kbw-chart-anchor {
  position: absolute; width: 7px; height: 7px; border-radius: 50%;
  background: #fff; border: 2px solid var(--accent); translate: -50% -50%;
}
.kbw-chart-guide { position: absolute; top: 0; bottom: 0; border-left: 1px dashed #cbd5e1; pointer-events: none; }
.kbw-chart-avg { position: absolute; left: 0; right: 0; border-top: 1px dashed #d0d7e2; pointer-events: none; }
.kbw-chart-avg span { position: absolute; right: 2px; top: -13px; font-size: 10px; color: var(--faint); background: #fff; padding: 0 3px; }
.kbw-chart-tip {
  position: absolute; top: 4px; z-index: 3; pointer-events: none;
  min-width: 112px; padding: 6px 9px; border-radius: 8px;
  background: rgba(24, 28, 36, .94); color: #fff; font-size: 10.5px;
}
.kbw-chart-tip > b { display: block; margin-bottom: 3px; color: #c9cdd4; }
.kbw-chart-tip > div { display: flex; align-items: center; gap: 5px; }
.kbw-chart-tip > div > i { width: 5px; height: 5px; border-radius: 50%; }
.kbw-chart-tip em { margin-left: auto; font-style: normal; font-weight: 700; }
.kbw-chart-x { grid-area: 2 / 2; display: flex; justify-content: space-between; font-size: 10.5px; color: var(--faint); }

.kbw-type-inline { display: flex; align-items: center; gap: 14px; padding: 10px 14px 6px; flex-wrap: wrap; }
.kbw-type-inline-row { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--muted); }
.kbw-type-inline-row i { width: 7px; height: 7px; border-radius: 2px; }
.kbw-type-inline-row b { font-weight: 600; color: var(--text); font-variant-numeric: tabular-nums; }
.kbw-type-bar { display: flex; height: 6px; border-radius: 4px; overflow: hidden; background: #eef2f8; margin: 0 14px 4px; }
.kbw-type-bar span { display: block; height: 100%; }
.kbw-ov-rank { flex: 1; padding: 6px 12px 10px; display: flex; flex-direction: column; gap: 6px; overflow: auto; }
.kbw-ov-rank-row { display: flex; align-items: center; gap: 7px; font-size: 11.5px; padding: 3px 4px; border-radius: 6px; }
.kbw-ov-rank-row:hover { background: #f7f9fc; }
.kbw-ov-rank-name { min-width: 90px; max-width: 145px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }
.kbw-ov-rank-track { flex: 1; min-width: 30px; height: 6px; border-radius: 3px; background: #eef2f8; overflow: hidden; }
.kbw-ov-rank-track i { display: block; height: 100%; background: var(--accent); border-radius: 3px; }
.kbw-ov-rank-row b { width: 44px; text-align: right; font-variant-numeric: tabular-nums; }
.kbw-ov-rank-row em { width: 58px; text-align: right; font-style: normal; font-size: 10.5px; color: var(--faint); font-variant-numeric: tabular-nums; }

/* ---------- 资产管理 ---------- */
.kbw-assets { flex: 1; min-height: 0; display: grid; grid-template-columns: 244px minmax(0, 1fr); gap: 10px; }
.kbw-assets-left { display: flex; flex-direction: column; min-height: 0; }
.kbw-col-nav, .kbw-col-detail { flex: 1; min-height: 0; overflow: hidden; position: relative; }
.kbw-list-fade {
  position: absolute; left: 1px; right: 1px; bottom: 1px; height: 24px; pointer-events: none;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0), #fff 80%);
}
.kbw-space-switch {
  display: flex; align-items: center; gap: 7px; padding: 9px 10px;
  border-bottom: 1px solid var(--line2); background: #fafbfd;
}
.kbw-space-ava { width: 28px; height: 28px; border-radius: 7px; display: grid; place-items: center; font-size: 13px; font-weight: 700; flex: none; }
.kbw-space-switch-main { display: flex; flex-direction: column; min-width: 0; flex: 1; }
.kbw-space-select {
  appearance: none; border: 0; background: transparent; padding-right: 12px;
  font-size: 12.5px; font-weight: 600; color: var(--text); cursor: pointer;
}
.kbw-space-select:focus { outline: none; color: var(--accent); }
.kbw-space-switch-main i { font-style: normal; font-size: 10.5px; color: var(--faint); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kbw-tree-search { display: flex; align-items: center; gap: 4px; padding: 6px 8px; border-bottom: 1px solid var(--line2); }
.kbw-tree-empty { padding: 18px 8px; text-align: center; font-size: 11px; color: var(--faint); }

.kbw-path-list { flex: 1; min-height: 0; padding: 4px 6px; display: flex; flex-direction: column; gap: 1px; overflow: auto; }
.kbw-path-row {
  display: flex; align-items: center; gap: 6px; padding: 6px 8px; border: 1px solid transparent;
  border-radius: 7px; background: transparent; cursor: pointer; text-align: left;
}
.kbw-path-row:hover { background: #f7f9fc; }
.kbw-path-row.active { background: var(--soft); border-color: #c9dcff; }
.kbw-path-caret { width: 14px; height: 16px; display: grid; place-items: center; color: #9aa4b2; flex: none; }
.kbw-path-caret :deep(svg) { width: 12px; height: 12px; }
.kbw-path-ico { width: 22px; height: 22px; border-radius: 6px; display: grid; place-items: center; color: var(--muted); flex: none; }
.kbw-path-ico :deep(svg) { width: 14px; height: 14px; }
.kbw-path-row.active .kbw-path-ico, .kbw-path-row.active .kbw-path-name { color: var(--accent); font-weight: 600; }
.kbw-path-name { flex: 1; min-width: 0; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-path-count { font-size: 11px; color: var(--faint); font-variant-numeric: tabular-nums; }
.kbw-path-add { width: 18px; height: 18px; display: grid; place-items: center; border-radius: 4px; color: var(--faint); opacity: 0; }
.kbw-path-add :deep(svg) { width: 11px; height: 11px; }
.kbw-path-row:hover .kbw-path-add { opacity: 1; }
.kbw-path-add:hover { background: #fff; color: var(--accent); }

.kbw-detail-head { display: flex; align-items: center; gap: 8px; padding: 9px 14px; border-bottom: 1px solid var(--line2); }
.kbw-detail-title { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.kbw-detail-crumb { font-size: 11px; color: var(--faint); }
.kbw-crumb-sep { margin: 0 4px; }
.kbw-crumb-link { cursor: pointer; color: var(--muted); }
.kbw-crumb-link:hover { color: var(--accent); }
.kbw-title-line { display: flex; align-items: baseline; gap: 8px; min-width: 0; }
.kbw-title-line > b { font-size: 13.5px; font-weight: 700; }
.kbw-title-meta { font-size: 11px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.kbw-detail-links { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 7px 14px; border-bottom: 1px solid var(--line2); }
.kbw-links-t { font-size: 11px; color: var(--faint); }
.kbw-kb-pill {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px;
  border-radius: 6px; border: 1px solid #dce6f7; background: #f7faff; color: var(--accent);
  font-size: 11px; cursor: pointer;
}
.kbw-kb-pill.active { background: var(--accent); border-color: var(--accent); color: #fff; }
.kbw-kb-pill :deep(svg) { width: 11px; height: 11px; }
.kbw-kb-pill.add { color: var(--muted); background: #fff; border-style: dashed; border-color: #dcdcdc; }
.kbw-pill-x { font-style: normal; margin-left: 2px; opacity: .7; }
.kbw-pill-x:hover { opacity: 1; color: var(--red); }

.kbw-batch-bar { display: inline-flex; align-items: center; gap: 6px; }
.kbw-batch-n {
  height: 24px; padding: 0 8px; border-radius: 6px; display: inline-flex; align-items: center;
  background: var(--soft); color: var(--accent); font-size: 11.5px; font-weight: 600;
}

.kbw-doc-cell { display: flex; align-items: center; gap: 8px; min-width: 0; }
.kbw-file {
  width: 32px; height: 20px; border-radius: 4px; flex: none; font-size: 10px; font-weight: 700;
  display: grid; place-items: center; color: var(--accent); background: var(--soft);
}
.kbw-doc-name { display: flex; flex-direction: column; min-width: 0; }
.kbw-doc-name b { font-size: 12px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-doc-name i { font-size: 10.5px; font-style: normal; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-detail-foot { padding: 7px 14px; border-top: 1px solid var(--line2); background: #fafbfd; font-size: 11px; color: var(--faint); }

/* ---------- 通用输入与表格 ---------- */
.kbw-input, .kbw-select {
  height: 30px; padding: 0 10px; border: 1px solid #dcdcdc; border-radius: 7px;
  background: #fff; color: var(--text); font-size: 12px; outline: none; min-width: 0;
}
.kbw-input:focus, .kbw-select:focus, .kbw-textarea:focus { border-color: var(--accent); box-shadow: 0 0 0 2px rgba(0, 82, 217, .1); }
.kbw-input.sm { height: 26px; font-size: 11.5px; }
.kbw-input.full-w { width: 100%; }
.kbw-input.lg { height: 34px; flex: 1; font-size: 13px; }
.kbw-select.sm { height: 26px; font-size: 11.5px; padding: 0 8px; }
.kbw-textarea {
  width: 100%; padding: 7px 10px; border: 1px solid #dcdcdc; border-radius: 7px;
  font-size: 12.5px; line-height: 1.55; font-family: inherit; resize: vertical; outline: none;
}
.kbw-textarea.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; }

.kbw-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 9px 14px; border-bottom: 1px solid var(--line2); }
.kbw-toolbar .kbw-input { width: 200px; }
.kbw-muted { color: var(--muted); }
.kbw-faint { color: var(--faint); font-size: 11px; }
.kbw-mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; color: var(--muted); }
.kbw-empty { padding: 32px 12px; text-align: center; color: var(--faint); font-size: 12px; }
.kbw-empty.tall { padding: 54px 16px; }
.kbw-empty-hint { display: block; margin-top: 5px; font-size: 11px; color: #a9aeb8; }
.kbw-empty-drop { cursor: pointer; }
.kbw-empty-drop:hover { color: var(--accent); }
.kbw-loading { padding: 36px; text-align: center; color: var(--muted); font-size: 12px; }

.kbw-table-wrap { overflow: auto; flex: 1; min-height: 0; position: relative; }
.kbw-table { width: 100%; border-collapse: collapse; }
.kbw-table th {
  position: sticky; top: 0; z-index: 1; height: 36px; text-align: left; font-size: 11.5px; font-weight: 600;
  color: var(--muted); background: #f7f8fa; padding: 0 12px; border-bottom: 1px solid var(--line); white-space: nowrap;
}
.kbw-table td { padding: 9px 12px; border-bottom: 1px solid var(--line2); font-size: 12.5px; vertical-align: middle; }
.kbw-table tbody tr:hover td { background: #fafcff; }
.kbw-table tbody tr.is-sel td { background: #f2f7ff; }
.kbw-table .num { text-align: right; font-variant-numeric: tabular-nums; }
.kbw-table .w-check { width: 34px; text-align: center; padding-right: 0; }
.kbw-table .w-name { min-width: 190px; }
.kbw-table .w-act { width: 118px; text-align: right; white-space: nowrap; }
.kbw-table .w-act-wide { width: 232px; text-align: right; white-space: nowrap; }
.kbw-table .th-sort { cursor: pointer; user-select: none; }

.kbw-flow { display: flex; flex-direction: column; min-height: 0; }
.kbw-flow-head { display: flex; align-items: center; gap: 8px; padding: 11px 14px; border-bottom: 1px solid var(--line2); }
.kbw-flow-head b { font-size: 13.5px; font-weight: 700; }
.kbw-flow-head i { font-style: normal; font-size: 11px; color: var(--muted); background: #f2f3f5; border-radius: 9px; padding: 1px 7px; }
.kbw-kb-name { font-size: 12.5px; font-weight: 600; color: var(--text); }
.kbw-kb-name.is-link:hover { color: var(--accent); text-decoration: underline; }
.kbw-kb-desc { font-size: 11px; color: var(--faint); margin-top: 2px; }

.kbw-badge {
  display: inline-block; font-size: 11px; font-weight: 500; padding: 1px 7px; border-radius: 5px;
  background: #f2f3f5; color: var(--muted); white-space: nowrap;
}
.kbw-badge.mini { font-size: 10px; padding: 0 5px; }
.kbw-badge.blue { background: var(--soft); color: var(--accent); }
.kbw-badge.gold { background: #fef3c7; color: #b45309; }
.kbw-badge.pink { background: #f3e8ff; color: #7c3aed; }
.kbw-badge.soft { background: #f2f3f5; color: var(--muted); }
.kbw-badge.ok { background: #e8f8f1; color: var(--green); }
.kbw-badge.warn { background: #fff7e8; color: var(--orange); }
.kbw-badge.danger { background: #fdecee; color: var(--red); }

.kbw-status-col { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.kbw-status { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; white-space: nowrap; }
.kbw-status.ready { color: var(--green); }
.kbw-status.parsing { color: var(--orange); }
.kbw-status.error { color: var(--red); }
.kbw-vec-pill {
  height: 20px; padding: 0 6px; border-radius: 4px; border: 1px solid #dce6f7;
  background: #f7faff; color: var(--accent); font-size: 10.5px; cursor: pointer;
}
.kbw-vec-pill:hover:not(:disabled) { border-color: var(--accent); background: var(--soft); }

.kbw-pager { display: flex; align-items: center; gap: 8px; padding: 8px 14px; border-top: 1px solid var(--line2); font-size: 11.5px; color: var(--muted); }
.kbw-filter-chip { gap: 4px; background: var(--soft); color: var(--accent); border-color: #c9dcff; }
.kbw-filter-clear { border: 0; background: transparent; color: var(--muted); font-size: 11px; cursor: pointer; text-decoration: underline; }
.kbw-chip-x { border: 0; background: transparent; color: inherit; cursor: pointer; font-size: 12px; padding: 0 2px; }

/* ---------- 知识编辑工作台 ---------- */
.kbw-editor-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.kbw-back {
  height: 28px; padding: 0 10px; border: 1px solid #dcdcdc; border-radius: 7px;
  background: #fff; color: var(--text); font-size: 12px; cursor: pointer;
}
.kbw-back:hover { border-color: var(--accent); color: var(--accent); }
.kbw-editor-crumb { font-size: 12px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.kbw-editor { flex: 1; min-height: 0; display: grid; grid-template-columns: 230px minmax(0, 1fr); gap: 10px; }
.kbw-edit-tree, .kbw-edit-main { min-height: 360px; overflow: hidden; }
.kbw-edit-kb { padding: 8px 10px; border-bottom: 1px solid var(--line2); }
.kbw-tree { flex: 1; min-height: 0; padding: 6px; overflow: auto; display: flex; flex-direction: column; gap: 2px; }
.kbw-tree-row {
  display: flex; align-items: center; gap: 7px; height: 32px; padding: 0 8px;
  border: 0; border-radius: 6px; background: transparent; cursor: pointer; text-align: left;
}
.kbw-tree-row:hover { background: #f7f9fc; }
.kbw-tree-row.active { background: var(--soft); color: var(--accent); font-weight: 600; }
.kbw-tree-caret { width: 15px; display: grid; place-items: center; color: var(--faint); flex: none; }
.kbw-tree-caret :deep(svg) { width: 13px; height: 13px; }
.kbw-tree-name { flex: 1; min-width: 0; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-tree-count { font-size: 10.5px; color: var(--faint); font-variant-numeric: tabular-nums; }

.kbw-edit-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 10px 14px; border-bottom: 1px solid var(--line2); }
.kbw-edit-head b { font-size: 13.5px; margin-right: 8px; }
.kbw-edit-head-acts { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.kbw-chunkbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 7px 14px; border-bottom: 1px solid var(--line2); }
.kbw-view-tab {
  border: 0; background: transparent; padding: 4px 2px; font-size: 12px; color: var(--muted); cursor: pointer; position: relative;
}
.kbw-view-tab.active { color: var(--accent); font-weight: 600; }
.kbw-view-tab.active::after { content: ''; position: absolute; left: 0; right: 0; bottom: -7px; height: 2px; background: var(--accent); }

.kbw-chunk-list { flex: 1; min-height: 0; padding: 10px; overflow: auto; display: flex; flex-direction: column; gap: 7px; }
.kbw-chunk {
  display: flex; gap: 10px; padding: 10px 12px; border: 1px solid var(--line2); border-radius: 8px;
  background: #fff; cursor: pointer; transition: border-color .15s;
}
.kbw-chunk:hover { border-color: #c9dcff; }
.kbw-chunk.active { border-color: var(--accent); background: var(--soft-2); }
.kbw-chunk.off { opacity: .62; background: #fafafa; }
.kbw-chunk-side { display: flex; flex-direction: column; gap: 3px; width: 66px; flex: none; }
.kbw-chunk-idx { font-size: 11.5px; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
.kbw-chunk-score { font-size: 10.5px; color: var(--faint); }
.kbw-chunk-hit { font-size: 10px; color: var(--green); }
.kbw-chunk-body { flex: 1; min-width: 0; }
.kbw-chunk-title { font-size: 12px; font-weight: 600; margin-bottom: 4px; }
.kbw-chunk-body p { margin: 0; font-size: 12px; line-height: 1.65; color: #272e3b; white-space: pre-wrap; }
.kbw-chunk-qa { margin-top: 6px; padding: 6px 8px; border-radius: 6px; background: #f7f9fc; font-size: 11.5px; color: var(--muted); }
.kbw-chunk-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
.kbw-chunk-acts { display: flex; flex-direction: column; gap: 4px; flex: none; }

.kbw-raw-view { flex: 1; min-height: 0; padding: 12px 14px; overflow: auto; display: flex; flex-direction: column; gap: 8px; }
.kbw-raw-para { padding: 8px 10px; border-radius: 7px; border: 1px dashed var(--line2); line-height: 1.7; font-size: 12px; cursor: pointer; white-space: pre-wrap; }
.kbw-raw-para:hover, .kbw-raw-para.highlight { background: #fffbeb; border-color: #f59e0b; }
.kbw-raw-badge { display: inline-block; margin-right: 6px; padding: 0 5px; border-radius: 4px; background: var(--soft); color: var(--accent); font-size: 10.5px; font-weight: 700; }

.kbw-icon-btn {
  width: 24px; height: 24px; display: grid; place-items: center; border: 1px solid transparent;
  border-radius: 6px; background: transparent; color: var(--faint); cursor: pointer;
}
.kbw-icon-btn :deep(svg) { width: 13px; height: 13px; }
.kbw-icon-btn:hover, .kbw-icon-btn.on { background: var(--soft); border-color: #c9dcff; color: var(--accent); }
.kbw-icon-btn.danger:hover { background: #fdecee; border-color: #f5c2c7; color: var(--red); }
.kbw-more { width: 20px; height: 20px; border: 0; background: transparent; color: var(--faint); border-radius: 4px; display: inline-grid; place-items: center; cursor: pointer; vertical-align: middle; }
.kbw-more :deep(svg) { width: 13px; height: 13px; }
.kbw-more:hover { background: #f2f3f5; color: var(--text); }

/* ---------- 检索与评估 ---------- */
.kbw-subbar { display: flex; align-items: center; gap: 8px; }
.kbw-check { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: var(--text); cursor: pointer; white-space: nowrap; }
.kbw-check input { width: 14px; height: 14px; accent-color: var(--accent); cursor: pointer; }

.kbw-degrade-bar {
  padding: 8px 12px; border-radius: 8px; background: #fff7e8; border: 1px solid #ffd591;
  color: #ad6800; font-size: 12px;
}
.kbw-ans-txt { margin: 0; font-size: 12.5px; line-height: 1.75; color: #1d2129; white-space: pre-wrap; }
.kbw-ans-warn { margin: 0; font-size: 12px; color: var(--orange); }
.kbw-cites { margin-top: 9px; display: flex; flex-wrap: wrap; gap: 6px; }
.kbw-cite { display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 5px; background: #f7f8fa; font-size: 11px; color: var(--muted); }
.kbw-cite.on, .kbw-cite:hover { background: var(--soft); color: var(--accent); }
.kbw-cite-no { font-weight: 700; color: var(--accent); }
.kbw-cite-name { max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 首屏：居中大搜索框（搜索引擎式） */
.kbw-se-hero {
  flex: 1; min-height: 420px; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 16px; padding: 24px 16px 56px;
}
.kbw-se-brand { display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center; }
.kbw-se-mark {
  width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center;
  background: var(--soft); color: var(--accent); margin-bottom: 2px;
}
.kbw-se-mark :deep(svg) { width: 21px; height: 21px; }
.kbw-se-brand h2 { margin: 0; font-size: 27px; letter-spacing: .5px; font-weight: 700; color: var(--text); }
.kbw-se-brand p { margin: 0; font-size: 12px; color: var(--faint); }

.kbw-se-box {
  width: min(680px, 100%); display: flex; align-items: center; gap: 8px;
  padding: 6px 6px 6px 14px; border-radius: 26px; background: #fff;
  border: 1px solid #dfe3ea; box-shadow: 0 1px 2px rgba(16, 24, 40, .04), 0 8px 24px rgba(16, 24, 40, .06);
  transition: border-color .16s, box-shadow .16s;
}
.kbw-se-box:focus-within { border-color: #a9c2f5; box-shadow: 0 2px 6px rgba(0, 82, 217, .1), 0 12px 30px rgba(16, 24, 40, .09); }
.kbw-se-box.sm { width: 100%; border-radius: 20px; padding: 3px 4px 3px 12px; box-shadow: none; }
.kbw-se-box-ico { display: grid; place-items: center; color: var(--faint); flex: none; }
.kbw-se-box-ico :deep(svg) { width: 16px; height: 16px; }
.kbw-se-input {
  flex: 1; min-width: 0; height: 34px; border: 0; outline: none; background: transparent;
  font-size: 14px; color: var(--text);
}
.kbw-se-box.sm .kbw-se-input { height: 30px; font-size: 13px; }
.kbw-se-input::placeholder { color: #a9b0bd; }
.kbw-se-go {
  flex: none; height: 36px; padding: 0 20px; border: 0; border-radius: 18px;
  background: var(--accent); color: #fff; font-size: 13px; font-weight: 600; cursor: pointer;
}
.kbw-se-box.sm .kbw-se-go { height: 30px; padding: 0 14px; border-radius: 15px; font-size: 12px; }
.kbw-se-go:hover:not(:disabled) { background: var(--accent-dark); }
.kbw-se-go:disabled { opacity: .5; cursor: not-allowed; }

.kbw-se-scope { width: 100%; max-width: 720px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: center; }
.kbw-se-scope > select { max-width: 190px; }
.kbw-se-scope-sep { width: 1px; height: 16px; background: var(--line); }
.kbw-se-tips { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; justify-content: center; font-size: 11.5px; color: var(--faint); }
.kbw-se-tips button {
  border: 1px solid var(--line); background: #fff; border-radius: 14px; padding: 3px 11px;
  font-size: 11.5px; color: var(--muted); cursor: pointer;
}
.kbw-se-tips button:hover { border-color: #b5c7ff; color: var(--accent); background: #fafcff; }

/* 结果页：顶部搜索条 + 结果 + 右侧筛选 */
.kbw-se { display: flex; flex-direction: column; gap: 10px; }
.kbw-se-top { position: sticky; top: 0; z-index: 6; display: flex; align-items: center; gap: 8px; background: #fff; padding: 6px 0; }
.kbw-se-top .kbw-se-box { flex: 1 1 auto; min-width: 0; max-width: 720px; }
.kbw-se-home {
  flex: none; height: 32px; padding: 0 13px; border: 1px solid var(--line); border-radius: 16px;
  background: #fff; font-size: 12px; color: var(--muted); cursor: pointer;
}
.kbw-se-home:hover { border-color: #b5c7ff; color: var(--accent); }
.kbw-se-stat { font-size: 12px; color: var(--faint); padding: 0 2px; }
.kbw-se-stat b { color: var(--text); }

.kbw-se-body { display: grid; grid-template-columns: minmax(0, 1fr) 226px; gap: 14px; align-items: start; }
.kbw-se-main { display: flex; flex-direction: column; gap: 10px; min-width: 0; }

/* AI 概览 */
.kbw-se-ai {
  border: 1px solid #d6e2f8; border-radius: 12px; background: linear-gradient(180deg, #f7faff, #fff 60%);
  padding: 11px 14px 12px;
}
.kbw-se-ai-head { display: flex; align-items: center; gap: 7px; margin-bottom: 7px; }
.kbw-se-ai-badge { display: grid; place-items: center; width: 22px; height: 22px; border-radius: 7px; background: var(--soft); color: var(--accent); }
.kbw-se-ai-badge :deep(svg) { width: 14px; height: 14px; }
.kbw-se-ai-head b { font-size: 12.5px; }
.kbw-se-ai-hint { font-size: 10.5px; color: var(--faint); }

/* 结果条目 */
.kbw-se-res {
  border: 1px solid var(--line2); border-radius: 10px; padding: 11px 14px 12px;
  background: #fff; cursor: pointer; transition: border-color .15s, box-shadow .15s;
}
.kbw-se-res:hover, .kbw-se-res.on { border-color: #b5c7ff; box-shadow: 0 2px 10px rgba(0, 82, 217, .06); }
.kbw-se-res-src { display: flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--muted); overflow: hidden; white-space: nowrap; }
.kbw-se-fav {
  width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; flex: none;
  background: var(--soft); color: var(--accent); font-size: 10px; font-weight: 700;
}
.kbw-se-res-kb { color: var(--text); font-weight: 600; }
.kbw-se-res-sep { color: #c2c8d2; }
.kbw-se-res-title { margin: 6px 0 0; font-size: 15px; font-weight: 600; color: var(--accent); line-height: 1.4; }
.kbw-se-res-text {
  margin: 5px 0 0; font-size: 12.5px; line-height: 1.7; color: #3c4351;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
}
.kbw-se-res-foot { display: flex; align-items: center; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
.kbw-se-score {
  font-size: 11px; font-weight: 700; color: var(--green); background: #e8f8f1;
  border-radius: 4px; padding: 1px 7px; font-variant-numeric: tabular-nums;
}
.kbw-se-mini {
  font-size: 10.5px; color: var(--muted); background: #f2f3f5;
  border-radius: 4px; padding: 1px 6px; font-variant-numeric: tabular-nums;
}

/* 加载骨架与空态 */
.kbw-se-skel { display: flex; flex-direction: column; gap: 10px; }
.kbw-se-skel-item { border: 1px solid var(--line2); border-radius: 10px; padding: 13px 14px; display: flex; flex-direction: column; gap: 8px; }
.kbw-se-skel-item span { display: block; height: 10px; border-radius: 5px; background: linear-gradient(90deg, #f1f3f7 25%, #e8ebf2 37%, #f1f3f7 63%); background-size: 400% 100%; animation: kbw-shimmer 1.3s ease infinite; }
.kbw-se-skel-item .l1 { width: 32%; }
.kbw-se-skel-item .l2 { width: 76%; }
.kbw-se-skel-item .l3 { width: 58%; }
@keyframes kbw-shimmer { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }
.kbw-se-none {
  border: 1px dashed var(--line); border-radius: 10px; padding: 34px 16px; background: #fbfcfe;
  display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center;
}
.kbw-se-none b { font-size: 13px; }
.kbw-se-none span { font-size: 11.5px; color: var(--faint); max-width: 460px; line-height: 1.6; }
.kbw-se-none.is-error { border-color: #f3c6ca; background: #fffafa; }
.kbw-se-none.is-error b { color: var(--red); }
.kbw-se-none.is-error span { color: #a3424c; }

/* 右侧筛选栏 */
.kbw-se-side { display: flex; flex-direction: column; gap: 10px; position: sticky; top: 4px; }
.kbw-se-side-card { border: 1px solid var(--line); border-radius: 10px; background: #fff; padding: 10px 12px; display: flex; flex-direction: column; gap: 7px; }
.kbw-se-side-h { font-size: 11.5px; font-weight: 700; color: var(--muted); }
.kbw-se-side-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11.5px; color: var(--muted); }
.kbw-se-side-row .kbw-select { max-width: 128px; }
.kbw-se-radio {
  display: flex; align-items: center; gap: 7px; border: 0; background: transparent; padding: 3px 0;
  font-size: 12px; color: var(--text); text-align: left; cursor: pointer;
}
.kbw-se-radio i { width: 13px; height: 13px; border-radius: 50%; border: 1.5px solid #c9cfda; flex: none; }
.kbw-se-radio.on { color: var(--accent); font-weight: 600; }
.kbw-se-radio.on i { border-color: var(--accent); border-width: 4px; }

/* 检索进度与阶段 */
.kbw-prog { gap: 8px; }
.kbw-prog-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.kbw-prog-chip { font-size: 10.5px; padding: 1px 7px; border-radius: 9px; background: #f2f3f5; color: var(--muted); }
.kbw-prog-chip.running { background: var(--soft); color: var(--accent); }
.kbw-prog-chip.done { background: #e8f8f1; color: var(--green); }
.kbw-prog-chip.error { background: #fdecee; color: var(--red); }
.kbw-prog-bar { height: 6px; border-radius: 3px; background: #eef2f8; overflow: hidden; }
.kbw-prog-bar i { display: block; height: 100%; border-radius: 3px; background: var(--accent); transition: width .3s ease; }
.kbw-prog-bar i.done { background: var(--green); }
.kbw-prog-bar i.error { background: var(--red); }
.kbw-prog-meta { display: flex; align-items: center; justify-content: space-between; font-size: 11px; color: var(--faint); font-variant-numeric: tabular-nums; }
.kbw-prog-meta b { color: var(--text); }
.kbw-steps { list-style: none; margin: 2px 0 0; padding: 0; display: flex; flex-direction: column; }
.kbw-steps li { display: flex; align-items: flex-start; gap: 8px; padding: 5px 0; position: relative; }
.kbw-steps li + li::before { content: ''; position: absolute; left: 11px; top: -4px; width: 1px; height: 9px; background: var(--line); }
.kbw-step-logo {
  width: 23px; height: 23px; border-radius: 7px; display: grid; place-items: center;
  flex: none; background: #f2f3f5; color: var(--faint); transition: background .2s, color .2s;
}
.kbw-step-logo :deep(svg) { width: 13px; height: 13px; }
.kbw-steps li.doing .kbw-step-logo { background: var(--soft); color: var(--accent); }
.kbw-steps li.done .kbw-step-logo { background: #e8f8f1; color: var(--green); }
.kbw-steps li.fail .kbw-step-logo { background: #fdecee; color: var(--red); }
.kbw-step-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.kbw-step-main b { font-size: 12px; font-weight: 500; color: var(--muted); }
.kbw-steps li.doing .kbw-step-main b { color: var(--text); font-weight: 600; }
.kbw-steps li.done .kbw-step-main b { color: var(--text); }
.kbw-step-main small { font-size: 10.5px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-step-flag { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--faint); flex: none; padding-top: 2px; }
.kbw-step-flag i { width: 6px; height: 6px; border-radius: 50%; background: #c9cfda; flex: none; }
.kbw-steps li.doing .kbw-step-flag { color: var(--accent); }
.kbw-steps li.doing .kbw-step-flag i {
  width: 7px; height: 7px; background: transparent; border: 1.5px solid var(--accent);
  border-top-color: transparent; animation: kbw-spin .7s linear infinite;
}
.kbw-steps li.done .kbw-step-flag { color: var(--green); }
.kbw-steps li.done .kbw-step-flag i { background: var(--green); }
.kbw-steps li.skip .kbw-step-flag { color: #a9b0bd; }
.kbw-steps li.fail .kbw-step-flag { color: var(--red); }
.kbw-steps li.fail .kbw-step-flag i { background: var(--red); }
@keyframes kbw-spin { to { transform: rotate(360deg); } }

.kbw-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.kbw-stat { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 11px 14px; display: flex; flex-direction: column; gap: 3px; }
.kbw-stat-top { display: flex; align-items: center; justify-content: space-between; }
.kbw-stat-label { font-size: 11.5px; color: var(--muted); }
.kbw-stat-ico { width: 24px; height: 24px; border-radius: 6px; display: grid; place-items: center; background: #f2f3f5; color: var(--muted); }
.kbw-stat-ico :deep(svg) { width: 14px; height: 14px; }
.kbw-stat-ico.up { background: #e8f8f1; color: var(--green); }
.kbw-stat-value { font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
.kbw-stat-sub { font-size: 11px; color: var(--faint); }
.kbw-progress { display: flex; align-items: center; gap: 7px; min-width: 110px; position: relative; }
.kbw-progress::before { content: ''; flex: 1; height: 6px; border-radius: 3px; background: #eef2f8; }
.kbw-progress-bar { position: absolute; left: 0; top: 50%; transform: translateY(-50%); height: 6px; border-radius: 3px; background: var(--accent); max-width: calc(100% - 38px); }
.kbw-progress b { width: 34px; text-align: right; font-size: 11px; font-variant-numeric: tabular-nums; }

/* ---------- 抽屉、弹窗与菜单 ---------- */
.kbw-drawer-mask { position: fixed; inset: 0; z-index: 80; background: rgba(15, 23, 42, .26); }
.kbw-drawer {
  position: fixed; top: 0; right: 0; bottom: 0; z-index: 81; width: 360px; max-width: 92vw;
  display: flex; flex-direction: column; background: #fff; border-left: 1px solid var(--line);
  box-shadow: -8px 0 32px rgba(15, 23, 42, .12);
}
.kbw-drawer.wide { width: 480px; }
.kbw-drawer-head { display: flex; align-items: center; justify-content: space-between; padding: 13px 16px; border-bottom: 1px solid var(--line2); }
.kbw-drawer-head b { font-size: 14px; }
.kbw-drawer-x { width: 24px; height: 24px; border: 0; border-radius: 6px; background: transparent; color: var(--muted); font-size: 17px; cursor: pointer; }
.kbw-drawer-x:hover { background: #f2f3f5; }
.kbw-drawer-body { flex: 1; min-height: 0; overflow: auto; padding: 10px 16px; }
.kbw-preview-drawer-body { display: flex; flex-direction: column; gap: 8px; }
.kbw-drawer-foot { display: flex; justify-content: flex-end; gap: 8px; padding: 11px 16px; border-top: 1px solid var(--line2); }
.kbw-prop { padding: 6px 0; display: flex; flex-direction: column; gap: 5px; }
.kbw-prop label { font-size: 11.5px; color: var(--muted); display: flex; justify-content: space-between; }
.kbw-prop input[type="range"] { width: 100%; accent-color: var(--accent); }
.kbw-sub-h { margin: 10px 0 6px; padding-top: 8px; border-top: 1px solid var(--line2); font-size: 11.5px; font-weight: 700; color: var(--muted); }
.kbw-tag { display: inline-flex; align-items: center; gap: 3px; font-size: 10.5px; color: var(--accent); background: var(--soft); border-radius: 4px; padding: 1px 6px; }
.kbw-tag i { cursor: pointer; font-style: normal; }
.kbw-tag-edit { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; border: 1px solid #dcdcdc; border-radius: 7px; padding: 5px 8px; }
.kbw-tag-input { border: 0; outline: none; font-size: 11.5px; width: 84px; }

.kbw-eval-mini-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.kbw-eval-mini-row > div { padding: 8px 10px; border-radius: 7px; background: #f7f8fa; display: flex; flex-direction: column; gap: 2px; }
.kbw-eval-mini-row span { font-size: 11px; color: var(--faint); }
.kbw-eval-mini-row b { font-size: 15px; }
.kbw-q-row { display: flex; align-items: flex-start; gap: 8px; padding: 8px 0; border-bottom: 1px dashed var(--line2); font-size: 12px; }
.kbw-q-row i { width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; font-style: normal; font-size: 10px; flex: none; margin-top: 2px; }
.kbw-q-row i.ok { background: #e8f8f1; color: var(--green); }
.kbw-q-row i.miss { background: #fdecee; color: var(--red); }
.kbw-q-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.kbw-q-main b { font-weight: 500; color: var(--text); }
.kbw-q-main small { font-size: 11px; color: var(--faint); }
.kbw-q-row em { font-style: normal; color: var(--muted); font-variant-numeric: tabular-nums; }

.kbw-modal-mask { position: fixed; inset: 0; z-index: 90; padding: 16px; background: rgba(15, 23, 42, .34); display: grid; place-items: center; }
.kbw-modal {
  width: 360px; max-width: 100%; max-height: 88vh; overflow: auto;
  padding: 15px 18px; border-radius: 12px; background: #fff;
  box-shadow: 0 24px 60px rgba(15, 23, 42, .25); display: flex; flex-direction: column; gap: 10px;
}
.kbw-modal.wide { width: 560px; }
.kbw-modal-head { display: flex; align-items: center; justify-content: space-between; }
.kbw-modal-head b, .kbw-modal > b { font-size: 14px; font-weight: 700; }
.kbw-modal-hint { margin: 0; font-size: 12px; color: var(--muted); line-height: 1.55; }
.kbw-grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.kbw-field { display: flex; flex-direction: column; gap: 5px; }
.kbw-field label { font-size: 12px; font-weight: 600; color: var(--muted); }
.kbw-upload-pick {
  padding: 16px; border: 1.5px dashed #b5c7ff; border-radius: 9px; background: #f7faff;
  text-align: center; cursor: pointer; display: flex; flex-direction: column; gap: 4px;
}
.kbw-upload-pick b { font-size: 12.5px; color: var(--accent); }
.kbw-upload-pick span { font-size: 11px; color: var(--faint); }
.kbw-preview-box { border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; background: #fafbfd; }
.kbw-preview-head { font-size: 11.5px; color: var(--muted); margin-bottom: 6px; }
.kbw-preview-list { max-height: 150px; overflow: auto; display: flex; flex-direction: column; gap: 5px; }
.kbw-preview-item { font-size: 11.5px; color: var(--text); padding: 5px 7px; background: #fff; border-radius: 5px; border: 1px solid var(--line2); }
.kbw-modal-acts { display: flex; align-items: center; justify-content: flex-end; gap: 8px; margin-top: 4px; }

.kbw-drop {
  position: absolute; inset: 6px; z-index: 3; display: grid; place-content: center; justify-items: center;
  gap: 4px; border: 1.5px dashed var(--accent); border-radius: 10px;
  background: rgba(255, 255, 255, .94); color: var(--accent); pointer-events: none;
}
.kbw-doc-menu, .kbw-link-menu {
  position: fixed; z-index: 85; width: 160px; padding: 5px;
  background: #fff; border: 1px solid var(--line); border-radius: 9px;
  box-shadow: 0 12px 28px rgba(15, 23, 42, .16); display: flex; flex-direction: column;
}
.kbw-link-menu { width: 186px; max-height: 220px; overflow: auto; }
.kbw-doc-menu > b, .kbw-link-menu > b {
  padding: 4px 8px 6px; margin-bottom: 3px; border-bottom: 1px solid var(--line2);
  font-size: 11px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-doc-menu button, .kbw-link-menu button {
  border: 0; background: transparent; text-align: left; padding: 6px 8px; border-radius: 6px;
  font-size: 12px; color: var(--text); cursor: pointer;
}
.kbw-doc-menu button:hover, .kbw-link-menu button:hover { background: var(--soft); color: var(--accent); }
.kbw-doc-menu button.danger { color: var(--red); }
.kbw-link-empty { padding: 6px 8px; font-size: 11px; color: var(--faint); }

.kbw-tip {
  position: fixed; left: 50%; bottom: 26px; transform: translateX(-50%); z-index: 98;
  background: #181c24; color: #fff; font-size: 12px; padding: 8px 15px; border-radius: 8px;
  box-shadow: 0 10px 26px rgba(15, 23, 42, .25);
}
.kbw-fade-enter-active, .kbw-fade-leave-active { transition: opacity .18s, transform .18s; }
.kbw-fade-enter-from, .kbw-fade-leave-to { opacity: 0; transform: translate(-50%, 6px); }
.is-link { cursor: pointer; }

@media (max-width: 1180px) {
  .kbw-pane-fill { height: auto; overflow: visible; }
  .kbw-ov-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kbw-ov2, .kbw-assets, .kbw-editor { grid-template-columns: minmax(0, 1fr); }
  .kbw-col-nav { height: 260px; }
  .kbw-se-body { grid-template-columns: minmax(0, 1fr); }
  .kbw-se-side { position: static; flex-direction: row; flex-wrap: wrap; }
  .kbw-se-side-card { flex: 1 1 200px; }
}
@media (max-width: 760px) {
  .kbw-ov-cards, .kbw-stats, .kbw-grid2 { grid-template-columns: minmax(0, 1fr); }
  .kbw-seg { overflow-x: auto; max-width: 100%; }
  .kbw-se-hero { min-height: 320px; padding: 12px 0 32px; }
  .kbw-se-brand h2 { font-size: 22px; }
  .kbw-se-box { border-radius: 18px; }
  .kbw-se-top { flex-wrap: nowrap; }
  .kbw-se-home { padding: 0 10px; }
  .kbw-se-side { flex-direction: column; }
  .kbw-se-side-card { flex: none; }
}
</style>
