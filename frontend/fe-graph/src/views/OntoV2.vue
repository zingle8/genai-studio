<template>
  <div class="ov2">
    <!-- ==================== 顶栏 ==================== -->
    <header class="ov2-top">
      <div class="ov2-brand">
        <span class="ov2-logo">O</span>
        <div>
          <div class="ov2-title">OntoForge · 智能本体工作台 <span class="ov2-new">Onto-1</span></div>
          <div class="ov2-sub">实体类 / 属性 / 关系 / 约束 / 规则 / 事件 / 个体 / 时间 / 版本 · OWL 2 + SWRL</div>
        </div>
      </div>
      <div class="ov2-top-tools">
        <span class="ov2-chip ov2-chip-orange"><i class="ov2-dot" :style="{background: currentSpace.color || '#ea580c'}"></i>{{ currentSpace.name }}</span>
        <span class="ov2-chip">OWL 2 DL</span>
        <span class="ov2-label">推理机</span>
        <select class="ov2-select" v-model="reasoner" @change="onReasonerChange" title="切换推理机">
          <option v-for="r in reasoners" :key="r" :value="r">{{ r }}</option>
        </select>
        <button class="ov2-btn" :class="{'ov2-btn-primary': editMode}" @click="toggleEditMode" title="开启后可新增/编辑/删除组成要素与阶段定义">
          ✎ {{ editMode ? '编辑模式：开' : '编辑模式' }}
        </button>
        <button class="ov2-btn" :disabled="!oid || loading" @click="runConsistency">一致性校验</button>
        <AiContextBar kind="onto" />
      </div>
      <div class="ov2-top-actions">
        <span class="ov2-chip" :class="env === 'staging' ? 'ov2-chip-orange' : 'ov2-chip-green'" @click="toggleEnv" title="点击切换环境">
          {{ env === 'staging' ? '测试环境' : '生产环境' }}
        </span>
        <button class="ov2-btn" :disabled="!oid || loading" @click="commitVersion">提交版本</button>
        <button class="ov2-btn ov2-btn-primary" :disabled="!oid || loading" @click="releaseVersion">发布</button>
      </div>
    </header>

    <!-- ==================== 上下文栏 ==================== -->
    <div class="ov2-context">
      <span class="ov2-ctx-title">当前上下文</span>
      <span class="ov2-ctx-item">空间
        <select class="ov2-select ov2-select-sm" :value="ctxSpace" @change="onSpaceChange">
          <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
        </select>
      </span>
      <span class="ov2-ctx-item">本体
        <select class="ov2-select ov2-select-sm" :value="oid" @change="onOntoChange">
          <option :value="0">— 请选择 —</option>
          <option v-for="o in filteredOntos" :key="o.id" :value="o.id">{{ o.name }} · {{ o.version || 'v1' }}</option>
        </select>
      </span>
      <span class="ov2-ctx-item">命名空间 <b class="ov2-mono">{{ cur?.namespace || '—' }}</b></span>
      <span class="ov2-ctx-item">格式 <b>OWL 2 DL / TTL</b></span>
      <span class="ov2-sp"></span>
      <input class="ov2-input ov2-input-sm" v-model="ontoQuery" placeholder="服务端过滤类/关系" @keydown.enter="reloadOntoWindow" />
      <button class="ov2-btn ov2-btn-sm" :disabled="!oid || loading" @click="reloadOntoWindow">筛选</button>
      <span class="ov2-hint">已载入 {{ full.classes.length }}/{{ ontoTotals.classes }} 类 · {{ full.rels.length }}/{{ ontoTotals.rels }} 关系</span>
      <button v-if="ontoHasMore" class="ov2-btn ov2-btn-sm" :disabled="loading" @click="loadMoreOnto">加载更多</button>
      <span class="ov2-hint">TBox 定义模式 · 过滤器只改可见集合</span>
      <button class="ov2-btn ov2-btn-sm" :title="leftCollapsed ? '展开左栏' : '收起左栏'" @click="togglePanel('left')">{{ leftCollapsed ? '»' : '«' }}</button>
      <button class="ov2-btn ov2-btn-sm" :title="rightCollapsed ? '展开右栏' : '收起右栏'" @click="togglePanel('right')">{{ rightCollapsed ? '«' : '»' }}</button>
    </div>

    <!-- ==================== 生命周期 / 治理工具栏 ==================== -->
    <div class="ov2-context ov2-mgmt">
      <span class="ov2-ctx-title">生命周期 / 治理</span>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading" @click="openMgmt('space')">＋ 空间</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !spaces.length" @click="deleteSpace">删除空间</button>
      <span class="ov2-mgmt-sep"></span>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading" @click="openMgmt('ontoCreate')">＋ 本体</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading" @click="openMgmt('ds')">＋ 数据源</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !oid" @click="openMgmt('ontoRename')">重命名本体</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !oid" @click="deleteOnto">删除本体</button>
      <span class="ov2-mgmt-sep"></span>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !oid" @click="openMgmt('ioImport')">导入 TTL/YAML</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !oid" @click="openMgmt('ioExport')">导出 TTL/YAML</button>
      <span class="ov2-mgmt-sep"></span>
      <button class="ov2-btn ov2-btn-sm" :disabled="!oid" @click="loadAudit">审计日志</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !oid" @click="openGovernance('owl')">OWL 检查</button>
      <button class="ov2-btn ov2-btn-sm" :disabled="loading || !oid" @click="openGovernance('foundry')">Foundry 元模型</button>
      <span class="ov2-sp"></span>
      <span class="ov2-hint">后端接口已就绪 · 新版直接操作</span>
    </div>

    <!-- ==================== 三栏主体 ==================== -->
    <div class="ov2-body" :class="{ 'hide-left': leftCollapsed, 'hide-right': rightCollapsed }">
      <!-- ---------- 左栏 ---------- -->
      <aside class="ov2-left">
        <div class="ov2-sec">当前空间 · 本体名称</div>
        <div class="ov2-assets">
          <div v-if="!filteredOntos.length" class="ov2-empty-sm">该空间暂无本体</div>
          <div v-for="o in filteredOntos" :key="o.id" class="ov2-asset" :class="{on: oid === o.id}" @click="selectOnto(o)">
            <i class="ov2-dot" :style="{background: currentSpace.color || '#ea580c'}"></i>
            <div class="ov2-asset-main">
              <div class="ov2-asset-t">{{ o.name }}</div>
              <div class="ov2-asset-s">{{ o.version || 'v1' }} · {{ o.class_count || 0 }} 类 / {{ o.rel_count || 0 }} 规则</div>
            </div>
          </div>
        </div>

        <div class="ov2-sec">本体组成要素 · 9 经典 + 2 扩展</div>
        <div class="ov2-mods">
          <div v-for="m in modules" :key="m.key" class="ov2-mod" :class="{on: module === m.key}" @click="switchModule(m.key)">
            <span class="ov2-mod-i">{{ m.n }}</span><span>{{ m.name }}</span>
            <span class="ov2-mod-x">{{ m.group === '扩展' ? 'EXT' : '' }}</span>
          </div>
        </div>

        <div class="ov2-sec ov2-sec-row">元素列表 <span class="ov2-hint">{{ currentModuleName }}</span></div>
        <div class="ov2-sub">
          <!-- 类层次树 -->
          <template v-if="module === 'classes'">
            <div v-if="!classTree.length" class="ov2-empty-sm">暂无类定义</div>
            <div v-for="n in classTree" :key="n.key" class="ov2-tree-node"
                 :class="{on: selected === n.name, inferred: n.inferred}"
                 :style="{paddingLeft: (6 + n.depth * 13) + 'px'}" @click="selected = n.name">
              <span class="ov2-tree-arrow">{{ n.children?.length ? '▾' : '·' }}</span>{{ n.name }}
              <span v-if="n.inferred" class="ov2-tag">inferred</span>
            </div>
            <div class="ov2-notice" style="margin:6px 4px">
              <template v-if="inferred">推理机已推导出 <b>{{ reasonResult?.inferred?.length || 0 }}</b> 条隐含子类关系（紫色斜体）。过滤只改变可见节点，不改变公理数量。</template>
              <template v-else>当前显示 <b>asserted（显式声明）</b> 层级。运行推理后可切换 inferred 视图。</template>
            </div>
          </template>

          <!-- 属性 / 关系 -->
          <template v-else-if="module === 'props' || module === 'relations'">
            <div v-if="!leftProps.length" class="ov2-empty-sm">暂无属性 / 关系定义</div>
            <div v-for="p in leftProps" :key="p.name" class="ov2-list-item" :class="{on: selected === p.name}" @click="selected = p.name">
              <div><div class="ov2-mono ov2-li-t">{{ p.name }}</div><div class="ov2-li-s">{{ p.domain }} → {{ p.range }}</div></div>
            </div>
          </template>

          <!-- 规则 -->
          <template v-else-if="module === 'rules'">
            <div v-if="!rules.length" class="ov2-empty-sm">暂无 SWRL 规则</div>
            <div v-for="r in rules" :key="r.id" class="ov2-list-item" :class="{on: selected === r.rule_code}" @click="selected = r.rule_code">
              <div><div class="ov2-mono ov2-li-t">{{ (r.rule_code || 'r' + r.id).toUpperCase() }} · {{ r.priority }}</div>
                <div class="ov2-li-s">{{ r.enabled ? '已启用 · 命中 ' + (r.hits || 0) : '已停用' }}</div></div>
              <i class="ov2-dot" :style="{background: r.enabled ? '#16a34a' : '#cbd5e3'}"></i>
            </div>
          </template>

          <!-- 事件 -->
          <template v-else-if="module === 'events'">
            <div v-if="!events.length" class="ov2-empty-sm">暂无事件流</div>
            <div v-for="e in events" :key="e.id" class="ov2-list-item" :class="{on: selectedEvent === e.event_code}" @click="selectedEvent = e.event_code">
              <div><div class="ov2-mono ov2-li-t">{{ e.name }}</div><div class="ov2-li-s">{{ e.occurred_at }} · {{ e.kind }}</div></div>
            </div>
          </template>

          <!-- 版本 -->
          <template v-else-if="module === 'versions'">
            <div v-if="!versions.length" class="ov2-empty-sm">暂无版本</div>
            <div v-for="v in versions" :key="v.id" class="ov2-list-item" :class="{on: selectedVersion === versionKey(v)}" @click="pickVersion(v)">
              <div><div class="ov2-mono ov2-li-t">{{ versionLabel(v) }}{{ v.state === '已发布' ? ' · 当前' : '' }}</div>
                <div class="ov2-li-s">{{ v.env || '—' }} · {{ v.state || '—' }}</div></div>
            </div>
          </template>

          <!-- 时间 -->
          <template v-else-if="module === 'time'">
            <div v-for="n in timeline" :key="n.id" class="ov2-list-item" @click="selected = n.owner">
              <div><div class="ov2-li-t">{{ n.owner }}</div><div class="ov2-li-s ov2-mono">{{ n.ttype }} · {{ n.rel }}</div></div>
            </div>
          </template>

          <!-- 个体 -->
          <template v-else-if="module === 'individuals'">
            <div v-for="n in individuals" :key="n.id" class="ov2-list-item" @click="selected = n.iri">
              <div><div class="ov2-mono ov2-li-t">{{ n.iri }}</div><div class="ov2-li-s">owl:NamedIndividual · {{ n.type_name }}</div></div>
            </div>
          </template>

          <!-- 公理 -->
          <template v-else-if="module === 'axioms'">
            <div v-for="(a, i) in axioms" :key="i" class="ov2-axiom">
              <span class="ov2-axiom-tag">{{ a[0] }}</span><span class="ov2-mono">{{ a[1] }}</span>
            </div>
          </template>

          <!-- 函数 / 约束 -->
          <template v-else>
            <div v-for="p in leftProps" :key="p.name" class="ov2-list-item" :class="{on: selected === p.name}" @click="selected = p.name">
              <div><div class="ov2-li-t">{{ p.name }}</div><div class="ov2-li-s">{{ p.domain }} · {{ p.range }}</div></div>
            </div>
          </template>
        </div>

        <div class="ov2-notice ov2-left-note ov2-left-note-sm" title="TBox / ABox：本体定义模式，不存实例。真实实体在知识图谱层，「个体」页签仅用于实例检测。"><b>TBox / ABox</b>：本体定义模式，不存实例；真实实体在知识图谱层，「个体」页仅用于实例检测。</div>
      </aside>

      <!-- ---------- 中栏 ---------- -->
      <main class="ov2-main">
        <div class="ov2-flow">
          <template v-for="(p, i) in process" :key="i">
            <button class="ov2-step" :class="{on: step === i, done: step > i, gateok: stages[i]?.gate?.passed}" :title="p.desc" @click="focusStage(i)">
              <span class="ov2-step-n">{{ i + 1 }}</span>{{ p.name }}
              <span v-if="stages[i]?.status?.includes('AI 已装配')" class="ov2-step-ai">AI</span>
              <span v-if="stages[i]?.gate" class="ov2-step-gate" :class="stages[i].gate.passed ? 'ok' : 'no'">{{ stages[i].gate.passed ? '✓' : '!' }}</span>
            </button>
            <span v-if="i < process.length - 1" class="ov2-arrow">→</span>
          </template>
        </div>

        <div class="ov2-viewswitch">
          <button class="ov2-btn ov2-btn-sm" :class="{primary: workView === 'stage'}" @click="workView = 'stage'">建模工作台</button>
          <button class="ov2-btn ov2-btn-sm" :class="{primary: workView === 'browse'}" @click="openBrowseView">要素检索</button>
          <button class="ov2-btn ov2-btn-sm" :class="{primary: workView === 'data'}" @click="openDataView">数据关系</button>
          <span class="ov2-sp"></span>
          <span class="ov2-hint">{{ workView === 'data' ? 'TBox ↔ ABox 投影 · 真实节点 / 边'
            : (workView === 'browse' ? '跨模块组成要素过滤 + AI 自然语言检索'
              : `阶段 ${step + 1}/7 · 门禁已通过 ${gatePassedCount}/7 · 阶段定义与组成要素`) }}</span>
        </div>

        <template v-if="workView === 'stage'">
        <!-- ===== PROCESS 阶段定义与交付工作区 ===== -->
        <div v-if="cur" class="ov2-stage-work" :class="{collapsed: stageWorkCollapsed}">
          <div class="ov2-row ov2-mb">
            <b>阶段 {{ step + 1 }}：{{ currentStage.name || process[step]?.name }} · 定义与交付</b>
            <span v-if="aiStageResults[STAGE_KEYS[step]]" class="ov2-chip ov2-chip-orange">AI 已分析</span>
            <span class="ov2-sp"></span>
            <button class="ov2-btn ov2-btn-sm ov2-ai-btn" :disabled="!oid || aiBusy" @click="openAiPanel">✨ AI 分析</button>
            <button v-if="editMode && !stageEditing" class="ov2-btn ov2-btn-sm" @click="editStage">编辑阶段</button>
            <button class="ov2-btn ov2-btn-sm" :title="stageWorkCollapsed ? '展开阶段详情' : '收起阶段详情以腾出画布'" @click="stageWorkCollapsed = !stageWorkCollapsed">
              {{ stageWorkCollapsed ? '展开 ▾' : '收起 ▴' }}
            </button>
          </div>
          <div v-show="!stageWorkCollapsed">
          <template v-if="stageEditing">
            <div class="ov2-field"><label>阶段名称</label><input class="ov2-input" v-model="stageDraft.name" /></div>
            <div class="ov2-field"><label>阶段说明</label><textarea class="ov2-textarea" rows="2" v-model="stageDraft.description"></textarea></div>
            <div class="ov2-field"><label>交付物（每行一项）</label><textarea class="ov2-textarea" rows="2" v-model="stageDraft.deliverables"></textarea></div>
            <div class="ov2-field ov2-mt"><label>状态</label>
              <select class="ov2-select" v-model="stageDraft.status">
                <option>未开始</option><option>进行中</option><option>已完成</option><option>阻塞</option>
              </select>
            </div>
            <div class="ov2-row ov2-mt">
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="saveStage">保存阶段</button>
              <button class="ov2-btn ov2-btn-sm" @click="stageEditing = false">取消</button>
            </div>
          </template>
          <template v-else>
            <div class="ov2-kv">
              <div>阶段目标</div><div>{{ currentStage.description || currentStage.desc || '—' }}</div>
              <div>交付物</div><div>{{ currentStage.deliverables || '—' }}</div>
              <div>状态</div><div><span class="ov2-chip" :class="currentStage.status === '已完成' ? 'ov2-chip-green' : 'ov2-chip-orange'">{{ currentStage.status || '未开始' }}</span></div>
            </div>
          </template>
          <div class="ov2-tipbar" :class="{ open: stageTipOpen }" @click="stageTipOpen = !stageTipOpen" :title="stageTipOpen ? '收起任务提示' : '展开任务提示'">
            <b>本阶段任务提示</b>
            <span class="ov2-tip-text" :class="{ folded: !stageTipOpen }">{{ stageTips[step] }}</span>
            <span class="ov2-tip-arrow">{{ stageTipOpen ? '▴' : '▾' }}</span>
          </div>

          <div class="ov2-stage-workbench">
            <div class="ov2-row ov2-mb">
              <span class="ov2-chip" :class="currentGate.passed ? 'ov2-chip-green' : 'ov2-chip-orange'">门禁 {{ currentGate.passed ? '通过' : '未通过' }}</span>
              <span class="ov2-hint">{{ currentGate.detail || '尚未校验' }}</span>
              <span class="ov2-sp"></span>
              <button class="ov2-btn ov2-btn-sm" :disabled="!oid || loading" @click="runStageGate">校验门禁</button>
              <button v-if="step < 6" class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="!currentGate.passed" @click="advanceStage">进入下一阶段 →</button>
            </div>

            <template v-if="step === 0">
              <div class="ov2-bp">
                <div class="ov2-bp-input">
                  <div class="ov2-panel-h">阶段 1 · AI 架构师入口 <span class="ov2-hint">需求输入 → Blueprint 评审 → 按阶段装配</span></div>
                  <div class="ov2-bp-grid">
                    <div class="ov2-field"><label>行业领域</label>
                      <input class="ov2-input" v-model="bpDraft.industry" placeholder="金融交易 / 医疗健康 / 供应链 / 电商订单" />
                    </div>
                    <div class="ov2-field"><label>生成模式</label>
                      <select class="ov2-select" v-model="bpDraft.mode">
                        <option value="from_scratch">从 0 生成蓝图</option>
                        <option value="incremental">基于当前本体增量演进</option>
                        <option value="reverse">从当前本体反推领域分析</option>
                      </select>
                    </div>
                    <div class="ov2-field"><label>上层本体 / 命名偏好</label>
                      <input class="ov2-input" v-model="bpDraft.upperOntology" placeholder="如 FIBO / 自有词表，可留空" />
                    </div>
                    <div class="ov2-field"><label>生成范围</label>
                      <div class="ov2-row ov2-wrap">
                        <label v-for="s in bpScopeOptions" :key="s.key" class="ov2-cand">
                          <input type="checkbox" :checked="bpDraft.scopes.includes(s.key)" @change="toggleBpScope(s.key)" /> {{ s.label }}
                        </label>
                      </div>
                    </div>
                  </div>
                  <div class="ov2-field ov2-mt"><label>业务想法 / 需求文本</label>
                    <textarea class="ov2-textarea" rows="3" v-model="bpDraft.text"
                      placeholder="例如：做一个跨境结算风控本体，涉及客户、账户、交易、风控规则，目标是可复用上层本体并支持 SHACL 校验……"></textarea>
                  </div>
                  <div class="ov2-field ov2-mt"><label>可选参考：DDL / 图谱 Schema</label>
                    <textarea class="ov2-textarea" rows="2" v-model="bpDraft.refSchema" placeholder="粘贴建表语句或已有图谱 Schema，辅助生成阶段 7 映射"></textarea>
                  </div>
                  <div class="ov2-row ov2-mt">
                    <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="bpBusy || !oid || (!bpDraft.text.trim() && !bpDraft.industry.trim())" @click="generateBlueprint(false)">生成结构化蓝图</button>
                    <button class="ov2-btn ov2-btn-sm" :disabled="bpBusy || !oid" @click="reverseAnalyze">逆向分析当前本体</button>
                    <button class="ov2-btn ov2-btn-sm" :disabled="bpBusy || !oid || (!bpDraft.text.trim() && !bpDraft.industry.trim())" @click="generateBlueprint(true)">接受假设并生成</button>
                    <span class="ov2-hint">{{ bpBusy ? '生成中…' : '顶栏已选模型则由大模型生成，未选择时使用本地规则引擎' }}</span>
                  </div>
                </div>

                <div v-if="blueprint" class="ov2-bp-result">
                  <div class="ov2-row ov2-mb">
                    <span class="ov2-chip" :class="blueprint.precheck?.passed ? 'ov2-chip-green' : 'ov2-chip-orange'">预检{{ blueprint.precheck?.passed ? '通过' : '有冲突' }}</span>
                    <span class="ov2-hint">置信度 {{ blueprint.confidence }} · {{ bpSelectedCount }} 项待装配</span>
                    <span class="ov2-sp"></span>
                    <div class="ov2-bp-tabs">
                      <button v-for="t in bpTabs" :key="t.key" class="ov2-btn ov2-btn-sm" :class="{primary: bpTab === t.key}" @click="bpTab = t.key">{{ t.label }}</button>
                    </div>
                  </div>

                  <div v-if="bpTab === 'overview'" class="ov2-bp-body">
                    <div class="ov2-bp-overview">
                      <div><b>领域边界</b><span>{{ blueprint.overview.boundary }}</span></div>
                      <div><b>建模目标</b><span>{{ (blueprint.overview.goals || []).join('；') }}</span></div>
                      <div><b>角色</b><span>{{ (blueprint.overview.roles || []).join('、') || '—' }}</span></div>
                      <div><b>术语</b><span>{{ (blueprint.overview.terms || []).join('、') || '—' }}</span></div>
                      <div><b>复用上下文</b><span>{{ (blueprint.overview.reusable || []).join('、') || '—' }}</span></div>
                      <div><b>关键假设</b><span>{{ (blueprint.overview.assumptions || []).join('；') }}</span></div>
                      <div><b>风险提示</b><span>{{ (blueprint.overview.risks || []).join('；') }}</span></div>
                    </div>
                    <div v-if="blueprint.overview.gaps?.length" class="ov2-notice ov2-mt" style="border-left-color:#ea580c">
                      <b>缺口诊断</b>：{{ blueprint.overview.gaps.join('；') }}
                    </div>
                  </div>

                  <div v-else class="ov2-bp-body">
                    <div v-for="sec in bpTabSections" :key="sec.key" class="ov2-bp-section">
                      <div class="ov2-panel-h">{{ sec.label }} <span class="ov2-hint">{{ bpSectionItems(sec.key).length }} 项</span></div>
                      <div v-if="!bpSectionItems(sec.key).length" class="ov2-empty-sm">该分组未生成候选条目</div>
                      <label v-for="item in bpSectionItems(sec.key)" :key="item.id || item.name" class="ov2-bp-item">
                        <input type="checkbox" v-model="item.selected" />
                        <input class="ov2-input ov2-bp-name" v-model="item.name" @click.stop />
                        <span class="ov2-hint">{{ bpItemHint(item) }}</span>
                      </label>
                    </div>
                  </div>

                  <div v-if="bpPrecheckText" class="ov2-notice ov2-mt" style="border-left-color:#ea580c">{{ bpPrecheckText }}</div>
                  <div class="ov2-row ov2-mt">
                    <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="assembleBusy || !bpSelectedCount" @click="assembleBlueprint">一键装配到后续流水线</button>
                    <select class="ov2-select ov2-select-sm" v-model="assembleStrategy">
                      <option value="merge">增量合并</option>
                      <option value="upsert">差异补充 Upsert</option>
                      <option value="replace">全量重建 Replace</option>
                    </select>
                    <label class="ov2-cand"><input type="checkbox" v-model="commitBefore" /> 装配前自动快照</label>
                    <span class="ov2-sp"></span>
                    <button class="ov2-btn ov2-btn-sm" :disabled="assembleBusy" @click="saveBlueprintCandidates">仅保存候选到阶段</button>
                  </div>
                  <div v-if="assembleReceipt" class="ov2-notice ov2-mt">
                    <b>装配回执</b>：策略 {{ assembleReceipt.strategy }} · 快照 {{ assembleReceipt.snapshot?.version || '无' }} ·
                    成功 {{ bpCreatedTotal }} 项 · 跳过 {{ bpSkippedTotal }} 项
                    <span v-if="assembleReceipt.errors?.length"> · 失败 {{ assembleReceipt.errors.length }} 项</span>
                  </div>
                </div>
                <div v-else class="ov2-empty-sm ov2-mt">尚未生成蓝图。填写上方信息后点「生成结构化蓝图」，或对存量本体执行逆向分析。</div>
              </div>
            </template>

            <template v-else-if="step === 1">
              <div class="ov2-panel-h">阶段 2 · 数据属性 / 状态迁移 <span class="ov2-hint">{{ propRows.length }} 属性 · {{ stateRows.length }} 迁移</span></div>
              <div class="ov2-row ov2-wrap ov2-mb">
                <input class="ov2-input ov2-input-sm" v-model="propDraft.className" placeholder="所属类" />
                <input class="ov2-input ov2-input-sm" v-model="propDraft.name" placeholder="属性名" />
                <select class="ov2-select ov2-select-sm" v-model="propDraft.dataType">
                  <option value="xsd:string">string</option><option value="xsd:integer">integer</option>
                  <option value="xsd:decimal">decimal</option><option value="xsd:boolean">boolean</option>
                  <option value="xsd:dateTime">dateTime</option><option value="enum">enum</option>
                </select>
                <input class="ov2-input ov2-input-sm" v-model="propDraft.enumValues" placeholder="枚举值（逗号分隔）" />
                <label class="ov2-cand" title="作为生命周期状态字段"><input type="checkbox" v-model="propDraft.isStateField" /> 状态字段</label>
                <button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="addProp">＋ 属性</button>
              </div>
              <div class="ov2-row ov2-wrap ov2-mb">
                <input class="ov2-input ov2-input-sm" v-model="stateDraft.className" placeholder="类" />
                <input class="ov2-input ov2-input-sm" v-model="stateDraft.fromState" placeholder="起始状态" />
                <input class="ov2-input ov2-input-sm" v-model="stateDraft.toState" placeholder="目标状态" />
                <input class="ov2-input ov2-input-sm" v-model="stateDraft.guardExpr" placeholder="守卫条件" />
                <button class="ov2-btn ov2-btn-sm" @click="addState">＋ 状态迁移</button>
                <button class="ov2-btn ov2-btn-sm" :disabled="step !== 1" @click="stageApply">带入状态草案</button>
              </div>
            </template>

            <template v-else-if="step === 2">
              <div class="ov2-panel-h">阶段 3 · 形式化实现 <span class="ov2-hint">TBox ↔ TTL / YAML 双向同步</span></div>
              <div class="ov2-row"><button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="openMgmt('ioExport')">导出并编辑 TTL / YAML</button>
                <button class="ov2-btn ov2-btn-sm" @click="openMgmt('ioImport')">导入源码</button>
                <button class="ov2-btn ov2-btn-sm" @click="openGovernance('owl')">OWL 架构检查</button>
                <span class="ov2-hint">门禁自动校验 TTL 解析 + OWL errors=0</span></div>
            </template>

            <template v-else-if="step === 3">
              <div class="ov2-panel-h">阶段 4 · 事件定义 / ECA <span class="ov2-hint">{{ eventDefRows.length }} 个事件定义</span></div>
              <div class="ov2-row ov2-wrap ov2-mb">
                <input class="ov2-input ov2-input-sm" v-model="eventDefDraft.name" placeholder="事件名，如 OrderSubmitted" />
                <input class="ov2-input ov2-input-sm" v-model="eventDefDraft.className" placeholder="作用类" />
                <select class="ov2-select ov2-select-sm" v-model="eventDefDraft.triggerType">
                  <option>属性变更</option><option>状态迁移</option><option>关系变更</option><option>外部信号</option>
                </select>
                <select class="ov2-select ov2-select-sm" v-model="eventDefDraft.timeSemantics">
                  <option>Instant</option><option>Interval</option>
                </select>
                <input class="ov2-input ov2-input-sm" v-model="eventDefDraft.payload" placeholder='Payload JSON，如 ["amount"]' />
                <button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="addEventDef">＋ 事件定义</button>
              </div>
              <div class="ov2-hint">规则编辑区已支持绑定触发事件、有效时间区间与动作 JSON。</div>
            </template>

            <template v-else>
              <div class="ov2-hint">点击上方步骤会自动聚焦对应模块；门禁通过后可用「进入下一阶段」流转。</div>
            </template>
          </div>
          </div>
        </div>

        <div v-if="initialLoading && !errorMsg" class="ov2-stage ov2-state">
          <div class="ov2-spinner"></div><div>正在加载本体数据…</div>
        </div>
        <div v-else-if="errorMsg" class="ov2-stage ov2-state ov2-state-error">
          <div>加载失败：{{ errorMsg }}</div>
          <button class="ov2-btn" @click="loadBase">重新加载</button>
        </div>
        <div v-else-if="!cur" class="ov2-stage ov2-state">
          <div class="ov2-state-mark">O</div>
          <div>当前空间「{{ currentSpace.name }}」暂无可用本体，请在左侧选择或到旧版页面新建本体。</div>
        </div>
        <div v-else class="ov2-stage">
          <!-- ===== 组成要素定义卡片（编辑模式可改，存 defs API） ===== -->
          <div class="ov2-def-card">
            <div class="ov2-row ov2-mb">
              <b>组成要素定义 · {{ currentModuleName }}</b>
              <span class="ov2-chip" :class="modules.find(m => m.key === module)?.group === '扩展' ? 'ov2-chip-orange' : ''">{{ modules.find(m => m.key === module)?.group || '经典' }}</span>
              <span class="ov2-sp"></span>
              <button v-if="editMode" class="ov2-btn ov2-btn-sm" @click="editDef">编辑定义</button>
            </div>
            <template v-if="defEditing && editMode">
              <div class="ov2-field"><label>标题</label><input class="ov2-input" v-model="defDraft.title" /></div>
              <div class="ov2-field"><label>说明</label><textarea class="ov2-textarea" rows="2" v-model="defDraft.content"></textarea></div>
              <div class="ov2-field"><label>要点（每行一条）</label><textarea class="ov2-textarea" rows="2" v-model="defDraft.points"></textarea></div>
              <div class="ov2-row ov2-mt">
                <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="saveDef">保存定义</button>
                <button class="ov2-btn ov2-btn-sm" @click="defEditing = false">取消</button>
              </div>
            </template>
            <template v-else>
              <div class="ov2-def-title">{{ currentDef?.title || currentModuleName }}</div>
              <div class="ov2-def-content">{{ currentDef?.content || '暂无定义，开启编辑模式后可补充。' }}</div>
              <div v-if="defPoints.length" class="ov2-row ov2-wrap ov2-mt">
                <span v-for="(p, i) in defPoints" :key="i" class="ov2-chip">{{ p }}</span>
              </div>
            </template>
          </div>

          <!-- ===== 编辑模式：通用新增 / 编辑 / 删除 ===== -->
          <div v-if="editMode && entityEditable" class="ov2-entity-bar">
            <div class="ov2-row ov2-mb">
              <b>编辑工作区 · {{ currentModuleName }}</b><span class="ov2-sp"></span>
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="openEntity('create')">＋ 新增</button>
              <button class="ov2-btn ov2-btn-sm" :disabled="!currentEntity" @click="openEntity('edit')">编辑选中</button>
              <button class="ov2-btn ov2-btn-sm ov2-btn-ghost ov2-danger" :disabled="!currentEntity" @click="deleteEntity">删除</button>
            </div>
            <div v-if="entityFormOpen" class="ov2-entity-form">
              <div class="ov2-row ov2-mb">
                <b>{{ entityFormTitle }}</b><span class="ov2-sp"></span>
                <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="saveEntity">保存</button>
                <button class="ov2-btn ov2-btn-sm" @click="entityFormOpen = false">取消</button>
              </div>
              <div class="ov2-entity-grid">
                <div v-for="f in entityFields" :key="f.key" class="ov2-field">
                  <label>{{ f.label }}</label>
                  <select v-if="f.type === 'select'" class="ov2-select ov2-w-full" v-model="entityDraft[f.key]">
                    <option v-for="op in f.options" :key="op" :value="op">{{ op }}</option>
                  </select>
                  <textarea v-else-if="f.type === 'textarea'" class="ov2-textarea" rows="2" v-model="entityDraft[f.key]"></textarea>
                  <input v-else class="ov2-input" :type="f.type === 'number' ? 'number' : 'text'" v-model="entityDraft[f.key]" />
                </div>
              </div>
            </div>
          </div>
          <div v-if="editMode && (module === 'functions' || module === 'axioms')" class="ov2-notice ov2-mb" style="border-left-color:#ea580c">
            <b>派生视图只读</b>：{{ module === 'functions' ? '函数术语由启用的 SWRL 规则派生' : '公理由类层级与关系定义派生' }}，
            <button class="ov2-btn ov2-btn-sm" @click="gotoDerived(module === 'functions' ? 'rules' : 'classes')">前往{{ module === 'functions' ? '规则' : '类' }}定义编辑 →</button>
          </div>
          <div v-if="editMode && module === 'versions'" class="ov2-notice ov2-mb" style="border-left-color:#ea580c">
            <b>版本由管道生成</b>：请通过顶栏「提交版本 / 发布」或本页版本管道操作。
          </div>

          <!-- ===== 01 实体类 ===== -->
          <section v-if="module === 'classes'" class="ov2-module">
            <div class="ov2-toolbar">
              <div class="ov2-float"><span class="ov2-hint">布局</span>
                <button v-for="l in layouts" :key="l[0]" class="ov2-btn ov2-btn-sm" :class="{primary: layout === l[0]}" @click="layout = l[0]">{{ l[1] }}</button>
              </div>
              <div class="ov2-float"><button class="ov2-btn ov2-btn-sm" @click="inferred = !inferred">
                {{ inferred ? '推断层级 inferred' : '声明层级 asserted' }}</button></div>
              <span class="ov2-sp"></span>
              <div class="ov2-float"><b>{{ visibleClasses.length }}</b><span class="ov2-hint"> 个可见类 · {{ visibleEdges.length }} 条关系</span></div>
            </div>
            <div class="ov2-viewer-wrap">
              <svg class="ov2-viewer" viewBox="0 0 760 380" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">
                <defs>
                  <marker id="ov2-op-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#2b65cc"/></marker>
                  <marker id="ov2-dp-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#6b7f3a"/></marker>
                  <marker id="ov2-sc-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#8b95a7"/></marker>
                </defs>
                <g v-for="(c, i) in classTree" :key="i">
                  <line v-if="c.parent && viewerPos[c.name] && viewerPos[c.parent]" class="ov2-edge-sc"
                        :x1="viewerPos[c.name].x" :y1="viewerPos[c.name].y"
                        :x2="viewerPos[c.parent].x" :y2="viewerPos[c.parent].y" marker-end="url(#ov2-sc-arrow)"/>
                </g>
                <g v-for="(e, i) in visibleEdges" :key="'e' + i">
                  <line v-if="viewerPos[e.subj_class] && viewerPos[e.obj_class]" class="ov2-edge-op"
                        :x1="viewerPos[e.subj_class].x" :y1="viewerPos[e.subj_class].y"
                        :x2="viewerPos[e.obj_class].x" :y2="viewerPos[e.obj_class].y" marker-end="url(#ov2-op-arrow)"/>
                  <text v-if="filters.labels && viewerPos[e.subj_class] && viewerPos[e.obj_class]" class="ov2-edge-label"
                        :x="(viewerPos[e.subj_class].x + viewerPos[e.obj_class].x) / 2"
                        :y="(viewerPos[e.subj_class].y + viewerPos[e.obj_class].y) / 2 - 5">{{ e.name }}</text>
                </g>
                <g v-if="filters.dt" v-for="(d, i) in viewerDatatypes" :key="'d' + i">
                  <rect class="ov2-dt" :x="d.x - 42" :y="d.y - 13" width="84" height="26" rx="3"/>
                  <text class="ov2-dt-text" :x="d.x" :y="d.y + 4">{{ d.name }}</text>
                </g>
                <g v-for="c in visibleClasses" :key="'c' + c.name" class="ov2-vc" :class="{sel: selected === c.name}" @click="selected = c.name">
                  <circle :cx="viewerPos[c.name]?.x" :cy="viewerPos[c.name]?.y" r="31"
                          :fill="selected === c.name ? '#c2410c' : '#e2701f'"/>
                  <text :x="viewerPos[c.name]?.x" :y="viewerPos[c.name]?.y - 1">{{ c.name }}</text>
                  <text class="ov2-vc-sub" :x="viewerPos[c.name]?.x" :y="viewerPos[c.name]?.y + 12">{{ c.parent_name || 'owl:Thing' }}</text>
                </g>
              </svg>
              <div class="ov2-overlay">WebVOWL 符号：圆形=类 · 绿矩形=数据类型 · 蓝实线=对象属性 · 灰虚线=subClassOf。过滤器只改可见集合，不改公理。</div>
            </div>
            <div class="ov2-editor">
              <div class="ov2-row"><b>类描述编辑器 · {{ selected || '—' }}</b><span class="ov2-chip">Protégé Class Description</span></div>
              <div class="ov2-kv">
                <div>rdfs:label</div><div>{{ selected || '—' }}</div>
                <div>rdfs:comment</div><div>{{ selectedClass?.comment || '—' }}</div>
                <div>IRI</div><div class="ov2-mono">{{ cur.namespace || cur.name }}#{{ selected }}</div>
                <div>SubClass Of</div><div class="ov2-mono">{{ selectedClass?.parent_name || 'owl:Thing' }}</div>
                <div>关联关系</div><div>{{ relsOfSelected.length }} 条 asserted</div>
              </div>
              <div class="ov2-dl">DL: {{ selected || '?Class' }} ⊑ {{ selectedClass?.parent_name || 'owl:Thing' }}
                <template v-if="inferred && inferredOfSelected">⊢ inferred: {{ inferredOfSelected.name }} ⊑ {{ inferredOfSelected.parent }}</template>
              </div>
            </div>
          </section>

          <!-- ===== 02 属性 ===== -->
          <section v-else-if="module === 'props'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb">
              <button class="ov2-btn ov2-btn-sm" :class="{primary: propKind === 'obj'}" @click="propKind='obj'; selected=''">对象属性 Object · {{ full.rels.length }}</button>
              <button class="ov2-btn ov2-btn-sm" :class="{primary: propKind === 'data'}" @click="propKind='data'; selected=''">数据属性 Datatype · {{ dataProps.length }}</button>
            </div>
            <div class="ov2-notice ov2-mb"><b>{{ propKind === 'obj' ? '对象属性' : '数据属性' }}</b>：{{ propKind === 'obj' ? '连接两个类，可声明 transitive / symmetric / functional 与 inverseOf。' : '把类连接到 xsd 数据类型，值域必须是 datatype 而非类。' }} Domain / Range 决定该属性可用于哪些类，是推理机类型检查的依据。</div>
            <table class="ov2-tbl"><thead><tr><th>属性名</th><th>Domain</th><th>Range</th><th>基数 / 空值</th><th>继承</th><th>说明</th></tr></thead>
              <tbody><tr v-for="p in propKind === 'obj' ? full.rels : dataProps" :key="p.name" :class="{on: selected === p.name}" @click="selected = p.name">
                <td class="ov2-mono ov2-orange">{{ p.name }}</td><td>{{ p.subj_class || p.domain }}</td><td>{{ p.obj_class || p.range }}</td>
                <td>{{ p.cardinality || p.feat }} {{ p.nullable ? '' : '· 必填' }}</td><td class="ov2-hint">{{ p.inherits_from || '—' }}</td><td class="ov2-hint">{{ p.comment || p.n || '—' }}</td>
              </tr></tbody>
            </table>
            <div v-if="!(propKind === 'obj' ? full.rels : dataProps).length" class="ov2-empty">暂无属性定义</div>
            <div class="ov2-dl ov2-mt">owl:ObjectProperty(:{{ full.rels[0]?.name || 'hasAssessment' }})
  rdfs:domain :{{ full.rels[0]?.subj_class || 'Person' }} ;
  rdfs:range  :{{ full.rels[0]?.obj_class || 'Assessment' }} ;
  rdf:type owl:ObjectProperty .</div>
          </section>

          <!-- ===== 03 关系 ===== -->
          <section v-else-if="module === 'relations'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>关系定义</b><span class="ov2-chip">关系本身可携带属性</span></div>
            <div class="ov2-notice ov2-mb">本体里的<b>关系 ≠ 数据库外键</b>：它有自己的方向、逻辑特征与属性。知识图谱里的边只是这些关系定义下的实例。</div>
            <table class="ov2-tbl"><thead><tr><th>关系</th><th>主体类</th><th>客体类</th><th>基数</th><th>可空</th><th>继承 / 说明</th></tr></thead>
              <tbody><tr v-for="r in full.rels" :key="r.id" :class="{on: selected === r.name}" @click="selected = r.name">
                <td class="ov2-mono ov2-orange">{{ r.name }}</td><td>{{ r.subj_class }}</td><td>{{ r.obj_class }}</td>
                <td>{{ r.cardinality }}</td><td>{{ r.nullable ? '是' : '否' }}</td><td class="ov2-hint">{{ r.inherits_from || r.comment || '—' }}</td>
              </tr></tbody>
            </table>
            <div v-if="!full.rels.length" class="ov2-empty">暂无关系定义</div>
            <div class="ov2-panel-h ov2-mt">关系矩阵（主体类 × 客体类）</div>
            <table class="ov2-tbl"><thead><tr><th>源 ＼ 目标</th><th v-for="c in matrixClasses" :key="c">{{ c }}</th></tr></thead>
              <tbody><tr v-for="s in matrixClasses" :key="s"><td><b>{{ s }}</b></td>
                <td v-for="t in matrixClasses" :key="t" class="ov2-mono" :class="{'ov2-orange': relationBetween(s, t)}">{{ relationBetween(s, t) || '—' }}</td>
              </tr></tbody>
            </table>
          </section>

          <!-- ===== 04 函数术语 ===== -->
          <section v-else-if="module === 'functions'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>函数术语 Function Terms</b><span class="ov2-chip">复杂关系结构 · 可替代个体项</span></div>
            <div class="ov2-notice ov2-mb">函数术语由若干关系复合而成，可在陈述中代替一个具体项。当 SWRL 表达不了业务计算时，改用外部 API 函数并封装为本体函数。此处展示由启用规则派生的函数结构。</div>
            <div v-for="f in functions" :key="f.name" class="ov2-card" :class="{on: selected === f.name}" @click="selected = f.name">
              <div class="ov2-row"><span class="ov2-chip ov2-chip-orange">{{ f.kind }}</span><b class="ov2-mono">{{ f.name }}</b></div>
              <div class="ov2-dl ov2-mt">{{ f.expr }}</div><div class="ov2-hint ov2-mt">{{ f.note }}</div>
            </div>
            <div v-if="!functions.length" class="ov2-empty">暂无启用规则，无法派生函数术语</div>
          </section>

          <!-- ===== 05 依赖约束 ===== -->
          <section v-else-if="module === 'constraints'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>依赖与约束 Restrictions</b>
              <span class="ov2-chip" :class="shaclResult?.violations?.length ? 'ov2-chip-orange' : 'ov2-chip-green'">{{ shaclResult?.violations?.length || 0 }} 项违规</span>
              <span class="ov2-sp"></span><button class="ov2-btn ov2-btn-sm" :disabled="loading" @click="validateShacl">运行 SHACL 校验</button>
            </div>
            <div class="ov2-notice ov2-mb">约束描述「断言被接受前必须成立什么」：Cardinality / Dependency / Disjoint / Value Range。OWL 表达语义，SHACL 负责实例层校验并给出 severity。</div>
            <table class="ov2-tbl"><thead><tr><th>约束名</th><th>类型</th><th>形式化表达式</th><th>Severity</th><th>状态</th></tr></thead>
              <tbody><tr v-for="c in constraints" :key="c.id" :class="{on: selected === c.name}" @click="selected = c.name">
                <td>{{ c.name }}</td><td><span class="ov2-chip">{{ c.ctype }}</span></td><td class="ov2-mono">{{ c.expr }}</td>
                <td>{{ c.severity }}</td><td><span class="ov2-chip" :class="c.ok ? 'ov2-chip-green' : 'ov2-chip-orange'">{{ c.ok ? '通过' : '待复核' }}</span></td>
              </tr></tbody>
            </table>
            <div v-if="!constraints.length" class="ov2-empty">暂无约束定义</div>
            <div v-if="shaclResult" class="ov2-mt">
              <div class="ov2-panel-h">SHACL 校验结果 · {{ shaclResult.passed }} / {{ shaclResult.total }} 通过</div>
              <div v-for="(v, i) in shaclResult.violations" :key="'v' + i" class="ov2-issue ov2-issue-error"><b>Violation</b><span>{{ v.constraint }}：{{ v.message }}</span></div>
              <div v-for="(w, i) in shaclResult.warnings" :key="'w' + i" class="ov2-issue ov2-issue-warn"><b>Warning</b><span>{{ w.constraint }}：{{ w.message }}</span></div>
              <div v-if="!shaclResult.violations.length && !shaclResult.warnings.length" class="ov2-issue ov2-issue-ok"><b>PASS</b><span>所有约束校验通过</span></div>
            </div>
          </section>

          <!-- ===== 06 规则 ===== -->
          <section v-else-if="module === 'rules'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>SWRL 规则编辑器</b>
              <button class="ov2-btn ov2-btn-sm" :class="{primary: ruleView === 'swrl'}" @click="ruleView='swrl'">SWRL</button>
              <button class="ov2-btn ov2-btn-sm" :class="{primary: ruleView === 'nl'}" @click="ruleView='nl'">自然语言</button>
              <span class="ov2-sp"></span>
              <button class="ov2-btn ov2-btn-sm" :disabled="loading" @click="checkRules">冲突检测</button>
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="addRule">＋ 新建规则</button>
            </div>
            <div class="ov2-notice ov2-mb">规则是 if-then（前因 → 后果）形式的逻辑推论。停用某条规则只影响推理，不删除定义。变更规则后需重新跑推理。</div>
            <div v-for="r in rules" :key="r.id" class="ov2-rule" :class="{on: r.enabled}">
              <div class="ov2-row"><span class="ov2-chip" :class="r.enabled ? 'ov2-chip-green' : ''">{{ (r.rule_code || 'r' + r.id).toUpperCase() }}</span>
                <b>{{ r.name || '（未命名规则）' }}</b><span class="ov2-chip">{{ r.priority }}</span>
                <span class="ov2-sp"></span><span class="ov2-hint">命中 {{ r.hits || 0 }}</span>
                <label class="ov2-switch"><input type="checkbox" :checked="!!r.enabled" @change="toggleRule(r)"/><i></i></label>
              </div>
              <div v-if="ruleView === 'swrl'" class="ov2-rx">{{ r.swrl || '（未填写 SWRL 表达式）' }}</div>
              <div v-else class="ov2-nl"><b>IF</b> {{ r.name }} <b>THEN</b> {{ (r.swrl || '').split('→')[1] || '—' }}</div>
              <div class="ov2-row ov2-mt">
                <button class="ov2-btn ov2-btn-sm ov2-btn-ghost" @click="editRule(r)">编辑表达式</button>
                <button class="ov2-btn ov2-btn-sm ov2-btn-ghost" :disabled="loading" @click="testRule(r)">单条测试</button>
                <button class="ov2-btn ov2-btn-sm ov2-btn-ghost ov2-danger" :disabled="loading" @click="deleteRule(r)">删除</button>
              </div>
              <div v-if="editRuleId === r.id" class="ov2-dl ov2-mt">
                <div class="ov2-row ov2-mb">
                  <input class="ov2-input ov2-input-sm" v-model="ruleNameDraft" placeholder="规则名称" />
                  <select class="ov2-select ov2-select-sm" v-model="rulePriorityDraft">
                    <option value="P0">P0 · 最高</option><option value="P1">P1 · 默认</option><option value="P2">P2 · 最低</option>
                  </select>
                </div>
                <div class="ov2-row ov2-mb">
                  <select class="ov2-select ov2-select-sm" v-model.number="ruleEcaDraft.triggerEventId">
                    <option :value="0">静态推理（无事件）</option>
                    <option v-for="e in eventDefRows" :key="e.id" :value="e.id">on {{ e.name }}</option>
                  </select>
                  <select class="ov2-select ov2-select-sm" v-model.number="ruleEcaDraft.validIntervalId">
                    <option :value="0">长期有效</option>
                    <option v-for="t in timeline" :key="t.id" :value="t.id">{{ t.name }}</option>
                  </select>
                  <input class="ov2-input ov2-input-sm" v-model="ruleEcaDraft.actionJson" placeholder='动作 JSON，如 {"state":"Approved"}' />
                </div>
                <textarea class="ov2-textarea" v-model="ruleDraft" rows="3"></textarea>
                <div class="ov2-row ov2-mt"><button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="saveRule(r)">保存规则</button>
                  <button class="ov2-btn ov2-btn-sm" @click="editRuleId = 0">取消</button></div>
              </div>
            </div>
            <div v-if="!rules.length" class="ov2-empty">暂无规则，点击「新建规则」开始</div>
            <div v-if="ruleCheck" class="ov2-notice ov2-mt"><b>冲突检测</b>：{{ ruleCheck.message }}
              <span v-for="(c, i) in ruleCheck.conflicts" :key="i"> · {{ c.rules.join(' / ') }}：{{ c.reason }}</span>
            </div>
          </section>

          <!-- ===== 07 公理 ===== -->
          <section v-else-if="module === 'axioms'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>公理 Axioms</b>
              <button v-for="f in axiomFilters" :key="f[0]" class="ov2-btn ov2-btn-sm" :class="{primary: axiomFilter === f[0]}" @click="axiomFilter = f[0]">{{ f[1] }}</button>
            </div>
            <div class="ov2-notice ov2-mb">公理是构成领域理论的逻辑断言。<b>asserted</b> 由建模者显式声明，<b>inferred</b> 由推理机导出；过滤只影响显示，公理总数不随过滤变化。</div>
            <div class="ov2-kpis"><div><b>{{ axioms.length }}</b><span>公理总数</span></div>
              <div><b>{{ axioms.filter(a => a[2] === 'asserted').length }}</b><span>asserted</span></div>
              <div><b>{{ axioms.filter(a => a[2] === 'inferred').length }}</b><span>inferred</span></div></div>
            <div class="ov2-dl"><div v-for="(a, i) in filteredAxioms" :key="i">[{{ a[0] }}] {{ a[1] }}  # {{ a[2] }}</div></div>
            <div v-if="!filteredAxioms.length" class="ov2-empty">当前过滤条件下暂无公理</div>
          </section>

          <!-- ===== 08 事件 ===== -->
          <section v-else-if="module === 'events'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>事件 Events</b><span class="ov2-chip">属性或关系的变化</span></div>
            <div class="ov2-notice ov2-mb">本体里的事件指<b>属性或关系的变化</b>，区别于实体本身。事件带时间、触发规则与影响对象，把静态 TBox 与动态业务过程连起来。</div>
            <div v-for="e in events" :key="e.id" class="ov2-event" :class="{on: selectedEvent === e.event_code}" @click="selectedEvent = e.event_code">
              <span class="ov2-event-t">{{ (e.occurred_at || '').slice(5, 16) }}</span>
              <span class="ov2-event-d"><b>{{ e.name }}</b><span>{{ e.kind }} · {{ e.description }}</span></span>
              <span class="ov2-chip" :class="severityChip(e.severity)">{{ e.rule_ref || '—' }}</span>
            </div>
            <div v-if="!events.length" class="ov2-empty">暂无事件流，运行推理或变更规则后将自动生成事件</div>
            <div class="ov2-panel-h ov2-mt">事件详情 · {{ selectedEventObj?.name || '—' }}</div>
            <div class="ov2-kv"><div>发生时间</div><div class="ov2-mono">{{ selectedEventObj?.occurred_at || '—' }}</div>
              <div>事件类型</div><div>{{ selectedEventObj?.kind || '—' }}</div>
              <div>变化内容</div><div>{{ selectedEventObj?.description || '—' }}</div>
              <div>触发规则</div><div class="ov2-mono">{{ selectedEventObj?.rule_ref || '—' }}</div></div>
          </section>

          <!-- ===== 09 个体 ===== -->
          <section v-else-if="module === 'individuals'" class="ov2-module ov2-pad">
            <div class="ov2-notice ov2-mb"><b>TBox / ABox 的分界</b>：本体层只放用于实例检测的示例个体；真实业务实体属于知识图谱层。此处个体仅用于实例检测。</div>
            <div class="ov2-row ov2-mb"><b>示例个体</b><span class="ov2-sp"></span>
              <button class="ov2-btn ov2-btn-sm" :disabled="loading" @click="runIndividualCheck">运行实例检测</button>
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="gotoKg">前往知识图谱查看真实实例 →</button>
            </div>
            <table class="ov2-tbl"><thead><tr><th>IRI</th><th>类型（TBox）</th><th>属性值</th><th>校验</th><th>说明</th></tr></thead>
              <tbody><tr v-for="n in individualRows" :key="n.id" :class="{on: selected === n.iri}" @click="selected = n.iri">
                <td class="ov2-mono ov2-orange">{{ n.iri }}</td><td class="ov2-mono">{{ n.type_name }}</td><td class="ov2-hint">{{ n.props }}</td>
                <td><span class="ov2-chip" :class="n.check_result === '一致' ? 'ov2-chip-green' : 'ov2-chip-orange'">{{ n.check_result }}</span></td>
                <td class="ov2-hint">{{ n.reason || n.note }}</td>
              </tr></tbody>
            </table>
            <div v-if="!individualRows.length" class="ov2-empty">暂无示例个体</div>
            <div v-if="individualResult" class="ov2-dl ov2-mt"># 实例检测（Instance Checking）
{{ individualResult.consistent }} 个个体一致 / {{ individualResult.pending }} 个待校验
⊢ {{ reasoner }}: 基于 TBox 类型与属性定义完成检测 · ABox 实体请前往知识图谱层</div>
          </section>

          <!-- ===== 10 时间 ===== -->
          <section v-else-if="module === 'time'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>时间本体 Time</b><span class="ov2-chip ov2-chip-orange">工程扩展 · 时序 / 4D 本体</span></div>
            <div class="ov2-notice ov2-mb">4D 本体把个体标识为时空延展，时序本体用 <b>Instant / Interval</b> 与 Allen 区间关系描述变化。规则与版本都需要生效期，才能「按当时有效的规则解释历史事件」。</div>
            <div class="ov2-taxis"><div class="ov2-axis"></div>
              <div v-for="n in timeline" :key="'t' + n.id" class="ov2-tick" :style="{left: n.pos + '%'}" :title="n.owner">
                <span>{{ n.ttype }}</span>
              </div>
            </div>
            <table class="ov2-tbl"><thead><tr><th>时间点 / 区间</th><th>类型</th><th>Allen 关系</th><th>关联对象</th></tr></thead>
              <tbody><tr v-for="n in timeline" :key="n.id">
                <td class="ov2-mono">{{ n.name }}</td>
                <td><span class="ov2-chip" :class="n.ttype === 'Interval' ? 'ov2-chip-orange' : ''">{{ n.ttype }}</span></td>
                <td class="ov2-mono ov2-hint">{{ n.rel }}</td><td>{{ n.owner }}</td>
              </tr></tbody>
            </table>
            <div v-if="!timeline.length" class="ov2-empty">暂无时间实体</div>
          </section>

          <!-- ===== 11 版本 ===== -->
          <section v-else-if="module === 'versions'" class="ov2-module ov2-pad">
            <div class="ov2-row ov2-mb"><b>版本与发布管道</b>
              <span class="ov2-chip" :class="env === 'staging' ? 'ov2-chip-orange' : 'ov2-chip-green'">{{ env === 'staging' ? '测试环境' : '生产环境' }}</span>
              <span class="ov2-sp"></span>
              <button class="ov2-btn ov2-btn-sm" @click="toggleEnv">切换环境</button>
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="commitVersion">提交新版本</button>
            </div>
            <div class="ov2-notice ov2-mb">本体变更像代码一样走版本管道：建模 → 提交版本 → 测试环境一致性检查与回归 → 生产发布 → 实例迁移，每步可审计、可回滚。</div>
            <div class="ov2-pipe">
              <template v-for="(s, i) in pipeline" :key="i">
                <span class="ov2-pipe-n" :class="{done: i <= (env === 'staging' ? 3 : 5)}">{{ s }}</span>
                <span v-if="i < pipeline.length - 1" class="ov2-pipe-a">→</span>
              </template>
            </div>
            <div v-for="v in versions" :key="v.id" class="ov2-ver" :class="{cur: selectedVersion === versionKey(v)}" @click="pickVersion(v)">
              <span class="ov2-ver-b">{{ versionLabel(v) }}</span>
              <span class="ov2-ver-d"><b>{{ v.state || '—' }} · {{ v.env || '—' }}</b>
                <div>{{ v.created_at }}　{{ (v.commit_note || v.note || '—').slice(0, 90) }}</div></span>
            </div>
            <div v-if="!versions.length" class="ov2-empty">暂无版本，点击「提交新版本」创建</div>
            <div v-if="selectedVersion" class="ov2-panel-h ov2-mt">{{ selectedVersion }} 变更 Diff</div>
            <div v-if="selectedVersion" class="ov2-row ov2-wrap ov2-mb">
              <span v-for="(d, i) in versionDiff" :key="i" class="ov2-chip ov2-mono" :class="diffChip(d)">{{ d }}</span>
              <span v-if="!versionDiff.length" class="ov2-hint">与当前工作副本一致</span>
            </div>
            <div v-if="selectedVersion" class="ov2-row">
              <button class="ov2-btn ov2-btn-sm" :disabled="loading || selectedVersionState === '已回滚'" @click="rollbackVersion">回滚到此版本</button>
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="releaseVersion">发布到生产环境</button>
            </div>
          </section>
        </div>
        </template>

        <!-- ===== 要素检索：跨模块下拉过滤 + AI 自然语言（RAG）检索 ===== -->
        <div v-else-if="workView === 'browse'" class="ov2-browse">
          <div class="ov2-data-toolbar">
            <span class="ov2-hint">要素类型</span>
            <select class="ov2-select ov2-select-sm" v-model="filterState.kind">
              <option value="">全部类型</option>
              <option v-for="k in ELEMENT_KINDS" :key="k.key" :value="k.key">{{ k.label }}</option>
            </select>
            <span class="ov2-hint">分类</span>
            <select class="ov2-select ov2-select-sm" v-model="filterState.group">
              <option value="">全部分类</option>
              <option v-for="g in filterGroupOptions" :key="g" :value="g">{{ g }}</option>
            </select>
            <span class="ov2-hint">状态</span>
            <select class="ov2-select ov2-select-sm" v-model="filterState.status">
              <option value="">全部状态</option>
              <option v-for="s in filterStatusOptions" :key="s" :value="s">{{ s }}</option>
            </select>
            <input class="ov2-input ov2-browse-q" v-model="filterState.q" placeholder="搜索名称 / 说明 / 属性关键词"
                   @keydown.enter="applyFilter" />
            <button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="applyFilter">查询</button>
            <button class="ov2-btn ov2-btn-sm" @click="resetFilter">重置</button>
            <span class="ov2-sp"></span>
            <span class="ov2-chip ov2-chip-orange">命中 {{ filteredElementCount }} / {{ elementRows.length }}</span>
          </div>

          <div class="ov2-notice ov2-mb"><b>组成要素过滤查询</b>：按<b>要素类型 → 分类 → 状态</b> 三级下拉逐层收窄，
            也可叠加关键词。过滤只改变可见集合，不改本体定义，也不改变公理数量。</div>

          <div class="ov2-browse-grid">
            <div class="ov2-data-panel">
              <div class="ov2-panel-h">组成要素列表 <span class="ov2-hint">{{ filteredElementCount }} 项</span></div>
              <div class="ov2-data-scroll">
                <table class="ov2-tbl">
                  <thead><tr><th>名称</th><th>要素类型</th><th>分类</th><th>状态</th><th>说明</th></tr></thead>
                  <tbody>
                    <tr v-for="r in filteredRows" :key="r.kind + r.key" :class="{on: selected === r.name}"
                        @click="selectBrowseRow(r)">
                      <td class="ov2-mono ov2-orange">{{ r.name }}</td>
                      <td><span class="ov2-chip">{{ kindLabel(r.kind) }}</span></td>
                      <td>{{ r.group }}</td>
                      <td><span class="ov2-chip" :class="r.status === '待复核' || r.status === '待校验' ? 'ov2-chip-orange' : 'ov2-chip-green'">{{ r.status }}</span></td>
                      <td class="ov2-hint">{{ (r.desc || '—').slice(0, 80) }}</td>
                    </tr>
                  </tbody>
                </table>
                <div v-if="!filteredRows.length" class="ov2-empty-sm">没有符合当前过滤条件的组成要素</div>
              </div>
            </div>

            <div class="ov2-data-panel">
              <div class="ov2-panel-h">AI 自然语言检索 <span class="ov2-hint">RAG · onto</span></div>
              <div class="ov2-data-scroll ov2-pad-sm">
                <div class="ov2-field">
                  <label>用自然语言提问本体</label>
                  <textarea class="ov2-textarea" rows="2" v-model="aiSearchQ"
                    placeholder="例如：客户与评估之间是什么关系？哪些类表示服务分层？"></textarea>
                </div>
                <div class="ov2-row ov2-mt">
                  <select class="ov2-select ov2-select-sm" v-model="aiSearchMode" title="检索方式">
                    <option value="fulltext">全文检索</option>
                    <option value="semantic">语义检索</option>
                    <option value="rag">RAG 检索</option>
                    <option value="keyword">关键词检索</option>
                  </select>
                  <select class="ov2-select ov2-select-sm" v-model.number="aiSearchTopK">
                    <option :value="5">Top 5</option><option :value="10">Top 10</option><option :value="20">Top 20</option>
                  </select>
                  <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="aiSearchBusy || !oid || !aiSearchQ.trim()"
                          @click="runAiSearch">{{ aiSearchBusy ? '检索中…' : '🔍 检索' }}</button>
                </div>
                <div v-if="aiSearchHits" class="ov2-ai-hits ov2-mt">
                  <div v-for="(h, i) in aiSearchHits" :key="i" class="ov2-ai-hit">
                    <div class="ov2-row">
                      <b class="ov2-orange">{{ h.title }}</b>
                      <span class="ov2-chip">{{ h.meta }}</span>
                      <span class="ov2-sp"></span>
                      <span class="ov2-hint">score {{ fmtScore(h.score) }}</span>
                    </div>
                    <div class="ov2-hint ov2-ai-body">{{ h.content }}</div>
                    <button class="ov2-btn ov2-btn-sm ov2-btn-ghost ov2-mt" @click="gotoAiHit(h)">定位到该要素 →</button>
                  </div>
                  <div v-if="!aiSearchHits.length" class="ov2-empty-sm">没有命中的类或关系</div>
                </div>
                <div v-else class="ov2-notice ov2-mt">
                  <b>AI 检索走统一 RAG 服务</b>（<span class="ov2-mono">POST /api/rag/query</span>，source_type=onto），
                  按类名 / 说明做关键词召回，返回命中的类及其描述。命中后可一键定位到左侧元素列表。
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- ===== 数据关系工作台：物理数据 / 本体视角 · 统计 · 图 · 表格 · 邻域 ===== -->
        <div v-else-if="workView === 'data'" class="ov2-datawork">
          <div class="ov2-data-toolbar">
            <span class="ov2-hint">数据源</span>
            <select class="ov2-select ov2-select-sm" v-model.number="dsId" @change="onDsChange">
              <option :value="0">— 请选择 —</option>
              <option v-for="d in datasources" :key="d.id" :value="d.id">{{ d.name }}</option>
            </select>
            <div class="ov2-float">
              <button class="ov2-btn ov2-btn-sm" :class="{primary: dataMode === 'physical'}" @click="switchDataMode('physical')">物理数据</button>
              <button class="ov2-btn ov2-btn-sm" :class="{primary: dataMode === 'view'}" @click="switchDataMode('view')">本体视角</button>
            </div>
            <button class="ov2-btn ov2-btn-sm" :disabled="dataBusy || !dsId" @click="loadAllData">刷新</button>
            <span class="ov2-sp"></span>
            <span class="ov2-chip" :class="dataMode === 'view' ? 'ov2-chip-orange' : ''">{{ dataMode === 'view' ? 'TBox ↔ ABox 投影' : '物理实例' }}</span>
          </div>

          <div v-if="!datasources.length" class="ov2-stage ov2-state ov2-state-error">
            <div class="ov2-state-mark">∅</div>
            <div>暂无数据源，可直接新建 graph-ref 数据源</div>
            <div class="ov2-row ov2-mt"><button class="ov2-btn ov2-btn-sm ov2-btn-primary" @click="openMgmt('ds')">＋ 新建数据源</button>
              <button class="ov2-btn ov2-btn-sm" @click="loadDataSources">重新加载</button></div>
          </div>

          <template v-else>
            <div class="ov2-data-stats">
              <div><b>{{ dataStats.node_count || 0 }}</b><span>节点</span></div>
              <div><b>{{ dataStats.edge_count || 0 }}</b><span>边</span></div>
              <div><b>{{ dataStats.node_types?.length || 0 }}</b><span>实体类型</span></div>
              <div><b>{{ dataStats.edge_types?.length || 0 }}</b><span>关系类型</span></div>
              <div class="ov2-stat-src"><span>来源</span><b>{{ dataStats.source || '—' }}</b></div>
            </div>
            <div class="ov2-mapping">
              <div class="ov2-row ov2-mb"><b>TBox ↔ ABox 映射</b>
                <span class="ov2-hint">{{ (full.mappings || []).length }} 条</span>
                <span class="ov2-sp"></span>
                <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="!oid || loading" @click="mappingFormOpen = !mappingFormOpen">＋ 映射</button>
              </div>
              <div v-if="mappingFormOpen" class="ov2-row ov2-mb">
                <input class="ov2-input ov2-input-sm" v-model="mapDraft.ontoType" placeholder="本体类型，如 Customer" />
                <input class="ov2-input ov2-input-sm" v-model="mapDraft.physicalType" placeholder="物理类型 / 表名，如 crm_customer" />
                <select class="ov2-select ov2-select-sm" v-model="mapDraft.kind"><option value="node">节点</option><option value="edge">边</option></select>
                <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="loading" @click="saveMapping">保存</button>
                <button class="ov2-btn ov2-btn-sm" @click="mappingFormOpen = false">取消</button>
              </div>
              <div v-for="m in (full.mappings || [])" :key="m.id" class="ov2-map-row">
                <span class="ov2-chip">{{ m.kind }}</span>
                <b class="ov2-mono">{{ m.onto_type }}</b><span>→</span><span class="ov2-mono">{{ m.physical_type }}</span>
                <span class="ov2-sp"></span>
                <button class="ov2-btn ov2-btn-sm ov2-btn-ghost ov2-danger" :disabled="loading" @click="deleteMapping(m)">删除</button>
              </div>
              <div v-if="!(full.mappings || []).length" class="ov2-empty-sm">暂无映射，新增后「本体视角」会按映射投影。</div>
            </div>
            <div class="ov2-data-filters">
              <span class="ov2-hint">实体类型</span>
              <select class="ov2-select ov2-select-sm" v-model="dataTypeFilter"><option value="">全部</option>
                <option v-for="t in dataStats.node_types || []" :key="t.type" :value="t.type">{{ t.type }} ({{ t.count }})</option>
              </select>
              <span class="ov2-hint">关系类型</span>
              <select class="ov2-select ov2-select-sm" v-model="dataRelFilter"><option value="">全部</option>
                <option v-for="t in dataStats.edge_types || []" :key="t.type" :value="t.type">{{ t.type }} ({{ t.count }})</option>
              </select>
              <input class="ov2-input ov2-input-sm" v-model="dataQuery" placeholder="服务端过滤图数据" @keydown.enter="loadAllData" />
              <button class="ov2-btn ov2-btn-sm" :disabled="dataBusy" @click="loadAllData">筛选</button>
              <span class="ov2-hint">已载入 {{ (dataGraph.nodes || []).length }}/{{ dataGraph.totals?.nodes || 0 }} 节点</span>
              <button v-if="dataHasMore" class="ov2-btn ov2-btn-sm" :disabled="dataBusy" @click="loadMoreData">加载更多</button>
              <span class="ov2-sp"></span>
              <span class="ov2-hint">点击节点高亮一跳邻居</span>
            </div>

            <div class="ov2-data-graph">
              <svg viewBox="0 0 720 300" preserveAspectRatio="xMidYMid meet" class="ov2-data-svg">
                <defs><marker id="ov2-data-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#c9a227"/></marker></defs>
                <g v-for="(e, i) in graphEdges" :key="'e' + i">
                  <line v-if="dataPos[e.s] && dataPos[e.t]" class="ov2-data-edge"
                        :class="{hi: dataHighlight.has(e.s) && dataHighlight.has(e.t)}"
                        :x1="dataPos[e.s].x" :y1="dataPos[e.s].y"
                        :x2="dataPos[e.t].x" :y2="dataPos[e.t].y" marker-end="url(#ov2-data-arrow)"/>
                </g>
                <g v-for="n in graphNodes" :key="'n' + n.key" class="ov2-data-node"
                   :class="{sel: dataSel?.key === n.key, dim: dataHighlight.size && !dataHighlight.has(n.key)}"
                   @click="selectDataNode(n)">
                  <circle :cx="dataPos[n.key]?.x" :cy="dataPos[n.key]?.y"
                          :r="dataSel?.key === n.key ? 21 : 16" :fill="dataNodeColor(n.type)"/>
                  <text v-if="dataPos[n.key]" :x="dataPos[n.key].x" :y="dataPos[n.key].y + 3">{{ n.label.length > 5 ? n.label.slice(0, 5) + '…' : n.label }}</text>
                </g>
              </svg>
              <div v-if="filteredDataNodes.length > GRAPH_NODE_LIMIT" class="ov2-hint ov2-mt">图中仅显示前 {{ GRAPH_NODE_LIMIT }} 个节点（共 {{ filteredDataNodes.length }} 个），下方列表可分页查看全部。</div>
              <div v-if="!filteredDataNodes.length" class="ov2-data-empty">当前数据源无节点数据（可切换到物理数据或检查数据源配置）</div>
            </div>

            <div class="ov2-data-lower">
              <div class="ov2-data-panel">
                <div class="ov2-panel-h">节点列表 <span class="ov2-hint">{{ filteredDataNodes.length }} 项</span></div>
                <div class="ov2-data-scroll">
                  <table class="ov2-tbl"><thead><tr><th>ID</th><th>名称</th><th>类型</th><th>度数</th></tr></thead>
                    <tbody><tr v-for="n in pagedDataNodes" :key="n.key" :class="{on: dataSel?.key === n.key}" @click="selectDataNode(n)">
                      <td class="ov2-mono">{{ n.key }}</td><td>{{ n.label }}</td>
                      <td><span class="ov2-chip">{{ n.type }}</span></td><td>{{ dataDegree[n.key] || 0 }}</td>
                    </tr></tbody></table>
                  <div v-if="!pagedDataNodes.length" class="ov2-empty-sm">暂无节点</div>
                </div>
                <div class="ov2-pager">
                  <button class="ov2-btn ov2-btn-sm" :disabled="dataPage <= 1" @click="dataPage--">上一页</button>
                  <span class="ov2-hint">{{ dataPage }} / {{ dataPageCount }}</span>
                  <button class="ov2-btn ov2-btn-sm" :disabled="dataPage >= dataPageCount" @click="dataPage++">下一页</button>
                </div>
              </div>

              <div class="ov2-data-panel">
                <div class="ov2-panel-h">关系边列表 <span class="ov2-hint">{{ filteredDataEdges.length }} 项</span></div>
                <div class="ov2-data-scroll">
                  <table class="ov2-tbl"><thead><tr><th>关系</th><th>起点</th><th>终点</th></tr></thead>
                    <tbody><tr v-for="(e, i) in filteredDataEdges.slice(0, 30)" :key="i" :class="{on: dataSelEdge === i}" @click="dataSelEdge = i">
                      <td class="ov2-mono ov2-orange">{{ e.rel }}</td><td>{{ e.sLabel }}</td><td>{{ e.tLabel }}</td>
                    </tr></tbody></table>
                  <div v-if="!filteredDataEdges.length" class="ov2-empty-sm">暂无关系边</div>
                </div>
              </div>

              <div class="ov2-data-panel">
                <div class="ov2-panel-h">节点详情 / 邻域查询 <span class="ov2-hint">Neighbors</span></div>
                <div class="ov2-data-scroll ov2-pad-sm">
                  <template v-if="dataSel">
                    <div class="ov2-kv"><div>ID</div><div class="ov2-mono">{{ dataSel.key }}</div>
                      <div>名称</div><div>{{ dataSel.label }}</div><div>类型</div><div>{{ dataSel.type }}</div></div>
                    <div class="ov2-panel-h ov2-mt">属性</div>
                    <div class="ov2-kv">
                      <template v-for="(v, k) in dataSel.props" :key="k"><div>{{ k }}</div><div>{{ v }}</div></template>
                      <div v-if="!Object.keys(dataSel.props).length" class="ov2-hint">（无属性）</div>
                    </div>
                    <div class="ov2-row ov2-mt">
                      <select class="ov2-select ov2-select-sm" v-model.number="nbDepth"><option v-for="d in 7" :key="d" :value="d">{{ d }} 级</option></select>
                      <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="dataBusy" @click="runNeighbors">查询邻域</button>
                      <button class="ov2-btn ov2-btn-sm" @click="resetNeighbors">全图</button>
                    </div>
                    <div v-if="nbResult" class="ov2-notice ov2-mt">从「{{ nbResult.center }}」展开 {{ nbResult.depth }} 级：
                      {{ nbResult.node_count }} 节点 / {{ nbResult.edge_count }} 边，邻居 {{ (nbResult.neighbors || []).length }} 个。</div>
                  </template>
                  <div v-else class="ov2-empty-sm">在图中或列表中选择一个节点，查看属性并执行邻域查询</div>
                  <div class="ov2-notice ov2-mt">邻域由后端 <b>/neighbors</b> 接口 BFS 计算，非前端内存展开。</div>
                </div>
              </div>
            </div>
          </template>
        </div>
      </main>

      <!-- ---------- 右栏 ---------- -->
      <aside class="ov2-right">
        <div class="ov2-panel-h">元素检查器 <span class="ov2-hint">Inspector</span></div>
        <div class="ov2-panel-b">
          <div v-for="(row, i) in inspectorRows" :key="i" class="ov2-kv-row"><span>{{ row[0] }}</span><b :class="{'ov2-mono': row[2]}">{{ row[1] }}</b></div>
          <div v-if="!inspectorRows.length" class="ov2-empty-sm">在左侧选择一个元素以查看详情</div>
        </div>

        <div class="ov2-panel-h">图形过滤器 <span class="ov2-hint">WebVOWL Controls</span></div>
        <div class="ov2-panel-b">
          <div v-for="f in filterItems" :key="f[0]" class="ov2-filter-row"><span>{{ f[1] }}</span>
            <label class="ov2-switch"><input type="checkbox" v-model="filters[f[0]]"/><i></i></label>
          </div>
          <div class="ov2-field"><label>节点度过滤 <b>≥ {{ degree }}</b></label>
            <input type="range" min="0" max="4" v-model.number="degree"/></div>
          <div class="ov2-hint">过滤只改变可见节点数，不会重新推理，也不改变公理总数。</div>
        </div>

        <div class="ov2-panel-h">推理控制台 <span class="ov2-hint">Reasoner</span></div>
        <div class="ov2-panel-b">
          <div class="ov2-reason-grid">
            <div><b class="ov2-green">{{ reasonResult ? (reasonResult.consistent ? 'consistent' : 'inconsistent') : (shaclResult?.consistent ? 'consistent' : '未运行') }}</b><span>一致性检查</span></div>
            <div><b>{{ reasonResult?.inferred?.length || 0 }}</b><span>推断子类</span></div>
            <div><b>{{ reasonResult?.rule_hits?.length || 0 }}</b><span>规则命中</span></div>
            <div><b class="ov2-orange">{{ (reasonResult?.warnings?.length || 0) + (shaclResult?.violations?.length || 0) }}</b><span>警告 / 违规</span></div>
          </div>
          <div class="ov2-notice ov2-mt" :style="{borderLeftColor: reasonResult?.inferred?.length ? '#7c3aed' : '#0f8a5f'}">
            <b>{{ reasoner }} 结论</b>：{{ reasonResult ? (reasonResult.consistent ? '本体一致（consistent）' : '存在一致性冲突') : '尚未运行推理' }}，
            {{ reasonResult ? '已导出 ' + reasonResult.inferred.length + ' 条隐含子类；SHACL 发现 ' + (shaclResult?.warnings?.length || 0) + ' 项警告。' : '运行后可查看 inferred 层级。' }}
          </div>
          <button class="ov2-btn ov2-btn-primary ov2-full ov2-mt" :disabled="reasoning || !oid || loading" @click="runReason">
            {{ reasoning ? '推理中…' : '▶ 运行推理（一致性 + 分类 + 实例检测）' }}
          </button>
        </div>

        <!-- ===== 命令执行面板：手动语句 + AI 自然语言 → 预览 → 确认执行 ===== -->
        <div class="ov2-panel-h">命令执行 <span class="ov2-hint">Command Console</span></div>
        <div class="ov2-panel-b">
          <div class="ov2-row ov2-mb">
            <button class="ov2-btn ov2-btn-sm" :class="{primary: cmdMode === 'manual'}" @click="switchCmdMode('manual')">手动语句</button>
            <button class="ov2-btn ov2-btn-sm" :class="{primary: cmdMode === 'ai'}" @click="switchCmdMode('ai')">AI 自然语言</button>
          </div>
          <div class="ov2-field">
            <label>{{ cmdMode === 'ai' ? '描述你想做的操作' : '命令 / SQL / 图语句（危险写库语句将被拦截）' }}</label>
            <textarea v-if="cmdMode === 'ai'" class="ov2-textarea" v-model="aiIntent" rows="3" placeholder="例如：新增类 Customer 继承 Person"></textarea>
            <textarea v-else class="ov2-textarea" v-model="cmdText" rows="3" placeholder="ADD CLASS Customer AS Person"></textarea>
          </div>
          <button class="ov2-btn ov2-btn-sm ov2-full ov2-mt" :disabled="cmdBusy || !oid" @click="previewCommand">
            {{ cmdBusy ? '处理中…' : (cmdMode === 'ai' ? '生成命令预览' : '预览 / 校验语句') }}
          </button>
          <div v-if="cmdPreview" class="ov2-cmd-preview ov2-mt">
            <div class="ov2-cmd-t">命令预览 · 请确认后执行</div>
            <div class="ov2-mono ov2-cmd-code">{{ cmdPreview.command || cmdText }}</div>
            <div v-if="cmdPreview.preview" class="ov2-cmd-line">{{ cmdPreview.preview }}</div>
            <div class="ov2-cmd-line">风险：<span class="ov2-chip" :class="cmdPreview.risk === 'high' ? 'ov2-chip-orange' : ''">{{ cmdPreview.risk || 'low' }}</span></div>
            <button class="ov2-btn ov2-btn-sm ov2-btn-primary ov2-full ov2-mt" :disabled="cmdBusy" @click="executeCommand">确认执行</button>
          </div>
          <div v-if="cmdResult" class="ov2-notice ov2-mt" :style="{borderLeftColor: cmdResult.ok ? '#0f8a5f' : '#e34d59'}">
            <b>{{ cmdResult.ok ? '执行成功' : (cmdResult.blocked ? '已拦截' : '执行结果') }}</b>：{{ cmdResult.message }}
          </div>
        </div>

        <div class="ov2-panel-h">组成要素覆盖度</div>
        <div class="ov2-panel-b">
          <div v-for="c in coverage" :key="c[0]" class="ov2-cov"><span class="ov2-cov-n">{{ c[0] }}</span>
            <span class="ov2-cov-tr"><i :style="{width: c[1] + '%'}"></i></span><span class="ov2-cov-v">{{ c[1] }}%</span></div>
        </div>

        <div class="ov2-panel-h">推理 / 变更日志</div>
        <div class="ov2-panel-b"><div class="ov2-log">
          <div v-for="(l, i) in log" :key="i" :class="logClass(l)">{{ l }}</div>
          <div v-if="!log.length" class="ov2-hint">暂无日志，运行推理后将在此显示分级日志。</div>
        </div></div>
      </aside>
    </div>

    <!-- ==================== 状态栏 ==================== -->
    <footer class="ov2-status">
      <span>空间 <b>{{ currentSpace.name }}</b></span>
      <span>本体 <b>{{ cur?.name || '—' }}</b></span>
      <span>文件 <b>{{ cur?.namespace || '—' }}</b></span>
      <span>类 <b>{{ full.classes.length }}</b></span>
      <span>规则 <b>{{ full.rels.length }}</b></span>
      <span>SWRL <b>{{ rules.length }}</b></span>
      <span>事件 <b>{{ events.length }}</b></span>
      <span>版本 <b>{{ versions[0] ? versionLabel(versions[0]) : '—' }}</b></span>
      <span class="ov2-sp"></span>
      <span><i class="ov2-dot" :style="{background: reasonResult?.consistent === false ? '#e34d59' : '#16a34a'}"></i>
        {{ reasonResult ? (reasonResult.consistent ? '一致' : '冲突') : '未校验' }} · {{ reasoner }}</span>
    </footer>

    <!-- ==================== 阶段 AI 分析面板 ==================== -->
    <transition name="ov2-fade">
      <div v-if="aiPanelOpen" class="ov2-modal-mask" @click.self="aiPanelOpen = false">
        <div class="ov2-modal ov2-ai-modal">
          <div class="ov2-modal-h">
            <b>✨ AI 分析生成 · 阶段 {{ aiPanelStep + 1 }}：{{ process[aiPanelStep]?.name || '领域分析' }}</b>
            <button class="ov2-modal-x" title="关闭" @click="aiPanelOpen = false">×</button>
          </div>
          <div class="ov2-modal-b">
            <div class="ov2-notice" style="border-left-color:#ea580c">输入领域描述 / 需求文本：顶栏已选模型时由大模型抽取术语、角色、关系并生成结论，未选择或调用失败时回落中文规则分析。结果仅作预览，点「应用到阶段」填入草稿后再点「保存阶段」落库。</div>
            <div class="ov2-field ov2-mt"><label>领域描述 / 需求文本</label>
              <textarea class="ov2-textarea" rows="5" v-model="aiInput" placeholder="例如：本系统面向健康管理领域，客户与营养师通过评估建立服务关系，术语包括 Assessment / 服务分层，目标是可复用上层本体……"></textarea>
            </div>
            <div class="ov2-row ov2-mt">
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="aiBusy || !aiInput.trim()" @click="runAiAnalyze">{{ aiBusy ? '分析中…' : '开始分析' }}</button>
              <button class="ov2-btn ov2-btn-sm" @click="aiInput = aiDefaultInput()">填入示例</button>
              <span class="ov2-sp"></span>
              <span v-if="aiResult" class="ov2-hint">置信度 <b class="ov2-orange">{{ aiResult.confidence }}</b> · {{ aiResult.stage_name }}</span>
            </div>
            <template v-if="aiResult">
              <div class="ov2-ai-grid ov2-mt">
                <div class="ov2-ai-card">
                  <div class="ov2-panel-h">阶段说明</div>
                  <div class="ov2-ai-body">{{ aiResult.description }}</div>
                </div>
                <div class="ov2-ai-card">
                  <div class="ov2-panel-h">建模目标 · {{ aiResult.goals.length }}</div>
                  <div class="ov2-ai-body"><div v-for="(g, i) in aiResult.goals" :key="i">· {{ g }}</div></div>
                </div>
                <div class="ov2-ai-card">
                  <div class="ov2-panel-h">术语表 · {{ aiResult.terms.length }}</div>
                  <div class="ov2-ai-body"><span v-for="(t, i) in aiResult.terms" :key="i" class="ov2-chip ov2-mono ov2-ai-chip">{{ t }}</span></div>
                </div>
                <div class="ov2-ai-card">
                  <div class="ov2-panel-h">角色 · {{ aiResult.roles.length }}</div>
                  <div class="ov2-ai-body"><span v-for="(r, i) in aiResult.roles" :key="i" class="ov2-chip ov2-ai-chip">{{ r }}</span>
                    <span v-if="!aiResult.roles.length" class="ov2-hint">未识别到角色</span></div>
                </div>
                <div class="ov2-ai-card">
                  <div class="ov2-panel-h">关系线索 · {{ aiResult.relations.length }}</div>
                  <div class="ov2-ai-body"><div v-for="(r, i) in aiResult.relations" :key="i" class="ov2-mono">{{ r }}</div>
                    <span v-if="!aiResult.relations.length" class="ov2-hint">未识别到关系线索</span></div>
                </div>
                <div class="ov2-ai-card">
                  <div class="ov2-panel-h">可复用上层本体 · {{ aiResult.reusable.length }}</div>
                  <div class="ov2-ai-body"><div v-for="(r, i) in aiResult.reusable" :key="i">· {{ r }}</div></div>
                </div>
              </div>
              <div class="ov2-ai-card ov2-mt">
                <div class="ov2-panel-h">交付物 · {{ aiResult.deliverables.length }}</div>
                <div class="ov2-ai-body"><div v-for="(d, i) in aiResult.deliverables" :key="i">{{ i + 1 }}. {{ d }}</div></div>
              </div>
              <div class="ov2-notice ov2-mt">{{ aiResult.note }}</div>
            </template>
            <div v-else-if="aiBusy" class="ov2-stage ov2-state" style="height: 120px"><div class="ov2-spinner"></div><div>正在分析文本…</div></div>
          </div>
          <div class="ov2-modal-f">
            <button class="ov2-btn ov2-btn-sm" @click="aiPanelOpen = false">关闭</button>
            <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="!aiResult" @click="applyAiResult">应用到阶段（填入草稿）</button>
          </div>
        </div>
      </div>
    </transition>

    <!-- ===== 生命周期 / 治理通用弹窗 ===== -->
    <transition name="ov2-fade">
      <div v-if="mgmtModal" class="ov2-modal-mask" @click.self="closeMgmt">
        <div class="ov2-modal ov2-mgmt-modal">
          <div class="ov2-modal-h">
            <b>{{ mgmtTitle }}</b>
            <button class="ov2-modal-x" title="关闭" @click="closeMgmt">×</button>
          </div>
          <div class="ov2-modal-b">
            <template v-if="mgmtModal === 'space' || mgmtModal === 'ontoCreate' || mgmtModal === 'ontoRename'">
              <div class="ov2-field"><label>名称</label><input class="ov2-input" v-model="mgmtDraft.name" /></div>
              <div class="ov2-row ov2-mt" v-if="mgmtModal !== 'space'">
                <div class="ov2-field" style="flex:1"><label>命名空间</label><input class="ov2-input" v-model="mgmtDraft.namespace" /></div>
                <div class="ov2-field" style="width:110px"><label>作用域</label>
                  <select class="ov2-select" v-model="mgmtDraft.scope"><option value="domain">领域</option><option value="personal">个人</option></select>
                </div>
                <div class="ov2-field" style="width:110px"><label>权威级</label>
                  <select class="ov2-select" v-model="mgmtDraft.authority"><option value="normal">normal</option><option value="high">high</option></select>
                </div>
              </div>
              <div class="ov2-field ov2-mt"><label>说明</label><textarea class="ov2-textarea" rows="2" v-model="mgmtDraft.comment"></textarea></div>
            </template>

            <template v-else-if="mgmtModal === 'ds'">
              <div class="ov2-field"><label>名称</label><input class="ov2-input" v-model="dsDraft.name" placeholder="如 dts-graph" /></div>
              <div class="ov2-field ov2-mt"><label>类型</label>
                <select class="ov2-select" v-model="dsDraft.type"><option value="graph-ref">graph-ref</option><option value="neo4j">neo4j</option></select>
              </div>
              <div class="ov2-field ov2-mt"><label>配置 JSON</label>
                <textarea class="ov2-textarea ov2-code-area" rows="5" v-model="dsDraft.config" placeholder='{"space":"dts"}'></textarea>
              </div>
            </template>

            <template v-else-if="mgmtModal === 'io'">
              <div class="ov2-row ov2-mb">
                <button class="ov2-btn ov2-btn-sm" :class="{primary: ioDraft.mode === 'import'}" @click="ioDraft.mode = 'import'">导入</button>
                <button class="ov2-btn ov2-btn-sm" :class="{primary: ioDraft.mode === 'export'}" @click="ioDraft.mode = 'export'; doExport()">导出</button>
                <span class="ov2-sp"></span>
                <select class="ov2-select ov2-select-sm" v-model="ioDraft.format">
                  <option value="ttl">Turtle (.ttl)</option><option value="yaml">YAML (.yaml)</option>
                </select>
              </div>
              <div class="ov2-notice ov2-mb">导入会向当前本体增量写入类和关系；导出读取当前本体全部 TBox 定义。</div>
              <textarea class="ov2-textarea ov2-code-area" rows="14" v-model="ioDraft.text"
                        :readonly="ioDraft.mode === 'export'" placeholder="在此粘贴 TTL / YAML 内容…"></textarea>
              <div v-if="ioDraft.result" class="ov2-hint ov2-mt">{{ ioDraft.result }}</div>
            </template>

            <template v-else-if="mgmtModal === 'audit'">
              <div v-if="!auditRows.length" class="ov2-empty-sm">暂无审计记录</div>
              <table v-else class="ov2-tbl"><thead><tr><th>时间</th><th>操作</th><th>对象</th><th>名称</th><th>操作人</th><th>详情</th></tr></thead>
                <tbody><tr v-for="a in auditRows" :key="a.id">
                  <td class="ov2-mono">{{ a.created_at }}</td><td>{{ a.op }}</td>
                  <td class="ov2-mono">{{ a.target_type }}#{{ a.target_id }}</td><td>{{ a.target_name }}</td>
                  <td>{{ a.operator }}</td><td>{{ a.detail }}</td>
                </tr></tbody>
              </table>
            </template>

            <template v-else-if="mgmtModal === 'gov'">
              <div class="ov2-row ov2-mb">
                <button class="ov2-btn ov2-btn-sm" :class="{primary: govTab === 'owl'}" @click="openGovernance('owl')">OWL 检查</button>
                <button class="ov2-btn ov2-btn-sm" :class="{primary: govTab === 'foundry'}" @click="openGovernance('foundry')">Foundry 元模型</button>
                <span class="ov2-sp"></span>
                <span class="ov2-chip" :class="govSummary.includes('inconsistent') ? 'ov2-chip-orange' : 'ov2-chip-green'">{{ govSummary || '加载中…' }}</span>
              </div>
              <pre class="ov2-json">{{ govJson }}</pre>
            </template>
          </div>
          <div class="ov2-modal-f">
            <button class="ov2-btn ov2-btn-sm" @click="closeMgmt">关闭</button>
            <template v-if="mgmtModal === 'space' || mgmtModal === 'ontoCreate' || mgmtModal === 'ontoRename' || mgmtModal === 'ds'">
              <button class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="mgmtBusy" @click="saveMgmt">保存</button>
            </template>
            <template v-else-if="mgmtModal === 'io'">
              <button v-if="ioDraft.mode === 'export'" class="ov2-btn ov2-btn-sm" :disabled="!ioDraft.text" @click="copyText">复制</button>
              <button v-if="ioDraft.mode === 'export'" class="ov2-btn ov2-btn-sm" :disabled="!ioDraft.text" @click="downloadText">下载</button>
              <button v-else class="ov2-btn ov2-btn-sm ov2-btn-primary" :disabled="mgmtBusy || !ioDraft.text.trim()" @click="doImport">执行导入</button>
            </template>
          </div>
        </div>
      </div>
    </transition>

    <transition name="ov2-fade"><div v-if="toastMsg" class="ov2-toast">{{ toastMsg }}</div></transition>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import AiContextBar from '../components/AiContextBar.vue'
