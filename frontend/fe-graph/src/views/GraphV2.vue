<template>
  <div class="v2-shell">
    <div class="v2-badge">新版</div>

    <!-- ===== 顶栏：查询 / 视角 / 图谱-表格切换 / 导出 ===== -->
    <header class="v2-top">
      <div class="v2-brand">
        <span class="v2-mark">G</span>
        <div>
          <div class="v2-brand-t">GraphScope · 知识图谱</div>
          <div class="v2-brand-s">场景探索 / 图例 / 检查器 · 参考 Neo4j Bloom · NebulaGraph Studio</div>
        </div>
      </div>
      <div class="v2-search">
        <div class="v2-qmode">
          <button :class="{ on: queryMode === 'ai' }" @click="queryMode = 'ai'" title="统一检索图谱">检索</button>
          <button :class="{ on: queryMode === 'cypher' }" @click="queryMode = 'cypher'" title="Cypher 查询">SQL</button>
          <select v-if="queryMode === 'ai'" v-model="aiMode" class="v2-select sm" title="检索方式">
            <option value="fulltext">全文检索</option>
            <option value="semantic">语义检索</option>
            <option value="rag">RAG 检索</option>
            <option value="keyword">关键词检索</option>
          </select>
        </div>
        <input v-model="queryText" class="v2-input"
               :placeholder="queryMode === 'ai' ? '用自然语言提问，如：谁与孙悟空是师徒关系？' : '搜索实体，或直接输入 MATCH (n) RETURN n LIMIT 10'"
               @keydown.enter="runQuery" />
        <button class="v2-btn primary" :disabled="busy.query" @click="runQuery">{{ busy.query ? '查询中…' : '查询' }}</button>
      </div>
      <span class="v2-label">视角</span>
      <select v-model="perspective" class="v2-select sm" @change="onPerspective">
        <option>全部视角</option><option>服务与客户</option><option>状态与方案</option>
      </select>
      <div class="v2-spacer"></div>
      <div class="v2-tabs">
        <button :class="{ on: view === 'graph' }" @click="view = 'graph'">图谱</button>
        <button :class="{ on: view === 'data' }" @click="view = 'data'">数据表</button>
        <button :class="{ on: view === 'model' }" @click="view = 'model'">实体类</button>
        <button :class="{ on: view === 'legal' }" @click="view = 'legal'">法规</button>
      </div>
      <button class="v2-btn" @click="openSceneSave">保存场景</button>
      <button class="v2-btn" @click="exportScene">导出场景</button>
    </header>

    <!-- ===== 上下文栏：空间 / 图谱切换 + 新建 / 重命名 / 删除 ===== -->
    <div class="v2-ctx">
      <span class="v2-label">空间</span>
      <select v-model.number="spaceId" class="v2-select" @change="onSpaceChange">
        <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}（{{ s.graphCount || 0 }}）</option>
      </select>
      <span class="v2-vline"></span>
      <span class="v2-label">图谱名称</span>
      <select v-model.number="graphId" class="v2-select" @change="onGraphChange">
        <option v-for="g in spaceGraphs" :key="g.id" :value="g.id">{{ g.name }}</option>
      </select>
      <span class="v2-vline"></span>
      <span class="v2-label">版本</span>
      <select v-model.number="versionNo" class="v2-select sm" title="版本快照">
        <option :value="0">当前版本</option>
        <option v-for="v in versions" :key="v.id" :value="v.version_no">v{{ v.version_no }} · {{ v.note || v.op }}</option>
      </select>
      <button class="v2-btn sm" :disabled="!versionNo || curGraph?.editable === false" @click="restoreVersion">恢复</button>
      <button class="v2-btn sm" @click="openGraphModal('new')">＋ 新建</button>
      <button class="v2-btn sm" :disabled="!curGraph" @click="openGraphModal('rename')">重命名</button>
      <button class="v2-btn sm danger" :disabled="!curGraph || curGraph.editable === false" @click="removeGraph">删除</button>
      <input v-model="graphQ" class="v2-input sm" placeholder="服务端过滤节点/关系" @keydown.enter="reloadGraph" />
      <button class="v2-btn sm" :disabled="loading" @click="reloadGraph">筛选</button>
      <button class="v2-btn sm" :title="leftCollapsed ? '展开左栏' : '收起左栏'" @click="togglePanel('left')">{{ leftCollapsed ? '»' : '«' }}</button>
      <button class="v2-btn sm" :title="rightCollapsed ? '展开右栏' : '收起右栏'" @click="togglePanel('right')">{{ rightCollapsed ? '«' : '»' }}</button>
      <AiContextBar kind="graph" />
      <div class="v2-spacer"></div>
      <span class="v2-ctx-meta" v-if="curGraph">
        已载入 {{ visibleNodes.length }}/{{ graphTotals.nodes }} 节点 · {{ visibleEdges.length }}/{{ graphTotals.edges }} 关系
        <template v-if="forceDowngraded"> · 大图已降级为网格布局</template>
      </span>
      <button v-if="graphHasMore" class="v2-btn sm" :disabled="loading" @click="loadMoreGraph">加载更多</button>
    </div>

    <div v-if="error" class="v2-error">{{ error }}<button @click="error = ''">×</button></div>

    <!-- ===== 三栏主体 ===== -->
    <div class="v2-body" :class="{ 'hide-left': leftCollapsed, 'hide-right': rightCollapsed }">
      <!-- 左栏 -->
      <aside class="v2-left">
        <div class="v2-panel-title">当前空间 · 图谱资产 <span class="v2-hint">{{ spaceGraphs.length }}</span></div>
        <div class="v2-assets">
          <div v-for="g in spaceGraphs" :key="g.id" class="v2-asset" :class="{ on: graphId === g.id }" @click="pickGraph(g)">
            <span class="v2-db" :class="g.db_type === 'neo4j' ? 'neo' : ''">{{ g.db_type === 'neo4j' ? 'N4' : 'SQL' }}</span>
            <div class="v2-asset-main">
              <div class="v2-asset-t">{{ g.name }}</div>
              <div class="v2-asset-s">{{ g.nodeCount }} 节点 · {{ g.version || 'v1' }} · {{ g.spaceName }}</div>
            </div>
            <span v-if="g.editable === false" class="v2-mini-tag">只读</span>
          </div>
          <div v-if="!spaceGraphs.length" class="v2-empty-sm">该空间暂无图谱，可点上方「新建」</div>
        </div>

        <template v-if="editMode">
          <div class="v2-panel-title">编辑工具 <span class="v2-hint">{{ backendLabel }}</span></div>
          <div class="v2-edit-btns">
            <button class="v2-btn sm" @click="openNodeForm(null)">＋ 节点</button>
            <button class="v2-btn sm" @click="openEdgeForm(null)">＋ 关系</button>
          </div>
          <div class="v2-note">编辑模式下点击节点 / 边可编辑或删除；所有写入会生成版本快照并记录审计。</div>
        </template>

        <div class="v2-panel-title">侧边栏抽屉</div>
        <div class="v2-drawer-row">
          <span class="v2-mini-tag">Perspective</span>
          <div><b>业务视角</b><small>定义类别、颜色与 Caption</small></div>
        </div>
        <div class="v2-drawer-row" @click="scrollScenes">
          <span class="v2-mini-tag">Saved</span>
          <div><b>已保存场景</b><small>{{ scenes.length }} 个视图可复用</small></div>
        </div>

        <div class="v2-panel-title">已保存场景 <button class="v2-link" @click="openSceneSave">＋ 保存</button></div>
        <div class="v2-scenes" ref="scenesRef">
          <div v-for="s in scenes" :key="s.id" class="v2-scene" @click="loadScene(s)">
            <span class="v2-scene-ico">S</span>
            <span class="v2-scene-name">{{ s.name }}</span>
            <span class="v2-hint">{{ s.nodeCount || 0 }}</span>
            <button class="v2-x" title="删除场景" @click.stop="removeScene(s)">×</button>
          </div>
          <div v-if="!scenes.length" class="v2-empty-sm">暂无保存场景</div>
        </div>

        <div class="v2-panel-title">图例 Legend <span class="v2-hint">点击隐藏</span></div>
        <div class="v2-legend">
          <div v-for="t in legendTypes" :key="t.key" class="v2-legend-row" :class="{ off: hiddenTypes[t.key] }" @click="toggleType(t.key)">
            <span class="v2-dot" :style="{ background: t.color }"></span>
            <span class="v2-legend-name">{{ t.name }}</span>
            <span class="v2-n">{{ t.count }}</span>
          </div>
          <div v-if="!legendTypes.length" class="v2-empty-sm">暂无类别数据</div>
        </div>

        <div class="v2-panel-title">关系类型</div>
        <div class="v2-rel-wrap">
          <span v-for="r in relationTypes" :key="r.name" class="v2-chip" :class="{ on: relFilter === r.name }" @click="onRelClick(r)">{{ r.name }} <b>{{ r.count }}</b></span>
          <span v-if="!relationTypes.length" class="v2-empty-sm">暂无关系</span>
        </div>

        <div class="v2-panel-title">布局</div>
        <div class="v2-layouts">
          <div v-for="l in layouts" :key="l.key" class="v2-layout" :class="{ on: layout === l.key }" @click="setLayout(l.key)">
            <span class="v2-layout-ico">{{ l.icon }}</span>{{ l.name }}
          </div>
        </div>
        <div class="v2-note"><b>ABox 实例层</b>：节点是真实实体，边是事实三元组。点击节点高亮邻居，Shift + 点击求最短路径。</div>
      </aside>

      <!-- 中栏 -->
      <main class="v2-center">
        <div class="v2-stage" ref="stageRef">
          <template v-if="view === 'graph'">
            <div class="v2-stage-toolbar">
              <div class="v2-float">
                <span class="v2-mini-tag accent">Scene</span>
                <b>{{ sceneTitle }}</b>
                <span class="v2-hint">{{ visibleNodes.length }} 节点 / {{ visibleEdges.length }} 边</span>
              </div>
              <div class="v2-spacer"></div>
              <div class="v2-float gap">
                <button class="v2-btn sm" :class="{ 'edit-on': editMode }"
                        :disabled="!curGraph || curGraph.editable === false"
                        @click="toggleEditMode">{{ editMode ? '✓ 编辑模式' : '✎ 编辑模式' }}</button>
              </div>
              <div class="v2-float gap">
                <button class="v2-icon" title="缩小" @click="zoomOut">−</button>
                <span class="v2-zoomval">{{ Math.round(zoom * 100) }}%</span>
                <button class="v2-icon" title="放大" @click="zoomIn">＋</button>
                <button class="v2-btn sm" @click="fitView">适应</button>
                <button class="v2-btn sm" @click="relayout">重排</button>
                <button class="v2-btn sm" :disabled="!hiddenCount" @click="restoreHidden">恢复隐藏 ({{ hiddenCount }})</button>
              </div>
            </div>

            <svg ref="svgRef" class="v2-map" :viewBox="`0 0 ${canvas.w} ${canvas.h}`"
                 @mousedown="onStageDown" @mousemove="onStageMove" @mouseup="onStageUp" @mouseleave="onStageUp" @wheel.prevent="onWheel">
              <defs>
                <marker id="v2-arrow" markerWidth="7" markerHeight="7" refX="9" refY="3.5" orient="auto">
                  <path d="M0 0L7 3.5L0 7z" fill="#b7c3d6" />
                </marker>
              </defs>
              <g :transform="camTransform">
                <g v-for="e in renderEdges" :key="'e' + e.id" class="v2-edge-wrap" @click.stop="onEdgeClick(e)">
                  <line class="v2-edge" :class="edgeClass(e)" :x1="px(e.source_id)" :y1="py(e.source_id)"
                        :x2="px(e.target_id)" :y2="py(e.target_id)" marker-end="url(#v2-arrow)" />
                  <text class="v2-elabel" :class="{ show: edgeHot(e) || edgeOnPath(e) }" :x="ex(e)" :y="ey(e) - 4" text-anchor="middle">{{ e.rel }}</text>
                </g>
                <g v-for="n in renderNodes" :key="'n' + n.id" class="v2-node" :class="nodeClass(n)"
                   :transform="`translate(${px(n.id)},${py(n.id)})`"
                   @mousedown.stop="onNodeDown(n, $event)" @click.stop="onNodeClick(n, $event)">
                  <circle :r="nodeRadius(n)" :fill="nodeColor(n)" :stroke="nodeStroke(n)" :stroke-width="nodeStrokeWidth(n)" />
                  <text :y="nodeRadius(n) + 14" text-anchor="middle">{{ n.name }}</text>
                </g>
              </g>
            </svg>

            <!-- 空图谱冷启动引导：避免新建立后只有一片空白画布 -->
            <div v-if="curGraph && !visibleNodes.length && !loading" class="v2-coldstart">
              <div class="v2-cold-title">「{{ curGraph.name }}」还没有节点</div>
              <div class="v2-cold-sub">从下面任一步开始；实体类定义得越完整，后续 AI 抽取与校验越准。</div>
              <div class="v2-cold-acts">
                <button class="v2-cold-btn" @click="openNodeForm()"><b>✎ 新建节点</b><span>手工录入第一个实体</span></button>
                <button class="v2-cold-btn" @click="view = 'model'"><b>▤ 先定义实体类</b><span>类 / 属性 / 关系模板</span></button>
                <button class="v2-cold-btn" @click="gotoKbDocs"><b>📄 去知识库准备文档</b><span>解析入库后再抽取入图</span></button>
              </div>
            </div>

            <div class="v2-minimap">
              <div class="v2-mini-title">全图概览</div>
              <svg ref="miniRef" viewBox="0 0 138 90" class="v2-mini-svg"
                   @mousedown.prevent="onMiniDown" @mousemove="onMiniMove" @mouseup="onMiniUp" @mouseleave="onMiniUp">
                <rect x="1" y="1" width="136" height="88" fill="#fbfcfe" stroke="#e3e9f1" />
                <circle v-for="n in miniNodes" :key="'m' + n.id" :cx="mpx(n)" :cy="mpy(n)" r="2.4" :fill="nodeColor(n)" />
                <rect :x="miniVx" :y="miniVy" :width="miniVw" :height="miniVh" fill="none" stroke="#0d9488" stroke-width="1.4" rx="2" />
              </svg>
            </div>

            <div class="v2-overlay-note"><b>场景交互</b>：点击节点查看详情并高亮邻居；拖动节点调整位置，拖背景平移；<b>Shift + 点击</b>另一个节点计算最短路径。</div>
            <div v-if="loading" class="v2-loading"><span class="v2-spinner"></span> 正在加载图谱数据…</div>
            <div v-if="!loading && !visibleNodes.length" class="v2-stage-empty">
              <div class="v2-empty-mark">G</div>
              <div>{{ curGraph ? '当前图谱暂无可展示节点' : '请选择或新建图谱' }}</div>
              <small>可在左侧「图谱资产」切换，或通过上下文栏「新建」导入数据</small>
            </div>
          </template>

          <!-- ===== 实体类展示模型：层次树 + 属性模型 + 节点计数 + 关系分布 ===== -->
          <div v-else-if="view === 'model'" class="v2-model-wrap">
            <div class="v2-model-bar">
              <div class="v2-model-title">
                <span class="v2-mini-tag accent">TBox</span><b>实体类型模型</b>
                <span class="v2-hint">{{ modelData.entities.length }} 类 · {{ modelData.nodeCount }} 节点 · {{ modelData.edgeCount }} 关系</span>
              </div>
              <div class="v2-spacer"></div>
              <button class="v2-btn sm" :class="{ 'edit-on': editMode }" :disabled="!curGraph || curGraph.editable === false"
                      @click="toggleEditMode">{{ editMode ? '✓ 编辑模式' : '✎ 编辑模式' }}</button>
              <button v-if="editMode" class="v2-btn sm primary" @click="openEntityForm(null)">＋ 新建实体类</button>
              <button class="v2-btn sm" @click="loadEntityModel">刷新</button>
            </div>
            <div class="v2-model-grid">
              <div class="v2-model-tree">
                <div v-if="!modelData.entities.length" class="v2-empty-sm">暂无实体类型定义，开启编辑模式后可新建</div>
                <template v-for="row in entityTree" :key="'m' + row.id">
                  <div v-if="!row.hidden" class="v2-ent-card" :style="{ marginLeft: row.depth * 18 + 'px' }">
                    <div class="v2-ent-head">
                      <button v-if="row.hasChildren" class="v2-ent-caret" @click="toggleEntityFold(row.id)">{{ foldedEntities[row.id] ? '▸' : '▾' }}</button>
                      <span v-else class="v2-ent-caret ph">·</span>
                      <span class="v2-dot" :style="{ background: typeColor(row.name) }"></span>
                      <b>{{ row.name }}</b>
                      <span class="v2-mini-tag accent">{{ row.nodeCount }} 节点</span>
                      <span v-if="row.parent_name" class="v2-hint">↳ {{ row.parent_name }}</span>
                      <div class="v2-spacer"></div>
                      <template v-if="editMode">
                        <button class="v2-btn sm" @click="openEntityForm(row)">编辑</button>
                        <button class="v2-btn sm danger" @click="delEntity(row)">删除</button>
                      </template>
                    </div>
                    <div class="v2-ent-body">
                      <div class="v2-sub-title">属性模型 props_schema（{{ row.props.length }}）</div>
                      <table class="v2-prop-table" v-if="row.props.length">
                        <thead><tr><th>属性名</th><th>类型</th><th>说明</th></tr></thead>
                        <tbody>
                          <tr v-for="(p, i) in row.props" :key="i">
                            <td>{{ p.name }}</td><td><span class="v2-mini-tag">{{ p.type || 'string' }}</span></td>
                            <td>{{ p.description || p.desc || '—' }}</td>
                          </tr>
                        </tbody>
                      </table>
                      <div v-else class="v2-empty-sm">该类暂未定义属性模型</div>
                      <div class="v2-ent-foot">
                        <span class="v2-hint">ID #{{ row.id }}</span>
                        <span v-if="row.childCount" class="v2-mini-tag">{{ row.childCount }} 个子类</span>
                        <button class="v2-link" @click="onEntityClick(row)">在数据视图查看该类节点 ›</button>
                      </div>
                    </div>
                  </div>
                </template>
              </div>
              <div class="v2-model-side">
                <div class="v2-panel-title">关系类型分布</div>
                <div class="v2-dist">
                  <div v-for="r in modelData.edges_by_type" :key="r.rel_type" class="v2-dist-row">
                    <span class="v2-dist-name">{{ r.rel_type }}</span>
                    <div class="v2-dist-bar"><i :style="{ width: distWidth(r.count) }"></i></div>
                    <b>{{ r.count }}</b>
                  </div>
                  <div v-if="!modelData.edges_by_type.length" class="v2-empty-sm">暂无关系数据</div>
                </div>
                <div class="v2-panel-title">数据完整性</div>
                <div class="v2-model-stats">
                  <div><span>实体类</span><b>{{ modelData.entities.length }}</b></div>
                  <div><span>节点总数</span><b>{{ modelData.nodeCount }}</b></div>
                  <div><span>关系总数</span><b>{{ modelData.edgeCount }}</b></div>
                  <div><span>未分类节点</span><b :class="{ warn: modelData.orphan_nodes > 0 }">{{ modelData.orphan_nodes }}</b></div>
                </div>
                <div v-if="modelData.orphan_nodes" class="v2-notice">
                  有 {{ modelData.orphan_nodes }} 个节点尚未归入任何实体类，可在数据视图筛选「未分类」后编辑其类型。
                </div>
              </div>
            </div>
            <div v-if="loading" class="v2-loading"><span class="v2-spinner"></span> 正在加载实体类型模型…</div>
          </div>

          <!-- ===== 数据节点关系浏览器：筛选 / 搜索 / 分页 / 三元组 ===== -->
          <div v-else-if="view === 'data'" class="v2-browser">
            <div class="v2-browser-bar">
              <div class="v2-model-title">
                <span class="v2-mini-tag accent">ABox</span><b>数据节点关系</b>
                <span class="v2-hint">共 {{ browserData.nodeTotal || 0 }} 节点 · {{ browserData.edgeTotal || 0 }} 关系</span>
              </div>
              <div class="v2-spacer"></div>
              <button class="v2-btn sm" :disabled="!curGraph || curGraph.editable === false" @click="openImport">⇪ 导入 CSV / JSON</button>
              <button class="v2-btn sm" @click="loadBrowser">刷新</button>
            </div>
            <div class="v2-browser-filters">
              <span class="v2-label">实体类</span>
              <select v-model="browserType" class="v2-select sm" @change="browserReload">
                <option value="">全部类别</option>
                <option v-for="e in browserData.entityTypes" :key="e.id" :value="String(e.id)">{{ e.name }}</option>
                <option value="0">未分类</option>
              </select>
              <span class="v2-label">关系类型</span>
              <select v-model="browserRel" class="v2-select sm" @change="browserReload">
                <option value="">全部关系</option>
                <option v-for="r in browserData.relTypes || []" :key="r.rel_type" :value="r.rel_type">{{ r.rel_type }}（{{ r.count }}）</option>
              </select>
              <span class="v2-label">状态</span>
              <select v-model="browserStatus" class="v2-select sm" @change="browserReload">
                <option value="">全部状态</option>
                <option v-for="s in browserData.statuses || []" :key="s" :value="s">{{ s }}</option>
              </select>
              <input v-model="browserQ" class="v2-input v2-browser-q" placeholder="搜索名称 / 属性关键词"
                     @keydown.enter="browserSearch" />
              <button class="v2-btn sm primary" @click="browserSearch">搜索</button>
              <button class="v2-btn sm" @click="browserReset">重置</button>
            </div>
            <div class="v2-browser-tabs">
              <button :class="{ on: browserTab === 'nodes' }" @click="browserTab = 'nodes'">节点 <b>{{ browserData.nodeTotal || 0 }}</b></button>
              <button :class="{ on: browserTab === 'edges' }" @click="browserTab = 'edges'">关系 <b>{{ browserData.edgeTotal || 0 }}</b></button>
              <div class="v2-spacer"></div>
              <button class="v2-btn sm" :disabled="browserPage <= 1" @click="browserGo(-1)">‹ 上一页</button>
              <span class="v2-hint">第 {{ browserData.page || 1 }} / {{ browserPages }} 页 · 每页
                <select v-model.number="browserSize" class="v2-select xs" @change="browserReload"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select>
              </span>
              <button class="v2-btn sm" :disabled="browserPage >= browserPages" @click="browserGo(1)">下一页 ›</button>
            </div>
            <div class="v2-browser-table-wrap">
              <table class="v2-table" v-if="browserTab === 'nodes'">
                <thead><tr><th>ID</th><th>名称</th><th>实体类</th><th>状态</th><th>属性摘要</th><th>度数</th></tr></thead>
                <tbody>
                  <tr v-for="n in browserData.nodes" :key="'bn' + n.id" :class="{ on: selected === String(n.id) }" @click="locateNode(n.id)">
                    <td class="mono">{{ n.id }}</td>
                    <td><b>{{ n.name }}</b></td>
                    <td><span class="v2-mini-tag" :style="{ color: typeColor(n.entityName) }">{{ n.entityName }}</span></td>
                    <td><span class="v2-mini-tag green" v-if="n.status">{{ n.status }}</span><span v-else class="v2-hint">—</span></td>
                    <td class="v2-prop-cell">{{ propsSummary(n.props) }}</td>
                    <td>{{ n.degree }}</td>
                  </tr>
                  <tr v-if="!browserData.nodes.length"><td colspan="6" class="v2-empty-sm">没有符合条件的节点</td></tr>
                </tbody>
              </table>
              <table class="v2-table" v-else>
                <thead><tr><th>ID</th><th>三元组</th><th>关系类型</th><th>起点 / 终点 ID</th></tr></thead>
                <tbody>
                  <tr v-for="t in browserData.triples" :key="'be' + t.id" @click="locateNode(t.source_id)">
                    <td class="mono">#{{ t.id }}</td>
                    <td><span class="v2-triple"><b>{{ t.source }}</b><em>-[{{ t.rel }}]-&gt;</em><b>{{ t.target }}</b></span></td>
                    <td><span class="v2-mini-tag accent">{{ t.rel }}</span></td>
                    <td class="v2-hint">#{{ t.source_id }} → #{{ t.target_id }}</td>
                  </tr>
                  <tr v-if="!browserData.triples.length"><td colspan="4" class="v2-empty-sm">没有符合条件的关系</td></tr>
                </tbody>
              </table>
            </div>
            <div v-if="loading" class="v2-loading"><span class="v2-spinner"></span> 正在加载数据…</div>
          </div>

          <!-- ===== 法规语义层 + 图谱快捷入口（方案 B） ===== -->
          <div v-else-if="view === 'legal'" class="v2-legal">
            <div class="v2-legal-head">
              <div class="v2-model-title">
                <span class="v2-mini-tag accent">LEGAL</span><b>法规语义层 · 条文图谱</b>
                <span class="v2-hint">语义表 + 图谱投影；条文可反查 kb_id / chunk_id</span>
              </div>
              <div class="v2-spacer"></div>
              <button class="v2-btn sm" :disabled="legalLoading" @click="loadLegalData">{{ legalLoading ? '加载中…' : '刷新' }}</button>
            </div>

            <div class="v2-legal-quick">
              <span class="v2-label">法规图谱</span>
              <button v-for="g in legalGraphs" :key="g.graphId" class="v2-legal-graph-btn"
                      :class="{ on: Number(graphId) === Number(g.graphId) }" @click="openLegalGraph(g)">
                <b>{{ g.spaceName }}</b>
                <small>{{ g.nodes }} 节点 · {{ g.edges }} 关系</small>
              </button>
              <span v-if="!legalGraphs.length" class="v2-hint">尚未生成法规图谱，可执行后端 ingest 后刷新</span>
            </div>

            <div class="v2-legal-stats">
              <div><span>法律</span><b>{{ legalCounts.laws }}</b></div>
              <div><span>条文</span><b>{{ legalCounts.articles }}</b></div>
              <div><span>要素</span><b>{{ legalCounts.elements }}</b></div>
              <div><span>引用</span><b>{{ legalCounts.citations }}</b></div>
            </div>

            <div class="v2-legal-grid">
              <section class="v2-legal-panel">
                <div class="v2-panel-title">法律列表 <span class="v2-hint">{{ legalLaws.length }} 部</span></div>
                <div class="v2-legal-filter">
                  <select v-model="legalJurisdiction" class="v2-select sm" @change="loadLegalData">
                    <option value="">全部法域</option>
                    <option v-for="j in legalJurisdictions" :key="j" :value="j">{{ j }}</option>
                  </select>
                  <input v-model="legalLawQ" class="v2-input" placeholder="搜索法律名称" @keydown.enter="loadLegalData" />
                  <button class="v2-btn sm" @click="loadLegalData">搜索</button>
                </div>
                <div class="v2-legal-list">
                  <div v-for="l in legalLaws" :key="l.id" class="v2-legal-law" :class="{ on: selectedLawId === l.id }" @click="selectLaw(l)">
                    <span class="v2-mini-tag">{{ l.jurisdiction }}</span>
                    <div class="v2-legal-law-main">
                      <b>{{ l.title }}</b>
                      <small>{{ l.articleCount || 0 }} 条文 · kb {{ l.kb_id || 0 }}</small>
                    </div>
                  </div>
                  <div v-if="!legalLaws.length" class="v2-empty-sm">没有匹配的法律</div>
                </div>
              </section>

              <section class="v2-legal-panel">
                <div class="v2-panel-title">条文与要素 <span class="v2-hint">{{ legalArticles.length }} 条 · {{ legalElements.length }} 要素</span></div>
                <div class="v2-legal-filter">
                  <span class="v2-mini-tag accent">{{ selectedLaw ? selectedLaw.title : '全部法律' }}</span>
                  <input v-model="legalArticleQ" class="v2-input" placeholder="搜索条号/正文" @keydown.enter="loadLegalArticles" />
                  <select v-model="legalElemType" class="v2-select sm" @change="loadLegalArticles">
                    <option value="">全部要素</option>
                    <option v-for="t in legalElemTypes" :key="t" :value="t">{{ t }}</option>
                  </select>
                  <button class="v2-btn sm" @click="loadLegalArticles">搜索</button>
                  <button class="v2-btn sm" @click="resetLegalFilters">重置</button>
                </div>
                <div class="v2-legal-table-wrap">
                  <table class="v2-legal-table">
                    <thead><tr><th>条号</th><th>层级 / 状态</th><th>正文</th><th>知识库绑定</th><th>操作</th></tr></thead>
                    <tbody>
                      <tr v-for="a in legalArticles" :key="'la' + a.id">
                        <td><b>{{ a.article_no }}</b></td>
                        <td><span class="v2-hint">{{ a.chapter_path || '—' }}</span><br /><span class="v2-mini-tag green" v-if="a.status">{{ a.status }}</span></td>
                        <td class="v2-legal-content">{{ a.content }}</td>
                        <td class="v2-hint">kb {{ a.kb_id || 0 }} / chunk {{ a.chunk_id || 0 }}</td>
                        <td><button class="v2-btn sm" @click="locateLegalArticle(a)">图谱定位</button></td>
                      </tr>
                      <tr v-if="!legalArticles.length"><td colspan="5" class="v2-empty-sm">没有符合条件的条文</td></tr>
                    </tbody>
                  </table>
                </div>
                <div class="v2-legal-elements">
                  <div class="v2-panel-title">抽取要素 <span class="v2-hint">可复核的规则化结果</span></div>
                  <table class="v2-legal-table">
                    <thead><tr><th>类型</th><th>关键词</th><th>文本</th><th>条文 ID</th></tr></thead>
                    <tbody>
                      <tr v-for="e in legalElements" :key="'le' + e.id">
                        <td><span class="v2-mini-tag accent">{{ e.elem_type }}</span></td>
                        <td>{{ e.keyword }}</td>
                        <td class="v2-legal-content">{{ e.text }}</td>
                        <td class="v2-hint">#{{ e.article_id }}</td>
                      </tr>
                      <tr v-if="!legalElements.length"><td colspan="4" class="v2-empty-sm">暂无要素</td></tr>
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          </div>

          <!-- ===== 原表格视图（保留） ===== -->
          <div v-else class="v2-table-wrap">
            <table class="v2-table">
              <thead><tr><th title="勾选为多起点邻域查询">起点</th><th>实体 ID</th><th>名称</th><th>类别</th><th>度数</th><th>来源</th><th>置信度</th></tr></thead>
              <tbody>
                <tr v-for="n in visibleNodes" :key="'t' + n.id" :class="{ on: selected === n.id }" @click="view = 'graph'; selected = n.id; pathInfo = null">
                  <td @click.stop><input type="checkbox" :checked="neighborSeeds.includes(n.id)" @change="toggleSeed(n.id)" /></td>
                  <td class="mono">{{ n.id }}</td>
                  <td><b>{{ n.name }}</b></td>
                  <td><span class="v2-mini-tag" :style="{ color: nodeColor(n) }">{{ n.type }}</span></td>
                  <td>{{ degreeOf(n.id) }}</td>
                  <td>{{ n.source }}</td>
                  <td>{{ Number(n.confidence).toFixed(2) }}</td>
                </tr>
                <tr v-if="!visibleNodes.length"><td colspan="7" class="v2-empty-sm">暂无数据</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </main>

      <!-- 右栏 -->
      <aside class="v2-right">
        <div class="v2-panel-title">卡片列表 · Inspector <span class="v2-hint">选中实体</span></div>
        <div class="v2-inspector">
          <template v-if="selectedNode">
            <div class="v2-insp-head">
              <span class="v2-dot" :style="{ background: nodeColor(selectedNode) }"></span>
              <b>{{ selectedNode.name }}</b>
              <span class="v2-mini-tag">{{ selectedNode.type }}</span>
            </div>
            <div class="v2-kv">
              <div v-for="row in inspectorRows" :key="row[0]"><span>{{ row[0] }}</span><span>{{ row[1] }}</span></div>
            </div>
            <div class="v2-sub-title">关系与邻居（{{ neighborRows.length }}）</div>
            <div v-for="r in neighborRows" :key="r.key" class="v2-rel" @click="onNodeClickById(r.id, $event)">
              <span class="v2-arrow">{{ r.dir }}</span>
              <span class="v2-mini-tag gray">{{ r.rel }}</span>
              <span class="v2-grow">{{ r.name }}</span>
              <span class="v2-hint">›</span>
            </div>
            <div v-if="!neighborRows.length" class="v2-empty-sm">（无关联）</div>
            <div class="v2-btn-row">
              <select v-model.number="neighborDepth" class="v2-select xs" title="邻域展开层数">
                <option v-for="d in 7" :key="d" :value="d">{{ d }} 层</option>
              </select>
              <button class="v2-btn sm" @click="expandNeighbors">展开邻域（{{ 1 + neighborSeeds.length }} 起点）</button>
              <button class="v2-btn sm" @click="hideSelected">隐藏该节点</button>
            </div>
            <div v-if="editMode" class="v2-btn-row">
              <button class="v2-btn sm primary" @click="openNodeForm(selectedNode)">编辑节点</button>
              <button class="v2-btn sm danger" @click="delNode(selectedNode)">删除节点</button>
            </div>
            <div v-if="pathInfo" class="v2-notice">
              <b>最短路径 · {{ pathInfo.hops }} 跳</b><br />
              <template v-if="pathInfo.found">{{ pathNames }}</template>
              <template v-else>两节点之间无可达路径</template>
            </div>
          </template>
          <template v-else-if="selectedEdge">
            <div class="v2-insp-head">
              <span class="v2-mini-tag accent">关系</span>
              <b>{{ selectedEdge.rel }}</b>
              <span class="v2-mini-tag gray">#{{ selectedEdge.id }}</span>
            </div>
            <div class="v2-kv">
              <div><span>起点</span><span>{{ edgeSourceName }}</span></div>
              <div><span>终点</span><span>{{ edgeTargetName }}</span></div>
              <div><span>关系类型</span><span>{{ selectedEdge.rel }}</span></div>
            </div>
            <div v-if="editMode" class="v2-btn-row">
              <button class="v2-btn sm primary" @click="openEdgeForm(selectedEdge)">编辑关系</button>
              <button class="v2-btn sm danger" @click="delEdge(selectedEdge)">删除关系</button>
            </div>
          </template>
          <div v-else class="v2-empty-sm" style="padding:24px 0">点击图中的节点或边查看详情；开启编辑模式后可增删改</div>
        </div>

        <div class="v2-panel-title border">
          <div class="v2-tabs mini">
            <button :class="{ on: rightTab === 'query' }" @click="rightTab = 'query'">查询结果</button>
            <button :class="{ on: rightTab === 'cmd' }" @click="rightTab = 'cmd'">命令执行</button>
          </div>
          <span class="v2-hint">{{ rightTab === 'query' ? (queryMode === 'ai' ? aiBackend : queryBackend) : backendLabel }}</span>
        </div>
        <div v-show="rightTab === 'query'" class="v2-query-result">
          <!-- AI 自然语言检索结果 -->
          <template v-if="queryMode === 'ai'">
            <template v-if="aiHits">
              <div class="v2-qmeta"><span class="v2-mini-tag green">AI 检索</span>
                <span class="v2-hint">{{ aiHits.length }} 条命中 · {{ aiBackend }}</span>
                <span class="v2-grow"></span>
                <select v-model.number="aiTopK" class="v2-select xs" @change="runQuery">
                  <option :value="5">Top 5</option><option :value="8">Top 8</option><option :value="20">Top 20</option>
                </select></div>
              <div class="v2-ai-hits">
                <div v-for="(h, i) in aiHits" :key="i" class="v2-ai-hit" :class="{ locatable: !!resolveHitNodeId(h) }" @click="locateAiHit(h)">
                  <div class="v2-ai-hit-head">
                    <b>{{ h.title || ('命中 ' + (i + 1)) }}</b>
                    <span class="v2-mini-tag accent">{{ fmtMeta(h.meta) }}</span>
                    <span class="v2-grow"></span>
                    <span class="v2-hint">score {{ fmtScore(h.score) }}</span>
                    <span v-if="resolveHitNodeId(h)" class="v2-mini-tag green">定位</span>
                  </div>
                  <pre class="v2-ai-hit-body">{{ h.content }}</pre>
                </div>
                <div v-if="!aiHits.length" class="v2-empty-sm">没有命中的节点或关系</div>
              </div>
            </template>
            <pre v-else class="v2-code">用自然语言提问即可，例如：
