<template>
  <div class="onx-pane" :class="{ 'onx-q-home': heroMode }">
    <!-- ===== 检索应用栏：搜索 + 子视图导航（首页与结果页常驻） ===== -->
    <div class="onx-qbar">
      <div v-if="!heroMode && view === 'search'" class="onx-qbar-main">
        <template v-if="view === 'search'">
        <button v-if="searched" class="onx-qbar-back" title="返回检索首页" @click="goHome">←</button>
        <div class="onx-qbar-box">
          <span class="onx-qbar-ico"><OnxIcon name="search" :size="15" style="margin:0" /></span>
          <input v-model.trim="q" class="onx-qbar-input"
                 :placeholder="sourceMode === 'file' ? '在这批文件里找什么？如：大额交易上报要求' : '输入业务问题或概念，如：跨境大额交易触发哪些规则？'"
                 @keydown.enter="runSearch()" />
          <span class="onx-qbar-div"></span>
          <select class="onx-qbar-scope" style="max-width:130px" :value="String(spaceId)"
                  title="按本体空间过滤" @change="spaceId = Number($event.target.value)">
            <option value="0">全部空间</option>
            <option v-for="s in spaces" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
          </select>
          <span class="onx-qbar-div"></span>
          <select class="onx-qbar-scope" :value="sourceMode === 'file' ? '__file__' : String(oid)"
                  title="检索范围" @change="onScopeChange($event.target.value)">
            <option v-for="o in spaceOntos" :key="o.id" :value="String(o.id)">{{ o.name }}</option>
            <option value="__file__">上传文件</option>
          </select>
          <span class="onx-qbar-div"></span>
          <div class="onx-mode-tip">
            <select v-model="mode" class="onx-qbar-mode">
              <option v-for="m in modeDefs" :key="m.key" :value="m.key">{{ m.short }}</option>
            </select>
            <div class="onx-mode-tip-card">
              <div class="onx-mode-tip-h">
                <b>{{ modeMeta.short }}</b>
                <span>{{ modeMeta.desc }}</span>
              </div>
              <p class="onx-mode-tip-t">{{ modeMeta.how }}</p>
              <p class="onx-mode-tip-b"><b>适用</b>{{ modeMeta.best }}</p>
            </div>
          </div>
        </div>

        <template v-if="sourceMode === 'file'">
          <label class="onx-btn sm" style="cursor:pointer">
            ＋ 文件
            <input ref="fileInput" type="file" multiple accept=".ttl,.yaml,.yml,.json,.csv,.md,.txt"
                   style="display:none" @change="onFiles" />
          </label>
          <span v-for="f in files" :key="f.name" class="onx-chip green">
            {{ f.name }}<button class="onx-file-x" @click="removeFile(f.name)">×</button>
          </span>
        </template>

        <button class="onx-btn primary onx-qbar-go" :disabled="searching" @click="runSearch()">
          {{ searching ? '检索中…' : '检索' }}
        </button>
        </template>
      </div>

      <div class="onx-qbar-nav">
        <button v-for="v in views" :key="v.key" class="onx-vtab" :class="{ on: view === v.key }"
                @click="view = v.key"><OnxIcon :name="v.icon" :size="14" />{{ v.label }}</button>
        <span class="onx-grow"></span>
        <button v-if="view !== 'search'" class="onx-btn xs" @click="view = 'search'">↑ 去检索</button>
        <template v-if="view === 'search' && !heroMode">
          <span v-if="searched" class="onx-qbar-meta">
            共 {{ hits.length }} 条<span v-if="result?.latencyMs"> · {{ result.latencyMs }} ms</span>
          </span>
          <select v-model.number="hops" class="onx-select sm" title="关系跳数">
            <option v-for="d in hopOptions" :key="d" :value="d">{{ d }} 跳</option>
          </select>
          <select v-model.number="nodeCap" class="onx-select sm" title="局部子图节点上限">
            <option v-for="c in nodeCapOptions" :key="c" :value="c">{{ c ? '≤ ' + c + ' 节点' : '不限节点' }}</option>
          </select>
          <span class="onx-faint">输出</span>
          <select v-model="outView" class="onx-select sm" title="输出形态">
            <option v-for="o in outViews" :key="o.key" :value="o.key">{{ o.label }}</option>
          </select>
        </template>
        <div v-if="view === 'search' && !heroMode" class="onx-qbar-set">
          <button class="onx-qbar-gear" :class="{ on: paramsOpen }" title="检索参数与过滤"
                  @click="paramsOpen = !paramsOpen">
            <OnxIcon name="gear" :size="15" style="margin:0" /><i v-if="activeFilterCount">{{ activeFilterCount }}</i>
          </button>
          <div v-if="paramsOpen" class="onx-qbar-params">
            <div class="onx-qbar-params-h">
              <span>检索参数与过滤</span>
              <button class="onx-qbar-x" @click="paramsOpen = false">×</button>
            </div>
            <div class="onx-q-param">
              <span class="lbl">要素范围</span>
              <div class="onx-q-chips">
                <button v-for="t in elementDefs" :key="t.key" class="onx-q-echip"
                        :class="{ on: selTypes.includes(t.key) }" @click="toggleType(t.key)">{{ t.label }}</button>
              </div>
              <span class="onx-hint">不选表示全部 8 类要素</span>
            </div>
            <div class="onx-q-param">
              <span class="lbl">召回条数</span>
              <select v-model.number="topK" class="onx-select sm" title="后端上限 50 条，默认 10 条">
                <option :value="5">Top 5</option>
                <option :value="8">Top 8</option>
                <option :value="10">Top 10</option>
                <option :value="20">Top 20</option>
                <option :value="30">Top 30</option>
                <option :value="50">Top 50</option>
              </select>
            </div>
            <div class="onx-q-param">
              <span class="lbl">关系跳数</span>
              <select v-model.number="hops" class="onx-select sm" title="命中对象沿对象关系与继承向外扩展的层级，1 跳=直接关联">
                <option v-for="d in hopOptions" :key="d" :value="d">{{ d }} 跳{{ d === 1 ? '（直接关联）' : '' }}</option>
              </select>
              <span class="onx-hint">跳数越多，上下游对象召回越广</span>
            </div>
            <div class="onx-q-param">
              <span class="lbl">节点上限</span>
              <select v-model.number="nodeCap" class="onx-select sm" title="局部子图节点数量上限，0 表示不限">
                <option v-for="c in nodeCapOptions" :key="c" :value="c">{{ c ? '≤ ' + c + ' 节点' : '不限节点' }}</option>
              </select>
            </div>
            <div class="onx-q-param">
              <span class="lbl">最低相关度</span>
              <input v-model.number="minScore" class="onx-input sm" type="number" min="0" max="1" step="0.05" style="width:88px" />
            </div>
            <label class="onx-check-inline" title="调用 38104 bge-reranker-v2-m3 重算相关度">
              <input type="checkbox" v-model="rerankOn" /> Rerank 精排
            </label>
            <label class="onx-check-inline">
              <input type="checkbox" v-model="linkChains" /> 串联上下游关联与规则链
            </label>
            <label v-if="sourceMode === 'file'" class="onx-check-inline">
              <input type="checkbox" v-model="joinOnline" /> 联合在线本体一起检索
            </label>
            <div class="onx-qbar-params-f">
              <button class="onx-link" @click="resetFilters">恢复默认</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ 1. 检索与 AI 分析中心 ============ -->
    <template v-if="view === 'search'">
      <!-- 首页式检索：居中大搜索框，进入结果后收起 -->
      <section v-if="heroMode" class="onx-hero">
        <div class="onx-hero-head">
          <div class="onx-hero-logo"><OnxIcon name="graph" :size="26" :stroke="1.7" style="margin:0" /></div>
          <h2>本体图谱检索</h2>
          <p>用一句话问业务对象、字段关系、防呆约束与推导规则，AI 自动召回要素、串联影响链并给出结论。</p>
        </div>

        <div class="onx-hero-box">
          <template v-if="sourceMode === 'onto'">
            <div ref="ontoBox" class="onx-picker" :class="{ open: ontoPickOpen }">
              <button type="button" class="onx-picker-btn" title="检索范围：点击后可直接输入名称筛选"
                      @click="ontoPickOpen ? closeOntoPick() : openOntoPick()">
                <span class="onx-picker-name">{{ activeOnto?.name || '选择本体' }}</span>
                <span class="onx-picker-arrow">▾</span>
              </button>
              <div v-if="ontoPickOpen" class="onx-picker-pop">
                <div style="display:flex;gap:6px;align-items:center;padding:0 10px 8px">
                  <span class="onx-faint" style="font-size:12px;white-space:nowrap">空间</span>
                  <select class="onx-qbar-mode" style="flex:1" :value="String(spaceId)"
                          title="按本体空间过滤" @change="spaceId = Number($event.target.value)">
                    <option value="0">全部空间</option>
                    <option v-for="s in spaces" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
                  </select>
                </div>
                <input ref="ontoInput" v-model="ontoKw" class="onx-picker-input"
                       placeholder="输入名称筛选本体…"
                       @keydown.esc.stop="closeOntoPick"
                       @keydown.down.prevent="moveOntoHi(1)"
                       @keydown.up.prevent="moveOntoHi(-1)"
                       @keydown.enter.prevent="chooseOnto(ontoFiltered[ontoHi])" />
                <div class="onx-picker-list">
                  <button v-for="(o, i) in ontoFiltered" :key="o.id" type="button" class="onx-picker-item"
                          :class="{ on: o.id === oid, hi: i === ontoHi }"
                          @mouseenter="ontoHi = i" @click="chooseOnto(o)">
                    <span class="onx-picker-onm">{{ o.name }}</span>
                    <span class="onx-picker-ver">{{ o.version ? '已发布' : '未发布' }} · {{ spaceName(o.space_id) }}</span>
                  </button>
                  <div v-if="!ontoFiltered.length" class="onx-picker-empty">没有匹配「{{ ontoKw }}」的本体</div>
                </div>
              </div>
            </div>
            <span class="onx-hero-div"></span>
          </template>
          <input v-model.trim="q" class="onx-hero-input"
                 :placeholder="sourceMode === 'file' ? '在这批文件里找什么？如：大额交易上报要求' : '输入业务问题或概念，如：跨境大额交易触发哪些规则？'"
                 @keydown.enter="runSearch()" />
          <span class="onx-hero-div"></span>
          <div class="onx-mode-tip">
            <select v-model="mode" class="onx-hero-mode">
              <option v-for="m in modeDefs" :key="m.key" :value="m.key">{{ m.short }}</option>
            </select>
            <div class="onx-mode-tip-card">
              <div class="onx-mode-tip-h">
                <b>{{ modeMeta.short }}</b>
                <span>{{ modeMeta.desc }}</span>
              </div>
              <p class="onx-mode-tip-t">{{ modeMeta.how }}</p>
              <p class="onx-mode-tip-b"><b>适用</b>{{ modeMeta.best }}</p>
            </div>
          </div>
          <span class="onx-hero-div"></span>
          <select v-model.number="hops" class="onx-hero-mode" title="关系跳数：命中对象沿对象关系与继承向外扩展的层级，跳数越多分析上下文越广">
            <option v-for="d in hopOptions" :key="d" :value="d">{{ d }} 跳</option>
          </select>
          <select v-model.number="nodeCap" class="onx-hero-mode" title="节点上限：参与扩展与分析的实体类最多多少个，0 表示不限">
            <option v-for="c in nodeCapOptions" :key="c" :value="c">{{ c ? '≤' + c + ' 节点' : '不限节点' }}</option>
          </select>
          <button class="onx-hero-go" :disabled="searching" @click="runSearch()">检索</button>
        </div>

        <div class="onx-hero-sample">
          <span>试试</span>
          <button v-for="e in samples" :key="e" @click="useSample(e)">{{ e }}</button>
        </div>

        <div class="onx-hero-source">
          <div class="onx-seg sm">
            <button :class="{ on: sourceMode === 'onto' }" @click="sourceMode = 'onto'"><OnxIcon name="database" :size="13" />在线本体</button>
            <button :class="{ on: sourceMode === 'file' }" @click="sourceMode = 'file'"><OnxIcon name="box" :size="13" />上传文件</button>
          </div>
          <template v-if="sourceMode === 'onto'">
            <span class="onx-chip blue">{{ activeOnto?.version ? '已发布' : '未发布' }}</span>
          </template>
          <template v-else>
            <label class="onx-btn sm" style="cursor:pointer">
              ＋ 选择文件
              <input ref="fileInput" type="file" multiple accept=".ttl,.yaml,.yml,.json,.csv,.md,.txt"
                     style="display:none" @change="onFiles" />
            </label>
            <span v-for="f in files" :key="f.name" class="onx-chip green">
              {{ f.name }} · {{ fmtSize(f.size) }}
              <button class="onx-file-x" @click="removeFile(f.name)">×</button>
            </span>
            <label class="onx-check-inline">
              <input type="checkbox" v-model="joinOnline" /> 联合在线本体
            </label>
          </template>
          <span class="onx-faint">已装载 {{ corpusCount }}</span>
        </div>

        <div class="onx-hero-stats">
          <span><b>{{ classes.length }}</b>业务对象</span>
          <span><b>{{ rels.length }}</b>对象关系</span>
          <span><b>{{ props.length }}</b>字段属性</span>
          <span><b>{{ constraints.length }}</b>防呆约束</span>
          <span><b>{{ rules.length }}</b>推导规则</span>
        </div>

        <div class="onx-hero-links">
          <button @click="openOut('api')">API 在线调试</button>
          <span>·</span>
          <button @click="openOut('report')">生成分析报告</button>
        </div>
      </section>

      <template v-else>
      <div class="onx-q2">
        <main class="onx-q2-main">
          <!-- 形态 1：问答分析 -->
          <template v-if="outView === 'qa'">
            <div v-if="searchError" class="onx-check warn"><span class="ic">!</span><span>{{ searchError }}</span></div>
            <div v-if="degradeNote" class="onx-check warn"><span class="ic">!</span><span>链路提示：{{ degradeNote }}</span></div>

            <!-- AI 综述 / 深度分析 -->
            <div v-if="answer || (searching && mode !== 'keyword')" class="onx-card onx-q-ai">
              <div class="onx-card-h">
                <span><OnxIcon name="spark" :size="13" />{{ mode === 'ai_analyze' ? 'AI 深度分析' : 'AI 综述' }}</span>
                <span class="onx-chip blue">{{ llmLabel }}</span>
                <span class="onx-grow"></span>
                <button class="onx-btn xs" :disabled="!hits.length" @click="outView = 'report'; ensureReport()"><OnxIcon name="file" :size="13" />一键转分析报告</button>
              </div>
              <div class="onx-card-b">
                <div v-if="searching" class="onx-loading"><i class="onx-spin"></i>正在召回与生成…</div>
                <div v-else class="onx-q-ans onx-q-md" v-html="answerHtml"></div>
                <div v-if="answerError" class="onx-hint" style="margin-top:6px">{{ answerError }}</div>
                <div v-if="hits.length" class="onx-q-cites">
                  <button v-for="(h, i) in hits.slice(0, 6)" :key="'c' + i"
                          class="onx-q-cite" :class="{ on: activeCite === i }" @click="activeCite = i">
                    <span class="no">[{{ i + 1 }}]</span>{{ h.typeLabel }} · {{ h.title }}
                  </button>
                </div>
              </div>
            </div>

            <!-- 命中要素 -->
            <div class="onx-card onx-fillable">
              <div class="onx-card-h">
                <span>命中要素</span><i>{{ hits.length }}</i>
                <span class="onx-grow"></span>
                <span v-if="backend" class="onx-chip">{{ backend }}</span>
                <span v-if="result?.latencyMs" class="onx-chip">{{ result.latencyMs }} ms</span>
              </div>
              <div class="onx-card-b">
                <div v-if="!hits.length && !searching" class="onx-empty">
                  <b>输入问题后开始检索</b>
                  <span>支持 RAG 混合、AI 语义、AI 深度分析、全文与关键词五种方式，覆盖 8 类本体要素与图谱实例</span>
                </div>
                <div v-else class="onx-list">
                  <div v-for="(h, i) in hits" :key="i" class="onx-item onx-q-hit"
                       :class="{ on: activeCite === i }" @click="activeCite = i">
                    <div class="onx-item-main">
                      <div class="onx-item-t">
                        <span class="onx-q-no">[{{ i + 1 }}]</span>
                        <span class="onx-q-type" :class="'t-' + h.type">{{ h.typeLabel }}</span>
                        {{ h.title }}
                        <span class="onx-chip blue">{{ fmtScore(h.score) }}</span>
                      </div>
                      <div class="onx-item-s">{{ h.subtitle }}</div>
                      <div class="onx-item-s onx-q-content">{{ h.content }}</div>
                      <div class="onx-q-scores">
                        <span v-if="h.rerankScore != null" class="onx-chip">精排 {{ fmtScore(h.rerankScore) }}</span>
                        <span v-if="h.vecScore != null" class="onx-chip">向量 {{ fmtScore(h.vecScore) }}</span>
                        <span v-if="h.kwScore != null" class="onx-chip">关键词 {{ fmtScore(h.kwScore) }}</span>
                      </div>
                    </div>
                    <div class="onx-item-acts">
                      <button v-if="canLocate(h)" class="onx-link" @click.stop="locate(h)">{{ locateText(h) }}</button>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 对象链路串联 -->
            <div v-if="chains.length" class="onx-card">
              <div class="onx-card-h">
                <span>对象链路串联</span><i>{{ chains.length }}</i>
                <span class="onx-grow"></span>
                <span class="onx-chip">字段 → 关系 → 约束 → 规则 → 映射</span>
              </div>
              <div class="onx-card-b">
                <div class="onx-list">
                  <div v-for="(c, i) in chains" :key="'ch' + i" class="onx-item">
                    <div class="onx-item-main">
                      <div class="onx-item-t">
                        <span class="onx-q-no">[{{ i + 1 }}]</span>
                        <b>{{ c.object }}</b>
                        <span v-if="c.parent" class="onx-chip">继承 {{ c.parent }}</span>
                      </div>
                      <div class="onx-q-scores">
                        <span class="onx-chip">字段 {{ c.props.length }}</span>
                        <span class="onx-chip">出关系 {{ c.outRels.length }}</span>
                        <span class="onx-chip">入关系 {{ c.inRels.length }}</span>
                        <span class="onx-chip">状态 {{ c.states.length }}</span>
                        <span class="onx-chip">约束 {{ c.constraints.length }}</span>
                        <span class="onx-chip">规则 {{ c.rules.length }}</span>
                        <span class="onx-chip">映射 {{ c.mappings.length }}</span>
                      </div>
                      <div v-if="c.outRels.length" class="onx-item-s">
                        出边：{{ c.outRels.map(r => r.name + ' → ' + (r.target || '?') + '（' + r.cardinality + '）').join('；') }}
                      </div>
                      <div v-if="c.inRels.length" class="onx-item-s">
                        入边：{{ c.inRels.map(r => (r.source || '?') + ' —' + r.name + '→ （' + r.cardinality + '）').join('；') }}
                      </div>
                      <div v-if="c.rules.length" class="onx-item-s">
                        规则：{{ c.rules.map(r => (r.code || '') + ' ' + r.name).join('；') }}
                      </div>
                      <div v-if="c.issues.length" class="onx-hint" style="margin-top:6px">待补齐：{{ c.issues.join('；') }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 局部命中子图 -->
            <div v-if="subGraph.nodes.length >= 2" class="onx-card">
              <div class="onx-card-h"><span>命中要素局部子图</span><i>{{ subGraph.nodes.length }} 节点 · {{ subGraph.edges.length }} 关联 · {{ hops }} 跳 · 上限 {{ nodeCap || '不限' }}</i></div>
              <div class="onx-card-b">
                <OntoGraph :nodes="subGraph.nodes" :edges="subGraph.edges" layout="tree" :height="hops > 1 ? 340 : 260" @pick="onSubPick" />
              </div>
            </div>
          </template>

          <!-- 形态 2：API 模式 -->
          <template v-else-if="outView === 'api'">
            <div class="onx-card">
              <div class="onx-card-h">
                <span>API 在线调试</span>
                <span class="onx-chip blue">POST {{ queryPath }}</span>
                <span class="onx-grow"></span>
                <button class="onx-btn xs" @click="copyText(apiSnippets[apiTab].text, '已复制请求')">复制</button>
                <button class="onx-btn xs primary" :disabled="apiBusy" @click="sendApi">
                  {{ apiBusy ? '发送中…' : '▶ 发送 API 请求调试' }}
                </button>
              </div>
              <div class="onx-card-b">
                <div class="onx-toolbar" style="margin-bottom:8px">
                  <div class="onx-seg sm">
                    <button v-for="t in apiTabs" :key="t.key" :class="{ on: apiTab === t.key }" @click="apiTab = t.key">{{ t.label }}</button>
                  </div>
                  <span class="onx-grow"></span>
                  <span class="onx-hint">请求头自动带上当前选择的大模型与 API Key</span>
                </div>
                <pre class="onx-q-code">{{ apiSnippets[apiTab].text }}</pre>

                <div class="onx-card-h" style="border-bottom:0;padding:14px 0 6px">
                  <span>实时响应</span>
                  <span v-if="apiRes" class="onx-chip" :class="apiRes.ok ? 'green' : 'red'">
                    {{ apiRes.status }} · {{ apiRes.ms }} ms
                  </span>
                </div>
                <div v-if="!apiRes" class="onx-empty" style="padding:14px"><span>点击「发送 API 请求调试」查看真实响应</span></div>
                <pre v-else class="onx-q-code" style="max-height:320px">{{ apiRes.pretty }}</pre>
              </div>
            </div>
          </template>

          <!-- 形态 3：生成报告 -->
          <template v-else>
            <div class="onx-card">
              <div class="onx-card-h">
                <span><OnxIcon name="file" :size="14" />本体图谱检索与深度分析报告</span>
                <i>{{ report ? '已生成' : '未生成' }}</i>
                <span class="onx-grow"></span>
                <button class="onx-btn xs" :disabled="searching" @click="ensureReport(true)">
                  {{ searching ? '生成中…' : (report ? '↻ 重新生成' : '生成报告') }}
                </button>
                <button class="onx-btn xs" :disabled="!report" @click="copyText(report?.markdown || '', '报告 Markdown 已复制')">复制 MD</button>
                <button class="onx-btn xs" :disabled="!report" @click="downloadReport('md')">下载 .md</button>
                <button class="onx-btn xs" :disabled="!report" @click="downloadReport('html')">下载 .html</button>
                <button class="onx-btn xs" :disabled="!report" @click="downloadReport('json')">下载 .json</button>
              </div>
              <div class="onx-card-b">
                <div v-if="!report" class="onx-empty">
                  <b>还没有生成报告</b>
                  <span>先完成一次检索，再点击「生成报告」，将输出执行摘要、命中清单、拓扑路径、规则影响面与优化建议</span>
                </div>
                <template v-else>
                  <div class="onx-q-report-meta">
                    <span>查询：{{ reportQuery || '（沿用上次检索）' }}</span>
                    <span>生成时间：{{ report.generatedAt }}</span>
                    <span>命中 {{ report.hitCount }} 条</span>
                  </div>
                  <div class="onx-q-report" v-html="reportHtml"></div>
                </template>
              </div>
            </div>
          </template>
        </main>

        <!-- 右侧：进度 + 参数 + 总览 -->
        <aside class="onx-q2-side">
          <div class="onx-card onx-q-prog">
            <div class="onx-card-h">
              <span>检索与分析进度</span>
              <span class="onx-grow"></span>
              <span class="onx-chip" :class="progressChipClass">{{ progressPhaseText }}</span>
            </div>
            <div class="onx-card-b">
              <div class="onx-q-bar"><i :class="progressPhase" :style="{ width: progressPct + '%' }"></i></div>
              <div class="onx-q-prog-meta">
                <b>{{ progressPct }}%</b>
                <span>已耗时 {{ progressMs }} ms</span>
              </div>
              <ul class="onx-q-steps">
                <li v-for="s in liveStages" :key="s.key" :class="s.state">
                  <span class="dot"></span>
                  <div class="main">
                    <b>{{ s.label }}</b>
                    <small>{{ s.hint || stageHint(s.key) }}</small>
                  </div>
                  <span class="flag">{{ stateText[s.state] }}</span>
                </li>
              </ul>
            </div>
          </div>

          <div class="onx-card">
            <div class="onx-card-h"><span>本体要素总览</span><i>{{ classes.length }} 类</i></div>
            <div class="onx-card-b">
              <div class="onx-bars">
                <div v-for="b in elementBars" :key="b.label" class="onx-bar-row">
                  <span>{{ b.label }}</span><span class="onx-bar"><i :style="{ width: b.pct + '%' }"></i></span><b>{{ b.n }}</b>
                </div>
              </div>
              <div class="onx-hint" style="margin-top:10px">
                检索覆盖对象、字段、关系、状态机、约束、规则、事件时间窗、物理映射与个体；
                向量与精排不可用时会自动降级，不阻塞结果。
              </div>
            </div>
          </div>
        </aside>
      </div>
      </template>
    </template>

    <!-- ============ 2. 数据图谱投影 ============ -->
    <template v-else-if="view === 'graph'">
      <div class="onx-card">
        <div class="onx-card-b">
          <div class="onx-toolbar">
            <span class="onx-faint">本体空间</span>
            <select v-model.number="spaceId" class="onx-select sm" style="max-width:170px" title="按业务域筛选本体">
              <option :value="0">全部空间</option>
              <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
            <span class="onx-faint">本体</span>
            <select class="onx-select sm" style="max-width:190px" :value="String(oid)"
                    title="切换本体" @change="onScopeChange($event.target.value)">
              <option v-for="o in spaceOntos" :key="o.id" :value="String(o.id)">{{ o.name }}</option>
            </select>
            <div class="onx-seg sm">
              <button :class="{ on: graphView === 0 }" @click="setGraphView(0)">物理图谱</button>
              <button :class="{ on: graphView === 1 }" @click="setGraphView(1)">本体投影</button>
            </div>
            <button class="onx-btn sm" :disabled="graphBusy" @click="reloadGraph">
              {{ graphBusy ? '加载中…' : '↻ 重新加载' }}
            </button>
            <span class="onx-grow"></span>
            <span class="onx-chip">节点 {{ graph.nodes.length }}</span>
            <span class="onx-chip">连线 {{ graph.edges.length }}</span>
            <span v-if="graph.totals" class="onx-chip">全量 {{ graph.totals.nodes }} / {{ graph.totals.edges }}</span>
          </div>
          <div class="onx-toolbar" style="margin-top:8px">
            <span class="onx-faint">实体类型</span>
            <select v-model="graphType" class="onx-select sm" @change="applyGraphFilter">
              <option value="">全部</option>
              <option v-for="t in nodeTypeOptions" :key="t.type" :value="t.type">{{ t.type }}（{{ t.count }}）</option>
            </select>
            <span class="onx-faint">关系类型</span>
            <select v-model="graphRel" class="onx-select sm" @change="onRelFilter">
              <option value="">全部</option>
              <option v-for="t in relTypeOptions" :key="t.type" :value="t.type">{{ t.type }}（{{ t.count }}）</option>
            </select>
            <input v-model.trim="graphQ" class="onx-input sm" style="width:190px" placeholder="服务端过滤图数据"
                   @keydown.enter="applyGraphFilter" />
            <button class="onx-btn sm" :disabled="graphBusy" @click="applyGraphFilter">筛选</button>
            <span class="onx-chip blue">已载入 {{ graph.nodes.length }} / {{ graph.totals?.nodes ?? 0 }} 节点</span>
            <button v-if="graph.hasMore" class="onx-btn sm" :disabled="graphBusy" @click="loadMoreGraph">加载更多</button>
            <span class="onx-grow"></span>
            <button v-if="graphType || graphRel || graphQ" class="onx-link" @click="resetGraphFilter">清除筛选</button>
            <span class="onx-faint">点击节点高亮一跳邻居</span>
          </div>
        </div>
      </div>

      <div class="onx-fillgrid" style="display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:10px;align-items:stretch">
        <div class="onx-card">
          <div class="onx-card-h">
            <span>{{ aiFocus && aiMatchNodes.length ? 'AI 查询结果图谱' : (graphView === 1 ? '本体投影图谱' : '物理数据图谱') }}</span>
            <i>{{ graph.source || '—' }}</i>
            <span class="onx-grow"></span>
            <span v-if="aiFocus && aiMatchNodes.length" class="onx-chip blue">命中 {{ aiMatchNodes.length }} / {{ graph.nodes.length }}</span>
            <button v-if="aiFocus" class="onx-btn xs" @click="clearAiFocus">返回全量</button>
          </div>
          <div class="onx-card-b">
            <div v-if="graphBusy" class="onx-loading"><i class="onx-spin"></i>正在加载图数据…</div>
            <div v-else-if="!graph.nodes.length" class="onx-empty">
              <b>当前本体没有可展示的图数据</b>
              <span>{{ graph.message || '请先到「本体库 → 数据源」为当前本体绑定图谱，或补充物理映射' }}</span>
            </div>
            <OntoGraph v-else variant="data" :nodes="graphListNodes" :edges="graphListEdges"
                       :active-id="pickedNode?.id" :active-edge="pickedEdge"
                       :rules-of="nodeRulesOf"
                       :height="420" @pick="onPickNode" />
          </div>
        </div>

        <div class="onx-card">
          <div class="onx-card-h wrap">
            <span>节点详情与邻域</span>
            <div class="onx-seg sm">
              <button :class="{ on: panelTab === 'info' }" @click="panelTab = 'info'">详情</button>
              <button :class="{ on: panelTab === 'ai' }" @click="switchPanel('ai')">AI 操作</button>
              <button :class="{ on: panelTab === 'audit' }" @click="switchPanel('audit')">审计日志</button>
            </div>
            <span class="onx-grow"></span>
            <i v-if="panelTab === 'info'">{{ neighbor.nodes?.length || 0 }} 邻居</i>
            <i v-else-if="panelTab === 'ai'">{{ aiHitCount }} 命中</i>
            <i v-else>{{ audits.length }} 条</i>
          </div>
          <div class="onx-card-b">
            <!-- 视图 1：节点详情与本体元数据 -->
            <template v-if="panelTab === 'info'">
              <div v-if="!pickedNode" class="onx-empty">
                <b>点击图中节点查看详情</b><span>可切换实体类、对象数据、属性、状态、关系、约束规则、事件与版本</span>
              </div>
              <template v-else>
                <div class="onx-item-t" style="margin-bottom:4px">
                  {{ pickedNode.name }}<span class="onx-chip">{{ pickedNode.type || '节点' }}</span>
                </div>
                <div class="onx-item-s">ID：{{ pickedNode.id }} · 本体类：{{ pickedClassNames.length ? pickedClassNames.join('、') : '未映射' }} · {{ activeOnto?.version ? '已发布' : '未发布' }}</div>
                <div class="onx-seg sm scroll" style="margin-top:10px;max-width:100%">
                  <button v-for="t in metaTabs" :key="t.key" :class="{ on: metaTab === t.key }" @click="metaTab = t.key">
                    {{ t.label }}<i v-if="metaCount(t.key)">{{ metaCount(t.key) }}</i>
                  </button>
                </div>
                <div v-if="metaTab === 'object'" class="onx-actions" style="justify-content:flex-end;margin-top:8px">
                  <div class="onx-seg sm">
                    <button :class="{ on: objView === 'kv' }" @click="objView = 'kv'">键值表格</button>
                    <button :class="{ on: objView === 'json' }" @click="objView = 'json'">JSON</button>
                  </div>
                </div>
                <div v-if="metaTab === 'object' && objView === 'json'" class="onx-code" style="margin-top:8px;max-height:232px">{{ pickedNodeJson }}</div>
                <div v-else-if="metaRows.length" class="onx-list" style="margin-top:8px;max-height:232px;overflow:auto">
                  <div v-for="r in metaRows" :key="r.key" class="onx-item">
                    <div class="onx-item-main">
                      <div class="onx-item-t">{{ r.title }}<span v-if="r.chip" class="onx-chip">{{ r.chip }}</span></div>
                      <div v-if="r.sub" class="onx-item-s">{{ r.sub }}</div>
                      <div v-if="r.code" class="onx-code" style="margin-top:5px">{{ r.code }}</div>
                    </div>
                  </div>
                </div>
                <div v-else-if="!(metaTab === 'object' && objView === 'json')" class="onx-empty" style="padding:16px 10px">
                  <b>暂无{{ metaTabLabel }}</b>
                  <span>{{ pickedClassNames.length ? '该类尚未配置这项要素' : '当前节点类型未映射到本体实体类，可先到「本体库 → 物理映射」补齐' }}</span>
                </div>

                <div class="onx-actions" style="margin-top:10px">
                  <select v-model.number="neighborDepth" class="onx-select sm" style="width:92px" title="沿实例关系向外扩展的层级">
                    <option :value="1">1 跳</option>
                    <option :value="2">2 跳</option>
                    <option :value="3">3 跳</option>
                  </select>
                  <button class="onx-btn sm" :disabled="neighborBusy" @click="loadNeighbors">
                    {{ neighborBusy ? '展开中…' : '展开 ' + neighborDepth + ' 度邻居' }}
                  </button>
                  <span v-if="neighbor.node_count" class="onx-faint">{{ neighbor.node_count }} 节点 · {{ neighbor.edge_count }} 关联</span>
                </div>
                <div v-if="neighbor.nodes?.length" class="onx-list" style="margin-top:10px">
                  <div v-for="n in neighbor.nodes.slice(0, 8)" :key="n.id" class="onx-item" style="cursor:pointer" @click="onPickNode(n)">
                    <div class="onx-item-main">
                      <div class="onx-item-t">{{ n.name }} <span class="onx-chip">{{ n.type }}</span></div>
                    </div>
                  </div>
                </div>
              </template>

              <div class="onx-card-h" style="border-bottom:0;padding:14px 0 6px"><span>数据分布</span></div>
              <div class="onx-bars">
                <div v-for="t in topTypes" :key="t.type" class="onx-bar-row">
                  <span>{{ t.type }}</span>
                  <span class="onx-bar"><i :style="{ width: t.pct + '%' }"></i></span>
                  <b>{{ t.count }}</b>
                </div>
                <div v-if="!topTypes.length" class="onx-empty" style="padding:10px"><span>暂无统计</span></div>
              </div>
            </template>

            <!-- 视图 2：AI 聊天操作本体数据 -->
            <template v-else-if="panelTab === 'ai'">
              <div class="onx-actions" style="margin-bottom:8px;flex-wrap:nowrap">
                <input v-model.trim="aiIntent" class="onx-input" style="flex:1;min-width:0"
                       placeholder="如：查询人物辈分关系 / 新增类 家族分支 / 校验一致性"
                       @keydown.enter="askAi" />
                <button class="onx-btn primary sm" :disabled="aiBusy" @click="askAi">{{ aiBusy ? '处理中…' : '解析意图' }}</button>
                <button v-if="aiPreview" class="onx-btn sm" :disabled="aiBusy" @click="runAi">{{ aiRunLabel }}</button>
              </div>

              <div v-if="aiPreview" class="onx-item" style="margin-top:10px">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    解析结果
                    <span class="onx-chip">{{ aiPreview.command_type }}</span>
                    <span class="onx-chip" :class="riskClass(aiPreview.risk)">风险 {{ aiPreview.risk }}</span>
                  </div>
                  <div class="onx-item-s">{{ aiPreview.preview }}</div>
                  <div class="onx-item-s" style="margin-top:6px">受控命令（可直接修改后执行）</div>
                  <input v-model.trim="aiCmdText" class="onx-input" style="margin-top:4px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11.5px" />
                </div>
              </div>

              <div v-if="aiResult" class="onx-item" style="margin-top:10px">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    执行结果
                    <span class="onx-chip" :class="aiResult.ok ? 'green' : 'orange'">{{ aiResult.ok ? '成功' : (aiResult.blocked ? '已拦截' : '未执行') }}</span>
                  </div>
                  <div class="onx-item-s">{{ aiResult.message }}</div>
                </div>
              </div>

              <div v-if="aiSections.length" class="onx-list" style="margin-top:10px;max-height:220px;overflow:auto">
                <div v-for="s in aiSections" :key="s.key" class="onx-item">
                  <div class="onx-item-main">
                    <div class="onx-item-t">{{ s.label }}<span class="onx-chip">{{ s.total }}</span></div>
                    <div v-if="s.preview" class="onx-item-s">{{ s.preview }}</div>
                  </div>
                </div>
              </div>

              <div v-if="aiFocus && aiMatchNodes.length" style="margin-top:10px">
                <div class="onx-item-s">已在左侧图谱高亮 {{ aiMatchNodes.length }} 个命中节点，点击可直接查看详情</div>
                <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px">
                  <span v-for="n in aiMatchNodes.slice(0, 10)" :key="n.id" class="onx-chip blue"
                        style="cursor:pointer" @click="onPickNode(n)">{{ n.name }}</span>
                </div>
              </div>

              <div v-if="!aiPreview && !aiResult" class="onx-empty" style="padding:18px 10px">
                <b>用自然语言操作本体</b>
                <span>查询结果会回灌到左侧图谱；新增/删除类、属性、关系、规则、约束、事件与校验推理都可在这里发起</span>
              </div>
            </template>

            <!-- 视图 3：本体图谱审计日志 -->
            <template v-else>
              <div class="onx-actions" style="margin-bottom:8px">
                <button class="onx-btn xs" :disabled="auditBusy" @click="loadAudit">{{ auditBusy ? '加载中…' : '↻ 刷新' }}</button>
                <span class="onx-grow"></span>
                <span class="onx-faint">最近 {{ audits.length }} 条</span>
              </div>
              <div v-if="!audits.length" class="onx-empty">
                <b>暂无审计记录</b><span>本体要素的增删改与检查动作都会记录在这里</span>
              </div>
              <div v-else class="onx-list" style="max-height:420px;overflow:auto">
                <div v-for="a in audits" :key="a.id" class="onx-item">
                  <div class="onx-item-main">
                    <div class="onx-item-t">
                      {{ opText(a.op) }}
                      <span v-if="a.target_type && a.target_type !== a.op" class="onx-chip">{{ a.target_type }}</span>
                      <span v-if="a.module" class="onx-chip">{{ a.module }}</span>
                    </div>
                    <div v-if="a.detail" class="onx-item-s">{{ a.detail }}</div>
                    <div class="onx-item-s">{{ a.operator || 'system' }} · {{ fmtShortTime(a.created_at) }}</div>
                  </div>
                </div>
              </div>
            </template>
          </div>
        </div>
      </div>

      <!-- 节点列表 / 关系边列表：单卡页签切换，默认收起，保证图谱一屏完整可见 -->
      <div class="onx-card">
        <div class="onx-card-h">
          <span>图谱数据列表</span>
          <div class="onx-seg sm" style="margin-left:4px">
            <button :class="{ on: listTab === 'nodes' }" @click="listTab = 'nodes'; listOpen = true">节点 {{ graphListNodes.length }}</button>
            <button :class="{ on: listTab === 'edges' }" @click="listTab = 'edges'; listOpen = true">关系边 {{ graphListEdges.length }}</button>
          </div>
          <span class="onx-grow"></span>
          <span class="onx-faint">图中显示前 45 个节点，列表可查看全部</span>
          <button class="onx-btn xs" @click="listOpen = !listOpen">{{ listOpen ? '收起' : '展开列表' }}</button>
        </div>
        <div v-if="listOpen" class="onx-card-b" style="padding:0">
          <div class="onx-scroll" style="max-height:236px">
            <table v-if="listTab === 'nodes'" class="onx-table">
              <thead><tr><th>ID</th><th>名称</th><th>类型</th><th>度数</th></tr></thead>
              <tbody>
                <tr v-for="n in pagedGraphNodes" :key="nodeKeyOf(n)" class="onx-row-pick"
                    :class="{ on: pickedNode && nodeKeyOf(pickedNode) === nodeKeyOf(n) }"
                    @click="pickListNode(n)">
                  <td class="onx-mono">{{ n.id }}</td>
                  <td>{{ n.name }}</td>
                  <td><span class="onx-chip">{{ n.type || '节点' }}</span></td>
                  <td>{{ nodeDegree[nodeKeyOf(n)] || 0 }}</td>
                </tr>
              </tbody>
            </table>
            <table v-else class="onx-table">
              <thead><tr><th>关系</th><th>起点</th><th>终点</th></tr></thead>
              <tbody>
                <tr v-for="e in graphListEdges.slice(0, 40)" :key="edgeKey(e)" class="onx-row-pick"
                    :class="{ on: pickedEdge === edgeKey(e) }" @click="pickEdgeRow(e)">
                  <td class="onx-mono">{{ edgeTypeOf(e) }}</td>
                  <td>{{ nodeLabelOf(edgeEnd(e, 'source')) }}</td>
                  <td>{{ nodeLabelOf(edgeEnd(e, 'target')) }}</td>
                </tr>
              </tbody>
            </table>
            <div v-if="listTab === 'nodes' && !graphListNodes.length" class="onx-empty" style="padding:14px"><span>当前筛选下没有节点</span></div>
            <div v-if="listTab === 'edges' && !graphListEdges.length" class="onx-empty" style="padding:14px"><span>当前筛选下没有关系边</span></div>
          </div>
          <div class="onx-actions" style="padding:8px 10px">
            <template v-if="listTab === 'nodes'">
              <button class="onx-btn xs" :disabled="nodePage <= 1" @click="nodePage--">上一页</button>
              <span class="onx-faint">{{ nodePage }} / {{ nodePageCount }}</span>
              <button class="onx-btn xs" :disabled="nodePage >= nodePageCount" @click="nodePage++">下一页</button>
              <span class="onx-grow"></span>
              <span class="onx-faint">点击行定位节点</span>
            </template>
            <template v-else>
              <span class="onx-faint">最多显示前 40 条</span>
            </template>
          </div>
        </div>
      </div>
    </template>

    <!-- ============ 3. 推理验证沙盒 ============ -->
    <template v-else>
      <div class="onx-card">
        <div class="onx-card-b">
          <div class="onx-toolbar">
            <span class="onx-faint">本体空间</span>
            <select v-model.number="spaceId" class="onx-select sm" style="max-width:180px" title="按业务域筛选本体">
              <option :value="0">全部空间</option>
              <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
            <span class="onx-faint">本体</span>
            <select class="onx-select sm" style="max-width:220px" :value="String(oid)"
                    title="切换本体" @change="onScopeChange($event.target.value)">
              <option v-for="o in spaceOntos" :key="o.id" :value="String(o.id)">{{ o.name }}</option>
            </select>
            <span class="onx-grow"></span>
            <span class="onx-hint">测试样例、一致性校验与规则推理均作用于该本体</span>
          </div>
        </div>
      </div>
      <div class="onx-fillgrid" style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:10px;align-items:stretch">
        <div class="onx-card">
          <div class="onx-card-h"><span><OnxIcon name="flask" :size="14" />测试样例（个体）</span><i>{{ individuals.length }}</i></div>
          <div class="onx-card-b">
            <div class="onx-form">
              <div class="onx-field">
                <label>个体标识（IRI）<em>*</em></label>
                <input v-model.trim="indForm.iri" class="onx-input" placeholder="如：dts:tx:TX-000001" />
              </div>
              <div class="onx-field">
                <label>所属对象</label>
                <select v-model="indForm.type_name" class="onx-select">
                  <option value="">（不限）</option>
                  <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                </select>
              </div>
              <div class="onx-field full">
                <label>属性值</label>
                <input v-model.trim="indForm.props" class="onx-input" placeholder="amount=1200 · currency=CNY" />
              </div>
              <div class="onx-field full">
                <div class="onx-actions">
                  <button class="onx-btn primary sm" :disabled="busy" @click="saveIndividual">新增样例</button>
                  <button class="onx-btn sm" :disabled="busy" @click="runIndividualCheck">个体一致性检查</button>
                </div>
              </div>
            </div>

            <div v-if="indCheck" class="onx-checks" style="margin-top:10px">
              <div class="onx-check" :class="(indCheck.violations || []).length ? 'err' : 'ok'">
                <span class="ic">{{ (indCheck.violations || []).length ? '!' : '✓' }}</span>
                <span>{{ indCheck.summary || ('检查完成：' + (indCheck.violations || []).length + ' 个问题') }}</span>
              </div>
            </div>

            <div v-if="!individuals.length" class="onx-empty"><b>还没有测试样例</b><span>录入几个个体即可验证规则与约束</span></div>
            <div v-else class="onx-list" style="margin-top:10px">
              <div v-for="i in individuals.slice(0, 10)" :key="i.id" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    <span class="onx-mono">{{ i.iri }}</span>
                    <span class="onx-chip">{{ i.type_name || '未分类' }}</span>
                    <span v-if="i.check_result" class="onx-chip" :class="i.check_result === '一致' ? 'green' : 'orange'">{{ i.check_result }}</span>
                  </div>
                  <div v-if="i.props" class="onx-item-s">{{ i.props }}</div>
                </div>
                <div class="onx-item-acts"><button class="onx-link danger" @click="removeIndividual(i)">删除</button></div>
              </div>
            </div>
          </div>
        </div>

        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="flask" :size="14" />推理验证</span>
            <span class="onx-grow"></span>
            <select v-model="reasoner" class="onx-select sm">
              <option value="HermiT">HermiT</option>
              <option value="Pellet">Pellet</option>
              <option value="FaCT++">FaCT++</option>
            </select>
            <button class="onx-btn sm primary" :disabled="reasonBusy" @click="doReason">
              {{ reasonBusy ? '推理中…' : '▶ 运行推理' }}
            </button>
          </div>
          <div class="onx-card-b">
            <div class="onx-rc-flow">
              <div class="onx-rc-node">
                <b>{{ individuals.length }}</b>
                <span>输入样例</span>
              </div>
              <i class="onx-rc-arrow">→</i>
              <div class="onx-rc-node" :class="{ on: !!reasonResult }">
                <b>{{ reasoner }}</b>
                <span>推理机</span>
              </div>
              <i class="onx-rc-arrow">→</i>
              <div class="onx-rc-node" :class="{ on: !!reasonResult }">
                <b>{{ (reasonResult?.rule_hits || []).length }}</b>
                <span>规则命中</span>
              </div>
              <i class="onx-rc-arrow">→</i>
              <div class="onx-rc-node" :class="{ on: !!reasonResult }">
                <b>{{ (reasonResult?.inferred || []).length }}</b>
                <span>隐含分类</span>
              </div>
              <i class="onx-rc-arrow">→</i>
              <div class="onx-rc-node"
                   :class="reasonResult ? (reasonResult.consistent ? 'ok' : 'err') : ''">
                <b>{{ !reasonResult ? '—' : (reasonResult.consistent ? '一致' : '矛盾') }}</b>
                <span>一致性</span>
              </div>
              <span class="onx-grow"></span>
              <span class="onx-chip" :class="reasonResult ? (reasonResult.consistent ? 'green' : 'red') : ''">
                {{ reasonResult ? (reasonResult.consistent ? '推理通过' : '需修正') : '待推理' }}
              </span>
            </div>
            <div v-if="!reasonResult" class="onx-empty">
              <b>尚未运行推理</b>
              <span>推理会检查一致性、按规则推导隐含分类，并汇总命中情况</span>
            </div>
            <template v-else>
              <div class="onx-checks">
                <div class="onx-check" :class="reasonResult.consistent ? 'ok' : 'err'">
                  <span class="ic">{{ reasonResult.consistent ? '✓' : '×' }}</span>
                  <span>
                    一致性：{{ reasonResult.consistent ? '通过' : '存在矛盾' }} ·
                    推理机 {{ reasonResult.reasoner }} · {{ reasonResult.class_count }} 个类
                  </span>
                </div>
                <div v-for="(w, i) in (reasonResult.warnings || []).slice(0, 4)" :key="i" class="onx-check warn">
                  <span class="ic">!</span><span>{{ w.message }}</span>
                </div>
              </div>

              <div class="onx-card-h" style="border-bottom:0;padding:14px 0 6px">
                <span>推导出的隐含分类</span><i>{{ (reasonResult.inferred || []).length }}</i>
              </div>
              <div v-if="!(reasonResult.inferred || []).length" class="onx-empty" style="padding:12px">
                <span>没有新增隐含分类（规则可能已全部显式声明）</span>
              </div>
              <div v-else class="onx-list">
                <div v-for="(x, i) in reasonResult.inferred.slice(0, 12)" :key="i" class="onx-item">
                  <div class="onx-item-main">
                    <div class="onx-item-t">
                      {{ x.name }}
                      <span class="onx-chip blue">⊑ {{ x.parent }}</span>
                      <span class="onx-chip">{{ x.source_rule || '规则' }}</span>
                    </div>
                  </div>
                </div>
              </div>

              <div class="onx-card-h" style="border-bottom:0;padding:14px 0 6px">
                <span>规则命中</span><i>{{ (reasonResult.rule_hits || []).length }}</i>
              </div>
              <div class="onx-bars">
                <div v-for="r in (reasonResult.rule_hits || []).slice(0, 8)" :key="r.rule_id" class="onx-bar-row">
                  <span>{{ r.rule_id }}</span>
                  <span class="onx-bar"><i :style="{ width: Math.min(100, (r.hits || 0) * 10) + '%' }"></i></span>
                  <b>{{ r.hits }}</b>
                </div>
                <div v-if="!(reasonResult.rule_hits || []).length" class="onx-empty" style="padding:10px"><span>暂无命中</span></div>
              </div>
            </template>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import OntoGraph from './OntoGraph.vue'
import OnxIcon from './OnxIcon.vue'
import {
  oid, ontos, activeOnto, spaces, spaceName, classes, rels, props, states, eventDefs, timeline, constraints, rules, mappings, individuals,
  classNames, datasources, selectOnto, toast,
  propsByClass, statesByClass, relsByClass, versions, fmtShortTime,
  ontoQuery, ontoQueryDebug, ONTO_QUERY_PATH, ontoApiOrigin,
  graphData, viewGraph, dataStats, neighbors,
  aiCommand, executeCommand, auditList, loadBundle,
  runReason, addIndividual, deleteIndividual, checkIndividuals, loadDatasources
} from '../../utils/ontoStore'
import { currentLlm, genaiHeaders } from '../../utils/aiContext'

const emit = defineEmits(['goto'])

const views = [
  { key: 'search', label: '检索与AI分析', icon: 'search' },
  { key: 'graph', label: '数据图谱投影', icon: 'graph' },
  { key: 'reason', label: '推理验证沙盒', icon: 'flask' }
]
const outViews = [
  { key: 'qa', label: '问答分析' },
  { key: 'api', label: 'API 模式' },
  { key: 'report', label: '生成报告' }
]
const view = ref('search')
const outView = ref('qa')
/** 是否已发起过检索：未检索时展示搜索引擎式首页 */
const searched = ref(false)
const heroMode = computed(() => view.value === 'search' && outView.value === 'qa' && !searched.value && !searching.value)

function goHome() {
  outView.value = 'qa'
  searched.value = false
  hits.value = []
  chains.value = []
  answer.value = ''
  answerError.value = ''
  searchError.value = ''
  degradeNote.value = ''
  backend.value = ''
  result.value = null
  activeCite.value = -1
}

/** 从首页直接进入 API / 报告形态 */
function openOut(key) {
  outView.value = key
  searched.value = true
}

async function pickOnto(id) { await selectOnto(Number(id)) }

/** 应用栏「检索范围」切换：__file__ = 上传文件，其余为在线本体 ID */
function onScopeChange(v) {
  if (v === '__file__') {
    sourceMode.value = 'file'
    return
  }
  sourceMode.value = 'onto'
  pickOnto(Number(v))
}

/** 参数浮层「恢复默认」 */
function resetFilters() {
  selTypes.value = []
  topK.value = 10
  hops.value = 1
  nodeCap.value = 200
  minScore.value = 0
  rerankOn.value = true
  linkChains.value = true
}

/* ---------- 检索配置 ---------- */
const modeDefs = [
  {
    key: 'rag', short: 'RAG 混合',
    desc: '关键词 + 全文 + 向量 三路召回 → RRF 融合 → Rerank 精排 → LLM 带引用综述',
    how: '关键词精确/前缀匹配、全文词频扫描、bge-m3 向量语义三路并行召回，用 RRF（倒数排名融合）合并后交 bge-reranker-v2-m3 精排，最后 LLM 依据命中要素与关联链给出带 [n] 引用的结论。',
    best: '大多数业务问句的首选：既要语义近义召回，也要精确命中类名与规则编号。'
  },
  {
    key: 'semantic', short: 'AI 语义',
    desc: 'bge-m3 向量相似度召回，跨术语近义匹配',
    how: '把查询与 8 类要素分别向量化，按余弦相似度排序召回；不做 RRF 融合与 Cross-Encoder 精排。向量服务不可用时自动回落关键词匹配，并标记降级。',
    best: '记不清要素准确名称、只记得业务含义时（如「客户和账户之间是什么关系」）。'
  },
  {
    key: 'ai_analyze', short: 'AI 深度分析',
    desc: '混合召回 + 影响链梳理（对象→属性→关系→约束→规则）+ LLM 深度分析',
    how: '与 RAG 混合相同的三路召回与精排，额外串联合并命中对象的字段、关系、约束、规则形成影响链，再由 LLM 输出分层结论、风险点与建议。',
    best: '排查建模缺口、评估改动影响面、需要一份可直接引用的分析结论。'
  },
  {
    key: 'fulltext', short: '全文',
    desc: '全量定义、注释、SWRL/SHACL 表达式词频匹配',
    how: '对全部要素的标题、业务定义、注释与表达式做分词与词频加权匹配，只看字面出现情况，不做语义相似度计算。',
    best: '想在约束、规则或 SWRL/SHACL 表达式里找某个词、函数名。'
  },
  {
    key: 'keyword', short: '关键词',
    desc: '类名、字段名、关系名、规则编号精确与前缀匹配',
    how: '只对名称类字段做精确匹配与前缀匹配（大小写不敏感），结果最稳定、延迟最低，但不做同义词与语义扩展。',
    best: '已知对象名、字段名或规则编号（如 R09、金额上限）需要精确定位。'
  }
]
const elementDefs = [
  { key: 'class', label: '业务对象' },
  { key: 'prop', label: '字段属性' },
  { key: 'rel', label: '对象关系' },
  { key: 'state', label: '状态机' },
  { key: 'constraint', label: '防呆约束' },
  { key: 'rule', label: '推导规则' },
  { key: 'event', label: '事件与时间窗' },
  { key: 'mapping', label: '物理映射与个体' },
  { key: 'instance', label: '图谱实例' }
]
const stateText = { todo: '等待中', doing: '进行中…', done: '已完成 ✓', skip: '降级跳过 ⚠', fail: '未完成 ×' }

const q = ref('')
const mode = ref('rag')
/** 当前检索方式的说明，用于首页搜索框下方提示 */
/** 当前检索方式的说明（仅在鼠标悬浮/聚焦下拉时以浮层展示） */
const modeMeta = computed(() => modeDefs.find(m => m.key === mode.value) || modeDefs[0])
const topK = ref(10)
/** 命中要素局部子图沿对象关系与继承外扩的跳数（1~5） */
const hops = ref(1)
/** 局部子图节点上限：0 表示不限 */
const nodeCap = ref(200)
const hopOptions = [1, 2, 3, 4, 5]
const nodeCapOptions = [20, 50, 100, 200, 500, 0]
const minScore = ref(0)
const rerankOn = ref(true)
const linkChains = ref(true)
const selTypes = ref([])
const sourceMode = ref('onto')
const joinOnline = ref(false)
const files = ref([])
const fileInput = ref(null)
const searching = ref(false)
const searchError = ref('')
const backend = ref('')
const hits = ref([])
const chains = ref([])
const answer = ref('')
const answerError = ref('')
const degradeNote = ref('')
const result = ref(null)
const activeCite = ref(-1)
const paramsOpen = ref(false)

const activeFilterCount = computed(() => {
  let n = selTypes.value.length
  if (topK.value !== 10) n += 1
  if (hops.value !== 1) n += 1
  if (nodeCap.value !== 200) n += 1
  if (Number(minScore.value || 0) > 0) n += 1
  if (!rerankOn.value) n += 1
  if (!linkChains.value) n += 1
  return n
})

/* ---------- 本体选择器：支持输入名称即时筛选 ---------- */
const ontoPickOpen = ref(false)
const ontoKw = ref('')
const ontoHi = ref(0)
const ontoInput = ref(null)
const ontoBox = ref(null)

const ontoFiltered = computed(() => {
  const k = ontoKw.value.trim().toLowerCase()
  const base = spaceId.value
    ? (ontos.value || []).filter(o => Number(o.space_id || 0) === Number(spaceId.value))
    : (ontos.value || [])
  return k ? base.filter(o => String(o.name || '').toLowerCase().includes(k)) : base
})

function openOntoPick() {
  ontoPickOpen.value = true
  ontoKw.value = ''
  const cur = ontoFiltered.value.findIndex(o => o.id === oid.value)
  ontoHi.value = cur >= 0 ? cur : 0
  nextTick(() => { if (ontoInput.value) ontoInput.value.focus() })
}
function closeOntoPick() { ontoPickOpen.value = false }
function moveOntoHi(d) {
  const n = ontoFiltered.value.length
  if (!n) return
  ontoHi.value = (ontoHi.value + d + n) % n
}
async function chooseOnto(o) {
  if (!o) return
  closeOntoPick()
  if (o.id !== oid.value) await pickOnto(o.id)
}
watch(ontoKw, () => { ontoHi.value = 0 })

function onDocDown(e) {
  if (!ontoPickOpen.value) return
  if (ontoBox.value && !ontoBox.value.contains(e.target)) closeOntoPick()
}
onMounted(() => document.addEventListener('mousedown', onDocDown))
onBeforeUnmount(() => document.removeEventListener('mousedown', onDocDown))

const samples = ['跨境大额交易触发哪些规则', '客户和账户之间是什么关系', '交易金额有什么限制', '哪些对象还没有物理映射']

const llmLabel = computed(() => currentLlm() || '未选择大模型')
const corpusCount = computed(() => {
  if (sourceMode.value === 'file') return files.value.reduce((s, f) => s + f.chunks, 0) + ' 片段'
  return (classes.value.length + rels.value.length + props.value.length +
    constraints.value.length + rules.value.length) + ' 项'
})

/** 要素总览：条形长度按各类要素实际数量相对最大值计算，不再一律 100% */
const elementBars = computed(() => {
  const rows = [
    { label: '业务对象', n: classes.value.length },
    { label: '对象关系', n: rels.value.length },
    { label: '字段属性', n: props.value.length },
    { label: '防呆约束', n: constraints.value.length },
    { label: '推导规则', n: rules.value.length },
    { label: '状态机', n: states.value.length },
    { label: '事件与时间窗', n: eventDefs.value.length + timeline.value.length },
    { label: '映射与个体', n: mappings.value.length + individuals.value.length }
  ]
  const max = Math.max(1, ...rows.map(r => r.n))
  return rows.map(r => ({ ...r, pct: r.n ? Math.max(6, Math.round(r.n / max * 100)) : 0 }))
})

function fmtScore(s) { return Number(s || 0).toFixed(2) }
function fmtSize(n) { return n > 1024 ? (n / 1024).toFixed(1) + ' KB' : (n || 0) + ' B' }
function toggleType(k) {
  const i = selTypes.value.indexOf(k)
  if (i >= 0) selTypes.value.splice(i, 1)
  else selTypes.value.push(k)
}
function useSample(s) { q.value = s; runSearch() }

/* ---------- 文件上传 ---------- */
async function onFiles(e) {
  const list = Array.from(e.target.files || [])
  for (const f of list) {
    if (files.value.some(x => x.name === f.name)) continue
    try {
      const text = await f.text()
      files.value.push({ name: f.name, size: f.size, text, chunks: Math.max(1, Math.ceil(text.length / 900)) })
    } catch (err) {
      toast(`读取 ${f.name} 失败：${err.message}`, 'err')
    }
  }
  if (e.target) e.target.value = ''
  if (files.value.length) outView.value = 'qa'
}
function removeFile(name) { files.value = files.value.filter(f => f.name !== name) }

/* ---------- 进度 ---------- */
const stageLabels = {
  load: '查询解析与数据源装载',
  recall: '多路要素召回',
  rerank: 'Cross-Encoder 语义精排',
  link: '本体拓扑与规则链路关联',
  synth: 'AI 综述分析 / 报告合成'
}
const stageHints = {
  load: '读取在线本体全要素或解析上传文件',
  recall: '关键词匹配 + 全文扫描 + bge-m3 向量化检索',
  rerank: '调用 38104 Reranker 重算相关度',
  link: '串联合并命中对象的上下游关系与约束规则',
  synth: '调用顶栏所选大模型生成结论或报告'
}
const stageHint = (k) => stageHints[k] || ''

const liveStages = ref([])
const progressPct = ref(0)
const progressMs = ref(0)
const progressPhase = ref('idle')
let stageTimer = 0
let stageT0 = 0

const progressPhaseText = computed(() => ({
  idle: '待检索', running: '进行中', done: '已完成', fail: '有异常'
}[progressPhase.value] || '待检索'))
const progressChipClass = computed(() => ({
  idle: '', running: 'blue', done: 'green', fail: 'red'
}[progressPhase.value] || ''))

const stagePlan = computed(() => {
  const keys = ['load', 'recall']
  if (['rag', 'ai_analyze'].includes(mode.value) && rerankOn.value) keys.push('rerank')
  keys.push('link')
  if (['rag', 'ai_analyze'].includes(mode.value) || outView.value === 'report') keys.push('synth')
  return keys
})

function startProgress() {
  if (stageTimer) { clearInterval(stageTimer); stageTimer = 0 }
  const plan = stagePlan.value
  liveStages.value = plan.map((k, i) => ({
    key: k, label: stageLabels[k], hint: stageHints[k],
    state: i === 0 ? 'doing' : 'todo', ms: 0
  }))
  progressPct.value = 6
  progressMs.value = 0
  progressPhase.value = 'running'
  stageT0 = Date.now()
  stageTimer = setInterval(() => {
    progressMs.value = Date.now() - stageT0
    const pct = Math.min(92, progressPct.value + 3 + Math.random() * 4)
    progressPct.value = Math.round(pct)
    const idx = Math.min(liveStages.value.length - 1, Math.floor(pct / (100 / liveStages.value.length)))
    liveStages.value.forEach((s, i) => {
      if (i < idx) s.state = 'done'
      else if (i === idx) s.state = 'doing'
      else if (s.state !== 'todo') s.state = 'todo'
    })
  }, 320)
}

function finishProgress(data) {
  if (stageTimer) { clearInterval(stageTimer); stageTimer = 0 }
  const real = data && Array.isArray(data.stages) ? data.stages : []
  if (real.length) {
    liveStages.value = real.map(s => ({ ...s, hint: s.hint || stageHints[s.key] }))
  } else {
    liveStages.value.forEach(s => { s.state = s.state === 'skip' ? 'skip' : 'done' })
  }
  progressPct.value = Math.min(100, Math.round(
    liveStages.value.filter(s => ['done', 'skip'].includes(s.state)).length /
    (liveStages.value.length || 1) * 100))
  progressMs.value = (data && data.latencyMs) || (stageT0 ? Date.now() - stageT0 : 0)
  progressPhase.value = 'done'
}

function failProgress(msg) {
  if (stageTimer) { clearInterval(stageTimer); stageTimer = 0 }
  const cur = liveStages.value.find(s => s.state === 'doing') || liveStages.value[0]
  if (cur) { cur.state = 'fail'; cur.hint = msg }
  progressPct.value = 100
  progressMs.value = stageT0 ? Date.now() - stageT0 : 0
  progressPhase.value = 'fail'
}

/* ---------- 检索 ---------- */
function buildPayload(forceReport = false) {
  return {
    oid: oid.value,
    q: q.value,
    mode: mode.value,
    top_k: topK.value,
    hops: hops.value,
    max_nodes: nodeCap.value,
    source_mode: sourceMode.value,
    element_types: selTypes.value,
    files: sourceMode.value === 'file' ? files.value.map(f => ({ name: f.name, text: f.text })) : [],
    join_online: sourceMode.value === 'file' ? joinOnline.value : false,
    rerank: rerankOn.value,
    min_score: Number(minScore.value || 0),
    link_chains: linkChains.value,
    report: forceReport || outView.value === 'report'
  }
}

async function runSearch(forceReport = false) {
  if (sourceMode.value === 'onto' && !q.value) return toast('请输入检索内容', 'warn')
  if (sourceMode.value === 'file' && !files.value.length) return toast('请先选择要检索的文件', 'warn')
  /* 从首页滚下来发起的检索，结果页从顶部开始展示 */
  const scroller = document.querySelector('.onx-main')
  if (scroller) scroller.scrollTop = 0
  searched.value = true
  searching.value = true
  searchError.value = ''
  answer.value = ''
  answerError.value = ''
  degradeNote.value = ''
  hits.value = []
  chains.value = []
  backend.value = ''
  activeCite.value = -1
  if (forceReport || outView.value === 'report') report.value = null
  startProgress()
  try {
    const data = await ontoQuery(buildPayload(forceReport))
    result.value = data
    hits.value = data.hits || []
    chains.value = data.chains || []
    backend.value = data.backend || ''
    answer.value = data.answer || ''
    answerError.value = data.answerError || ''
    degradeNote.value = data.degradeNote || ''
    if (data.report) { report.value = data.report; reportQuery.value = data.query || q.value }
    finishProgress(data)
    if (!hits.value.length && !answer.value) toast('没有匹配结果，可切换检索方式或放宽相关度', 'warn')
  } catch (e) {
    searchError.value = e.message || '检索失败'
    if (sourceMode.value === 'onto') {
      hits.value = localSearch(q.value).slice(0, topK.value)
      backend.value = 'local-keyword'
      if (hits.value.length) searchError.value += '，已回落为本地关键词匹配'
    }
    failProgress(e.message || '检索失败')
  } finally {
    searching.value = false
  }
}

/** 后端不可用时的本地关键词回落（仅在线本体） */
function localSearch(kw) {
  const k = String(kw || '').toLowerCase()
  const out = []
  const push = (type, typeLabel, step, title, content, score) => out.push({
    no: out.length + 1, type, typeLabel, step, id: title, title,
    subtitle: '', content: content || '（无描述）', score
  })
  classes.value.forEach(c => {
    if ((c.name + ' ' + (c.comment || '')).toLowerCase().includes(k)) push('class', '业务对象', 0, c.name, c.comment, 0.9)
  })
  rels.value.forEach(r => {
    if ((r.name + ' ' + (r.comment || '') + ' ' + r.subj_class + r.obj_class).toLowerCase().includes(k)) {
      push('rel', '对象关系', 1, r.name, `${r.subj_class} → ${r.obj_class}`, 0.8)
    }
  })
  rules.value.forEach(r => {
    if ((r.name + ' ' + (r.swrl || '')).toLowerCase().includes(k)) push('rule', '推导规则', 2, r.name || r.rule_code, r.swrl, 0.7)
  })
  constraints.value.forEach(c => {
    if ((c.name + ' ' + (c.expr || '')).toLowerCase().includes(k)) push('constraint', '防呆约束', 2, c.name, c.expr, 0.6)
  })
  return out
}

/** 文件片段没有对应的建模步骤，不能跳到建模页 */
function canLocate(h) {
  return !!h && h.type !== 'file' && h.step !== null && h.step !== undefined
}

/** 图谱实例不属于建模流水线的某一步，定位到「数据图谱投影」 */
function locateText(h) {
  return h?.type === 'instance' ? '去图谱查看' : `定位步骤 ${(h?.step ?? 0) + 2}`
}

function locate(h) {
  if (!canLocate(h)) return
  if (h.type === 'instance') { view.value = 'graph'; return }
  emit('goto', { tab: 'studio', step: (h.step ?? 0) + 1 })
}

/* ---------- 报告 ---------- */
const report = ref(null)
const reportQuery = ref('')
const reportHtml = computed(() => mdToHtml(report.value?.markdown || ''))
/** AI 综述按轻量 Markdown 渲染，避免把 ** 原样显示；有序列表跨分组连续编号 */
const answerHtml = computed(() => mdToHtml(answer.value || '', { continuousOl: true }))

async function ensureReport(force = false) {
  if (report.value && !force) { outView.value = 'report'; return }
  await runSearch(true)
}

function mdToHtml(md, opts = {}) {
  const continuousOl = !!opts.continuousOl
  const esc = (s) => String(s || '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  const demath = (s) => String(s || '')
    .replace(/\$?\\xrightarrow\{\\text\{([^}]*)\}\}\$?/g, (_, t) => ' → ' + t.replace(/\\_/g, '_'))
    .replace(/\$\\text\{([^}]*)\}\$/g, (_, t) => t.replace(/\\_/g, '_'))
    .replace(/\$([^$\n]{1,60})\$/g, (_, t) => t.replace(/\\_/g, '_').replace(/\\/g, ''))
  const inline = (s) => esc(demath(s))
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
  const lines = String(md || '').split('\n')
  const out = []
  let inList = false, inOl = false, inTable = false, tableRow = 0, olSeq = 0
  const closeList = () => {
    if (inList) { out.push('</ul>'); inList = false }
    if (inOl) { out.push('</ol>'); inOl = false }
  }
  const closeTable = () => { if (inTable) { out.push('</table>'); inTable = false; tableRow = 0 } }
  for (const raw of lines) {
    const line = raw.trimEnd()
    const t = line.trimStart()
    if (!t) { closeList(); closeTable(); continue }
    if (/^\|/.test(t)) {
      closeList()
      const cells = t.split('|').slice(1, -1).map(c => c.trim())
      if (cells.every(c => /^:?-+:?$/.test(c))) continue
      if (!inTable) { out.push('<table>'); inTable = true; tableRow = 0 }
      const tag = tableRow === 0 ? 'th' : 'td'
      out.push('<tr>' + cells.map(c => `<${tag}>${inline(c)}</${tag}>`).join('') + '</tr>')
      tableRow += 1
      continue
    }
    closeTable()
    if (/^#{4,}\s+/.test(t)) { closeList(); out.push(`<h6>${inline(t.replace(/^#{4,}\s+/, ''))}</h6>`); continue }
    if (/^###\s+/.test(t)) { closeList(); out.push(`<h5>${inline(t.replace(/^###\s+/, ''))}</h5>`); continue }
    if (/^##\s+/.test(t)) { closeList(); out.push(`<h4>${inline(t.replace(/^##\s+/, ''))}</h4>`); continue }
    if (/^#\s+/.test(t)) { closeList(); out.push(`<h3>${inline(t.replace(/^#\s+/, ''))}</h3>`); continue }
    if (/^>\s?/.test(t)) { closeList(); out.push(`<blockquote>${inline(t.replace(/^>\s?/, ''))}</blockquote>`); continue }
    if (/^(-{3,}|\*{3,})$/.test(t)) { closeList(); out.push('<hr>'); continue }
    if (/^[-*+]\s+/.test(t)) {
      if (inOl) { out.push('</ol>'); inOl = false }
      if (!inList) { out.push('<ul>'); inList = true }
      out.push(`<li>${inline(t.replace(/^[-*+]\s+/, ''))}</li>`)
      continue
    }
    if (/^\d+[.)]\s+/.test(t)) {
      if (inList) { out.push('</ul>'); inList = false }
      if (!inOl) {
        out.push(continuousOl && olSeq > 0 ? `<ol start="${olSeq + 1}">` : '<ol>')
        inOl = true
      }
      olSeq += 1
      out.push(`<li>${inline(t.replace(/^\d+[.)]\s+/, ''))}</li>`)
      continue
    }
    closeList()
    out.push(`<p>${inline(t)}</p>`)
  }
  closeList(); closeTable()
  return out.join('')
}

function copyText(text, okMsg = '已复制') {
  if (!text) return toast('暂无可复制内容', 'warn')
  const done = () => toast(okMsg)
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done))
  } else {
    fallbackCopy(text, done)
  }
}
function fallbackCopy(text, done) {
  const ta = document.createElement('textarea')
  ta.value = text
  ta.style.position = 'fixed'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  try { document.execCommand('copy'); done() } catch { toast('复制失败，请手动选择', 'err') }
  document.body.removeChild(ta)
}