import { genaiHeaders } from '../utils/aiContext'

/* 开发态走同源 /api 代理，生产沿用当前主机直连；异机部署用 VITE_ONTO_BASE、VITE_RAG_BASE 覆盖 */
const IS_DEV = !!(import.meta.env && import.meta.env.DEV)
const hostOrigin = (port) => {
  try { const u = new URL(window.location.origin); u.port = String(port); return u.origin }
  catch (e) { return 'http://localhost:' + port }
}
const ONTO_BASE = String((import.meta.env && import.meta.env.VITE_ONTO_BASE) || (IS_DEV ? '' : hostOrigin(38105))).replace(/\/+$/, '')
const RAG_BASE = String((import.meta.env && import.meta.env.VITE_RAG_BASE) || (IS_DEV ? '' : hostOrigin(38109))).replace(/\/+$/, '')
function withBase(path) {
  if (path.startsWith('/api/onto')) return ONTO_BASE + path
  if (path.startsWith('/api/rag')) return RAG_BASE + path
  return path
}
async function api(path, options = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const opts = options.body && typeof options.body === 'object' && !(options.body instanceof FormData)
    ? { ...options, body: JSON.stringify(options.body) } : options
  const { headers: extra, ...rest } = opts
  const res = await fetch(withBase(path), {
    ...rest,
    headers: {
      'Content-Type': 'application/json',
      ...genaiHeaders(),
      ...(token ? { Authorization: token } : {}),
      ...(extra || {})
    }
  })
  const body = await res.json().catch(() => ({ code: -1, message: '响应解析失败' }))
  if (!res.ok && body.code === undefined) throw new Error(res.statusText || '请求失败')
  return body
}