谁与孙悟空是师徒关系？
取经队伍里有哪些人物？
牛魔王和孙悟空之间发生过什么？

// 命中结果会显示节点及其邻接关系</pre>
          </template>
          <template v-else-if="queryResult">
            <div class="v2-qmeta"><span class="v2-mini-tag green">执行成功</span><span class="v2-hint">{{ queryResult.count }} 行 · {{ queryResult.backend }}</span></div>
            <div class="v2-qtable-wrap">
              <table class="v2-qtable">
                <thead><tr><th v-for="(c, i) in queryResult.columns" :key="i">{{ c }}</th></tr></thead>
                <tbody>
                  <tr v-for="(row, i) in queryResult.rows" :key="i">
                    <td v-for="(cell, j) in row" :key="j">{{ formatCell(cell) }}</td>
                  </tr>
                  <tr v-if="!queryResult.rows.length"><td :colspan="Math.max(1, queryResult.columns.length)" class="v2-empty-sm">无匹配结果</td></tr>
                </tbody>
              </table>
            </div>
            <div class="v2-qnote">{{ queryResult.note }}</div>
          </template>
          <pre v-else class="v2-code">MATCH (n)-[r]->(m)
RETURN n, r, m LIMIT 10

// 顶部输入实体名或 Cypher，点击「查询」执行</pre>
        </div>

        <div v-show="rightTab === 'cmd'" class="v2-cmd-panel">
          <div class="v2-cmd-tip">
            <b>{{ backendLabel }}</b>{{ curGraph && curGraph.db_type === 'neo4j' ? '：可写 Cypher，确认后真实执行。' : '：SQL 仅作预览，写入请用编辑模式或 AI 命令（结构化 CRUD）。' }}
            <button class="v2-link" @click="showAudit">审计记录</button>
          </div>
          <pre v-if="auditText" class="v2-code v2-audit">{{ auditText }}</pre>

          <label class="v2-cmd-label">手动语句（Cypher / SQL）</label>
          <textarea v-model="cmdText" class="v2-cmd-area" rows="4"
                    placeholder="MATCH (n:Graph_1) RETURN n LIMIT 10"></textarea>
          <div class="v2-btn-row">
            <button class="v2-btn sm" :disabled="!cmdText.trim() || busy.cmd" @click="previewManual">
              {{ busy.cmd ? '检查中…' : '预览命令' }}</button>
            <button class="v2-btn sm" @click="cmdText = ''; cmdPreview = null; cmdResult = null">清空</button>
          </div>

          <div class="v2-cmd-sep"></div>

          <label class="v2-cmd-label">AI 生成命令（自然语言）</label>
          <input v-model="aiIntent" class="v2-input" placeholder="如：新增节点 张三 类型 员工"
                 @keydown.enter="genAiCommand" />
          <div class="v2-btn-row">
            <button class="v2-btn sm primary" :disabled="!aiIntent.trim() || busy.ai" @click="genAiCommand">
              {{ busy.ai ? '生成中…' : '✦ AI 生成命令' }}</button>
          </div>
          <div class="v2-ai-examples">
            <span v-for="ex in aiExamples" :key="ex" class="v2-chip" @click="aiIntent = ex; genAiCommand()">{{ ex }}</span>
          </div>

          <div v-if="cmdPreview" class="v2-preview">
            <div class="v2-preview-head">
              <b>{{ cmdPreview.command_type }}</b>
              <span class="v2-mini-tag" :class="riskClass(cmdPreview.risk)">风险 {{ cmdPreview.risk }}</span>
              <span class="v2-hint">{{ cmdPreview.source === 'ai' ? 'AI 生成' : '手动输入' }}</span>
            </div>
            <div class="v2-preview-desc">{{ cmdPreview.preview }}</div>
            <pre class="v2-code">{{ cmdPreview.statement }}</pre>
            <div v-if="cmdPreview.note" class="v2-qnote">{{ cmdPreview.note }}</div>
            <div class="v2-btn-row">
              <button class="v2-btn sm primary" :disabled="busy.exec || !cmdPreview.statement" @click="runExecute">
                {{ busy.exec ? '执行中…' : '确认执行' }}</button>
              <button class="v2-btn sm" @click="cmdPreview = null">取消</button>
            </div>
          </div>

          <div v-if="cmdResult" class="v2-cmd-result">
            <div class="v2-qmeta">
              <span class="v2-mini-tag" :class="cmdResult.simulated ? 'gray' : 'green'">
                {{ cmdResult.simulated ? '模拟执行' : '已执行' }}</span>
              <span class="v2-hint">{{ cmdResult.backend }} · {{ cmdResult.command_type }}</span>
            </div>
            <div class="v2-preview-desc">{{ cmdResult.summary }}</div>
            <div v-if="cmdResult.note" class="v2-qnote">{{ cmdResult.note }}</div>
            <pre v-if="cmdResult.data" class="v2-code">{{ cmdResultText }}</pre>
          </div>
        </div>
      </aside>
    </div>

    <!-- ===== 状态栏 ===== -->
    <footer class="v2-status">
      <span>空间 <b>{{ spaceName }}</b></span>
      <span>图谱 <b>{{ curGraph ? curGraph.name : '—' }}</b></span>
      <span>节点 <b>{{ visibleNodes.length }}</b></span>
      <span>关系 <b>{{ visibleEdges.length }}</b></span>
      <span>类别 <b>{{ legendTypes.length }}</b></span>
      <span v-if="stats">平均度 <b>{{ stats.avgDegree }}</b></span>
      <span>布局 <b>{{ layoutName }}</b></span>
      <div class="v2-spacer"></div>
      <span class="v2-online"><i></i> {{ backendLabel }} · {{ lastLatency }} ms</span>
    </footer>

    <transition name="v2-fade"><div v-if="toastText" class="v2-toast">{{ toastText }}</div></transition>

    <!-- 图谱新建 / 重命名弹窗 -->
    <div v-if="graphModal" class="v2-mask" @click.self="graphModal = false">
      <div class="v2-modal">
        <div class="v2-modal-head">
          <b>{{ graphMode === 'new' ? '新建图谱' : '重命名图谱' }}</b>
          <button class="v2-x" @click="graphModal = false">×</button>
        </div>
        <div class="v2-modal-body">
          <label>图谱名称</label>
          <input v-model="graphForm.name" class="v2-input" placeholder="如：服务适配图谱" @keydown.enter="submitGraph" />
          <template v-if="graphMode === 'new'">
            <label>归属空间</label>
            <select v-model.number="graphForm.space_id" class="v2-select">
              <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
            <label>存储后端</label>
            <select v-model="graphForm.db_type" class="v2-select">
              <option value="postgresql">PostgreSQL（库内节点/关系表）</option>
              <option value="neo4j">Neo4j（HTTP API 7474）</option>
            </select>
          </template>
          <label>描述</label>
          <input v-model="graphForm.description" class="v2-input" placeholder="可选" />
        </div>
        <div class="v2-modal-foot">
          <button class="v2-btn" @click="graphModal = false">取消</button>
          <button class="v2-btn primary" :disabled="saving" @click="submitGraph">{{ saving ? '保存中…' : '确定' }}</button>
        </div>
      </div>
    </div>

    <!-- 场景保存弹窗 -->
    <div v-if="sceneModal" class="v2-mask" @click.self="sceneModal = false">
      <div class="v2-modal">
        <div class="v2-modal-head"><b>保存场景</b><button class="v2-x" @click="sceneModal = false">×</button></div>
        <div class="v2-modal-body">
          <label>场景名称</label>
          <input v-model="sceneName" class="v2-input" placeholder="如：服务适配子图" @keydown.enter="submitScene" />
          <div class="v2-notice">将保存当前 {{ visibleNodes.length }} 个可见节点、布局方式与类别过滤配置，后续可一键加载复用。</div>
        </div>
        <div class="v2-modal-foot">
          <button class="v2-btn" @click="sceneModal = false">取消</button>
          <button class="v2-btn primary" :disabled="saving" @click="submitScene">保存</button>
        </div>
      </div>
    </div>

    <!-- 节点新建 / 编辑弹窗 -->
    <div v-if="nodeModal" class="v2-mask" @click.self="nodeModal = false">
      <div class="v2-modal">
        <div class="v2-modal-head">
          <b>{{ nodeMode === 'edit' ? '编辑节点' : '新建节点' }}</b>
          <button class="v2-x" @click="nodeModal = false">×</button>
        </div>
        <div class="v2-modal-body">
          <label>实体类型</label>
          <select v-model.number="nodeForm.entity_id" class="v2-select">
            <option :value="0">— 无类型 —</option>
            <option v-for="e in entities" :key="e.id" :value="e.id">{{ e.name }}</option>
          </select>
          <label>节点名称</label>
          <input v-model="nodeForm.name" class="v2-input" placeholder="如：张三" @keydown.enter="submitNodeForm" />
          <label>属性（JSON 对象）</label>
          <textarea v-model="nodeForm.props" class="v2-input v2-textarea" rows="5"
                    placeholder='{"负责人":"张三","confidence":0.9}'></textarea>
          <div class="v2-hint">留空或填 {} 表示无属性；属性会展示在 Inspector 中。</div>
        </div>
        <div class="v2-modal-foot">
          <button class="v2-btn" @click="nodeModal = false">取消</button>
          <button class="v2-btn primary" :disabled="saving" @click="submitNodeForm">{{ saving ? '保存中…' : '保存' }}</button>
        </div>
      </div>
    </div>

    <!-- 关系新建 / 编辑弹窗 -->
    <div v-if="edgeModal" class="v2-mask" @click.self="edgeModal = false">
      <div class="v2-modal">
        <div class="v2-modal-head">
          <b>{{ edgeMode === 'edit' ? '编辑关系' : '新建关系' }}</b>
          <button class="v2-x" @click="edgeModal = false">×</button>
        </div>
        <div class="v2-modal-body">
          <label>起点节点</label>
          <select v-model="edgeForm.source_id" class="v2-select">
            <option v-for="n in allNodes" :key="n.id" :value="n.id">{{ n.name }}（#{{ n.id }}）</option>
          </select>
          <label>关系类型</label>
          <input v-model="edgeForm.rel_type" class="v2-input" placeholder="works_in / belongs_to" @keydown.enter="submitEdgeForm" />
          <label>终点节点</label>
          <select v-model="edgeForm.target_id" class="v2-select">
            <option v-for="n in allNodes" :key="n.id" :value="n.id">{{ n.name }}（#{{ n.id }}）</option>
          </select>
          <label>属性（JSON 对象）</label>
          <textarea v-model="edgeForm.props" class="v2-input v2-textarea" rows="3" placeholder='{}'></textarea>
          <div class="v2-hint">Neo4j 后端不支持修改/删除已有关系类型，请删除后重建。</div>
        </div>
        <div class="v2-modal-foot">
          <button class="v2-btn" @click="edgeModal = false">取消</button>
          <button class="v2-btn primary" :disabled="saving" @click="submitEdgeForm">{{ saving ? '保存中…' : '保存' }}</button>
        </div>
      </div>
    </div>

    <!-- 数据导入弹窗（CSV / JSON） -->
    <div v-if="importModal" class="v2-mask" @click.self="importModal = false">
      <div class="v2-modal import">
        <div class="v2-modal-head">
          <b>导入节点与关系</b>
          <button class="v2-x" @click="importModal = false">×</button>
        </div>
        <div class="v2-modal-body">
          <div class="v2-import-pick">
            <input ref="importFileRef" type="file" accept=".csv,.json,.txt" @change="onImportFile" />
            <button class="v2-btn sm" @click="downloadTemplate('nodes')">下载节点模板</button>
            <button class="v2-btn sm" @click="downloadTemplate('edges')">下载关系模板</button>
          </div>
          <div class="v2-hint">
            CSV 节点表头：<code>name,entity,props</code>；关系表头：<code>source,target,rel,props</code>。
            JSON 支持 <code>{"nodes":[…],"edges":[…]}</code> 或节点对象数组；props 为 JSON 对象，可留空。
          </div>
          <div v-if="importForm.note" class="v2-import-note" :class="{ err: importForm.error }">{{ importForm.note }}</div>
          <div v-if="importForm.job" class="v2-import-sum">
            待导入 <b>{{ importForm.job.nodes.length }}</b> 节点 · <b>{{ importForm.job.edges.length }}</b> 关系
            <label class="v2-import-check"><input type="checkbox" v-model="importForm.autoCreate"> 关系缺失的端点自动补建节点</label>
          </div>
          <div v-if="importForm.job && importForm.job.preview.length" class="v2-import-table-wrap">
            <table class="v2-import-table">
              <thead><tr><th>类型</th><th>内容</th></tr></thead>
              <tbody>
                <tr v-for="(p, i) in importForm.job.preview" :key="i">
                  <td><span class="v2-mini-tag" :class="p.kind === '关系' ? 'accent' : ''">{{ p.kind }}</span></td>
                  <td class="mono">{{ p.text }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="importForm.receipt" class="v2-import-note">
            {{ importForm.receipt }}
            <div v-if="importForm.errors.length" class="v2-import-errs">
              <div v-for="(e, i) in importForm.errors.slice(0, 6)" :key="i">{{ e }}</div>
              <div v-if="importForm.errors.length > 6">…共 {{ importForm.errors.length }} 条失败</div>
            </div>
          </div>
        </div>
        <div class="v2-modal-foot">
          <button class="v2-btn" @click="importModal = false">关闭</button>
          <button class="v2-btn primary" :disabled="!importForm.job || importBusy" @click="runImport">{{ importBusy ? '导入中…' : '开始导入' }}</button>
        </div>
      </div>
    </div>

    <!-- 实体类型新建 / 编辑弹窗（含父类与属性模型） -->
    <div v-if="entityModal" class="v2-mask" @click.self="entityModal = false">
      <div class="v2-modal">
        <div class="v2-modal-head">
          <b>{{ entityMode === 'edit' ? '编辑实体类' : '新建实体类' }}</b>
          <button class="v2-x" @click="entityModal = false">×</button>
        </div>
        <div class="v2-modal-body">
          <label>实体类名称</label>
          <input v-model="entityForm.name" class="v2-input" placeholder="如：客户 / 订单" @keydown.enter="submitEntityForm" />
          <label>父类（可选，用于层次关系）</label>
          <select v-model.number="entityForm.parent_id" class="v2-select">
            <option :value="0">— 顶层类 —</option>
            <option v-for="e in modelData.entities" :key="e.id" :value="e.id"
                    :disabled="entityMode === 'edit' && e.id === entityForm.id">{{ e.name }}</option>
          </select>
          <label>属性模型 props_schema（JSON 数组）</label>
          <textarea v-model="entityForm.props_schema" class="v2-input v2-textarea" rows="6"
                    placeholder='[{"name":"别名","type":"string","description":"可选说明"}]'></textarea>
          <div class="v2-hint">格式：[{"name":"属性名","type":"string"}]，留空或 [] 表示无属性定义。</div>
        </div>
        <div class="v2-modal-foot">
          <button class="v2-btn" @click="entityModal = false">取消</button>
          <button class="v2-btn primary" :disabled="saving" @click="submitEntityForm">{{ saving ? '保存中…' : '保存' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import {
  graphSpaces, graphList, graphCreate, graphUpdate, graphDelete,
  graphNodes, graphEdges, graphEntities, graphScenes, graphSceneCreate, graphSceneDelete,
  graphShortestPath, graphNeighborhood, graphVersions, graphVersionRestore,
  graphQuery, graphStats, graphExport,
  graphNodeCreate, graphNodeUpdate, graphNodeDelete,
  graphEdgeCreate, graphEdgeUpdate, graphEdgeDelete,
  graphAiCommand, graphExecute, graphCommandAudit,
  entityModel, dataBrowser, entityCreate, entityUpdate, entityDelete,
  ragQuery,
  legalStats as legalStatsApi, legalLaws as legalLawsApi,
  legalArticles as legalArticlesApi, legalElements as legalElementsApi,
} from '../api'
import AiContextBar from '../components/AiContextBar.vue'

const PALETTE = ['#0d9488', '#e08a0c', '#2563eb', '#dc4a63', '#7c3aed', '#64748b', '#0891b2', '#be123c']
const layouts = [
  { key: 'force', name: '力导向布局', icon: '◉' },
  { key: 'hierarchy', name: '层次布局', icon: '▤' },
  { key: 'circular', name: '圆形布局', icon: '◎' },
  { key: 'grid', name: '坐标 / 网格', icon: '▦' },
]

// ===== 基础状态 =====
/* 左右栏折叠（记忆用户偏好） */
const leftCollapsed = ref(localStorage.getItem('graphv2_left_collapsed') === '1')
const rightCollapsed = ref(localStorage.getItem('graphv2_right_collapsed') === '1')
function togglePanel(side) {
  if (side === 'left') {
    leftCollapsed.value = !leftCollapsed.value
    localStorage.setItem('graphv2_left_collapsed', leftCollapsed.value ? '1' : '0')
  } else {
    rightCollapsed.value = !rightCollapsed.value
    localStorage.setItem('graphv2_right_collapsed', rightCollapsed.value ? '1' : '0')
  }
}
const spaces = ref([])
const graphs = ref([])
const spaceId = ref(0)
const graphId = ref(0)
const nodes = ref([])
const edges = ref([])
const entities = ref([])
const scenes = ref([])
const versions = ref([])
const versionNo = ref(0)
const stats = ref(null)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const toastText = ref('')
let toastTimer = null

const view = ref('graph')
const layout = ref('force')
const perspective = ref('全部视角')
const queryText = ref('')
const queryResult = ref(null)
const queryBackend = ref('Cypher / nGQL')
const queryMode = ref('cypher')      // cypher | ai（ai = 统一检索）
const aiMode = ref('rag')            // fulltext | semantic | rag | keyword
const aiHits = ref(null)              // 统一检索命中列表
const aiBackend = ref('RAG')
const aiTopK = ref(8)
const lastLatency = ref(0)
const busy = reactive({ query: false, ai: false, cmd: false, exec: false })
// 大图渐进加载：首屏只取窗口，不把全量节点/边塞进浏览器
const graphPage = ref(1)
const graphSize = ref(400)
const graphQ = ref('')
const graphTotals = ref({ nodes: 0, edges: 0 })
const graphHasMore = ref(false)
const FORCE_LAYOUT_LIMIT = 400

// ===== 实体类模型 + 数据节点关系浏览器 =====
const modelData = ref({ entities: [], edges_by_type: [], orphan_nodes: 0, nodeCount: 0, edgeCount: 0 })
const browserData = ref({ nodes: [], edges: [], triples: [], total: 0, page: 1, size: 20, nodeTotal: 0, edgeTotal: 0, entityTypes: [] })
const browserType = ref('')
const browserQ = ref('')
const browserRel = ref('')
const browserStatus = ref('')
const browserPage = ref(1)
const browserSize = ref(20)
const browserTab = ref('nodes')

// ===== 法规语义层视图（方案 B） =====
const legalData = ref({ legal: {}, graphs: [] })
const legalLaws = ref([])
const legalArticles = ref([])
const legalElements = ref([])
const legalLoading = ref(false)
const legalLawQ = ref('')
const legalArticleQ = ref('')
const legalJurisdiction = ref('')
const legalElemType = ref('')
const selectedLawId = ref(0)

const foldedEntities = reactive({})
const entityModal = ref(false)
const entityMode = ref('new')
const entityForm = reactive({ id: null, name: '', parent_id: 0, props_schema: '[]' })

// ===== 数据导入（CSV / JSON，前端解析后逐条写入） =====
const importModal = ref(false)
const importBusy = ref(false)
const importFileRef = ref(null)
const importForm = reactive({
  fileName: '', note: '', error: false, job: null, autoCreate: true, receipt: '', errors: [],
})

// ===== 编辑能力：UI 编辑 / 命令执行 =====
const editMode = ref(false)
const rightTab = ref('query')
const selectedEdge = ref(null)
const cmdText = ref('')
const aiIntent = ref('')
const cmdPreview = ref(null)   // { command_type, statement, preview, risk, params, source, note }
const cmdResult = ref(null)
const auditText = ref('')
const aiExamples = [
  '新增节点 张三 类型 员工',
  '删除节点 张三',
  '把张三的title改成架构师',
  '新增关系 张三 到 研发部 的 works_in',
  '删除关系 张三 到 研发部 的 works_in',
  '查询 员工',
]
const nodeModal = ref(false)
const nodeMode = ref('new')
const nodeForm = reactive({ id: null, entity_id: 0, name: '', props: '{}' })
const edgeModal = ref(false)
const edgeMode = ref('new')
const edgeForm = reactive({ id: null, source_id: '', rel_type: '', target_id: '', props: '{}' })

const selected = ref(null)
const pathInfo = ref(null)
const hiddenTypes = reactive({})
const hiddenNodes = reactive({})
const relFilter = ref('')
const aiHitIds = ref([])
const neighborDepth = ref(1)
const neighborSeeds = ref([])
const zoom = ref(1)
const pan = reactive({ x: 0, y: 0 })
const positions = ref({})
const layoutKey = ref(0)
const canvas = reactive({ w: 900, h: 560 })
const stageRef = ref(null)
const svgRef = ref(null)
const miniRef = ref(null)
const scenesRef = ref(null)
const savedPositions = ref({})
const layoutPositionsKey = computed(() => `graph-layout:${graphId.value}`)

const graphModal = ref(false)
const graphMode = ref('new')
const graphForm = reactive({ name: '', space_id: 0, db_type: 'postgresql', description: '' })
const sceneModal = ref(false)
const sceneName = ref('')

// ===== 派生数据 =====
const spaceGraphs = computed(() => graphs.value.filter(g => Number(g.space_id) === Number(spaceId.value)))
const curGraph = computed(() => spaceGraphs.value.find(g => Number(g.id) === Number(graphId.value)) || null)
const spaceName = computed(() => (spaces.value.find(s => Number(s.id) === Number(spaceId.value)) || {}).name || '—')
const backendLabel = computed(() => curGraph.value && curGraph.value.db_type === 'neo4j' ? 'Neo4j' : 'PostgreSQL')
const entityName = computed(() => {
  const m = {}
  entities.value.forEach(e => { m[String(e.id)] = e.name })
  return m
})

function typeColor(key) {
  const s = String(key || '')
  let h = 0
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0
  return PALETTE[h % PALETTE.length]
}

const allNodes = computed(() => nodes.value.map(n => {
  let p = {}
  try { p = typeof n.props === 'string' ? JSON.parse(n.props || '{}') : (n.props || {}) } catch { p = {} }
  return {
    ...n,
    id: String(n.id),
    type: entityName.value[String(n.entity_id)] || n.type || '未分类',
    propsObj: p,
    source: p.source || p.src || p.origin || '图谱数据',
    confidence: Number(p.confidence ?? p.conf ?? 1),
  }
}))
const allEdges = computed(() => edges.value.map(e => ({
  ...e,
  id: String(e.id),
  source_id: String(e.source_id),
  target_id: String(e.target_id),
  rel: e.rel_type || e.rel || '关联',
})))
const nodeById = computed(() => {
  const m = {}
  allNodes.value.forEach(n => { m[n.id] = n })
  return m
})
const visibleNodes = computed(() => allNodes.value.filter(n => !hiddenTypes[n.type] && !hiddenNodes[n.id]))
const visibleIds = computed(() => new Set(visibleNodes.value.map(n => n.id)))
const visibleEdges = computed(() => allEdges.value.filter(e =>
  visibleIds.value.has(e.source_id) && visibleIds.value.has(e.target_id) &&
  (!relFilter.value || e.rel === relFilter.value)))
const RENDER_NODE_LIMIT = 800
const RENDER_EDGE_LIMIT = 1600
const renderNodes = computed(() => visibleNodes.value.slice(0, RENDER_NODE_LIMIT))
const renderEdges = computed(() => {
  const ids = new Set(renderNodes.value.map(n => n.id))
  return visibleEdges.value.filter(e => ids.has(e.source_id) && ids.has(e.target_id)).slice(0, RENDER_EDGE_LIMIT)
})
const miniNodes = computed(() => {
  const step = Math.max(1, Math.ceil(visibleNodes.value.length / 300))
  return visibleNodes.value.filter((_, i) => i % step === 0)
})
const forceDowngraded = computed(() => visibleNodes.value.length > FORCE_LAYOUT_LIMIT && layout.value === 'force')
const hiddenCount = computed(() => Object.keys(hiddenNodes).filter(k => hiddenNodes[k]).length + Object.keys(hiddenTypes).filter(k => hiddenTypes[k]).length)
const degreeOf = (id) => visibleEdges.value.filter(e => e.source_id === id || e.target_id === id).length
const degMap = computed(() => {
  const d = {}
  visibleEdges.value.forEach(e => {
    d[e.source_id] = (d[e.source_id] || 0) + 1
    d[e.target_id] = (d[e.target_id] || 0) + 1
  })
  return d
})
const legendTypes = computed(() => {
  const m = {}
  allNodes.value.forEach(n => { m[n.type] = (m[n.type] || 0) + 1 })
  return Object.keys(m).map(k => ({ key: k, name: k, count: m[k], color: typeColor(k) }))
})
const relationTypes = computed(() => {
  const m = {}
  allEdges.value.forEach(e => { m[e.rel] = (m[e.rel] || 0) + 1 })
  return Object.keys(m).map(k => ({ name: k, count: m[k] })).sort((a, b) => b.count - a.count)
})
const selectedNode = computed(() => selected.value ? (nodeById.value[selected.value] || null) : null)
const neighborRows = computed(() => {
  if (!selected.value) return []
  const out = [], seen = new Set()
  visibleEdges.value.forEach(e => {
    if (e.source_id === selected.value && !seen.has(e.target_id)) {
      seen.add(e.target_id)
      out.push({ key: 'o' + e.id, id: e.target_id, dir: '→', rel: e.rel, name: (nodeById.value[e.target_id] || {}).name || e.target_id })
    } else if (e.target_id === selected.value && !seen.has(e.source_id)) {
      seen.add(e.source_id)
      out.push({ key: 'i' + e.id, id: e.source_id, dir: '←', rel: e.rel, name: (nodeById.value[e.source_id] || {}).name || e.source_id })
    }
  })
  return out
})
const neighborIds = computed(() => new Set(neighborRows.value.map(r => r.id)))
const inspectorRows = computed(() => {
  const n = selectedNode.value
  if (!n) return []
  const rows = [
    ['实体 ID', n.id], ['类别 Label', n.type], ['名称 / Caption', n.name],
    ['数据来源', n.source], ['抽取置信度', Number(n.confidence).toFixed(2)],
    ['关系数（度）', String(degMap.value[n.id] || 0)], ['更新时间', n.created_at || '—'],
  ]
  Object.keys(n.propsObj || {}).forEach(k => {
    if (!rows.some(r => r[0] === k)) rows.push([k, String(n.propsObj[k])])
  })
  return rows
})
const pathNodeSet = computed(() => new Set(pathInfo.value && pathInfo.value.path || []))
const pathEdgeSet = computed(() => {
  const s = new Set(), p = (pathInfo.value && pathInfo.value.path) || []
  for (let i = 0; i < p.length - 1; i++) s.add([p[i], p[i + 1]].sort().join('|'))
  return s
})
const pathNames = computed(() => ((pathInfo.value && pathInfo.value.nodes) || [])
  .map(n => n.name || (nodeById.value[String(n.id)] || {}).name || n.id).join(' → '))
const layoutName = computed(() => (layouts.find(l => l.key === layout.value) || {}).name || '力导向')
const sceneTitle = computed(() => pathInfo.value && pathInfo.value.found ? '最短路径子图' : (curGraph.value ? curGraph.value.name : '当前图谱'))
const edgeSourceName = computed(() => {
  const e = selectedEdge.value
  return e ? ((nodeById.value[e.source_id] || {}).name || e.source_id) : ''
})
const edgeTargetName = computed(() => {
  const e = selectedEdge.value
  return e ? ((nodeById.value[e.target_id] || {}).name || e.target_id) : ''
})
const cmdResultText = computed(() => {
  if (!cmdResult.value || !cmdResult.value.data) return ''
  try { return JSON.stringify(cmdResult.value.data, null, 2).slice(0, 3000) } catch { return String(cmdResult.value.data) }
})

// 实体类层次：parent_id 构成的可折叠平铺树（带环路保护）
const entityTree = computed(() => {
  const list = (modelData.value.entities || []).map(e => ({ ...e, parent_id: Number(e.parent_id || 0) }))
  const byParent = {}
  const nameOf = {}
  list.forEach(e => {
    (byParent[e.parent_id] = byParent[e.parent_id] || []).push(e)
    nameOf[e.id] = e.name
  })
  const out = []
  const walk = (pid, depth, hidden, seen) => {
    ;(byParent[pid] || []).forEach(e => {
      if (seen.has(e.id)) return
      seen.add(e.id)
      out.push({ ...e, depth, hidden, parent_name: nameOf[e.parent_id] || '',
        hasChildren: (byParent[e.id] || []).length > 0 })
      walk(e.id, depth + 1, hidden || !!foldedEntities[e.id], seen)
    })
  }
  walk(0, 0, false, new Set())
  list.forEach(e => {
    if (!out.some(x => x.id === e.id)) {
      out.push({ ...e, depth: 0, hidden: false, parent_name: nameOf[e.parent_id] || '',
        hasChildren: (byParent[e.id] || []).length > 0 })
    }
  })
  return out
})
const browserPages = computed(() => {
  const total = browserTab.value === 'nodes'
    ? (browserData.value.nodeTotal || 0) : (browserData.value.edgeTotal || 0)
  return Math.max(1, Math.ceil(total / Math.max(1, browserSize.value)))
})
const legalCounts = computed(() => {
  const l = legalData.value.legal || {}
  return { laws: l.laws || 0, articles: l.articles || 0, elements: l.elements || 0, citations: l.citations || 0 }
})
const legalGraphs = computed(() => (legalData.value.graphs || []).map(g => ({
  ...g,
  spaceName: (spaces.value.find(s => Number(s.id) === Number(g.spaceId)) || {}).name || `空间 ${g.spaceId}`,
})))
const legalJurisdictions = computed(() => (legalData.value.legal && legalData.value.legal.byJurisdiction || [])
  .map(r => r.jurisdiction).filter(Boolean))
const legalElemTypes = computed(() => (legalData.value.legal && legalData.value.legal.byElementType || [])
  .map(r => r.elem_type).filter(Boolean))
const selectedLaw = computed(() => legalLaws.value.find(l => Number(l.id) === Number(selectedLawId.value)) || null)

// ===== 画布与布局 =====
function seeded(i) { const x = Math.sin(i * 12.9898 + 3.17) * 43758.5453; return x - Math.floor(x) }
function applySavedPositions(pos) {
  Object.keys(savedPositions.value).forEach(id => {
    if (!pos[id]) return
    pos[id].x = savedPositions.value[id].x
    pos[id].y = savedPositions.value[id].y
  })
  return pos
}
function computeLayout() {
  const w = canvas.w, h = canvas.h
  const ns = visibleNodes.value, es = visibleEdges.value
  const pos = {}
  ns.forEach((n, k) => {
    const ang = k / Math.max(1, ns.length) * Math.PI * 2
    pos[n.id] = {
      x: w / 2 + Math.cos(ang) * (w * .28) + (seeded(k) - .5) * 60,
      y: h / 2 + Math.sin(ang) * (h * .30) + (seeded(k + 40) - .5) * 60,
      vx: 0, vy: 0,
    }
  })
  if (layout.value === 'circular') {
    const R = Math.min(w, h) * .38
    ns.forEach((n, k) => {
      const ang = k / Math.max(1, ns.length) * Math.PI * 2
      pos[n.id] = { x: w / 2 + Math.cos(ang) * R, y: h / 2 + Math.sin(ang) * R }
    })
    positions.value = applySavedPositions(pos)
    return
  }
  if (layout.value === 'hierarchy' || layout.value === 'grid') {
    const groups = {}
    ns.forEach(n => { (groups[n.type] = groups[n.type] || []).push(n) })
    const keys = Object.keys(groups)
    if (layout.value === 'grid') {
      const cols = 5
      ns.forEach((n, k) => {
        pos[n.id] = {
          x: 90 + (k % cols) * ((w - 180) / Math.max(1, cols - 1)),
          y: 80 + Math.floor(k / cols) * ((h - 160) / Math.max(1, Math.ceil(ns.length / cols) - 1)),
        }
      })
    } else {
      keys.forEach((key, ci) => {
        groups[key].forEach((n, ri) => {
          pos[n.id] = {
            x: 90 + ci * ((w - 180) / Math.max(1, keys.length - 1)),
            y: 80 + (ri + .5) * ((h - 160) / Math.max(1, groups[key].length)),
          }
        })
      })
    }
    positions.value = applySavedPositions(pos)
    return
  }
  // 大图自动降级为网格布局：力导向是 O(n²)×260 次迭代，节点过多会卡死浏览器
  if (layout.value === 'force' && ns.length > FORCE_LAYOUT_LIMIT) {
    const cols = Math.max(1, Math.ceil(Math.sqrt(ns.length * Math.max(1, w) / Math.max(1, h))))
    const rows = Math.max(1, Math.ceil(ns.length / cols))
    ns.forEach((n, k) => {
      pos[n.id] = {
        x: 80 + (k % cols) * ((Math.max(220, w) - 160) / Math.max(1, cols - 1)),
        y: 70 + Math.floor(k / cols) * ((Math.max(180, h) - 140) / Math.max(1, rows - 1)),
      }
    })
    positions.value = applySavedPositions(pos)
    return
  }
  // 力导向：斥力 + 弹簧 + 向心引力 + 阻尼
  const iters = 260, L = 118
  for (let t = 0; t < iters; t++) {
    for (let i = 0; i < ns.length; i++) {
      const a = pos[ns[i].id]
      for (let j = i + 1; j < ns.length; j++) {
        const b = pos[ns[j].id]
        const dx = a.x - b.x, dy = a.y - b.y
        const d = Math.max(12, Math.sqrt(dx * dx + dy * dy)), f = 9000 / (d * d)
        a.vx += dx / d * f; a.vy += dy / d * f
        b.vx -= dx / d * f; b.vy -= dy / d * f
      }
    }
    es.forEach(e => {
      const a = pos[e.source_id], b = pos[e.target_id]
      if (!a || !b) return
      const dx = b.x - a.x, dy = b.y - a.y
      const d = Math.max(1, Math.sqrt(dx * dx + dy * dy)), f = (d - L) * .012
      a.vx += dx / d * f; a.vy += dy / d * f
      b.vx -= dx / d * f; b.vy -= dy / d * f
    })
    ns.forEach(n => {
      const p = pos[n.id]
      p.vx += (w / 2 - p.x) * .0035; p.vy += (h / 2 - p.y) * .0035
      p.vx *= .80; p.vy *= .80
      p.x = Math.max(60, Math.min(w - 60, p.x + Math.max(-9, Math.min(9, p.vx))))
      p.y = Math.max(50, Math.min(h - 50, p.y + Math.max(-9, Math.min(9, p.vy))))
    })
  }
  positions.value = applySavedPositions(pos)
}
watch([layout, visibleNodes, visibleEdges, () => canvas.w, () => canvas.h, layoutKey],
  () => { if (view.value === 'graph') nextTick(computeLayout) }, { immediate: true })

function measure() {
  const el = stageRef.value
  if (!el) return
  const w = el.clientWidth || 900, h = el.clientHeight || 560
  if (w > 120 && h > 120 && (w !== canvas.w || h !== canvas.h)) { canvas.w = w; canvas.h = h }
}

const px = (id) => { const p = positions.value[id]; return p ? p.x : 0 }
const py = (id) => { const p = positions.value[id]; return p ? p.y : 0 }
const ex = (e) => (px(e.source_id) + px(e.target_id)) / 2
const ey = (e) => (py(e.source_id) + py(e.target_id)) / 2
const camTransform = computed(() => `translate(${pan.x},${pan.y}) scale(${zoom.value})`)
const mpx = (n) => Math.max(2, Math.min(136, px(n.id) / canvas.w * 138))
const mpy = (n) => Math.max(2, Math.min(88, py(n.id) / canvas.h * 90))
const miniVw = computed(() => Math.min(138, 138 / zoom.value))
const miniVh = computed(() => Math.min(90, 90 / zoom.value))
const miniVx = computed(() => Math.max(0, Math.min(138 - miniVw.value, (-pan.x / zoom.value) / canvas.w * 138)))
const miniVy = computed(() => Math.max(0, Math.min(90 - miniVh.value, (-pan.y / zoom.value) / canvas.h * 90)))

function nodeClass(n) {
  return {
    sel: selected.value === n.id,
    dim: !!selected.value && selected.value !== n.id && !neighborIds.value.has(n.id) && !pathNodeSet.value.has(n.id),
    path: pathNodeSet.value.has(n.id),
    aihit: aiHitIds.value.includes(n.id),
  }
}
function edgeHot(e) { return e.source_id === selected.value || e.target_id === selected.value }
function edgeOnPath(e) { return pathEdgeSet.value.has([e.source_id, e.target_id].sort().join('|')) }
function edgeClass(e) {
  const hot = edgeHot(e), onPath = edgeOnPath(e)
  return { hot, path: onPath, dim: !!selected.value && !hot && !onPath }
}
function nodeRadius(n) { return 13 + Math.min(degMap.value[n.id] || 0, 8) * 1.5 }
function nodeColor(n) { return typeColor(n.type) }
function nodeStroke(n) { return selected.value === n.id ? '#16223a' : (pathNodeSet.value.has(n.id) ? '#e0671b' : '#fff') }
function nodeStrokeWidth(n) { return (selected.value === n.id || pathNodeSet.value.has(n.id)) ? 3 : 2 }

// ===== 交互 =====
function toast(msg) {
  toastText.value = msg
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toastText.value = '' }, 2800)
}
function onNodeClick(n, ev) {
  if (ev && ev.shiftKey && selected.value && selected.value !== n.id) { findPath(selected.value, n.id); return }
  selected.value = n.id
  selectedEdge.value = null
  pathInfo.value = null
}
function onNodeClickById(id, ev) {
  const n = nodeById.value[id]
  if (n) onNodeClick(n, ev)
}
function onEdgeClick(e) {
  selected.value = null
  pathInfo.value = null
  selectedEdge.value = e
}
async function findPath(a, b) {
  if (!graphId.value) return
  try {
    const r = await graphShortestPath(graphId.value, a, b)
    if (r.code !== 0) throw new Error(r.detail || '查询失败')
    pathInfo.value = r.data
    toast(r.data.found ? `最短路径：${r.data.hops} 跳 · ${pathNames.value}` : '两节点之间无可达路径')
  } catch (e) { toast('最短路径查询失败：' + e.message) }
}
function toggleType(k) {
  hiddenTypes[k] = !hiddenTypes[k]
  if (selectedNode.value && hiddenTypes[selectedNode.value.type]) { selected.value = null; pathInfo.value = null }
}
function onRelClick(r) {
  relFilter.value = relFilter.value === r.name ? '' : r.name
  toast(relFilter.value ? `已按关系「${r.name}」过滤，共 ${r.count} 条` : '已清除关系过滤')
}
function onPerspective() {
  Object.keys(hiddenTypes).forEach(k => delete hiddenTypes[k])
  const keys = legendTypes.value.map(t => t.key)
  if (perspective.value === '服务与客户') keys.slice(2).forEach(k => { hiddenTypes[k] = true })
  if (perspective.value === '状态与方案') keys.filter((k, i) => i > 1 && i < 4).forEach(k => { hiddenTypes[k] = true })
  toast('切换视角：' + perspective.value)
  if (selectedNode.value && hiddenTypes[selectedNode.value.type]) { selected.value = null; pathInfo.value = null }
}
function setLayout(k) { layout.value = k; layoutKey.value++; toast('布局切换：' + (layouts.find(l => l.key === k) || {}).name) }
function relayout() { layoutKey.value++; toast('已按' + layoutName.value + '重新布局') }
function zoomIn() { zoom.value = Math.min(1.8, +(zoom.value + .15).toFixed(2)) }
function zoomOut() { zoom.value = Math.max(.6, +(zoom.value - .15).toFixed(2)) }
function fitView() { zoom.value = 1; pan.x = 0; pan.y = 0 }
function onWheel(ev) { zoom.value = Math.max(.5, Math.min(2, +(zoom.value + (ev.deltaY > 0 ? -.08 : .08)).toFixed(2))) }

let dragMode = null, dragId = null, dragStart = null, dragPan = null
function onStageDown(ev) {
  dragMode = 'pan'; dragStart = { x: ev.clientX, y: ev.clientY }; dragPan = { x: pan.x, y: pan.y }
}
function onNodeDown(n, ev) {
  dragMode = 'node'; dragId = n.id; dragStart = { x: ev.clientX, y: ev.clientY }
}
function onStageMove(ev) {
  if (!dragMode || !dragStart || !svgRef.value) return
  const rect = svgRef.value.getBoundingClientRect()
  const sx = (ev.clientX - rect.left) / Math.max(1, rect.width) * canvas.w
  const sy = (ev.clientY - rect.top) / Math.max(1, rect.height) * canvas.h
  const dx = ev.clientX - dragStart.x, dy = ev.clientY - dragStart.y
  if (dragMode === 'pan') {
    pan.x = dragPan.x + dx * canvas.w / Math.max(1, rect.width)
    pan.y = dragPan.y + dy * canvas.h / Math.max(1, rect.height)
  } else if (dragMode === 'node' && positions.value[dragId]) {
    const p = positions.value[dragId]
    p.x = (sx - pan.x) / zoom.value
    p.y = (sy - pan.y) / zoom.value
  }
}
function onStageUp() {
  if (dragMode === 'node' && dragId && positions.value[dragId]) {
    const p = positions.value[dragId]
    savedPositions.value = { ...savedPositions.value, [dragId]: { x: Math.round(p.x), y: Math.round(p.y) } }
    try { localStorage.setItem(layoutPositionsKey.value, JSON.stringify(savedPositions.value)) } catch (e) { /* 忽略隐私模式 */ }
  }
  dragMode = null; dragId = null; dragStart = null; dragPan = null
}

let miniDrag = false
function onMiniPoint(ev) {
  if (!miniRef.value) return
  const rect = miniRef.value.getBoundingClientRect()
  const mx = Math.max(0, Math.min(138, (ev.clientX - rect.left) / Math.max(1, rect.width) * 138))
  const my = Math.max(0, Math.min(90, (ev.clientY - rect.top) / Math.max(1, rect.height) * 90))
  pan.x = canvas.w / 2 - (mx / 138) * canvas.w * zoom.value
  pan.y = canvas.h / 2 - (my / 90) * canvas.h * zoom.value
}
function onMiniDown(ev) { miniDrag = true; onMiniPoint(ev) }
function onMiniMove(ev) { if (miniDrag) onMiniPoint(ev) }
function onMiniUp() { miniDrag = false }

async function expandNeighbors() {
  if (!graphId.value) { toast('请先选择图谱'); return }
  const seeds = neighborSeeds.value.slice()
  if (selected.value && !seeds.includes(selected.value)) seeds.push(selected.value)
  if (!seeds.length) { toast('请先选中节点，或在表格视图勾选起点'); return }
  const ids = seeds.map(id => Number(id)).filter(id => Number.isFinite(id))
  try {
    const r = await graphNeighborhood(graphId.value, ids, neighborDepth.value)
    if (r.code !== 0) throw new Error(r.detail || '展开失败')
    const d = r.data || {}
    const map = {}; allNodes.value.forEach(n => { map[n.id] = n })
    let add = 0
    ;(d.nodes || []).forEach(n => {
      const id = String(n.id)
      if (!map[id]) { nodes.value.push({ ...n, id }); add++ }
      if (hiddenNodes[id]) delete hiddenNodes[id]
    })
    const emap = {}; allEdges.value.forEach(e => { emap[e.id] = e })
    ;(d.edges || []).forEach(e => {
      const id = String(e.id)
      if (!emap[id]) edges.value.push({ ...e, id })
    })
    toast(`已展开 ${ids.length} 个起点 / ${neighborDepth.value} 层：新增 ${add} 个节点、${(d.edges || []).length} 条关系`)
  } catch (e) { toast('展开邻域失败：' + e.message) }
}
function toggleSeed(id) {
  const sid = String(id)
  const i = neighborSeeds.value.indexOf(sid)
  if (i >= 0) neighborSeeds.value.splice(i, 1)
  else neighborSeeds.value.push(sid)
}
function hideSelected() {
  const n = selectedNode.value
  if (!n) return
  hiddenNodes[n.id] = true
  toast(`已隐藏节点：${n.name}`)
  selected.value = null; pathInfo.value = null
}
function restoreHidden() {
  Object.keys(hiddenNodes).forEach(k => delete hiddenNodes[k])
  Object.keys(hiddenTypes).forEach(k => delete hiddenTypes[k])
  relFilter.value = ''
  neighborSeeds.value = []
  toast('已恢复全部隐藏节点与过滤')
}
function scrollScenes() { if (scenesRef.value) scenesRef.value.scrollIntoView({ behavior: 'smooth', block: 'nearest' }) }

// ===== 查询 =====
// AI 模式：自然语言 → 统一 RAG 服务（source_type=graph）
// SQL 模式：Cypher 查询图谱
async function runQuery() {
  const q = queryText.value.trim()
  if (!q) { toast(queryMode.value === 'ai' ? '请输入自然语言问题' : '请输入实体名或 Cypher 语句'); return }
  if (!graphId.value) { toast('请先选择图谱'); return }
  busy.query = true; error.value = ''
  const t0 = performance.now()
  try {
    if (queryMode.value === 'ai') {
      const r = await ragQuery({ source_type: 'graph', source_id: graphId.value, q,
                                 top_k: aiTopK.value, mode: aiMode.value })
      if (r.code !== 0) throw new Error(r.detail || '检索失败')
      const d = r.data || {}
      aiHits.value = d.hits || []
      aiHitIds.value = aiHits.value.map(h => resolveHitNodeId(h)).filter(Boolean)
      aiBackend.value = d.backend || 'graph'
      queryResult.value = null
      lastLatency.value = Math.round(performance.now() - t0)
      toast(aiHits.value.length ? `检索完成：${aiHits.value.length} 条命中，可点击卡片定位` : '检索完成，无命中')
      return
    }
    const r = await graphQuery(graphId.value, q)
    if (r.code !== 0) throw new Error(r.detail || '查询失败')
    queryResult.value = r.data
    aiHits.value = null
    lastLatency.value = Math.round(performance.now() - t0)
    queryBackend.value = r.data && r.data.backend === 'neo4j' ? 'Cypher · Neo4j' : '轻量 MATCH · PG'
    const rows = (r.data && r.data.rows) || []
    if (rows.length) {
      const first = String(rows[0][0] || '')
      if (nodeById.value[first]) { selected.value = first; pathInfo.value = null }
      toast(`查询完成：${r.data.count} 行`)
    } else toast('查询完成，无匹配结果')
  } catch (e) { error.value = '查询失败：' + e.message; queryResult.value = null; aiHits.value = null }
  finally { busy.query = false }
}
function formatCell(v) {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}
function fmtScore(v) {
  const n = Number(v)
  if (!Number.isFinite(n)) return '—'
  return n.toFixed(3).replace(/0+$/, '').replace(/\.$/, '')
}
function fmtMeta(v) {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'object') return Object.entries(v).map(([k, val]) => `${k}=${val}`).join(' · ')
  return String(v)
}
function resolveHitNodeId(h) {
  if (!h) return ''
  const meta = (h.meta && typeof h.meta === 'object') ? h.meta : {}
  const candidates = [h.node_id, h.nodeId, h.id, meta.node_id, meta.nodeId, meta.id, meta.node]
  for (const v of candidates) {
    const sid = String(v == null ? '' : v)
    if (sid && nodeById.value[sid]) return sid
  }
  const title = String(h.title || '').trim()
  if (!title) return ''
  const exact = allNodes.value.find(n => n.name === title)
  if (exact) return exact.id
  const partial = allNodes.value.find(n => n.name && (title.includes(n.name) || n.name.includes(title)))
  return partial ? partial.id : ''
}
async function locateAiHit(h) {
  let id = resolveHitNodeId(h)
  const title = String((h && h.title) || '').trim()
  if (!id && title && graphId.value) {
    try {
      const r = await graphNodes(graphId.value, { q: title, size: 20 })
      if (r.code === 0) {
        const found = ((r.data || {}).nodes || []).find(n => String(n.name) === title) || ((r.data || {}).nodes || [])[0]
        if (found) {
          const sid = String(found.id)
          if (!nodeById.value[sid]) nodes.value.push({ ...found, id: sid })
          id = sid
        }
      }
    } catch (e) { /* 搜索失败时仍提示未定位 */ }
  }
  if (!id) { toast('该命中暂未关联当前图谱节点'); return }
  locateNode(id)
  if (!aiHitIds.value.includes(id)) aiHitIds.value = [...aiHitIds.value, id]
}