function downloadReport(kind) {
  if (!report.value) return
  const base = 'onto-report-' + new Date().toISOString().slice(0, 10)
  let content = '', mime = 'text/plain;charset=utf-8', ext = 'md'
  if (kind === 'md') {
    content = report.value.markdown || ''
  } else if (kind === 'html') {
    content = `<!doctype html><meta charset="utf-8"><title>${report.value.title || '本体分析报告'}</title>` +
      '<style>body{font-family:-apple-system,"PingFang SC",sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#1d2129;line-height:1.7}' +
      'h1{font-size:24px}h2{font-size:19px;margin-top:28px}h3{font-size:16px}table{border-collapse:collapse;width:100%;font-size:13px}' +
      'th,td{border:1px solid #e7e7e7;padding:7px 9px;text-align:left}th{background:#f7f8fa}code{background:#f2f3f5;padding:1px 4px;border-radius:4px}' +
      'blockquote{color:#4e5969;border-left:3px solid #0052d9;margin:8px 0;padding:4px 12px;background:#f4f8ff}</style>' +
      `<body>${mdToHtml(report.value.markdown || '')}</body>`
    mime = 'text/html;charset=utf-8'; ext = 'html'
  } else {
    content = JSON.stringify(report.value, null, 2)
    mime = 'application/json;charset=utf-8'; ext = 'json'
  }
  const blob = new Blob([content], { type: mime })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `${base}.${ext}`
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 2000)
  toast(`已下载 .${ext} 报告`)
}