/* 左右栏折叠（记忆用户偏好） */
const leftCollapsed = ref(localStorage.getItem('ontov2_left_collapsed') === '1')
const rightCollapsed = ref(localStorage.getItem('ontov2_right_collapsed') === '1')
function togglePanel(side) {
  if (side === 'left') {
    leftCollapsed.value = !leftCollapsed.value
    localStorage.setItem('ontov2_left_collapsed', leftCollapsed.value ? '1' : '0')
  } else {
    rightCollapsed.value = !rightCollapsed.value
    localStorage.setItem('ontov2_right_collapsed', rightCollapsed.value ? '1' : '0')
  }
}

const modules = [
  { key: 'classes', n: '01', name: '实体类 Classes', group: '经典' },
  { key: 'props', n: '02', name: '属性 Attributes', group: '经典' },
  { key: 'relations', n: '03', name: '关系 Relations', group: '经典' },
  { key: 'functions', n: '04', name: '函数术语 Functions', group: '经典' },
  { key: 'constraints', n: '05', name: '依赖约束 Restrictions', group: '经典' },
  { key: 'rules', n: '06', name: '规则 Rules', group: '经典' },
  { key: 'axioms', n: '07', name: '公理 Axioms', group: '经典' },
  { key: 'events', n: '08', name: '事件 Events', group: '经典' },
  { key: 'individuals', n: '09', name: '个体 Individuals', group: '经典' },
  { key: 'time', n: '10', name: '时间 Time', group: '扩展' },
  { key: 'versions', n: '11', name: '版本 Versions', group: '扩展' },
]
const process = ref([
  ['领域分析', '术语 / 关系抽取 · 复用上层本体'],
  ['概念建模', '定类 · 层级 · 属性 · 约束'],
  ['形式化实现', 'OWL 2 / TTL 序列化'],
  ['规则与函数', '自然语言 → SWRL / API 函数'],
  ['推理验证', '一致性 · 分类 · 实例检测'],
  ['版本发布', 'diff · 测试环境 · 回滚'],
  ['系统集成', '实例同步 · Agent / KG 对接'],
].map(([name, desc]) => ({ name, desc })))
const STAGE_KEYS = ['domain_analysis', 'concept_modeling', 'formal_impl', 'rules_functions',
  'reasoning_verify', 'version_release', 'system_integration']