// ===== 数据加载 =====
async function loadBase() {
  loading.value = true; error.value = ''
  try {
    const [rs, rg] = await Promise.all([graphSpaces(), graphList()])
    if (rs.code === 0) spaces.value = rs.data || []
    else throw new Error(rs.detail || '空间加载失败')
    if (rg.code === 0) graphs.value = rg.data || []
    else throw new Error(rg.detail || '图谱加载失败')
    if (!spaces.value.length) { error.value = '暂无图谱空间，请先在旧版「图谱」页创建空间'; return }
    if (!spaceId.value || !spaces.value.some(s => s.id === spaceId.value)) spaceId.value = spaces.value[0].id
    const list = spaceGraphs.value
    if (!graphId.value || !list.some(g => g.id === graphId.value)) graphId.value = list.length ? list[0].id : 0
    if (graphId.value) await loadGraph()
  } catch (e) { error.value = '加载失败：' + e.message }
  finally { loading.value = false }
}
async function loadGraph(opts = {}) {
  if (!graphId.value) return
  const append = !!opts.append
  if (!append) graphPage.value = 1
  loading.value = true; error.value = ''
  const t0 = performance.now()
  try {
    const [rn, re1, rst, rsc, rv] = await Promise.all([
      graphNodes(graphId.value, { page: graphPage.value, size: graphSize.value, q: graphQ.value }),
      graphEdges(graphId.value, { page: graphPage.value, size: graphSize.value * 2, q: graphQ.value }),
      graphStats(graphId.value), graphScenes(graphId.value), graphVersions(graphId.value),
    ])
    if (rn.code !== 0) throw new Error(rn.detail || '节点加载失败')
    if (re1.code !== 0) throw new Error(re1.detail || '关系加载失败')
    const ndata = rn.data || {}, edata = re1.data || {}
    const nextNodes = ndata.nodes || []
    const nextEdges = edata.edges || []
    nodes.value = append ? nodes.value.concat(nextNodes) : nextNodes
    edges.value = append ? edges.value.concat(nextEdges) : nextEdges
    entities.value = ndata.entities || []
    graphTotals.value = { nodes: ndata.total || 0, edges: edata.total || 0 }
    graphHasMore.value = !!(ndata.hasMore || edata.hasMore)
    stats.value = rst.code === 0 ? rst.data : null
    scenes.value = rsc.code === 0 ? (rsc.data || []) : []
    versions.value = rv.code === 0 ? (rv.data || []) : []
    if (versionNo.value && !versions.value.some(v => v.version_no === versionNo.value)) versionNo.value = 0
    lastLatency.value = Math.round(performance.now() - t0)
    if (!append) {
      selected.value = null; selectedEdge.value = null; pathInfo.value = null
      queryResult.value = null; aiHits.value = null
      Object.keys(hiddenTypes).forEach(k => delete hiddenTypes[k])
      Object.keys(hiddenNodes).forEach(k => delete hiddenNodes[k])
      relFilter.value = ''; neighborSeeds.value = []; aiHitIds.value = []
      try { savedPositions.value = JSON.parse(localStorage.getItem(layoutPositionsKey.value) || '{}') || {} }
      catch (e) { savedPositions.value = {} }
      zoom.value = 1; pan.x = 0; pan.y = 0
      const first = allNodes.value[0]
      if (first) selected.value = first.id
    }
    await nextTick(); measure(); layoutKey.value++
  } catch (e) { error.value = '加载图谱失败：' + e.message }
  finally { loading.value = false }
}
function reloadGraph() { loadGraph() }
async function restoreVersion() {
  if (!graphId.value || !versionNo.value) return
  if (!window.confirm('确认恢复到 v' + versionNo.value + '？当前状态会先自动保存为新版本。')) return
  try {
    const r = await graphVersionRestore(graphId.value, versionNo.value)
    if (r.code !== 0) throw new Error(r.detail || '恢复失败')
    toast('已恢复到 v' + versionNo.value)
    versionNo.value = 0
    await loadGraph()
  } catch (e) { toast('版本恢复失败：' + e.message) }
}
async function loadMoreGraph() {
  if (!graphHasMore.value || loading.value) return
  graphPage.value++
  await loadGraph({ append: true })
}
let graphFilterTimer = null
watch(graphQ, () => {
  clearTimeout(graphFilterTimer)
  graphFilterTimer = setTimeout(() => { if (graphId.value) loadGraph() }, 450)
})
async function onSpaceChange() {
  const list = spaceGraphs.value
  graphId.value = list.length ? list[0].id : 0
  await loadGraph()
}
function onGraphChange() { loadGraph() }
function pickGraph(g) {
  if (Number(g.id) === Number(graphId.value)) return
  spaceId.value = Number(g.space_id); graphId.value = Number(g.id)
  loadGraph()
}