/* ---------- API 模式 ---------- */
const apiTabs = [
  { key: 'curl', label: 'cURL' },
  { key: 'python', label: 'Python' },
  { key: 'json', label: 'JSON 请求体' }
]
const apiTab = ref('curl')
const apiRes = ref(null)
const apiBusy = ref(false)
const queryPath = ONTO_QUERY_PATH

const apiPayload = computed(() => buildPayload())
const apiSnippets = computed(() => {
  const url = ontoApiOrigin() + queryPath
  const body = JSON.stringify(apiPayload.value, null, 2)
  const h = { ...genaiHeaders() }
  // 文档里不展示真实 API Key，避免截图/复制外泄
  if (h['X-Genai-Api-Key']) h['X-Genai-Api-Key'] = '<YOUR_API_KEY>'
  const headerLines = Object.entries({ 'Content-Type': 'application/json', ...h })
    .map(([k, v]) => `-H '${k}: ${v}'`).join(' \\\n  ')
  return {
    curl: { text: `curl -X POST '${url}' \\\n  ${headerLines} \\\n  -d '${body}'` },
    python: {
      text: `import requests\n\nurl = "${url}"\nheaders = ${JSON.stringify({ 'Content-Type': 'application/json', ...h }, null, 2)}\npayload = ${body}\n\nresp = requests.post(url, json=payload, headers=headers, timeout=60)\nprint(resp.status_code)\nprint(resp.json())`
    },
    json: { text: body }
  }
})