const stageTips = [
  '梳理领域术语、业务边界与建模目标，列出可复用的上层本体与已有词表。',
  '确定核心概念清单与类层级，标注关键属性、关系及基数约束。',
  '选择 OWL 2 构造函数，确定 IRI / 命名空间规范并序列化为 Turtle。',
  '把业务 if-then 规则转写为 SWRL；复杂计算封装为外部 API 函数术语。',
  '运行推理机检查一致性、导出隐含子类，并用示例个体做实例检测。',
  '对比版本 diff，提交测试环境回归，通过后发布生产环境并记录公告。',
  '配置本体到物理数据的映射，同步知识图谱实例并对接 Agent 下游应用。',
]
const REL_FIELDS = [
  { key: 'name', label: '名称', type: 'text' },
  { key: 'subjClass', label: '主体类 / Domain', type: 'text' },
  { key: 'objClass', label: '客体类 / Range', type: 'text' },
  { key: 'cardinality', label: '基数', type: 'select', options: ['one', 'many'] },
  { key: 'comment', label: '说明', type: 'textarea' },
]
const FIELD_MAP = {
  classes: [
    { key: 'name', label: '类名', type: 'text' },
    { key: 'parentName', label: '父类', type: 'text' },
    { key: 'comment', label: '说明', type: 'textarea' },
  ],
  props: REL_FIELDS,
  relations: REL_FIELDS,
  constraints: [
    { key: 'name', label: '约束名', type: 'text' },
    { key: 'ctype', label: '类型', type: 'select', options: ['Cardinality', 'Dependency', 'Disjoint', 'Value Range'] },
    { key: 'expr', label: '形式化表达式', type: 'textarea' },
    { key: 'severity', label: 'Severity', type: 'select', options: ['Violation', 'Warning'] },
  ],
  events: [
    { key: 'name', label: '事件名称', type: 'text' },
    { key: 'kind', label: '事件类型', type: 'text' },
    { key: 'description', label: '变化内容', type: 'textarea' },
    { key: 'rule_ref', label: '触发规则', type: 'text' },
    { key: 'severity', label: '级别', type: 'select', options: ['info', 'ok', 'warn'] },
    { key: 'occurred_at', label: '发生时间', type: 'text' },
  ],
  individuals: [
    { key: 'iri', label: 'IRI', type: 'text' },
    { key: 'type_name', label: '类型（TBox）', type: 'text' },
    { key: 'props', label: '属性值', type: 'textarea' },
    { key: 'note', label: '说明', type: 'textarea' },
  ],
  time: [
    { key: 'name', label: '时间点 / 区间', type: 'text' },
    { key: 'ttype', label: '类型', type: 'select', options: ['Instant', 'Interval'] },
    { key: 'rel', label: 'Allen 关系', type: 'text' },
    { key: 'owner', label: '关联对象', type: 'text' },
    { key: 'pos', label: '轴位置 %', type: 'number' },
    { key: 'width', label: '区间宽度', type: 'number' },
  ],
}
const layouts = [['force', '力导向'], ['grid', '网格'], ['hierarchy', '层次']]
const reasoners = ['HermiT', 'Pellet', 'FaCT++']
const axiomFilters = [['all', '全部'], ['asserted', 'asserted'], ['inferred', 'inferred']]
const filterItems = [['op', '对象属性 Object properties'], ['dp', '数据属性 Datatype properties'],
  ['dt', '数据类型节点 Datatypes'], ['labels', '显示属性标签 Labels']]
const pipeline = ['建模变更', '提交版本', '测试环境验证', '回归测试', '生产发布', '实例迁移']

/* ===== 状态 ===== */
const spaces = ref([]), ontos = ref([]), oid = ref(0), cur = ref(null), ctxSpace = ref(0)
const full = ref({ ontology: {}, classes: [], rels: [], mappings: [] })
const ontoQuery = ref(''), ontoLimit = ref(500)
const ontoTotals = ref({ classes: 0, rels: 0, mappings: 0 })
const module = ref('classes'), step = ref(4), reasoner = ref('HermiT'), env = ref('staging')
const selected = ref('Customer'), selectedEvent = ref(''), selectedVersion = ref('')
const propKind = ref('obj'), ruleView = ref('swrl'), axiomFilter = ref('all'), layout = ref('force')
const inferred = ref(false), degree = ref(0), filters = reactive({ op: true, dp: true, dt: true, labels: true })
const reasonResult = ref(null), shaclResult = ref(null), ruleCheck = ref(null), individualResult = ref(null)
const constraints = ref([]), rules = ref([]), events = ref([]), individuals = ref([]), timeline = ref([]), versions = ref([])
const versionDiff = ref([]), log = ref([]), loading = ref(false), reasoning = ref(false), errorMsg = ref('')
const initialLoading = ref(true)
const toastMsg = ref(''), editRuleId = ref(0), ruleDraft = ref('')
const ruleNameDraft = ref(''), rulePriorityDraft = ref('P1')
const loadedModules = reactive({})
/* 编辑能力状态 */
const editMode = ref(false)
const defs = ref([]), defEditing = ref(false), defDraft = reactive({ title: '', content: '', points: '' })
const stages = ref([]), stageEditing = ref(false), stageDraft = reactive({ name: '', description: '', deliverables: '', status: '未开始' })
const confirmedCandidates = ref([]), stageExtraBusy = ref(false), stageWorkCollapsed = ref(false)
const stageTipOpen = ref(false)
/* 阶段 1 AI 架构师：内嵌 Blueprint 工作台 */
const bpScopeOptions = [
  { key: 'classes', label: '实体类' }, { key: 'properties', label: '属性' },
  { key: 'state_transitions', label: '状态机' }, { key: 'relations', label: '关系' },
  { key: 'constraints', label: '约束' }, { key: 'event_defs', label: '事件' },
  { key: 'rules', label: '规则' }, { key: 'test_individuals', label: '测试个体' },
  { key: 'mappings', label: '物理映射' },
]
const bpDraft = reactive({
  industry: '', upperOntology: '', mode: 'from_scratch', text: '', refSchema: '',
  scopes: bpScopeOptions.map(x => x.key),
})
const blueprint = ref(null), bpBusy = ref(false), bpTab = ref('overview')
const assembleStrategy = ref('merge'), commitBefore = ref(true)
const assembleBusy = ref(false), assembleReceipt = ref(null)
const propRows = ref([]), stateRows = ref([]), eventDefRows = ref([])
const propDraft = reactive({ className: '', name: '', dataType: 'xsd:string', nullable: true, enumValues: '', isStateField: false, comment: '' })
const stateDraft = reactive({ className: '', fromState: '', toState: '', guardExpr: '' })
const eventDefDraft = reactive({ name: '', className: '', triggerType: '属性变更', timeSemantics: 'Instant', payload: '[]', description: '' })
const ruleEcaDraft = reactive({ triggerEventId: 0, actionJson: '{}', validIntervalId: 0 })
const bpTabs = [
  { key: 'overview', label: '架构总览' },
  { key: 'model', label: '阶段 2 · 概念建模' },
  { key: 'logic', label: '阶段 4 · 事件与规则' },
  { key: 'tests', label: '阶段 5 · 测试个体' },
  { key: 'mappings', label: '阶段 7 · 物理映射' },
]
const bpTabSections = computed(() => ({
  model: bpScopeOptions.filter(x => ['classes', 'properties', 'state_transitions', 'relations', 'constraints'].includes(x.key)),
  logic: bpScopeOptions.filter(x => ['event_defs', 'rules'].includes(x.key)),
  tests: bpScopeOptions.filter(x => x.key === 'test_individuals'),
  mappings: bpScopeOptions.filter(x => x.key === 'mappings'),
})[bpTab.value] || [])
const bpSelectedCount = computed(() => {
  let n = 0
  for (const items of Object.values(blueprint.value?.sections || {})) {
    if (Array.isArray(items)) n += items.filter(i => i?.selected).length
  }
  return n
})
const bpCreatedTotal = computed(() => Object.values(assembleReceipt.value?.created || {}).reduce((a, b) => a + b, 0))
const bpSkippedTotal = computed(() => Object.values(assembleReceipt.value?.skipped || {}).reduce((a, b) => a + b, 0))
const bpPrecheckText = computed(() => {
  const p = blueprint.value?.precheck
  if (!p) return ''
  const parts = []
  if (p.errors?.length) parts.push('错误 ' + p.errors.length + ' 项：' + p.errors.slice(0, 2).join('；'))
  if (p.conflicts?.length) parts.push('冲突 ' + p.conflicts.length + ' 项：' + p.conflicts.slice(0, 2).map(x => x.message).join('；'))
  if (p.warnings?.length) parts.push('提醒 ' + p.warnings.length + ' 项：' + p.warnings.slice(0, 2).join('；'))
  return parts.join(' | ')
})
const entityEditable = computed(() => ['classes', 'props', 'relations', 'constraints', 'events', 'individuals', 'time'].includes(module.value))
const entityFormOpen = ref(false), entityMode = ref('create'), entityDraft = reactive({})
const cmdMode = ref('manual'), cmdText = ref(''), aiIntent = ref(''), cmdPreview = ref(null)
const cmdResult = ref(null), cmdBusy = ref(false)
/* 阶段 AI 分析 */
const aiPanelOpen = ref(false), aiInput = ref(''), aiResult = ref(null), aiBusy = ref(false)
const aiPanelStep = ref(0), aiStageResults = reactive({})
/* 数据关系视图 */
const workView = ref('stage')
const datasources = ref([]), dsId = ref(0), dataBusy = ref(false)
const dataMode = ref('physical'), dataGraph = ref({ nodes: [], edges: [] }), dataStats = ref({})
const dataQuery = ref(''), dataLimit = ref(500)
const dataTypeFilter = ref(''), dataRelFilter = ref(''), dataSel = ref(null), dataSelEdge = ref(null)
const mappingFormOpen = ref(false), mapDraft = reactive({ ontoType: '', physicalType: '', kind: 'node' })
const dataHighlight = ref(new Set()), nbDepth = ref(1), nbResult = ref(null), dataPage = ref(1)
/* 组成要素过滤（下拉 + 关键词）：只改可见集合，不改本体定义 */
const filterState = reactive({ kind: '', group: '', status: '', q: '' })
/* 统一检索：全文 / 语义 / RAG / 关键词 */
const aiSearchQ = ref(''), aiSearchHits = ref(null), aiSearchBusy = ref(false), aiSearchTopK = ref(10)
const aiSearchMode = ref('rag')
/* 生命周期 / 治理面板 */
const mgmtModal = ref(''), mgmtBusy = ref(false)
const mgmtDraft = reactive({ name: '', namespace: '', space_id: 0, scope: 'domain', authority: 'normal', comment: '' })
const dsDraft = reactive({ name: '', type: 'graph-ref', config: '{}' })
const ioDraft = reactive({ mode: 'import', format: 'ttl', text: '', result: '' })
const auditRows = ref([])
const govTab = ref('owl'), govData = ref(null)
const mgmtTitle = computed(() => ({
  space: '新建本体空间', ontoCreate: '新建本体', ontoRename: '重命名 / 编辑本体', ds: '新建数据源',
  io: ioDraft.mode === 'import' ? '导入 Turtle / YAML' : '导出 Turtle / YAML',
  audit: '审计日志', gov: govTab.value === 'owl' ? 'OWL 架构检查' : 'Foundry 元模型',
}[mgmtModal.value] || '治理'))
const DATA_COLORS = ['#ea580c', '#2b65cc', '#16a34a', '#7c3aed', '#0891b2', '#c2410c', '#65a30d', '#be185d']
const PAGE_SIZE = 8
let toastTimer = null
let ontoFilterTimer = null, dataFilterTimer = null
watch(ontoQuery, () => {
  clearTimeout(ontoFilterTimer)
  ontoFilterTimer = setTimeout(() => { if (oid.value) reloadOntoWindow() }, 450)
})
watch(dataQuery, () => {
  clearTimeout(dataFilterTimer)
  dataFilterTimer = setTimeout(() => { if (workView.value === 'data' && dsId.value) loadAllData() }, 450)
})

function toast(msg) { toastMsg.value = msg; clearTimeout(toastTimer); toastTimer = setTimeout(() => { toastMsg.value = '' }, 2800) }
function pushLog(msg, cls = 'INFO') {
  log.value = [...log.value, '[' + cls + '] ' + msg]
  if (log.value.length > 60) log.value.shift()
}
function logClass(line) {
  if (line.includes('WARN') || line.includes('ERROR')) return 'ov2-log-warn'
  if (line.includes('INFER')) return 'ov2-log-inf'
  if (line.includes('OK')) return 'ov2-log-ok'
  return ''
}
const currentModuleName = computed(() => modules.find(m => m.key === module.value)?.name || '')
const ontoHasMore = computed(() =>
  ontoTotals.value.classes > full.value.classes.length || ontoTotals.value.rels > full.value.rels.length)