// ===== 实体类模型 / 数据节点关系浏览器 =====
async function loadEntityModel() {
  if (!graphId.value) return
  try {
    const r = await entityModel(graphId.value)
    if (r.code !== 0) throw new Error(r.detail || '加载失败')
    modelData.value = r.data || {}
  } catch (e) { toast('实体类模型加载失败：' + e.message) }
}
async function loadBrowser() {
  if (!graphId.value) return
  loading.value = true
  try {
    const r = await dataBrowser(graphId.value, {
      type: browserType.value, q: browserQ.value,
      rel: browserRel.value, status: browserStatus.value,
      page: browserPage.value, size: browserSize.value,
    })
    if (r.code !== 0) throw new Error(r.detail || '加载失败')
    browserData.value = r.data || {}
  } catch (e) { toast('数据浏览器加载失败：' + e.message) }
  finally { loading.value = false }
}
function browserSearch() { browserPage.value = 1; loadBrowser() }
function browserReload() { browserPage.value = 1; loadBrowser() }
function browserReset() {
  browserType.value = ''; browserQ.value = ''; browserTab.value = 'nodes'
  browserRel.value = ''; browserStatus.value = ''
  browserPage.value = 1; loadBrowser()
}
function browserGo(step) {
  const next = Math.max(1, Math.min(browserPages.value, browserPage.value + step))
  if (next === browserPage.value) return
  browserPage.value = next
  loadBrowser()
}