async function sendApi() {
  apiBusy.value = true
  apiRes.value = null
  try {
    const r = await ontoQueryDebug(apiPayload.value)
    let pretty = r.body
    try { pretty = JSON.stringify(JSON.parse(r.body), null, 2) } catch { /* 非 JSON */ }
    apiRes.value = { ...r, pretty: pretty.length > 20000 ? pretty.slice(0, 20000) + '\n…（已截断）' : pretty }
  } catch (e) {
    apiRes.value = { status: 0, ok: false, ms: 0, pretty: '请求失败：' + (e.message || e) }
  } finally {
    apiBusy.value = false
  }
}

/* ---------- 命中子图 ---------- */
const subGraph = computed(() => {
  const nodes = new Map()
  const edges = []
  const cap = Math.max(0, Number(nodeCap.value) || 0)
  const full = () => cap > 0 && nodes.size >= cap
  const aliasOf = new Map(classes.value.map(c => [c.name, c.alias || '']))
  const add = (name) => {
    if (!name || nodes.has(name) || full()) return false
    nodes.set(name, { id: name, name, alias: aliasOf.get(name) || '', type: '对象' })
    return true
  }
  hits.value.forEach(h => {
    if (h.type === 'class') add(h.title)
    else if (h.type === 'rel') {
      const m = String(h.subtitle || '').match(/^(.*?)\s*→\s*(.*?)\s*·/)
      if (m) { add(m[1].trim()); add(m[2].trim()) }
    } else if (h.type === 'prop') {
      const cn = String(h.title || '').split('.')[0]
      if (cn) add(cn)
    }
  })

  // 以命中对象为起点，沿对象关系与继承关系按跳数向外扩展
  const adj = new Map()
  const link = (a, b) => {
    if (!a || !b) return
    if (!adj.has(a)) adj.set(a, [])
    adj.get(a).push(b)
  }
  rels.value.forEach(r => { link(r.subj_class, r.obj_class); link(r.obj_class, r.subj_class) })
  classes.value.forEach(c => {
    if (!c.parent_name) return
    link(c.name, c.parent_name)
    link(c.parent_name, c.name)
  })
  const depth = Math.max(1, Math.min(5, Number(hops.value) || 1))
  const seen = new Set(nodes.keys())
  let frontier = [...seen]
  for (let d = 1; d <= depth && frontier.length && !full(); d++) {
    const next = []
    for (const k of frontier) {
      const neighbors = adj.get(k) || []
      for (const nb of neighbors) {
        if (full()) break
        if (add(nb)) { seen.add(nb); next.push(nb) }
      }
      if (full()) break
    }
    frontier = next
  }

  // 只保留两端都在子图内的对象关系
  const seenEdge = new Set()
  rels.value.forEach(r => {
    const a = r.subj_class, b = r.obj_class
    if (!a || !b || !nodes.has(a) || !nodes.has(b)) return
    const key = a + '>' + b + ':' + (r.name || '')
    if (seenEdge.has(key)) return
    seenEdge.add(key)
    edges.push({ source: a, target: b, type: r.name || '关联' })
  })
  // 继承边：子类 → 父类，虚线展示
  classes.value.forEach(c => {
    const p = c.parent_name
    if (!p || !nodes.has(c.name) || !nodes.has(p)) return
    const key = c.name + '>' + p
    if (seenEdge.has(key)) return
    seenEdge.add(key)
    edges.push({ source: c.name, target: p, type: '继承', kind: 'inherit' })
  })
  return { nodes: [...nodes.values()], edges }
})
function onSubPick(n) {
  const c = classes.value.find(x => x.name === n.name)
  if (c) emit('goto', { tab: 'studio', step: 1 })
}