const dataHasMore = computed(() => {
  const t = dataGraph.value.totals || {}
  return !!(t.nodes > (dataGraph.value.nodes || []).length || t.edges > (dataGraph.value.edges || []).length)
})
const currentDef = computed(() => defs.value.find(d => d.def_key === module.value) || null)
const defPoints = computed(() => (currentDef.value?.points || '').split('\n').map(s => s.trim()).filter(Boolean))
const currentStage = computed(() => stages.value[step.value] || process.value[step.value] || { name: '', desc: '' })
const currentGate = computed(() => currentStage.value?.gate || {})
const gatePassedCount = computed(() => (stages.value || []).filter(s => s?.gate?.passed).length)
const candidateTerms = computed(() => {
  try {
    const a = JSON.parse(currentStage.value?.artifacts_json || '{}')
    return [...(a.terms || []), ...(a.roles || [])].filter(Boolean)
  } catch { return [] }
})
const currentArtifactRelations = computed(() => {
  try { return JSON.parse(currentStage.value?.artifacts_json || '{}').relations || [] } catch { return [] }
})
const entityFields = computed(() => FIELD_MAP[module.value] || [])
const entityFormTitle = computed(() => (entityMode.value === 'create' ? '＋ 新增' : '编辑') + currentModuleName.value)
const currentEntity = computed(() => {
  const m = module.value
  if (m === 'classes') return full.value.classes.find(c => c.name === selected.value) || null
  if (m === 'props' || m === 'relations') return full.value.rels.find(r => r.name === selected.value) || null
  if (m === 'constraints') return constraints.value.find(c => c.name === selected.value) || null
  if (m === 'events') return events.value.find(e => e.event_code === selectedEvent.value) || events.value[0] || null
  if (m === 'individuals') return individuals.value.find(n => n.iri === selected.value) || null
  if (m === 'time') return timeline.value.find(n => n.owner === selected.value || n.name === selected.value) || null
  return null
})
const currentSpace = computed(() => spaces.value.find(s => s.id === ctxSpace.value) || spaces.value[0] || { name: '未选择空间', color: '#ea580c' })
const filteredOntos = computed(() => ontos.value.filter(o => o.space_id === (ctxSpace.value || cur.value?.space_id || 0)))
const classByName = computed(() => Object.fromEntries(full.value.classes.map(c => [c.name, c])))
const selectedClass = computed(() => classByName.value[selected.value] || null)
const relsOfSelected = computed(() => full.value.rels.filter(r => r.subj_class === selected.value || r.obj_class === selected.value))
const inferredOfSelected = computed(() => (reasonResult.value?.inferred || []).find(x => x.name === selected.value))

/* ===== 通用请求包装：fatal=true 才升级为全屏错误，其余仅 toast + 日志 ===== */
async function run(task, label, fatal = false) {
  try {
    const result = await task()
    if (fatal) errorMsg.value = ''
    return result
  } catch (e) {
    const msg = e.message || String(e)
    pushLog(label + '失败：' + msg, 'ERROR')
    toast(label + '失败：' + msg)
    if (fatal) errorMsg.value = msg
    return null
  }
}

/* ===== 数据加载 ===== */
async function loadBase() {
  initialLoading.value = true
  cur.value = null
  await run(async () => {
    const [rs, ro] = await Promise.all([api('/api/onto/v2/spaces'), api('/api/onto/v2/ontologies')])
    if (rs.code === 0) spaces.value = rs.data
    if (ro.code === 0) ontos.value = ro.data
    ctxSpace.value = spaces.value[0]?.id || 0
    const first = ontos.value.find(o => o.space_id === ctxSpace.value) || ontos.value[0]
    if (first) await selectOnto(first)
    else pushLog('当前空间暂无本体，请先到旧版页面新建本体', 'WARN')
  }, '加载本体列表', true)
  initialLoading.value = false
}

async function loadOntoWindow() {
  const url = '/api/onto/v2/' + oid.value + '/full?limit=' + ontoLimit.value +
    '&q=' + encodeURIComponent(ontoQuery.value)
  const r = await api(url)
  if (r.code !== 0) throw new Error(r.message || r.detail || '加载失败')
  cur.value = r.data.ontology
  full.value = r.data
  ontoTotals.value = r.data.totals || {
    classes: (r.data.classes || []).length, rels: (r.data.rels || []).length,
    mappings: (r.data.mappings || []).length,
  }
  if (!selected.value || !(r.data.classes || []).some(c => c.name === selected.value)) {
    selected.value = r.data.classes[0]?.name || ''
  }
  return r.data
}
async function selectOnto(o) {
  initialLoading.value = true
  ctxSpace.value = o.space_id || ctxSpace.value
  oid.value = o.id
  try {
    await run(async () => {
      const d = await loadOntoWindow()
      reasonResult.value = null; shaclResult.value = null; ruleCheck.value = null; individualResult.value = null
      versionDiff.value = []
      defEditing.value = false; stageEditing.value = false; entityFormOpen.value = false
      cmdPreview.value = null; cmdResult.value = null
      Object.keys(loadedModules).forEach(k => delete loadedModules[k])
      await Promise.all([loadDefs(), loadStages(), loadStageExtras()])
      pushLog('载入 ontology/' + (cur.value?.namespace || cur.value?.name || o.name), 'INFO')
      pushLog('OWL 2 DL · 窗口 ' + d.classes.length + '/' + ontoTotals.value.classes +
        ' classes · ' + d.rels.length + '/' + ontoTotals.value.rels + ' relations', 'INFO')
      await loadModuleData(module.value)
    }, '加载本体详情', true)
  } finally {
    initialLoading.value = false
  }
}
async function reloadOntoWindow() {
  if (!oid.value) return
  await run(async () => {
    const d = await loadOntoWindow()
    pushLog('本体窗口重算：' + d.classes.length + '/' + ontoTotals.value.classes +
      ' classes · ' + d.rels.length + '/' + ontoTotals.value.rels + ' relations', 'INFO')
    toast('已按服务端条件重新加载本体窗口')
  }, '重新加载本体窗口')
}

/* ===== 生命周期 / 治理 ===== */
async function refreshMeta() {
  const [rs, ro] = await Promise.all([api('/api/onto/v2/spaces'), api('/api/onto/v2/ontologies')])
  if (rs.code === 0) spaces.value = rs.data || []
  if (ro.code === 0) ontos.value = ro.data || []
}
function closeMgmt() { mgmtModal.value = ''; mgmtBusy.value = false }
function openMgmt(kind) {
  ioDraft.result = ''
  if (kind === 'ioImport' || kind === 'ioExport') {
    ioDraft.mode = kind === 'ioImport' ? 'import' : 'export'
    mgmtModal.value = 'io'
    if (ioDraft.mode === 'export') doExport()
    return
  }
  if (kind === 'ds') Object.assign(dsDraft, { name: '', type: 'graph-ref', config: '{}' })
  if (kind === 'space') Object.assign(mgmtDraft, { name: '', comment: '' })
  if (kind === 'ontoCreate') Object.assign(mgmtDraft, {
    name: '', namespace: '', space_id: ctxSpace.value, scope: 'domain', authority: 'normal', comment: '',
  })
  if (kind === 'ontoRename' && cur.value) Object.assign(mgmtDraft, {
    name: cur.value.name || '', namespace: cur.value.namespace || '',
    space_id: cur.value.space_id || ctxSpace.value, scope: cur.value.scope || 'domain',
    authority: cur.value.authority || 'normal', comment: cur.value.comment || '',
  })
  mgmtModal.value = kind
}
async function saveMgmt() {
  const name = mgmtModal.value === 'ds' ? dsDraft.name.trim() : mgmtDraft.name.trim()
  if (!name) return toast('名称不能为空')
  await run(async () => {
    mgmtBusy.value = true
    if (mgmtModal.value === 'space') {
      const r = await api('/api/onto/v2/spaces', { method: 'POST', body: { name: mgmtDraft.name.trim(), comment: mgmtDraft.comment } })
      if (r.code !== 0) throw new Error(r.message || '创建空间失败')
      await refreshMeta()
      ctxSpace.value = r.data?.id || spaces.value[0]?.id || 0
      pushLog('新建空间：' + mgmtDraft.name.trim(), 'OK')
      toast('空间已创建')
    } else if (mgmtModal.value === 'ontoCreate') {
      const body = { name: mgmtDraft.name.trim(), space_id: mgmtDraft.space_id || ctxSpace.value,
        namespace: mgmtDraft.namespace || mgmtDraft.name.trim(), scope: mgmtDraft.scope,
        authority: mgmtDraft.authority, comment: mgmtDraft.comment }
      const r = await api('/api/onto/v2/ontologies', { method: 'POST', body })
      if (r.code !== 0) throw new Error(r.message || '创建本体失败')
      await refreshMeta()
      if (r.data?.id) await selectOnto(r.data)
      pushLog('新建本体：' + body.name, 'OK')
      toast('本体已创建')
    } else if (mgmtModal.value === 'ontoRename') {
      const body = { name: mgmtDraft.name.trim(), space_id: mgmtDraft.space_id || cur.value?.space_id || ctxSpace.value,
        namespace: mgmtDraft.namespace || cur.value?.namespace || mgmtDraft.name.trim(),
        scope: mgmtDraft.scope, authority: mgmtDraft.authority, comment: mgmtDraft.comment }
      const r = await api('/api/onto/v2/ontologies/' + oid.value, { method: 'PUT', body })
      if (r.code !== 0) throw new Error(r.message || '更新本体失败')
      await refreshMeta(); await loadOntoWindow()
      pushLog('更新本体：' + body.name, 'OK')
      toast('本体信息已更新')
    } else if (mgmtModal.value === 'ds') {
      let config = {}
      try { config = JSON.parse(dsDraft.config || '{}') } catch (e) { throw new Error('配置 JSON 格式错误：' + e.message) }
      const r = await api('/api/onto/v2/datasources', { method: 'POST',
        body: { name: dsDraft.name.trim(), type: dsDraft.type, config } })
      if (r.code !== 0) throw new Error(r.message || '创建数据源失败')
      await loadDataSources()
      pushLog('新建数据源：' + dsDraft.name.trim(), 'OK')
      toast('数据源已创建')
    }
    closeMgmt()
  }, '保存治理变更').finally(() => { mgmtBusy.value = false })
}
async function deleteSpace() {
  const s = currentSpace.value
  if (!s?.id) return toast('请先选择空间')
  if (!confirm('确认删除空间「' + s.name + '」？空间下必须没有本体。')) return
  await run(async () => {
    const r = await api('/api/onto/v2/spaces/' + s.id, { method: 'DELETE' })
    if (r.code !== 0) throw new Error(r.message || '删除空间失败')
    await refreshMeta()
    ctxSpace.value = spaces.value[0]?.id || 0
    const first = ontos.value.find(o => o.space_id === ctxSpace.value) || ontos.value[0]
    if (first) await selectOnto(first)
    else { cur.value = null; oid.value = 0; initialLoading.value = false; full.value = { ontology: {}, classes: [], rels: [], mappings: [] } }
    pushLog('删除空间：' + s.name, 'WARN')
    toast('空间已删除')
  }, '删除空间')
}
async function deleteOnto() {
  if (!oid.value || !cur.value) return toast('请先选择本体')
  const name = cur.value.name || ''
  if (!confirm('确认删除本体「' + name + '」？删除前会自动保存快照。')) return
  await run(async () => {
    const r = await api('/api/onto/v2/ontologies/' + oid.value, { method: 'DELETE' })
    if (r.code !== 0) throw new Error(r.message || '删除本体失败')
    await refreshMeta()
    const first = ontos.value.find(o => o.space_id === ctxSpace.value) || ontos.value[0]
    if (first) await selectOnto(first)
    else { cur.value = null; oid.value = 0; initialLoading.value = false; full.value = { ontology: {}, classes: [], rels: [], mappings: [] } }
    pushLog('删除本体：' + name, 'WARN')
    toast('本体已删除')
  }, '删除本体')
}
async function doImport() {
  if (!ioDraft.text.trim()) return toast('请粘贴 TTL / YAML 内容')
  await run(async () => {
    mgmtBusy.value = true
    const r = await api('/api/onto/v2/import', { method: 'POST',
      body: { ontologyId: oid.value, text: ioDraft.text, format: ioDraft.format } })
    if (r.code !== 0) throw new Error(r.message || '导入失败')
    ioDraft.result = '新增 ' + (r.data?.classes || 0) + ' 类 / ' + (r.data?.rels || 0) + ' 关系'
    await reloadAfterEdit()
    pushLog('导入 ' + ioDraft.format.toUpperCase() + '：' + ioDraft.result, 'OK')
    toast('导入完成：' + ioDraft.result)
  }, '导入本体').finally(() => { mgmtBusy.value = false })
}
async function doExport() {
  if (!oid.value) return toast('请先选择本体')
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/export?format=' + ioDraft.format)
    if (r.code !== 0) throw new Error(r.message || '导出失败')
    ioDraft.text = r.data?.text || ''
    ioDraft.result = '已读取 ' + ioDraft.format.toUpperCase() + ' 内容（' + ioDraft.text.length + ' 字符）'
  }, '导出本体')
}
function downloadText() {
  if (!ioDraft.text) return toast('请先读取导出内容')
  const blob = new Blob([ioDraft.text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'ontology-' + oid.value + '.' + (ioDraft.format === 'yaml' ? 'yaml' : 'ttl')
  a.click()
  URL.revokeObjectURL(url)
}
async function copyText() {
  if (!ioDraft.text) return toast('没有可复制的内容')
  try { await navigator.clipboard.writeText(ioDraft.text); toast('已复制到剪贴板') }
  catch (e) { toast('复制失败：' + e.message) }
}
async function loadAudit() {
  if (!oid.value) return toast('请先选择本体')
  await run(async () => {
    const r = await api('/api/onto/v2/audit?oid=' + oid.value + '&limit=200')
    if (r.code !== 0) throw new Error(r.message || '加载审计失败')
    auditRows.value = r.data || []
    mgmtModal.value = 'audit'
  }, '加载审计日志')
}
async function openGovernance(tab) {
  if (!oid.value) return toast('请先选择本体')
  govTab.value = tab
  govData.value = null
  mgmtModal.value = 'gov'
  await run(async () => {
    if (tab === 'owl') {
      const r = await api('/api/onto/v2/owl/' + oid.value + '/check')
      if (r.code !== 0) throw new Error(r.message || 'OWL 检查失败')
      govData.value = r.data
    } else {
      const [m, c] = await Promise.all([
        api('/api/onto/v2/foundry/' + oid.value + '/model'),
        api('/api/onto/v2/foundry/' + oid.value + '/check'),
      ])
      if (m.code !== 0 || c.code !== 0) throw new Error((m.message || c.message) || 'Foundry 加载失败')
      govData.value = { model: m.data, check: c.data }
    }
  }, tab === 'owl' ? 'OWL 架构检查' : '加载 Foundry 元模型')
}
const govSummary = computed(() => {
  const x = govTab.value === 'owl' ? govData.value : govData.value?.check
  if (!x) return ''
  const issues = x.issues || []
  const errors = x.errors ?? issues.filter(i => i.level === 'error').length
  const warnings = x.warnings ?? issues.filter(i => i.level === 'warning').length
  return (x.profile ? x.profile + ' · ' : '') + (x.consistent ? 'consistent' : 'inconsistent') +
    ' · errors ' + errors + ' · warnings ' + warnings
})
const govJson = computed(() => govData.value ? JSON.stringify(govData.value, null, 2) : '')
async function loadMoreOnto() {
  const next = Math.min(5000, ontoLimit.value + 500)
  if (next === ontoLimit.value) return
  ontoLimit.value = next
  await reloadOntoWindow()
}

async function loadModuleData(k) {
  if (loadedModules[k]) return
  if (k === 'constraints' || k === 'classes') await loadConstraints()
  if (k === 'rules' || k === 'functions' || k === 'axioms') await loadRules()
  if (k === 'events' || k === 'classes') await loadEvents()
  if (k === 'individuals' || k === 'props') await loadIndividuals()
  if (k === 'time') await loadTimeline()
  if (k === 'versions') await loadVersions()
  loadedModules[k] = true
}

async function loadConstraints() {
  const r = await api('/api/onto/v2/' + oid.value + '/constraints')
  if (r.code === 0) constraints.value = r.data
}
async function loadRules() {
  const r = await api('/api/onto/v2/' + oid.value + '/rules')
  if (r.code === 0) rules.value = r.data
}
async function loadEvents() {
  const r = await api('/api/onto/v2/' + oid.value + '/events?limit=500')
  if (r.code === 0) events.value = r.data
}
async function loadIndividuals() {
  const r = await api('/api/onto/v2/' + oid.value + '/individuals')
  if (r.code === 0) individuals.value = r.data
}
async function loadTimeline() {
  const r = await api('/api/onto/v2/' + oid.value + '/timeline')
  if (r.code === 0) timeline.value = r.data
}
async function loadVersions() {
  const r = await api('/api/onto/v2/' + oid.value + '/versions')
  if (r.code === 0) {
    versions.value = r.data
    if (versions.value.length) await pickVersion(versions.value[0])
  }
}
async function loadDefs() {
  const r = await api('/api/onto/v2/' + oid.value + '/defs')
  if (r.code === 0) defs.value = r.data
}
async function loadStages() {
  const r = await api('/api/onto/v2/' + oid.value + '/stages/overview')
  if (r.code === 0 && r.data?.length) {
    stages.value = r.data
    process.value = r.data.map(s => ({ name: s.name, desc: s.description }))
    syncCandidates()
  }
}
function syncCandidates() {
  try {
    const a = JSON.parse(currentStage.value?.artifacts_json || '{}')
    const c = a.confirmed
    confirmedCandidates.value = Array.isArray(c) ? c : (c?.classes || [])
    if (a.blueprint) blueprint.value = normalizeBlueprint(a.blueprint)
  } catch { confirmedCandidates.value = [] }
}
async function loadStageExtras() {
  if (!oid.value) return
  const [p, s, e] = await Promise.all([
    api('/api/onto/v2/' + oid.value + '/props'),
    api('/api/onto/v2/' + oid.value + '/state-transitions'),
    api('/api/onto/v2/' + oid.value + '/event-defs'),
  ])
  if (p.code === 0) propRows.value = p.data || []
  if (s.code === 0) stateRows.value = s.data || []
  if (e.code === 0) eventDefRows.value = e.data || []
}

/* ===== 编辑模式：模块定义 / 阶段定义 / 通用 CRUD ===== */
function toggleEditMode() {
  editMode.value = !editMode.value
  if (!editMode.value) { defEditing.value = false; stageEditing.value = false; entityFormOpen.value = false }
  pushLog('编辑模式已' + (editMode.value ? '开启' : '关闭'), 'INFO')
  toast(editMode.value ? '编辑模式已开启：可编辑定义、阶段与各组成要素' : '已退出编辑模式（只读浏览）')
}
function editDef() {
  const d = currentDef.value || {}
  defDraft.title = d.title || currentModuleName.value
  defDraft.content = d.content || ''
  defDraft.points = d.points || ''
  defEditing.value = true
}
async function saveDef() {
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/defs', { method: 'PUT',
      body: { defs: [{ def_key: module.value, title: defDraft.title, content: defDraft.content, points: defDraft.points }] } })
    if (r.code !== 0) throw new Error(r.message || '保存失败')
    defs.value = r.data; defEditing.value = false
    pushLog('保存组成要素定义：' + module.value, 'OK')
    toast('定义已保存')
  }, '保存定义')
}
function editStage() {
  const s = currentStage.value || {}
  stageDraft.name = s.name || ''
  stageDraft.description = s.description || s.desc || ''
  stageDraft.deliverables = s.deliverables || ''
  stageDraft.status = s.status || '未开始'
  stageEditing.value = true
}
async function saveStage() {
  await run(async () => {
    let art = {}
    try { art = JSON.parse(currentStage.value?.artifacts_json || '{}') } catch { art = {} }
    const ai = aiStageResults[STAGE_KEYS[step.value]]
    if (ai?.result && !art.terms) art = { ...ai.result }
    art.confirmed = { classes: confirmedCandidates.value }
    const artifactsJson = JSON.stringify(art)
    const payload = STAGE_KEYS.map((key, i) => ({
      stage_key: key,
      name: i === step.value ? stageDraft.name : (stages.value[i]?.name || process.value[i]?.name || ''),
      description: i === step.value ? stageDraft.description : (stages.value[i]?.description || ''),
      deliverables: i === step.value ? stageDraft.deliverables : (stages.value[i]?.deliverables || ''),
      status: i === step.value ? (stageDraft.status || '进行中') : (stages.value[i]?.status || '未开始'),
      artifacts_json: i === step.value ? artifactsJson : (stages.value[i]?.artifacts_json || '{}'),
      gate_json: stages.value[i]?.gate_json || '{}',
    }))
    const r = await api('/api/onto/v2/' + oid.value + '/stages', { method: 'POST', body: { stages: payload } })
    if (r.code !== 0) throw new Error(r.message || '保存失败')
    stages.value = r.data
    process.value = r.data.map(s => ({ name: s.name, desc: s.description }))
    syncCandidates()
    stageEditing.value = false
    pushLog('保存阶段 ' + (step.value + 1) + ' 定义与交付物', 'OK')
    toast('阶段定义已保存')
  }, '保存阶段')
}

/* ===== 阶段驱动工作台：联动 / 门禁 / 结构化带入 ===== */
function focusStage(i) {
  step.value = i
  syncCandidates()
  const map = ['classes', 'props', '', 'rules', 'individuals', 'versions', '']
  if (i === 2) { toast('阶段 3：请在编辑器中双向编辑 TTL / YAML'); openMgmt('ioExport'); return }
  if (i === 6) { openDataView(); return }
  if (map[i]) gotoModule(map[i])
}
async function runStageGate() {
  await run(async () => {
    const key = STAGE_KEYS[step.value]
    const r = await api('/api/onto/v2/' + oid.value + '/stages/' + key + '/gate', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || '门禁校验失败')
    await loadStages()
    toast(r.data?.passed ? '门禁通过：' + r.data.detail : '门禁未通过：' + r.data?.detail)
  }, '门禁校验')
}
async function advanceStage() {
  const g = currentGate.value
  if (!g.passed) return toast('门禁未通过：' + (g.detail || '请先完成本阶段'))
  if (step.value >= STAGE_KEYS.length - 1) return toast('已是最后阶段')
  focusStage(step.value + 1)
  toast('已进入阶段 ' + (step.value + 1) + '：' + process.value[step.value]?.name)
}
async function stageApply() {
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/stages/' + STAGE_KEYS[step.value] + '/apply', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || '带入失败')
    await Promise.all([loadStages(), loadStageExtras(), reloadAfterEdit()])
    syncCandidates()
    pushLog('阶段产物带入：' + JSON.stringify(r.data), 'OK')
    toast('已带入：' + (r.data.classes || 0) + ' 类 / ' + (r.data.rels || 0) + ' 关系 / ' + (r.data.states || 0) + ' 状态迁移')
  }, '阶段带入')
}
function toggleCandidate(name) {
  const list = [...confirmedCandidates.value]
  const i = list.indexOf(name)
  if (i >= 0) list.splice(i, 1); else list.push(name)
  confirmedCandidates.value = list
}
async function addProp() {
  if (!propDraft.name.trim()) return toast('请填写属性名')
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/props', { method: 'POST', body: { ...propDraft } })
    if (r.code !== 0) throw new Error(r.message || '新增属性失败')
    await loadStageExtras(); await reloadAfterEdit()
    Object.assign(propDraft, { name: '', enumValues: '', comment: '' })
    toast('数据属性已新增')
  }, '新增数据属性')
}
async function addState() {
  if (!stateDraft.toState.trim()) return toast('请填写目标状态')
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/state-transitions', { method: 'POST', body: { ...stateDraft } })
    if (r.code !== 0) throw new Error(r.message || '新增状态迁移失败')
    await loadStageExtras()
    Object.assign(stateDraft, { fromState: '', toState: '', guardExpr: '' })
    toast('状态迁移已新增')
  }, '新增状态迁移')
}
async function addEventDef() {
  if (!eventDefDraft.name.trim()) return toast('请填写事件定义名称')
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/event-defs', { method: 'POST', body: { ...eventDefDraft } })
    if (r.code !== 0) throw new Error(r.message || '新增事件定义失败')
    await loadStageExtras()
    Object.assign(eventDefDraft, { name: '', description: '' })
    toast('事件定义已新增')
  }, '新增事件定义')
}

/* ===== 阶段 AI 分析生成：输入领域描述 → 结构化预览 → 填入 stageDraft ===== */
function aiDefaultInput() {
  const name = cur.value?.name || '领域本体'
  const terms = (full.value.classes || []).slice(0, 8).map(c => c.name).join('、')
  return name + '面向的业务领域：' + name + '的目标、边界与角色待梳理。术语包括：' +
    (terms || '待补充') + '。用户 / 角色：管理员、业务人员、客户。目标：明确建模目标，复用已有上层本体。'
}
function openAiPanel() {
  if (!oid.value) return toast('请先选择本体')
  aiPanelStep.value = step.value
  const key = STAGE_KEYS[step.value]
  const cached = aiStageResults[key]
  aiInput.value = cached?.input || aiDefaultInput()
  aiResult.value = cached?.result || null
  aiPanelOpen.value = true
}
async function runAiAnalyze() {
  if (!aiInput.value.trim()) return toast('请输入领域描述 / 需求文本')
  aiBusy.value = true
  await run(async () => {
    const r = await api('/api/onto/v2/ai-analyze', { method: 'POST', body: {
      stage_key: STAGE_KEYS[aiPanelStep.value], ontology_id: oid.value,
      text: aiInput.value, mode: 'onto'
    } })
    if (r.code !== 0) throw new Error(r.message || r.detail || '分析失败')
    aiResult.value = r.data
    aiStageResults[STAGE_KEYS[aiPanelStep.value]] = { result: r.data, input: aiInput.value }
    pushLog('AI 分析阶段 ' + (aiPanelStep.value + 1) + '：' + r.data.terms.length + ' 术语 / ' +
      r.data.roles.length + ' 角色，置信度 ' + r.data.confidence, 'INFER')
    toast('分析完成：' + r.data.terms.length + ' 个术语 / ' + r.data.roles.length + ' 类角色')
  }, 'AI 分析')
  aiBusy.value = false
}
function applyAiResult() {
  if (!aiResult.value) return
  if (step.value !== aiPanelStep.value) step.value = aiPanelStep.value
  editMode.value = true
  stageDraft.name = stageDraft.name || aiResult.value.stage_name || currentStage.value?.name || ''
  stageDraft.description = aiResult.value.description
  stageDraft.deliverables = (aiResult.value.deliverables || []).join('\n')
  stageDraft.status = stageDraft.status || '进行中'
  stageEditing.value = true
  aiPanelOpen.value = false
  pushLog('AI 结果已填入阶段 ' + (aiPanelStep.value + 1) + ' 草稿，请点「保存阶段」落库', 'OK')
  toast('已填入草稿并进入编辑态，请点击「保存阶段」')
}