// ===== 法规语义层：统计 / 法律 / 条文 / 要素 / 图谱跳转 =====
async function loadLegalData() {
  legalLoading.value = true
  try {
    const [rs, rl] = await Promise.all([
      legalStatsApi(),
      legalLawsApi({ jurisdiction: legalJurisdiction.value, q: legalLawQ.value }),
    ])
    if (rs.code !== 0) throw new Error(rs.detail || '法规统计加载失败')
    if (rl.code !== 0) throw new Error(rl.detail || '法律列表加载失败')
    legalData.value = rs.data || { legal: {}, graphs: [] }
    legalLaws.value = rl.data || []
    if (selectedLawId.value && !legalLaws.value.some(l => Number(l.id) === Number(selectedLawId.value))) selectedLawId.value = 0
    await loadLegalArticles()
  } catch (e) { toast('法规数据加载失败：' + e.message) }
  finally { legalLoading.value = false }
}
async function loadLegalArticles() {
  try {
    const [ra, re] = await Promise.all([
      legalArticlesApi({ lawId: selectedLawId.value, q: legalArticleQ.value, limit: 200 }),
      legalElementsApi({ elemType: legalElemType.value, limit: 200 }),
    ])
    if (ra.code !== 0) throw new Error(ra.detail || '条文加载失败')
    if (re.code !== 0) throw new Error(re.detail || '要素加载失败')
    legalArticles.value = ra.data || []
    legalElements.value = re.data || []
  } catch (e) { toast('条文/要素加载失败：' + e.message) }
}
function selectLaw(l) {
  selectedLawId.value = Number(selectedLawId.value) === Number(l.id) ? 0 : Number(l.id)
  legalArticleQ.value = ''
  loadLegalArticles()
}
function resetLegalFilters() {
  selectedLawId.value = 0
  legalArticleQ.value = ''
  legalElemType.value = ''
  loadLegalArticles()
}
async function openLegalGraph(g) {
  spaceId.value = Number(g.spaceId)
  graphId.value = Number(g.graphId)
  view.value = 'graph'
  await loadGraph()
  toast(`已切换：${g.spaceName} / ${g.name}`)
}
async function locateLegalArticle(a) {
  const g = legalGraphs.value.find(x => Number(x.graphId) === Number(graphId.value)) || legalGraphs.value[0]
  if (!g) { toast('尚未生成法规图谱'); return }
  if (Number(graphId.value) !== Number(g.graphId)) {
    spaceId.value = Number(g.spaceId)
    graphId.value = Number(g.graphId)
    await loadGraph()
  }
  browserType.value = ''
  browserRel.value = ''
  browserStatus.value = ''
  browserQ.value = String(a.article_no || '')
  browserTab.value = 'nodes'
  browserPage.value = 1
  view.value = 'data'
  await loadBrowser()
  toast(`已在「${g.spaceName}」数据视图查找条号 ${a.article_no || a.id}`)
}

function toggleEntityFold(id) { foldedEntities[id] = !foldedEntities[id] }
function distWidth(count) {
  const max = Math.max(1, ...(modelData.value.edges_by_type || []).map(r => r.count || 0))
  return Math.max(6, Math.round((count || 0) / max * 100)) + '%'
}
function propsSummary(props) {
  let p = {}
  try { p = typeof props === 'string' ? JSON.parse(props || '{}') : (props || {}) } catch { p = {} }
  const keys = Object.keys(p || {})
  if (!keys.length) return '—'
  return keys.slice(0, 3).map(k => `${k}=${String(p[k]).slice(0, 24)}`).join(' · ') + (keys.length > 3 ? ' …' : '')
}
function locateNode(id) {
  const sid = String(id)
  view.value = 'graph'
  selected.value = sid
  selectedEdge.value = null
  pathInfo.value = null
  if (hiddenNodes[sid]) delete hiddenNodes[sid]
  const n = allNodes.value.find(x => x.id === sid)
  if (n && hiddenTypes[n.type]) delete hiddenTypes[n.type]
  nextTick(() => {
    const p = positions.value[sid]
    if (p) { pan.x = canvas.w / 2 - p.x * zoom.value; pan.y = canvas.h / 2 - p.y * zoom.value }
  })
  toast('已定位节点：' + (n ? n.name : '#' + sid))
}
function onEntityClick(row) {
  browserType.value = String(row.id)
  browserQ.value = ''
  browserTab.value = 'nodes'
  browserPage.value = 1
  view.value = 'data'
  loadBrowser()
}
function parseSchema(text) {
  const raw = (text || '').trim() || '[]'
  try {
    const v = JSON.parse(raw)
    if (!Array.isArray(v)) throw new Error('不是 JSON 数组')
    return raw
  } catch (e) { throw new Error('属性模型必须是合法 JSON 数组：' + e.message) }
}
function openEntityForm(entity) {
  if (!graphId.value) { toast('请先选择图谱'); return }
  entityMode.value = entity ? 'edit' : 'new'
  entityForm.id = entity ? entity.id : null
  entityForm.name = entity ? entity.name : ''
  entityForm.parent_id = entity ? Number(entity.parent_id || 0) : 0
  entityForm.props_schema = entity ? JSON.stringify(entity.props || [], null, 2) : '[]'
  entityModal.value = true
}
async function submitEntityForm() {
  if (!entityForm.name.trim()) { toast('请输入实体类名称'); return }
  let schema
  try { schema = parseSchema(entityForm.props_schema) } catch (e) { toast(e.message); return }
  saving.value = true
  try {
    const body = { name: entityForm.name.trim(), parent_id: Number(entityForm.parent_id || 0), props_schema: schema }
    const r = entityMode.value === 'edit'
      ? await entityUpdate(graphId.value, entityForm.id, body)
      : await entityCreate(graphId.value, body)
    if (r.code !== 0) throw new Error(r.detail || '保存失败')
    entityModal.value = false
    toast(entityMode.value === 'edit' ? '实体类已更新' : '实体类已创建')
    await loadGraph()
    await loadEntityModel()
  } catch (e) { error.value = '实体类保存失败：' + e.message }
  finally { saving.value = false }
}
async function delEntity(entity) {
  if (!entity) return
  if (!window.confirm(`确定删除实体类「${entity.name}」？其子类将提升为顶层类。`)) return
  try {
    const r = await entityDelete(graphId.value, entity.id)
    if (r.code !== 0) throw new Error(r.detail || '删除失败')
    toast('实体类已删除')
    await loadGraph()
    await loadEntityModel()
  } catch (e) { toast('删除实体类失败：' + e.message) }
}
watch(view, (v) => {
  if (v === 'model') loadEntityModel()
  else if (v === 'data') loadBrowser()
  else if (v === 'legal') loadLegalData()
})
watch(graphId, () => {
  Object.keys(foldedEntities).forEach(k => delete foldedEntities[k])
  if (view.value === 'model') loadEntityModel()
  else if (view.value === 'data') { browserPage.value = 1; loadBrowser() }
})