/* ---------- 图谱投影 ---------- */
const dsId = ref((datasources.value[0] || {}).id || 1)
const graphView = ref(0)
const graphBusy = ref(false)
const graph = ref({ nodes: [], edges: [], totals: null, source: '', message: '', hasMore: false })
/** 当前图数据属于哪个本体，用于切换本体/子视图时判断是否需要重新取数 */
const graphOid = ref(0)
const pickedNode = ref(null)
const pickedEdge = ref('')
const neighbor = ref({ nodes: [], edges: [] })
const neighborBusy = ref(false)
/** 实例邻域展开跳数（后端支持 1~7，界面提供 1~3） */
const neighborDepth = ref(1)
const topTypes = ref([])

/* 服务端过滤：实体类型 / 关键词走 type、q 参数；关系类型在已载入边上过滤 */
const graphType = ref('')
const graphRel = ref('')
const graphQ = ref('')
const graphLimit = ref(260)
const GRAPH_PAGE_SIZE = 260
const nodeTypeOptions = ref([])
const relTypeOptions = ref([])
const nodePage = ref(1)
const NODE_PAGE_SIZE = 10
/** 图谱下方数据列表：默认收起，页签切换节点/关系边 */
const listTab = ref('nodes')
const listOpen = ref(false)
const objView = ref('kv')