/* ===== 阶段 1 AI 架构师：Blueprint 工作台 ===== */
function normalizeBlueprint(bp) {
  if (!bp) return null
  for (const items of Object.values(bp.sections || {})) {
    if (!Array.isArray(items)) continue
    for (const item of items) {
      if (item && typeof item === 'object' && item.selected === undefined) item.selected = true
    }
  }
  return bp
}
function toggleBpScope(key) {
  const i = bpDraft.scopes.indexOf(key)
  if (i >= 0) bpDraft.scopes.splice(i, 1)
  else bpDraft.scopes.push(key)
}
function bpSectionItems(key) {
  const items = blueprint.value?.sections?.[key]
  return Array.isArray(items) ? items : []
}
function bpItemHint(item) {
  const keys = ['parentName', 'className', 'dataType', 'fromState', 'toState', 'subjClass',
    'objClass', 'cardinality', 'ctype', 'triggerType', 'priority', 'type_name', 'physicalType', 'kind']
  return keys.filter(k => item[k]).map(k => k + '=' + item[k]).join(' · ')
}
async function generateBlueprint(acceptAssumptions = false) {
  if (bpDraft.mode === 'reverse') return reverseAnalyze()
  if (!oid.value) return toast('请先选择本体')
  bpBusy.value = true
  await run(async () => {
    const body = {
      industry: bpDraft.industry.trim(), upper_ontology: bpDraft.upperOntology.trim(),
      mode: bpDraft.mode, text: bpDraft.text.trim(), ref_schema: bpDraft.refSchema.trim(),
      scopes: [...bpDraft.scopes], confirm_assumptions: acceptAssumptions,
    }
    const r = await api('/api/onto/v2/' + oid.value + '/ai-blueprint', { method: 'POST', body })
    if (r.code !== 0) throw new Error(r.message || r.detail || '蓝图生成失败')
    blueprint.value = normalizeBlueprint(r.data)
    bpTab.value = 'overview'
    assembleReceipt.value = null
    const count = Object.values(r.data.sections || {}).reduce((n, x) => n + (Array.isArray(x) ? x.length : 0), 0)
    pushLog('阶段 1 Blueprint 生成：' + count + ' 项候选，置信度 ' + r.data.confidence, 'INFER')
    toast('结构化蓝图已生成，请评审后装配')
  }, '生成 Blueprint')
  bpBusy.value = false
}
async function reverseAnalyze() {
  if (!oid.value) return toast('请先选择本体')
  bpDraft.mode = 'reverse'
  bpBusy.value = true
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/ai-reverse-analyze', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || r.detail || '逆向分析失败')
    blueprint.value = normalizeBlueprint(r.data)
    bpTab.value = 'overview'
    assembleReceipt.value = null
    pushLog('存量本体逆向分析：' + (r.data.overview?.summary || '完成'), 'INFER')
    toast('逆向分析完成，已生成缺口诊断与增量建议')
  }, '逆向分析')
  bpBusy.value = false
}
async function assembleBlueprint() {
  if (!blueprint.value || !bpSelectedCount.value) return toast('请先勾选要装配的条目')
  assembleBusy.value = true
  await run(async () => {
    const selected = {}
    for (const [section, items] of Object.entries(blueprint.value.sections || {})) {
      if (!Array.isArray(items)) continue
      const ids = items.filter(i => i?.selected).map(i => i.id).filter(Boolean)
      if (ids.length) selected[section] = ids
    }
    const body = {
      blueprint: blueprint.value, selected, strategy: assembleStrategy.value, stages: [],
      commit_before: commitBefore.value, note: 'AI 蓝图装配 · ' + new Date().toLocaleString('zh-CN'),
    }
    const r = await api('/api/onto/v2/' + oid.value + '/ai-assemble', { method: 'POST', body })
    if (r.code !== 0) throw new Error(r.message || r.detail || '装配失败')
    assembleReceipt.value = r.data
    await Promise.all([loadOntoWindow(), loadStages(), loadStageExtras()])
    pushLog('AI 蓝图装配完成：' + JSON.stringify(r.data.created), 'OK')
    toast(r.data.ok ? '装配完成，后续阶段已标记待复核' : '装配完成但存在失败项，请查看回执')
  }, 'AI 蓝图装配')
  assembleBusy.value = false
}
async function saveBlueprintCandidates() {
  confirmedCandidates.value = bpSectionItems('classes').filter(i => i.selected).map(i => i.name).filter(Boolean)
  await saveStage()
}

/* 后端读接口返回 snake_case，写接口 DTO 使用 camelCase；仅在此处做读取适配。 */
const FORM_FIELD_ALIASES = { parentName: 'parent_name', subjClass: 'subj_class', objClass: 'obj_class' }
function formValueFromEntity(src, key) {
  if (!src) return ''
  const alias = FORM_FIELD_ALIASES[key]
  return src[key] ?? (alias ? src[alias] : '') ?? ''
}
function syncRelExtras(draft, src, mode) {
  if (mode !== 'props' && mode !== 'relations') return
  const raw = src ? (src.nullable ?? 1) : 1
  draft.nullable = !(raw === 0 || raw === false || raw === '0')
  draft.inheritsFrom = src ? (src.inheritsFrom ?? src.inherits_from ?? '') : ''
}
function openEntity(mode) {
  entityMode.value = mode
  const src = mode === 'edit' ? currentEntity.value : null
  const draft = {}
  entityFields.value.forEach(f => {
    let v = formValueFromEntity(src, f.key)
    if (f.type === 'number') v = Number(v || 0)
    draft[f.key] = v
  })
  syncRelExtras(draft, src, module.value)
  if (mode === 'edit' && module.value === 'constraints' && src) draft.ok = !!src.ok
  Object.keys(entityDraft).forEach(k => delete entityDraft[k])
  Object.assign(entityDraft, draft)
  entityFormOpen.value = true
}
function entityPayload() {
  const d = entityDraft
  switch (module.value) {
    case 'classes':
      return { ontologyId: oid.value, name: d.name || '', parentName: d.parentName || '', comment: d.comment || '' }
    case 'props':
    case 'relations':
      return { ontologyId: oid.value, name: d.name || '', subjClass: d.subjClass || '', objClass: d.objClass || '',
        cardinality: d.cardinality || 'many', nullable: d.nullable !== false, inheritsFrom: d.inheritsFrom || '', comment: d.comment || '' }
    case 'constraints':
      return { ontologyId: oid.value, name: d.name || '', ctype: d.ctype || 'Cardinality', expr: d.expr || '',
        severity: d.severity || 'Violation', ok: d.ok !== false }
    case 'events':
      return { name: d.name || '', kind: d.kind || '属性变化', description: d.description || '',
        rule_ref: d.rule_ref || '', severity: d.severity || 'info', occurred_at: d.occurred_at || '' }
    case 'individuals':
      return { iri: d.iri || '', type_name: d.type_name || '', props: d.props || '', note: d.note || '' }
    case 'time':
      return { name: d.name || '', ttype: d.ttype || 'Instant', rel: d.rel || '', owner: d.owner || '',
        pos: Number(d.pos || 0), width: Number(d.width || 10) }
    default:
      return d
  }
}
function entityEndpoint(src) {
  const m = module.value
  if (m === 'classes') return '/api/onto/v2/classes'
  if (m === 'props' || m === 'relations') return '/api/onto/v2/rels'
  if (m === 'constraints') return src?.id
    ? '/api/onto/v2/constraints/' + src.id
    : '/api/onto/v2/' + oid.value + '/constraints'
  return '/api/onto/v2/' + oid.value + '/' + ({ events: 'events', individuals: 'individuals', time: 'timeline' }[m])
}
async function reloadAfterEdit() {
  const r = await api('/api/onto/v2/' + oid.value + '/full')
  if (r.code === 0) { cur.value = r.data.ontology; full.value = r.data }
  Object.keys(loadedModules).forEach(k => delete loadedModules[k])
  await loadModuleData(module.value)
}
async function saveEntity() {
  await run(async () => {
    const m = module.value
    const src = entityMode.value === 'edit' ? currentEntity.value : null
    const base = entityEndpoint(src)
    const body = entityPayload()
    const isConstraintEdit = module.value === 'constraints' && !!src?.id
    const url = isConstraintEdit ? base : (src?.id ? base + '/' + src.id : base)
    const method = src?.id ? 'PUT' : 'POST'
    const r = await api(url, { method, body })
    if (r.code !== 0) throw new Error(r.message || '保存失败')
    entityFormOpen.value = false
    await reloadAfterEdit()
    pushLog((src ? '更新' : '新增') + currentModuleName.value + '：' + (body.name || body.iri || ''), 'OK')
    toast((src ? '已更新' : '已新增') + currentModuleName.value)
  }, '保存元素')
}
async function deleteEntity() {
  const e = currentEntity.value
  if (!e) return toast('请先在左侧 / 列表中选择一个元素')
  if (!confirm('确认删除「' + (e.name || e.iri || e.event_code || e.id) + '」？此操作会同步记录版本快照。')) return
  await run(async () => {
    const m = module.value
    let url
    if (m === 'classes') url = '/api/onto/v2/classes/' + e.id
    else if (m === 'props' || m === 'relations') url = '/api/onto/v2/rels/' + e.id
    else if (m === 'constraints') url = '/api/onto/v2/constraints/' + e.id + '?oid=' + oid.value
    else if (m === 'events') url = '/api/onto/v2/' + oid.value + '/events/' + e.id
    else if (m === 'individuals') url = '/api/onto/v2/' + oid.value + '/individuals/' + e.id
    else url = '/api/onto/v2/' + oid.value + '/timeline/' + e.id
    const r = await api(url, { method: 'DELETE' })
    if (r.code !== 0) throw new Error(r.message || '删除失败')
    await reloadAfterEdit()
    pushLog('删除' + currentModuleName.value + '：' + (e.name || e.iri || e.id), 'WARN')
    toast('已删除')
  }, '删除元素')
}
function gotoDerived(target) {
  gotoModule(target)
  toast('已跳转到' + (target === 'rules' ? '规则' : '类') + '工作区，可通过间接方式编辑派生视图')
}

/* ===== 命令面板 ===== */
function switchCmdMode(m) {
  cmdMode.value = m
  cmdPreview.value = null
  cmdResult.value = null
}
async function previewCommand() {
  if (!oid.value) return toast('请先选择本体')
  cmdBusy.value = true
  await run(async () => {
    if (cmdMode.value === 'ai') {
      if (!aiIntent.value.trim()) throw new Error('请输入自然语言意图')
      const r = await api('/api/onto/v2/ai-command', { method: 'POST', body: { intent: aiIntent.value, mode: 'onto' } })
      if (r.code !== 0) throw new Error(r.message || '生成失败')
      cmdPreview.value = r.data
      cmdText.value = r.data.command
      pushLog('AI 命令预览：' + r.data.command, 'INFER')
      toast('命令已生成，请核对预览后点击「确认执行」')
    } else {
      if (!cmdText.value.trim()) throw new Error('请输入命令语句')
      const r = await api('/api/onto/v2/' + oid.value + '/execute', { method: 'POST',
        body: { command: cmdText.value, confirmed: false, source: 'manual' } })
      cmdResult.value = r.data
      if (r.data?.need_confirm) { cmdPreview.value = r.data; toast('预览完成，请确认后执行') }
      else if (r.data?.blocked) { pushLog('危险语句拦截：' + r.data.message, 'ERROR'); toast('危险语句已拦截') }
      else if (r.data?.ok) { pushLog('命令执行：' + r.data.message, 'OK'); toast(r.data.message); await reloadAfterCommand() }
      else toast(r.data?.message || '命令未识别')
    }
  }, '命令预览')
  cmdBusy.value = false
}
async function executeCommand() {
  const cmd = cmdMode.value === 'ai' ? (cmdPreview.value?.command || cmdText.value) : cmdText.value
  if (!cmd) return toast('请先生成并预览命令')
  cmdBusy.value = true
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/execute', { method: 'POST',
      body: { command: cmd, confirmed: true, source: cmdMode.value } })
    cmdResult.value = r.data
    if (r.data?.ok) {
      pushLog('命令执行成功：' + r.data.message, 'OK')
      toast(r.data.message)
      await reloadAfterCommand()
    } else {
      pushLog('命令执行失败：' + (r.data?.message || ''), 'WARN')
      toast(r.data?.message || '执行失败')
    }
  }, '执行命令')
  cmdBusy.value = false
}
async function reloadAfterCommand() {
  const r = await api('/api/onto/v2/' + oid.value + '/full')
  if (r.code === 0) { cur.value = r.data.ontology; full.value = r.data }
  Object.keys(loadedModules).forEach(k => delete loadedModules[k])
  await loadModuleData(module.value)
  await loadEvents()
}

function gotoModule(k, markLoaded = false) {
  module.value = k
  workView.value = 'stage'
  if (markLoaded) loadedModules[k] = true
  loadModuleData(k)
}
function switchModule(k) {
  pushLog('切换工作区：' + modules.find(m => m.key === k)?.name, 'INFO')
  gotoModule(k)
}

/* ===== 数据关系视图：数据源 → 物理/本体视角 → 统计/图/表格/邻域 ===== */
function parseProps(s) {
  try { const o = JSON.parse(s || '{}'); return o && typeof o === 'object' ? o : {} } catch { return {} }
}
const dataNodes = computed(() => (dataGraph.value.nodes || []).map((n, i) => {
  const p = n.props && typeof n.props === 'object' ? n.props : parseProps(n.props)
  const key = String(n.id ?? i)
  return { key, label: n.name || p['姓名'] || p['名称'] || p.name || key, type: n.type || '节点', props: p }
}))
const dataEdges = computed(() => {
  const keys = new Set(dataNodes.value.map(n => n.key))
  const label = k => dataNodes.value.find(n => n.key === k)?.label || '#' + k
  return (dataGraph.value.edges || []).map((e, i) => {
    const s = String(e.source_id ?? e.from ?? ''), t = String(e.target_id ?? e.to ?? '')
    return { key: String(e.id ?? i), s, t, sLabel: label(s), tLabel: label(t),
      rel: e.rel_type || e.type || '关系',
      props: e.props && typeof e.props === 'object' ? e.props : parseProps(e.props) }
  }).filter(e => keys.has(e.s) && keys.has(e.t))
})
const dataDegree = computed(() => {
  const d = {}
  dataEdges.value.forEach(e => { d[e.s] = (d[e.s] || 0) + 1; d[e.t] = (d[e.t] || 0) + 1 })
  return d
})
const filteredDataNodes = computed(() => dataNodes.value.filter(n => !dataTypeFilter.value || n.type === dataTypeFilter.value))
const filteredDataEdges = computed(() => {
  const keys = new Set(filteredDataNodes.value.map(n => n.key))
  return dataEdges.value.filter(e => keys.has(e.s) && keys.has(e.t) &&
    (!dataRelFilter.value || e.rel === dataRelFilter.value))
})
const dataPageCount = computed(() => Math.max(1, Math.ceil(filteredDataNodes.value.length / PAGE_SIZE)))
const pagedDataNodes = computed(() => filteredDataNodes.value.slice((dataPage.value - 1) * PAGE_SIZE, dataPage.value * PAGE_SIZE))
const GRAPH_NODE_LIMIT = 40
const graphNodes = computed(() => filteredDataNodes.value.slice(0, GRAPH_NODE_LIMIT))
const graphEdges = computed(() => {
  const keys = new Set(graphNodes.value.map(n => n.key))
  return filteredDataEdges.value.filter(e => keys.has(e.s) && keys.has(e.t))
})
const dataPos = computed(() => {
  const pos = {}
  graphNodes.value.forEach((n, i) => {
    const a = i * 2.39996, r = 55 + Math.sqrt(i + 1) * 42
    pos[n.key] = { x: Math.round(360 + Math.cos(a) * r), y: Math.round(150 + Math.sin(a) * r * 0.78) }
  })
  return pos
})
function dataNodeColor(type) {
  const types = [...new Set(dataNodes.value.map(n => n.type))]
  const i = types.indexOf(type)
  return DATA_COLORS[(i < 0 ? 0 : i) % DATA_COLORS.length]
}
function selectDataNode(n) {
  dataSel.value = n
  dataSelEdge.value = null
  nbResult.value = null
  const h = new Set([n.key])
  dataEdges.value.forEach(e => { if (e.s === n.key) h.add(e.t); if (e.t === n.key) h.add(e.s) })
  dataHighlight.value = h
}

async function loadDataSources() {
  await run(async () => {
    const r = await api('/api/onto/v2/datasources')
    if (r.code !== 0) throw new Error(r.message || '加载数据源失败')
    datasources.value = r.data || []
    if (!dsId.value && datasources.value.length) {
      const graphRef = datasources.value.find(d => d.type === 'graph-ref')
      dsId.value = (graphRef || datasources.value[0]).id
    }
    pushLog('数据源加载完成：' + datasources.value.length + ' 个', 'INFO')
  }, '加载数据源')
}
async function saveMapping() {
  if (!mapDraft.ontoType.trim() || !mapDraft.physicalType.trim()) return toast('请填写本体类型和物理类型')
  await run(async () => {
    const r = await api('/api/onto/v2/mappings', { method: 'POST', body: {
      ontologyId: oid.value, ontoType: mapDraft.ontoType.trim(),
      physicalType: mapDraft.physicalType.trim(), kind: mapDraft.kind,
    } })
    if (r.code !== 0) throw new Error(r.message || '新增映射失败')
    const label = mapDraft.ontoType.trim() + ' → ' + mapDraft.physicalType.trim()
    await reloadAfterEdit()
    mappingFormOpen.value = false
    Object.assign(mapDraft, { ontoType: '', physicalType: '', kind: 'node' })
    pushLog('新增映射：' + label, 'OK')
    toast('映射已新增')
  }, '新增映射')
}
async function deleteMapping(m) {
  if (!confirm('确认删除映射「' + m.onto_type + ' → ' + m.physical_type + '」？')) return
  await run(async () => {
    const r = await api('/api/onto/v2/mappings/' + m.id, { method: 'DELETE' })
    if (r.code !== 0) throw new Error(r.message || '删除映射失败')
    await reloadAfterEdit()
    pushLog('删除映射：' + m.onto_type + ' → ' + m.physical_type, 'WARN')
    toast('映射已删除')
  }, '删除映射')
}
async function loadDataGraph() {
  await run(async () => {
    const qs = 'ds=' + dsId.value + '&limit=' + dataLimit.value +
      '&q=' + encodeURIComponent(dataQuery.value) +
      '&type=' + encodeURIComponent(dataTypeFilter.value || '')
    const path = dataMode.value === 'view'
      ? '/api/onto/v2/' + oid.value + '/view-graph?' + qs
      : '/api/onto/v2/graph-data?' + qs
    const r = await api(path)
    if (r.code !== 0) throw new Error(r.message || '加载图数据失败')
    dataGraph.value = r.data || { nodes: [], edges: [] }
    dataSel.value = null; dataSelEdge.value = null; dataHighlight.value = new Set()
  }, '加载图数据')
}
async function loadMoreData() {
  const next = Math.min(5000, dataLimit.value + 500)
  if (next === dataLimit.value) return
  dataLimit.value = next
  await loadDataGraph()
}
async function loadDataStats() {
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/data-stats?ds=' + dsId.value +
      '&view=' + (dataMode.value === 'view' ? 1 : 0))
    if (r.code !== 0) throw new Error(r.message || '加载统计失败')
    dataStats.value = r.data || {}
  }, '加载数据统计')
}
async function loadAllData() {
  if (!dsId.value || !oid.value) return
  dataBusy.value = true
  await Promise.all([loadDataGraph(), loadDataStats()])
  nbResult.value = null
  dataBusy.value = false
}
async function openDataView() {
  workView.value = 'data'
  if (!oid.value) return toast('请先选择本体')
  if (!datasources.value.length) await loadDataSources()
  if (dsId.value) await loadAllData()
}
/* ===== 要素检索视图：跨模块下拉过滤 + AI 自然语言检索 ===== */
async function openBrowseView() {
  workView.value = 'browse'
  if (!oid.value) return toast('请先选择本体')
  // 确保各组成要素都已加载，供跨模块过滤
  await Promise.all([loadConstraints(), loadRules(), loadEvents(), loadIndividuals(), loadTimeline(), loadVersions()])
}
function applyFilter() {
  pushLog('要素检索：类型=' + (filterState.kind ? kindLabel(filterState.kind) : '全部') +
    ' · 分类=' + (filterState.group || '全部') + ' · 状态=' + (filterState.status || '全部') +
    ' · 命中 ' + filteredElementCount.value + ' 项', 'INFO')
  toast('过滤完成：命中 ' + filteredElementCount.value + ' 项组成要素')
}
function fmtScore(v) {
  const n = Number(v)
  if (!Number.isFinite(n)) return '—'
  return n.toFixed(3).replace(/0+$/, '').replace(/\.$/, '')
}
async function runAiSearch() {
  const q = aiSearchQ.value.trim()
  if (!q) { toast('请输入自然语言问题'); return }
  if (!oid.value) { toast('请先选择本体'); return }
  aiSearchBusy.value = true
  try {
    const r = await api('/api/rag/query', { method: 'POST',
      body: { source_type: 'onto', source_id: oid.value, q,
              top_k: aiSearchTopK.value, mode: aiSearchMode.value } })
    if (r.code !== 0) throw new Error(r.message || r.detail || '检索失败')
    aiSearchHits.value = (r.data && r.data.hits) || []
    pushLog('检索「' + q + '」：命中 ' + aiSearchHits.value.length + ' 项', 'INFO')
    toast(aiSearchHits.value.length ? '检索完成：命中 ' + aiSearchHits.value.length + ' 项' : '检索完成，无命中')
  } catch (e) { toast('AI 检索失败：' + e.message); aiSearchHits.value = null }
  finally { aiSearchBusy.value = false }
}
function gotoAiHit(h) {
  const name = h.title
  if (!name) return
  const cls = full.value.classes.find(c => c.name === name)
  if (cls) {
    gotoModule('classes', true)
    selected.value = name
    pushLog('AI 命中定位到类：' + name, 'INFO')
    toast('已定位到实体类 ' + name)
    return
  }
  const rel = full.value.rels.find(r => r.name === name)
  if (rel) {
    gotoModule('relations', true)
    selected.value = name
    pushLog('AI 命中定位到关系：' + name, 'INFO')
    toast('已定位到关系 ' + name)
    return
  }
  const ind = individualRows.value.find(n => n.iri === name)
  if (ind) {
    gotoModule('individuals', true)
    selected.value = name
    pushLog('AI 命中定位到个体：' + name, 'INFO')
    toast('已定位到个体 ' + name)
  }
}
function selectBrowseRow(r) {
  selected.value = r.name
  const m = r.kind === 'rels' ? 'relations' : r.kind === 'classes' ? 'classes'
    : r.kind === 'individuals' ? 'individuals' : r.kind === 'constraints' ? 'constraints'
    : r.kind === 'rules' ? 'rules' : r.kind === 'events' ? 'events' : r.kind === 'time' ? 'time'
    : r.kind === 'versions' ? 'versions' : 'axioms'
  gotoModule(m)
}
function onDsChange() { dataPage.value = 1; loadAllData() }
function switchDataMode(m) {
  if (dataMode.value === m) return
  dataMode.value = m
  dataPage.value = 1
  nbResult.value = null
  loadAllData()
}
async function runNeighbors() {
  if (!dataSel.value || !dsId.value) return toast('请先选择节点')
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/neighbors?ds=' + dsId.value +
      '&node_id=' + encodeURIComponent(dataSel.value.key) + '&depth=' + nbDepth.value +
      '&view=' + (dataMode.value === 'view' ? 1 : 0))
    if (r.code !== 0) throw new Error(r.message || '邻域查询失败')
    nbResult.value = r.data
    dataHighlight.value = new Set([r.data.center, ...(r.data.neighbors || [])])
    pushLog('邻域查询：' + r.data.center + ' · ' + r.data.depth + ' 级 → ' + r.data.node_count + ' 节点', 'INFO')
    toast('邻域结果：' + r.data.node_count + ' 节点 / ' + r.data.edge_count + ' 边')
  }, '邻域查询')
}
function resetNeighbors() { nbResult.value = null; dataHighlight.value = new Set() }

function onSpaceChange(e) {
  const s = +e.target.value
  ctxSpace.value = s
  const first = ontos.value.find(o => o.space_id === s)
  if (first) selectOnto(first)
  else { cur.value = null; oid.value = 0; initialLoading.value = false; full.value = { ontology: {}, classes: [], rels: [], mappings: [] }; toast('该空间暂无本体') }
}
function onOntoChange(e) {
  const o = ontos.value.find(x => x.id === +e.target.value)
  if (o) selectOnto(o)
}
function onReasonerChange() { pushLog('切换推理机：' + reasoner.value, 'INFO') }
function toggleEnv() {
  env.value = env.value === 'staging' ? 'prod' : 'staging'
  pushLog('环境切换：' + (env.value === 'staging' ? '测试环境' : '生产环境'), 'INFO')
  toast('已切换到' + (env.value === 'staging' ? '测试环境' : '生产环境'))
}

/* ===== 推理 / 校验 ===== */
async function runReason() {
  if (!oid.value) return toast('请先选择本体')
  reasoning.value = true
  pushLog(reasoner.value + ' 开始推理…', 'INFO')
  try {
    const r = await api('/api/onto/v2/reason', { method: 'POST', body: { onto_id: oid.value, reasoner: reasoner.value } })
    if (r.code !== 0) throw new Error(r.message || r.detail || '推理失败')
    reasonResult.value = r.data
    inferred.value = (r.data.inferred || []).length > 0
    step.value = 4
    pushLog('一致性检查：' + (r.data.consistent ? 'consistent' : 'inconsistent'), r.data.consistent ? 'OK' : 'WARN')
    pushLog('分类推理完成：+' + r.data.inferred.length + ' inferred subclasses', 'INFER')
    pushLog('规则命中：' + r.data.rule_hits.length + ' 条启用规则', 'INFO')
    r.data.warnings.forEach(w => pushLog('SHACL：' + w.message, 'WARN'))
    toast(reasoner.value + ' 推理完成 · ' + (r.data.consistent ? '一致' : '存在冲突') + ' · 新增 ' + r.data.inferred.length + ' 条推断子类')
    await loadEvents()
  } catch (e) { pushLog('推理失败：' + e.message, 'ERROR'); toast('推理失败：' + e.message) }
  finally { reasoning.value = false }
}
async function runConsistency() {
  if (!oid.value) return
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/check')
    if (r.code !== 0) throw new Error(r.message || '校验失败')
    r.data.forEach(i => pushLog(i.code + '：' + i.message, i.level === 'error' ? 'WARN' : i.level === 'ok' ? 'OK' : 'INFO'))
    toast('一致性校验完成：' + r.data.filter(x => x.level === 'error').length + ' 项冲突')
  }, '一致性校验')
}
async function validateShacl() {
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/constraints/validate', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || '校验失败')
    shaclResult.value = r.data
    r.data.violations.forEach(v => pushLog('SHACL Violation：' + v.message, 'WARN'))
    r.data.warnings.forEach(w => pushLog('SHACL Warning：' + w.message, 'WARN'))
    if (!r.data.violations.length) pushLog('SHACL 校验通过：' + r.data.passed + '/' + r.data.total, 'OK')
    toast('SHACL 校验：' + r.data.violations.length + ' violation / ' + r.data.warnings.length + ' warning')
  }, 'SHACL 校验')
}