// ===== 图谱 CRUD =====
function openGraphModal(mode) {
  graphMode.value = mode
  graphForm.name = mode === 'rename' ? (curGraph.value ? curGraph.value.name : '') : ''
  graphForm.space_id = Number(mode === 'rename' && curGraph.value ? curGraph.value.space_id : spaceId.value)
  graphForm.db_type = mode === 'rename' && curGraph.value ? curGraph.value.db_type : 'postgresql'
  graphForm.description = mode === 'rename' && curGraph.value ? (curGraph.value.description || '') : ''
  graphModal.value = true
}
async function submitGraph() {
  if (!graphForm.name.trim()) { toast('请输入图谱名称'); return }
  saving.value = true
  try {
    const body = {
      name: graphForm.name.trim(), space_id: graphForm.space_id,
      db_type: graphForm.db_type, description: graphForm.description,
    }
    const r = graphMode.value === 'new'
      ? await graphCreate(body)
      : await graphUpdate(graphId.value, body)
    if (r.code !== 0) throw new Error(r.detail || '保存失败')
    graphModal.value = false
    toast(graphMode.value === 'new' ? '图谱已创建' : '图谱已更新')
    const rs = await graphList()
    if (rs.code === 0) graphs.value = rs.data || []
    if (graphMode.value === 'new') { spaceId.value = graphForm.space_id; graphId.value = r.data && r.data.id }
    await loadGraph()
  } catch (e) { error.value = '操作失败：' + e.message }
  finally { saving.value = false }
}
async function removeGraph() {
  if (!curGraph.value) return
  if (!window.confirm(`确定删除图谱「${curGraph.value.name}」？该操作不可恢复。`)) return
  try {
    const r = await graphDelete(graphId.value)
    if (r.code !== 0) throw new Error(r.detail || '删除失败')
    toast('图谱已删除')
    const rs = await graphList()
    if (rs.code === 0) graphs.value = rs.data || []
    graphId.value = spaceGraphs.value.length ? spaceGraphs.value[0].id : 0
    await loadGraph()
  } catch (e) { error.value = '删除失败：' + e.message }
}

// ===== 编辑模式：节点 / 关系 UI 增删改 =====
function toggleEditMode() {
  if (!curGraph.value || curGraph.value.editable === false) { toast('当前图谱只读，无法编辑'); return }
  editMode.value = !editMode.value
  selectedEdge.value = null
  toast(editMode.value ? '已进入编辑模式：点击节点/边可编辑或删除' : '已退出编辑模式')
}

function parseProps(text) {
  const raw = (text || '').trim() || '{}'
  try {
    const v = JSON.parse(raw)
    if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('不是 JSON 对象')
    return raw
  } catch (e) { throw new Error('属性必须是合法 JSON 对象：' + e.message) }
}

/** 空图谱引导：跳到知识库准备文档（新标签页，保留当前图谱上下文） */
function gotoKbDocs() {
  window.open('/fe-knowledgebase/kb-next', '_blank')
}
function openNodeForm(node) {
  if (!graphId.value) { toast('请先选择图谱'); return }  nodeMode.value = node ? 'edit' : 'new'
  nodeForm.id = node ? node.id : null
  nodeForm.entity_id = node ? Number(node.entity_id || 0) : 0
  nodeForm.name = node ? node.name : ''
  nodeForm.props = JSON.stringify(node ? (node.propsObj || {}) : {}, null, 2)
  nodeModal.value = true
}

async function submitNodeForm() {
  if (!nodeForm.name.trim()) { toast('请输入节点名称'); return }
  let props
  try { props = parseProps(nodeForm.props) } catch (e) { toast(e.message); return }
  saving.value = true
  try {
    const body = { entity_id: Number(nodeForm.entity_id || 0), name: nodeForm.name.trim(), props }
    const r = nodeMode.value === 'edit'
      ? await graphNodeUpdate(graphId.value, nodeForm.id, body)
      : await graphNodeCreate(graphId.value, body)
    if (r.code !== 0) throw new Error(r.detail || '保存失败')
    nodeModal.value = false
    toast(nodeMode.value === 'edit' ? '节点已更新' : '节点已创建')
    const rs = await graphList(); if (rs.code === 0) graphs.value = rs.data || []
    await loadGraph()
  } catch (e) { error.value = '节点保存失败：' + e.message }
  finally { saving.value = false }
}

async function delNode(node) {
  if (!node) return
  if (!window.confirm(`确定删除节点「${node.name}」？其关联关系也会一并删除。`)) return
  try {
    const r = await graphNodeDelete(graphId.value, node.id)
    if (r.code !== 0) throw new Error(r.detail || '删除失败')
    toast('节点已删除')
    const rs = await graphList(); if (rs.code === 0) graphs.value = rs.data || []
    await loadGraph()
  } catch (e) { error.value = '删除节点失败：' + e.message }
}

function openEdgeForm(edge) {
  if (!graphId.value) { toast('请先选择图谱'); return }
  edgeMode.value = edge ? 'edit' : 'new'
  let p = {}
  if (edge) { try { p = typeof edge.props === 'string' ? JSON.parse(edge.props || '{}') : (edge.props || {}) } catch { p = {} } }
  edgeForm.id = edge ? edge.id : null
  edgeForm.source_id = edge ? edge.source_id : (selected.value || (allNodes.value[0] && allNodes.value[0].id) || '')
  edgeForm.target_id = edge ? edge.target_id : ''
  edgeForm.rel_type = edge ? edge.rel : ''
  edgeForm.props = JSON.stringify(p, null, 2)
  edgeModal.value = true
}

async function submitEdgeForm() {
  if (!edgeForm.source_id || !edgeForm.target_id) { toast('请选择起点和终点节点'); return }
  if (!edgeForm.rel_type.trim()) { toast('请输入关系类型'); return }
  let props
  try { props = parseProps(edgeForm.props) } catch (e) { toast(e.message); return }
  saving.value = true
  try {
    const body = {
      source_id: edgeForm.source_id, target_id: edgeForm.target_id,
      rel_type: edgeForm.rel_type.trim(), props,
    }
    const r = edgeMode.value === 'edit'
      ? await graphEdgeUpdate(graphId.value, edgeForm.id, body)
      : await graphEdgeCreate(graphId.value, body)
    if (r.code !== 0) throw new Error(r.detail || '保存失败')
    edgeModal.value = false
    toast(edgeMode.value === 'edit' ? '关系已更新' : '关系已创建')
    await loadGraph()
  } catch (e) { error.value = '关系保存失败：' + e.message }
  finally { saving.value = false }
}

async function delEdge(edge) {
  if (!edge) return
  if (!window.confirm(`确定删除关系「${edge.rel}」？`)) return
  try {
    const r = await graphEdgeDelete(graphId.value, edge.id)
    if (r.code !== 0) throw new Error(r.detail || '删除失败')
    toast('关系已删除')
    await loadGraph()
  } catch (e) { error.value = '删除关系失败：' + e.message }
}

// ===== 数据导入：CSV / JSON 解析 → 逐条写入 =====
const IMPORT_NODE_KEYS = {
  name: ['name', '名称', '节点', '节点名称', '实体'],
  entity: ['entity', 'entity_id', 'entityid', '类型', '实体类', '类别', 'entityname'],
  props: ['props', '属性', 'properties'],
}
const IMPORT_EDGE_KEYS = {
  source: ['source', 'from', '起点', '源', '源节点', 'sourcename'],
  target: ['target', 'to', '终点', '目标', '目标节点', 'targetname'],
  rel: ['rel', 'rel_type', 'reltype', 'relation', '关系', '关系类型', 'type'],
  props: ['props', '属性', 'properties'],
}

function openImport() {
  if (!graphId.value) return toast('请先选择图谱')
  if (curGraph.value && curGraph.value.editable === false) return toast('只读图谱不可导入')
  importForm.fileName = ''; importForm.note = ''; importForm.error = false
  importForm.job = null; importForm.receipt = ''; importForm.errors = []
  importModal.value = true
}

/** 拆分一行 CSV，支持双引号包裹与转义 */
function splitCsvLine(line) {
  const out = []; let cur = ''; let quoted = false
  for (let i = 0; i < line.length; i++) {
    const c = line[i]
    if (quoted) {
      if (c === '"') {
        if (line[i + 1] === '"') { cur += '"'; i++ } else quoted = false
      } else cur += c
    } else if (c === '"') quoted = true
    else if (c === ',') { out.push(cur); cur = '' }
    else cur += c
  }
  out.push(cur)
  return out.map(s => s.trim())
}

function pickColumns(headers, keys) {
  const norm = headers.map(h => String(h || '').toLowerCase().replace(/[\s_-]/g, ''))
  const idx = {}
  for (const [field, words] of Object.entries(keys)) {
    idx[field] = norm.findIndex(h => words.includes(h))
  }
  return idx
}

function parsePropsValue(v) {
  if (v == null || v === '') return {}
  if (typeof v === 'object' && !Array.isArray(v)) return v
  try {
    const o = JSON.parse(String(v))
    return o && typeof o === 'object' && !Array.isArray(o) ? o : {}
  } catch { return {} }
}

function resolveEntityId(v) {
  const s = String(v == null ? '' : v).trim()
  if (!s) return 0
  if (/^\d+$/.test(s)) return Number(s)
  const hit = (entities.value || []).find(e => e.name === s)
  return hit ? Number(hit.id) : 0
}

function buildCsvJob(text) {
  const lines = text.split(/\r?\n/).map(l => l.trim()).filter(Boolean)
  if (lines.length < 2) throw new Error('CSV 至少需要表头与一行数据')
  const headers = splitCsvLine(lines[0])
  const eIdx = pickColumns(headers, IMPORT_EDGE_KEYS)
  const isEdge = eIdx.source >= 0 && eIdx.target >= 0 && eIdx.rel >= 0
  const idx = isEdge ? eIdx : pickColumns(headers, IMPORT_NODE_KEYS)
  if (!isEdge && idx.name < 0) throw new Error('未识别到 name / 名称 列')
  if (isEdge && (idx.source < 0 || idx.target < 0 || idx.rel < 0)) throw new Error('关系表需包含 source / target / rel 列')
  const nodes = []; const edges = []
  for (let i = 1; i < lines.length; i++) {
    const cells = splitCsvLine(lines[i])
    const cell = k => (idx[k] >= 0 ? cells[idx[k]] : '')
    if (isEdge) {
      const source = cell('source'); const target = cell('target'); const rel = cell('rel')
      if (!source || !target || !rel) continue
      edges.push({ source, target, rel_type: rel, props: parsePropsValue(cell('props')) })
    } else {
      const name = cell('name')
      if (!name) continue
      nodes.push({ name, entity_id: resolveEntityId(cell('entity')), props: parsePropsValue(cell('props')) })
    }
  }
  return { nodes, edges }
}

function buildJsonJob(text) {
  let data
  try { data = JSON.parse(text) } catch (e) { throw new Error('JSON 解析失败：' + e.message) }
  const rawNodes = Array.isArray(data) ? data : (Array.isArray(data.nodes) ? data.nodes : [])
  const rawEdges = Array.isArray(data) && !rawNodes.length ? [] : (Array.isArray(data.edges) ? data.edges : [])
  const isEdgeList = Array.isArray(data) && data.length && (data[0].source != null || data[0].from != null)
  const nodes = []; const edges = []
  for (const n of (isEdgeList ? [] : rawNodes)) {
    if (!n || typeof n !== 'object') continue
    const name = String(n.name ?? n.名称 ?? '').trim()
    if (!name) continue
    nodes.push({
      name,
      entity_id: resolveEntityId(n.entity_id ?? n.entityId ?? n.entity ?? n.类型 ?? 0),
      props: parsePropsValue(n.props ?? n.属性),
    })
  }
  for (const e of (isEdgeList ? data : rawEdges)) {
    if (!e || typeof e !== 'object') continue
    const source = String(e.source ?? e.from ?? e.起点 ?? '').trim()
    const target = String(e.target ?? e.to ?? e.终点 ?? '').trim()
    const rel = String(e.rel_type ?? e.rel ?? e.relation ?? e.关系 ?? '').trim()
    if (!source || !target || !rel) continue
    edges.push({ source, target, rel_type: rel, props: parsePropsValue(e.props ?? e.属性) })
  }
  return { nodes, edges }
}

function summarizeJob(job) {
  const preview = []
  for (const n of job.nodes.slice(0, 6)) {
    const t = n.entity_id ? `（类型 #${n.entity_id}）` : ''
    preview.push({ kind: '节点', text: `${n.name}${t}` })
  }
  for (const e of job.edges.slice(0, 6)) {
    preview.push({ kind: '关系', text: `${e.source} -[${e.rel_type}]-> ${e.target}` })
  }
  return { ...job, preview }
}

function onImportFile(e) {
  const file = (e.target.files && e.target.files[0]) || null
  importForm.job = null; importForm.receipt = ''; importForm.errors = []; importForm.error = false
  if (!file) return
  importForm.fileName = file.name
  importForm.note = '正在解析 ' + file.name + '…'
  const reader = new FileReader()
  reader.onload = () => {
    try {
      const text = String(reader.result || '')
      const job = /\.json$/i.test(file.name) ? buildJsonJob(text) : buildCsvJob(text)
      if (!job.nodes.length && !job.edges.length) throw new Error('未解析到可导入的节点或关系')
      importForm.job = summarizeJob(job)
      importForm.note = `已解析 ${job.nodes.length} 节点 / ${job.edges.length} 关系，请确认后导入。`
    } catch (err) {
      importForm.job = null; importForm.error = true
      importForm.note = '解析失败：' + err.message
    }
  }
  reader.onerror = () => { importForm.error = true; importForm.note = '文件读取失败，请重试' }
  reader.readAsText(file, 'utf-8')
}