async function loadGraph(autoSwitch = true, keepSelection = false) {
  graphBusy.value = true
  if (!keepSelection) {
    pickedNode.value = null
    pickedEdge.value = ''
    neighbor.value = { nodes: [], edges: [] }
    nodePage.value = 1
  }
  try {
    if (autoSwitch !== false) await autoPickDs()
    const data = graphView.value === 1
      ? await viewGraph(oid.value, dsId.value, graphLimit.value, graphQ.value, graphType.value)
      : await graphData(dsId.value, graphLimit.value, graphQ.value, graphType.value)
    graph.value = {
      nodes: data.nodes || [], edges: data.edges || [], totals: data.totals || null,
      source: data.source || '', message: data.message || '', hasMore: !!data.hasMore
    }
    graphOid.value = oid.value
    const stats = await dataStats(oid.value, dsId.value, graphView.value).catch(() => null)
    if (stats && stats.node_types) {
      const max = Math.max(...stats.node_types.map(t => t.count), 1)
      topTypes.value = stats.node_types.slice(0, 6).map(t => ({ ...t, pct: Math.round((t.count / max) * 100) }))
      nodeTypeOptions.value = stats.node_types
      relTypeOptions.value = stats.edge_types || []
    } else {
      topTypes.value = []
      nodeTypeOptions.value = []
      relTypeOptions.value = []
    }
  } catch (e) {
    toast(e.message, 'err')
    graph.value = { nodes: [], edges: [], totals: null, source: '', message: '', hasMore: false }
    graphOid.value = 0
  } finally {
    graphBusy.value = false
  }
}