/* ===== SWRL 规则 ===== */
function ruleBody(r, patch = {}) {
  return { rule_code: r.rule_code || '', name: r.name || '', swrl: r.swrl || '',
    priority: r.priority || 'P1', enabled: !!r.enabled, hits: r.hits || 0,
    trigger_event_id: r.trigger_event_id || 0, action_json: r.action_json || '{}',
    valid_interval_id: r.valid_interval_id || 0, ...patch }
}
async function reloadRules() {
  const r = await api('/api/onto/v2/' + oid.value + '/rules')
  if (r.code === 0) rules.value = r.data
}
async function toggleRule(r) {
  await run(async () => {
    const res = await api('/api/onto/v2/' + oid.value + '/rules/' + r.id, { method: 'PUT', body: ruleBody(r, { enabled: !r.enabled }) })
    if (res.code !== 0) throw new Error(res.message || '保存失败')
    await reloadRules()
    pushLog((r.enabled ? '停用' : '启用') + '规则 ' + r.rule_code, r.enabled ? 'WARN' : 'OK')
    toast((r.enabled ? '已停用' : '已启用') + ' ' + r.rule_code + ' · 请重新推理')
  }, '规则启停')
}
function editRule(r) {
  editRuleId.value = r.id
  ruleNameDraft.value = r.name || ''
  rulePriorityDraft.value = r.priority || 'P1'
  ruleDraft.value = r.swrl || ''
  Object.assign(ruleEcaDraft, {
    triggerEventId: r.trigger_event_id || 0,
    actionJson: r.action_json || '{}',
    validIntervalId: r.valid_interval_id || 0,
  })
}
async function saveRule(r) {
  if (!ruleDraft.value.trim()) return toast('表达式不能为空')
  const name = ruleNameDraft.value.trim()
  const priority = rulePriorityDraft.value || 'P1'
  await run(async () => {
    const res = await api('/api/onto/v2/' + oid.value + '/rules/' + r.id, { method: 'PUT',
      body: ruleBody(r, { name, priority, swrl: ruleDraft.value.trim(),
        trigger_event_id: ruleEcaDraft.triggerEventId || 0,
        action_json: ruleEcaDraft.actionJson || '{}',
        valid_interval_id: ruleEcaDraft.validIntervalId || 0 }) })
    if (res.code !== 0) throw new Error(res.message || '保存失败')
    await reloadRules(); editRuleId.value = 0
    pushLog('规则 ' + (r.rule_code || r.name) + ' 已更新（' + priority + '）', 'OK')
    toast('规则已保存 · 请重新运行推理')
  }, '保存规则')
}
async function testRule(r) {
  await run(async () => {
    const res = await api('/api/onto/v2/' + oid.value + '/rules/' + r.id + '/test', { method: 'POST' })
    if (res.code !== 0) throw new Error(res.message || '测试失败')
    pushLog(r.rule_code + ' ' + res.data.message, res.data.passed ? 'OK' : 'WARN')
    toast(res.data.passed ? r.rule_code + ' 单条测试通过 · 命中 ' + res.data.hits : r.rule_code + ' 测试未通过')
    await reloadRules()
  }, '规则单测')
}
async function checkRules() {
  await run(async () => {
    const res = await api('/api/onto/v2/' + oid.value + '/rules/check', { method: 'POST' })
    if (res.code !== 0) throw new Error(res.message || '检测失败')
    ruleCheck.value = res.data
    pushLog('规则冲突检测：' + res.data.message, res.data.conflicts.length ? 'WARN' : 'OK')
    toast(res.data.message)
  }, '规则冲突检测')
}
async function addRule() {
  await run(async () => {
    const res = await api('/api/onto/v2/' + oid.value + '/rules', { method: 'POST',
      body: { name: '新建规则（点击编辑填写）', swrl: 'Class(?x) → Inferred(?x)', priority: 'P2', enabled: false, hits: 0 } })
    if (res.code !== 0) throw new Error(res.message || '创建失败')
    rules.value = res.data
    toast('已新建规则（默认停用，请编辑表达式）')
  }, '新建规则')
}
async function deleteRule(r) {
  if (!confirm('确认删除规则 ' + r.rule_code + '？')) return
  await run(async () => {
    const res = await api('/api/onto/v2/' + oid.value + '/rules/' + r.id, { method: 'DELETE' })
    if (res.code !== 0) throw new Error(res.message || '删除失败')
    await reloadRules(); toast('规则已删除')
  }, '删除规则')
}

/* ===== 个体 / 版本 ===== */
async function runIndividualCheck() {
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/individuals/check', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || '检测失败')
    individualResult.value = r.data
    individuals.value = r.data.results
    pushLog('实例检测：' + r.data.consistent + ' 一致 / ' + r.data.pending + ' 待校验', 'OK')
    toast('实例检测完成：' + r.data.consistent + ' 个一致，' + r.data.pending + ' 个待校验')
  }, '实例检测')
}
function gotoKg() {
  pushLog('跳转知识图谱查看真实 ABox 实例', 'INFO')
  window.dispatchEvent(new CustomEvent('uiwb:goto', { detail: 'kg' }))
}
async function commitVersion() {
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/versions/commit', { method: 'POST', body: { note: '本次会话的建模变更 · ' + new Date().toLocaleString('zh-CN') } })
    if (r.code !== 0) throw new Error(r.message || '提交失败')
    versions.value = r.data.versions
    selectedVersion.value = r.data.version
    await pickVersion({ label: r.data.version })
    gotoModule('versions', true)
    pushLog('提交版本 ' + r.data.version + ' → 测试环境', 'OK')
    toast('已提交 ' + r.data.version + ' · 测试环境验证中')
  }, '提交版本')
}
function versionKey(v) { return v.label || ('v' + v.version_no) }
function versionLabel(v) { return v.label || ('v' + v.version_no) }
const selectedVersionState = computed(() => versions.value.find(v => versionKey(v) === selectedVersion.value)?.state || '')
async function pickVersion(v) {
  selectedVersion.value = versionKey(v)
  const r = await api('/api/onto/v2/' + oid.value + '/versions/' + encodeURIComponent(versionKey(v)) + '/diff')
  if (r.code === 0) versionDiff.value = r.data.diff || []
}
async function releaseVersion() {
  if (!selectedVersion.value) {
    const r = await api('/api/onto/v2/' + oid.value + '/versions')
    if (r.code === 0 && r.data.length) selectedVersion.value = versionKey(r.data[0])
  }
  if (!selectedVersion.value) return toast('请先选择一个版本')
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/versions/' + encodeURIComponent(selectedVersion.value) + '/release', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || '发布失败')
    env.value = 'prod'
    await loadVersions()
    pushLog('发布 ' + r.data.version + ' → 生产环境 · 推理引擎热加载', 'OK')
    toast('已发布到生产环境 · ' + r.data.version)
  }, '发布版本')
}
async function rollbackVersion() {
  if (!selectedVersion.value) return toast('请先选择一个版本')
  if (!confirm('确认回滚到 ' + selectedVersion.value + '？当前数据将先自动保存为新快照。')) return
  await run(async () => {
    const r = await api('/api/onto/v2/' + oid.value + '/versions/' + encodeURIComponent(selectedVersion.value) + '/rollback', { method: 'POST' })
    if (r.code !== 0) throw new Error(r.message || '回滚失败')
    await loadVersions()
    reasonResult.value = null; shaclResult.value = null; ruleCheck.value = null; individualResult.value = null
    await reloadAfterEdit()
    pushLog('已创建回滚任务：' + r.data.version + ' → 测试环境', 'WARN')
    toast('已回滚到 ' + r.data.version)
  }, '回滚版本')
}

/* ===== 派生视图数据 ===== */
function buildTree(classes) {
  const byParent = {}
  classes.forEach(c => { const p = c.parent_name || ''; (byParent[p] = byParent[p] || []).push(c) })
  const out = []
  const walk = (parent, depth, guard) => {
    if (guard > 12) return
    ;(byParent[parent] || []).forEach(c => {
      out.push({ key: c.name, name: c.name, parent: c.parent_name, depth, inferred: false })
      walk(c.name, depth + 1, guard + 1)
    })
  }
  walk('', 0, 0)
  ;(reasonResult.value?.inferred || []).forEach(x => out.push({ key: 'i' + x.name, name: x.name, parent: x.parent, depth: 1, inferred: true }))
  return out
}
const classTree = computed(() => buildTree(full.value.classes))
/* ===== 组成要素浏览器：跨模块统一行模型 → 下拉过滤 + 关键词 ===== */
const ELEMENT_KINDS = [
  { key: 'classes', label: '实体类 Classes' },
  { key: 'rels', label: '关系 / 属性 Relations' },
  { key: 'individuals', label: '实体类对象 Individuals' },
  { key: 'constraints', label: '约束 Constraints' },
  { key: 'rules', label: '规则 Rules' },
  { key: 'axioms', label: '公理 Axioms' },
  { key: 'events', label: '事件 Events' },
  { key: 'time', label: '时间 Time' },
  { key: 'versions', label: '版本 Versions' },
]
const inferredNameSet = computed(() => new Set((reasonResult.value?.inferred || []).map(x => x.name)))
/** 全部组成要素统一成一行行 { kind, name, group(分类), status(状态), desc, ref } */
const elementRows = computed(() => {
  const rows = []
  full.value.classes.forEach(c => rows.push({
    kind: 'classes', key: 'c' + c.id, name: c.name,
    group: c.parent_name || '（顶层类）',
    status: inferredNameSet.value.has(c.name) ? 'inferred' : 'asserted',
    desc: c.comment || '', ref: c,
  }))
  full.value.rels.forEach(r => rows.push({
    kind: 'rels', key: 'r' + r.id, name: r.name,
    group: r.subj_class || '（未定义域）',
    status: r.nullable ? '可空' : '必填',
    desc: `${r.subj_class || '?'} → ${r.obj_class || '?'}${r.comment ? ' · ' + r.comment : ''}`, ref: r,
  }))
  individualRows.value.forEach(n => rows.push({
    kind: 'individuals', key: 'i' + (n.id || n.iri), name: n.iri,
    group: n.type_name || '（未分类）',
    status: n.check_result || '待校验',
    desc: n.props || n.note || '', ref: n,
  }))
  constraints.value.forEach(c => rows.push({
    kind: 'constraints', key: 'k' + c.id, name: c.name,
    group: c.ctype || '—', status: c.ok ? '通过' : '待复核', desc: c.expr || '', ref: c,
  }))
  rules.value.forEach(r => rows.push({
    kind: 'rules', key: 'u' + r.id, name: (r.rule_code || 'r' + r.id).toUpperCase(),
    group: r.priority || 'P0', status: r.enabled ? '已启用' : '已停用', desc: r.name || r.swrl || '', ref: r,
  }))
  axioms.value.forEach((a, i) => rows.push({
    kind: 'axioms', key: 'a' + i, name: a[1], group: a[0], status: a[2], desc: a[1], ref: a,
  }))
  events.value.forEach(e => rows.push({
    kind: 'events', key: 'e' + e.id, name: e.name,
    group: e.kind || '—', status: e.severity || 'info', desc: e.description || '', ref: e,
  }))
  timeline.value.forEach(n => rows.push({
    kind: 'time', key: 't' + n.id, name: n.name,
    group: n.ttype || '—', status: n.rel || '—', desc: n.owner || '', ref: n,
  }))
  versions.value.forEach(v => rows.push({
    kind: 'versions', key: 'v' + v.id, name: versionLabel(v),
    group: v.env || '—', status: v.state || '—', desc: v.note || v.commit_note || '', ref: v,
  }))
  return rows
})
/** 过滤作用域内的行（先按要素类型收窄） */
const scopeRows = computed(() => filterState.kind
  ? elementRows.value.filter(r => r.kind === filterState.kind)
  : elementRows.value)
const filterGroupOptions = computed(() => [...new Set(scopeRows.value.map(r => r.group).filter(Boolean))])
const filterStatusOptions = computed(() => [...new Set(scopeRows.value.map(r => r.status).filter(Boolean))])
const filteredRows = computed(() => {
  const q = filterState.q.trim().toLowerCase()
  return scopeRows.value.filter(r => {
    if (filterState.group && r.group !== filterState.group) return false
    if (filterState.status && r.status !== filterState.status) return false
    if (q && !(`${r.name} ${r.desc} ${r.group} ${r.status}`.toLowerCase().includes(q))) return false
    return true
  })
})
const filteredElementCount = computed(() => filteredRows.value.length)
function kindLabel(k) { return ELEMENT_KINDS.find(x => x.key === k)?.label || k }
function resetFilter() {
  filterState.kind = ''; filterState.group = ''; filterState.status = ''; filterState.q = ''
}
watch(() => filterState.kind, () => { filterState.group = ''; filterState.status = '' })
watch(() => oid.value, () => resetFilter())
const dataProps = computed(() => {
  const keys = new Set()
  individuals.value.forEach(i => (i.props || '').split('·').forEach(p => {
    const k = p.split('=')[0].trim()
    if (k && /^[A-Za-z_]/.test(k)) keys.add(k)
  }))
  return [...keys].map(k => ({ name: k, domain: '示例个体', range: 'xsd:string', feat: 'datatype', ci: 0, n: '由示例个体属性派生' }))
})
const leftProps = computed(() => {
  if (module.value === 'props') return propKind.value === 'obj'
    ? full.value.rels.map(r => ({ name: r.name, domain: r.subj_class, range: r.obj_class }))
    : dataProps.value
  if (module.value === 'relations') return full.value.rels.map(r => ({ name: r.name, domain: r.subj_class, range: r.obj_class }))
  if (module.value === 'constraints') return constraints.value.map(c => ({ name: c.name, domain: c.ctype, range: c.severity }))
  return functions.value.map(f => ({ name: f.name, domain: f.kind, range: f.note.slice(0, 12) }))
})
const functions = computed(() => rules.value.filter(r => r.enabled).map(r => ({
  name: (r.rule_code || 'r' + r.id).toUpperCase() + '()',
  expr: r.swrl || '',
  kind: 'SWRL 规则派生',
  note: r.name || '由启用规则派生的函数术语',
})))
const axioms = computed(() => {
  const list = []
  full.value.classes.forEach(c => { if (c.parent_name) list.push(['SubClassOf', c.name + ' ⊑ ' + c.parent_name, 'asserted']) })
  full.value.rels.forEach(r => {
    list.push(['ObjectPropertyDomain', 'Domain(' + r.name + ') = ' + r.subj_class, 'asserted'])
    list.push(['ObjectPropertyRange', 'Range(' + r.name + ') = ' + r.obj_class, 'asserted'])
  })
  ;(reasonResult.value?.inferred || []).forEach(x => list.push(['SubClassOf', x.name + ' ⊑ ' + x.parent, 'inferred']))
  return list
})
const filteredAxioms = computed(() => axioms.value.filter(a => axiomFilter.value === 'all' || a[2] === axiomFilter.value))
const matrixClasses = computed(() => [...new Set(full.value.rels.flatMap(r => [r.subj_class, r.obj_class]))].slice(0, 8))
function relationBetween(s, t) { return full.value.rels.find(r => r.subj_class === s && r.obj_class === t)?.name || '' }
const selectedEventObj = computed(() => events.value.find(e => e.event_code === selectedEvent.value) || events.value[0])
const individualRows = computed(() => individualResult.value?.results || individuals.value)
function severityChip(s) { return s === 'warn' ? 'ov2-chip-orange' : s === 'ok' ? 'ov2-chip-green' : '' }
function diffChip(d) { return d.startsWith('+') ? 'ov2-chip-green' : d.startsWith('~') ? 'ov2-chip-orange' : '' }

const degreeOf = name => full.value.rels.filter(r => r.subj_class === name || r.obj_class === name).length
// 视图布局只给前 16 个类计算坐标，visibleClasses 必须同步截断，否则 SVG 文本坐标会出现 NaN
const visibleClasses = computed(() => full.value.classes.filter(c => degreeOf(c.name) >= degree.value).slice(0, 16))
const visibleEdges = computed(() => filters.op
  ? full.value.rels.filter(r => visibleClasses.value.some(c => c.name === r.subj_class) && visibleClasses.value.some(c => c.name === r.obj_class))
  : [])
const viewerDatatypes = computed(() => filters.dp || filters.dt
  ? dataProps.value.slice(0, 3).map((d, i) => ({ name: 'xsd:' + (d.name === 'score' ? 'integer' : 'string'), x: 110 + i * 210, y: 340 }))
  : [])
const viewerPos = computed(() => {
  const pos = {}
  const cs = visibleClasses.value
  if (layout.value === 'grid') {
    cs.forEach((c, i) => { pos[c.name] = { x: 110 + (i % 4) * 185, y: 80 + Math.floor(i / 4) * 155 } })
  } else if (layout.value === 'hierarchy') {
    const depthOf = name => {
      let d = 0, n = name, g = 0
      while (n && g++ < 8) { const p = classByName.value[n]?.parent_name; if (!p) break; d++; n = p }
      return d
    }
    const cnt = {}
    cs.forEach(c => { const d = depthOf(c.name); cnt[d] = (cnt[d] || 0) + 1; pos[c.name] = { x: 110 + (cnt[d] - 1) * 165, y: 80 + d * 145 } })
  } else {
    cs.forEach((c, i) => {
      const a = i * 2.39996, r = 105 + Math.sqrt(i + 1) * 66
      pos[c.name] = { x: 380 + Math.cos(a) * r, y: 188 + Math.sin(a) * r * 0.72 }
    })
  }
  return pos
})

const inspectorRows = computed(() => {
  const m = module.value
  if (m === 'classes') {
    const c = classByName.value[selected.value]
    return [['IRI', (cur.value?.namespace || '') + '#' + selected.value, true], ['元素类型', 'owl:Class（TBox）'],
      ['rdfs:comment', c?.comment || '—'], ['SubClass Of', c?.parent_name || 'owl:Thing', true],
      ['Disjoint With', '—'], ['关联公理', relsOfSelected.value.length + ' 条 asserted']]
  }
  if (m === 'rules') {
    const r = rules.value.find(x => (x.rule_code || 'r' + x.id) === selected.value) || rules.value[0]
    return r ? [['规则 ID', (r.rule_code || 'r' + r.id).toUpperCase(), true], ['优先级', r.priority],
      ['状态', r.enabled ? '已启用' : '已停用'], ['累计命中', (r.hits || 0) + ' 次'],
      ['前因', (r.swrl || '').split('→')[0] || '—', true], ['后果', (r.swrl || '').split('→')[1] || '—', true]] : []
  }
  if (m === 'events') {
    const e = selectedEventObj.value
    return e ? [['事件', e.name, true], ['类型', e.kind], ['时间', e.occurred_at, true],
      ['触发规则', e.rule_ref || '—', true], ['变化', e.description]] : []
  }
  if (m === 'versions') {
    const v = versions.value.find(x => versionKey(x) === selectedVersion.value) || versions.value[0]
    return v ? [['版本', versionKey(v), true], ['提交人', 'system'], ['时间', v.created_at, true],
      ['环境', v.env || '—'], ['状态', v.state || '—']] : []
  }
  if (m === 'individuals') {
    const n = individualRows.value.find(x => x.iri === selected.value) || individualRows.value[0]
    return n ? [['IRI', n.iri, true], ['类型', n.type_name, true], ['属性值', n.props],
      ['校验', n.check_result || '—'], ['说明', n.reason || n.note || '—']] : []
  }
  if (m === 'time') return [['时间维度', 'Instant / Interval（Allen 区间）'],
    ['说明', '解释历史事实时必须使用当时有效的规则版本'], ['节点数', timeline.value.length + ' 个']]
  const p = leftProps.value.find(x => x.name === selected.value)
  if (p) return [['名称', p.name, true], ['Domain', p.domain || '—', true], ['Range', p.range || '—', true],
    ['组成要素', currentModuleName.value]]
  return [['元素', selected.value || '—', true], ['组成要素', currentModuleName.value]]
})
const coverage = computed(() => {
  const count = n => n > 0 ? 100 : 0
  return [['类', count(full.value.classes.length)], ['属性', count(full.value.rels.length)],
    ['关系', count(full.value.rels.length)], ['函数', count(functions.value.length)],
    ['约束', constraints.value.length ? Math.round(constraints.value.filter(c => c.ok).length / constraints.value.length * 100) : 0],
    ['规则', rules.value.length ? Math.round(rules.value.filter(r => r.enabled).length / rules.value.length * 100) : 0],
    ['公理', count(axioms.value.length)], ['事件', count(events.value.length)],
    ['个体', individuals.value.length ? Math.round(individuals.value.filter(n => n.check_result === '一致').length / individuals.value.length * 100) : 0],
    ['时间', count(timeline.value.length)], ['版本', count(versions.value.length)]]
})

onMounted(loadBase)
onBeforeUnmount(() => { clearTimeout(toastTimer); clearTimeout(ontoFilterTimer); clearTimeout(dataFilterTimer) })
</script>

