<template>
<div class="kbw">
  <!-- ================= 页头 ================= -->
  <header class="kbw-top">
    <div class="kbw-brand">
      <div class="kbw-mark">K</div>
      <div class="kbw-brand-txt">
        <strong>KBase · 知识库工作台 <span class="kbw-new">新版</span></strong>
        <span>资产 · 知识 · 编辑 · 查询 · 评估 —— 一站式知识运营</span>
      </div>
    </div>
    <div class="kbw-top-acts">
      <span class="kbw-top-ctx" :title="`${spaces.length} 个空间 · ${totalPaths} 条路径 · ${totalDocs.toLocaleString()} 篇文档`">
        <i class="kbw-dot live"></i>{{ spaces.length }} 个空间 · {{ totalDocs.toLocaleString() }} 篇
      </span>
      <AiContextBar v-if="tab === 'query' || tab === 'eval'" kind="kb" />
    </div>
  </header>

  <div class="kbw-body">
    <!-- ================= 左侧 tab 菜单 ================= -->
    <aside class="kbw-rail" :class="{ mini: railMini }">
      <div class="kbw-rail-title">
        <span>工作区</span>
        <button class="kbw-rail-toggle" :title="railMini ? '展开菜单' : '收起菜单'"
                :class="{ rev: railMini }" @click="railMini = !railMini" v-html="icons.rail"></button>
      </div>
      <button v-for="t in tabs" :key="t.key" class="kbw-rail-item"
              :class="{ active: tab === t.key }" :title="railMini ? t.label : ''" @click="switchTab(t.key)">
        <span class="kbw-rail-ico">
          <span v-html="icons[t.icon]"></span>
          <i v-if="t.key === 'manage' && ovErrorCount" class="kbw-rail-dot" :title="`${ovErrorCount} 个知识库索引异常`"></i>
        </span>
        <span class="kbw-rail-txt">
          <b>{{ t.label }}</b>
          <i>{{ t.hint }}</i>
        </span>
        <span v-if="tabBadges[t.key]" class="kbw-rail-count">{{ tabBadges[t.key] }}</span>
        <span v-if="tab === t.key" class="kbw-rail-bar"></span>
      </button>
      <div class="kbw-rail-foot">
        <span class="kbw-rail-foot-t"><i class="kbw-dot live"></i>设计预览</span>
        <span>界面稿 · 数据待接入</span>
      </div>
    </aside>

    <!-- ================= 右侧内容 ================= -->
    <main class="kbw-main">

      <!-- ---------------- 0. 概览 ---------------- -->
      <section v-show="tab === 'overview'" class="kbw-pane kbw-ov-pane">
        <div class="kbw-pane-head">
          <div>
            <span class="kbw-eyebrow">运营总览</span>
            <h2>概览</h2>
            <p>空间、知识库与检索质量的整体运行情况</p>
          </div>
          <div class="kbw-pane-acts">
            <button class="kbw-btn" @click="toast('导出报表（待接入）')">导出报表</button>
          </div>
        </div>

        <div class="kbw-kpis">
          <div v-for="s in ovStats" :key="s.label" class="kbw-kpi kbw-kpi-go"
               :title="`查看${s.label}`" @click="switchTab(s.go)">
            <div class="kbw-kpi-top">
              <span class="kbw-kpi-ico" :class="s.tone" v-html="icons[s.icon]"></span>
              <span class="kbw-kpi-label">{{ s.label }}</span>
              <span class="kbw-kpi-delta" :class="s.tone">{{ s.delta }}</span>
            </div>
            <b class="kbw-kpi-value">{{ s.value }}<em>{{ s.unit }}</em></b>
            <span class="kbw-kpi-sub">{{ s.sub }}</span>
          </div>
        </div>

        <div v-if="ovErrorCount" class="kbw-ov-alertbar">
          <span class="kbw-ov-alert-ico" v-html="icons.alert"></span>
          <b>{{ ovErrorTitle }}</b>
          <span>{{ ovErrorCount > 1 ? '向量化失败，需逐个重新构建索引' : '向量化失败，需重新构建索引' }}</span>
          <span class="kbw-grow-gap"></span>
          <button class="kbw-btn sm" @click="goManageError()">去处理</button>
        </div>

        <div class="kbw-ov">
          <div class="kbw-ov-main">
            <div class="kbw-card kbw-ov-trend">
              <div class="kbw-card-h kbw-ov-trend-h">
                <span>趋势分析</span>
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
                <b>{{ ovSeries.total.toLocaleString() }}</b>
                <span>{{ ovDef.unit }}</span>
                <i>合计 · 日均 {{ Math.round(ovSeries.total / ovTrend.length).toLocaleString() }} {{ ovDef.unit }} · 峰值 {{ ovSeries.max.toLocaleString() }} {{ ovDef.unit }}</i>
                <span v-if="ovMom" class="kbw-ov-mom" :class="ovMom.cls" :title="`近 7 天与前 7 天对比（${ovDef.label}）`">{{ ovMom.text }}</span>
              </div>
              <div class="kbw-chart">
                <div class="kbw-chart-y">
                  <span v-for="t in ovYTicks" :key="t">{{ t.toLocaleString() }}</span>
                </div>
                <div class="kbw-chart-plot" @mousemove="ovHoverAt" @mouseleave="ovHover = -1">
                  <div class="kbw-chart-grid"><i></i><i></i><i></i></div>
                  <div class="kbw-chart-avg" :style="{ top: ovSeries.avgY + '%' }"><span>日均</span></div>
                  <div v-if="ovHover >= 0" class="kbw-chart-guide" :style="{ left: ovSeries.xs[ovHover] + '%' }"></div>
                  <svg class="kbw-chart-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                    <defs>
                      <linearGradient id="kbwAreaFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" :stop-color="ovDef.color" stop-opacity=".16"></stop>
                        <stop offset="100%" :stop-color="ovDef.color" stop-opacity="0"></stop>
                      </linearGradient>
                    </defs>
                    <polygon :points="ovSeries.area" fill="url(#kbwAreaFill)"></polygon>
                    <polyline :points="ovSeries.points" fill="none" :stroke="ovDef.color" stroke-width="2"
                              vector-effect="non-scaling-stroke"
                              stroke-linejoin="round" stroke-linecap="round"></polyline>
                  </svg>
                  <div v-if="ovTrend.length <= 14" class="kbw-chart-dots">
                    <i v-for="(d, i) in ovTrend" :key="i"
                       :class="{ on: ovHover === i }"
                       :style="{ left: ovSeries.xs[i] + '%', top: ovSeries.ys[i] + '%', borderColor: ovDef.color }"></i>
                  </div>
                  <i v-if="ovHover >= 0 && ovTrend.length > 14" class="kbw-chart-anchor"
                     :style="{ left: ovSeries.xs[ovHover] + '%', top: ovSeries.ys[ovHover] + '%', borderColor: ovDef.color }"></i>
                  <div v-if="ovHover >= 0" class="kbw-chart-tip"
                       :style="{ left: ovSeries.xs[ovHover] + '%', transform: ovTipShift(ovHover) }">
                    <b>{{ ovTrend[ovHover].label }}</b>
                    <div>
                      <i :style="{ background: ovDef.color }"></i>
                      <span>{{ ovDef.label }}</span>
                      <em>{{ ovSeries.values[ovHover].toLocaleString() }}<small>{{ ovDef.unit }}</small></em>
                    </div>
                  </div>
                </div>
                <div class="kbw-chart-x">
                  <span v-for="(d, i) in ovXLabels" :key="i" v-show="d.show">{{ d.label }}</span>
                </div>
              </div>
            </div>

            <div class="kbw-ov-bottom">
              <div class="kbw-card kbw-ov-rank-card">
                <div class="kbw-card-h">
                  <span>知识库规模</span><i>Top 4</i>
                  <span class="kbw-grow-gap"></span>
                  <button class="kbw-link" @click="switchTab('manage')">查看全部</button>
                </div>
                <div class="kbw-ov-rank">
                  <div v-for="(k, i) in ovTopKbs" :key="k.id" class="kbw-ov-rank-row is-link"
                       :title="`在知识管理中查看「${k.name}」`" @click="goManageKb(k.name)">
                    <span class="kbw-rank">{{ i + 1 }}</span>
                    <span class="kbw-ov-rank-name">{{ k.name }}</span>
                    <span class="kbw-ov-rank-track"><i :style="{ width: Math.round(k.docs / ovTopMax * 100) + '%' }"></i></span>
                    <b>{{ k.docs }} 篇</b>
                    <em>{{ k.chunks.toLocaleString() }} 块</em>
                  </div>
                </div>
              </div>

              <div class="kbw-card kbw-ov-type-card">
                <div class="kbw-card-h">
                  <span>知识库类型</span><i>按文档占比</i>
                </div>
                <div class="kbw-type-body">
                  <div class="kbw-type-bar">
                    <span v-for="t in ovTypeDist" :key="t.key"
                          :style="{ width: t.pct + '%', background: t.color }"></span>
                  </div>
                  <div class="kbw-type-legend">
                    <div v-for="t in ovTypeDist" :key="t.key" class="is-link"
                         :title="`在知识管理中筛选${t.name}`" @click="goManageFilter({ type: t.name })">
                      <i :style="{ background: t.color }"></i>
                      <span>{{ t.name }}</span>
                      <em>{{ t.count }} 库</em>
                      <b>{{ t.docs.toLocaleString() }} 篇</b>
                      <span class="pct">{{ t.pct }}%</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="kbw-ov-side">
            <div class="kbw-card kbw-ov-health">
              <div class="kbw-card-h"><span>索引健康</span><i>{{ kbs.length }} 库</i></div>
              <div class="kbw-health-body">
                <div class="kbw-ring" :style="{ background: ovRingBg }">
                  <div class="kbw-ring-in"><b>{{ ovReadyPct }}%</b><span>已就绪</span></div>
                </div>
                <div class="kbw-ov-legend">
                  <div v-for="l in ovHealthLegend" :key="l.name" class="is-link"
                       :title="`在知识管理中筛选「${l.name}」`" @click="goManageFilter({ status: l.status })">
                    <i class="kbw-dot" :style="{ color: l.color }"></i>
                    <span>{{ l.name }}</span>
                    <b>{{ l.count }}</b>
                    <em>{{ l.pct }}%</em>
                  </div>
                </div>
              </div>
            </div>

            <div class="kbw-card kbw-ov-store">
              <div class="kbw-card-h"><span>存储分布</span><i>按文档</i></div>
              <div class="kbw-store-body">
                <div class="kbw-store-bar">
                  <span :style="{ width: ovStorage[0].pct + '%' }"></span>
                  <span class="alt" :style="{ width: ovStorage[1].pct + '%' }"></span>
                </div>
                <div class="kbw-store-legend">
                  <div v-for="(s, i) in ovStorage" :key="s.name" class="is-link"
                       :title="`在知识管理中筛选${s.name}`" @click="goManageFilter({ store: s.name })">
                    <i :class="{ alt: i === 1 }"></i>
                    <span>{{ s.name }}</span>
                    <b>{{ s.count }} 篇</b>
                    <em>{{ s.pct }}%</em>
                  </div>
                </div>
              </div>
            </div>

            <div class="kbw-card kbw-ov-activity">
              <div class="kbw-card-h"><span>最近动态</span></div>
              <div class="kbw-activity">
                <div v-for="a in ovActivity" :key="a.time" class="kbw-activity-row">
                  <span class="kbw-activity-dot" :class="a.tone"></span>
                  <div class="kbw-activity-txt">
                    <b>{{ a.title }}</b>
                    <span>{{ a.meta }}</span>
                  </div>
                  <span class="kbw-activity-time">{{ a.time }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ---------------- 1. 资产管理 ---------------- -->
      <section v-show="tab === 'assets'" class="kbw-pane kbw-pane-fill">
        <div class="kbw-pane-head">
          <div>
            <span class="kbw-eyebrow">知识资产</span>
            <h2>资产管理</h2>
            <p>按「空间 → 路径」分层管理知识资产，路径即目录，可挂接多个知识库与文档</p>
          </div>
          <div class="kbw-pane-acts">
            <button class="kbw-btn" @click="askCreateSpace()">＋ 新建空间</button>
          </div>
        </div>

        <div class="kbw-assets">
          <div class="kbw-assets-left">
            <div class="kbw-card kbw-col-nav">
              <!-- 空间切换器 -->
              <div class="kbw-space-switch">
                <span class="kbw-space-ava" :style="{ background: currentSpace.color + '16', color: currentSpace.color }">{{ currentSpace.name.slice(0, 1) }}</span>
                <div class="kbw-space-switch-main">
                  <select class="kbw-space-select" :value="String(spaceId)" @change="selectSpace(Number($event.target.value))">
                    <option v-for="s in spaces" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
                  </select>
                  <i>{{ spaceDocs(currentSpace).toLocaleString() }} 篇文档 · {{ currentSpace.paths.length }} 条路径</i>
                </div>
                <button class="kbw-btn sm" @click="toast('空间管理（待接入）')">管理</button>
              </div>

              <div class="kbw-card-h kbw-tree-head">
                <span>路径</span><i>{{ currentSpace.paths.length }}</i>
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
                        :class="{ active: p.id === pathId }" :style="{ paddingLeft: 6 + p.depth * 16 + 'px' }"
                        @click="selectPath(p.id)">
                  <span class="kbw-path-caret" :class="{ open: !collapsedPaths.includes(p.id) }"
                        @click.stop="hasChildren(p) && togglePath(p.id)"
                        v-html="hasChildren(p) ? (collapsedPaths.includes(p.id) ? icons.caretRight : icons.caretDown) : ''"></span>
                  <span class="kbw-path-ico" v-html="icons.folder"></span>
                  <span class="kbw-path-txt">
                    <b>{{ p.name }}</b>
                    <i>{{ p.docs }} 篇 · {{ p.size }}</i>
                  </span>
                  <span class="kbw-path-add" title="在此路径下新建子目录" @click.stop="createChildPath(p)" v-html="icons.plus"></span>
                </button>
              </div>
              <div v-show="pathMore" class="kbw-list-fade"></div>
            </div>
          </div>

          <!-- 路径详情 -->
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
                  <span class="kbw-title-meta">{{ currentPath.docs }} 篇 · {{ currentPath.size }} · {{ currentPath.owner }} · 更新于 {{ currentPath.updated }}</span>
                </div>
              </div>
              <div class="kbw-card-h-act">
                <button class="kbw-btn sm" @click="askRenamePath()">重命名</button>
                <button class="kbw-btn sm danger" @click="askDeletePath()">删除</button>
              </div>
            </div>

            <div class="kbw-detail-links">
              <span class="kbw-links-t">已挂接知识库</span>
              <button v-for="n in currentPath.links" :key="n" class="kbw-kb-pill" @click="goManageKb(n)">
                <span v-html="icons.manage"></span>{{ n }}
                <i class="kbw-pill-x" title="解除挂接" @click.stop="unlinkKb(n)">×</i>
              </button>
              <button class="kbw-kb-pill add" @click.stop="toggleKbLinkMenu($event)">＋ 关联知识库</button>
            </div>

            <div class="kbw-toolbar kbw-detail-bar">
              <input v-model="assetQ" class="kbw-input" placeholder="搜索路径下的文档" />
              <select v-model="assetType" class="kbw-select sm">
                <option value="">全部类型</option>
                <option>PDF</option>
                <option>Word</option>
                <option>Markdown</option>
                <option>Excel</option>
                <option>其他</option>
              </select>
              <select v-model="assetStatus" class="kbw-select sm">
                <option value="">全部状态</option>
                <option>已索引</option>
                <option>解析中</option>
                <option>未入库</option>
                <option>失败</option>
              </select>
              <select v-model="assetKb" class="kbw-select sm">
                <option value="">全部归属</option>
                <option>未入库</option>
                <option v-for="n in currentPath.links" :key="n" :value="n">{{ n }}</option>
              </select>
              <span class="kbw-grow-gap"></span>
              <button class="kbw-btn sm" @click="toast('从外部数据源导入（待接入）')">导入</button>
              <button class="kbw-btn sm primary" @click="pickFiles">上传文档</button>
              <input ref="fileInputRef" type="file" multiple hidden @change="onPickFiles" />
            </div>

            <div v-if="selectedDocs.length" class="kbw-batch">
              <span class="kbw-batch-n">已选 {{ selectedDocs.length }} 个文档</span>
              <button class="kbw-btn sm" @click="askDeliver(selectedDocs)">投递至知识库</button>
              <button class="kbw-btn sm" @click="askMove(selectedDocs)">移动</button>
              <button class="kbw-btn sm danger" @click="askDeleteDocs(selectedDocs)">删除</button>
              <span class="kbw-grow-gap"></span>
              <button class="kbw-link" @click="selectedDocs = []">取消</button>
            </div>

            <div class="kbw-table-wrap" :class="{ 'is-drag': dragActive }"
                 @dragover.prevent="onDragOver" @dragenter.prevent="onDragEnter"
                 @dragleave.prevent="onDragLeave" @drop.prevent="onDropFiles">
              <table class="kbw-table kbw-doc-table">
                <thead>
                  <tr>
                    <th class="w-check"><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th>
                    <th>文档</th>
                    <th class="num th-sort" @click="toggleAssetSort('chunks')">
                      分块 <i v-if="assetSort.key === 'chunks'">{{ assetSort.dir === 'asc' ? '↑' : '↓' }}</i>
                    </th>
                    <th class="num th-sort" @click="toggleAssetSort('bytes')">
                      大小 <i v-if="assetSort.key === 'bytes'">{{ assetSort.dir === 'asc' ? '↑' : '↓' }}</i>
                    </th>
                    <th>入库归属</th>
                    <th>状态</th>
                    <th class="w-act">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="d in assetDocs" :key="d.name" :class="{ 'is-sel': selectedDocs.includes(d.name) }">
                    <td class="w-check"><input type="checkbox" :checked="selectedDocs.includes(d.name)" @change="toggleDoc(d.name)" /></td>
                    <td>
                      <div class="kbw-doc-cell">
                        <span class="kbw-file">{{ d.ext }}</span>
                        <span class="kbw-doc-name">
                          <b>{{ d.name }}</b>
                          <i>更新于 {{ d.updated }}</i>
                        </span>
                      </div>
                    </td>
                    <td class="num">{{ d.chunks || '—' }}</td>
                    <td class="num">{{ d.size }}</td>
                    <td>
                      <span class="kbw-badge" :class="d.inKb === '未入库' ? 'soft' : 'blue'">{{ d.inKb }}</span>
                    </td>
                    <td>
                      <span class="kbw-badge" :class="docStatusClass(d.status)">{{ d.status }}</span>
                    </td>
                    <td class="w-act">
                      <button v-if="d.inKb === '未入库'" class="kbw-link" @click="askDeliver([d.name])">入库</button>
                      <template v-else>
                        <button class="kbw-link" @click="toast('预览（待接入）')">预览</button>
                        <button class="kbw-link" @click="openChunks(d)">分块</button>
                      </template>
                      <button class="kbw-more" title="更多操作" @click.stop="toggleDocMenu($event, d)" v-html="icons.more"></button>
                    </td>
                  </tr>
                  <tr v-if="!assetDocs.length">
                    <td colspan="7">
                      <div class="kbw-empty kbw-empty-drop" @click="pickFiles">
                        没有匹配的文档
                        <span class="kbw-empty-hint">点击选择文件，或把文件拖到这里上传</span>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
              <div v-if="dragActive" class="kbw-drop">
                <b>松开鼠标即可上传</b>
                <span>支持 PDF / Word / Markdown / Excel</span>
              </div>
            </div>

            <div class="kbw-detail-foot">
              共 {{ currentPath.docs }} 个文档
              <span v-if="assetQ || assetType || assetStatus || assetKb"> · 筛选出 {{ assetDocs.length }} 个</span>
              <span v-else> · 展示最近 {{ pathDocs.length }} 个</span>
              <span v-if="assetSort.key" class="kbw-foot-sort"> · 按{{ assetSort.key === 'chunks' ? '分块数' : '大小' }}{{ assetSort.dir === 'asc' ? '升序' : '降序' }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- ---------------- 2. 知识管理 ---------------- -->
      <section v-show="tab === 'manage'" class="kbw-pane">
        <div class="kbw-pane-head">
          <div>
            <span class="kbw-eyebrow">知识库</span>
            <h2>知识管理</h2>
            <p>空间内全部知识库的视图：类型、存储、文档规模与索引状态</p>
          </div>
          <div class="kbw-pane-acts">
            <button class="kbw-btn">批量导入</button>
            <button class="kbw-btn primary" @click="askCreateKb()">＋ 新建知识库</button>
          </div>
        </div>

        <div class="kbw-card kbw-grow">
          <div class="kbw-toolbar">
            <input v-model="kbQ" class="kbw-input" placeholder="搜索知识库名称 / 描述" />
            <select v-model="kbType" class="kbw-select">
              <option value="">全部类型</option>
              <option>文件知识库</option>
              <option>文档知识库</option>
              <option>黄金答案库</option>
            </select>
            <select v-model="kbStore" class="kbw-select">
              <option value="">全部存储</option>
              <option>PostgreSQL</option>
              <option>Elasticsearch</option>
            </select>
            <select v-model="kbStatus" class="kbw-select">
              <option value="">全部状态</option>
              <option value="ready">已索引</option>
              <option value="parsing">解析中</option>
              <option value="error">异常</option>
            </select>
            <span v-for="c in kbFilterChips" :key="c.key" class="kbw-chip mini kbw-filter-chip">
              已按{{ c.label }}筛选
              <button class="kbw-chip-x" @click="c.clear()">×</button>
            </span>
            <button v-if="kbFilterChips.length > 1" class="kbw-filter-clear" @click="clearKbFilters">清空全部</button>
            <span class="kbw-grow-gap"></span>
            <button class="kbw-btn sm" @click="toast('导出清单（待接入）')">导出</button>
          </div>

          <div class="kbw-table-wrap">
            <table class="kbw-table">
              <thead>
                <tr>
                  <th class="w-name">知识库</th>
                  <th>类型</th>
                  <th>存储</th>
                  <th class="num">文档</th>
                  <th class="num">分块</th>
                  <th>向量模型</th>
                  <th>状态</th>
                  <th>更新时间</th>
                  <th class="w-act">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="k in filteredKbs" :key="k.id">
                  <td class="w-name">
                    <div class="kbw-kb-name">{{ k.name }}</div>
                    <div class="kbw-kb-desc">{{ k.desc }}</div>
                  </td>
                  <td><span class="kbw-badge" :class="k.typeClass">{{ k.type }}</span></td>
                  <td class="kbw-mono">{{ k.store }}</td>
                  <td class="num">{{ k.docs }}</td>
                  <td class="num">{{ k.chunks }}</td>
                  <td class="kbw-mono">{{ k.model }}</td>
                  <td>
                    <span class="kbw-status" :class="k.status">
                      <i class="kbw-dot"></i>{{ k.statusText }}
                    </span>
                  </td>
                  <td class="kbw-muted">{{ k.updated }}</td>
                  <td class="w-act">
                    <button class="kbw-link" @click="switchTab('edit')">编辑</button>
                    <button class="kbw-link" @click="switchTab('query')">查询</button>
                  </td>
                </tr>
                <tr v-if="!filteredKbs.length">
                  <td colspan="9" class="kbw-empty">没有匹配的知识库</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="kbw-pager">
            <span>共 {{ filteredKbs.length }} 个知识库</span>
            <span class="kbw-grow-gap"></span>
            <button class="kbw-btn sm ghost" disabled>上一页</button>
            <span class="kbw-page-no">1 / 1</span>
            <button class="kbw-btn sm ghost" disabled>下一页</button>
          </div>
        </div>
      </section>

      <!-- ---------------- 3. 知识编辑 ---------------- -->
      <section v-show="tab === 'edit'" class="kbw-pane kbw-pane-flush">
        <div class="kbw-pane-head">
          <div>
            <span class="kbw-eyebrow">内容加工</span>
            <h2>知识编辑</h2>
            <p>按文档编辑分块内容、问答对与元数据，右侧实时调整切分与索引策略</p>
          </div>
          <div class="kbw-pane-acts">
            <button class="kbw-btn" @click="toast('按当前规则重新切分（待接入）')">重新切分</button>
            <button class="kbw-btn primary" @click="toast('已保存（界面稿）')">保存修改</button>
          </div>
        </div>

        <div class="kbw-editor">
          <!-- 文档树 -->
          <div class="kbw-card kbw-edit-tree">
            <div class="kbw-card-h"><span>文档</span><i>{{ editDocs.length }}</i></div>
            <div class="kbw-edit-kb">
              <span class="kbw-kb-chip">{{ editKb }}</span>
            </div>
            <div class="kbw-tree">
              <button v-for="d in editDocs" :key="d.id" class="kbw-tree-row"
                      :class="{ active: d.id === editDocId }" @click="editDocId = d.id">
                <span class="kbw-tree-caret" v-html="icons.doc"></span>
                <span class="kbw-tree-name">{{ d.name }}</span>
                <span class="kbw-tree-count">{{ d.chunks }}</span>
              </button>
            </div>
          </div>

          <!-- 编辑区 -->
          <div class="kbw-card kbw-edit-main">
            <div class="kbw-edit-head">
              <div>
                <b>{{ currentDoc.name }}</b>
                <span class="kbw-muted">{{ currentDoc.chunks }} 个分块 · {{ currentDoc.size }} · 更新于 {{ currentDoc.updated }}</span>
              </div>
              <div class="kbw-edit-head-acts">
                <span class="kbw-status ready"><i class="kbw-dot"></i>已索引</span>
                <button class="kbw-btn sm ghost">预览</button>
              </div>
            </div>

            <div class="kbw-chunkbar">
              <span class="active">分块视图</span>
              <span>原文</span>
              <span class="kbw-grow-gap"></span>
              <span class="kbw-faint">共 {{ editChunks.length }} 块 · 点击分块可编辑</span>
            </div>

            <div class="kbw-chunk-list">
              <div v-for="c in editChunks" :key="c.idx" class="kbw-chunk" :class="{ active: c.idx === chunkIdx }"
                   @click="chunkIdx = c.idx">
                <div class="kbw-chunk-side">
                  <span class="kbw-chunk-idx">#{{ c.idx + 1 }}</span>
                  <span class="kbw-chunk-score">{{ c.tokens }} tokens</span>
                </div>
                <div class="kbw-chunk-body">
                  <div class="kbw-chunk-title">{{ c.head }}</div>
                  <p>{{ c.text }}</p>
                  <div class="kbw-chunk-tags">
                    <span v-for="t in c.tags" :key="t" class="kbw-tag">{{ t }}</span>
                  </div>
                </div>
                <div class="kbw-chunk-acts">
                  <button class="kbw-icon-btn" title="编辑" v-html="icons.pen"></button>
                  <button class="kbw-icon-btn" title="重新向量化" v-html="icons.vector"></button>
                  <button class="kbw-icon-btn" title="停用" v-html="icons.off"></button>
                </div>
              </div>
            </div>
          </div>

          <!-- 属性 -->
          <div class="kbw-card kbw-edit-props">
            <div class="kbw-card-h"><span>切分与索引</span></div>
            <div class="kbw-prop">
              <label>切分方式</label>
              <select class="kbw-select" v-model="props.mode">
                <option>按段落</option>
                <option>按长度</option>
                <option>按标题</option>
              </select>
            </div>
            <div class="kbw-prop">
              <label>分块长度 <b>{{ props.size }} 字符</b></label>
              <input type="range" min="128" max="1024" step="64" v-model.number="props.size" />
            </div>
            <div class="kbw-prop">
              <label>重叠长度 <b>{{ props.overlap }} 字符</b></label>
              <input type="range" min="0" max="200" step="10" v-model.number="props.overlap" />
            </div>
            <div class="kbw-prop">
              <label>向量模型</label>
              <select class="kbw-select" v-model="props.model">
                <option>bge-m3</option>
                <option>text-embedding-ada-002</option>
                <option>bge-large-zh</option>
              </select>
            </div>

            <div class="kbw-sub-h">元数据</div>
            <div class="kbw-prop">
              <label>密级</label>
              <select class="kbw-select" v-model="props.sens">
                <option>公开</option>
                <option>内部</option>
                <option>受限</option>
              </select>
            </div>
            <div class="kbw-prop">
              <label>负责人</label>
              <input class="kbw-input" v-model="props.owner" />
            </div>
            <div class="kbw-prop">
              <label>标签</label>
              <div class="kbw-tag-edit">
                <span v-for="t in props.tags" :key="t" class="kbw-tag">{{ t }}<i @click="removeTag(t)">×</i></span>
                <input v-model="tagDraft" class="kbw-tag-input" placeholder="+ 添加" @keydown.enter="addTag" />
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ---------------- 4. 知识查询 ---------------- -->
      <section v-show="tab === 'query'" class="kbw-pane">
        <div class="kbw-pane-head">
          <div>
            <span class="kbw-eyebrow">检索问答</span>
            <h2>知识查询</h2>
            <p>四路召回（全文 / 语义 / RAG / 关键词）+ 大模型作答，结果带原文引用</p>
          </div>
          <div class="kbw-pane-acts">
            <button class="kbw-btn">保存为评估用例</button>
          </div>
        </div>

        <div class="kbw-card kbw-query-bar">
          <input v-model="query.q" class="kbw-input lg" placeholder="用自然语言提问，例如：財務公司如何設立？"
                 @keydown.enter="runQuery" />
          <select v-model="query.mode" class="kbw-select">
            <option value="rag">RAG 检索</option>
            <option value="semantic">语义检索</option>
            <option value="fulltext">全文检索</option>
            <option value="keyword">关键词检索</option>
          </select>
          <select v-model.number="query.topK" class="kbw-select">
            <option :value="5">Top 5</option>
            <option :value="10">Top 10</option>
            <option :value="20">Top 20</option>
          </select>
          <button class="kbw-btn primary" :disabled="queryBusy" @click="runQuery(false)">
            {{ queryBusy ? '检索中…' : '检索' }}
          </button>
          <button class="kbw-btn" :disabled="queryBusy" @click="runQuery(true)">✦ AI 回答</button>
        </div>

        <div class="kbw-query-body">
          <div class="kbw-card kbw-results">
            <div class="kbw-card-h">
              <span>召回结果</span><i>{{ results.length }}</i>
              <span class="kbw-grow-gap"></span>
              <span class="kbw-faint" v-if="backend">检索方式：{{ backend }}</span>
            </div>
            <div v-if="queryBusy" class="kbw-loading">正在检索…</div>
            <div v-else-if="!results.length" class="kbw-empty">输入问题后点击「检索」查看结果</div>
            <div v-else class="kbw-hit-list">
              <div v-for="(h, i) in results" :key="i" class="kbw-hit">
                <div class="kbw-hit-top">
                  <span class="kbw-rank">{{ i + 1 }}</span>
                  <span class="kbw-hit-title">{{ h.title }}</span>
                  <span class="kbw-hit-chunk">{{ h.chunk }}</span>
                  <span class="kbw-grow-gap"></span>
                  <span class="kbw-score">{{ h.score }}</span>
                </div>
                <p class="kbw-hit-text">{{ h.text }}</p>
                <div class="kbw-hit-foot">
                  <span v-for="t in h.tags" :key="t" class="kbw-tag">{{ t }}</span>
                  <span class="kbw-grow-gap"></span>
                  <button class="kbw-link">查看原文</button>
                </div>
              </div>
            </div>
          </div>

          <div class="kbw-card kbw-answer">
            <div class="kbw-card-h">
              <span>AI 回答</span>
              <span class="kbw-grow-gap"></span>
              <span class="kbw-chip gray mini">{{ answerModel }}</span>
            </div>
            <div v-if="!answer" class="kbw-empty tall">检索后点击「AI 回答」，模型会基于召回片段作答并标注引用</div>
            <div v-else class="kbw-answer-body">
              <p>{{ answer }}</p>
              <div class="kbw-cites">
                <div class="kbw-sub-h">引用来源</div>
                <div v-for="(c, i) in results.slice(0, 3)" :key="i" class="kbw-cite">
                  <span class="kbw-cite-no">[{{ i + 1 }}]</span>
                  <span class="kbw-cite-name">{{ c.title }} · {{ c.chunk }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ---------------- 5. 知识评估 ---------------- -->
      <section v-show="tab === 'eval'" class="kbw-pane">
        <div class="kbw-pane-head">
          <div>
            <span class="kbw-eyebrow">质量评估</span>
            <h2>知识评估</h2>
            <p>用评估集回归检索与问答质量，跟踪召回率、MRR、延迟等指标变化</p>
          </div>
          <div class="kbw-pane-acts">
            <button class="kbw-btn">新建评估集</button>
            <button class="kbw-btn primary" @click="toast('开始评估（待接入）')">开始评估</button>
          </div>
        </div>

        <div class="kbw-stats">
          <div v-for="s in evalStats" :key="s.label" class="kbw-stat">
            <div class="kbw-stat-top">
              <span class="kbw-stat-label">{{ s.label }}</span>
              <span class="kbw-stat-ico" :class="s.tone" v-html="icons[s.icon]"></span>
            </div>
            <b class="kbw-stat-value">{{ s.value }}</b>
            <span class="kbw-stat-sub" :class="s.tone">{{ s.sub }}</span>
          </div>
        </div>

        <div class="kbw-eval">
          <div class="kbw-card kbw-eval-sets">
            <div class="kbw-card-h"><span>评估集</span><i>{{ evalSets.length }}</i></div>
            <div class="kbw-table-wrap">
              <table class="kbw-table">
                <thead>
                  <tr><th class="w-name">名称</th><th class="num">问题数</th><th>最近运行</th><th>通过率</th><th>状态</th><th class="w-act">操作</th></tr>
                </thead>
                <tbody>
                  <tr v-for="e in evalSets" :key="e.name">
                    <td class="w-name">{{ e.name }}</td>
                    <td class="num">{{ e.count }}</td>
                    <td class="kbw-muted">{{ e.last }}</td>
                    <td>
                      <div class="kbw-progress">
                        <span class="kbw-progress-bar" :style="{ width: e.pass + '%' }"></span>
                        <b>{{ e.pass }}%</b>
                      </div>
                    </td>
                    <td><span class="kbw-status" :class="e.status"><i class="kbw-dot"></i>{{ e.statusText }}</span></td>
                    <td class="w-act"><button class="kbw-link" @click="toast('运行评估（待接入）')">运行</button></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="kbw-card kbw-eval-chart">
            <div class="kbw-card-h"><span>最近 5 次召回率</span></div>
            <div class="kbw-bars">
              <div v-for="b in evalTrend" :key="b.label" class="kbw-bar-item">
                <span class="kbw-bar-value">{{ b.value }}%</span>
                <div class="kbw-bar"><span :style="{ height: b.value + '%' }"></span></div>
                <span class="kbw-bar-label">{{ b.label }}</span>
              </div>
            </div>
            <div class="kbw-sub-h">问题类型分布</div>
            <div class="kbw-dist">
              <div v-for="d in evalDist" :key="d.name" class="kbw-dist-row">
                <span>{{ d.name }}</span>
                <span class="kbw-dist-track"><i :style="{ width: d.pct + '%' }"></i></span>
                <b>{{ d.pct }}%</b>
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>

  <div v-if="dialog" class="kbw-modal-mask" @click.self="closeDialog">
    <div class="kbw-modal">
      <b>{{ dialog.title }}</b>
      <p v-if="dialog.hint" class="kbw-modal-hint">{{ dialog.hint }}</p>
      <input v-if="dialog.kind === 'input'" ref="dialogInput" v-model="dialog.value" class="kbw-input"
             :placeholder="dialog.placeholder" @keyup.enter="confirmDialog" />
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

  <div v-if="docMenu" class="kbw-doc-menu" :style="{ left: docMenu.x + 'px', top: docMenu.y + 'px' }" @click.stop>
    <b>{{ docMenu.name }}</b>
    <button @click="docMenuAction('move')">移动到路径</button>
    <button @click="docMenuAction('deliver')">投递至其他知识库</button>
    <button @click="docMenuAction('reparse')">重新解析</button>
    <button class="danger" @click="docMenuAction('delete')">删除文档</button>
  </div>

  <div v-if="kbLinkMenu" class="kbw-link-menu" :style="{ left: kbLinkMenu.x + 'px', top: kbLinkMenu.y + 'px' }" @click.stop>
    <b>关联知识库</b>
    <button v-for="k in linkableKbs" :key="k.id" @click="linkKb(k.name)">{{ k.name }}</button>
    <span v-if="!linkableKbs.length" class="kbw-link-empty">全部知识库已挂接</span>
  </div>
</div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, watch, onBeforeUnmount } from 'vue'
import AiContextBar from '../components/AiContextBar.vue'

/* ================= 左侧 tab ================= */
const tabs = [
  { key: 'overview', label: '概览', hint: '数据看板', icon: 'overview' },
  { key: 'assets', label: '资产管理', hint: '空间与路径', icon: 'assets' },
  { key: 'manage', label: '知识管理', hint: '知识库与文档', icon: 'manage' },
  { key: 'edit', label: '知识编辑', hint: '分块与元数据', icon: 'edit' },
  { key: 'query', label: '知识查询', hint: '检索与问答', icon: 'query' },
  { key: 'eval', label: '知识评估', hint: '质量与效果', icon: 'eval' }
]
const tab = ref('overview')
const RAIL_KEY = 'kbw.railMini'
const railMini = ref(false)
try { railMini.value = localStorage.getItem(RAIL_KEY) === '1' } catch { /* 隐私模式忽略 */ }
watch(railMini, v => {
  try { localStorage.setItem(RAIL_KEY, v ? '1' : '0') } catch { /* 隐私模式忽略 */ }
})
function switchTab(key) {
  if (tab.value === key) return
  tab.value = key
  docMenu.value = null
  kbLinkMenu.value = null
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
  tipTimer = setTimeout(() => { tip.value = '' }, 2200)
}
onBeforeUnmount(() => clearTimeout(tipTimer))

/* ================= 图标 ================= */
const icons = {
  overview: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7.5" height="8" rx="1.8"/><rect x="13.5" y="3" width="7.5" height="5" rx="1.8"/><rect x="13.5" y="11" width="7.5" height="10" rx="1.8"/><rect x="3" y="14" width="7.5" height="7" rx="1.8"/></svg>',
  assets: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M3 11h18"/></svg>',
  manage: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="5" rx="1.5"/><rect x="3" y="15" width="18" height="5" rx="1.5"/><path d="M7 6.5h.01M7 17.5h.01"/></svg>',
  edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
  query: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4-4"/></svg>',
  eval: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20V10m6 10V4m6 16v-7m4 7H2"/></svg>',
  folder: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2h9l5 5v15H6z"/><path d="M14 2v6h6M9 13h8M9 17h8"/></svg>',
  pen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
  vector: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8.2 7.5 10 16m6-8.5L14 16M8.5 6h7"/></svg>',
  off: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12h8"/></svg>',
  layers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/></svg>',
  route: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="6" r="2.5"/><path d="M8.5 18H15a3.5 3.5 0 0 0 0-7H9a3.5 3.5 0 0 1 0-7h6.5"/></svg>',
  disk: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="6" rx="7.5" ry="3"/><path d="M4.5 6v12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6"/><path d="M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3"/></svg>',
  chunk: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/></svg>',
  alert: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4 2.8 20h18.4z"/><path d="M12 10v4.5M12 17.5h.01"/></svg>',
  target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/></svg>',
  trend: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m3 16 5.5-5.5 4 4L21 6"/><path d="M15 6h6v6"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>',
  list: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6h12M9 12h12M9 18h12"/><path d="M4 6h.01M4 12h.01M4 18h.01"/></svg>',
  rail: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M9 4v16"/><path d="m15.5 9.5-2.5 2.5 2.5 2.5"/></svg>',
  caretDown: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
  caretRight: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>',
  more: '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg>',
  upload: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="m7.5 8.5 4.5-4.5 4.5 4.5"/><path d="M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15"/></svg>',
  plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>'
}

/* ================= 资产管理 ================= */
const spaces = ref([
  { id: 1, name: '产品知识', desc: '产品文档与 FAQ', color: '#db2777', paths: [
    { id: 'p11', name: '产品手册', docs: 126, size: '86 MB', owner: '李明', updated: '2026-12-03', depth: 0, parent: null, links: ['产品知识库', '客服问答库', '黄金答案库'] },
    { id: 'p12', name: '常见问题', docs: 58, size: '12 MB', owner: '王芳', updated: '2026-12-02', depth: 1, parent: 'p11', links: ['客服问答库'] },
    { id: 'p13', name: '版本说明', docs: 24, size: '6 MB', owner: '张伟', updated: '2026-11-28', depth: 1, parent: 'p11', links: ['产品知识库'] }
  ] },
  { id: 2, name: '金融法律法规', desc: '各法域法规原文', color: '#2563eb', paths: [
    { id: 'p21', name: '中国大陆', docs: 226, size: '168 MB', owner: '合规部', updated: '2026-12-04', depth: 0, parent: null, links: ['金融法律法规'] },
    { id: 'p22', name: '港澳台新', docs: 196, size: '142 MB', owner: '合规部', updated: '2026-12-04', depth: 1, parent: 'p21', links: ['金融法律法规'] }
  ] },
  { id: 3, name: '婚姻法大全', desc: '各法域婚姻家事法律', color: '#0d9488', paths: [
    { id: 'p31', name: '中国', docs: 42, size: '18 MB', owner: '法务部', updated: '2026-12-03', depth: 0, parent: null, links: ['婚姻法大全'] },
    { id: 'p32', name: '涉外', docs: 31, size: '12 MB', owner: '法务部', updated: '2026-12-01', depth: 1, parent: 'p31', links: ['婚姻法大全'] }
  ] },
  { id: 4, name: '测试空间', desc: '联调与验证数据', color: '#ea580c', paths: [
    { id: 'p41', name: '临时验证', docs: 3, size: '1 MB', owner: '研发', updated: '2026-12-04', depth: 0, parent: null, links: ['测试kb文档'] }
  ] },
  { id: 5, name: '客服问答', desc: '高频问题与标准答复', color: '#7c3aed', paths: [
    { id: 'p51', name: '标准问答', docs: 318, size: '24 MB', owner: '客服部', updated: '2026-12-02', depth: 0, parent: null, links: ['客服问答库'] }
  ] },
  { id: 6, name: '黄金答案', desc: '人工校验的标准问答对', color: '#b45309', paths: [
    { id: 'p61', name: '人工校验问答', docs: 64, size: '6 MB', owner: '算法组', updated: '2026-11-29', depth: 0, parent: null, links: ['黄金答案库'] }
  ] }
])
const spaceId = ref(1)
const pathId = ref('p11')
const assetQ = ref('')
const assetType = ref('')
const assetStatus = ref('')
const assetKb = ref('')
const assetSort = ref({ key: '', dir: 'desc' })
const selectedDocs = ref([])
const collapsedPaths = ref([])
const pathQ = ref('')
const pathSearchOpen = ref(false)
function togglePathSearch() {
  pathSearchOpen.value = !pathSearchOpen.value
  if (!pathSearchOpen.value) pathQ.value = ''
}

const currentSpace = computed(() => spaces.value.find(s => s.id === spaceId.value) || spaces.value[0])
const currentPath = computed(() =>
  currentSpace.value.paths.find(p => p.id === pathId.value) || currentSpace.value.paths[0])
function resetAssetFilters() {
  assetQ.value = ''
  assetType.value = ''
  assetStatus.value = ''
  assetKb.value = ''
  selectedDocs.value = []
}
const selectSpace = id => {
  spaceId.value = id
  const sp = spaces.value.find(s => s.id === id) || spaces.value[0]
  pathId.value = sp.paths[0].id
  collapsedPaths.value = []
  resetAssetFilters()
}
const selectPath = id => {
  pathId.value = id
  resetAssetFilters()
}
function createChildPath(p) {
  askCreatePath(p)
}

/* 目录树：折叠 / 完整路径 */
const hasChildren = p => currentSpace.value.paths.some(c => c.parent === p.id)
function togglePath(id) {
  const i = collapsedPaths.value.indexOf(id)
  if (i >= 0) collapsedPaths.value.splice(i, 1)
  else collapsedPaths.value.push(id)
}
const visiblePaths = computed(() => {
  const list = currentSpace.value.paths
  const q = pathQ.value.trim().toLowerCase()
  if (q) {
    const hit = new Set()
    list.forEach(p => {
      if (!p.name.toLowerCase().includes(q)) return
      let cur = p
      while (cur) {
        hit.add(cur.id)
        cur = cur.parent ? list.find(x => x.id === cur.parent) : null
      }
    })
    return list.filter(p => hit.has(p.id))
  }
  const hidden = new Set(collapsedPaths.value)
  const isHidden = p => {
    let cur = p
    while (cur && cur.parent) {
      if (hidden.has(cur.parent)) return true
      cur = list.find(x => x.id === cur.parent)
    }
    return false
  }
  return list.filter(p => !isHidden(p))
})
const pathTrail = computed(() => {
  const list = currentSpace.value.paths
  const out = []
  let cur = currentPath.value
  while (cur) {
    out.unshift(cur)
    cur = list.find(p => p.id === cur.parent)
  }
  return out
})

const totalPaths = computed(() => spaces.value.reduce((n, s) => n + s.paths.length, 0))
const totalDocs = computed(() => spaces.value.reduce((n, s) => n + s.paths.reduce((m, p) => m + p.docs, 0), 0))
const docWeeklyNew = 42
const docWeeklyPct = computed(() =>
  `↑ ${(docWeeklyNew / (totalDocs.value - docWeeklyNew) * 100).toFixed(1)}%`)
const spaceDocs = s => s.paths.reduce((n, p) => n + p.docs, 0)

const docType = ext => ({ PDF: 'PDF', DOC: 'Word', MD: 'Markdown', XLS: 'Excel' }[ext] || '其他')
const todayStr = () => {
  const d = new Date()
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}
const fmtSize = n => n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : n >= 1024 ? `${Math.round(n / 1024)} KB` : `${n} B`
const extOf = name => {
  const m = /\.([a-z0-9]+)$/i.exec(name || '')
  const map = { pdf: 'PDF', doc: 'DOC', docx: 'DOC', md: 'MD', markdown: 'MD', xls: 'XLS', xlsx: 'XLS', html: 'HTML', htm: 'HTML', json: 'JSON', txt: 'TXT' }
  return (m && map[m[1].toLowerCase()]) || 'FILE'
}
const makeDoc = (name, bytes, status = '未入库', inKb = '未入库') => ({
  ext: extOf(name),
  name,
  chunks: 0,
  size: fmtSize(bytes),
  bytes,
  status,
  updated: todayStr(),
  inKb
})
function seedPathDocs(p) {
  const t = p.name
  const kb = p.links?.[0] || '未入库'
  return [
    { ext: 'PDF', name: `${t}-总览.pdf`, chunks: 186, size: '12.4 MB', bytes: 13000000, status: '已索引', updated: '2026-12-03', inKb: kb },
    { ext: 'DOC', name: `${t}-操作指南.docx`, chunks: 92, size: '3.1 MB', bytes: 3250000, status: '已索引', updated: '2026-12-02', inKb: kb },
    { ext: 'MD', name: `${t}-变更记录.md`, chunks: 34, size: '412 KB', bytes: 421888, status: '已索引', updated: '2026-12-01', inKb: kb },
    { ext: 'XLS', name: `${t}-配置清单.xlsx`, chunks: 58, size: '1.8 MB', bytes: 1887436, status: '解析中', updated: '2026-11-30', inKb: kb },
    { ext: 'PDF', name: `${t}-常见问题.pdf`, chunks: 74, size: '6.2 MB', bytes: 6501171, status: '已索引', updated: '2026-11-29', inKb: kb },
    { ext: 'MD', name: `${t}-术语表.md`, chunks: 41, size: '128 KB', bytes: 131072, status: '已索引', updated: '2026-11-28', inKb: kb },
    { ext: 'HTML', name: `${t}-发布说明.html`, chunks: 0, size: '96 KB', bytes: 98304, status: '未入库', updated: '2026-11-27', inKb: '未入库' },
    { ext: 'JSON', name: `${t}-接口示例.json`, chunks: 18, size: '64 KB', bytes: 65536, status: '已索引', updated: '2026-11-26', inKb: kb },
    { ext: 'PDF', name: `${t}-历史归档.pdf`, chunks: 0, size: '28 MB', bytes: 29360128, status: '失败', updated: '2026-11-25', inKb: '未入库' }
  ]
}
/* 可写文档库：pathId -> 文档数组（本轮为界面稿内存态，刷新后重置） */
const docStore = ref({})
spaces.value.forEach(s => s.paths.forEach(p => { docStore.value[p.id] = seedPathDocs(p) }))
const pathDocs = computed(() => docStore.value[currentPath.value.id] || [])
const docStatusClass = s =>
  s === '已索引' ? 'ok' : s === '解析中' ? 'warn' : s === '失败' ? 'danger' : 'soft'
const assetDocs = computed(() => {
  const q = assetQ.value.trim().toLowerCase()
  let list = pathDocs.value.filter(d =>
    (!q || d.name.toLowerCase().includes(q)) &&
    (!assetType.value || docType(d.ext) === assetType.value) &&
    (!assetStatus.value || d.status === assetStatus.value) &&
    (!assetKb.value || d.inKb === assetKb.value))
  const { key, dir } = assetSort.value
  if (key) {
    const mul = dir === 'asc' ? 1 : -1
    list = [...list].sort((a, b) => (key === 'bytes' ? a.bytes - b.bytes : a.chunks - b.chunks) * mul)
  }
  return list
})
function toggleAssetSort(key) {
  assetSort.value = { key, dir: assetSort.value.key === key && assetSort.value.dir === 'desc' ? 'asc' : 'desc' }
}
const allSelected = computed(() =>
  assetDocs.value.length > 0 && assetDocs.value.every(d => selectedDocs.value.includes(d.name)))
function toggleDoc(name) {
  const i = selectedDocs.value.indexOf(name)
  if (i >= 0) selectedDocs.value.splice(i, 1)
  else selectedDocs.value.push(name)
}
function toggleAll() {
  selectedDocs.value = allSelected.value ? [] : assetDocs.value.map(d => d.name)
}
function openChunks(d) {
  switchTab('edit')
  toast(`已定位到「${d.name}」的分块（界面稿）`)
}

/* ================= 弹层（新建 / 重命名 / 选择 / 确认） ================= */
const dialog = ref(null)
const dialogInput = ref(null)
function openDialog(opts) {
  dialog.value = { kind: 'input', value: '', placeholder: '', hint: '', danger: false, options: [], ...opts }
  nextTick(() => dialogInput.value?.focus())
}
function closeDialog() { dialog.value = null }
function confirmDialog() {
  const d = dialog.value
  if (!d) return
  if (d.kind !== 'confirm' && !String(d.value ?? '').trim()) { toast('请填写内容'); return }
  const ret = d.apply ? d.apply(String(d.value ?? '').trim()) : undefined
  if (ret === false) return
  closeDialog()
}

/* ================= 空间 / 路径写操作（内存态） ================= */
const palette = ['#db2777', '#2563eb', '#0d9488', '#ea580c', '#7c3aed', '#b45309', '#0891b2', '#be123c']
let pathSeq = 0
const uidPath = () => `p${Date.now()}${pathSeq++}`
const today = todayStr()

function askCreateSpace() {
  openDialog({ title: '新建空间', placeholder: '如：法务知识', hint: '同时会创建一条默认路径', apply: name => createSpace(name) })
}
function createSpace(name) {
  if (spaces.value.some(s => s.name === name)) { toast('空间名称已存在'); return false }
  const id = Math.max(0, ...spaces.value.map(s => s.id)) + 1
  const rootPath = { id: uidPath(), name: '默认路径', docs: 0, size: '0 MB', owner: '未指派', updated: today, depth: 0, parent: null, links: [] }
  spaces.value.push({ id, name, desc: '新建空间', color: palette[spaces.value.length % palette.length], paths: [rootPath] })
  docStore.value[rootPath.id] = []
  spaceId.value = id
  pathId.value = rootPath.id
  collapsedPaths.value = []
  resetAssetFilters()
  toast(`已创建空间「${name}」`)
}
function askCreatePath(parent) {
  openDialog({
    title: parent ? '新建子目录' : '新建路径',
    placeholder: '路径名称',
    hint: parent ? `将创建在「${parent.name}」下` : `将创建在「${currentSpace.value.name}」根目录`,
    apply: name => createPath(name, parent || null)
  })
}
function createPath(name, parent) {
  const list = currentSpace.value.paths
  if (list.some(p => p.name === name && (p.parent || null) === (parent?.id || null))) { toast('同级已存在同名路径'); return false }
  const p = {
    id: uidPath(), name, docs: 0, size: '0 MB', owner: '未指派', updated: today,
    depth: parent ? parent.depth + 1 : 0, parent: parent?.id || null, links: []
  }
  list.push(p)
  docStore.value[p.id] = []
  if (parent) collapsedPaths.value = collapsedPaths.value.filter(x => x !== parent.id)
  pathId.value = p.id
  resetAssetFilters()
  toast(`已创建路径「${name}」`)
}
function askRenamePath() {
  openDialog({ title: '重命名路径', value: currentPath.value.name, apply: name => renamePath(name) })
}
function renamePath(name) {
  const p = currentPath.value
  if (name === p.name) return false
  const old = p.name
  p.name = name
  ;(docStore.value[p.id] || []).forEach(d => {
    if (d.name.startsWith(old + '-')) d.name = name + d.name.slice(old.length)
  })
  toast(`已重命名为「${name}」`)
}
function askDeletePath() {
  openDialog({
    title: '删除路径', kind: 'confirm', danger: true,
    hint: `将删除「${currentPath.value.name}」及其子目录与文档记录，不可撤销。`,
    apply: () => deletePath()
  })
}
function deletePath() {
  const list = currentSpace.value.paths
  if (list.length <= 1) { toast('至少保留一条路径'); return false }
  const ids = new Set([currentPath.value.id])
  let grew = true
  while (grew) {
    grew = false
    list.forEach(p => { if (p.parent && ids.has(p.parent) && !ids.has(p.id)) { ids.add(p.id); grew = true } })
  }
  const parent = list.find(p => p.id === currentPath.value.parent)
  const rest = list.filter(p => !ids.has(p.id))
  ids.forEach(pid => { delete docStore.value[pid] })
  currentSpace.value.paths = rest
  pathId.value = parent && rest.some(p => p.id === parent.id) ? parent.id : rest[0]?.id
  resetAssetFilters()
  toast('路径已删除')
}

/* ================= 文档写操作（内存态） ================= */
function addUploads(files) {
  const list = [...files]
  if (!list.length) { toast('未选择文件'); return }
  const p = currentPath.value
  const arr = docStore.value[p.id] || (docStore.value[p.id] = [])
  list.forEach(f => arr.unshift(makeDoc(f.name, f.size || 0)))
  p.docs += list.length
  p.updated = today
  toast(`已上传 ${list.length} 个文件，待入库`)
}
function reparseDoc(d) {
  if (d.status === '解析中') { toast('该文档正在解析中'); return }
  d.status = '解析中'
  toast(`已开始重新解析「${d.name}」`)
  const bytes = d.bytes || 0
  setTimeout(() => {
    if (d.status !== '解析中') return
    d.status = '已索引'
    d.chunks = Math.max(6, Math.round(bytes / 70000))
  }, 1200)
}
function askDeliver(names) {
  const list = names.filter(Boolean)
  if (!list.length) return
  const options = kbs.value.map(k => ({ value: k.name, label: k.name }))
  openDialog({
    title: list.length > 1 ? `投递 ${list.length} 篇至知识库` : '投递至知识库',
    kind: 'select',
    value: options[0]?.value || '',
    options,
    hint: '投递后按目标知识库的切分与向量模型重新索引',
    apply: kbName => deliverDocs(list, kbName)
  })
}
function deliverDocs(names, kbName) {
  if (!kbName) return false
  const p = currentPath.value
  names.forEach(n => {
    const d = (docStore.value[p.id] || []).find(x => x.name === n)
    if (!d) return
    d.inKb = kbName
    d.status = '解析中'
    const bytes = d.bytes || 0
    setTimeout(() => {
      if (d.status !== '解析中') return
      d.status = '已索引'
      d.chunks = d.chunks || Math.max(6, Math.round(bytes / 70000))
    }, 1200)
  })
  if (!p.links.includes(kbName)) p.links.push(kbName)
  selectedDocs.value = []
  toast(`已投递 ${names.length} 篇至「${kbName}」`)
}
function askMove(names) {
  const list = names.filter(Boolean)
  if (!list.length) return
  const targets = currentSpace.value.paths.filter(p => p.id !== currentPath.value.id)
  if (!targets.length) { toast('当前空间没有其他路径'); return }
  openDialog({
    title: list.length > 1 ? `移动 ${list.length} 篇文档` : '移动到路径',
    kind: 'select',
    value: targets[0].id,
    options: targets.map(p => ({ value: p.id, label: p.name })),
    apply: targetId => moveDocs(list, targetId)
  })
}
function moveDocs(names, targetId) {
  const from = currentPath.value
  const to = currentSpace.value.paths.find(p => p.id === targetId)
  if (!to) return false
  const src = docStore.value[from.id] || []
  const dst = docStore.value[to.id] || (docStore.value[to.id] = [])
  let moved = 0
  names.forEach(n => {
    const i = src.findIndex(d => d.name === n)
    if (i < 0) return
    dst.unshift(src.splice(i, 1)[0])
    moved++
  })
  if (!moved) { toast('没有可移动的文档'); return false }
  from.docs = Math.max(0, from.docs - moved)
  to.docs += moved
  to.updated = today
  selectedDocs.value = []
  toast(`已移动 ${moved} 篇至「${to.name}」`)
}
function askDeleteDocs(names) {
  const list = names.filter(Boolean)
  if (!list.length) return
  openDialog({
    title: '删除文档', kind: 'confirm', danger: true,
    hint: `将删除 ${list.length} 篇文档记录及其分块索引，不可撤销。`,
    apply: () => deleteDocs(list)
  })
}
function deleteDocs(names) {
  const p = currentPath.value
  const src = docStore.value[p.id] || []
  let removed = 0
  names.forEach(n => {
    const i = src.findIndex(d => d.name === n)
    if (i < 0) return
    src.splice(i, 1)
    removed++
  })
  p.docs = Math.max(0, p.docs - removed)
  selectedDocs.value = []
  toast(`已删除 ${removed} 篇文档`)
}
/* 拖拽上传 */
const dragActive = ref(false)
const dragDepth = ref(0)
const hasFiles = e => Array.from(e.dataTransfer?.types || []).includes('Files')
function onDragOver(e) {
  if (hasFiles(e)) dragActive.value = true
}
function onDragEnter(e) {
  if (!hasFiles(e)) return
  dragDepth.value += 1
  dragActive.value = true
}
function onDragLeave() {
  dragDepth.value = Math.max(0, dragDepth.value - 1)
  if (!dragDepth.value) dragActive.value = false
}
function onDropFiles(e) {
  dragDepth.value = 0
  dragActive.value = false
  const files = e.dataTransfer?.files
  if (files?.length) addUploads(files)
  else toast('未检测到可上传的文件')
}
/* 真实文件选择 */
const fileInputRef = ref(null)
function pickFiles() {
  fileInputRef.value?.click()
}
function onPickFiles(e) {
  const files = e.target.files
  if (files?.length) addUploads(files)
  else toast('未选择文件')
  e.target.value = ''
}
/* 行级「更多」菜单 */
const docMenu = ref(null)
function toggleDocMenu(e, d) {
  if (docMenu.value?.name === d.name) { docMenu.value = null; return }
  const r = e.currentTarget.getBoundingClientRect()
  const w = 148
  docMenu.value = {
    name: d.name,
    x: Math.max(8, Math.min(r.right - w, window.innerWidth - w - 8)),
    y: Math.min(r.bottom + 4, window.innerHeight - 150)
  }
}
function docMenuAction(kind) {
  const name = docMenu.value?.name
  docMenu.value = null
  if (!name) return
  const d = (docStore.value[currentPath.value.id] || []).find(x => x.name === name)
  if (!d) return
  if (kind === 'move') askMove([name])
  else if (kind === 'deliver') askDeliver([name])
  else if (kind === 'reparse') reparseDoc(d)
  else if (kind === 'delete') askDeleteDocs([name])
}
function closeDocMenu() {
  docMenu.value = null
  kbLinkMenu.value = null
}
/* 关联知识库浮层 */
const kbLinkMenu = ref(null)
function toggleKbLinkMenu(e) {
  if (kbLinkMenu.value) { kbLinkMenu.value = null; return }
  const r = e.currentTarget.getBoundingClientRect()
  const w = 180
  kbLinkMenu.value = {
    x: Math.max(8, Math.min(r.left, window.innerWidth - w - 8)),
    y: Math.min(r.bottom + 4, window.innerHeight - 190)
  }
}
function linkKb(name) {
  const links = currentPath.value.links
  if (!links.includes(name)) links.push(name)
  toast(`已关联「${name}」（界面稿）`)
  kbLinkMenu.value = null
}
function unlinkKb(name) {
  const links = currentPath.value.links
  const i = links.indexOf(name)
  if (i >= 0) links.splice(i, 1)
  toast(`已解除「${name}」的挂接（界面稿）`)
}

/* 路径列表：溢出时底部渐隐提示（macOS 浮层滚动条默认不常驻） */
const pathListRef = ref(null)
const pathMore = ref(false)
function listHasMore(el) {
  return !!el && el.scrollHeight - el.scrollTop - el.clientHeight > 4
}
function updateListHints() {
  pathMore.value = listHasMore(pathListRef.value)
}
watch([spaceId, pathId], () => nextTick(updateListHints))
onMounted(() => {
  updateListHints()
  window.addEventListener('resize', updateListHints)
  document.addEventListener('click', closeDocMenu)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', updateListHints)
  document.removeEventListener('click', closeDocMenu)
})

/* ================= 知识管理 ================= */
const kbQ = ref('')
const kbType = ref('')
const kbStore = ref('')
const kbStatus = ref('')
const kbs = ref([
  { id: 1, name: '产品知识库', desc: '产品手册 / FAQ / 版本说明', typeKey: 'file', type: '文件知识库', typeClass: 'pink', store: 'PostgreSQL', docs: 208, chunks: 2184, model: 'bge-m3', status: 'ready', statusText: '已索引', updated: '2026-12-04 10:12' },
  { id: 6, name: '测试kb文档', desc: '联调验证用，随时可清空', typeKey: 'doc', type: '文档知识库', typeClass: 'blue', store: 'PostgreSQL', docs: 3, chunks: 0, model: 'bge-m3', status: 'ready', statusText: '已索引', updated: '2026-12-04 15:20' },
  { id: 8, name: '金融法律法规', desc: '中国 / 港澳台 / 新加坡法规原文', typeKey: 'file', type: '文件知识库', typeClass: 'pink', store: 'PostgreSQL', docs: 422, chunks: 5892, model: 'bge-m3', status: 'ready', statusText: '已索引', updated: '2026-12-04 16:02' },
  { id: 9, name: '婚姻法大全', desc: '8 个法域婚姻家事法律', typeKey: 'file', type: '文件知识库', typeClass: 'pink', store: 'PostgreSQL', docs: 73, chunks: 2578, model: 'bge-m3', status: 'parsing', statusText: '解析中', updated: '2026-12-03 22:40' },
  { id: 12, name: '客服问答库', desc: '高频问题与标准答复', typeKey: 'golden', type: '黄金答案库', typeClass: 'gold', store: 'Elasticsearch', docs: 318, chunks: 318, model: 'text-embedding-ada-002', status: 'ready', statusText: '已索引', updated: '2026-12-02 09:31' },
  { id: 15, name: '黄金答案库', desc: '人工校验的标准问答对', typeKey: 'golden', type: '黄金答案库', typeClass: 'gold', store: 'PostgreSQL', docs: 64, chunks: 64, model: 'bge-m3', status: 'error', statusText: '部分异常', updated: '2026-11-29 18:07' }
])
/* 尚未挂接到当前路径的知识库 */
const linkableKbs = computed(() =>
  kbs.value.filter(k => !(currentPath.value.links || []).includes(k.name)))
/* 新建知识库（界面稿内存态） */
function askCreateKb() {
  openDialog({
    title: '新建知识库',
    placeholder: '知识库名称',
    hint: '将创建为文档知识库（PostgreSQL / bge-m3）',
    apply: name => createKb(name)
  })
}
function createKb(name) {
  if (kbs.value.some(k => k.name === name)) { toast('知识库名称已存在'); return false }
  const id = Math.max(0, ...kbs.value.map(k => k.id)) + 1
  kbs.value.push({
    id, name, desc: '新建知识库', typeKey: 'doc', type: '文档知识库', typeClass: 'blue',
    store: 'PostgreSQL', docs: 0, chunks: 0, model: 'bge-m3', status: 'ready', statusText: '已索引', updated: '刚刚'
  })
  toast(`已创建知识库「${name}」`)
}
/* 知识库三类形态（与新建知识库的类型一致） */
const ovTypeDefs = [
  { key: 'file', name: '文件知识库', short: '文件', color: '#db2777' },
  { key: 'doc', name: '文档知识库', short: '文档', color: '#2563eb' },
  { key: 'golden', name: '黄金答案库', short: '黄金', color: '#b45309' }
]
const ovTypeDist = computed(() => {
  const total = kbs.value.reduce((n, k) => n + k.docs, 0) || 1
  return ovTypeDefs.map(def => {
    const list = kbs.value.filter(k => k.typeKey === def.key)
    const docs = list.reduce((n, k) => n + k.docs, 0)
    return { ...def, count: list.length, docs, pct: Math.round(docs / total * 1000) / 10 }
  })
})
const filteredKbs = computed(() => {
  const q = kbQ.value.trim().toLowerCase()
  return kbs.value.filter(k =>
    (!q || k.name.toLowerCase().includes(q) || k.desc.toLowerCase().includes(q)) &&
    (!kbType.value || k.type === kbType.value) &&
    (!kbStore.value || k.store === kbStore.value) &&
    (!kbStatus.value || k.status === kbStatus.value))
})
/* 从概览 / 资产带参下钻到知识管理 */
function goManageFilter({ q = '', type = '', store = '', status = '' } = {}) {
  kbQ.value = q
  kbType.value = type
  kbStore.value = store
  kbStatus.value = status
  switchTab('manage')
}
function goManageKb(name) {
  goManageFilter({ q: name })
}
function goManageError() {
  goManageFilter({ status: 'error' })
}
/* 当前生效的筛选条件（可逐项清除） */
const kbFilterChips = computed(() => {
  const out = []
  if (kbQ.value) out.push({ key: 'q', label: `关键词「${kbQ.value}」`, clear: () => { kbQ.value = '' } })
  if (kbType.value) out.push({ key: 'type', label: `类型「${kbType.value}」`, clear: () => { kbType.value = '' } })
  if (kbStore.value) out.push({ key: 'store', label: `存储「${kbStore.value}」`, clear: () => { kbStore.value = '' } })
  if (kbStatus.value) {
    const map = { ready: '已索引', parsing: '解析中', error: '异常' }
    out.push({ key: 'status', label: `状态「${map[kbStatus.value] || kbStatus.value}」`, clear: () => { kbStatus.value = '' } })
  }
  return out
})
function clearKbFilters() {
  kbQ.value = ''
  kbType.value = ''
  kbStore.value = ''
  kbStatus.value = ''
}
const totalChunks = computed(() => kbs.value.reduce((n, k) => n + k.chunks, 0))
const avgChunks = computed(() => (totalChunks.value / (totalDocs.value || 1)).toFixed(1))

/* ================= 知识编辑 ================= */
const editKb = ref('金融法律法规 / 澳門')
const editDocs = [
  { id: 1, name: '管制財務公司活動', chunks: 24, size: '38 KB', updated: '2026-12-04 15:44' },
  { id: 2, name: '保險中介業務法', chunks: 55, size: '96 KB', updated: '2026-12-04 15:44' },
  { id: 3, name: '金融體系法律制度', chunks: 156, size: '264 KB', updated: '2026-12-04 15:44' },
  { id: 4, name: '訂定兌換店之設立及業務之新制度', chunks: 17, size: '26 KB', updated: '2026-12-04 15:44' }
]
const editDocId = ref(1)
const currentDoc = computed(() => editDocs.find(d => d.id === editDocId.value) || editDocs[0])
const chunkIdx = ref(0)
const editChunks = [
  { idx: 0, head: '第一章 引則 > 第一條 標的', tokens: 182, tags: ['法规', '澳門'], text: '本法令訂定財務公司之設立及業務制度，凡在澳門特別行政區經營財務公司業務者，均須遵守本法令之規定。' },
  { idx: 1, head: '第一章 引則 > 第二條 許可', tokens: 246, tags: ['法规'], text: '行政長官在考慮澳門金融管理局之意見並透過行政長官批示作出許可後，金融公司方得在澳門特別行政區設立。' },
  { idx: 2, head: '第一章 引則 > 第三條 公司形式', tokens: 168, tags: ['法规'], text: '金融公司以股份有限公司方式設立，其股票屬記名股票，並須遵守本澳一般公司法之規定。' },
  { idx: 3, head: '第二章 業務 > 第四條 業務範圍', tokens: 312, tags: ['法规', '核心'], text: '財務公司得從事本法令所允許之金融業務，包括但不限於存款、放款、匯兌、信用担保及其他經許可之業務。' }
]
const props = ref({ mode: '按段落', size: 512, overlap: 50, model: 'bge-m3', sens: '内部', owner: '合规部', tags: ['法规', '澳門', '已复核'] })
const tagDraft = ref('')
function addTag() {
  const t = tagDraft.value.trim()
  if (t && !props.value.tags.includes(t)) props.value.tags.push(t)
  tagDraft.value = ''
}
function removeTag(t) {
  props.value.tags = props.value.tags.filter(x => x !== t)
}

/* ================= 知识查询 ================= */
const query = ref({ q: '', mode: 'rag', topK: 5 })
const queryBusy = ref(false)
const results = ref([])
const backend = ref('')
const answer = ref('')
const answerModel = ref('omlx-inkling-2-mini-oq4e-mtp')
const demoHits = [
  { title: '管制財務公司活動', chunk: '第 2 块 · 第一章 引則', score: '0.677', tags: ['法规', '澳門'], text: '行政長官在考慮澳門金融管理局之意見並透過行政長官批示作出許可後，金融公司方得在澳門特別行政區設立。' },
  { title: '金融體系法律制度', chunk: '第 18 块 · 第二編 金融機構', score: '0.652', tags: ['法规'], text: '金融機構之設立、變更、合併及分立，須經澳門金融管理局許可，並符合資本充足與適格性要求。' },
  { title: '訂定兌換店之設立及業務之新制度', chunk: '第 4 块 · 第一章', score: '0.631', tags: ['法规'], text: '兌換店之設立須向澳門金融管理局提出申請，並提交業務計劃、股東資料及風險控制方案。' }
]
function runQuery(withAnswer = false) {
  if (!query.value.q.trim()) { toast('请先输入问题'); return }
  queryBusy.value = true
  setTimeout(() => {
    results.value = demoHits
    backend.value = { rag: 'semantic:bge-m3', semantic: 'semantic:bge-m3', fulltext: 'pg', keyword: 'keyword' }[query.value.mode] || 'rag'
    queryBusy.value = false
    if (withAnswer) {
      answer.value = '根据《管制財務公司活動》第二條，財務公司须先获行政长官许可（经澳门金融管理局意见）方可在澳门设立[1]；设立后还须符合《金融体系法律制度》关于资本与适格性的要求[2]。若涉及兑换业务，需另行申请兑换店牌照[3]。'
      toast('已生成回答（界面稿示例）')
    }
  }, 700)
}

/* ================= 知识评估 ================= */
const evalStats = [
  { label: '召回率', value: '92.4%', sub: '较上次 +1.8%', tone: 'up', icon: 'target' },
  { label: 'MRR', value: '0.81', sub: 'Top5 命中占比 96%', tone: '', icon: 'trend' },
  { label: '平均延迟', value: '320 ms', sub: '语义检索为主', tone: '', icon: 'clock' },
  { label: '评估用例', value: '128', sub: '覆盖 6 类问题', tone: '', icon: 'list' }
]
const evalSets = [
  { name: '法规问答基线', count: 64, last: '2026-12-03 18:20', pass: 92, status: 'ready', statusText: '已跑通' },
  { name: '婚姻法跨域', count: 32, last: '2026-12-02 21:05', pass: 85, status: 'ready', statusText: '已跑通' },
  { name: '产品 FAQ 回归', count: 32, last: '2026-11-30 10:12', pass: 96, status: 'ready', statusText: '已跑通' },
  { name: '边界与负例', count: 12, last: '—', pass: 0, status: 'parsing', statusText: '待运行' }
]
const evalTrend = [
  { label: '第1次', value: 86 }, { label: '第2次', value: 88 }, { label: '第3次', value: 90 },
  { label: '第4次', value: 91 }, { label: '第5次', value: 92 }
]
const evalDist = [
  { name: '事实型', pct: 94 }, { name: '条文定位', pct: 88 },
  { name: '跨文档', pct: 76 }, { name: '否定/边界', pct: 63 }
]

/* ================= 概览看板 ================= */
/* 最近 30 天（含今天）的日期标签 */
const ovDayLabel = offset => {
  const d = new Date()
  d.setDate(d.getDate() - offset)
  return `${d.getMonth() + 1}/${d.getDate()}`
}
const ovLineDefs = [
  { key: 'v', label: '检索次数', unit: '次', color: '#db2777' },
  { key: 'docs', label: '新增文档', unit: '篇', color: '#2563eb' },
  { key: 'chunks', label: '新增知识块', unit: '块', color: '#0d9488' }
]
/* 30 天原始数据，按范围切片；每个指标单独的真实刻度 */
const ovSeeds = {
  v: [168, 214, 186, 242, 205, 268, 301, 152, 198, 176, 231, 190, 254, 286, 141, 205, 163, 219, 178, 242, 270, 158, 221, 184, 236, 196, 262, 292, 149, 209],
  docs: [4, 7, 5, 8, 6, 9, 3, 5, 6, 4, 7, 5, 8, 2, 3, 6, 5, 8, 4, 7, 9, 4, 7, 6, 9, 5, 8, 3, 5, 6],
  chunks: [26, 96, 52, 74, 38, 88, 50, 44, 72, 58, 90, 42, 84, 66, 30, 78, 54, 86, 46, 92, 60, 36, 82, 50, 88, 40, 86, 64, 48, 76]
}
const ovAll = computed(() => ovSeeds.v.map((v, i) => ({
  label: ovDayLabel(29 - i), v, docs: ovSeeds.docs[i], chunks: ovSeeds.chunks[i]
})))
const ovRange = ref(7)
const ovMetric = ref('v')
const ovTrend = computed(() => ovAll.value.slice(-ovRange.value))
const ovDef = computed(() => ovLineDefs.find(d => d.key === ovMetric.value) || ovLineDefs[0])
const niceMax = v => {
  if (v <= 10) return Math.max(2, Math.ceil(v / 2) * 2)
  const p = Math.pow(10, Math.floor(Math.log10(v)))
  const candidates = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]
  return (candidates.find(c => v / p <= c) || 10) * p
}
const ovSeries = computed(() => {
  const values = ovTrend.value.map(d => d[ovMetric.value])
  const max = niceMax(Math.max(...values, 1))
  const n = values.length
  const xs = values.map((_, i) => n > 1 ? i / (n - 1) * 100 : 50)
  const ys = values.map(val => 100 - val / max * 100)
  const pts = values.map((_, i) => `${xs[i].toFixed(2)},${ys[i].toFixed(2)}`)
  const total = values.reduce((a, b) => a + b, 0)
  return {
    values, max, xs, ys, points: pts.join(' '),
    area: `0,100 ${pts.join(' ')} 100,100`,
    total,
    avgY: 100 - total / n / max * 100
  }
})
const ovYTicks = computed(() => {
  const m = ovSeries.value.max
  return [m, Math.round(m / 2), 0]
})
const ovXLabels = computed(() => {
  const n = ovTrend.value.length
  const step = n > 14 ? Math.ceil(n / 7) : 1
  return ovTrend.value.map((d, i) => ({ label: d.label, show: i % step === 0 || i === n - 1 }))
})
const ovHover = ref(-1)
watch([ovMetric, ovRange], () => { ovHover.value = -1 })
function ovHoverAt(e) {
  const rect = e.currentTarget.getBoundingClientRect()
  const n = ovTrend.value.length
  const ratio = rect.width ? (e.clientX - rect.left) / rect.width : 0
  ovHover.value = Math.max(0, Math.min(n - 1, Math.round(ratio * (n - 1))))
}
const ovTipShift = i =>
  i <= 0 ? 'translateX(4px)'
    : i >= ovTrend.value.length - 2 ? 'translateX(calc(-100% - 4px))'
      : 'translateX(-50%)'
const ovReadyCount = computed(() => kbs.value.filter(k => k.status === 'ready').length)
const ovParsingCount = computed(() => kbs.value.filter(k => k.status === 'parsing').length)
const ovErrorCount = computed(() => kbs.value.filter(k => k.status === 'error').length)
const ovErrorKbs = computed(() => kbs.value.filter(k => k.status === 'error'))
const ovErrorTitle = computed(() => {
  const list = ovErrorKbs.value
  if (!list.length) return ''
  return list.length === 1
    ? `「${list[0].name}」索引异常`
    : `${list.length} 个知识库索引异常（${list.map(k => k.name).join('、')}）`
})
const ovReadyPct = computed(() => Math.round(ovReadyCount.value / (kbs.value.length || 1) * 100))
const ovRingBg = computed(() => {
  const total = kbs.value.length || 1
  const a = Math.round(ovReadyCount.value / total * 100)
  const b = Math.round((ovReadyCount.value + ovParsingCount.value) / total * 100)
  return `conic-gradient(#16a34a 0 ${a}%, #c2620b ${a}% ${b}%, #c0392b ${b}% 100%)`
})
const ovWeekQueries = computed(() => ovAll.value.slice(-7).reduce((n, d) => n + d.v, 0))
/* 近 7 天与前 7 天环比（随指标切换） */
const ovMom = computed(() => {
  const key = ovMetric.value
  const cur = ovAll.value.slice(-7).reduce((n, d) => n + d[key], 0)
  const prev = ovAll.value.slice(-14, -7).reduce((n, d) => n + d[key], 0)
  if (!prev) return null
  const pct = (cur - prev) / prev * 100
  const up = pct >= 0
  return { cls: up ? 'up' : 'down', text: `较前 7 天 ${up ? '↑' : '↓'} ${Math.abs(pct).toFixed(1)}%` }
})
const ovStats = computed(() => [
  { label: '知识库', value: kbs.value.length, unit: '个', delta: '+1', sub: `跨 ${spaces.value.length} 个空间 · ${totalPaths.value} 条路径`, tone: 'up', icon: 'manage', go: 'manage' },
  { label: '文档总数', value: totalDocs.value.toLocaleString(), unit: '篇', delta: docWeeklyPct.value, sub: `本周新增 ${docWeeklyNew} 篇`, tone: 'up', icon: 'doc', go: 'assets' },
  { label: '分块总数', value: totalChunks.value.toLocaleString(), unit: '块', delta: '↑ 3.2%', sub: `平均 ${avgChunks.value} 块/篇`, tone: 'up', icon: 'chunk', go: 'edit' },
  { label: '占用空间', value: '12.4', unit: 'GB', delta: '↑ 6.2%', sub: 'PG 8.6 GB · ES 3.8 GB', tone: 'up', icon: 'disk', go: 'manage' },
  { label: '检索质量', value: ovWeekQueries.value.toLocaleString(), unit: '次', delta: '命中 92.4%', sub: `近 7 日检索 · 日均 ${Math.round(ovWeekQueries.value / 7)} 次`, tone: 'up', icon: 'query', go: 'eval' }
])
const ovHealthLegend = computed(() => {
  const total = kbs.value.length || 1
  const mk = (name, count, color, status) => ({ name, count, pct: Math.round(count / total * 100), color, status })
  return [
    mk('已索引', ovReadyCount.value, '#16a34a', 'ready'),
    mk('解析中', ovParsingCount.value, '#c2620b', 'parsing'),
    mk('异常', ovErrorCount.value, '#c0392b', 'error')
  ]
})
const ovTopKbs = computed(() => [...kbs.value].sort((a, b) => b.docs - a.docs).slice(0, 4))
const ovTopMax = computed(() => Math.max(...ovTopKbs.value.map(k => k.docs), 1))
const ovStorage = computed(() => {
  const sum = store => kbs.value.filter(k => k.store === store).reduce((n, k) => n + k.docs, 0)
  const pg = sum('PostgreSQL')
  const es = sum('Elasticsearch')
  const total = pg + es || 1
  const p1 = Math.round(pg / total * 100)
  return [
    { name: 'PostgreSQL', count: pg, pct: p1 },
    { name: 'Elasticsearch', count: es, pct: 100 - p1 }
  ]
})
const ovActivity = [
  { time: '10:12', title: '产品知识库重建索引完成', meta: '2,184 块 · 耗时 42s', tone: 'ok' },
  { time: '09:40', title: '金融法律法规新增 12 篇法规', meta: '中国大陆 · 合规部', tone: 'add' },
  { time: '09:05', title: '婚姻法大全解析中', meta: '73 篇 · 预计 6 分钟', tone: 'warn' },
  { time: '昨天', title: '客服问答库更新 318 条问答', meta: 'Elasticsearch', tone: '' }
]

/* ================= 左栏数量徽标 ================= */
const tabBadges = computed(() => ({
  overview: '',
  assets: `${totalPaths.value} 路径`,
  manage: `${kbs.value.length} 库`,
  edit: `${editDocs.length} 篇`,
  query: '',
  eval: `${evalSets.length} 集`
}))
</script>

<style scoped>
.kbw {
  --accent: #db2777; --accent-dark: #be185d; --soft: #fce7f0; --soft-2: #fdf2f8;
  --line: #e3e9f1; --line2: #eef2f8; --text: #16223a; --muted: #6b7a91; --faint: #97a4b8;
  --bg: #f3f6fb; --surface: #fff; --green: #16a34a; --orange: #c2620b; --red: #c0392b; --blue: #2563eb;
  --shadow: 0 1px 2px rgba(20, 40, 80, .04), 0 6px 18px rgba(20, 40, 80, .05);
  height: 100%; min-height: 0; display: flex; flex-direction: column; position: relative;
  background: var(--bg); color: var(--text); font-size: 12.5px; overflow: hidden;
  border: 1px solid var(--line); border-radius: 12px;
  box-shadow: 0 1px 2px rgba(20, 40, 80, .04), 0 10px 24px rgba(20, 40, 80, .06);
}
.kbw::before {
  content: ''; position: absolute; left: 0; right: 0; top: 0; height: 3px; z-index: 5; pointer-events: none;
  background: linear-gradient(90deg, #db2777, #7c3aed 58%, #2563eb);
}

/* ---------- 页头 ---------- */
.kbw-top {
  flex: none; display: flex; align-items: center; flex-wrap: wrap; gap: 8px 14px; padding: 12px 16px;
  background: var(--surface); border-bottom: 1px solid var(--line);
}
.kbw-brand { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 0 1 auto; overflow: hidden; }
.kbw-mark {
  width: 32px; height: 32px; border-radius: 9px; flex: none;
  display: grid; place-items: center; font-weight: 800; font-size: 15px; color: #fff;
  background: linear-gradient(135deg, #db2777, #7c3aed);
  box-shadow: 0 4px 10px rgba(219, 39, 119, .28);
}
.kbw-brand-txt { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.kbw-brand-txt strong {
  font-size: 14px; font-weight: 700; display: flex; align-items: center; gap: 6px;
  min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.kbw-brand-txt span { font-size: 11px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-new {
  font-size: 10.5px; font-weight: 600; color: var(--accent); background: var(--soft);
  border: 1px solid #f7c6dc; border-radius: 4px; padding: 1px 5px; letter-spacing: .3px;
}
.kbw-chip {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px;
  border-radius: 6px; font-size: 11px; border: 1px solid var(--line); background: #fff; color: var(--muted);
}
.kbw-chip.mini { height: 19px; font-size: 10px; }
.kbw-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; display: inline-block; flex: none; }
.kbw-top-acts { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-left: auto; min-width: 0; }
.kbw-top-ctx {
  display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 10px;
  border-radius: 8px; border: 1px solid var(--line2); background: #f7f9fc;
  font-size: 11px; color: var(--muted); white-space: nowrap; font-variant-numeric: tabular-nums;
}

/* ---------- 按钮 ---------- */
.kbw-btn {
  height: 28px; padding: 0 11px; border-radius: 6px; border: 1px solid var(--line);
  background: #fff; color: var(--text); font-size: 11.5px; cursor: pointer; white-space: nowrap;
  transition: border-color .15s, background .15s, color .15s;
}
.kbw-btn:hover { border-color: var(--accent); color: var(--accent); }
.kbw-btn:active { transform: translateY(1px); }
.kbw-btn.primary {
  background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600;
  box-shadow: 0 3px 8px rgba(219, 39, 119, .18);
}
.kbw-btn.primary:hover { background: var(--accent-dark); border-color: var(--accent-dark); color: #fff; }
.kbw-btn.sm { height: 24px; padding: 0 9px; font-size: 11px; }
.kbw-btn.ghost { border-color: transparent; background: transparent; }
.kbw-btn.ghost:hover { background: var(--soft-2); }
.kbw-btn.danger { color: var(--red); border-color: #f0d3d0; background: #fff; }
.kbw-btn.danger:hover { color: #fff; background: var(--red); border-color: var(--red); }
.kbw-btn:disabled { opacity: .5; cursor: not-allowed; }
.kbw-link {
  border: 0; background: transparent; padding: 0; color: var(--accent); font-size: 11.5px;
  cursor: pointer; margin-right: 8px;
}
.kbw-link:hover { text-decoration: underline; }
.kbw-link.danger { color: var(--red); }

/* ---------- 布局 ---------- */
.kbw-body { flex: 1; min-height: 0; display: flex; }
.kbw-rail {
  flex: none; width: 200px; padding: 12px 10px 10px; display: flex; flex-direction: column; gap: 2px;
  background: var(--surface); border-right: 1px solid var(--line); transition: width .16s ease;
}
.kbw-rail-title {
  display: flex; align-items: center; gap: 6px;
  font-size: 10px; letter-spacing: .8px; color: var(--faint); padding: 2px 8px 10px; font-weight: 600;
}
.kbw-rail-toggle {
  margin-left: auto; width: 22px; height: 22px; flex: none; display: grid; place-items: center;
  border: 1px solid transparent; border-radius: 5px; background: transparent; color: var(--faint); cursor: pointer;
  transition: background .15s, color .15s, border-color .15s;
}
.kbw-rail-toggle:hover { background: #f2f4f9; color: var(--accent); border-color: var(--line2); }
.kbw-rail-toggle :deep(svg) { width: 14px; height: 14px; }
.kbw-rail-toggle.rev :deep(svg) { transform: scaleX(-1); }
.kbw-rail.mini { width: 56px; padding: 12px 8px 10px; }
.kbw-rail.mini .kbw-rail-title { justify-content: center; padding: 2px 0 10px; }
.kbw-rail.mini .kbw-rail-title span { display: none; }
.kbw-rail.mini .kbw-rail-toggle { margin-left: 0; }
.kbw-rail.mini .kbw-rail-item { justify-content: center; padding: 9px 0; gap: 0; }
.kbw-rail.mini .kbw-rail-txt, .kbw-rail.mini .kbw-rail-count,
.kbw-rail.mini .kbw-rail-foot { display: none; }
.kbw-rail-item {
  position: relative; display: flex; align-items: center; gap: 9px; padding: 8px 8px 8px 9px;
  border: 1px solid transparent; border-radius: 9px; background: transparent; cursor: pointer; text-align: left;
  transition: background .16s, border-color .16s, transform .16s;
}
.kbw-rail-item:hover { background: #f7f9fc; border-color: var(--line2); transform: translateX(1px); }
.kbw-rail-item.active {
  background: linear-gradient(90deg, var(--soft-2), #fff);
  border-color: #f7c6dc; box-shadow: 0 1px 2px rgba(219, 39, 119, .06);
}
.kbw-rail-ico {
  width: 26px; height: 26px; flex: none; color: var(--muted); position: relative;
  display: grid; place-items: center; border-radius: 7px; background: #f2f4f9;
  transition: background .16s, color .16s;
}
.kbw-rail-ico > span { display: grid; place-items: center; }
.kbw-rail-dot {
  position: absolute; right: -2px; top: -2px; width: 7px; height: 7px; border-radius: 50%;
  background: var(--red); box-shadow: 0 0 0 2px #fff;
}
.kbw-rail-ico :deep(svg) { width: 15px; height: 15px; }
.kbw-rail-item.active .kbw-rail-ico { background: var(--soft); color: var(--accent); }
.kbw-rail-txt { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.kbw-rail-txt b { font-size: 12.5px; font-weight: 600; color: var(--text); }
.kbw-rail-txt i { font-size: 10px; font-style: normal; color: var(--faint); }
.kbw-rail-item.active .kbw-rail-txt b { color: var(--accent); }
.kbw-rail-count {
  margin-left: auto; flex: none; font-size: 10.5px; color: var(--muted); background: #f2f4f9;
  border-radius: 9px; padding: 2px 6px; font-variant-numeric: tabular-nums; white-space: nowrap;
}
.kbw-rail-item.active .kbw-rail-count { background: #fff; color: var(--accent); border: 1px solid #f7c6dc; padding: 1px 5px; }
.kbw-rail-bar {
  position: absolute; left: 0; top: 9px; bottom: 9px; width: 3px; border-radius: 0 3px 3px 0;
  background: linear-gradient(180deg, #db2777, #7c3aed);
}
.kbw-rail-foot {
  margin-top: auto; padding: 9px 10px; border-radius: 9px; background: #f7f9fc;
  border: 1px dashed var(--line); display: flex; flex-direction: column; gap: 3px;
}
.kbw-rail-foot-t {
  display: flex; align-items: center; gap: 5px;
  font-size: 10px; font-weight: 700; color: var(--muted); letter-spacing: .5px;
}
.kbw-rail-foot span:last-child { font-size: 10px; color: var(--faint); line-height: 1.5; }
.kbw-dot.live { background: var(--green); box-shadow: 0 0 0 3px rgba(22, 163, 74, .14); }

.kbw-main { flex: 1; min-width: 0; min-height: 0; overflow: auto; padding: 14px 16px 18px; }

/* ---------- 面板通用 ---------- */
.kbw-pane { display: flex; flex-direction: column; gap: 12px; min-height: 100%; }
.kbw-pane-fill { height: 100%; min-height: 0; overflow: auto; }
.kbw-eyebrow {
  display: inline-block; margin-bottom: 5px; padding: 1px 6px;
  font-size: 10.5px; font-weight: 700; letter-spacing: 1.2px; color: var(--accent);
  background: var(--soft-2); border: 1px solid #f7c6dc; border-radius: 4px;
}
.kbw-pane-head { display: flex; align-items: flex-start; gap: 12px; }
.kbw-pane-head h2 { margin: 0 0 3px; font-size: 17px; font-weight: 700; letter-spacing: .2px; }
.kbw-pane-head p { margin: 0; font-size: 11.5px; color: var(--muted); }
.kbw-pane-acts { margin-left: auto; display: flex; gap: 6px; flex: none; }

.kbw-card {
  background: var(--surface); border: 1px solid var(--line); border-radius: 10px;
  box-shadow: var(--shadow); display: flex; flex-direction: column; min-width: 0;
}
.kbw-card-h {
  display: flex; align-items: center; gap: 7px; padding: 10px 12px; border-bottom: 1px solid var(--line2);
  font-size: 12px; font-weight: 600;
}
.kbw-card-h i {
  font-style: normal; font-size: 10px; color: var(--muted); background: #f2f4f9;
  border-radius: 9px; padding: 1px 6px;
}
.kbw-card-h .kbw-input { margin-left: auto; }
.kbw-card-h-act { margin-left: auto; display: flex; gap: 2px; }
.kbw-grow { flex: 1; min-height: 0; }
.kbw-grow-gap { flex: 1; }

/* ---------- 统计卡 ---------- */
.kbw-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.kbw-stat {
  background: var(--surface); border: 1px solid var(--line); border-radius: 10px;
  padding: 10px 12px 11px; display: flex; flex-direction: column; gap: 2px; box-shadow: var(--shadow);
  transition: border-color .16s, box-shadow .16s, transform .16s;
}
.kbw-stat:hover { border-color: #d9e3f2; box-shadow: 0 4px 14px rgba(20, 40, 80, .08); transform: translateY(-1px); }
.kbw-stat-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 2px; }
.kbw-stat-label { font-size: 11px; color: var(--muted); }
.kbw-stat-ico {
  width: 24px; height: 24px; border-radius: 7px; flex: none;
  display: grid; place-items: center; color: var(--muted); background: #f2f4f9;
}
.kbw-stat-ico :deep(svg) { width: 14px; height: 14px; }
.kbw-stat-ico.up { color: var(--green); background: #f1faf4; }
.kbw-stat-ico.down { color: var(--red); background: #fdf2f2; }
.kbw-stat-value { font-size: 22px; font-weight: 700; letter-spacing: -.5px; font-variant-numeric: tabular-nums; }
.kbw-stat-sub { font-size: 10.5px; color: var(--faint); }
.kbw-stat-sub.up { color: var(--green); }
.kbw-stat-sub.down { color: var(--orange); }

/* ---------- 资产管理 ---------- */
.kbw-assets { flex: 1; min-height: 0; display: grid; grid-template-columns: 272px minmax(0, 1fr); gap: 10px; }
.kbw-assets-left { display: flex; flex-direction: column; min-height: 0; }
.kbw-col-nav { flex: 1; min-height: 0; overflow: hidden; position: relative; }
.kbw-col-detail { min-height: 0; overflow: hidden; }
.kbw-list-fade {
  position: absolute; left: 1px; right: 1px; bottom: 1px; height: 26px; pointer-events: none;
  border-radius: 0 0 9px 9px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0), #fff 78%);
}
/* 空间切换器 */
.kbw-space-switch {
  flex: none; display: flex; align-items: center; gap: 9px; padding: 9px 10px;
  border-bottom: 1px solid var(--line2); background: #fafbfd;
}
.kbw-space-switch .kbw-space-ava {
  width: 30px; height: 30px; border-radius: 8px; flex: none;
  display: grid; place-items: center; font-size: 13px; font-weight: 700;
}
.kbw-space-switch-main { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.kbw-space-select {
  appearance: none; border: 0; background: transparent; padding: 0 14px 0 0; margin: 0;
  font-size: 12.5px; font-weight: 600; color: var(--text); cursor: pointer;
  background-image: linear-gradient(45deg, transparent 50%, #97a4b8 50%), linear-gradient(135deg, #97a4b8 50%, transparent 50%);
  background-position: calc(100% - 7px) 55%, calc(100% - 3px) 55%;
  background-size: 4px 4px, 4px 4px; background-repeat: no-repeat;
  max-width: 100%; text-overflow: ellipsis;
}
.kbw-space-select:focus { outline: none; color: var(--accent); }
.kbw-space-switch-main i {
  font-style: normal; font-size: 10.5px; color: var(--faint);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-tree-head { border-bottom: 1px solid var(--line2); }
.kbw-tree-search {
  flex: none; display: flex; align-items: center; gap: 4px; padding: 6px 8px;
  border-bottom: 1px solid var(--line2); background: #fafbfd;
}
.kbw-tree-search .kbw-input.sm { flex: 1; width: auto; }
.kbw-tree-empty { padding: 18px 8px; text-align: center; font-size: 11px; color: var(--faint); }

.kbw-path-list { flex: 1; min-height: 0; padding: 4px 6px; display: flex; flex-direction: column; gap: 1px; overflow: auto; }
.kbw-path-row {
  display: flex; align-items: center; gap: 8px; padding: 6px 8px; border: 1px solid transparent;
  border-radius: 8px; background: transparent; cursor: pointer; text-align: left;
  transition: background .15s, border-color .15s;
}
.kbw-path-row:hover { background: #f8fafd; }
.kbw-path-row.active { background: linear-gradient(90deg, var(--soft-2), #fff); border-color: #f7c6dc; }
.kbw-path-caret { width: 16px; height: 18px; flex: none; display: grid; place-items: center; color: #b9c4d4; }
.kbw-path-caret :deep(svg) { width: 12px; height: 12px; }
.kbw-path-caret:not(:empty):hover { color: var(--accent); }
.kbw-path-row:hover .kbw-path-caret:not(:empty) { color: var(--muted); }
.kbw-path-ico {
  width: 26px; height: 26px; border-radius: 7px; flex: none;
  display: grid; place-items: center; background: #f2f5fa; color: var(--muted);
}
.kbw-path-ico :deep(svg) { width: 13px; height: 13px; }
.kbw-path-row.active .kbw-path-ico { background: var(--soft); color: var(--accent); }
.kbw-path-txt { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.kbw-path-txt b { font-size: 11.5px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-path-txt i { font-size: 10.5px; font-style: normal; color: var(--faint); }
.kbw-path-row.active .kbw-path-txt b { color: var(--accent); }
.kbw-path-add {
  width: 20px; height: 20px; flex: none; display: grid; place-items: center;
  border-radius: 5px; color: var(--faint); opacity: 0; cursor: pointer;
  transition: opacity .15s, background .15s, color .15s;
}
.kbw-path-add :deep(svg) { width: 12px; height: 12px; }
.kbw-path-row:hover .kbw-path-add, .kbw-path-row.active .kbw-path-add { opacity: 1; }
.kbw-path-add:hover { background: var(--soft); color: var(--accent); }

/* 路径详情 */
.kbw-detail-head {
  flex: none; display: flex; align-items: center; gap: 10px;
  padding: 9px 12px; border-bottom: 1px solid var(--line2);
}
.kbw-detail-title { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.kbw-detail-crumb {
  font-size: 10.5px; color: var(--faint); letter-spacing: .2px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-detail-title b {
  font-size: 13px; font-weight: 700; color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-detail-crumb .kbw-crumb-sep { margin: 0 4px; color: #c3ccda; }
.kbw-title-line { display: flex; align-items: baseline; gap: 8px; min-width: 0; }
.kbw-title-line > b { flex: none; max-width: 45%; }
.kbw-title-meta {
  flex: 1; min-width: 0; font-size: 10.5px; color: var(--faint);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-detail-bar { flex: none; border-bottom: 1px solid var(--line2); }
.kbw-detail-bar .kbw-input { width: 200px; }
.kbw-doc-cell { display: flex; align-items: center; gap: 9px; min-width: 0; }
.kbw-doc-name { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.kbw-doc-name b {
  font-size: 11.5px; font-weight: 600;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-doc-name i { font-size: 10.5px; font-style: normal; color: var(--faint); white-space: nowrap; }
.kbw-col-detail .kbw-table { table-layout: fixed; }
.kbw-col-detail .kbw-table th:nth-child(1), .kbw-col-detail .kbw-table td:nth-child(1) { width: 34px; }
.kbw-col-detail .kbw-table th:nth-child(3), .kbw-col-detail .kbw-table td:nth-child(3) { width: 58px; }
.kbw-col-detail .kbw-table th:nth-child(4), .kbw-col-detail .kbw-table td:nth-child(4) { width: 74px; }
.kbw-col-detail .kbw-table th:nth-child(5), .kbw-col-detail .kbw-table td:nth-child(5) { width: 96px; }
.kbw-col-detail .kbw-table th:nth-child(6), .kbw-col-detail .kbw-table td:nth-child(6) { width: 78px; }
.kbw-col-detail .kbw-table th:nth-child(7), .kbw-col-detail .kbw-table td:nth-child(7) { width: 112px; }
.kbw-col-detail .kbw-table td .kbw-doc-name { max-width: 100%; }
/* 已挂接知识库 */
.kbw-crumb-link { cursor: pointer; color: var(--muted); }
.kbw-crumb-link:hover { color: var(--accent); }
.kbw-detail-links {
  flex: none; display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
  padding: 7px 12px; border-bottom: 1px solid var(--line2);
}
.kbw-links-t { font-size: 10.5px; color: var(--faint); margin-right: 2px; }
.kbw-kb-pill {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px;
  border-radius: 6px; border: 1px solid #e3ebf8; background: #f7f9fd; color: var(--blue);
  font-size: 11px; cursor: pointer; transition: border-color .15s, background .15s;
}
.kbw-kb-pill :deep(svg) { width: 11px; height: 11px; }
.kbw-kb-pill:hover { border-color: var(--blue); background: #fff; }
.kbw-kb-pill.add { color: var(--muted); background: #fff; border-style: dashed; }
.kbw-kb-pill.add:hover { color: var(--accent); border-color: var(--accent); }
/* 批量操作条 */
.kbw-batch {
  flex: none; display: flex; align-items: center; gap: 6px; padding: 7px 12px;
  background: #fff8f2; border-bottom: 1px solid #f7e3cf;
}
.kbw-batch-n { font-size: 11px; font-weight: 600; color: #a4500f; }
/* 文档表交互 */
.kbw-doc-table .w-check { width: 34px; text-align: center; padding-right: 0; }
.kbw-doc-table .w-check input { width: 13px; height: 13px; accent-color: var(--accent); cursor: pointer; }
.kbw-doc-table .th-sort { cursor: pointer; user-select: none; }
.kbw-doc-table .th-sort:hover { color: var(--text); }
.kbw-doc-table .th-sort i { margin-left: 2px; font-style: normal; color: var(--accent); }
.kbw-doc-table tbody tr.is-sel td { background: #fffafc; }
.kbw-table-wrap.is-drag { position: relative; }
.kbw-drop {
  position: absolute; inset: 6px; z-index: 2; display: grid; place-content: center; justify-items: center;
  gap: 3px; border: 1.5px dashed var(--accent); border-radius: 10px;
  background: rgba(255, 255, 255, .94); color: var(--accent); pointer-events: none;
}
.kbw-drop b { font-size: 12.5px; }
.kbw-drop span { font-size: 10.5px; color: var(--muted); }
.kbw-empty-hint { display: block; margin-top: 5px; font-size: 10.5px; color: #b3bece; }
.kbw-empty-drop { cursor: pointer; }
.kbw-empty-drop:hover { color: var(--accent); }
.kbw-more {
  width: 18px; height: 18px; border: 0; background: transparent; color: var(--faint);
  border-radius: 4px; display: inline-grid; place-items: center; cursor: pointer;
  vertical-align: middle; margin-left: 2px;
}
.kbw-more :deep(svg) { width: 13px; height: 13px; }
.kbw-more:hover { background: #f2f4f9; color: var(--text); }
/* 行级「更多」浮层 */
.kbw-doc-menu {
  position: fixed; z-index: 70; width: 148px; padding: 5px;
  background: #fff; border: 1px solid var(--line); border-radius: 9px;
  box-shadow: 0 12px 28px rgba(16, 30, 55, .18); display: flex; flex-direction: column;
}
.kbw-doc-menu > b {
  padding: 4px 7px 6px; margin-bottom: 3px; border-bottom: 1px solid var(--line2);
  font-size: 10.5px; font-weight: 600; color: var(--faint);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-doc-menu button {
  border: 0; background: transparent; text-align: left; padding: 6px 7px; border-radius: 6px;
  font-size: 11.5px; color: var(--text); cursor: pointer;
}
.kbw-doc-menu button:hover { background: #f6f8fc; color: var(--accent); }
.kbw-doc-menu button.danger { color: var(--red); }
.kbw-doc-menu button.danger:hover { background: #fdf2f2; }
/* 关联知识库浮层 */
.kbw-link-menu {
  position: fixed; z-index: 70; width: 180px; max-height: 220px; overflow: auto; padding: 5px;
  background: #fff; border: 1px solid var(--line); border-radius: 9px;
  box-shadow: 0 12px 28px rgba(16, 30, 55, .18); display: flex; flex-direction: column;
}
.kbw-link-menu > b {
  padding: 4px 7px 6px; margin-bottom: 3px; border-bottom: 1px solid var(--line2);
  font-size: 10.5px; font-weight: 600; color: var(--faint);
}
.kbw-link-menu button {
  border: 0; background: transparent; text-align: left; padding: 6px 7px; border-radius: 6px;
  font-size: 11.5px; color: var(--text); cursor: pointer;
}
.kbw-link-menu button:hover { background: #f6f8fc; color: var(--accent); }
.kbw-link-empty { padding: 6px 7px; font-size: 10.5px; color: var(--faint); }
.kbw-pill-x {
  width: 13px; height: 13px; margin-left: 1px; border-radius: 3px; font-style: normal;
  display: inline-grid; place-items: center; font-size: 12px; line-height: 1; color: var(--faint);
  opacity: 0; transition: opacity .15s, background .15s, color .15s;
}
.kbw-kb-pill:hover .kbw-pill-x { opacity: 1; }
.kbw-pill-x:hover { background: #fde8ee; color: var(--red); }
.kbw-foot-sort { color: var(--muted); }
.kbw-select.sm { height: 24px; font-size: 11px; padding: 0 6px; }
.kbw-detail-foot {
  flex: none; padding: 7px 12px; border-top: 1px solid var(--line2); background: #fafbfd;
  font-size: 10.5px; color: var(--faint); white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}

.kbw-tree { padding: 6px; overflow: auto; display: flex; flex-direction: column; gap: 1px; }
.kbw-tree-row {
  display: flex; align-items: center; gap: 7px; height: 30px; padding-right: 8px;
  border: 0; border-radius: 6px; background: transparent; cursor: pointer; text-align: left;
}
.kbw-tree-row:hover { background: #f7f9fc; }
.kbw-tree-row.active { background: var(--soft-2); }
.kbw-tree-caret { color: var(--faint); display: grid; place-items: center; flex: none; }
.kbw-tree-caret :deep(svg) { width: 13px; height: 13px; }
.kbw-tree-row.active .kbw-tree-caret { color: var(--accent); }
.kbw-tree-name { flex: 1; min-width: 0; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-tree-count { font-size: 10px; color: var(--faint); }

.kbw-sub-h {
  margin: 4px 12px 6px; padding-top: 8px; border-top: 1px solid var(--line2);
  font-size: 10.5px; font-weight: 700; color: var(--muted); letter-spacing: .4px;
}
.kbw-file {
  width: 32px; height: 20px; border-radius: 4px; flex: none; font-size: 10px; font-weight: 700;
  display: grid; place-items: center; color: var(--blue); background: #eef4ff; letter-spacing: .3px;
}

/* ---------- 通用控件 ---------- */
.kbw-input, .kbw-select {
  height: 28px; padding: 0 9px; border: 1px solid var(--line); border-radius: 6px;
  background: #fff; color: var(--text); font-size: 11.5px; outline: none; min-width: 0;
}
.kbw-input:focus, .kbw-select:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--soft); }
.kbw-input.sm { height: 24px; width: 96px; font-size: 11px; }
.kbw-input.lg { height: 34px; flex: 1; font-size: 12.5px; }
.kbw-input::placeholder { color: var(--faint); }
.kbw-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; padding: 10px 12px; border-bottom: 1px solid var(--line2); }
.kbw-toolbar .kbw-input { width: 220px; }
.kbw-muted { color: var(--muted); }
.kbw-faint { color: var(--faint); font-size: 10.5px; }
.kbw-mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 10.5px; color: var(--muted); }
.kbw-empty { padding: 30px 12px; text-align: center; color: var(--faint); font-size: 11.5px; }
.kbw-empty.tall { padding: 56px 16px; line-height: 1.7; }
.kbw-loading { padding: 34px; text-align: center; color: var(--muted); font-size: 11.5px; }

/* ---------- 表格 ---------- */
.kbw-table-wrap { overflow: auto; flex: 1; min-height: 0; }
.kbw-table { width: 100%; border-collapse: collapse; }
.kbw-table th {
  position: sticky; top: 0; z-index: 1; text-align: left; font-size: 11px; font-weight: 600;
  color: var(--muted); background: #fafbfd; padding: 8px 10px; border-bottom: 1px solid var(--line);
  white-space: nowrap;
}
.kbw-table td { padding: 9px 10px; border-bottom: 1px solid var(--line2); font-size: 12px; vertical-align: middle; }
.kbw-table tbody tr:hover td { background: #fcfdff; }
.kbw-table .num { text-align: right; font-variant-numeric: tabular-nums; }
.kbw-table .w-name { min-width: 190px; }
.kbw-table .w-act { width: 88px; text-align: right; }
.kbw-kb-name { font-size: 12px; font-weight: 600; }
.kbw-kb-desc { font-size: 10.5px; color: var(--faint); margin-top: 1px; }
.kbw-badge {
  display: inline-block; font-size: 10px; padding: 1px 6px; border-radius: 4px;
  background: #f2f4f9; color: var(--muted); white-space: nowrap;
}
.kbw-badge.pink { background: var(--soft); color: var(--accent); }
.kbw-badge.blue { background: #eef4ff; color: var(--blue); }
.kbw-badge.gold { background: #fff7e6; color: #b7791f; }
.kbw-badge.soft { background: #f7f9fc; color: var(--muted); }
.kbw-badge.ok { background: #f1faf4; color: var(--green); }
.kbw-badge.warn { background: #fff7e6; color: #b7791f; }
.kbw-badge.danger { background: #fdf2f2; color: var(--red); }
.kbw-status { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; white-space: nowrap; }
.kbw-status.ready { color: var(--green); }
.kbw-status.parsing { color: var(--orange); }
.kbw-status.error { color: var(--red); }
.kbw-pager {
  display: flex; align-items: center; gap: 7px; padding: 8px 12px; border-top: 1px solid var(--line2);
  font-size: 11px; color: var(--muted);
}
.kbw-page-no { font-variant-numeric: tabular-nums; }

/* ---------- 知识编辑 ---------- */
.kbw-editor { flex: 1; min-height: 0; display: grid; grid-template-columns: 218px minmax(0, 1fr) 246px; gap: 10px; }
.kbw-edit-tree, .kbw-edit-main, .kbw-edit-props { min-height: 320px; }
.kbw-edit-kb { padding: 8px 10px 4px; }
.kbw-kb-chip {
  display: inline-block; font-size: 10.5px; color: var(--muted); background: #f7f9fc;
  border: 1px solid var(--line); border-radius: 5px; padding: 3px 7px; max-width: 100%;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-edit-head {
  display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-bottom: 1px solid var(--line2);
}
.kbw-edit-head b { font-size: 13px; margin-right: 8px; }
.kbw-edit-head span { font-size: 10.5px; }
.kbw-edit-head-acts { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.kbw-chunkbar {
  display: flex; align-items: center; gap: 14px; padding: 7px 12px; border-bottom: 1px solid var(--line2);
  font-size: 11px; color: var(--muted);
}
.kbw-chunkbar span.active { color: var(--accent); font-weight: 600; position: relative; }
.kbw-chunkbar span.active::after {
  content: ''; position: absolute; left: 0; right: 0; bottom: -8px; height: 2px; background: var(--accent);
}
.kbw-chunk-list { padding: 8px; overflow: auto; display: flex; flex-direction: column; gap: 6px; }
.kbw-chunk {
  display: flex; gap: 10px; padding: 9px 10px; border: 1px solid var(--line2); border-radius: 8px;
  background: #fff; cursor: pointer; transition: border-color .15s, box-shadow .15s;
}
.kbw-chunk:hover { border-color: #d8e2f0; box-shadow: var(--shadow); }
.kbw-chunk.active { border-color: #f7c6dc; background: var(--soft-2); }
.kbw-chunk-side { display: flex; flex-direction: column; gap: 3px; width: 62px; flex: none; }
.kbw-chunk-idx { font-size: 11px; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
.kbw-chunk-score { font-size: 10.5px; color: var(--faint); }
.kbw-chunk-body { flex: 1; min-width: 0; }
.kbw-chunk-title { font-size: 11.5px; font-weight: 600; margin-bottom: 3px; }
.kbw-chunk-body p { margin: 0; font-size: 11.5px; line-height: 1.65; color: #33415a; }
.kbw-chunk-tags { display: flex; gap: 4px; margin-top: 5px; }
.kbw-chunk-acts { display: flex; flex-direction: column; gap: 3px; flex: none; }
.kbw-icon-btn {
  width: 22px; height: 22px; display: grid; place-items: center; border: 1px solid transparent;
  border-radius: 5px; background: transparent; color: var(--faint); cursor: pointer;
}
.kbw-icon-btn :deep(svg) { width: 13px; height: 13px; }
.kbw-icon-btn:hover { background: #fff; border-color: var(--line); color: var(--accent); }
.kbw-icon-btn.on { background: var(--soft); color: var(--accent); border-color: #f7c6dc; }
.kbw-prop { padding: 6px 12px; display: flex; flex-direction: column; gap: 5px; }
.kbw-prop label { font-size: 10.5px; color: var(--muted); display: flex; justify-content: space-between; }
.kbw-prop label b { color: var(--text); font-weight: 600; }
.kbw-prop input[type="range"] { width: 100%; accent-color: var(--accent); height: 3px; }
.kbw-tag {
  display: inline-flex; align-items: center; gap: 3px; font-size: 10px; color: var(--accent);
  background: var(--soft-2); border: 1px solid #f7c6dc; border-radius: 4px; padding: 1px 6px;
}
.kbw-tag i { cursor: pointer; font-style: normal; color: var(--faint); }
.kbw-tag i:hover { color: var(--red); }
.kbw-tag-edit { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.kbw-tag-input { border: 0; outline: none; font-size: 10.5px; width: 52px; color: var(--text); }

/* ---------- 查询 ---------- */
.kbw-query-bar { display: flex; flex-direction: row; flex-wrap: wrap; align-items: center; gap: 7px; padding: 10px 12px; }
.kbw-query-bar .kbw-input.lg { flex: 1 1 220px; }
.kbw-query-body { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 330px; gap: 10px; }
.kbw-results { min-height: 320px; }
.kbw-hit-list { padding: 8px; display: flex; flex-direction: column; gap: 7px; overflow: auto; }
.kbw-hit { border: 1px solid var(--line2); border-radius: 8px; padding: 9px 10px; }
.kbw-hit:hover { border-color: #d8e2f0; }
.kbw-hit-top { display: flex; align-items: center; gap: 7px; }
.kbw-rank {
  width: 18px; height: 18px; border-radius: 5px; display: grid; place-items: center;
  font-size: 10px; font-weight: 700; color: var(--accent); background: var(--soft); flex: none;
}
.kbw-hit-title { font-size: 12px; font-weight: 600; }
.kbw-hit-chunk { font-size: 10px; color: var(--faint); }
.kbw-score {
  font-size: 10.5px; font-weight: 700; color: var(--green); background: #f4fbf6;
  border: 1px solid #c7ebd2; border-radius: 4px; padding: 1px 6px; font-variant-numeric: tabular-nums;
}
.kbw-hit-text { margin: 6px 0 0; font-size: 11.5px; line-height: 1.65; color: #33415a; }
.kbw-hit-foot { display: flex; align-items: center; gap: 4px; margin-top: 6px; }
.kbw-answer { min-height: 320px; }
.kbw-answer-body { padding: 11px 12px; overflow: auto; }
.kbw-answer-body p { margin: 0; font-size: 11.5px; line-height: 1.8; color: #33415a; }
.kbw-cites { margin-top: 10px; }
.kbw-cites .kbw-sub-h { margin: 0 0 6px; padding-top: 8px; }
.kbw-cite { display: flex; gap: 6px; padding: 4px 0; font-size: 10.5px; color: var(--muted); }
.kbw-cite-no { color: var(--accent); font-weight: 700; }
.kbw-cite-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* ---------- 评估 ---------- */
.kbw-eval { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 10px; }
.kbw-eval-sets, .kbw-eval-chart { min-height: 280px; }
.kbw-progress { display: flex; align-items: center; gap: 7px; min-width: 110px; }
.kbw-progress-track, .kbw-progress { position: relative; }
.kbw-progress span.kbw-progress-bar {
  height: 5px; border-radius: 3px; background: linear-gradient(90deg, #db2777, #f472b6);
  display: block; max-width: 100%;
}
.kbw-progress::before {
  content: ''; position: absolute; left: 0; top: 50%; transform: translateY(-50%);
  width: calc(100% - 32px); height: 5px; border-radius: 3px; background: #eef2f8;
}
.kbw-progress b { font-size: 10.5px; font-weight: 600; color: var(--text); min-width: 32px; text-align: right; }
.kbw-bars { display: flex; align-items: flex-end; gap: 12px; height: 150px; padding: 14px 16px 6px; }
.kbw-bar-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px; height: 100%; justify-content: flex-end; }
.kbw-bar-value { font-size: 10px; color: var(--muted); font-variant-numeric: tabular-nums; }
.kbw-bar { width: 100%; max-width: 34px; flex: 1; background: #f2f6fd; border-radius: 5px 5px 3px 3px; display: flex; align-items: flex-end; }
.kbw-bar span { width: 100%; border-radius: 5px 5px 3px 3px; background: linear-gradient(180deg, #f472b6, #db2777); }
.kbw-bar-label { font-size: 10.5px; color: var(--faint); }
.kbw-dist { padding: 2px 14px 12px; display: flex; flex-direction: column; gap: 7px; }
.kbw-dist-row { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--muted); }
.kbw-dist-row > span:first-child { width: 68px; flex: none; }
.kbw-dist-track { flex: 1; height: 6px; border-radius: 3px; background: #eef2f8; overflow: hidden; }
.kbw-dist-track i { display: block; height: 100%; border-radius: 3px; background: var(--accent); }
.kbw-dist-row b { width: 34px; text-align: right; font-weight: 600; color: var(--text); font-variant-numeric: tabular-nums; }

/* ---------- 概览 ---------- */
.kbw-kpis { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.kbw-kpi {
  background: var(--surface); border: 1px solid var(--line); border-radius: 10px;
  padding: 9px 11px 10px; display: flex; flex-direction: column; gap: 3px;
  box-shadow: var(--shadow); min-width: 0;
  transition: border-color .16s, box-shadow .16s, transform .16s;
}
.kbw-kpi:hover { border-color: #d9e3f2; box-shadow: 0 4px 14px rgba(20, 40, 80, .08); transform: translateY(-1px); }
.kbw-kpi-top { display: flex; align-items: center; gap: 6px; min-width: 0; }
.kbw-kpi-ico {
  width: 23px; height: 23px; border-radius: 7px; flex: none;
  display: grid; place-items: center; color: var(--muted); background: #f2f4f9;
}
.kbw-kpi-ico :deep(svg) { width: 13px; height: 13px; }
.kbw-kpi-ico.up { color: var(--green); background: #f1faf4; }
.kbw-kpi-ico.down { color: var(--red); background: #fdf2f2; }
.kbw-kpi-label {
  font-size: 11px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-kpi-delta {
  margin-left: auto; flex: none; font-size: 10.5px; font-weight: 700; border-radius: 9px;
  padding: 1px 5px; font-variant-numeric: tabular-nums; color: var(--green); background: #f1faf4;
}
.kbw-kpi-delta.down { color: var(--red); background: #fdf2f2; }
.kbw-kpi-value {
  display: flex; align-items: baseline; gap: 3px; font-size: 22px; font-weight: 700;
  letter-spacing: -.6px; line-height: 1.15; font-variant-numeric: tabular-nums;
}
.kbw-kpi-value em { font-style: normal; font-size: 10px; font-weight: 500; letter-spacing: 0; color: var(--faint); }
.kbw-kpi-sub { font-size: 10.5px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.kbw-ov-alertbar {
  display: flex; align-items: center; gap: 8px; padding: 7px 10px; border-radius: 9px;
  background: #fdf3f3; border: 1px solid #f6dada; color: #8e3b31; font-size: 11px; min-width: 0;
}
.kbw-ov-alert-ico {
  width: 22px; height: 22px; border-radius: 6px; flex: none;
  display: grid; place-items: center; color: var(--red); background: #fbe6e6;
}
.kbw-ov-alert-ico :deep(svg) { width: 13px; height: 13px; }
.kbw-ov-alertbar b { font-weight: 700; font-size: 11.5px; color: #7d2a22; white-space: nowrap; }
.kbw-ov-alertbar > span:nth-child(3) {
  min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #a4564c;
}

.kbw-ov { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 10px; }
.kbw-ov-pane .kbw-ov-main, .kbw-ov-pane .kbw-ov-side { display: flex; flex-direction: column; gap: 10px; min-height: 0; }
.kbw-ov-pane .kbw-ov-trend { flex: none; height: 286px; overflow: hidden; }
.kbw-ov-pane .kbw-ov-bottom { flex: none; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 10px; }
.kbw-ov-pane .kbw-ov-side > .kbw-card { flex: none; }
.kbw-ov-pane .kbw-ov-side > .kbw-ov-activity { flex: 1 1 0; }
.kbw-ov-pane .kbw-ov-activity { min-height: 178px; }
/* 趋势卡：指标 Tab + 范围切换 */
.kbw-ov-trend-h { flex-wrap: wrap; row-gap: 6px; }
.kbw-ov-tabs { display: flex; align-items: center; gap: 2px; padding: 2px; border-radius: 7px; background: #f4f6fa; }
.kbw-ov-tabs button {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px;
  border: 0; border-radius: 5px; background: transparent; color: var(--muted);
  font-size: 11px; cursor: pointer; transition: background .15s, color .15s;
}
.kbw-ov-tabs button i { width: 5px; height: 5px; border-radius: 50%; opacity: .55; }
.kbw-ov-tabs button:hover { color: var(--text); }
.kbw-ov-tabs button.on { background: #fff; color: var(--text); font-weight: 600; box-shadow: 0 1px 3px rgba(20, 40, 80, .1); }
.kbw-ov-tabs button.on i { opacity: 1; }
.kbw-ov-range { display: flex; align-items: center; gap: 2px; padding: 2px; border-radius: 7px; background: #f4f6fa; flex: none; }
.kbw-ov-range button {
  height: 22px; padding: 0 9px; border: 0; border-radius: 5px; background: transparent;
  color: var(--muted); font-size: 11px; cursor: pointer; transition: background .15s, color .15s;
}
.kbw-ov-range button.on { background: #fff; color: var(--accent); font-weight: 600; box-shadow: 0 1px 3px rgba(20, 40, 80, .1); }
.kbw-ov-trend-sum {
  flex: none; display: flex; align-items: baseline; gap: 4px;
  padding: 8px 13px 0; font-variant-numeric: tabular-nums;
}
.kbw-ov-trend-sum b { font-size: 19px; font-weight: 700; letter-spacing: -.4px; }
.kbw-ov-trend-sum span { font-size: 10.5px; color: var(--faint); }
.kbw-ov-trend-sum i { margin-left: 6px; font-style: normal; font-size: 10.5px; color: var(--faint); }
.kbw-ov-mom {
  margin-left: auto; flex: none; font-size: 10.5px; font-weight: 700; padding: 1px 6px;
  border-radius: 9px; font-variant-numeric: tabular-nums;
}
.kbw-ov-mom.up { color: var(--green); background: #f1faf4; }
.kbw-ov-mom.down { color: var(--red); background: #fdf2f2; }
.kbw-kpi-go { cursor: pointer; }
.kbw-kpi-go:hover { border-color: #f2b8d1; }
.kbw-filter-chip { gap: 4px; background: #fff4f2; color: var(--red); border-color: #f6dada; }
.kbw-filter-clear {
  border: 0; background: transparent; color: var(--muted); font-size: 10.5px;
  cursor: pointer; padding: 0 2px; text-decoration: underline; text-underline-offset: 2px;
}
.kbw-filter-clear:hover { color: var(--accent); }
.kbw-chip-x {
  border: 0; background: transparent; color: inherit; cursor: pointer; font-size: 12px;
  line-height: 1; padding: 0 1px;
}
.kbw-ov-rank-card { min-height: 0; }
.kbw-ov-type-card { min-height: 0; }
.kbw-ov-note { font-size: 10.5px; color: var(--faint); white-space: nowrap; }
.kbw-ov-series { flex: none; display: flex; align-items: center; flex-wrap: wrap; gap: 4px; row-gap: 4px; }
.kbw-ov-series-item {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 7px;
  border: 1px solid var(--line); border-radius: 6px; background: #fff; color: var(--muted);
  font-size: 10.5px; white-space: nowrap;
}
.kbw-ov-series-item > i { width: 5px; height: 5px; padding: 0; border-radius: 50%; flex: none; }
.kbw-ov-series-item b { font-size: 11px; font-weight: 700; color: var(--text); font-variant-numeric: tabular-nums; }

/* 折线图 */
.kbw-chart {
  flex: 1; min-height: 0; display: grid;
  grid-template-columns: 34px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr) 16px;
  gap: 2px 6px; padding: 10px 13px 6px;
}
.kbw-chart-y {
  grid-area: 1 / 1; display: flex; flex-direction: column; justify-content: space-between;
  align-items: flex-end; font-size: 10.5px; color: var(--faint); font-variant-numeric: tabular-nums;
  line-height: 1; padding: 0;
}
.kbw-chart-plot { grid-area: 1 / 2; position: relative; min-height: 0; overflow: visible; }
.kbw-chart-grid { position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: space-between; }
.kbw-chart-grid i { display: block; height: 0; border-top: 1px dashed #e9eff8; }
.kbw-chart-grid i:last-child { border-top-style: solid; border-color: #dfe6f1; }
.kbw-chart-svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.kbw-chart-dots { position: absolute; inset: 0; }
.kbw-chart-dots i {
  position: absolute; width: 7px; height: 7px; border-radius: 50%;
  background: #fff; border: 2px solid var(--accent);
  translate: -50% -50%;
  box-shadow: 0 0 0 2px rgba(219, 39, 119, .1);
  transition: transform .15s, box-shadow .15s;
}
.kbw-chart-dots i:hover { transform: scale(1.35); box-shadow: 0 0 0 3px rgba(219, 39, 119, .18); }
.kbw-chart-dots i.on { transform: scale(1.3); box-shadow: 0 0 0 3px rgba(22, 34, 58, .12); }
.kbw-chart-guide {
  position: absolute; top: 0; bottom: 0; width: 0; pointer-events: none;
  border-left: 1px dashed #cbd5e1;
}
.kbw-chart-avg {
  position: absolute; left: 0; right: 0; height: 0; pointer-events: none;
  border-top: 1px dashed #cfd9e6;
}
.kbw-chart-avg span {
  position: absolute; right: 1px; top: -13px; font-size: 10px; color: var(--faint);
  background: #fff; padding: 0 3px; line-height: 1;
}
.kbw-chart-anchor {
  position: absolute; width: 9px; height: 9px; border-radius: 50%; pointer-events: none;
  background: #fff; border: 2.5px solid var(--accent); translate: -50% -50%; z-index: 2;
  box-shadow: 0 0 0 3px rgba(22, 34, 58, .1);
}
.kbw-chart-tip {
  position: absolute; top: 4px; z-index: 3; pointer-events: none;
  min-width: 112px; padding: 6px 9px 7px; border-radius: 8px;
  background: rgba(22, 34, 58, .95); color: #fff; font-size: 10.5px;
  box-shadow: 0 8px 20px rgba(10, 20, 40, .24);
}
.kbw-chart-tip > b {
  display: block; margin-bottom: 3px; font-size: 10.5px; font-weight: 500;
  letter-spacing: .2px; color: #c2cee0;
}
.kbw-chart-tip > div { display: flex; align-items: center; gap: 5px; padding: 1px 0; }
.kbw-chart-tip > div > i { width: 5px; height: 5px; border-radius: 50%; flex: none; }
.kbw-chart-tip > div > span { color: #c2cee0; }
.kbw-chart-tip em {
  margin-left: auto; font-style: normal; font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.kbw-chart-tip em small { margin-left: 2px; font-size: 10px; font-weight: 400; color: #93a4bd; }
.kbw-chart-x {
  grid-area: 2 / 2; display: flex; justify-content: space-between; align-items: center;
  font-size: 10.5px; color: var(--faint); line-height: 1;
}

/* 规模排行 */
.kbw-ov-rank { flex: 1; padding: 8px 12px 10px; display: flex; flex-direction: column; justify-content: space-evenly; gap: 6px; overflow: auto; min-height: 0; }
.kbw-ov-rank-row { display: flex; align-items: center; gap: 7px; font-size: 11.5px; }
.kbw-ov-rank-name {
  min-width: 96px; max-width: 150px; flex: 0 1 auto;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-ov-rank-track { flex: 1 1 40px; min-width: 30px; height: 6px; border-radius: 3px; background: #eef2f8; overflow: hidden; }
.kbw-ov-rank-track i {
  display: block; height: 100%; border-radius: 3px;
  background: linear-gradient(90deg, #f472b6, #db2777);
}
.kbw-ov-rank-row b { width: 48px; flex: none; text-align: right; font-variant-numeric: tabular-nums; }
.kbw-ov-rank-row em {
  width: 62px; flex: none; text-align: right; font-style: normal; font-size: 10.5px;
  color: var(--faint); font-variant-numeric: tabular-nums;
}
.kbw-ov-rank-row.is-link { cursor: pointer; padding: 2px 4px; margin: 0 -4px; border-radius: 5px; }
.kbw-ov-rank-row.is-link:hover { background: #f7f9fc; }
.kbw-type-legend .is-link, .kbw-ov-legend .is-link, .kbw-store-legend .is-link {
  cursor: pointer; border-radius: 5px; padding: 1px 3px; margin: 0 -3px;
}
.kbw-type-legend .is-link:hover, .kbw-ov-legend .is-link:hover, .kbw-store-legend .is-link:hover {
  background: #f7f9fc; color: var(--text);
}

/* 知识库类型分布 */
.kbw-type-body {
  flex: 1; min-height: 0; display: flex; flex-direction: column; justify-content: center;
  gap: 10px; padding: 10px 12px 12px;
}
.kbw-type-bar { display: flex; height: 8px; border-radius: 4px; overflow: hidden; background: #eef2f8; }
.kbw-type-bar span { display: block; height: 100%; }
.kbw-type-legend { display: flex; flex-direction: column; gap: 7px; font-size: 10.5px; color: var(--muted); }
.kbw-type-legend > div { display: flex; align-items: center; gap: 6px; min-width: 0; }
.kbw-type-legend i { width: 6px; height: 6px; border-radius: 2px; flex: none; }
.kbw-type-legend > div > span {
  flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-type-legend em { flex: none; font-style: normal; font-size: 10.5px; color: var(--faint); }
.kbw-type-legend b {
  flex: none; font-weight: 600; color: var(--text); font-variant-numeric: tabular-nums;
}
.kbw-type-legend .pct {
  flex: none; width: 36px; text-align: right; color: var(--faint); font-variant-numeric: tabular-nums;
}

/* 右栏 */
.kbw-ov-health { flex: 1.25; min-height: 132px; }
.kbw-health-body { flex: 1; min-height: 0; display: flex; align-items: center; gap: 14px; padding: 10px 13px; }
.kbw-ring { width: 84px; height: 84px; border-radius: 50%; flex: none; display: grid; place-items: center; }
.kbw-ring-in {
  width: 62px; height: 62px; border-radius: 50%; background: #fff;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px;
  box-shadow: inset 0 0 0 1px var(--line2);
}
.kbw-ring-in b { font-size: 16px; font-weight: 700; letter-spacing: -.5px; }
.kbw-ring-in span { font-size: 10px; color: var(--faint); }
.kbw-ov-legend { display: flex; flex-direction: column; gap: 6px; font-size: 10.5px; color: var(--muted); flex: 1; min-width: 0; }
.kbw-ov-legend div { display: flex; align-items: center; gap: 6px; }
.kbw-ov-legend span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-ov-legend b {
  margin-left: auto; color: var(--text); font-weight: 600;
  font-variant-numeric: tabular-nums; font-size: 10.5px;
}
.kbw-ov-legend em {
  width: 28px; flex: none; text-align: right; font-style: normal; font-size: 10.5px;
  color: var(--faint); font-variant-numeric: tabular-nums;
}
.kbw-ov-store { flex: none; min-height: 92px; }
.kbw-store-body { padding: 9px 13px 10px; display: flex; flex-direction: column; gap: 8px; }
.kbw-store-bar { display: flex; height: 8px; border-radius: 4px; overflow: hidden; background: #eef2f8; }
.kbw-store-bar span { display: block; height: 100%; background: linear-gradient(90deg, #f472b6, #db2777); }
.kbw-store-bar span.alt { background: linear-gradient(90deg, #93c5fd, #2563eb); }
.kbw-store-legend { display: flex; flex-direction: column; gap: 5px; font-size: 10.5px; color: var(--muted); }
.kbw-store-legend div { display: flex; align-items: center; gap: 6px; min-width: 0; }
.kbw-store-legend i { width: 6px; height: 6px; border-radius: 2px; background: #db2777; flex: none; }
.kbw-store-legend i.alt { background: #2563eb; }
.kbw-store-legend span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-store-legend b { margin-left: auto; font-weight: 600; color: var(--text); font-variant-numeric: tabular-nums; }
.kbw-store-legend em {
  width: 28px; flex: none; text-align: right; font-style: normal; font-size: 10.5px;
  color: var(--faint); font-variant-numeric: tabular-nums;
}
.kbw-ov-activity { flex: 1.35; min-height: 126px; overflow: hidden; }
.kbw-activity { flex: 1; min-height: 0; overflow: auto; padding: 2px 13px 6px; display: flex; flex-direction: column; }
.kbw-activity-row { display: flex; align-items: flex-start; gap: 8px; padding: 6px 0; border-bottom: 1px dashed var(--line2); }
.kbw-activity-row:last-child { border-bottom: 0; }
.kbw-activity-dot { width: 6px; height: 6px; border-radius: 50%; margin-top: 4px; flex: none; background: var(--blue); }
.kbw-activity-dot.ok { background: var(--green); }
.kbw-activity-dot.add { background: var(--accent); }
.kbw-activity-dot.warn { background: var(--orange); }
.kbw-activity-txt { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.kbw-activity-txt b {
  font-size: 11px; font-weight: 600;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.kbw-activity-txt span { font-size: 10.5px; color: var(--faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbw-activity-time {
  flex: none; margin-top: 1px; font-size: 10.5px; color: var(--faint);
  font-variant-numeric: tabular-nums;
}

/* ---------- 提示 ---------- */
.kbw-modal-mask {
  position: fixed; inset: 0; z-index: 90; padding: 16px;
  background: rgba(15, 23, 42, .32); display: grid; place-items: center;
}
.kbw-modal {
  width: 320px; max-width: 100%; padding: 14px 16px; border-radius: 12px; background: #fff;
  box-shadow: 0 24px 60px rgba(10, 20, 40, .3); display: flex; flex-direction: column; gap: 10px;
}
.kbw-modal > b { font-size: 13px; }
.kbw-modal-hint { margin: -2px 0 0; font-size: 11px; color: var(--muted); line-height: 1.55; }
.kbw-modal .kbw-input, .kbw-modal .kbw-select { width: 100%; }
.kbw-modal-acts { display: flex; justify-content: flex-end; gap: 6px; margin-top: 2px; }
.kbw-tip {
  position: fixed; left: 50%; bottom: 26px; transform: translateX(-50%); z-index: 60;
  background: #16223a; color: #fff; font-size: 12px; padding: 8px 14px; border-radius: 8px;
  box-shadow: 0 10px 26px rgba(10, 20, 40, .28);
}
.kbw-fade-enter-active, .kbw-fade-leave-active { transition: opacity .18s, transform .18s; }
.kbw-fade-enter-from, .kbw-fade-leave-to { opacity: 0; transform: translate(-50%, 6px); }

/* ---------- 滚动条 ---------- */
.kbw-main, .kbw-tree, .kbw-table-wrap,
.kbw-chunk-list, .kbw-hit-list, .kbw-answer-body { scrollbar-width: thin; scrollbar-color: #d5dfee transparent; }
.kbw-space-list, .kbw-path-list { overscroll-behavior: contain; scrollbar-gutter: stable; }
.kbw-space-list::-webkit-scrollbar, .kbw-path-list::-webkit-scrollbar,
.kbw-main::-webkit-scrollbar, .kbw-tree::-webkit-scrollbar,
.kbw-table-wrap::-webkit-scrollbar, .kbw-chunk-list::-webkit-scrollbar,
.kbw-hit-list::-webkit-scrollbar, .kbw-answer-body::-webkit-scrollbar { width: 8px; height: 8px; }
.kbw-space-list::-webkit-scrollbar-track, .kbw-path-list::-webkit-scrollbar-track { background: transparent; }
.kbw-space-list::-webkit-scrollbar-thumb, .kbw-path-list::-webkit-scrollbar-thumb,
.kbw-main::-webkit-scrollbar-thumb, .kbw-tree::-webkit-scrollbar-thumb,
.kbw-table-wrap::-webkit-scrollbar-thumb, .kbw-chunk-list::-webkit-scrollbar-thumb,
.kbw-hit-list::-webkit-scrollbar-thumb, .kbw-answer-body::-webkit-scrollbar-thumb {
  background: #dbe3f0; border-radius: 8px; border: 2px solid transparent; background-clip: content-box;
}
.kbw-space-list::-webkit-scrollbar-thumb:hover, .kbw-path-list::-webkit-scrollbar-thumb:hover,
.kbw-main::-webkit-scrollbar-thumb:hover { background: #c3d0e4; background-clip: content-box; }

/* ---------- 响应式 ---------- */
@media (max-width: 1180px) {
  .kbw-pane-fill { height: auto; min-height: 100%; overflow: visible; }
  .kbw-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .kbw-ov { grid-template-columns: minmax(0, 1fr); }
  .kbw-ov-pane .kbw-ov-side {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  .kbw-ov-pane .kbw-ov-side > .kbw-card { min-height: 150px; }
  .kbw-ov-pane .kbw-ov-activity { grid-column: 1 / -1; min-height: 160px; }
  .kbw-ov-pane .kbw-ov-store { min-height: 0; }
  .kbw-assets { grid-template-columns: minmax(0, 1fr); }
  .kbw-assets-left { flex: none; }
  .kbw-col-nav { flex: none; height: 268px; }
  .kbw-editor { grid-template-columns: 200px minmax(0, 1fr); }
  .kbw-edit-props { grid-column: 1 / -1; }
  .kbw-query-body, .kbw-eval { grid-template-columns: minmax(0, 1fr); }
  .kbw-table .w-name { min-width: 160px; }
}
@media (max-width: 860px) {
  .kbw-top { padding: 10px 12px; gap: 8px 10px; }
  .kbw-brand { flex: 1 1 100%; }
  .kbw-brand-txt span { display: none; }
  .kbw-top-acts { width: 100%; margin-left: 0; justify-content: flex-start; }
  .kbw-body { flex-direction: column; }
  .kbw-rail { width: auto; flex-direction: row; overflow-x: auto; padding: 8px; gap: 4px; border-right: 0; border-bottom: 1px solid var(--line); }
  .kbw-rail.mini { width: auto; padding: 8px; flex-direction: row; }
  .kbw-rail.mini .kbw-rail-item { padding: 7px 10px; }
  .kbw-rail.mini .kbw-rail-txt { display: flex; }
  .kbw-rail.mini .kbw-rail-txt i { display: none; }
  .kbw-rail.mini .kbw-rail-toggle { display: none; }
  .kbw-rail-title, .kbw-rail-foot { display: none; }
  .kbw-rail-count { display: none; }
  .kbw-rail-item { flex: none; padding: 7px 10px; }
  .kbw-rail-txt i { display: none; }
  .kbw-rail-bar { display: none; }
  .kbw-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kbw-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kbw-ov-rank-name { width: 96px; }
  .kbw-chart { padding: 8px 9px 4px; grid-template-columns: 28px minmax(0, 1fr); }
  .kbw-assets, .kbw-editor { grid-template-columns: minmax(0, 1fr); }
  .kbw-main { padding: 12px; }
  .kbw-pane-head { flex-wrap: wrap; }
}
@media (max-width: 560px) {
  .kbw-ov-trend-h { row-gap: 6px; }
  .kbw-ov-tabs { order: 3; width: 100%; }
  .kbw-ov-tabs button { flex: 1 1 0; justify-content: center; }
  .kbw-ov-trend-sum { flex-wrap: wrap; padding-top: 6px; }
  .kbw-ov-pane .kbw-ov-trend { height: 264px; }
  .kbw-ov-bottom, .kbw-ov-pane .kbw-ov-bottom { grid-template-columns: minmax(0, 1fr); }
  .kbw-ov-side { display: flex; flex-direction: column; }
  .kbw-ov-side > .kbw-card { min-height: 0; }
  .kbw-ov-alertbar { flex-wrap: wrap; }
  .kbw-kpi-value { font-size: 20px; }
  .kbw-rail { padding: 6px; }
  .kbw-rail-item { padding: 6px 8px; gap: 6px; }
  .kbw-rail-ico { display: none; }
  .kbw-rail-txt b { font-size: 11px; }
  .kbw-pane-acts { width: 100%; margin-left: 0; }
  .kbw-col-nav { height: 244px; }
  .kbw-col-detail .kbw-table th:nth-child(3), .kbw-col-detail .kbw-table td:nth-child(3),
  .kbw-col-detail .kbw-table th:nth-child(4), .kbw-col-detail .kbw-table td:nth-child(4),
  .kbw-col-detail .kbw-table th:nth-child(5), .kbw-col-detail .kbw-table td:nth-child(5) { display: none; }
  .kbw-col-detail .kbw-table th:nth-child(6), .kbw-col-detail .kbw-table td:nth-child(6) { width: 72px; }
  .kbw-col-detail .kbw-table th:nth-child(7), .kbw-col-detail .kbw-table td:nth-child(7) { width: 88px; }
  .kbw-toolbar .kbw-input { flex: 1 1 100%; width: auto; }
  .kbw-toolbar .kbw-select { flex: 1 1 0; }
  .kbw-toolbar .kbw-grow-gap { display: none; }
  .kbw-top-acts :deep(.ai-ctx-chip) { max-width: 108px; }
  .kbw-top-acts :deep(.ai-ctx) { min-width: 0; }
  .kbw-hide-sm { display: none; }
}
@media (max-width: 400px) {
  .kbw-rail-item { padding: 6px 6px; }
}
</style>