/**
 * 自动为当前本体选定数据源：探测各数据源在本体投影下的节点数，取有数据且最多的一个；
 * 都没有数据时回退到第一个图谱数据源，保证物理图谱仍有内容可看。
 */
async function autoPickDs() {
  if (!datasources.value.length) await loadDatasources().catch(() => {})
  let best = 0
  let bestN = 0
  for (const d of datasources.value || []) {
    try {
      const r = await viewGraph(oid.value, d.id, 1)
      const n = Number((r.totals || {}).nodes || 0)
      if (n > bestN) { bestN = n; best = d.id }
    } catch (e) { /* 单个数据源不可用时继续尝试下一个 */ }
  }
  if (!best) {
    best = (datasources.value.find(d => d.type === 'graph-ref') || datasources.value[0] || {}).id || 1
  }
  dsId.value = best
}

function reloadGraph() { loadGraph(true, false) }
/** 应用实体类型/关键词筛选：命中集应当全量展示，带筛选时直接取满后端窗口上限（筛选态不自动跳数据源） */
function applyGraphFilter() {
  graphLimit.value = (graphType.value || graphQ.value) ? 5000 : 260
  loadGraph(false)
}
/** 关系类型在已载入边上过滤：稀有类型可能落在窗口外，指定类型时先把边全量取回，避免误报 0 条 */
function onRelFilter() {
  pickedEdge.value = ''
  nodePage.value = 1
  if (graphRel.value && graph.value.hasMore && graphLimit.value < 5000) {
    graphLimit.value = 5000
    loadGraph(false)
  }
}
function resetGraphFilter() {
  graphType.value = ''
  graphRel.value = ''
  graphQ.value = ''
  graphLimit.value = 260
  loadGraph(false)
}
function loadMoreGraph() {
  const next = Math.min(5000, graphLimit.value + GRAPH_PAGE_SIZE)
  if (next === graphLimit.value) return
  graphLimit.value = next
  loadGraph(false, true)
}

function setGraphView(v) { graphView.value = v; graphLimit.value = 260; loadGraph() }

function onPickNode(n) {
  pickedNode.value = n
  pickedEdge.value = ''
  neighbor.value = { nodes: [], edges: [] }
  metaTab.value = 'class'
}

/* ---------- 节点/关系列表与度数 ---------- */
function nodeKeyOf(n) {
  if (!n) return ''
  const v = n.id !== undefined ? n.id : (n.node_id !== undefined ? n.node_id : n.name)
  return String(v ?? '')
}
function edgeEnd(e, which) {
  const v = which === 'source'
    ? (e.source !== undefined ? e.source : (e.source_id !== undefined ? e.source_id : (e.from !== undefined ? e.from : e.start)))
    : (e.target !== undefined ? e.target : (e.target_id !== undefined ? e.target_id : (e.to !== undefined ? e.to : e.end)))
  return String(v ?? '')
}
function edgeTypeOf(e) { return String(e.type || e.rel || e.rel_type || '') }
function edgeKey(e) { return `${edgeEnd(e, 'source')}>${edgeEnd(e, 'target')}:${edgeTypeOf(e)}` }
function nodeLabelOf(key) {
  const k = String(key ?? '')
  const n = graph.value.nodes.find(x => nodeKeyOf(x) === k)
  return (n && (n.name || n.label)) || k
}

/** 数据图谱节点悬浮卡：按物理映射把节点实体类型关联回本体类，取其推导规则与防呆约束 */
function nodeRulesOf(node) {
  const type = String(node?.type || node?.group || '')
  if (!type) return { classes: [], rules: [], constraints: [] }
  const ontoTypes = new Set([type])
  ;(mappings.value || []).forEach(m => {
    if ((m.kind || 'node') !== 'edge' && (m.physical_type === type || m.onto_type === type)) {
      if (m.onto_type) ontoTypes.add(m.onto_type)
    }
  })
  const hit = (t) => {
    const s = String(t || '').toLowerCase()
    return [...ontoTypes].some(c => c && s.includes(c.toLowerCase()))
  }
  const rs = (rules.value || []).filter(r => hit(r.swrl) || hit(r.name) || hit(r.rule_code))
  const cs = (constraints.value || []).filter(c => hit(c.expr) || hit(c.name))
  return { classes: [...ontoTypes], rules: rs, constraints: cs }
}

const graphListNodes = computed(() => {
  if (!graphRel.value) return displayGraph.value.nodes
  const keep = new Set()
  for (const e of graphListEdges.value) {
    const s = edgeEnd(e, 'source'), t = edgeEnd(e, 'target')
    if (s) keep.add(String(s))
    if (t) keep.add(String(t))
  }
  return displayGraph.value.nodes.filter(n => keep.has(String(nodeKeyOf(n))))
})
const graphListEdges = computed(() => {
  const edges = displayGraph.value.edges
  return graphRel.value ? edges.filter(e => edgeTypeOf(e) === graphRel.value) : edges
})
const nodeDegree = computed(() => {
  const d = {}
  displayGraph.value.edges.forEach(e => {
    const s = edgeEnd(e, 'source'), t = edgeEnd(e, 'target')
    if (s) d[s] = (d[s] || 0) + 1
    if (t) d[t] = (d[t] || 0) + 1
  })
  return d
})
const nodePageCount = computed(() => Math.max(1, Math.ceil(graphListNodes.value.length / NODE_PAGE_SIZE)))
const pagedGraphNodes = computed(() =>
  graphListNodes.value.slice((nodePage.value - 1) * NODE_PAGE_SIZE, nodePage.value * NODE_PAGE_SIZE))

function pickListNode(n) {
  onPickNode(n)
  panelTab.value = 'info'
}
function pickEdgeRow(e) {
  const src = graph.value.nodes.find(x => nodeKeyOf(x) === edgeEnd(e, 'source'))
  if (src) onPickNode(src)
  pickedEdge.value = edgeKey(e)
  panelTab.value = 'info'
}

async function loadNeighbors() {
  if (!pickedNode.value) return
  neighborBusy.value = true
  try {
    const data = await neighbors(oid.value, dsId.value, pickedNode.value.id, neighborDepth.value, graphView.value)
    neighbor.value = {
      nodes: data.nodes || [],
      edges: data.edges || [],
      node_count: data.node_count || (data.nodes || []).length,
      edge_count: data.edge_count || (data.edges || []).length
    }
  } catch (e) { toast(e.message, 'err') } finally { neighborBusy.value = false }
}

/* ---------- 右侧面板：节点元数据 / AI 操作 / 审计日志 ---------- */
const panelTab = ref('info')

/** 节点物理类型 → 本体实体类（映射可能一对多，如 人物 → person/male/female） */
const pickedClasses = computed(() => {
  const n = pickedNode.value
  if (!n) return []
  const t = String(n.type || '')
  const names = new Set()
  if (classNames.value.includes(t)) names.add(t)
  mappings.value.forEach(m => {
    if (m.kind === 'node' && (String(m.physical_type) === t || String(m.onto_type) === t)) names.add(String(m.onto_type))
  })
  return classes.value.filter(c => names.has(String(c.name)))
})
const pickedClassNames = computed(() => pickedClasses.value.map(c => String(c.name)))

const metaTabs = [
  { key: 'class', label: '实体类' },
  { key: 'object', label: '对象数据' },
  { key: 'prop', label: '属性' },
  { key: 'state', label: '状态' },
  { key: 'rel', label: '关系' },
  { key: 'rule', label: '约束规则' },
  { key: 'event', label: '事件' },
  { key: 'version', label: '版本' }
]
const metaTab = ref('class')
const metaTabLabel = computed(() => (metaTabs.find(t => t.key === metaTab.value) || {}).label || '')

function parseProps(raw) {
  if (!raw) return {}
  if (typeof raw === 'object') return raw
  try { const v = JSON.parse(raw); return v && typeof v === 'object' ? v : {} } catch { return {} }
}

const pickedObjectRows = computed(() => {
  const n = pickedNode.value
  if (!n) return []
  const rows = [
    { key: 'x-id', title: '节点 ID', sub: String(n.id ?? '') },
    { key: 'x-type', title: '实体类型', chip: String(n.type || ''), sub: '' }
  ]
  const p = parseProps(n.props)
  Object.entries(p).forEach(([k, v]) => {
    rows.push({
      key: 'p-' + k, title: k,
      sub: v !== null && typeof v === 'object' ? JSON.stringify(v) : (String(v ?? '') || '—')
    })
  })
  if (!Object.keys(p).length && n.props) rows.push({ key: 'x-raw', title: '原始数据', code: String(n.props) })
  return rows
})

const pickedPropRows = computed(() =>
  pickedClassNames.value.flatMap(cn => (propsByClass.value[cn] || []).map(p => ({
    key: 'prop-' + p.id,
    title: p.name,
    chip: p.data_type || '',
    sub: [p.nullable ? '可空' : '必填',
      p.enum_values ? '枚举 ' + p.enum_values : '',
      p.value_range ? '范围 ' + p.value_range : '',
      p.comment].filter(Boolean).join(' · ')
  })))
)

const pickedStateRows = computed(() =>
  pickedClassNames.value.flatMap(cn => (statesByClass.value[cn] || []).map(s => ({
    key: 'st-' + s.id,
    title: (s.from_state ? s.from_state + ' → ' : '初始 → ') + (s.to_state || ''),
    chip: s.is_initial ? '初始态' : (s.is_terminal ? '终态' : ''),
    sub: [s.guard_expr, s.event_def_id ? '事件 #' + s.event_def_id : '',
      s.rule_id ? '规则 #' + s.rule_id : ''].filter(Boolean).join(' · ')
  })))
)

const pickedRelRows = computed(() => {
  const seen = new Set()
  const rows = []
  pickedClassNames.value.forEach(cn => (relsByClass.value[cn] || []).forEach(r => {
    if (seen.has(r.id)) return
    seen.add(r.id)
    rows.push({
      key: 'rel-' + r.id,
      title: r.name,
      chip: r.cardinality || '',
      sub: `${r.subj_class || '?'} → ${r.obj_class || '?'}${r.comment ? ' · ' + r.comment : ''}`
    })
  }))
  return rows
})

const pickedRuleRows = computed(() => {
  const names = pickedClassNames.value
  if (!names.length) return []
  const hit = (s) => names.some(n => String(s || '').includes(n))
  const rows = []
  constraints.value.filter(c => hit(c.expr) || hit(c.name)).forEach(c => rows.push({
    key: 'con-' + c.id,
    title: c.name,
    chip: c.ctype || '约束',
    sub: [c.severity, c.expr].filter(Boolean).join(' · ')
  }))
  rules.value.filter(r => hit(r.swrl) || hit(r.name) || hit(r.rule_code)).forEach(r => rows.push({
    key: 'rule-' + r.id,
    title: r.name || r.rule_code,
    chip: '规则 ' + (r.rule_code || ''),
    sub: [r.severity || r.priority, r.enabled ? '已启用' : '已停用'].filter(Boolean).join(' · '),
    code: r.swrl || ''
  }))
  return rows
})

const pickedEventRows = computed(() => {
  const names = pickedClassNames.value
  return eventDefs.value
    .filter(e => names.includes(String(e.class_name || '')))
    .map(e => ({
      key: 'ev-' + e.id,
      title: e.name,
      chip: e.trigger_type || '事件',
      sub: [e.time_semantics, e.description].filter(Boolean).join(' · ')
    }))
})

const pickedVersionRows = computed(() => {
  const rows = []
  const cur = activeOnto.value
  if (cur) {
    rows.push({
      key: 'cur',
      title: '当前状态 ' + (cur.version ? '已发布' : '未发布'),
      chip: cur.status || '',
      sub: `本体「${cur.name || ''}」当前建模状态`
    })
  }
  ;(versions.value || []).slice(0, 6).forEach(v => rows.push({
    key: 'ver-' + v.id,
    title: '已发布',
    chip: v.env || '',
    sub: [v.state, fmtShortTime(v.created_at), v.commit_note || v.note].filter(Boolean).join(' · ')
  }))
  return rows
})

/** 节点物理类型命中的 TBox ↔ ABox 映射（元数据） */
const pickedMappingRows = computed(() => {
  const n = pickedNode.value
  if (!n) return []
  const t = String(n.type || '')
  return mappings.value
    .filter(m => pickedClassNames.value.includes(String(m.onto_type)) || String(m.physical_type) === t)
    .map(m => ({
      key: 'map-' + m.id,
      title: `${m.onto_type} ⇄ ${m.physical_type}`,
      chip: m.kind || 'node',
      sub: '物理映射（' + (m.kind === 'edge' ? '关系边' : '节点') + '）'
    }))
})