<style scoped>
.ov2 { height: 100%; min-height: 0; display: flex; flex-direction: column; background: #fff; color: var(--text-primary); font-size: 12px; }
.ov2 button, .ov2 select, .ov2 input, .ov2 textarea { font-family: inherit; }
.ov2-mono { font-family: ui-monospace, Menlo, Consolas, monospace; }
.ov2-orange { color: #c2410c !important; }
.ov2-green { color: #0f8a5f !important; }
.ov2-hint { color: var(--text-tertiary); font-size: 10.5px; }
.ov2-sp { flex: 1; }
.ov2-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #ea580c; margin-right: 5px; vertical-align: middle; }

/* 顶栏 */
.ov2-top { height: 58px; flex: 0 0 58px; display: flex; align-items: center; gap: 14px; padding: 0 14px;
  border-bottom: 1px solid var(--border); background: #fff; }
.ov2-brand { display: flex; align-items: center; gap: 9px; min-width: 250px; }
.ov2-logo { width: 30px; height: 30px; border-radius: 8px; background: #ea580c; color: #fff; display: grid;
  place-items: center; font-size: 16px; font-weight: 800; }
.ov2-title { font-size: 13px; font-weight: 700; }
.ov2-new { display: inline-block; background: #fff0e4; color: #c2410c; border: 1px solid #f6cfb2; border-radius: 4px;
  font-size: 9px; padding: 1px 5px; margin-left: 5px; vertical-align: middle; }
.ov2-sub { font-size: 10px; color: var(--text-tertiary); margin-top: 2px; }
.ov2-top-tools, .ov2-top-actions { display: flex; align-items: center; gap: 6px; }
.ov2-top-actions { margin-left: auto; }
.ov2-label { font-size: 10.5px; color: var(--text-secondary); }
.ov2-chip { display: inline-flex; align-items: center; gap: 2px; padding: 3px 8px; border: 1px solid var(--border);
  border-radius: 20px; background: #fff; color: var(--text-secondary); font-size: 10.5px; white-space: nowrap; }
.ov2-chip-orange { background: #fff0e4; border-color: #f6cfb2; color: #c2410c; font-weight: 700; }
.ov2-chip-green { background: #e8f7f1; border-color: #b7e5d0; color: #0f8a5f; font-weight: 700; }
.ov2-select { border: 1px solid var(--border); border-radius: 6px; padding: 4px 6px; font-size: 11px; background: #fff; color: var(--text-primary); }
.ov2-select-sm { padding: 2px 5px; }
.ov2-btn { border: 1px solid var(--border); border-radius: 6px; background: #fff; color: var(--text-primary);
  padding: 5px 10px; font-size: 11px; cursor: pointer; }
.ov2-btn:hover:not(:disabled) { background: #fff7f0; border-color: #f6cfb2; color: #c2410c; }
.ov2-btn:disabled { opacity: .5; cursor: not-allowed; }
.ov2-btn-sm { padding: 3px 8px; font-size: 10.5px; }
.ov2-btn-primary { background: #ea580c; border-color: #ea580c; color: #fff; font-weight: 700; }
.ov2-btn-primary:hover:not(:disabled) { background: #c2410c; border-color: #c2410c; color: #fff; }
.ov2-btn-ghost { background: transparent; }
.ov2-btn-ghost.ov2-danger { color: #e34d59; }
.ov2-full { width: 100%; }

/* 上下文栏 */
.ov2-context { height: 36px; flex: 0 0 36px; display: flex; align-items: center; gap: 14px; padding: 0 14px;
  background: #fafbfd; border-bottom: 1px solid var(--border); }
.ov2-ctx-title { font-size: 10.5px; color: var(--text-tertiary); font-weight: 700; }
.ov2-ctx-item { font-size: 10.5px; color: var(--text-secondary); display: inline-flex; align-items: center; gap: 5px; }
.ov2-ctx-item b { color: var(--text-primary); }
.ov2-mgmt { height: 34px; flex: 0 0 34px; gap: 9px; background: #fff; }
.ov2-mgmt-sep { width: 1px; height: 16px; background: var(--border); margin: 0 1px; }
.ov2-code-area { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 11px; line-height: 1.5; }
.ov2-json { margin: 0; background: #f8fafc; border: 1px solid var(--border); border-radius: 6px;
  padding: 10px; max-height: 52vh; overflow: auto; font-size: 11px; line-height: 1.5; white-space: pre-wrap; }
.ov2-mapping { margin: 0 11px 9px; padding: 8px 10px; border: 1px solid #f2dcbf;
  border-radius: 7px; background: #fffaf5; }
.ov2-map-row { display: flex; align-items: center; gap: 8px; padding: 4px 0;
  border-bottom: 1px dashed var(--border-light); }
.ov2-map-row:last-child { border-bottom: 0; }

/* 主体 */
.ov2-body { flex: 1; min-height: 0; display: grid; grid-template-columns: 248px minmax(0, 1fr) 268px; }
.ov2-body.hide-left { grid-template-columns: minmax(0, 1fr) 268px; }
.ov2-body.hide-right { grid-template-columns: 248px minmax(0, 1fr); }
.ov2-body.hide-left.hide-right { grid-template-columns: minmax(0, 1fr); }
.ov2-body.hide-left .ov2-left, .ov2-body.hide-right .ov2-right { display: none; }
.ov2-left, .ov2-right { min-height: 0; overflow-y: auto; background: #fff; }
.ov2-left { border-right: 1px solid var(--border); padding-bottom: 12px; }
.ov2-right { border-left: 1px solid var(--border); }
.ov2-main { min-width: 0; min-height: 0; display: flex; flex-direction: column; background: var(--bg-page); }
.ov2-sec { font-size: 10.5px; font-weight: 700; color: var(--text-secondary); padding: 9px 10px 5px; }
.ov2-sec-row { display: flex; justify-content: space-between; align-items: center; }
.ov2-assets { padding: 0 6px 4px; }
.ov2-asset { display: flex; align-items: center; gap: 6px; padding: 6px 8px; border-radius: 6px; cursor: pointer; }
.ov2-asset:hover { background: var(--bg-soft); }
.ov2-asset.on { background: #fff0e4; box-shadow: inset 3px 0 0 #ea580c; }
.ov2-asset-main { min-width: 0; }
.ov2-asset-t { font-size: 11.5px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ov2-asset-s { font-size: 10px; color: var(--text-tertiary); }
.ov2-mods { padding: 0 5px 6px; }
.ov2-mod { display: flex; align-items: center; gap: 7px; padding: 6px 8px; border-radius: 6px; cursor: pointer;
  font-size: 11.5px; border: 1px solid transparent; margin-bottom: 2px; }
.ov2-mod:hover { background: var(--bg-soft); }
.ov2-mod.on { background: #fff0e4; border-color: #f6cfb2; color: #c2410c; font-weight: 700; box-shadow: inset 3px 0 0 #ea580c; }
.ov2-mod-i { width: 19px; height: 19px; border-radius: 5px; background: #f1f4f9; color: #8b98ab; display: grid;
  place-items: center; font-size: 9px; font-weight: 700; flex: 0 0 19px; }
.ov2-mod.on .ov2-mod-i { background: #ea580c; color: #fff; }
.ov2-mod-x { margin-left: auto; font-size: 9px; color: var(--text-tertiary); }
.ov2-sub { padding: 0 6px 8px; }
.ov2-list-item { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 5px 8px;
  border-radius: 5px; cursor: pointer; }
.ov2-list-item:hover { background: var(--bg-soft); }
.ov2-list-item.on { background: #fff7f0; color: #c2410c; }
.ov2-li-t { font-size: 11px; font-weight: 600; }
.ov2-li-s { font-size: 10px; color: var(--text-tertiary); }
.ov2-tree-node { padding: 4px 6px; cursor: pointer; border-radius: 4px; font-size: 11px; }
.ov2-tree-node:hover { background: var(--bg-soft); }
.ov2-tree-node.on { background: #fff0e4; color: #c2410c; font-weight: 700; }
.ov2-tree-node.inferred { color: #6b46b5; font-style: italic; }
.ov2-tree-arrow { display: inline-block; width: 14px; color: var(--text-tertiary); }
.ov2-tag { margin-left: 4px; font-size: 9px; color: #7c3aed; }
.ov2-notice { background: #f7f9fc; border: 1px solid var(--border); border-left: 3px solid #94a3b8; border-radius: 6px;
  padding: 7px 9px; font-size: 10.5px; line-height: 1.6; color: var(--text-secondary); }
.ov2-left-note { margin: 4px 8px; }
.ov2-left-note-sm { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; font-size: 9.5px; padding: 5px 7px; }
.ov2-tipbar { display: flex; align-items: center; gap: 7px; margin-top: 8px; padding: 5px 9px; cursor: pointer;
  background: #fff8f2; border: 1px solid #f6dcc8; border-left: 3px solid #ea580c; border-radius: 6px;
  font-size: 10.5px; color: var(--text-secondary); }
.ov2-tipbar b { color: #c2410c; flex: 0 0 auto; }
.ov2-tipbar:hover { background: #fff1e6; }
.ov2-tip-text { flex: 1 1 auto; min-width: 0; line-height: 1.6; }
.ov2-tip-text.folded { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ov2-tipbar.open .ov2-tip-text { white-space: normal; }
.ov2-tip-arrow { flex: 0 0 auto; color: #c2410c; font-size: 9px; }
.ov2-empty-sm { font-size: 10.5px; color: var(--text-tertiary); padding: 10px 8px; }

/* 中栏 */
.ov2-flow { display: flex; align-items: center; gap: 3px; padding: 7px 11px; background: #fff;
  border-bottom: 1px solid var(--border); overflow-x: auto; white-space: nowrap; flex: 0 0 auto; }
.ov2-step { display: inline-flex; align-items: center; gap: 5px; border: 1px solid transparent; border-radius: 6px;
  padding: 4px 8px; font-size: 10.5px; color: var(--text-secondary); background: transparent; cursor: pointer; }
.ov2-step:hover { background: #fff7f0; color: #c2410c; }
.ov2-step.on { background: #fff0e4; border-color: #f6cfb2; color: #c2410c; font-weight: 700; }
.ov2-step-n { width: 15px; height: 15px; border-radius: 50%; background: #f1f4f9; color: #8b98ab; display: grid;
  place-items: center; font-size: 9px; font-weight: 700; flex: 0 0 15px; }
.ov2-step.on .ov2-step-n { background: #ea580c; color: #fff; }
.ov2-step.done .ov2-step-n { background: #fff0e4; color: #c2410c; }
.ov2-arrow { color: #cbd5e3; font-size: 11px; }
.ov2-step.gateok .ov2-step-n { background: #dcfce7; color: #15803d; }
.ov2-step-gate { font-size: 10px; font-weight: 700; }
.ov2-step-gate.ok { color: #16a34a; }
.ov2-step-gate.no { color: #ea580c; }
.ov2-stage-workbench { margin-top: 9px; padding: 9px 11px; border: 1px solid var(--border);
  border-radius: 7px; background: #fafbfd; }
.ov2-wrap { flex-wrap: wrap; }
.ov2-cand { display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px;
  border: 1px solid var(--border); border-radius: 12px; background: #fff; font-size: 10.5px; cursor: pointer; }
.ov2-stage { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
.ov2-module { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
.ov2-pad { padding: 12px; background: #fff; overflow-y: auto; }
.ov2-toolbar { display: flex; align-items: center; gap: 8px; padding: 7px 11px; }
.ov2-float { display: inline-flex; align-items: center; gap: 4px; background: #fff; border: 1px solid var(--border);
  border-radius: 6px; padding: 3px 6px; }
.ov2-row { display: flex; align-items: center; gap: 7px; flex-wrap: nowrap; }
.ov2-wrap { flex-wrap: wrap; }
.ov2-mb { margin-bottom: 9px; }
.ov2-mt { margin-top: 9px; }
.ov2-spinner { width: 24px; height: 24px; border: 3px solid #f6cfb2; border-top-color: #ea580c; border-radius: 50%;
  animation: ov2spin .8s linear infinite; }
@keyframes ov2spin { to { transform: rotate(360deg); } }
.ov2-state { align-items: center; justify-content: center; gap: 10px; color: var(--text-secondary); }
.ov2-state-error { color: #e34d59; }
.ov2-state-mark { width: 44px; height: 44px; border-radius: 12px; background: #fff0e4; color: #ea580c; display: grid;
  place-items: center; font-size: 22px; font-weight: 800; }

/* VOWL */
.ov2-viewer-wrap { position: relative; flex: 0 0 300px; border-bottom: 1px solid var(--border); background: #fbfcff; }
.ov2-viewer { width: 100%; height: 100%; display: block; }
.ov2-edge-op { stroke: #2b65cc; stroke-width: 1.6; fill: none; marker-end: url(#ov2-op-arrow); }
.ov2-edge-sc { stroke: #8b95a7; stroke-width: 1.3; fill: none; stroke-dasharray: 4 3; }
.ov2-edge-label { font-size: 10px; fill: #2b65cc; paint-order: stroke; stroke: #fff; stroke-width: 3px; text-anchor: middle; }
.ov2-dt { fill: #eef4e0; stroke: #7fa650; stroke-width: 1.3; }
.ov2-dt-text { font-size: 10px; fill: #405a25; text-anchor: middle; }
.ov2-vc { cursor: pointer; }
.ov2-vc circle { stroke: #fff; stroke-width: 2.5; transition: .15s; }
.ov2-vc:hover circle { stroke: #ea580c; stroke-width: 3.5; }
.ov2-vc.sel circle { stroke: #9a3412; stroke-width: 3.8; }
.ov2-vc text { font-size: 11px; fill: #fff; font-weight: 600; text-anchor: middle; pointer-events: none; }
.ov2-vc .ov2-vc-sub { font-size: 9px; opacity: .85; font-weight: 400; }
.ov2-overlay { position: absolute; left: 10px; bottom: 7px; font-size: 10px; color: #b45309; background: rgba(255,255,255,.85);
  padding: 3px 6px; border-radius: 4px; }
.ov2-editor { flex: 1; min-height: 0; overflow-y: auto; padding: 10px 12px; background: #fff; }
.ov2-kv { display: grid; grid-template-columns: 112px 1fr; gap: 5px 8px; font-size: 11px; line-height: 1.5; }
.ov2-kv > div:nth-child(odd) { color: var(--text-tertiary); }
.ov2-dl { background: #fffaf4; border: 1px solid #f2dcbf; border-radius: 7px; padding: 8px 10px; font-family: ui-monospace, Menlo, monospace;
  font-size: 11px; color: #8a4b12; line-height: 1.7; white-space: pre-wrap; }

/* 表格 / 卡片 */
.ov2-tbl { width: 100%; border-collapse: collapse; font-size: 11px; }
.ov2-tbl th, .ov2-tbl td { border: 1px solid var(--border); padding: 6px 8px; text-align: left; }
.ov2-tbl th { background: var(--bg-soft); color: var(--text-secondary); font-weight: 600; }
.ov2-tbl tr { cursor: pointer; }
.ov2-tbl tr:hover td { background: #fffaf6; }
.ov2-tbl tr.on td { background: #fff0e4; color: #c2410c; }
.ov2-card { border: 1px solid var(--border); border-radius: 7px; padding: 9px 11px; margin-bottom: 8px; cursor: pointer; }
.ov2-card.on { border-color: #f6cfb2; background: #fffdfb; }
.ov2-empty { padding: 24px; text-align: center; color: var(--text-tertiary); font-size: 11px; }
.ov2-panel-h { font-size: 10.5px; font-weight: 700; padding: 8px 10px; background: var(--bg-soft); border-bottom: 1px solid var(--border);
  border-top: 1px solid var(--border); color: var(--text-secondary); }
.ov2-axiom { display: flex; gap: 7px; padding: 4px 2px; border-bottom: 1px dashed var(--border); font-size: 10.5px; }
.ov2-axiom-tag { width: 100px; flex: 0 0 100px; color: var(--text-tertiary); }
.ov2-kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; margin-bottom: 9px; }
.ov2-kpis div { border: 1px solid var(--border); border-radius: 7px; padding: 7px 9px; }
.ov2-kpis b { display: block; font-size: 16px; }
.ov2-kpis span { font-size: 10px; color: var(--text-tertiary); }
.ov2-issue { display: flex; gap: 8px; padding: 5px 7px; border-radius: 5px; font-size: 10.5px; margin-bottom: 4px; }
.ov2-issue-error { background: #fdecee; color: #b42318; }
.ov2-issue-warn { background: #fff7f0; color: #c2410c; }
.ov2-issue-ok { background: #e8f7f1; color: #0f8a5f; }

/* 规则 */
.ov2-rule { border: 1px solid var(--border); border-radius: 7px; background: #fff; margin-bottom: 8px; padding: 9px 11px; }
.ov2-rule.on { border-color: #f6cfb2; background: #fffdfb; }
.ov2-rx { font-family: ui-monospace, Menlo, monospace; font-size: 10.5px; line-height: 1.65; color: #7c4a1d;
  background: #fffaf4; border-radius: 5px; padding: 6px 8px; margin-top: 7px; white-space: pre-wrap; word-break: break-all; }
.ov2-nl { font-size: 11px; color: var(--text-secondary); margin-top: 6px; line-height: 1.6; }
.ov2-textarea { width: 100%; border: 1px solid var(--border); border-radius: 5px; padding: 6px 8px; font-size: 11px;
  font-family: ui-monospace, Menlo, monospace; resize: vertical; }
.ov2-switch { position: relative; width: 28px; height: 16px; display: inline-block; flex: 0 0 28px; }
.ov2-switch input { opacity: 0; width: 0; height: 0; }
.ov2-switch i { position: absolute; inset: 0; background: #cbd5e3; border-radius: 20px; cursor: pointer; transition: .2s; }
.ov2-switch i:before { content: ''; position: absolute; width: 12px; height: 12px; left: 2px; top: 2px; background: #fff;
  border-radius: 50%; transition: .2s; }
.ov2-switch input:checked + i { background: #ea580c; }
.ov2-switch input:checked + i:before { transform: translateX(12px); }

/* 事件 / 时间 / 版本 */
.ov2-event { display: flex; gap: 9px; align-items: center; padding: 7px 4px; border-bottom: 1px dashed var(--border); cursor: pointer; font-size: 11px; }
.ov2-event:hover, .ov2-event.on { background: #fffaf6; }
.ov2-event-t { width: 78px; flex: 0 0 78px; color: var(--text-tertiary); font-size: 10.5px; }
.ov2-event-d { flex: 1; min-width: 0; }
.ov2-event-d b { display: block; color: var(--text-primary); }
.ov2-event-d span { color: var(--text-secondary); font-size: 10px; }
.ov2-taxis { position: relative; height: 76px; margin: 10px 0; border: 1px solid var(--border); border-radius: 7px; background: #fbfcff; }
.ov2-axis { position: absolute; left: 12px; right: 12px; top: 38px; height: 1px; background: #dfe6f0; }
.ov2-tick { position: absolute; top: 32px; width: 9px; height: 9px; border-radius: 50%; background: #ea580c;
  border: 2px solid #fff; box-shadow: 0 0 0 1px #ea580c; cursor: pointer; }
.ov2-tick span { position: absolute; top: 12px; left: 50%; transform: translateX(-50%); white-space: nowrap;
  font-size: 9px; color: var(--text-tertiary); }
.ov2-pipe { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; font-size: 10.5px; margin-bottom: 11px; }
.ov2-pipe-n { border: 1px solid var(--border); border-radius: 5px; background: #fff; padding: 4px 7px; color: var(--text-tertiary); }
.ov2-pipe-n.done { border-color: #f6cfb2; background: #fff7f0; color: #c2410c; font-weight: 700; }
.ov2-pipe-a { color: #cbd5e3; }
.ov2-ver { display: flex; gap: 10px; padding: 8px 10px; border: 1px solid var(--border); border-radius: 7px;
  background: #fff; margin-bottom: 8px; cursor: pointer; }
.ov2-ver:hover { border-color: #f6cfb2; background: #fffdfb; }
.ov2-ver.cur { border-color: #ea580c; box-shadow: 0 0 0 2px #fff0e4; }
.ov2-ver-b { width: 38px; height: 38px; border-radius: 8px; background: #fff0e4; color: #c2410c; display: grid;
  place-items: center; font-size: 11px; font-weight: 700; flex: 0 0 38px; }
.ov2-ver-d { flex: 1; min-width: 0; }
.ov2-ver-d b { font-size: 12px; }
.ov2-ver-d div { font-size: 10px; color: var(--text-tertiary); margin-top: 2px; line-height: 1.5; }

/* 右栏 */
.ov2-panel-b { padding: 8px 10px; border-bottom: 1px solid var(--border); }
.ov2-kv-row { display: flex; justify-content: space-between; gap: 8px; font-size: 10.5px; padding: 3px 0; }
.ov2-kv-row span { color: var(--text-tertiary); flex: 0 0 72px; }
.ov2-kv-row b { font-weight: 500; text-align: right; word-break: break-all; }
.ov2-filter-row { display: flex; align-items: center; justify-content: space-between; font-size: 10.5px; padding: 4px 0; }
.ov2-field { margin-top: 6px; }
.ov2-field label { font-size: 10.5px; color: var(--text-secondary); }
.ov2-field input[type=range] { width: 100%; }
.ov2-reason-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.ov2-reason-grid div { border: 1px solid var(--border); border-radius: 6px; padding: 6px 8px; }
.ov2-reason-grid b { display: block; font-size: 12px; font-variant-numeric: tabular-nums; }
.ov2-reason-grid span { font-size: 10px; color: var(--text-tertiary); }
.ov2-cov { display: flex; align-items: center; gap: 6px; font-size: 10.5px; padding: 2px 0; }
.ov2-cov-n { width: 42px; flex: 0 0 42px; color: var(--text-secondary); }
.ov2-cov-tr { flex: 1; height: 6px; border-radius: 4px; background: #f1f4f9; overflow: hidden; }
.ov2-cov-tr i { display: block; height: 100%; border-radius: 4px; background: #ea580c; }
.ov2-cov-v { width: 28px; text-align: right; color: var(--text-tertiary); font-variant-numeric: tabular-nums; }
.ov2-log { font-family: ui-monospace, Menlo, monospace; font-size: 10px; line-height: 1.7; color: #52627a;
  max-height: 140px; overflow-y: auto; background: #fafbfd; border: 1px solid var(--border); border-radius: 6px; padding: 7px 8px; }
.ov2-log-ok { color: #0f8a5f; }
.ov2-log-inf { color: #7c3aed; }
.ov2-log-warn { color: #c2410c; }

/* 阶段工作区 / 模块定义 / 编辑表单 */
.ov2-stage-work { flex: 0 1 auto; min-height: 0; max-height: min(46vh, 440px); overflow-y: auto;
  padding: 9px 12px; background: #fff; border-bottom: 1px solid var(--border); }
.ov2-stage-work.collapsed { flex: 0 0 auto; max-height: none; overflow: visible; }
.ov2-def-card { flex: 0 0 auto; margin-bottom: 9px; padding: 9px 11px; border: 1px solid #f2dcbf; border-left: 3px solid #ea580c;
  border-radius: 7px; background: #fffaf4; }
.ov2-def-title { font-size: 11.5px; font-weight: 700; color: #9a3412; }
.ov2-def-content { font-size: 10.5px; color: var(--text-secondary); line-height: 1.65; margin-top: 3px; }
.ov2-entity-bar { flex: 0 0 auto; margin-bottom: 9px; padding: 8px 10px; border: 1px dashed #f6cfb2;
  border-radius: 7px; background: #fffdfb; }
.ov2-entity-form { border-top: 1px dashed #f6cfb2; padding-top: 8px; margin-top: 6px; }
.ov2-entity-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 10px; }
.ov2-input { width: 100%; border: 1px solid var(--border); border-radius: 5px; padding: 5px 8px;
  font-size: 11px; background: #fff; color: var(--text-primary); }
.ov2-input-sm { width: 180px; flex-shrink: 0; }
.ov2-w-full { width: 100%; }
.ov2-btn.primary { background: #fff0e4; border-color: #ea580c; color: #c2410c; font-weight: 700; }

/* 命令面板 */
.ov2-cmd-preview { border: 1px solid #f6cfb2; border-radius: 6px; padding: 7px 9px; background: #fffaf4; }
.ov2-cmd-t { font-size: 10px; font-weight: 700; color: #c2410c; margin-bottom: 4px; }
.ov2-cmd-code { font-size: 10px; color: #7c4a1d; background: #fff; border: 1px dashed #f2dcbf; border-radius: 4px;
  padding: 5px 6px; word-break: break-all; line-height: 1.5; }
.ov2-cmd-line { font-size: 10px; color: var(--text-secondary); margin-top: 5px; line-height: 1.5; }

/* 状态栏 / toast */
.ov2-status { height: 28px; flex: 0 0 28px; display: flex; align-items: center; gap: 16px; padding: 0 12px;
  background: #fff; border-top: 1px solid var(--border); font-size: 10px; color: var(--text-tertiary); }
.ov2-status b { color: var(--text-secondary); }
.ov2-toast { position: fixed; right: 24px; bottom: 44px; background: #1a1a1a; color: #fff; padding: 9px 14px;
  border-radius: 8px; font-size: 11px; box-shadow: var(--shadow-lg); z-index: 99; max-width: 420px; }
.ov2-fade-enter-active, .ov2-fade-leave-active { transition: opacity .2s; }
.ov2-fade-enter-from, .ov2-fade-leave-to { opacity: 0; }

/* 阶段 AI 分析面板 */
.ov2-ai-btn { background: #fff7f0; border-color: #f6cfb2; color: #c2410c; font-weight: 700; }
.ov2-ai-btn:hover:not(:disabled) { background: #ea580c; color: #fff; }
.ov2-modal-mask { position: fixed; inset: 0; background: rgba(15, 23, 42, .45); display: grid;
  place-items: center; z-index: 80; padding: 20px; }
.ov2-modal { width: min(880px, 96vw); max-height: 88vh; display: flex; flex-direction: column;
  background: #fff; border-radius: 12px; box-shadow: 0 20px 60px rgba(0, 0, 0, .22); overflow: hidden; }
.ov2-modal-h { display: flex; align-items: center; padding: 12px 16px; background: #fff7f0;
  border-bottom: 1px solid #f6cfb2; color: #9a3412; font-size: 13px; }
.ov2-modal-x { margin-left: auto; border: 0; background: transparent; font-size: 20px;
  line-height: 1; color: #c2410c; cursor: pointer; }
.ov2-modal-b { flex: 1; min-height: 0; overflow-y: auto; padding: 14px 16px; }
.ov2-modal-f { display: flex; justify-content: flex-end; gap: 8px; padding: 10px 16px;
  border-top: 1px solid var(--border); background: #fafbfd; }
.ov2-ai-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
.ov2-ai-card { border: 1px solid #f2dcbf; border-radius: 7px; overflow: hidden; background: #fff; }
.ov2-ai-card .ov2-panel-h { border-top: 0; background: #fff7f0; color: #c2410c; }
.ov2-ai-body { padding: 8px 10px; font-size: 11px; line-height: 1.7; color: var(--text-secondary); }
.ov2-ai-chip { margin: 0 4px 4px 0; }

/* 视图切换 / 数据关系工作台 */
.ov2-viewswitch { display: flex; align-items: center; gap: 6px; padding: 6px 11px; background: #fff;
  border-bottom: 1px solid var(--border); flex: 0 0 auto; }
.ov2-mod-i-view { background: #fff0e4; color: #c2410c; }
.ov2-datawork { flex: 1; min-height: 0; display: flex; flex-direction: column;
  overflow: hidden; background: #fafbfd; }
.ov2-data-toolbar { display: flex; align-items: center; gap: 7px; flex-wrap: wrap;
  padding: 8px 11px; background: #fff; border-bottom: 1px solid var(--border); }
.ov2-data-stats { display: grid; grid-template-columns: repeat(4, 90px) 1fr; gap: 7px; padding: 8px 11px; }
.ov2-data-stats > div { border: 1px solid var(--border); border-radius: 6px;
  background: #fff; padding: 6px 9px; }
.ov2-data-stats b { display: block; font-size: 15px; color: #c2410c; }
.ov2-data-stats span { font-size: 10px; color: var(--text-tertiary); }
.ov2-data-stats .ov2-stat-src { display: flex; align-items: center; gap: 7px; }
.ov2-data-stats .ov2-stat-src b { display: inline; font-size: 11px; color: var(--text-primary); }
.ov2-data-filters { display: flex; align-items: center; gap: 7px; padding: 0 11px 8px; }
.ov2-data-graph { position: relative; flex: 0 0 250px; margin: 0 11px 8px; background: #fff;
  border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
.ov2-data-svg { width: 100%; height: 100%; display: block; }
.ov2-data-edge { stroke: #d6b657; stroke-width: 1.4; opacity: .65; }
.ov2-data-edge.hi { stroke: #ea580c; stroke-width: 2.6; opacity: 1; }
.ov2-data-node { cursor: pointer; }
.ov2-data-node circle { stroke: #fff; stroke-width: 2.5; }
.ov2-data-node.sel circle { stroke: #7c2d12; stroke-width: 4; }
.ov2-data-node.dim { opacity: .28; }
.ov2-data-node text { font-size: 10px; fill: #fff; text-anchor: middle; font-weight: 700; pointer-events: none; }
.ov2-data-empty { position: absolute; inset: 0; display: grid; place-items: center;
  font-size: 11px; color: var(--text-tertiary); }
.ov2-data-lower { flex: 1; min-height: 0; display: grid; grid-template-columns: 1fr 1fr 1fr;
  gap: 8px; padding: 0 11px 11px; overflow: hidden; }
.ov2-data-panel { display: flex; flex-direction: column; min-height: 0; border: 1px solid var(--border);
  border-radius: 7px; background: #fff; overflow: hidden; }
.ov2-data-panel .ov2-panel-h { border-top: 0; }
.ov2-data-scroll { flex: 1; min-height: 0; overflow: auto; }
.ov2-pad-sm { padding: 8px 10px; }
.ov2-pager { display: flex; align-items: center; justify-content: center; gap: 8px;
  padding: 6px; border-top: 1px solid var(--border); }

/* 要素检索（跨模块下拉过滤 + AI RAG） */
.ov2-browse { flex: 1; min-height: 0; display: flex; flex-direction: column;
  overflow: hidden; background: #fafbfd; }
.ov2-browse-q { flex: 1; min-width: 180px; height: 26px; }
.ov2-browse-grid { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 340px;
  gap: 8px; padding: 0 11px 11px; overflow: hidden; }
.ov2-ai-hits { display: flex; flex-direction: column; gap: 7px; }
.ov2-ai-hit { border: 1px solid #f2dcbf; border-left: 3px solid #ea580c; border-radius: 6px;
  padding: 7px 9px; background: #fff; }
.ov2-ai-hit:hover { background: #fffaf6; }
.ov2-ai-body { margin-top: 4px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }

/* 阶段 1 AI 架构师：内嵌 Blueprint 工作台 */
.ov2-step-ai { margin-left: 4px; padding: 0 4px; border-radius: 4px; background: #dbeafe;
  color: #1d4ed8; font-size: 9px; font-weight: 800; }
.ov2-bp { display: flex; flex-direction: column; gap: 9px; }
.ov2-bp-input { padding: 9px 11px; border: 1px solid var(--border); border-radius: 7px; background: #fff; }
.ov2-bp-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 10px; }
.ov2-bp-result { padding: 9px 11px; border: 1px solid #f2dcbf; border-radius: 7px; background: #fffdfb; }
.ov2-bp-tabs { display: flex; flex-wrap: wrap; gap: 4px; }
.ov2-bp-body { max-height: 190px; overflow-y: auto; padding: 2px 4px 2px 0; }
.ov2-bp-overview { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 12px;
  font-size: 11px; line-height: 1.6; }
.ov2-bp-overview > div { padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px; background: #fff; }
.ov2-bp-overview b { display: block; color: var(--text-tertiary); font-size: 10px; }
.ov2-bp-section { margin-bottom: 9px; }
.ov2-bp-item { display: flex; align-items: center; gap: 7px; padding: 4px 6px;
  border-bottom: 1px dashed var(--border); cursor: pointer; }
.ov2-bp-item:hover { background: #fff7f0; }
.ov2-bp-name { flex: 0 0 220px; max-width: 220px; }

/* 窄屏自适应：优先保证中间阶段 / AI 工作区有完整宽度，侧栏按断点收起 */
@media (max-width: 1280px) {
  .ov2-body { grid-template-columns: 220px minmax(0, 1fr) 240px; }
}
@media (max-width: 1024px) {
  .ov2-body { grid-template-columns: 210px minmax(0, 1fr); }
  .ov2-right { display: none; }
}
@media (max-width: 760px) {
  .ov2-top { height: auto; min-height: 58px; flex: 0 0 auto; flex-wrap: wrap; gap: 8px 10px; padding: 8px 10px; }
  .ov2-brand { min-width: 0; flex: 1 1 100%; }
  .ov2-top-tools, .ov2-top-actions { flex-wrap: wrap; margin-left: 0; }
  .ov2-context, .ov2-mgmt { height: auto; min-height: 36px; flex: 0 0 auto; flex-wrap: wrap; gap: 7px 10px; padding: 6px 10px; }
  .ov2-body { grid-template-columns: minmax(0, 1fr); }
  .ov2-left { display: none; }
  .ov2-stage { overflow-y: auto; }
  .ov2-stage-work { max-height: min(52vh, 360px); }
  .ov2-stage-work.collapsed { max-height: none; }
  .ov2-row, .ov2-viewswitch { flex-wrap: wrap; }
  .ov2-kv { grid-template-columns: minmax(0, 1fr); }
  .ov2-kv > div:nth-child(odd) { color: var(--text-tertiary); font-weight: 700; }
  .ov2-entity-grid, .ov2-ai-grid { grid-template-columns: minmax(0, 1fr); }
  .ov2-bp-grid, .ov2-bp-overview { grid-template-columns: minmax(0, 1fr); }
  .ov2-bp-name { flex: 1 1 160px; max-width: none; }
  .ov2-data-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .ov2-data-lower, .ov2-browse-grid { grid-template-columns: minmax(0, 1fr); overflow-y: auto; }
  .ov2-modal-mask { padding: 10px; }
  .ov2-modal { width: 96vw; max-height: 92vh; }
}
</style>