function downloadTemplate(kind) {
  const csv = kind === 'edges'
    ? 'source,target,rel,props\n张三,研发部,works_in,"{}"\n'
    : 'name,entity,props\n张三,员工,"{""工号"":""A1001""}"\n研发部,部门,{}\n'
  const blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = kind === 'edges' ? 'graph-edges-template.csv' : 'graph-nodes-template.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}

async function runImport() {
  const job = importForm.job
  if (!job || !graphId.value) return
  importBusy.value = true
  importForm.receipt = ''; importForm.errors = []; importForm.error = false
  const nameOf = new Map()
  allNodes.value.forEach(n => { if (!nameOf.has(n.name)) nameOf.set(n.name, n.id) })
  let nodeCreated = 0; let nodeSkipped = 0; let edgeCreated = 0
  const ensureNode = async (name) => {
    if (nameOf.has(name)) return nameOf.get(name)
    const r = await graphNodeCreate(graphId.value, { entity_id: 0, name, props: '{}' })
    if (r.code !== 0 || !r.data || r.data.id == null) throw new Error(r.detail || r.message || '创建节点失败')
    nameOf.set(name, r.data.id); nodeCreated++
    return r.data.id
  }
  try {
    for (const n of job.nodes) {
      if (nameOf.has(n.name)) { nodeSkipped++; continue }
      const r = await graphNodeCreate(graphId.value, { entity_id: n.entity_id || 0, name: n.name, props: JSON.stringify(n.props || {}) })
      if (r.code !== 0) { importForm.errors.push(`节点「${n.name}」：${r.detail || r.message || '失败'}`); continue }
      if (r.data && r.data.id != null) nameOf.set(n.name, r.data.id)
      nodeCreated++
    }
    for (const e of job.edges) {
      try {
        let sid = nameOf.get(e.source)
        let tid = nameOf.get(e.target)
        const missing = []
        if (sid == null) missing.push(e.source)
        if (tid == null) missing.push(e.target)
        if (missing.length && !importForm.autoCreate) {
          importForm.errors.push(`关系「${e.source}-[${e.rel_type}]->${e.target}」：端点节点不存在（${missing.join('、')}）`)
          continue
        }
        if (sid == null) sid = await ensureNode(e.source)
        if (tid == null) tid = await ensureNode(e.target)
        const r = await graphEdgeCreate(graphId.value, {
          source_id: sid, target_id: tid, rel_type: e.rel_type, props: JSON.stringify(e.props || {}),
        })
        if (r.code !== 0) { importForm.errors.push(`关系「${e.source}-[${e.rel_type}]->${e.target}」：${r.detail || r.message || '失败'}`); continue }
        edgeCreated++
      } catch (err) {
        importForm.errors.push(`关系「${e.source}-[${e.rel_type}]->${e.target}」：${err.message}`)
      }
    }
    importForm.receipt = `导入完成：新增节点 ${nodeCreated}（跳过已存在 ${nodeSkipped}）· 新增关系 ${edgeCreated} · 失败 ${importForm.errors.length}`
    if (importForm.errors.length) importForm.error = true
    toast('导入完成：节点 ' + nodeCreated + ' · 关系 ' + edgeCreated)
    const rs = await graphList(); if (rs.code === 0) graphs.value = rs.data || []
    await loadGraph()
    if (view.value === 'data') await loadBrowser()
  } catch (err) {
    importForm.error = true
    importForm.receipt = '导入中断：' + err.message
  } finally {
    importBusy.value = false
  }
}

// ===== 命令执行：手动预览 + AI 生成 + 确认执行 =====
function riskClass(risk) {
  return risk === 'high' ? 'risk-high' : (risk === 'medium' ? 'risk-medium' : 'risk-low')
}

function previewManual() {
  const stmt = cmdText.value.trim()
  if (!stmt) { toast('请输入待执行的语句'); return }
  busy.cmd = true
  try {
    const up = stmt.toUpperCase()
    const dangerous = /\b(DROP|TRUNCATE|ALTER\s+TABLE|CREATE\s+TABLE|GRANT|REVOKE)\b/.test(up)
    const noWhere = /\b(DELETE|DETACH\s+DELETE)\b/.test(up) && !/\bWHERE\b/.test(up)
    let risk = dangerous || noWhere ? 'high'
      : (/\b(DELETE|DETACH\s+DELETE|SET|UPDATE|INSERT|CREATE|MERGE|REMOVE)\b/.test(up) ? 'medium' : 'low')
    cmdPreview.value = {
      command_type: 'execute_raw', statement: stmt, source: 'manual',
      preview: '手动语句将在确认后交由后端安全网关检查并执行', risk, params: {},
      note: curGraph.value && curGraph.value.db_type === 'neo4j'
        ? 'Neo4j：确认后真实执行该 Cypher' : 'PostgreSQL：仅模拟执行，不会真实写入',
    }
    cmdResult.value = null
  } finally { busy.cmd = false }
}

async function genAiCommand() {
  const intent = aiIntent.value.trim()
  if (!intent) { toast('请输入自然语言意图'); return }
  if (!graphId.value) { toast('请先选择图谱'); return }
  busy.ai = true; error.value = ''
  try {
    const r = await graphAiCommand(graphId.value, intent, 'graph')
    if (r.code !== 0) throw new Error(r.detail || '生成失败')
    const d = r.data || {}
    cmdPreview.value = {
      command_type: d.command_type || 'unknown', statement: d.statement || '',
      cypher: d.cypher || '', sql: d.sql || '', preview: d.preview || '',
      risk: d.risk || 'low', params: d.params || {}, source: 'ai', note: d.note || '',
      supported: d.supported !== false,
    }
    cmdResult.value = null
    if (d.supported === false) toast('未识别意图，可参考示例改写或手动输入语句')
  } catch (e) { error.value = 'AI 生成命令失败：' + e.message }
  finally { busy.ai = false }
}

async function runExecute() {
  const p = cmdPreview.value
  if (!p || !p.statement) { toast('没有可执行的语句'); return }
  busy.exec = true; error.value = ''
  try {
    const r = await graphExecute(graphId.value, {
      command: p.statement, confirmed: true, source: p.source,
      command_type: p.command_type === 'execute_raw' ? '' : p.command_type,
      params: p.params || {},
    })
    if (r.code !== 0) throw new Error(r.detail || '执行失败')
    cmdResult.value = r.data || {}
    toast(cmdResult.value.simulated ? '已模拟执行（未真实写入）' : '命令执行成功')
    await loadGraph()
  } catch (e) { error.value = '执行命令失败：' + e.message }
  finally { busy.exec = false }
}

async function showAudit() {
  if (!graphId.value) return
  try {
    const r = await graphCommandAudit(graphId.value, 20)
    if (r.code !== 0) throw new Error(r.detail || '加载失败')
    const rows = r.data || []
    auditText.value = rows.length
      ? rows.map(x => `#${x.id} ${x.created_at || ''} ${x.source}/${x.command_type} ${x.operator || 'system'}\n  ${(x.statement || '').slice(0, 120)}`).join('\n')
      : '暂无命令执行记录'
  } catch (e) { toast('审计记录加载失败：' + e.message) }
}

// ===== 场景 =====
function openSceneSave() {
  if (!graphId.value) { toast('请先选择图谱'); return }
  sceneName.value = (curGraph.value ? curGraph.value.name : '图谱') + ' 场景'
  sceneModal.value = true
}
async function submitScene() {
  if (!sceneName.value.trim()) { toast('请输入场景名称'); return }
  saving.value = true
  try {
    const cfg = {
      layout: layout.value,
      hidden: Object.assign({}, hiddenTypes),
      hiddenNodes: Object.assign({}, hiddenNodes),
      zoom: zoom.value,
      pan: { x: pan.x, y: pan.y },
      perspective: perspective.value,
    }
    const r = await graphSceneCreate(graphId.value, {
      name: sceneName.value.trim(), node_ids: visibleNodes.value.map(n => n.id), config: cfg,
    })
    if (r.code !== 0) throw new Error(r.detail || '保存失败')
    sceneModal.value = false; toast('场景已保存')
    const rs = await graphScenes(graphId.value)
    if (rs.code === 0) scenes.value = rs.data || []
  } catch (e) { error.value = '保存场景失败：' + e.message }
  finally { saving.value = false }
}
async function removeScene(s) {
  if (!window.confirm(`删除场景「${s.name}」？`)) return
  try {
    const r = await graphSceneDelete(graphId.value, s.id)
    if (r.code !== 0) throw new Error(r.detail || '删除失败')
    scenes.value = scenes.value.filter(x => x.id !== s.id)
    toast('场景已删除')
  } catch (e) { toast('删除失败：' + e.message) }
}
function loadScene(s) {
  const ids = new Set((s.node_ids || []).map(String))
  Object.keys(hiddenNodes).forEach(k => delete hiddenNodes[k])
  if (ids.size) allNodes.value.forEach(n => { if (!ids.has(n.id)) hiddenNodes[n.id] = true })
  const cfg = s.config || {}
  layout.value = cfg.layout || 'force'
  zoom.value = cfg.zoom || 1
  pan.x = (cfg.pan && cfg.pan.x) || 0
  pan.y = (cfg.pan && cfg.pan.y) || 0
  Object.keys(hiddenTypes).forEach(k => delete hiddenTypes[k])
  Object.assign(hiddenTypes, cfg.hidden || {})
  if (cfg.perspective) perspective.value = cfg.perspective
  selected.value = null; pathInfo.value = null
  if (visibleNodes.value.length) selected.value = visibleNodes.value[0].id
  layoutKey.value++
  toast(`已加载场景「${s.name}」：${s.nodeCount || ids.size} 节点`)
}

// ===== 导出 =====
async function exportScene() {
  if (!graphId.value) { toast('请先选择图谱'); return }
  try {
    const r = await graphExport(graphId.value, visibleNodes.value.map(n => n.id))
    if (r.code !== 0) throw new Error(r.detail || '导出失败')
    const d = r.data || {}
    const payload = {
      graph: d.graph, exportedAt: new Date().toISOString(),
      nodes: d.nodes || [], edges: d.edges || [],
      nodeCsv: d.nodeCsv || '', edgeCsv: d.edgeCsv || '',
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${(d.graph && d.graph.name) || 'graph'}-scene-${Date.now()}.json`
    document.body.appendChild(a); a.click(); a.remove()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    toast(`已导出：${d.nodeCount || 0} 节点 / ${d.edgeCount || 0} 边（JSON + CSV）`)
  } catch (e) { error.value = '导出失败：' + e.message }
}

let ro = null
onMounted(async () => {
  await loadBase()
  await nextTick(); measure()
  if (typeof ResizeObserver !== 'undefined' && stageRef.value) {
    ro = new ResizeObserver(() => measure())
    ro.observe(stageRef.value)
  }
})
onBeforeUnmount(() => { if (ro) ro.disconnect(); clearTimeout(toastTimer); clearTimeout(graphFilterTimer) })
</script>

<style scoped>
.v2-shell {
  --kg: #0d9488;
  --kg-dark: #0f766e;
  --kg-soft: #e2f6f2;
  --line: #e3e9f1;
  --line2: #edf1f6;
  --faint: #97a4b8;
  --ink: #26334a;
  --shadow: 0 4px 16px rgba(15, 23, 42, .08);
  position: relative;
  height: calc(100vh - 40px);
  min-height: 620px;
  display: flex;
  flex-direction: column;
  background: #f6f8fb;
  color: var(--ink);
  border: 1px solid var(--line);
  border-radius: 10px;
  overflow: hidden;
}
.v2-badge {
  position: absolute; top: 8px; right: 10px; z-index: 30;
  background: var(--kg); color: #fff; font-size: 10px; font-weight: 600;
  padding: 2px 8px; border-radius: 9px; letter-spacing: .5px;
}
.v2-spacer { flex: 1 }
.v2-hint { color: var(--faint); font-size: 11px; font-variant-numeric: tabular-nums }
.v2-label { font-size: 11.5px; color: var(--faint); white-space: nowrap }
.v2-vline { width: 1px; height: 16px; background: var(--line); margin: 0 4px }
.mono { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 12px }

/* 顶栏 */
.v2-top {
  display: flex; align-items: center; gap: 10px; flex-shrink: 0;
  height: 60px; padding: 0 14px; background: #fff; border-bottom: 1px solid var(--line);
}
.v2-brand { display: flex; align-items: center; gap: 9px; min-width: 0; margin-right: 6px }
.v2-mark {
  width: 30px; height: 30px; border-radius: 8px; background: var(--kg); color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 17px;
}
.v2-brand-t { font-size: 13.5px; font-weight: 700; white-space: nowrap }
.v2-brand-s { font-size: 10px; color: var(--faint); white-space: nowrap; margin-top: 1px }
.v2-search { display: flex; align-items: center; gap: 6px; flex: 1; max-width: 420px; min-width: 220px }
.v2-input {
  width: 100%; height: 32px; border: 1px solid var(--line); border-radius: 6px;
  padding: 0 10px; font-size: 12.5px; outline: none; background: #fff; color: var(--ink);
}
.v2-input.sm { width: 190px; height: 30px; font-size: 11.5px }
.v2-input:focus { border-color: var(--kg); box-shadow: 0 0 0 3px var(--kg-soft) }
.v2-textarea { height: auto; padding: 8px 10px; resize: vertical; font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 11.5px; line-height: 1.5 }
.v2-btn {
  height: 32px; padding: 0 12px; border-radius: 6px; border: 1px solid var(--line);
  background: #fff; color: var(--ink); font-size: 12.5px; font-weight: 500; white-space: nowrap;
  display: inline-flex; align-items: center; justify-content: center; gap: 4px; transition: .14s;
}
.v2-btn:hover { background: #f7fafe; border-color: #cbd5e1 }
.v2-btn.primary { background: var(--kg); border-color: var(--kg); color: #fff }
.v2-btn.primary:hover { background: var(--kg-dark) }
.v2-btn.danger { color: #dc4a63 }
.v2-btn.danger:hover { background: #fdecee; border-color: #f6b8c2 }
.v2-btn.sm { height: 26px; padding: 0 9px; font-size: 11.5px }
.v2-btn:disabled { opacity: .45; cursor: not-allowed }
.v2-btn.edit-on { background: #fff7ed; border-color: #e0671b; color: #9a3412; font-weight: 600 }
.v2-select {
  height: 32px; border: 1px solid var(--line); border-radius: 6px; background: #fff;
  color: var(--ink); font-size: 12.5px; padding: 0 8px; outline: none; max-width: 210px;
}
.v2-select.sm { width: 132px; height: 30px; font-size: 12px }
.v2-select:focus { border-color: var(--kg) }
.v2-tabs { display: flex; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; flex-shrink: 0 }
.v2-tabs button { height: 30px; padding: 0 14px; font-size: 12.5px; color: var(--text-secondary, #6b7280); background: #fff }
.v2-tabs button.on { background: var(--kg); color: #fff; font-weight: 600 }
.v2-tabs.mini button { height: 24px; padding: 0 10px; font-size: 11px }

/* 上下文栏 */
.v2-ctx {
  display: flex; align-items: center; gap: 8px; flex-shrink: 0;
  height: 46px; padding: 0 14px; background: #fbfcfe; border-bottom: 1px solid var(--line);
}
.v2-ctx-meta { font-size: 11px; color: var(--faint) }
.v2-error {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 7px 14px; background: #fdecee; color: #b91c1c; font-size: 12px; flex-shrink: 0;
}
.v2-error button { font-size: 16px; color: #b91c1c; line-height: 1 }

/* 三栏 */
.v2-body { flex: 1; min-height: 0; display: grid; grid-template-columns: 244px minmax(0, 1fr) 286px }
.v2-body.hide-left { grid-template-columns: minmax(0, 1fr) 286px }
.v2-body.hide-right { grid-template-columns: 244px minmax(0, 1fr) }
.v2-body.hide-left.hide-right { grid-template-columns: minmax(0, 1fr) }
.v2-body.hide-left .v2-left, .v2-body.hide-right .v2-right { display: none }

/* 空图谱冷启动 */
.v2-coldstart {
  position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
  width: min(560px, 92%); padding: 22px 24px; border-radius: 12px; text-align: center;
  background: rgba(255, 255, 255, .96); border: 1px solid #e3e9f1;
  box-shadow: 0 12px 36px rgba(15, 23, 42, .10); z-index: 5;
}
.v2-cold-title { font-size: 14px; font-weight: 600; color: #1f2a44; }
.v2-cold-sub { font-size: 11.5px; color: #6b7a91; margin: 6px 0 14px; line-height: 1.7; }
.v2-cold-acts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.v2-cold-btn {
  display: flex; flex-direction: column; gap: 4px; padding: 10px 8px; cursor: pointer;
  border: 1px solid #e3e9f1; border-radius: 8px; background: #f9fbfe; text-align: left;
}
.v2-cold-btn b { font-size: 12px; color: #1f2a44; }
.v2-cold-btn span { font-size: 10.5px; color: #6b7a91; line-height: 1.5; }
.v2-cold-btn:hover { border-color: var(--kg, #0d9488); background: #f1faf8; }
.v2-left, .v2-right {
  background: #fff; overflow-y: auto; overflow-x: hidden; min-height: 0;
  scrollbar-width: thin; scrollbar-color: #d9e1ec transparent;
}
.v2-left { border-right: 1px solid var(--line) }
.v2-right { border-left: 1px solid var(--line); display: flex; flex-direction: column }
.v2-left::-webkit-scrollbar, .v2-right::-webkit-scrollbar { width: 4px }
.v2-left::-webkit-scrollbar-thumb, .v2-right::-webkit-scrollbar-thumb { background: #d9e1ec; border-radius: 2px }
.v2-panel-title {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  padding: 9px 12px 6px; font-size: 11px; font-weight: 600; color: #64748b;
  letter-spacing: .2px; text-transform: uppercase;
}
.v2-panel-title.border { border-top: 1px solid var(--line); margin-top: 2px }
.v2-link { font-size: 11px; color: var(--kg); cursor: pointer }
.v2-empty-sm { font-size: 11px; color: var(--faint); padding: 8px 12px; line-height: 1.5 }

/* 左栏资产 */
.v2-assets { padding: 0 8px }
.v2-asset {
  display: flex; align-items: center; gap: 7px; padding: 7px 8px; border-radius: 6px;
  cursor: pointer; font-size: 11.5px; transition: .14s;
}
.v2-asset:hover { background: #f7fafe }
.v2-asset.on { background: var(--kg-soft) }
.v2-db {
  flex-shrink: 0; font-size: 9px; font-weight: 700; color: var(--kg); background: var(--kg-soft);
  border-radius: 4px; padding: 3px 4px; letter-spacing: .3px;
}
.v2-db.neo { color: #7c3aed; background: #f0ebff }
.v2-asset-main { flex: 1; min-width: 0 }
.v2-asset-t { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.v2-asset-s { font-size: 10px; color: var(--faint); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.v2-drawer-row { display: flex; align-items: center; gap: 8px; padding: 6px 12px; cursor: pointer }
.v2-drawer-row:hover { background: #f7fafe }
.v2-drawer-row b { font-size: 11.5px; display: block }
.v2-drawer-row small { font-size: 10px; color: var(--faint); display: block; margin-top: 1px }
.v2-mini-tag {
  display: inline-flex; align-items: center; font-size: 9.5px; font-weight: 600;
  padding: 2px 6px; border-radius: 4px; background: #f1f5f9; color: #64748b; white-space: nowrap; flex-shrink: 0;
}
.v2-mini-tag.accent { background: var(--kg-soft); color: var(--kg-dark) }
.v2-mini-tag.green { background: #e8f7f1; color: #059669 }
.v2-mini-tag.gray { background: #f1f5f9; color: #64748b }
.v2-mini-tag.risk-low { background: #e8f7f1; color: #059669 }
.v2-mini-tag.risk-medium { background: #fff7ed; color: #c2410c }
.v2-mini-tag.risk-high { background: #fdecee; color: #b91c1c }

/* 场景列表 */
.v2-scenes { padding: 0 8px; max-height: 120px; overflow-y: auto }
.v2-scene { display: flex; align-items: center; gap: 6px; padding: 6px 8px; border-radius: 6px; cursor: pointer; font-size: 11.5px }
.v2-scene:hover { background: #f7fafe }
.v2-scene-ico { width: 17px; height: 17px; border-radius: 4px; background: #fff7ed; color: #e0671b; font-size: 9px; font-weight: 700; display: flex; align-items: center; justify-content: center }
.v2-scene-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.v2-x { width: 18px; height: 18px; border-radius: 4px; color: var(--faint); font-size: 15px; line-height: 1; flex-shrink: 0 }
.v2-x:hover { background: #fdecee; color: #dc4a63 }

/* 图例 / 关系 / 布局 */
.v2-legend-row { display: flex; align-items: center; gap: 8px; padding: 5px 12px; font-size: 11.5px; cursor: pointer }
.v2-legend-row:hover { background: #f7fafe }
.v2-legend-row.off { opacity: .38 }
.v2-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0 }
.v2-legend-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.v2-n { color: var(--faint); font-variant-numeric: tabular-nums }
.v2-rel-wrap { display: flex; flex-wrap: wrap; gap: 5px; padding: 2px 12px 8px }
.v2-chip { font-size: 10.5px; padding: 3px 7px; border: 1px solid var(--line); border-radius: 10px; cursor: pointer; color: #64748b }
.v2-chip:hover { color: var(--kg); border-color: var(--kg) }
.v2-chip.on { color: #fff; background: var(--kg); border-color: var(--kg) }
.v2-chip.on b { color: rgba(255,255,255,.8) }
.v2-chip b { color: var(--faint); font-weight: 500; margin-left: 2px }
.v2-layouts { padding: 0 8px 8px }
.v2-layout { display: flex; align-items: center; gap: 8px; padding: 6px 8px; font-size: 11.5px; border-radius: 6px; cursor: pointer }
.v2-layout:hover { background: #f7fafe }
.v2-layout.on { background: var(--kg-soft); color: var(--kg-dark); font-weight: 600 }
.v2-layout-ico { width: 16px; text-align: center; color: var(--kg) }
.v2-note { margin: 4px 10px 14px; padding: 8px 10px; background: #f7fafe; border-radius: 6px; font-size: 10.5px; color: #64748b; line-height: 1.6 }
.v2-note b { color: var(--ink) }
.v2-edit-btns { display: flex; gap: 6px; padding: 0 12px 4px }

/* 中栏画布 */
.v2-center { min-width: 0; min-height: 0; display: flex; background: #fbfcfe }
.v2-stage { position: relative; flex: 1; min-width: 0; min-height: 0; overflow: hidden }
.v2-stage-toolbar {
  position: absolute; top: 10px; left: 12px; right: 12px; z-index: 5;
  display: flex; align-items: center; gap: 10px; pointer-events: none;
}
.v2-float {
  pointer-events: auto; display: flex; align-items: center; gap: 7px;
  background: rgba(255, 255, 255, .96); border: 1px solid var(--line); border-radius: 8px;
  box-shadow: var(--shadow); padding: 5px 9px; font-size: 11.5px;
}
.v2-float.gap { gap: 4px }
.v2-float b { font-size: 12px }
.v2-icon {
  width: 24px; height: 24px; border-radius: 5px; border: 1px solid var(--line);
  background: #fff; color: var(--ink); font-size: 14px; line-height: 1;
}
.v2-icon:hover { background: #f1f5f9 }
.v2-zoomval { min-width: 36px; text-align: center; font-size: 11px; font-variant-numeric: tabular-nums }
.v2-map { width: 100%; height: 100%; display: block; cursor: grab }
.v2-map:active { cursor: grabbing }
.v2-edge { stroke: #c3cddd; stroke-width: 1.3; transition: opacity .15s, stroke .15s; cursor: pointer }
.v2-edge.hot { stroke: var(--kg); stroke-width: 2.4 }
.v2-edge.path { stroke: #e0671b; stroke-width: 3 }
.v2-edge.dim { opacity: .12 }
.v2-elabel { font-size: 9.5px; fill: #7b8aa0; pointer-events: none; opacity: 0; transition: opacity .15s }
.v2-elabel.show { opacity: 1 }
.v2-node { cursor: pointer }
.v2-node circle { stroke-width: 2; transition: opacity .15s }
.v2-node text { font-size: 11px; fill: #26334a; font-weight: 600; paint-order: stroke; stroke: #fff; stroke-width: 3px; stroke-linejoin: round; pointer-events: none }
.v2-node.dim { opacity: .22 }
.v2-node.sel circle { stroke: #16223a; stroke-width: 3 }
.v2-node.path circle { stroke: #e0671b; stroke-width: 3 }
.v2-node.aihit circle { stroke: #7c3aed; stroke-width: 3; stroke-dasharray: 4 2 }
.v2-minimap {
  position: absolute; right: 12px; bottom: 12px; width: 150px; height: 102px; z-index: 5;
  background: rgba(255, 255, 255, .96); border: 1px solid var(--line); border-radius: 8px;
  box-shadow: var(--shadow); padding: 5px;
}
.v2-mini-title { font-size: 9px; color: var(--faint); margin-bottom: 2px }
.v2-minimap svg { width: 100%; height: 76px; display: block }
.v2-mini-svg { cursor: crosshair }
.v2-overlay-note {
  position: absolute; left: 12px; bottom: 12px; z-index: 4; max-width: 460px;
  background: rgba(255, 255, 255, .94); border: 1px solid var(--line); border-radius: 6px;
  padding: 6px 9px; font-size: 10.5px; color: #64748b; line-height: 1.5;
}
.v2-overlay-note b { color: var(--ink) }
.v2-loading, .v2-stage-empty {
  position: absolute; inset: 0; z-index: 8; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 8px; background: rgba(251, 252, 254, .86);
  font-size: 13px; color: #64748b;
}
.v2-stage-empty small { font-size: 11px; color: var(--faint) }
.v2-empty-mark {
  width: 56px; height: 56px; border-radius: 16px; background: var(--kg-soft); color: var(--kg);
  display: flex; align-items: center; justify-content: center; font-size: 28px; font-weight: 700;
}
.v2-spinner { width: 18px; height: 18px; border: 2px solid var(--kg-soft); border-top-color: var(--kg); border-radius: 50%; animation: v2-spin .8s linear infinite }
@keyframes v2-spin { to { transform: rotate(360deg) } }

/* 表格视图 */
.v2-table-wrap { width: 100%; height: 100%; overflow: auto; background: #fff }
.v2-table { width: 100%; border-collapse: collapse; font-size: 12px }
.v2-table th { position: sticky; top: 0; background: #f7fafe; text-align: left; padding: 9px 12px; color: #64748b; font-weight: 500; border-bottom: 1px solid var(--line); white-space: nowrap }
.v2-table td { padding: 9px 12px; border-bottom: 1px solid var(--line2); white-space: nowrap }
.v2-table tbody tr { cursor: pointer }
.v2-table tbody tr:hover { background: #f7fafe }
.v2-table tbody tr.on { background: var(--kg-soft) }

/* 右栏 Inspector */
.v2-inspector { padding: 0 12px 12px; overflow-y: auto; max-height: 52%; min-height: 180px }
.v2-insp-head { display: flex; align-items: center; gap: 7px; margin-bottom: 10px }
.v2-insp-head b { font-size: 14px; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.v2-kv { display: grid; grid-template-columns: 92px 1fr; gap: 0; font-size: 11px; border: 1px solid var(--line2); border-radius: 6px; overflow: hidden }
.v2-kv > div { display: contents }
.v2-kv span { padding: 5px 8px; border-bottom: 1px solid var(--line2); word-break: break-all }
.v2-kv span:nth-child(odd) { background: #f7fafe; color: #64748b }
.v2-sub-title { font-size: 11px; font-weight: 600; color: #475569; margin: 12px 0 6px }
.v2-rel { display: flex; align-items: center; gap: 6px; padding: 5px 2px; border-bottom: 1px dashed var(--line2); font-size: 11px; cursor: pointer }
.v2-rel:hover { color: var(--kg) }
.v2-arrow { color: var(--faint); width: 10px }
.v2-grow { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.v2-btn-row { display: flex; gap: 6px; margin-top: 12px }
.v2-notice { margin-top: 10px; padding: 8px 10px; background: #fff7ed; border-radius: 6px; font-size: 10.5px; line-height: 1.6; color: #9a3412 }
.v2-notice b { color: #7c2d12 }

/* 查询结果 */
.v2-query-result { padding: 10px 12px; overflow-y: auto; flex: 1; min-height: 0 }
.v2-qmeta { display: flex; align-items: center; gap: 8px; margin-bottom: 8px }
.v2-qtable-wrap { overflow: auto; max-height: 220px; border: 1px solid var(--line2); border-radius: 6px }
.v2-qtable { width: 100%; border-collapse: collapse; font-size: 10.5px }
.v2-qtable th { text-align: left; padding: 5px 7px; background: #f7fafe; color: #64748b; border-bottom: 1px solid var(--line); white-space: nowrap }
.v2-qtable td { padding: 5px 7px; border-bottom: 1px solid var(--line2); white-space: nowrap; max-width: 180px; overflow: hidden; text-overflow: ellipsis }
.v2-qnote { margin-top: 7px; font-size: 10px; color: var(--faint); line-height: 1.5 }
.v2-code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 10.5px; line-height: 1.7; color: #64748b; background: #f7fafe; border-radius: 6px; padding: 10px; white-space: pre-wrap }

/* 查询模式切换（AI / SQL） */
.v2-qmode { display: inline-flex; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; background: #fff }
.v2-qmode button {
  border: 0; background: transparent; padding: 0 10px; height: 26px;
  font-size: 11px; font-weight: 600; color: var(--faint); cursor: pointer;
}
.v2-qmode button + button { border-left: 1px solid var(--line) }
.v2-qmode button.on { background: var(--kg-dark); color: #fff }

/* AI / RAG 命中卡片 */
.v2-ai-hits { display: flex; flex-direction: column; gap: 8px }
.v2-ai-hit {
  border: 1px solid var(--line2); border-left: 3px solid var(--kg-dark);
  border-radius: 6px; padding: 8px 10px; background: #fff;
}
.v2-ai-hit:hover { background: #f7fafe }
.v2-ai-hit.locatable { cursor: pointer }
.v2-ai-hit.locatable:hover { border-color: var(--kg); background: #f0faf8 }
.v2-ai-hit-head { display: flex; align-items: center; gap: 6px; margin-bottom: 5px }
.v2-ai-hit-head b { font-size: 12px; color: var(--kg-dark) }
.v2-ai-hit-body {
  margin: 0; font-family: ui-monospace, Menlo, Consolas, monospace;
  font-size: 10.5px; line-height: 1.65; color: #475569;
  white-space: pre-wrap; word-break: break-word; max-height: 160px; overflow: auto;
}

/* 命令执行面板 */
.v2-cmd-panel { padding: 10px 12px; overflow-y: auto; flex: 1; min-height: 0 }
.v2-cmd-tip {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  padding: 7px 9px; margin-bottom: 10px; background: #f7fafe; border-radius: 6px;
  font-size: 10.5px; color: #64748b; line-height: 1.5;
}
.v2-cmd-tip b { color: var(--kg-dark) }
.v2-audit { margin: 0 0 10px; max-height: 130px; overflow: auto; color: #475569 }
.v2-cmd-label { display: block; font-size: 11px; font-weight: 600; color: #475569; margin-bottom: 5px }
.v2-cmd-area {
  width: 100%; min-height: 72px; border: 1px solid var(--line); border-radius: 6px;
  padding: 8px 10px; font-family: ui-monospace, Menlo, Consolas, monospace;
  font-size: 11px; line-height: 1.6; color: var(--ink); outline: none; resize: vertical; background: #fff;
}
.v2-cmd-area:focus { border-color: var(--kg); box-shadow: 0 0 0 3px var(--kg-soft) }
.v2-cmd-sep { height: 1px; background: var(--line); margin: 12px 0 }
.v2-ai-examples { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 7px }
.v2-preview { margin-top: 10px; border: 1px solid #c9e7e0; border-radius: 7px; padding: 9px; background: #fbfefd }
.v2-preview-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap }
.v2-preview-head b { font-size: 11.5px; color: var(--kg-dark) }
.v2-preview-desc { font-size: 11px; color: #475569; margin: 7px 0; line-height: 1.5 }
.v2-preview .v2-code { max-height: 150px; overflow: auto }
.v2-cmd-result { margin-top: 10px; padding-top: 9px; border-top: 1px dashed var(--line) }

/* 状态栏 */
.v2-status {
  display: flex; align-items: center; gap: 16px; flex-shrink: 0;
  height: 30px; padding: 0 14px; background: #fff; border-top: 1px solid var(--line);
  font-size: 10.5px; color: #64748b;
}
.v2-status b { color: var(--ink); font-weight: 600 }
.v2-online { display: inline-flex; align-items: center; gap: 5px }
.v2-online i { width: 6px; height: 6px; border-radius: 50%; background: #16a34a }

/* toast / 弹窗 */
.v2-toast {
  position: absolute; top: 116px; left: 50%; transform: translateX(-50%); z-index: 60;
  max-width: 70%; padding: 8px 16px; border-radius: 8px; background: rgba(15, 23, 42, .9);
  color: #fff; font-size: 12px; box-shadow: var(--shadow); text-align: center;
}
.v2-fade-enter-active, .v2-fade-leave-active { transition: opacity .2s }
.v2-fade-enter-from, .v2-fade-leave-to { opacity: 0 }
.v2-mask { position: absolute; inset: 0; z-index: 80; background: rgba(15, 23, 42, .4); display: flex; align-items: center; justify-content: center; padding: 24px }
.v2-modal { width: 100%; max-width: 440px; background: #fff; border-radius: 12px; box-shadow: var(--shadow); display: flex; flex-direction: column }
.v2-modal-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 18px 0 }
.v2-modal-head b { font-size: 15px }
.v2-modal-body { padding: 14px 18px; display: flex; flex-direction: column; gap: 7px }
.v2-modal-body label { font-size: 11.5px; color: #64748b; margin-top: 4px }
.v2-modal-foot { display: flex; justify-content: flex-end; gap: 8px; padding: 12px 18px 16px; border-top: 1px solid var(--line2) }
.v2-modal.import { max-width: 720px; max-height: 86vh }
.v2-modal.import .v2-modal-body { overflow: auto }
.v2-import-pick { display: flex; align-items: center; gap: 8px; flex-wrap: wrap }
.v2-import-pick input[type=file] { flex: 1 1 220px; font-size: 11.5px }
.v2-import-note { font-size: 11.5px; color: #475569; background: #f8fafc; border: 1px solid var(--line2); border-radius: 6px; padding: 7px 9px; line-height: 1.6 }
.v2-import-note.err { color: #b91c1c; background: #fef2f2; border-color: #fecaca }
.v2-import-sum { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 11.5px }
.v2-import-check { display: flex; align-items: center; gap: 5px; color: #64748b }
.v2-import-table-wrap { max-height: 220px; overflow: auto; border: 1px solid var(--line2); border-radius: 6px }
.v2-import-table { width: 100%; border-collapse: collapse; font-size: 11px }
.v2-import-table th, .v2-import-table td { text-align: left; padding: 5px 8px; border-bottom: 1px solid var(--line2) }
.v2-import-table th { position: sticky; top: 0; background: #f8fafc; font-weight: 600; color: #64748b }
.v2-import-table td.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; word-break: break-all }
.v2-import-errs { margin-top: 5px; color: #b91c1c; font-size: 11px; line-height: 1.6 }

/* 实体类模型视图（TBox） */
.v2-model-wrap { position: relative; width: 100%; height: 100%; overflow: hidden; display: flex; flex-direction: column; background: #fbfcfe }
.v2-model-bar, .v2-browser-bar { display: flex; align-items: center; gap: 8px; padding: 10px 14px; background: #fff; border-bottom: 1px solid var(--line); flex-shrink: 0 }
.v2-model-title { display: flex; align-items: center; gap: 8px; font-size: 12.5px }
.v2-model-title b { font-size: 13px }
.v2-model-grid { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 250px }
.v2-model-tree { overflow-y: auto; padding: 12px 14px 24px; scrollbar-width: thin }
.v2-model-side { border-left: 1px solid var(--line); background: #fff; overflow-y: auto; padding-bottom: 14px }
.v2-ent-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; margin-bottom: 10px; box-shadow: 0 1px 4px rgba(15, 23, 42, .04); overflow: hidden }
.v2-ent-head { display: flex; align-items: center; gap: 7px; padding: 8px 10px; background: #f7fafe; border-bottom: 1px solid var(--line2); font-size: 11.5px }
.v2-ent-head b { font-size: 12px }
.v2-ent-caret { width: 16px; height: 16px; border: 1px solid var(--line); border-radius: 4px; background: #fff; color: var(--kg); font-size: 10px; line-height: 1 }
.v2-ent-caret.ph { border: none; background: transparent; color: var(--faint) }
.v2-ent-body { padding: 8px 10px 10px }
.v2-ent-foot { display: flex; align-items: center; gap: 8px; margin-top: 8px; font-size: 10.5px }
.v2-prop-table { width: 100%; border-collapse: collapse; font-size: 10.5px; border: 1px solid var(--line2); border-radius: 6px; overflow: hidden }
.v2-prop-table th { text-align: left; padding: 5px 8px; background: #f7fafe; color: #64748b; border-bottom: 1px solid var(--line2) }
.v2-prop-table td { padding: 5px 8px; border-bottom: 1px solid var(--line2); color: #475569 }
.v2-prop-table tr:last-child td { border-bottom: none }
.v2-dist { padding: 4px 12px 8px }
.v2-dist-row { display: flex; align-items: center; gap: 6px; font-size: 10.5px; margin: 6px 0 }
.v2-dist-name { width: 88px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #475569 }
.v2-dist-bar { flex: 1; height: 6px; background: #f1f5f9; border-radius: 3px; overflow: hidden }
.v2-dist-bar i { display: block; height: 100%; background: var(--kg); border-radius: 3px }
.v2-dist-row b { width: 24px; text-align: right; color: var(--ink) }
.v2-model-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding: 6px 12px }
.v2-model-stats > div { background: #f7fafe; border-radius: 6px; padding: 7px 9px; font-size: 10.5px; color: #64748b }
.v2-model-stats b { display: block; font-size: 15px; color: var(--kg-dark); margin-top: 2px }
.v2-model-stats b.warn { color: #dc4a63 }
.v2-model-side .v2-notice { margin: 8px 12px }

/* 数据节点关系浏览器（ABox） */
.v2-browser { position: relative; width: 100%; height: 100%; overflow: hidden; display: flex; flex-direction: column; background: #fff }
.v2-browser-filters { display: flex; align-items: center; gap: 8px; padding: 8px 14px; border-bottom: 1px solid var(--line2); flex-shrink: 0 }
.v2-browser-q { max-width: 280px }
.v2-browser-tabs { display: flex; align-items: center; gap: 8px; padding: 7px 14px; border-bottom: 1px solid var(--line); flex-shrink: 0 }
.v2-browser-tabs > button:first-child, .v2-browser-tabs > button:nth-child(2) { height: 28px; padding: 0 12px; border: 1px solid var(--line); background: #fff; font-size: 11.5px; color: #64748b; border-radius: 6px 6px 0 0 }
.v2-browser-tabs > button.on { background: var(--kg); border-color: var(--kg); color: #fff; font-weight: 600 }
.v2-browser-tabs b { font-weight: 500; opacity: .8 }
.v2-select.xs { height: 24px; font-size: 11px; padding: 0 4px; max-width: 64px }
.v2-browser-table-wrap { flex: 1; min-height: 0; overflow: auto }
.v2-prop-cell { max-width: 300px; overflow: hidden; text-overflow: ellipsis; color: #64748b; font-size: 11px }
.v2-triple { display: inline-flex; align-items: center; gap: 6px }
.v2-triple em { font-style: normal; color: var(--kg); font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 11px }
/* 法规语义层视图（法规图谱） */
.v2-legal { position: relative; width: 100%; height: 100%; overflow: auto; display: flex; flex-direction: column; background: #fbfcfe }
.v2-legal-head { display: flex; align-items: center; gap: 8px; padding: 10px 14px; background: #fff; border-bottom: 1px solid var(--line); flex-shrink: 0 }
.v2-legal-quick { display: flex; align-items: center; gap: 8px; padding: 9px 14px; border-bottom: 1px solid var(--line2); flex-shrink: 0; flex-wrap: wrap }
.v2-legal-graph-btn {
  display: flex; flex-direction: column; align-items: flex-start; gap: 2px;
  padding: 6px 12px; border: 1px solid var(--line); border-radius: 7px; background: #fff; cursor: pointer;
}
.v2-legal-graph-btn:hover { border-color: var(--kg); background: #fbfefd }
.v2-legal-graph-btn.on { border-color: var(--kg); background: var(--kg-soft) }
.v2-legal-graph-btn b { font-size: 12px; color: var(--ink) }
.v2-legal-graph-btn small { font-size: 10px; color: var(--faint) }
.v2-legal-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; padding: 10px 14px; flex-shrink: 0 }
.v2-legal-stats > div { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px }
.v2-legal-stats span { font-size: 10.5px; color: #64748b }
.v2-legal-stats b { display: block; font-size: 18px; color: var(--kg-dark); margin-top: 2px; font-variant-numeric: tabular-nums }
.v2-legal-grid { flex: 1; min-height: 360px; display: grid; grid-template-columns: minmax(260px, 320px) minmax(0, 1fr); gap: 10px; padding: 0 14px 14px }
.v2-legal-panel { display: flex; flex-direction: column; min-height: 0; min-width: 0; background: #fff; border: 1px solid var(--line); border-radius: 8px; overflow: hidden }
.v2-legal-filter { display: flex; align-items: center; gap: 6px; padding: 0 10px 8px; border-bottom: 1px solid var(--line2); flex-shrink: 0; flex-wrap: wrap }
.v2-legal-filter .v2-input { width: 130px; height: 30px }
.v2-legal-filter .v2-select.sm { width: 120px; height: 30px }
.v2-legal-list { flex: 1; min-height: 0; overflow-y: auto; padding: 6px 8px }
.v2-legal-law { display: flex; align-items: flex-start; gap: 7px; padding: 7px 8px; border-radius: 6px; cursor: pointer; font-size: 11.5px }
.v2-legal-law:hover { background: #f7fafe }
.v2-legal-law.on { background: var(--kg-soft) }
.v2-legal-law-main { min-width: 0; flex: 1 }
.v2-legal-law-main b { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 11.5px }
.v2-legal-law-main small { display: block; color: var(--faint); margin-top: 2px; font-size: 10px }
.v2-legal-table-wrap { flex: 1; min-height: 180px; overflow: auto }
.v2-legal-table { width: 100%; border-collapse: collapse; font-size: 11px }
.v2-legal-table th { position: sticky; top: 0; background: #f7fafe; text-align: left; padding: 7px 9px; color: #64748b; font-weight: 500; border-bottom: 1px solid var(--line); white-space: nowrap }
.v2-legal-table td { padding: 7px 9px; border-bottom: 1px solid var(--line2); vertical-align: top }
.v2-legal-content { max-width: 460px; color: #475569; line-height: 1.55; white-space: normal; word-break: break-word }
.v2-legal-elements { max-height: 180px; overflow: auto; border-top: 1px solid var(--line) }
</style>