const pickedNodeJson = computed(() => {
  const n = pickedNode.value
  if (!n) return '{}'
  return JSON.stringify({
    id: n.id ?? n.node_id ?? n.name,
    name: n.name,
    type: n.type,
    props: parseProps(n.props)
  }, null, 2)
})

const metaRows = computed(() => {
  switch (metaTab.value) {
    case 'class':
      return pickedClasses.value.map(c => ({
        key: 'cls-' + c.id,
        title: c.name,
        chip: c.alias || c.category || '',
        sub: [c.comment, c.parent_name ? '父类 ' + c.parent_name : '',
          c.pk_hint ? '主键 ' + c.pk_hint : ''].filter(Boolean).join(' · ')
      })).concat(pickedMappingRows.value)
    case 'object': return pickedObjectRows.value
    case 'prop': return pickedPropRows.value
    case 'state': return pickedStateRows.value
    case 'rel': return pickedRelRows.value
    case 'rule': return pickedRuleRows.value
    case 'event': return pickedEventRows.value
    case 'version': return pickedVersionRows.value
    default: return []
  }
})

function metaCount(key) {
  if (key === 'class') return pickedClasses.value.length
  if (key === 'object') return pickedObjectRows.value.length
  if (key === 'prop') return pickedPropRows.value.length
  if (key === 'state') return pickedStateRows.value.length
  if (key === 'rel') return pickedRelRows.value.length
  if (key === 'rule') return pickedRuleRows.value.length
  if (key === 'event') return pickedEventRows.value.length
  if (key === 'version') return pickedVersionRows.value.length
  return 0
}

/* ---------- AI 操作：自然语言 → 受控命令 → 结果回灌图谱 ---------- */
const aiIntent = ref('')
const aiBusy = ref(false)
const aiPreview = ref(null)
const aiResult = ref(null)
const aiCmdText = ref('')

const riskClass = (risk) => (risk === 'high' ? 'red' : (risk === 'medium' ? 'orange' : 'green'))
const aiRunLabel = computed(() => {
  const cmd = String(aiCmdText.value || (aiPreview.value && aiPreview.value.command) || '').trim()
  if (/^(?:SHOW|SELECT|MATCH|查询)/i.test(cmd)) return '查询并回灌图谱'
  const risk = aiPreview.value && aiPreview.value.risk
  return risk === 'high' ? '确认执行（高风险）' : '确认执行'
})

const AI_SECTION_LABELS = {
  ontology: '本体', classes: '实体类', rels: '关系', mappings: '物理映射', constraints: '约束',
  rules: '规则', events: '事件', individuals: '对象实例', timeline: '时间窗', stages: '阶段',
  defs: '定义', shacl: 'SHACL 校验', checks: '一致性检查', reason: '推理结果'
}

function rowLabel(r) {
  if (!r || typeof r !== 'object') return String(r || '')
  return String(r.name || r.label || r.rule_code || r.event_code || r.onto_type || r.iri
    || r.def_key || r.stage_key || r.id || '')
}

const aiSections = computed(() => {
  const d = (aiResult.value && aiResult.value.data) || {}
  const out = []
  Object.entries(AI_SECTION_LABELS).forEach(([k, label]) => {
    const v = d[k]
    if (!v) return
    if (Array.isArray(v)) {
      if (!v.length) return
      out.push({ key: k, label, total: v.length, preview: v.slice(0, 4).map(rowLabel).filter(Boolean).join(' · ') })
    } else if (typeof v === 'object') {
      out.push({ key: k, label, total: Object.keys(v).length, preview: JSON.stringify(v).slice(0, 120) })
    }
  })
  return out
})

/** AI 只读查询的命中过滤：按返回的映射类型 / 类名 / 关键词筛图节点 */
const aiFocus = ref(null)
const aiFocusMatched = computed(() => {
  if (!aiFocus.value) return null
  const sections = aiFocus.value.sections || {}
  const physicalTypes = new Set()
  const ontoTypes = new Set()
  ;(sections.mappings || []).forEach(m => {
    if (m.physical_type) physicalTypes.add(String(m.physical_type))
  })
  ;(sections.classes || []).forEach(c => ontoTypes.add(String(c.name)))
  ;(sections.rels || []).forEach(r => ontoTypes.add(String(r.name)))
  ;(sections.individuals || []).forEach(i => ontoTypes.add(String(i.type_name || '')))
  mappings.value.forEach(m => {
    if (ontoTypes.has(String(m.onto_type))) physicalTypes.add(String(m.physical_type))
  })
  const tokens = aiFocus.value.tokens || []
  const hitNode = (n) => {
    if (physicalTypes.has(String(n.type || ''))) return true
    const blob = (String(n.name || '') + ' ' + String(n.id || '') + ' ' + String(n.props || '')).toLowerCase()
    return tokens.some(t => t.length >= 2 && blob.includes(t.toLowerCase()))
  }
  const nodes = graph.value.nodes.filter(hitNode)
  const keep = new Set(nodes.map(n => String(n.id !== undefined ? n.id : (n.node_id !== undefined ? n.node_id : n.name))))
  const edges = graph.value.edges.filter(e => {
    const s = String(e.source !== undefined ? e.source : (e.source_id !== undefined ? e.source_id : (e.from !== undefined ? e.from : '')))
    const t = String(e.target !== undefined ? e.target : (e.target_id !== undefined ? e.target_id : (e.to !== undefined ? e.to : '')))
    return keep.has(s) && keep.has(t)
  })
  return { nodes, edges }
})

const aiMatchNodes = computed(() => {
  const m = aiFocusMatched.value
  return m ? m.nodes : []
})
const aiHitCount = computed(() => aiMatchNodes.value.length)

const displayGraph = computed(() => {
  const m = aiFocusMatched.value
  if (m && m.nodes.length) return { nodes: m.nodes, edges: m.edges }
  return { nodes: graph.value.nodes, edges: graph.value.edges }
})

function clearAiFocus() { aiFocus.value = null }

async function askAi() {
  if (!aiIntent.value) return toast('请先描述要做的操作', 'warn')
  aiBusy.value = true
  try {
    const p = await aiCommand(aiIntent.value)
    aiPreview.value = p
    aiCmdText.value = p.command || ''
    aiResult.value = null
  } catch (e) { toast(e.message, 'err') } finally { aiBusy.value = false }
}

async function runAi() {
  const cmd = String(aiCmdText.value || '').trim()
  if (!cmd) return toast('命令为空，无法执行', 'warn')
  aiBusy.value = true
  try {
    const res = await executeCommand(cmd, true, 'ai')
    aiResult.value = res
    if (!res.ok) {
      toast(res.message || '命令未执行', 'warn')
      return
    }
    toast(res.message || '指令已执行')
    if (res.command_type === 'snapshot') {
      applyAiFocus(cmd, aiPreview.value && aiPreview.value.params)
    } else {
      aiFocus.value = null
      await loadBundle(oid.value)
      await loadGraph(false)
      loadAudit()
    }
  } catch (e) { toast(e.message, 'err') } finally { aiBusy.value = false }
}

function applyAiFocus(command, params) {
  const raw = String((params && params.q) || command || '').replace(/^(?:SHOW|SELECT|MATCH|查询)\s*/i, '')
  const tokens = raw.split(/[\s,，、；;:：/\\?？。!！]+/)
    .map(t => t.trim())
    .filter(t => t.length >= 2 && !['查询', '显示', '列出', '查看', '检索', '找出', '所有', '全部', '哪些', '什么', '之间', '关系'].includes(t))
  aiFocus.value = { q: raw, tokens, sections: (aiResult.value && aiResult.value.data) || {} }
  if (aiMatchNodes.value.length) {
    toast(`已在地图中高亮 ${aiMatchNodes.value.length} / ${graph.value.nodes.length} 个节点`)
  } else {
    aiFocus.value = null
    toast('查询结果未命中当前图数据，已保留全量视图', 'warn')
  }
}

/* ---------- 审计日志 ---------- */
const audits = ref([])
const auditBusy = ref(false)

const OP_TEXT = {
  create_onto: '新建本体', update_onto: '修改本体', delete_onto: '删除本体',
  create_class: '新增类', update_class: '修改类', delete_class: '删除类',
  create_rel: '新增关系', update_rel: '修改关系', delete_rel: '删除关系',
  create_mapping: '绑定映射', delete_mapping: '解绑映射',
  create_prop: '新增属性', update_prop: '修改属性', delete_prop: '删除属性',
  create_state: '新增状态迁移', delete_state: '删除状态迁移',
  create_event_def: '新增事件定义', delete_event_def: '删除事件定义',
  create_constraint: '新增约束', update_constraint: '修改约束', delete_constraint: '删除约束',
  validate_constraints: '约束校验',
  create_rule: '新增规则', update_rule: '修改规则', delete_rule: '删除规则',
  create_event: '新增事件', update_event: '修改事件', delete_event: '删除事件',
  create_individual: '新增个体', update_individual: '修改个体', delete_individual: '删除个体',
  check_individuals: '实例检测',
  create_temporal: '新增时间窗', update_temporal: '修改时间窗', delete_temporal: '删除时间窗',
  import: '批量导入', restore: '版本恢复',
  commit_version: '提交版本', release_version: '发布版本', rollback_version: '回滚版本',
  run_reason: '运行推理', v2_seed: '写入内置要素', seed: '数据落库',
  create_graph: '新建图谱', create_datasource: '新增数据源',
  save_stages: '保存阶段', stage_apply: '应用阶段产物', save_defs: '保存要素定义',
  execute_blocked: '指令已拦截', execute_rejected: '指令未识别', execute_need_confirm: '指令待确认'
}
const EXEC_TEXT = {
  snapshot: '只读查询', create_class: '新增类', delete_class: '删除类', create_property: '新增属性',
  create_relation: '新增关系', create_rule: '新增规则', create_constraint: '新增约束',
  create_event: '新增事件', validate: '校验', reason: '推理'
}

function opText(op) {
  const k = String(op || '')
  if (OP_TEXT[k]) return OP_TEXT[k]
  if (k.startsWith('execute_')) {
    const t = k.slice(8)
    return '指令 · ' + (EXEC_TEXT[t] || t)
  }
  return k || '操作'
}

async function loadAudit() {
  if (!oid.value) return
  auditBusy.value = true
  try {
    const data = await auditList(oid.value, 30)
    audits.value = Array.isArray(data) ? data : ((data && (data.items || data.list)) || [])
  } catch (e) { toast(e.message, 'err') } finally { auditBusy.value = false }
}

function switchPanel(tab) {
  panelTab.value = tab
  if (tab === 'audit') loadAudit()
}

/* ---------- 推理沙盒 ---------- */
/* ---------- 本体空间 / 本体 两级选择（数据图谱投影、推理验证沙盒共用） ---------- */
/** 默认跟随当前本体所属空间 */
const spaceId = ref(Number(activeOnto.value?.space_id || 0))
const spaceOntos = computed(() => (spaceId.value
  ? ontos.value.filter(o => Number(o.space_id || 0) === Number(spaceId.value))
  : ontos.value))
const reasoner = ref('HermiT')
const reasonBusy = ref(false)
const reasonResult = ref(null)
const indForm = reactive({ iri: '', type_name: '', props: '' })
const indCheck = ref(null)
const busy = ref(false)

async function doReason() {
  reasonBusy.value = true
  try {
    reasonResult.value = await runReason(reasoner.value)
    toast('推理完成')
  } catch (e) { toast(e.message, 'err') } finally { reasonBusy.value = false }
}

async function saveIndividual() {
  if (!indForm.iri) return toast('请填写个体标识', 'warn')
  busy.value = true
  try {
    await addIndividual({ iri: indForm.iri, type_name: indForm.type_name, props: indForm.props, note: '' })
    indForm.iri = ''; indForm.props = ''
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function removeIndividual(i) {
  busy.value = true
  try { await deleteIndividual(i.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function runIndividualCheck() {
  busy.value = true
  try { indCheck.value = await checkIndividuals(); toast('个体检查完成') }
  catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

onMounted(async () => {
  if (!datasources.value.length) await loadDatasources().catch(() => {})
  const pref = datasources.value.find(d => d.type === 'graph-ref') || datasources.value[0]
  dsId.value = (pref || {}).id || 1
  if (view.value === 'graph') loadGraph()
  liveStages.value = stagePlan.value.map((k, i) => ({
    key: k, label: stageLabels[k], hint: stageHints[k], state: 'todo', ms: 0
  }))
})

onBeforeUnmount(() => { if (stageTimer) clearInterval(stageTimer) })

/* 进入图谱投影子视图时自动加载一次，避免空白等待或残留其它本体的投影 */
watch(view, (v) => {
  if (v === 'graph' && !graphBusy.value && (graphOid.value !== oid.value || !graph.value.nodes.length)) loadGraph()
})

/* 切换本体后图数据必须重新取，否则会残留上一个本体的投影结果 */
watch(oid, () => {
  aiFocus.value = null
  aiPreview.value = null
  aiResult.value = null
  audits.value = []
  if (view.value === 'graph') {
    if (panelTab.value === 'audit') loadAudit()
    loadGraph()
  }
})

/* 沙盒切空间：当前本体不在该空间时，自动切到空间内第一个本体 */
watch(spaceId, (sp) => {
  if (!sp) return
  if (spaceOntos.value.some(o => o.id === oid.value)) return
  const first = spaceOntos.value[0]
  if (first) onScopeChange(String(first.id))
})

/* 本体从其它入口切换时，空间选择跟着走（仅在已按空间筛选时同步） */
watch(activeOnto, (o) => {
  const sp = Number(o?.space_id || 0)
  if (spaceId.value && sp && sp !== Number(spaceId.value)) spaceId.value = sp
})
</script>
