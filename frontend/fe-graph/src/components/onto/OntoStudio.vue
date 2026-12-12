<template>
  <div class="onx-pane">
    <!-- ===== 顶部：本体切换 + 步骤向导 ===== -->
    <div class="onx-card">
      <div class="onx-card-b">
        <div class="onx-studio-top">
          <span class="onx-faint">本体空间</span>
          <select class="onx-select" style="max-width:170px" :value="String(pickSpaceId)"
                  title="按本体空间过滤" @change="onPickSpace($event.target.value)">
            <option value="0">全部空间</option>
            <option v-for="s in spaces" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
          </select>
          <span class="onx-faint">本体</span>
          <select class="onx-select" :value="oid" @change="pickOnto($event.target.value)">
            <option v-for="o in pickOntos" :key="o.id" :value="o.id">{{ o.name }}{{ o.version ? ' · 已发布' : '' }}</option>
          </select>
          <span class="onx-faint onx-mono" style="max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ activeOnto?.namespace || '—' }}</span>
          <span v-if="classes.length" class="onx-chip green">
            已装载 {{ classes.length }} 对象 · {{ props.length + rels.length }} 属性关系 · {{ constraints.length + rules.length }} 规则
          </span>
          <span v-else class="onx-chip orange">未装载要素</span>
          <span class="onx-chip" :class="errorCount ? 'red' : 'green'">
            {{ errorCount ? errorCount + ' 项一致性问题' : '一致性通过' }}
          </span>
          <span class="onx-grow"></span>
          <button class="onx-btn sm" @click="showSpec = !showSpec"><OnxIcon name="book" :size="13" />规范说明</button>
          <button class="onx-btn sm" :disabled="loading" @click="refresh">↻ 刷新要素</button>
          <button v-if="classes.length" class="onx-btn sm danger" :disabled="resetting" @click="resetAll">
            {{ resetting ? '清空中…' : '清空并重新开始' }}
          </button>
        </div>

        <div ref="stepsRef" class="onx-steps" style="margin-top:10px">
          <button v-for="(s, i) in steps" :key="s.key" class="onx-step"
                  :class="{ on: step === i, done: !stepLocked(i) && stepDone(i), locked: stepLocked(i) }"
                  :title="stepLocked(i) ? '先完成「导入本体」装配后解锁' : s.desc" @click="goStep(i)">
            <span class="onx-step-n"><OnxIcon v-if="stepLocked(i)" name="lock" :size="12" style="margin:0" /><template v-else>{{ stepDone(i) ? '✓' : i + 1 }}</template></span>
            <span class="onx-step-t">
              <b>{{ s.title }}</b>
              <span>{{ s.desc }}</span>
            </span>
          </button>
        </div>
      </div>
    </div>

    <!-- 规范说明（派生公理 / 函数术语等只读定义） -->
    <div v-if="showSpec" class="onx-card">
      <div class="onx-card-h"><span>本体要素规范说明</span><i>{{ defs.length }} 项</i></div>
      <div class="onx-card-b">
        <div v-if="!defs.length" class="onx-empty"><b>暂无规范说明</b></div>
        <div v-else class="onx-list">
          <div v-for="d in defs" :key="d.def_key" class="onx-item">
            <div class="onx-item-main">
              <div class="onx-item-t">{{ d.title || d.def_key }}</div>
              <div class="onx-item-s">{{ d.content }}</div>
              <div v-if="d.points" class="onx-code">{{ d.points }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ================= 态 B：AI 建模配置审阅与装载 ================= -->
    <template v-if="state === 'B'">
      <div class="onx-card">
        <div class="onx-card-h wrap">
          <span><OnxIcon name="spark" :size="14" />AI 领域分析配置已就绪</span>
          <i>共 {{ bpTotal }} 项配置 · 预检 {{ bpIssueCount }} 冲突</i>
          <span class="onx-grow"></span>
          <button class="onx-btn xs" :disabled="bpRunning" @click="generateBlueprint">重新分析</button>
          <button class="onx-btn xs" @click="resetBlueprint">放弃草案</button>
          <button class="onx-btn xs primary" :disabled="assembling || !bpSelectedCount" @click="assembleBlueprint()">
            <OnxIcon name="plus" :size="13" />{{ assembling ? '装载中…' : `确认装载所选（${bpSelectedCount} 项）` }}
          </button>
        </div>
        <div class="onx-card-b">
          <div class="onx-bp-steps">
            <span v-for="(s, i) in bpStepDefs" :key="s.key" class="onx-bp-step done">
              <i>✓</i>{{ s.label }}<b v-if="s.count">{{ s.count }}</b>
            </span>
          </div>
          <div class="onx-toolbar" style="margin-top:10px">
            <div class="onx-seg sm scroll">
              <button v-for="g in BP_GROUPS" :key="g.key" :class="{ on: bpGroup === g.key }" @click="bpGroup = g.key">
                {{ g.label }}（{{ groupCount(g) }}）
              </button>
            </div>
            <span class="onx-grow"></span>
            <button class="onx-btn xs" @click="toggleGroup(curGroup)">全选 / 反选本组</button>
            <span class="onx-chip">已选 {{ bpSelectedCount }} / {{ bpTotal }}</span>
          </div>

          <div v-if="!bpTotal" class="onx-empty" style="margin-top:10px">
            <b>草案为空</b><span>请补充业务描述后重新分析</span>
          </div>

          <div v-for="sec in curGroup.sections" :key="sec" style="margin-top:12px">
            <template v-if="sectionItems(sec).length">
              <div class="onx-bp-sub">
                <b>{{ sectionLabel(sec) }}</b>
                <span>{{ sectionItems(sec).length }} 条</span>
                <span class="onx-grow"></span>
                <span class="onx-hint">可直接在表格内修改名称、类型与定义</span>
              </div>
              <div class="onx-scroll" style="max-height:340px">
                <table class="onx-table">
                  <thead>
                    <tr>
                      <th style="width:34px"></th>
                      <th v-for="c in bpCols(sec)" :key="c.key" :style="c.width ? { width: c.width } : null">{{ c.label }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="it in sectionItems(sec)" :key="it.id">
                      <td>
                        <input type="checkbox" :checked="isBpSel(sec, it)" @change="toggleBp(sec, it)" />
                      </td>
                      <td v-for="c in bpCols(sec)" :key="c.key">
                        <select v-if="c.type === 'select'" v-model="it[c.key]" class="onx-select sm" style="width:100%">
                          <option v-for="o in c.options" :key="o" :value="o">{{ o }}</option>
                        </select>
                        <input v-else v-model="it[c.key]" class="onx-input sm" style="width:100%" :placeholder="c.label" />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </div>

          <div v-if="bpIssues.length" class="onx-checks" style="margin-top:12px">
            <div v-for="(p, i) in bpIssues" :key="i" class="onx-check warn"><span class="ic">!</span><span>{{ p }}</span></div>
          </div>

          <div class="onx-actions" style="margin-top:14px">
            <button class="onx-btn" @click="resetBlueprint">放弃草案</button>
            <span class="onx-grow"></span>
            <button class="onx-btn primary" :disabled="assembling || !bpSelectedCount" @click="assembleBlueprint()">
              <OnxIcon name="plus" :size="13" />{{ assembling ? '装载中…' : `确认装载所选（${bpSelectedCount} 项）→` }}
            </button>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= Step 0 文本分析（空本体也直接展示，YAML 自动转「导入本体」） ================= -->
    <template v-if="state !== 'B' && step === 0">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>
          上传业务文档（<b>.md / .txt</b>，docx 请先另存为纯文本）或直接粘贴内容，内置<b>本体工程师提示词</b>会从文档中提炼
          「类—属性—关系—规则—实例」五层结构并生成标准本体 YAML；生成后自动进入下一步「导入本体」。
          若上传的是 <b>.yaml / .yml</b> 本体定义文件，会直接跳到「导入本体」按文件解析导入。
          可在补充提示词中加入业务特有要求。
        </span>
      </div>

      <div class="onx-card onx-ai-panel">
        <div class="onx-card-h wrap">
          <span><OnxIcon name="compass" :size="14" />文本分析 · AI 生成本体 YAML</span>
          <i>{{ docGenerated ? '已生成 YAML，可在「导入本体」中确认导入' : '使用本地 AI 模型（右上角模型选择）' }}</i>
        </div>
        <div class="onx-card-b">
          <div class="onx-toolbar">
            <label class="onx-btn xs" style="cursor:pointer">
              ＋ 上传业务文档
              <input type="file" multiple accept=".md,.markdown,.txt,.yaml,.yml"
                     style="display:none" @change="onDocFiles" />
            </label>
            <span v-for="f in docFiles" :key="f.name" class="onx-chip green">{{ f.name }} · {{ f.size }} 字</span>
            <button v-if="docFiles.length" class="onx-btn xs" @click="clearDoc">清空</button>
            <span v-if="!docFiles.length" class="onx-hint">支持 .md / .txt；上传 .yaml 会自动转到「导入本体」</span>
          </div>

          <div class="onx-toolbar" style="margin-top:10px">
            <span class="onx-faint">本体工程师提示词</span>
            <button class="onx-btn xs" @click="promptOpen = !promptOpen">{{ promptOpen ? '收起' : '展开编辑' }}</button>
            <button class="onx-btn xs" :disabled="!docPromptTouched" @click="resetDocPrompt">恢复内置</button>
            <span class="onx-hint">{{ docPromptTouched ? '提示词已人工修改，本次生成按编辑后的执行' : '内置提示词（可展开人工编辑）' }}</span>
          </div>

          <textarea v-show="promptOpen" v-model="docPrompt" class="onx-textarea mono" :rows="16" style="margin-top:8px"
                    placeholder="加载中…"
                    @input="docPromptTouched = true"></textarea>

          <textarea v-model="docText" class="onx-textarea" :rows="10" style="margin-top:10px"
                    placeholder="粘贴业务文档内容，或通过上方按钮上传 .md / .txt 文件…"></textarea>

          <div class="onx-actions" style="margin-top:14px">
            <button class="onx-btn primary" :disabled="busy || docBusy" @click="docAnalyze">
              <OnxIcon name="spark" :size="14" />{{ docBusy ? 'AI 分析中…（长文档可能需要 1-3 分钟）' : 'AI 分析并生成本体 YAML' }}
            </button>
            <span class="onx-grow"></span>
            <button class="onx-btn" @click="emit('step', 1)">跳过，直接导入 YAML →</button>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= Step 1 导入本体 ================= -->
    <template v-if="state !== 'B' && step === 1">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>
          <b>AI 生成</b>或<b>上传 YAML</b>的内容会自动填入下方内容区；确认后点「装配到本体」，
          按 YAML 重建 TBox + ABox + SWRL + 流程要素。装配后仍可在各步骤手工增补与微调。
        </span>
      </div>

      <div class="onx-card onx-ai-panel" :class="{ 'onx-fillable': !classes.length }">
        <div class="onx-card-h wrap">
          <span><OnxIcon name="compass" :size="14" />导入本体 · YAML 装配</span>
          <i>{{ aiText.trim() ? '确认内容后装配' : '等待 AI 生成或上传 YAML' }}</i>
          <span class="onx-grow"></span>
          <span v-if="classes.length" class="onx-chip green">已装载 {{ classes.length }} 对象</span>
          <span v-if="processFlows.length" class="onx-chip green">{{ processFlows.length }} 个业务流程</span>
        </div>
        <div class="onx-card-b">
          <div class="onx-toolbar">
            <label class="onx-btn xs" style="cursor:pointer">
              ＋ 上传 YAML 本体定义
              <input type="file" multiple accept=".yaml,.yml"
                     style="display:none" @change="onCabinFiles" />
            </label>
            <button v-for="f in cabinFiles" :key="f.name" class="onx-chip green"
                    :class="{ active: activeCabinName === f.name }" @click="showCabinFile(f)">
              {{ f.name }} · {{ f.size }} 字
            </button>
            <span class="onx-grow"></span>
            <span class="onx-hint">{{ aiText.trim() ? '以内容区为准，可直接编辑后装配' : '仅支持 .yaml / .yml' }}</span>
          </div>

          <textarea v-model="aiText" class="onx-textarea mono" :rows="16" style="margin-top:10px"
                    placeholder="AI 生成的本体 YAML 或上传的 YAML 文件内容会显示在这里，可直接编辑"></textarea>

          <div v-if="aiError" class="onx-check err" style="margin-top:10px"><span class="ic">!</span><span>{{ aiError }}</span></div>

          <div class="onx-actions" style="margin-top:14px">
            <button class="onx-btn primary" :disabled="!aiText.trim() || importing" @click="importCabinDsl">
              <OnxIcon name="box" :size="14" />{{ importing ? '装配中…' : '装配到本体' }}
            </button>
            <span class="onx-grow"></span>
            <button v-if="state === 'A' && !aiText.trim()" class="onx-btn" @click="emit('step', 0)">
              去「文本分析」用 AI 生成 →
            </button>
          </div>
        </div>
      </div>

      <div v-if="classes.length" class="onx-card">
        <div class="onx-card-h wrap">
          <span><OnxIcon name="box" :size="14" />已装配到后续流程的配置</span><i>{{ configuredTotal }} 项</i>
          <span class="onx-grow"></span>
          <span class="onx-hint">点击卡片跳到对应步骤继续手工增补</span>
        </div>
        <div class="onx-card-b">
          <div class="onx-domain-steps">
            <button v-for="d in domainSummary" :key="d.key" class="onx-domain-step" @click="$emit('step', d.step)">
              <b>{{ d.label }}</b>
              <em>{{ d.count }}</em>
              <span>{{ d.hint }}</span>
            </button>
          </div>
          <div v-if="domainGaps.length" class="onx-checks" style="margin-top:10px">
            <div v-for="(g, i) in domainGaps" :key="i" class="onx-check warn"><span class="ic">!</span><span>{{ g }}</span></div>
          </div>
        </div>
      </div>

      <div v-if="processFlows.length" class="onx-card">
        <div class="onx-card-h wrap">
          <span><OnxIcon name="layers" :size="14" />业务流程</span><i>{{ processFlows.length }} 个流程</i>
          <span class="onx-grow"></span>
          <span class="onx-hint">来自 YAML 的 Process / ProcessStep 实例，按 stepNo 排序</span>
        </div>
        <div class="onx-card-b">
          <div v-for="p in processFlows" :key="p.id" class="onx-flow">
            <div class="onx-flow-h">
              <b>{{ p.name }}</b>
              <span class="onx-faint">{{ p.code }} · {{ p.step_count }} 步</span>
            </div>
            <div class="onx-flow-steps">
              <template v-for="(s, i) in p.steps" :key="s.id">
                <div class="onx-flow-step">
                  <em>{{ s.step_no || i + 1 }}</em>
                  <b>{{ s.name || s.class_name || '步骤' }}</b>
                  <span v-if="s.actor">{{ s.actor }}</span>
                  <small v-if="s.input || s.output">{{ s.input || '—' }} → {{ s.output || '—' }}</small>
                  <small v-if="s.purpose" class="onx-flow-purpose">{{ s.purpose }}</small>
                  <div v-if="stepEntities(s).length" class="onx-flow-map">
                    <span v-for="e in stepEntities(s)" :key="e.entity" class="onx-flow-tag"
                          :title="(e.props || []).join('、')">{{ e.entity }}<i v-if="e.role"> · {{ e.role }}</i></span>
                  </div>
                  <div v-if="stepPropMaps(s).length" class="onx-flow-map">
                    <span v-for="(m, mi) in stepPropMaps(s)" :key="'pm' + mi" class="onx-flow-tag arrow">
                      {{ m.from || '—' }} ⇄ {{ m.to || '—' }}<i v-if="m.relation"> · {{ m.relation }}</i>
                    </span>
                  </div>
                  <div v-if="stepRuleRefs(s).length" class="onx-flow-map">
                    <span v-for="rc in stepRuleRefs(s)" :key="rc" class="onx-flow-rule">{{ rc }}</span>
                  </div>
                </div>
                <span v-if="i < p.steps.length - 1" class="onx-flow-arrow">›</span>
              </template>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= Step 2 定业务对象 ================= -->
    <template v-else-if="state === 'C' && step === 2">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>
          <b>先列出业务里的核心事物</b>（例如：客户、账户、交易订单）。选中对象后可补充别名、分类与主键，
          也可点 <b><OnxIcon name="spark" :size="12" />AI 推荐</b> 一键细化。
        </span>
      </div>

      <!-- 对象树 / 详情 / 图谱 -->
      <div class="onx-step-body graph">
        <div class="onx-card">
          <div class="onx-card-h">
            <span>业务对象层级</span><i>{{ classes.length }}</i>
            <span class="onx-grow"></span>
            <button class="onx-btn xs" @click="newClass">＋ 新增</button>
          </div>
          <div class="onx-card-b tight">
            <input v-model.trim="classQ" class="onx-input sm" placeholder="过滤对象…" style="width:100%" />
            <div class="onx-tree" style="margin-top:6px">
              <div v-if="!treeFiltered.length" class="onx-empty"><b>暂无业务对象</b><span>点击「＋ 新增」或使用 AI 起盘</span></div>
              <div v-for="n in treeFiltered" :key="n.id" class="onx-tree-node"
                   :class="{ on: selectedName === n.name }" :style="{ paddingLeft: (6 + n.depth * 12) + 'px' }"
                   :title="n.alias || n.name" @click="pickClass(n)">
                <span class="caret">{{ n.hasChildren ? '▾' : '·' }}</span>
                <span class="nm">{{ n.name }}</span>
                <em>{{ (propsByClass[n.name] || []).length }}F</em>
              </div>
            </div>
          </div>
        </div>

        <div class="onx-card">
          <div class="onx-card-h">
            <span>{{ editingClassId ? '编辑业务对象' : '新增业务对象' }}</span>
            <span class="onx-grow"></span>
            <button v-if="editingClassId" class="onx-btn xs" :disabled="suggestBusy" @click="aiSuggestClass">
              <OnxIcon name="spark" :size="13" />{{ suggestBusy ? '推荐中…' : 'AI 推荐子分类与描述' }}
            </button>
            <button v-if="selectedName" class="onx-btn xs" @click="$emit('step', 3)">去配它的属性 →</button>
          </div>
          <div class="onx-card-b">
            <div class="onx-form">
              <div class="onx-field">
                <label>对象名称<em>*</em></label>
                <input v-model.trim="classForm.name" class="onx-input" placeholder="如：个人客户" />
              </div>
              <div class="onx-field">
                <label>中文显示别名</label>
                <input v-model.trim="classForm.alias" class="onx-input" placeholder="如：借款人" />
              </div>
              <div class="onx-field">
                <label>上级分类</label>
                <select v-model="classForm.parentName" class="onx-select">
                  <option value="">（无，作为根对象）</option>
                  <option v-for="c in parentOptions" :key="c" :value="c">{{ c }}</option>
                </select>
              </div>
              <div class="onx-field">
                <label>对象分类标签</label>
                <select v-model="classForm.category" class="onx-select">
                  <option value="">（未分类）</option>
                  <option v-for="c in classCategories" :key="c" :value="c">{{ c }}</option>
                </select>
              </div>
              <div class="onx-field">
                <label>唯一标识主键提示</label>
                <input v-model.trim="classForm.pkHint" class="onx-input" placeholder="如：customerId" />
              </div>
              <div class="onx-field full">
                <label>业务定义</label>
                <textarea v-model.trim="classForm.comment" class="onx-textarea" rows="3"
                          placeholder="用业务语言说明这个对象代表什么"></textarea>
              </div>
            </div>

            <div v-if="selectedName" class="onx-toolbar" style="margin-top:10px">
              <span class="onx-hint">已挂载：</span>
              <button class="onx-q-echip" @click="$emit('step', 3)">字段 {{ curProps.length }}</button>
              <button class="onx-q-echip" @click="$emit('step', 3)">关系 {{ curRels.length }}</button>
              <button class="onx-q-echip" @click="$emit('step', 6)">约束 {{ relatedConstraintCount }}</button>
              <button class="onx-q-echip" @click="$emit('step', 6)">规则 {{ relatedRuleCount }}</button>
              <span v-if="curClass?.category" class="onx-chip">{{ curClass.category }}</span>
              <span v-if="curClass?.pkHint || curClass?.pk_hint" class="onx-chip">主键 {{ curClass.pkHint || curClass.pk_hint }}</span>
            </div>

            <div class="onx-actions" style="margin-top:10px">
              <button class="onx-btn primary sm" :disabled="busy" @click="saveClass">
                {{ editingClassId ? '保存修改' : '新增对象' }}
              </button>
              <button class="onx-btn sm" @click="newClass">清空</button>
              <button v-if="editingClassId" class="onx-btn sm danger" @click="removeClass">删除</button>
              <span class="onx-grow"></span>
              <span class="onx-hint">{{ selectedName ? `当前对象：${selectedName}` : '' }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-if="classes.length" class="onx-card onx-graph-wide">
        <div class="onx-card-h wrap">
          <span>实时概念图谱</span><i>{{ classes.length }} 类 · {{ relationCount }} 关联 · {{ participationList.length }} 参与</i>
          <span class="onx-grow"></span>
          <span class="onx-hint">实线=对象关系，虚线=分类继承，点划线=流程参与<span v-if="unboundActors.length" style="color:#c26a00"> · {{ unboundActors.length }} 个 actor 未绑定</span></span>
          <button class="onx-btn xs" @click="showParticipation = !showParticipation">
            {{ showParticipation ? '隐藏参与关系' : '显示参与关系' }}
          </button>
          <button class="onx-btn xs" @click="graphScope = graphScope === 'all' ? 'focus' : 'all'">
            {{ graphScope === 'all' ? '仅看选中邻域' : '查看全部节点' }}
          </button>
        </div>
        <div class="onx-card-b">
          <OntoGraph :nodes="graphNodes" :edges="graphEdges" layout="tree" legend :active-id="selectedName" :height="400" @pick="onGraphPick" />
        </div>
      </div>
    </template>

    <!-- ================= Step 3 属性与关系 ================= -->
    <template v-else-if="state === 'C' && step === 3">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span><b>左侧选一个对象</b>，右侧为它添加「自身字段」「与其他对象的关联」，必要时再配「状态流转」。字段与关系都支持行内编辑。</span>
      </div>

      <div class="onx-step-body">
        <div class="onx-card">
          <div class="onx-card-h"><span>选择业务对象</span><i>{{ classes.length }}</i></div>
          <div class="onx-card-b tight">
            <div class="onx-rail">
              <button v-for="c in classes" :key="c.id" class="onx-rail-item"
                      :class="{ on: selectedName === c.name }" @click="pickClass(c)">
                {{ c.name }}
                <em>{{ (propsByClass[c.name] || []).length }}/{{ (relsByClass[c.name] || []).length }}</em>
              </button>
            </div>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:10px;min-width:0">
          <!-- 当前对象名片头 -->
          <div v-if="selectedName" class="onx-card onx-obj-head">
            <div class="onx-card-b" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <b style="font-size:14px">{{ selectedName }}</b>
              <span v-if="curClass?.alias" class="onx-chip">{{ curClass.alias }}</span>
              <span v-if="curClass?.parent_name" class="onx-chip blue">父类 {{ curClass.parent_name }}</span>
              <span v-if="curClass?.category" class="onx-chip">{{ curClass.category }}</span>
              <span class="onx-hint">继承字段提示：{{ inheritedHint }}</span>
              <span class="onx-grow"></span>
              <button class="onx-btn xs" :disabled="suggestBusy" @click="aiCompleteObject">
                <OnxIcon name="spark" :size="13" />{{ suggestBusy ? '补全中…' : 'AI 为该对象补全字段与关系' }}
              </button>
            </div>
          </div>

          <div class="onx-card">
            <div class="onx-card-h">
              <span>① 自身特征字段</span><i>{{ curProps.length }}</i>
              <span class="onx-grow"></span>
              <button class="onx-btn xs" @click="openPropForm()">{{ propOpen ? '收起表单' : '＋ 加字段' }}</button>
            </div>
            <div class="onx-card-b">
              <div v-if="!selectedName" class="onx-empty"><b>尚未选择业务对象</b><span>请先在左侧选择</span></div>
              <template v-else>
                <div v-if="!curProps.length" class="onx-empty"><b>还没有字段</b><span>字段相当于对象自身的属性列</span></div>
                <table v-else class="onx-table">
                  <thead><tr><th>字段名</th><th>类型</th><th>必填</th><th>默认值</th><th>枚举/范围</th><th>说明</th><th></th></tr></thead>
                  <tbody>
                    <tr v-for="p in curProps" :key="p.id">
                      <td class="onx-mono">{{ p.name }}<span v-if="p.is_state_field" class="onx-chip" style="margin-left:5px">状态</span></td>
                      <td>{{ typeText(p.data_type) }}</td>
                      <td>{{ p.nullable ? '否' : '是' }}</td>
                      <td class="onx-muted">{{ p.default_val || '—' }}</td>
                      <td class="onx-muted">{{ p.enum_values || p.value_range || '—' }}</td>
                      <td class="onx-muted">{{ p.comment || '—' }}</td>
                      <td class="acts">
                        <button class="onx-link" @click="editProp(p)">编辑</button>
                        <button class="onx-link danger" @click="removeProp(p)">删除</button>
                      </td>
                    </tr>
                  </tbody>
                </table>

                <div v-if="propOpen" class="onx-form" style="margin-top:10px">
                  <div class="onx-field">
                    <label>字段名<em>*</em></label>
                    <input v-model.trim="propForm.name" class="onx-input" placeholder="如：riskLevel" />
                  </div>
                  <div class="onx-field">
                    <label>数据类型</label>
                    <select v-model="propForm.dataType" class="onx-select">
                      <option v-for="t in dataTypes" :key="t.value" :value="t.value">{{ t.label }}</option>
                    </select>
                  </div>
                  <div class="onx-field">
                    <label>是否必填</label>
                    <select v-model="propForm.required" class="onx-select">
                      <option :value="false">否（可空）</option>
                      <option :value="true">是（必填）</option>
                    </select>
                  </div>
                  <div class="onx-field">
                    <label>默认值</label>
                    <input v-model.trim="propForm.defaultVal" class="onx-input" placeholder="如：0 / 待审核" />
                  </div>
                  <div class="onx-field">
                    <label>枚举值 / 取值范围</label>
                    <input v-model.trim="propForm.enumValues" class="onx-input" placeholder="如：高,中,低 或 >0" />
                  </div>
                  <div class="onx-field">
                    <label>状态机字段</label>
                    <select v-model="propForm.isStateField" class="onx-select">
                      <option :value="false">否</option>
                      <option :value="true">是（承载生命周期状态）</option>
                    </select>
                  </div>
                  <div class="onx-field full">
                    <label>业务说明</label>
                    <input v-model.trim="propForm.comment" class="onx-input" placeholder="这个字段的业务含义" />
                  </div>
                  <div class="onx-field full">
                    <div class="onx-actions">
                      <button class="onx-btn primary sm" :disabled="busy" @click="saveProp">
                        {{ editingPropId ? '保存修改' : '保存字段' }}
                      </button>
                      <button v-if="editingPropId" class="onx-btn sm" @click="openPropForm()">取消编辑</button>
                    </div>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div class="onx-card">
            <div class="onx-card-h">
              <span>② 对象间关联关系</span><i>{{ curRels.length }}</i>
              <span class="onx-grow"></span>
              <button class="onx-btn xs" @click="openRelForm()">{{ relOpen ? '收起表单' : '＋ 加关系' }}</button>
            </div>
            <div class="onx-card-b">
              <div v-if="!selectedName" class="onx-empty"><b>尚未选择业务对象</b></div>
              <template v-else>
                <div v-if="!curRels.length" class="onx-empty"><b>还没有关系</b><span>关系描述两个对象之间怎么关联</span></div>
                <table v-else class="onx-table">
                  <thead><tr><th>方向</th><th>关系</th><th>基数</th><th>说明</th><th></th></tr></thead>
                  <tbody>
                    <tr v-for="r in curRels" :key="r.id">
                      <td>
                        <span class="onx-chip" :class="r.subj_class === selectedName ? 'blue' : ''">
                          {{ r.subj_class === selectedName ? '出边' : '入边' }}
                        </span>
                      </td>
                      <td>
                        <span class="onx-mono">{{ r.subj_class }}</span>
                        <b class="onx-rel-arrow">─({{ r.name }} · {{ r.cardinality === 'one' ? '1:1' : '1:N' }})→</b>
                        <span class="onx-mono">{{ r.obj_class }}</span>
                      </td>
                      <td>{{ r.cardinality === 'one' ? '1:1' : '1:N' }}</td>
                      <td class="onx-muted">{{ r.comment || '—' }}</td>
                      <td class="acts">
                        <button class="onx-link" @click="editRel(r)">编辑</button>
                        <button class="onx-link danger" @click="removeRel(r)">删除</button>
                      </td>
                    </tr>
                  </tbody>
                </table>

                <div v-if="relOpen" class="onx-form" style="margin-top:10px">
                  <div class="onx-field">
                    <label>关系名称<em>*</em></label>
                    <input v-model.trim="relForm.name" class="onx-input" placeholder="如：owns / 持有" />
                  </div>
                  <div class="onx-field">
                    <label>基数</label>
                    <select v-model="relForm.cardinality" class="onx-select">
                      <option value="many">1:N（一对多）</option>
                      <option value="one">1:1（一对一）</option>
                    </select>
                  </div>
                  <div class="onx-field">
                    <label>主体对象</label>
                    <select v-model="relForm.subjClass" class="onx-select">
                      <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                    </select>
                  </div>
                  <div class="onx-field">
                    <label>客体对象</label>
                    <select v-model="relForm.objClass" class="onx-select">
                      <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                    </select>
                  </div>
                  <div class="onx-field full">
                    <label>说明</label>
                    <input v-model.trim="relForm.comment" class="onx-input" placeholder="这条关系的业务含义" />
                  </div>
                  <div class="onx-field full">
                    <div class="onx-actions">
                      <button class="onx-btn primary sm" :disabled="busy" @click="saveRel">
                        {{ editingRelId ? '保存修改' : '保存关系' }}
                      </button>
                      <button v-if="editingRelId" class="onx-btn sm" @click="openRelForm()">取消编辑</button>
                    </div>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div class="onx-card">
            <div class="onx-card-h">
              <span>③ 生命周期状态流转（可选）</span><i>{{ curStates.length }}</i>
              <span class="onx-grow"></span>
              <button v-if="curStates.length" class="onx-btn xs" @click="stateOpen = !stateOpen">{{ stateOpen ? '收起表单' : '＋ 加流转' }}</button>
            </div>
            <div class="onx-card-b">
              <div v-if="!selectedName" class="onx-empty"><b>尚未选择业务对象</b></div>
              <template v-else>
                <button v-if="!curStates.length" class="onx-state-capsule" @click="stateOpen = true">
                  ＋ 为该对象启用生命周期状态机（如：待审核 → 已生效 → 已归档）
                </button>
                <div v-else class="onx-list">
                  <div v-for="s in curStates" :key="s.id" class="onx-item">
                    <div class="onx-item-main">
                      <div class="onx-item-t">
                        {{ s.from_state || '（初始）' }} → {{ s.to_state }}
                        <span v-if="s.is_initial" class="onx-chip green">初始</span>
                        <span v-if="s.is_terminal" class="onx-chip">终态</span>
                      </div>
                      <div v-if="s.guard_expr" class="onx-item-s">守卫条件：{{ s.guard_expr }}</div>
                    </div>
                    <div class="onx-item-acts"><button class="onx-link danger" @click="removeState(s)">删除</button></div>
                  </div>
                </div>

                <div v-if="stateOpen" class="onx-form" style="margin-top:10px">
                  <div class="onx-field">
                    <label>起始状态</label>
                    <input v-model.trim="stateForm.fromState" class="onx-input" placeholder="留空表示初始状态" />
                  </div>
                  <div class="onx-field">
                    <label>目标状态<em>*</em></label>
                    <input v-model.trim="stateForm.toState" class="onx-input" placeholder="如：已生效" />
                  </div>
                  <div class="onx-field">
                    <label>标记</label>
                    <select v-model="stateForm.mark" class="onx-select">
                      <option value="">普通流转</option>
                      <option value="initial">初始状态</option>
                      <option value="terminal">终态</option>
                    </select>
                  </div>
                  <div class="onx-field">
                    <label>守卫条件</label>
                    <input v-model.trim="stateForm.guardExpr" class="onx-input" placeholder="如：校验通过后进入" />
                  </div>
                  <div class="onx-field full">
                    <button class="onx-btn primary sm" :disabled="busy" @click="saveState">保存流转</button>
                  </div>
                </div>
              </template>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= 事件规则校验 ================= -->
    <!-- ================= Step 6 事件规则校验 ================= -->
    <template v-if="state === 'C' && step === 6">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>
          <b>数据防呆</b>：对象/字段必须满足什么底线；<b>自动推导</b>：发生什么情况时系统自动得出新结论。
          可用向导拼装表达式，也可切换源码模式自由编辑。
        </span>
      </div>

      <div v-if="!constraints.length && !rules.length" class="onx-card">
        <div class="onx-card-b" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <span><OnxIcon name="spark" :size="14" />从当前已装载的 {{ classes.length }} 个对象自动推导防呆约束与业务规则</span>
          <span class="onx-grow"></span>
          <button class="onx-btn primary sm" :disabled="aiDeriveBusy" @click="aiDeriveRules">
            {{ aiDeriveBusy ? '推导中…' : '一键推导并装载' }}
          </button>
          <button class="onx-btn sm" @click="constraintOpen = true">手工创建约束</button>
        </div>
      </div>

      <div class="onx-grid2">
        <!-- 约束 -->
        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="shield" :size="14" />数据防呆校验</span><i>{{ constraints.length }}</i>
            <span class="onx-grow"></span>
            <button class="onx-btn xs" :disabled="busy" @click="runValidate">▶ 运行校验</button>
            <button class="onx-btn xs" @click="constraintOpen = !constraintOpen">{{ constraintOpen ? '收起' : '＋ 新增' }}</button>
          </div>
          <div class="onx-card-b" :class="{ 'onx-form-first': constraintOpen }">
            <div v-if="validateResult" class="onx-checks" style="margin-bottom:10px">
              <div class="onx-check" :class="validateResult.violations?.length ? 'err' : 'ok'">
                <span class="ic">{{ validateResult.violations?.length ? '!' : '✓' }}</span>
                <span>
                  校验完成：{{ (validateResult.violations || []).length }} 个违规 ·
                  {{ (validateResult.warnings || []).length }} 个提醒
                </span>
              </div>
              <div v-for="(v, i) in (validateResult.violations || []).slice(0, 6)" :key="'v' + i" class="onx-check err">
                <span class="ic">×</span><span>{{ v.constraint }}：{{ v.message }}</span>
              </div>
              <div v-for="(w, i) in (validateResult.warnings || []).slice(0, 4)" :key="'w' + i" class="onx-check warn">
                <span class="ic">!</span><span>{{ w.constraint }}：{{ w.message }}</span>
              </div>
            </div>

            <div v-if="!constraints.length" class="onx-empty"><b>还没有校验约束</b><span>用上方一键推导，或从模板快速新增</span></div>
            <div v-else class="onx-list">
              <div v-for="c in constraints" :key="c.id" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    {{ c.name }}
                    <span class="onx-chip" :class="c.severity === 'Violation' ? 'red' : 'orange'">
                      {{ c.severity === 'Violation' ? '阻断错误' : '提醒' }}
                    </span>
                    <span class="onx-chip">{{ c.ctype }}</span>
                  </div>
                  <div class="onx-code" style="margin-top:4px">{{ c.expr }}</div>
                </div>
                <div class="onx-item-acts">
                  <button class="onx-link" @click="editConstraint(c)">编辑</button>
                  <button class="onx-link danger" @click="removeConstraint(c)">删除</button>
                </div>
              </div>
            </div>

            <div v-if="constraintOpen" class="onx-form-float" style="margin-top:10px">
              <div class="onx-toolbar" style="margin-bottom:8px">
                <div class="onx-seg sm">
                  <button :class="{ on: constraintMode === 'wizard' }" @click="constraintMode = 'wizard'">向导拼装</button>
                  <button :class="{ on: constraintMode === 'source' }" @click="constraintMode = 'source'">源码模式</button>
                </div>
                <span class="onx-grow"></span>
                <span class="onx-hint">向导会自动生成规范的 SHACL 表达式</span>
              </div>

              <div v-if="constraintMode === 'wizard'" class="onx-form">
                <div class="onx-field">
                  <label>业务对象</label>
                  <select v-model="wiz.object" class="onx-select">
                    <option value="">（选择对象）</option>
                    <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                  </select>
                </div>
                <div class="onx-field">
                  <label>字段 / 关系</label>
                  <select v-model="wiz.target" class="onx-select">
                    <option value="">（选择字段或关系）</option>
                    <option v-for="p in wizTargets" :key="p" :value="p">{{ p }}</option>
                  </select>
                </div>
                <div class="onx-field">
                  <label>运算符</label>
                  <select v-model="wiz.op" class="onx-select">
                    <option value="minExclusive">大于（minExclusive）</option>
                    <option value="maxInclusive">小于等于（maxInclusive）</option>
                    <option value="minCount">数量至少（minCount）</option>
                    <option value="notEmpty">非空（minCount 1）</option>
                    <option value="disjoint">分类互斥（Disjoint）</option>
                    <option value="implies">属性依赖（implies）</option>
                  </select>
                </div>
                <div class="onx-field">
                  <label>{{ wiz.op === 'disjoint' || wiz.op === 'implies' ? '关联对象 / 字段' : '阈值' }}</label>
                  <select v-if="wiz.op === 'disjoint'" v-model="wiz.other" class="onx-select">
                    <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                  </select>
                  <input v-else-if="wiz.op === 'implies'" v-model.trim="wiz.other" class="onx-input" placeholder="另一个字段名" />
                  <input v-else v-model.trim="wiz.value" class="onx-input" placeholder="如：0 / 1" />
                </div>
                <div class="onx-field full">
                  <label>生成的表达式</label>
                  <div class="onx-code">{{ wizExpr }}</div>
                </div>
                <div class="onx-field">
                  <label>约束名称<em>*</em></label>
                  <input v-model.trim="constraintForm.name" class="onx-input" placeholder="如：交易金额必须大于 0" />
                </div>
                <div class="onx-field">
                  <label>违规级别</label>
                  <select v-model="constraintForm.severity" class="onx-select">
                    <option value="Violation">阻断错误（Violation）</option>
                    <option value="Warning">提醒（Warning）</option>
                  </select>
                </div>
                <div class="onx-field full">
                  <button class="onx-btn primary sm" :disabled="busy || !wiz.object" @click="saveWizardConstraint">
                    {{ editingConstraintId ? '保存修改' : '保存约束' }}
                  </button>
                  <button v-if="editingConstraintId" class="onx-btn sm" style="margin-left:8px" @click="resetConstraintForm">取消编辑</button>
                </div>
              </div>

              <div v-else class="onx-form">
                <div class="onx-field full">
                  <label>场景模板</label>
                  <div class="onx-actions">
                    <button v-for="t in constraintTemplates" :key="t.label" class="onx-btn xs" @click="useConstraintTemplate(t)">
                      {{ t.label }}
                    </button>
                  </div>
                </div>
                <div class="onx-field">
                  <label>约束名称<em>*</em></label>
                  <input v-model.trim="constraintForm.name" class="onx-input" placeholder="如：交易金额必须大于 0" />
                </div>
                <div class="onx-field">
                  <label>类型</label>
                  <select v-model="constraintForm.ctype" class="onx-select">
                    <option value="Cardinality">数量/基数</option>
                    <option value="Value Range">数值/枚举范围</option>
                    <option value="Disjoint">分类互斥</option>
                    <option value="Dependency">属性依赖</option>
                  </select>
                </div>
                <div class="onx-field full">
                  <label>表达式<em>*</em></label>
                  <textarea v-model.trim="constraintForm.expr" class="onx-textarea mono" rows="3"
                            placeholder="如：Transaction.amount minExclusive 0"></textarea>
                </div>
                <div class="onx-field">
                  <label>违规级别</label>
                  <select v-model="constraintForm.severity" class="onx-select">
                    <option value="Violation">阻断错误（Violation）</option>
                    <option value="Warning">提醒（Warning）</option>
                  </select>
                </div>
                <div class="onx-field">
                  <label>&nbsp;</label>
                  <div class="onx-actions">
                    <button class="onx-btn primary sm" :disabled="busy" @click="saveConstraint">
                      {{ editingConstraintId ? '保存修改' : '保存约束' }}
                    </button>
                    <button v-if="editingConstraintId" class="onx-btn sm" @click="resetConstraintForm">取消编辑</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 规则 -->
        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="spark" :size="14" />自动推导与事件规则</span><i>{{ rules.length }}</i>
            <span class="onx-grow"></span>
            <button class="onx-btn xs" @click="openRuleForm()">{{ ruleOpen ? '收起' : '＋ 新增' }}</button>
          </div>
          <div class="onx-card-b" :class="{ 'onx-form-first': ruleOpen }">
            <div class="onx-toolbar" style="margin-bottom:10px">
              <input v-model.trim="ruleIntent" class="onx-input sm" style="flex:1;min-width:180px"
                     placeholder="用一句话写规则：加规则 R09: 交易金额>50000 → 可疑交易" />
              <button class="onx-btn sm" :disabled="aiRuleBusy" @click="aiDraftRule">
                <OnxIcon name="spark" :size="13" />{{ aiRuleBusy ? '生成中…' : '生成草稿' }}
              </button>
            </div>

            <div v-if="!rules.length" class="onx-empty"><b>还没有推导规则</b><span>如：大额高风险交易自动标记为可疑</span></div>
            <div v-else class="onx-list">
              <div v-for="r in rules" :key="r.id" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    {{ r.rule_code || ('R' + r.id) }}
                    <span class="onx-chip" :class="ruleLevel(r) === 'P0' ? 'red' : (ruleLevel(r) === 'P1' ? 'orange' : '')">
                      {{ ruleLevel(r) }}
                    </span>
                    <span class="onx-chip" :class="r.enabled ? 'green' : ''">{{ r.enabled ? '已启用' : '已停用' }}</span>
                    {{ r.name }}
                  </div>
                  <div class="onx-code" style="margin-top:4px">{{ r.swrl }}</div>
                  <div v-if="r.description" class="onx-hint" style="margin-top:4px">{{ r.description }}</div>
                  <div v-if="r.category || r.rule_level || r.bound_step || r.bound_event" class="onx-item-meta" style="margin-top:4px">
                    <span v-if="r.category" class="onx-chip">{{ r.category === 'flow' ? '流程规则' : '数据规则' }}</span>
                    <span v-if="r.rule_level" class="onx-chip">{{ r.rule_level }}</span>
                    <span v-if="r.bound_step" class="onx-chip">步骤 {{ r.bound_step }}</span>
                    <span v-if="r.bound_event" class="onx-chip">{{ r.bound_event }}</span>
                  </div>
                  <div v-if="ruleMap(r).constrainedEntity" class="onx-hint" style="margin-top:2px">
                    约束 {{ ruleMap(r).constrainedEntity }}<template v-if="(ruleMap(r).constrainedProps || []).length"> · {{ ruleMap(r).constrainedProps.join('、') }}</template>
                  </div>
                  <div v-if="ruleMap(r).mappedProps && ruleMap(r).mappedProps.length" class="onx-hint" style="margin-top:2px">
                    映射属性：{{ ruleMap(r).mappedProps.join('、') }}
                  </div>
                  <div v-if="ruleMap(r).outcome" class="onx-hint" style="margin-top:2px">结果：{{ ruleMap(r).outcome }}</div>
                  <div v-if="ruleTests[r.id]" class="onx-check" :class="ruleTests[r.id].ok ? 'ok' : 'warn'" style="margin-top:6px">
                    <span class="ic">{{ ruleTests[r.id].ok ? '✓' : '!' }}</span>
                    <span>{{ ruleTests[r.id].message || ('命中 ' + (ruleTests[r.id].hits || 0) + ' 条') }}</span>
                  </div>
                </div>
                <div class="onx-item-acts">
                  <button class="onx-link" @click="editRule(r)">编辑</button>
                  <button class="onx-link" @click="runRuleTest(r)">▶ 试跑</button>
                  <button class="onx-link" @click="toggleRule(r)">{{ r.enabled ? '停用' : '启用' }}</button>
                  <button class="onx-link danger" @click="removeRule(r)">删除</button>
                </div>
              </div>
            </div>

            <div v-if="ruleOpen" class="onx-form onx-form-float" style="margin-top:10px">
              <div class="onx-field">
                <label>规则编号</label>
                <input v-model.trim="ruleForm.rule_code" class="onx-input" placeholder="留空自动生成" />
              </div>
              <div class="onx-field">
                <label>优先级</label>
                <select v-model="ruleForm.severity" class="onx-select">
                  <option value="P0">P0 最高</option>
                  <option value="P1">P1 高</option>
                  <option value="P2">P2 普通</option>
                </select>
              </div>
              <div class="onx-field full">
                <label>规则名称<em>*</em></label>
                <input v-model.trim="ruleForm.name" class="onx-input" placeholder="如：大额高危跨境交易标记" />
              </div>
              <div class="onx-field full">
                <label>SWRL 表达式<em>*</em></label>
                <textarea v-model.trim="ruleForm.swrl" class="onx-textarea mono" rows="3"
                          placeholder="Transaction(?t) ∧ amount(?t,?v) ∧ greaterThan(?v,50000) → Suspicious(?t)"></textarea>
              </div>
              <div class="onx-field full">
                <div class="onx-actions">
                  <button class="onx-btn primary sm" :disabled="busy" @click="saveRule">
                    {{ editingRuleId ? '保存修改' : '保存规则' }}
                  </button>
                  <button v-if="editingRuleId" class="onx-btn sm" @click="openRuleForm()">取消编辑</button>
                </div>
              </div>
            </div>

            <div class="onx-hint" style="margin-top:8px">
              事件定义已独立成步：在「事件与流程」里用对象字段描述触发条件与生效时间，此步可选。
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= Step 4 属性关系校验 ================= -->
    <template v-if="state === 'C' && step === 4">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>
          <b>数据规则</b>：约束实体自身的属性取值与静态结构（与流程步骤无关，实体一旦成立即恒定）。
          每条规则包含 自然语言描述（natural）、前提（body）→ 结论（head）、被约束实体与属性。
          流程/事件类规则请在「事件与流程」与「事件规则校验」维护。
        </span>
      </div>

      <div class="onx-card">
        <div class="onx-card-h">
          <span><OnxIcon name="shield" :size="14" />数据规则（dataRules）</span><i>{{ dataRules.length }}</i>
          <span class="onx-grow"></span>
          <button class="onx-btn xs" @click="openDataRuleForm()">{{ drOpen ? '收起' : '＋ 新增数据规则' }}</button>
        </div>
        <div class="onx-card-b" :class="{ 'onx-form-first': drOpen }">
          <div v-if="!dataRules.length" class="onx-empty">
            <b>还没有数据规则</b>
            <span>可在此手工新增；通过「导入本体」导入的文档式 YAML 会把 dataRules 自动落在这里</span>
          </div>
          <div v-else class="onx-list">
            <div v-for="r in dataRules" :key="r.id" class="onx-item">
              <div class="onx-item-main">
                <div class="onx-item-t">
                  {{ r.rule_code || ('R' + r.id) }}
                  <span class="onx-chip" :class="ruleLevel(r) === 'P0' ? 'red' : (ruleLevel(r) === 'P1' ? 'orange' : '')">{{ ruleLevel(r) }}</span>
                  <span class="onx-chip" :class="r.enabled ? 'green' : ''">{{ r.enabled ? '已启用' : '已停用' }}</span>
                  {{ r.name }}
                </div>
                <div v-if="r.description" class="onx-hint" style="margin-top:4px">{{ r.description }}</div>
                <div class="onx-code" style="margin-top:4px">{{ r.swrl }}</div>
                <div v-if="ruleMap(r).constrainedEntity" class="onx-hint" style="margin-top:2px">
                  约束 {{ ruleMap(r).constrainedEntity }}<template v-if="(ruleMap(r).constrainedProps || []).length"> · {{ ruleMap(r).constrainedProps.join('、') }}</template>
                </div>
                <div v-if="ruleTests[r.id]" class="onx-check" :class="ruleTests[r.id].ok ? 'ok' : 'warn'" style="margin-top:6px">
                  <span class="ic">{{ ruleTests[r.id].ok ? '✓' : '!' }}</span>
                  <span>{{ ruleTests[r.id].message || ('命中 ' + (ruleTests[r.id].hits || 0) + ' 条') }}</span>
                </div>
              </div>
              <div class="onx-item-acts">
                <button class="onx-link" @click="openDataRuleForm(r)">编辑</button>
                <button class="onx-link" @click="runRuleTest(r)">▶ 试跑</button>
                <button class="onx-link" @click="toggleRule(r)">{{ r.enabled ? '停用' : '启用' }}</button>
                <button class="onx-link danger" @click="removeDataRule(r)">删除</button>
              </div>
            </div>
          </div>

          <div v-if="drOpen" class="onx-form onx-form-float" style="margin-top:10px">
            <div class="onx-field">
              <label>规则编号</label>
              <input v-model.trim="drForm.rule_code" class="onx-input" placeholder="留空自动生成" />
            </div>
            <div class="onx-field">
              <label>优先级</label>
              <select v-model="drForm.priority" class="onx-select">
                <option value="P0">P0 最高</option>
                <option value="P1">P1 高</option>
                <option value="P2">P2 普通</option>
              </select>
            </div>
            <div class="onx-field full">
              <label>规则名称<em>*</em></label>
              <input v-model.trim="drForm.name" class="onx-input" placeholder="如：账户类别与客户类型必须匹配" />
            </div>
            <div class="onx-field full">
              <label>自然语言描述（natural）</label>
              <textarea v-model.trim="drForm.natural" class="onx-textarea" rows="2"
                        placeholder="如：Ⅰ类户必须由柜台核验身份后开立，且不得绑定非绑定账户使用"></textarea>
            </div>
            <div class="onx-field">
              <label>前提（body）</label>
              <textarea v-model.trim="drForm.body" class="onx-textarea mono" rows="2"
                        placeholder="Account(?a) ∧ category(?a,Ⅰ类户) ∧ unverified(?a)"></textarea>
            </div>
            <div class="onx-field">
              <label>结论（head）</label>
              <textarea v-model.trim="drForm.head" class="onx-textarea mono" rows="2"
                        placeholder="Invalid(?a)"></textarea>
            </div>
            <div class="onx-field">
              <label>被约束实体</label>
              <select v-model="drForm.constrainedEntity" class="onx-select">
                <option value="">（选择对象，可选）</option>
                <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
              </select>
            </div>
            <div class="onx-field">
              <label>被约束属性</label>
              <input v-model.trim="drForm.constrainedProps" class="onx-input"
                     placeholder="多个用顿号分隔，如：category、bindStatus" />
            </div>
            <div class="onx-field full">
              <div class="onx-actions">
                <button class="onx-btn primary sm" :disabled="busy" @click="saveDataRule">
                  {{ editingDrId ? '保存修改' : '保存数据规则' }}
                </button>
                <button v-if="editingDrId" class="onx-btn sm" @click="drOpen = false; resetDrForm()">取消编辑</button>
                <span class="onx-hint">前提与结论都填写时生成「前提 -&gt; 结论」表达式；只填其一则以该部分作为规则表达式</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= 事件与流程 · 事件定义 ================= -->
    <template v-if="state === 'C' && step === 5">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>
          <b>事件定义</b>：依托已建好的对象与字段，描述「什么情况下发生了什么」，并指明按哪个字段判定
          <b>生效时间</b>。此步<b>可选</b>——不需要事件可直接跳到「版本与发布」。
        </span>
      </div>

      <div v-if="processFlows.length" class="onx-check ok" style="margin-bottom:10px">
        <span class="ic">✓</span>
        <span>
          事件按业务流程的步骤生成：
          <b>{{ processFlows.map(p => p.steps.map(s => s.name).join(' → ')).join('；') }}</b>
          ，可在此基础上编辑触发条件、生效时间字段。
        </span>
      </div>

      <div class="onx-grid2 lopsided">
        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="activity" :size="14" />事件定义</span>
            <i>{{ eventDefs.length }} 事件 · {{ timeline.length }} 时间窗</i>
            <span class="onx-grow"></span>
            <button v-if="eventForm.id" class="onx-btn xs" @click="openEventForm()">取消编辑</button>
            <button v-else class="onx-btn xs" @click="openEventForm(true)">＋ 新建事件</button>
            <button class="onx-btn xs" @click="skipEvents">{{ eventSkipped ? '下一步 →' : '跳过此步 →' }}</button>
          </div>
          <div class="onx-card-b">
            <div v-if="!eventDefs.length" class="onx-empty">
              <b>还没有事件定义</b>
              <span>右侧选择对象、勾选触发字段、填触发条件与生效时间即可创建；此步可选，可随时跳过</span>
            </div>
            <div v-else class="onx-list">
              <div v-for="e in eventDefs" :key="e.id" class="onx-item" :class="{ on: eventForm.id === e.id }">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    {{ e.name }}
                    <span class="onx-chip">{{ e.trigger_type }}</span>
                    <span class="onx-chip">{{ e.time_semantics === 'Interval' ? '区间' : '时点' }}</span>
                    <span class="onx-chip" :class="{ green: eventMapped(e) }">{{ eventMapped(e) ? '已映射 · ' + mappedNodeCount(e) + ' 节点' : '未映射' }}</span>
                  </div>
                  <div class="onx-item-s">
                    {{ e.class_name || '不限对象' }} ·
                    触发字段 {{ eventPropNames(e).join('、') || '未指定' }} ·
                    生效时间 {{ e.time_field || (e.time_semantics === 'Interval' ? '按区间计算' : '即时触发') }} ·
                    图节点 {{ eventNodeLabel(e) }}
                  </div>
                  <div v-if="e.cond_expr" class="onx-code" style="margin-top:4px">{{ e.cond_expr }}</div>
                  <div v-if="e.description" class="onx-item-s onx-faint">{{ e.description }}</div>
                  <div v-if="eventPayload(e).rules && eventPayload(e).rules.length" class="onx-item-meta" style="margin-top:4px">
                    <span v-for="rc in eventPayload(e).rules" :key="rc" class="onx-chip">{{ rc }}</span>
                    <span v-if="eventPayload(e).entities && eventPayload(e).entities.length" class="onx-hint">
                      关联 {{ eventPayload(e).entities.join('、') }}
                    </span>
                  </div>
                </div>
                <div class="onx-item-acts">
                  <button class="onx-link" @click="editEvent(e)">编辑</button>
                  <button class="onx-link danger" @click="removeEventDef(e)">删除</button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="onx-card">
          <div class="onx-card-h"><span>{{ eventForm.id ? '编辑事件' : '新建事件' }}</span></div>
          <div class="onx-card-b">
            <div class="onx-form">
              <div class="onx-field">
                <label>事件名称<em>*</em></label>
                <input v-model.trim="eventForm.name" class="onx-input" placeholder="如：大额交易预警" />
              </div>
              <div class="onx-field">
                <label>关联对象</label>
                <select v-model="eventForm.className" class="onx-select">
                  <option value="">（不限）</option>
                  <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                </select>
              </div>
              <div class="onx-field full">
                <label>涉及属性<em v-if="eventForm.className">*</em></label>
                <div class="onx-q-etypes">
                  <button v-for="pn in eventPropOptions" :key="pn" class="onx-q-echip"
                          :class="{ on: eventForm.triggerProps.includes(pn) }" @click="toggleEventProp(pn)">{{ pn }}</button>
                  <span v-if="!eventPropOptions.length" class="onx-hint">
                    {{ eventForm.className ? '该对象还没有字段，可在「属性与关系」补字段' : '先选择关联对象' }}
                  </span>
                </div>
              </div>
              <div class="onx-field">
                <label>触发方式</label>
                <select v-model="eventForm.triggerType" class="onx-select">
                  <option value="属性变更">属性变更</option>
                  <option value="状态迁移">状态迁移</option>
                  <option value="规则命中">规则命中</option>
                  <option value="定时">定时</option>
                </select>
              </div>
              <div class="onx-field">
                <label>触发条件</label>
                <input v-model.trim="eventForm.condExpr" class="onx-input" placeholder="如：交易金额 &gt; 50000" />
              </div>
              <div class="onx-field">
                <label>生效时间字段</label>
                <select v-model="eventForm.timeField" class="onx-select">
                  <option value="">（即时触发）</option>
                  <option v-for="pn in eventTimeOptions" :key="pn" :value="pn">{{ pn }}</option>
                </select>
              </div>
              <div class="onx-field">
                <label>时间语义</label>
                <select v-model="eventForm.timeSemantics" class="onx-select">
                  <option value="Instant">Instant（时点判定）</option>
                  <option value="Interval">Interval（区间判定）</option>
                </select>
              </div>
              <div class="onx-field full">
                <label>说明</label>
                <input v-model.trim="eventForm.description" class="onx-input" placeholder="事件用途、判定口径、消费方等" />
              </div>
              <div class="onx-field full">
                <label>关系映射（事件 ⇄ 图节点实体，可绑定多个）</label>
                <div v-for="(nm, ni) in eventForm.nodeMaps" :key="'nm' + ni"
                     class="onx-map-wrap" :class="{ on: eventNodeMapped(nm) }">
                  <div class="onx-map">
                    <div class="onx-map-node">
                      <b>{{ eventForm.name || '事件' }}</b>
                      <span v-for="(r, i) in nm.props" :key="'e' + i" class="onx-map-prop">{{ r.eventProp || '—' }}</span>
                    </div>
                    <div class="onx-map-link">⇄</div>
                    <div class="onx-map-node">
                      <b>{{ nm.graphNode || '未绑定图节点' }}</b>
                      <span class="onx-map-sub">{{ nm.entityName || '未选实体' }}</span>
                      <span v-for="(r, i) in nm.props" :key="'a' + i" class="onx-map-prop">{{ r.entityProp || '—' }}</span>
                    </div>
                  </div>
                  <div class="onx-map-fields">
                    <div class="onx-field">
                      <label>图节点 {{ ni + 1 }}</label>
                      <input v-model.trim="nm.graphNode" list="onx-map-node-list" class="onx-input" placeholder="如：application_step" />
                    </div>
                    <div class="onx-field">
                      <label>对应实体</label>
                      <select v-model="nm.entityName" class="onx-select">
                        <option value="">（选择实体）</option>
                        <option v-for="c in classNames" :key="c" :value="c">{{ c }}</option>
                      </select>
                    </div>
                  </div>
                  <div class="onx-map-rows">
                    <div v-for="(r, i) in nm.props" :key="i" class="onx-map-row">
                      <input v-model.trim="r.eventProp" list="onx-map-event-props" class="onx-input" placeholder="事件属性" />
                      <span class="onx-map-eq">⇄</span>
                      <input v-model.trim="r.entityProp" :list="'onx-map-entity-props-' + ni" class="onx-input" placeholder="实体属性" />
                      <button class="onx-link danger" @click.prevent="removeNodeProp(ni, i)">删除</button>
                    </div>
                    <datalist :id="'onx-map-entity-props-' + ni">
                      <option v-for="pn in entityPropSuggestOf(nm)" :key="'ap' + ni + pn" :value="pn" />
                    </datalist>
                    <div class="onx-actions">
                      <button class="onx-btn xs" @click.prevent="addNodeProp(ni)">＋ 添加属性对应</button>
                      <button v-if="eventForm.nodeMaps.length > 1" class="onx-link danger"
                              @click.prevent="removeNodeMap(ni)">移除该图节点</button>
                    </div>
                    <span v-if="!nm.props.some(r => r.eventProp && r.entityProp)" class="onx-hint">
                      两边都填写才算完成该节点的映射
                    </span>
                  </div>
                </div>
                <datalist id="onx-map-node-list">
                  <option v-for="n in mapNodeOptions" :key="n" :value="n" />
                </datalist>
                <datalist id="onx-map-event-props">
                  <option v-for="pn in eventPropSuggest" :key="'ep' + pn" :value="pn" />
                </datalist>
                <div class="onx-actions">
                  <button class="onx-btn xs" @click.prevent="addNodeMap">＋ 添加图节点</button>
                  <span class="onx-hint">一个事件可对应多个图节点（实体类）；未绑定图节点的事件不算完整定义</span>
                </div>
              </div>
              <div class="onx-field full">
                <div class="onx-actions">
                  <button class="onx-btn primary sm" :disabled="busy" @click="saveEventDef">{{ eventForm.id ? '保存修改' : '保存事件' }}</button>
                  <button v-if="eventForm.id" class="onx-btn sm" @click="openEventForm()">取消编辑</button>
                  <span class="onx-hint" style="margin-left:auto">事件为可选项，不影响版本发布</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= 事件与流程 · 映射与体检 ================= -->
    <template v-if="state === 'C' && step === 5">
      <div class="onx-guide">
        <span><OnxIcon name="spark" :size="13" style="margin:0" /></span>
        <span>把本体要素绑定到真实图谱数据，并跑完<b>上线前体检</b>；体检问题可直接定位到对应步骤修复。事件定义与版本发布在后续步骤完成。</span>
      </div>

      <div class="onx-grid2 lopsided">
        <!-- 映射 -->
        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="link" :size="14" />物理图谱数据映射</span><i>{{ mappings.length }}</i>
            <span class="onx-grow"></span>
            <button class="onx-btn xs" @click="mapOpen = !mapOpen">{{ mapOpen ? '收起' : '＋ 绑定映射' }}</button>
          </div>
          <div class="onx-card-b">
            <div class="onx-bp-sub">
              <b>待映射对齐清单</b>
              <span>{{ pendingMaps.length }} 项</span>
              <span class="onx-grow"></span>
              <button class="onx-btn xs" :disabled="pendingBusy || !pendingMaps.length" @click="autoMatchMappings">
                <OnxIcon name="spark" :size="13" />{{ pendingBusy ? '绑定中…' : '同名/近义物理标签自动匹配' }}
              </button>
            </div>
            <div v-if="!pendingMaps.length" class="onx-check ok" style="margin-top:6px">
              <span class="ic">✓</span><span>所有业务对象与关系都已绑定物理映射</span>
            </div>
            <div v-else class="onx-list" style="margin-top:6px">
              <div v-for="p in pendingMaps.slice(0, 8)" :key="p.kind + p.ontoType" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    {{ p.ontoType }}
                    <span class="onx-chip">{{ p.kind === 'edge' ? '关系' : '节点' }}</span>
                    <span class="onx-hint">建议标签 {{ p.suggested }}</span>
                  </div>
                </div>
                <div class="onx-item-acts">
                  <button class="onx-link" :disabled="pendingBusy" @click="bindPending(p)">一键绑定</button>
                </div>
              </div>
              <div v-if="pendingMaps.length > 8" class="onx-hint">另有 {{ pendingMaps.length - 8 }} 项，可点击上方自动匹配</div>
            </div>

            <div class="onx-bp-sub" style="margin-top:12px"><b>已绑定映射</b><span>{{ mappings.length }} 项</span></div>
            <div v-if="!mappings.length" class="onx-empty" style="padding:12px"><span>还没有映射</span></div>
            <table v-else class="onx-table">
              <thead><tr><th>本体要素</th><th>类型</th><th>物理标签</th><th></th></tr></thead>
              <tbody>
                <tr v-for="m in mappings" :key="m.id">
                  <td>{{ m.onto_type }}</td>
                  <td>{{ m.kind === 'edge' ? '关系' : '节点' }}</td>
                  <td class="onx-mono">{{ m.physical_type }}</td>
                  <td class="acts"><button class="onx-link danger" @click="removeMapping(m)">解绑</button></td>
                </tr>
              </tbody>
            </table>

            <div v-if="mapOpen" class="onx-form" style="margin-top:10px">
              <div class="onx-field">
                <label>本体要素</label>
                <select v-model="mapForm.ontoType" class="onx-select">
                  <option v-for="c in classNames" :key="'c' + c" :value="c">对象 · {{ c }}</option>
                  <option v-for="r in rels" :key="'r' + r.id" :value="r.name">关系 · {{ r.name }}</option>
                </select>
              </div>
              <div class="onx-field">
                <label>类型</label>
                <select v-model="mapForm.kind" class="onx-select">
                  <option value="node">节点</option>
                  <option value="edge">关系</option>
                </select>
              </div>
              <div class="onx-field full">
                <label>物理节点 / 边标签</label>
                <input v-model.trim="mapForm.physicalType" class="onx-input" placeholder="如：cust_individual / REL_OWNS_ACCT" />
              </div>
              <div class="onx-field full">
                <button class="onx-btn primary sm" :disabled="busy" @click="saveMapping">保存映射</button>
              </div>
            </div>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:10px;min-width:0">
          <!-- 体检 -->
          <div class="onx-card">
            <div class="onx-card-h">
              <span><OnxIcon name="activity" :size="14" />上线前一键体检</span>
              <span class="onx-grow"></span>
              <button class="onx-btn xs" :disabled="checkBusy" @click="runChecks">
                {{ checkBusy ? '体检中…' : '▶ 重新体检' }}
              </button>
            </div>
            <div class="onx-card-b">
              <div class="onx-checks">
                <div class="onx-check" :class="checkIssues.some(i => i.level === 'error') ? 'err' : 'ok'">
                  <span class="ic">{{ checkIssues.some(i => i.level === 'error') ? '!' : '✓' }}</span>
                  <span>逻辑一致性（结构检查）：{{ checkIssues.filter(i => i.level === 'error').length }} 错误 · {{ checkIssues.filter(i => i.level === 'warn').length }} 提醒</span>
                </div>
                <div v-for="(i, idx) in checkIssues.slice(0, 6)" :key="idx" class="onx-check" :class="i.level === 'error' ? 'err' : 'warn'">
                  <span class="ic">{{ i.level === 'error' ? '×' : '!' }}</span>
                  <span style="flex:1">{{ i.message }}</span>
                  <button class="onx-link" @click="fixIssue(i)">定位修复 →</button>
                </div>
                <div v-if="owl" class="onx-check" :class="owl.consistent ? 'ok' : 'err'">
                  <span class="ic">{{ owl.consistent ? '✓' : '×' }}</span>
                  <span>架构规范（{{ owl.profile }}）：{{ owl.consistent ? '0 错误' : '存在架构问题' }}</span>
                  <button v-if="!owl.consistent" class="onx-link" @click="$emit('step', 3)">定位修复 →</button>
                </div>
                <div v-if="foundry" class="onx-check" :class="foundry.consistent ? 'ok' : 'warn'">
                  <span class="ic">{{ foundry.consistent ? '✓' : '!' }}</span>
                  <span>
                    元模型完备度：{{ foundry.totals?.objectTypes || 0 }} 对象类型 · {{ foundry.totals?.linkTypes || 0 }} 关系类型 ·
                    {{ foundry.errors || 0 }} 错误 / {{ foundry.warnings || 0 }} 提醒
                  </span>
                  <button v-if="(foundry.errors || 0) + (foundry.warnings || 0)" class="onx-link" @click="$emit('step', 5)">定位修复 →</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- ================= 版本与发布 ================= -->
    <template v-if="state === 'C' && step === 7">
      <div class="onx-guide">
        <span><OnxIcon name="shield" :size="13" style="margin:0" /></span>
        <span>
          发布前确认<b>映射覆盖率</b>与<b>上线前体检</b>结果，再把当前建模状态发布到环境；
          每个本体只保留一个「已发布」版本，不显示版本号，再次发布会覆盖它。发布动作会写入审计日志。
        </span>
      </div>

      <div class="onx-grid2 lopsided">
        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="activity" :size="14" />发布前检查</span>
            <span class="onx-grow"></span>
            <button class="onx-btn xs" @click="refresh">↻ 刷新检查</button>
          </div>
          <div class="onx-card-b">
            <div class="onx-checks">
              <div class="onx-check" :class="pendingMaps.length ? 'warn' : 'ok'">
                <span class="ic">{{ pendingMaps.length ? '!' : '✓' }}</span>
                <span style="flex:1">
                  物理映射：{{ mappings.length }} 项已绑定{{ pendingMaps.length ? ' · ' + pendingMaps.length + ' 项待对齐' : ' · 全部对齐' }}
                </span>
                <button v-if="pendingMaps.length" class="onx-link" @click="$emit('step', 5)">去绑定 →</button>
              </div>
              <div class="onx-check" :class="checkIssues.some(i => i.level === 'error') ? 'err' : 'ok'">
                <span class="ic">{{ checkIssues.some(i => i.level === 'error') ? '×' : '✓' }}</span>
                <span style="flex:1">
                  上线前体检：{{ checkIssues.filter(i => i.level === 'error').length }} 错误 ·
                  {{ checkIssues.filter(i => i.level === 'warn').length }} 提醒
                </span>
                <button class="onx-link" @click="$emit('step', 5)">去体检 →</button>
              </div>
              <div class="onx-check" :class="releasedVersion ? 'ok' : 'warn'">
                <span class="ic">{{ releasedVersion ? '✓' : '!' }}</span>
                <span style="flex:1">
                  发布状态：{{ releasedVersion ? '已发布 · ' + (releasedVersion.env || '生产环境') : '尚未发布' }}
                </span>
              </div>
            </div>

            <div class="onx-toolbar" style="margin-top:12px">
              <span class="onx-hint" style="flex:1">发布后用当前要素覆盖唯一版本，不生成版本号</span>
              <button class="onx-btn sm primary" :disabled="busy" @click="doPublish">
                {{ releasedVersion ? '重新发布' : '发布到生产环境' }}
              </button>
            </div>
            <div class="onx-hint" style="margin-top:6px">
              每个本体只保留一个「已发布」版本；再次发布会更新它，不保留历史版本号。
            </div>
          </div>
        </div>

        <div class="onx-card">
          <div class="onx-card-h">
            <span><OnxIcon name="layers" :size="14" />发布</span><i>{{ releasedVersion ? 1 : 0 }}</i>
            <span class="onx-grow"></span>
            <span v-if="releasedVersion" class="onx-chip green">已发布</span>
          </div>
          <div class="onx-card-b">
            <div v-if="!releasedVersion" class="onx-empty" style="padding:14px">
              <b>尚未发布</b><span>点击「发布到生产环境」后生成唯一版本</span>
            </div>
            <div v-else class="onx-list">
              <div class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    已发布
                    <span class="onx-chip green">已发布</span>
                    <span class="onx-chip">{{ releasedVersion.env || '生产环境' }}</span>
                  </div>
                  <div class="onx-item-s">{{ releasedVersion.note || '当前建模状态' }}</div>
                  <div class="onx-item-s onx-faint">{{ shortTime(releasedVersion.created_at) }}</div>
                </div>
                <div class="onx-item-acts">
                  <button class="onx-link" @click="doDiff(releasedVersion)">对比当前</button>
                  <button class="onx-link" @click="doPublish">重新发布</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- 图谱节点元数据 -->
    <div v-if="metaClass" class="onx-mask onx-meta-mask" @click.self="metaClass = null">
      <div class="onx-modal wide">
        <div class="onx-modal-h">
          <OnxIcon name="graph" :size="14" />
          <span>{{ metaClass.name }}</span>
          <span v-if="metaClass.alias" class="onx-chip">{{ metaClass.alias }}</span>
          <button class="x" @click="metaClass = null">×</button>
        </div>
        <div class="onx-modal-b">
          <div class="onx-meta-chips">
            <span class="onx-chip blue">父类 {{ metaClass.parent_name || '无（根类）' }}</span>
            <span v-if="metaClass.category" class="onx-chip">{{ metaClass.category }}</span>
            <span v-if="metaClass.pk_hint || metaClass.pkHint" class="onx-chip">主键 {{ metaClass.pk_hint || metaClass.pkHint }}</span>
            <span class="onx-chip">字段 {{ metaProps.length }}</span>
            <span class="onx-chip">出向关系 {{ metaOutRels.length }}</span>
            <span class="onx-chip">入向关系 {{ metaInRels.length }}</span>
            <span class="onx-chip">子类 {{ metaChildren.length }}</span>
            <span v-if="metaParticipations.length" class="onx-chip green">流程参与 {{ metaParticipations.length }}</span>
            <span class="onx-chip">约束 {{ metaConstraints.length }}</span>
            <span class="onx-chip">规则 {{ metaRules.length }}</span>
          </div>
          <div v-if="metaClass.comment" class="onx-meta-desc">{{ metaClass.comment }}</div>

          <div class="onx-meta-sec">
            <div class="onx-meta-h">字段属性<i>{{ metaProps.length }}</i></div>
            <table v-if="metaProps.length" class="onx-table">
              <thead><tr><th>字段</th><th>类型</th><th>必填</th><th>默认值</th><th>枚举/范围</th><th>说明</th></tr></thead>
              <tbody>
                <tr v-for="pr in metaProps" :key="pr.id">
                  <td class="onx-mono">{{ pr.name }}<span v-if="pr.is_state_field" class="onx-chip" style="margin-left:5px">状态</span></td>
                  <td>{{ typeText(pr.data_type) }}</td>
                  <td>{{ pr.nullable ? '否' : '是' }}</td>
                  <td class="onx-muted">{{ pr.default_val || '—' }}</td>
                  <td class="onx-muted">{{ pr.enum_values || pr.value_range || '—' }}</td>
                  <td class="onx-muted">{{ pr.comment || '—' }}</td>
                </tr>
              </tbody>
            </table>
            <div v-else class="onx-empty"><b>暂无字段属性</b></div>
          </div>

          <div class="onx-meta-sec">
            <div class="onx-meta-h">对象关系<i>{{ metaOutRels.length + metaInRels.length }}</i></div>
            <table v-if="metaOutRels.length || metaInRels.length" class="onx-table">
              <thead><tr><th>关系名</th><th>方向</th><th>另一端</th><th>基数</th></tr></thead>
              <tbody>
                <tr v-for="r in metaOutRels" :key="'o' + r.id">
                  <td class="onx-mono">{{ r.name }}</td>
                  <td><span class="onx-chip green">出向</span></td>
                  <td>{{ r.obj_class }}</td>
                  <td class="onx-muted">{{ r.cardinality === 'one' ? '1:1' : '1:N' }}</td>
                </tr>
                <tr v-for="r in metaInRels" :key="'i' + r.id">
                  <td class="onx-mono">{{ r.name }}</td>
                  <td><span class="onx-chip blue">入向</span></td>
                  <td>{{ r.subj_class }}</td>
                  <td class="onx-muted">{{ r.cardinality === 'one' ? '1:1' : '1:N' }}</td>
                </tr>
              </tbody>
            </table>
            <div v-else class="onx-empty"><b>暂无对象关系</b></div>
          </div>

          <div class="onx-meta-sec">
            <div class="onx-meta-h">子类<i>{{ metaChildren.length }}</i></div>
            <div v-if="metaChildren.length" class="onx-meta-chips">
              <span v-for="c in metaChildren" :key="c.id" class="onx-chip">{{ c.name }}</span>
            </div>
            <div v-else class="onx-hint">无子类</div>
          </div>

          <div v-if="metaParticipations.length" class="onx-meta-sec">
            <div class="onx-meta-h">流程参与<i>{{ metaParticipations.length }}</i></div>
            <div class="onx-list">
              <div v-for="(p, i) in metaParticipations" :key="'p' + i" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">
                    STEP{{ p.target.stepNo }} {{ p.target.stepName }}
                    <span class="onx-chip green">{{ p.role || '参与者' }}</span>
                    <span class="onx-chip">{{ confText(p.confidence) }}</span>
                  </div>
                  <div class="onx-item-s">{{ p.target.processName }} · {{ evidenceText(p) }}</div>
                </div>
              </div>
            </div>
            <div class="onx-hint">参与关系由流程步骤的角色绑定派生，删除步骤或变更角色后自动消失</div>
          </div>

          <div class="onx-meta-sec">
            <div class="onx-meta-h">约束与规则<i>{{ metaConstraints.length + metaRules.length }}</i></div>
            <div v-if="metaConstraints.length || metaRules.length" class="onx-list">
              <div v-for="c in metaConstraints" :key="'c' + c.id" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">{{ c.name }}<span class="onx-chip orange">{{ c.severity || '约束' }}</span></div>
                  <div v-if="c.expr" class="onx-item-s">{{ c.expr }}</div>
                </div>
              </div>
              <div v-for="r in metaRules" :key="'r' + r.id" class="onx-item">
                <div class="onx-item-main">
                  <div class="onx-item-t">{{ r.name || r.rule_code }}<span class="onx-chip">{{ r.priority || '规则' }}</span></div>
                  <div v-if="r.swrl" class="onx-item-s">{{ r.swrl }}</div>
                </div>
              </div>
            </div>
            <div v-else class="onx-hint">暂无约束或规则</div>
          </div>
        </div>
        <div class="onx-modal-f">
          <button class="onx-btn sm" @click="metaClass = null">关闭</button>
          <button class="onx-btn sm primary" @click="editFromMeta">去属性与关系 →</button>
        </div>
      </div>
    </div>

    <!-- 版本对比 -->
    <div v-if="diffData" class="onx-mask" @click.self="diffData = null">
      <div class="onx-modal wide">
        <div class="onx-modal-h"><span>版本对比</span><button class="x" @click="diffData = null">×</button></div>
        <div class="onx-modal-b">
          <div v-if="diffData.message" class="onx-hint">{{ diffData.message }}</div>
          <div v-if="!diffRows.length" class="onx-empty"><b>与当前版本无差异</b></div>
          <table v-else class="onx-table">
            <thead><tr><th>要素</th><th>变更</th><th>名称</th></tr></thead>
            <tbody>
              <tr v-for="(d, i) in diffRows" :key="i">
                <td>{{ d.section }}</td>
                <td>
                  <span class="onx-chip" :class="d.op === 'add' ? 'green' : (d.op === 'del' ? 'red' : 'orange')">
                    {{ d.op === 'add' ? '新增' : (d.op === 'del' ? '删除' : '修改') }}
                  </span>
                </td>
                <td>{{ d.name }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="onx-modal-f"><button class="onx-btn" @click="diffData = null">关闭</button></div>
      </div>
    </div>

    <!-- 应用内确认框：内置浏览器会静默拒绝 window.confirm，改用页面弹框 -->
    <div v-if="confirmBox" class="onx-mask" @click.self="resolveConfirm(false)">
      <div class="onx-modal" style="max-width:460px">
        <div class="onx-modal-h">
          <OnxIcon name="shield" :size="14" />
          <span>{{ confirmBox.title }}</span>
          <button class="x" @click="resolveConfirm(false)">×</button>
        </div>
        <div class="onx-modal-b">
          <div v-for="(line, i) in confirmBox.lines" :key="i" class="onx-confirm-line">{{ line }}</div>
        </div>
        <div class="onx-modal-f">
          <button class="onx-btn" @click="resolveConfirm(false)">取消</button>
          <button class="onx-btn primary" @click="resolveConfirm(true)">{{ confirmBox.okText }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import OntoGraph from './OntoGraph.vue'
import OnxIcon from './OnxIcon.vue'
import {
  oid, ontos, loading, classes, rels, props, states, eventDefs, constraints, rules,
  mappings, versions, defs, events, timeline, checkIssues, stages, activeOnto, processFlows, participations,
  spaces,
  propsByClass, statesByClass, relsByClass, classTree, classNames,
  selectOnto, loadBundle, toast,
  addClass, updateClass, deleteClass, addRel, updateRel, deleteRel, addProp, updateProp, deleteProp,
  addState, deleteState, addEventDef, updateEventDef, deleteEventDef, addConstraint, updateConstraint, deleteConstraint,
  validateConstraints, addRule, updateRule, deleteRule, testRule, addMapping, addMappingQuiet, deleteMapping,
  releaseVersion, diffVersion, aiBlueprint, aiAssemble,
  aiCommand, aiClassSuggest, aiClassFields, owlCheck, foundryCheck, consistencyCheck, fmtShortTime,
  resetOnto, importOnto, aiDocAnalyze, docPromptGet
} from '../../utils/ontoStore'

const p = defineProps({ step: { type: Number, default: 0 } })
const emit = defineEmits(['goto', 'step'])

/** 窄屏下步骤条可横向滚动：切换步骤后把当前步骤滚到可视区中间 */
const stepsRef = ref(null)
watch(() => p.step, () => {
  const box = stepsRef.value
  const el = box && box.querySelector('.onx-step.on')
  if (!box || !el) return
  const boxRect = box.getBoundingClientRect()
  const elRect = el.getBoundingClientRect()
  const left = box.scrollLeft + (elRect.left - boxRect.left) - (box.clientWidth - elRect.width) / 2
  box.scrollTo({ left: Math.max(0, left), behavior: 'smooth' })
}, { immediate: true, flush: 'post' })

/* ---------- 业务流程步骤：YAML 的实体/属性/规则映射 ---------- */
function jsonList(v) {
  try {
    const x = JSON.parse(v || '[]')
    return Array.isArray(x) ? x : []
  } catch (err) { return [] }
}
function stepEntities(s) {
  return jsonList(s && s.entity_map).filter(e => e && e.entity)
}
function stepPropMaps(s) {
  return jsonList(s && s.prop_map).filter(m => m && (m.from || m.to))
}
function stepRuleRefs(s) {
  return jsonList(s && s.rule_refs).filter(Boolean)
}
/* ---------- 规则：YAML 的映射参数 ---------- */
function ruleMap(r) {
  try {
    const x = JSON.parse((r && r.mapping_json) || '{}')
    return x && typeof x === 'object' ? x : {}
  } catch (err) { return {} }
}

const steps = [
  { key: 'doc', title: '文本分析', desc: '上传文档 · AI 生成本体 YAML' },
  { key: 'import', title: '导入本体', desc: 'YAML 内容装配 · TBox + ABox + 流程' },
  { key: 'objects', title: '业务对象', desc: 'AI 蓝图 + 实体类' },
  { key: 'attrs', title: '属性与关系', desc: '字段 · 关联 · 状态流转' },
  { key: 'dataRules', title: '属性关系校验', desc: '数据规则 · 约束实体与属性' },
  { key: 'flow', title: '事件与流程', desc: '事件 · 流程 · 映射 · 体检' },
  { key: 'rules', title: '事件规则校验', desc: '防呆约束 + 推导规则' },
  { key: 'publish', title: '版本与发布', desc: '发布 · 上线状态' }
]

const busy = ref(false)
const showSpec = ref(false)
const classQ = ref('')
const selectedName = ref('')

const classCategories = ['核心实体', '主数据', '业务单据', '枚举字典']

/* 三态状态机：A 未装载 / B 草案审阅 / C 已装载 */
const state = computed(() => {
  if (blueprint.value) return 'B'
  if (classes.value.length) return 'C'
  return 'A'
})

const errorCount = computed(() => (checkIssues.value || []).filter(i => i.level === 'error').length)

const treeFiltered = computed(() => {
  const kw = classQ.value.toLowerCase()
  return classTree.value.filter(n => !kw || n.name.toLowerCase().includes(kw))
})

function stepLocked(i) {
  if (i === 0) return false
  const st = state.value
  if (st === 'C') return false
  /* 空本体时也允许进入「导入本体」：上传 YAML 直接解析，是文本分析之外的另一条起盘路径 */
  if (st === 'A') return i > 1
  return true
}

function goStep(i) {
  if (stepLocked(i)) {
    toast(state.value === 'A'
      ? '先完成文本分析或导入本体并装载配置，后续步骤才会解锁'
      : '请先在配置草案中确认装载，后续步骤才会解锁', 'warn')
    return
  }
  emit('step', i)
}

function stepDone(i) {
  if (i === 0) return docGenerated.value || !!aiText.value.trim() || classes.value.length > 0
  if (i === 1) return classes.value.length > 0
  if (i === 2) return classes.value.length > 0
  if (i === 3) return props.value.length + rels.value.length > 0
  if (i === 4) return dataRules.value.length > 0
  if (i === 5) return eventDefs.value.length > 0 || processFlows.value.length > 0 ||
    mappings.value.length > 0 || eventSkipped.value
  if (i === 6) return constraints.value.length + rules.value.length > 0
  return !!releasedVersion.value
}

/** 当前已发布到环境的版本（同一时间线只保留一个） */
const releasedVersion = computed(() => versions.value.find(v => v.state === '已发布') || null)

/* 领域分析：已装配配置概览 */
const configuredTotal = computed(() => classes.value.length + props.value.length + rels.value.length +
  states.value.length + constraints.value.length + rules.value.length + eventDefs.value.length + mappings.value.length)

const domainSummary = computed(() => [
  { key: 'objects', step: 2, label: '业务对象', count: classes.value.length, hint: '对象分层 · 别名 · 业务定义' },
  { key: 'attrs', step: 3, label: '字段与关系', count: props.value.length + rels.value.length + states.value.length, hint: '字段 · 关联 · 状态流转' },
  { key: 'dataRules', step: 4, label: '数据规则', count: dataRules.value.length, hint: '约束实体与属性的规则' },
  { key: 'flow', step: 5, label: '事件与流程', count: eventDefs.value.length + processFlows.value.length + mappings.value.length, hint: '事件 · 流程 · 映射 · 体检' },
  { key: 'rules', step: 6, label: '约束与规则', count: constraints.value.length + rules.value.length, hint: '防呆约束 · 推导规则' },
  { key: 'publish', step: 7, label: '版本与发布', count: versions.value.length, hint: '发布 · 上线状态' }
])

const domainGaps = computed(() => {
  const g = []
  if (!props.value.length) g.push('还没有字段属性，可在「属性与关系」为对象补字段')
  if (!rels.value.length) g.push('还没有对象关系，建议至少建立 1 条关联')
  if (!constraints.value.length && !rules.value.length) g.push('还没有约束或规则，可在「事件规则校验」补防呆与推导')
  if (!mappings.value.length) g.push('还没有物理映射，发布前需在「事件与流程」绑定')
  return g.slice(0, 3)
})

async function pickOnto(id) { await selectOnto(Number(id)) }

/* ---------- 本体空间 / 本体 两级选择 ---------- */
/** 默认跟随当前本体所属空间；切空间后当前本体不在该空间时自动切到空间内第一个 */
const pickSpaceId = ref(Number(activeOnto.value?.space_id || 0))
const pickOntos = computed(() => (pickSpaceId.value
  ? ontos.value.filter(o => Number(o.space_id || 0) === pickSpaceId.value)
  : ontos.value))
async function onPickSpace(v) {
  pickSpaceId.value = Number(v || 0)
  if (!pickSpaceId.value) return
  if (pickOntos.value.some(o => o.id === oid.value)) return
  if (pickOntos.value[0]) await pickOnto(String(pickOntos.value[0].id))
}
/* 本体从其它入口切换时，空间过滤跟着当前本体走 */
watch(activeOnto, (o) => {
  const sp = Number(o?.space_id || 0)
  if (pickSpaceId.value && sp && sp !== pickSpaceId.value) pickSpaceId.value = sp
})
async function refresh() { await loadBundle(oid.value); toast('要素已刷新') }

/* ---------- 清空要素、重新开始 ---------- */
const resetting = ref(false)
/* ---------- 应用内确认框：IDE 内置浏览器会静默拒绝 window.confirm ---------- */
const confirmBox = ref(null)
function askConfirm(message, opts = {}) {
  return new Promise(resolve => {
    confirmBox.value = {
      title: opts.title || '请确认',
      lines: String(message || '').split('\n').filter(s => s.trim()),
      okText: opts.okText || '确认',
      resolve
    }
  })
}
function resolveConfirm(ok) {
  const box = confirmBox.value
  confirmBox.value = null
  if (box) box.resolve(ok)
}
async function resetAll() {
  if (!oid.value) return
  const n = classes.value.length
  if (!(await askConfirm(`确认清空「${activeOnto?.name || '当前本体'}」的全部要素？\n将删除 ${n} 个业务对象及其属性、关系、约束、规则、事件与映射，本体与已发布版本保留。`, { title: '清空要素', okText: '确认清空' }))) return
  resetting.value = true
  try {
    await resetOnto(oid.value)
    newClass()
    selectedName.value = ''
    blueprint.value = null
    aiText.value = ''
    aiIndustry.value = ''
    emit('step', 0)
    toast('已清空，可从领域分析重新开始')
  } catch (e) {
    toast(e.message || '清空失败', 'err')
  } finally {
    resetting.value = false
  }
}

/* ---------- 起盘舱 ---------- */
const cabinFiles = ref([])
const activeCabinName = ref('')
/* 把某个文件/AI 结果填入唯一的内容区，装配时以内容区为准 */
function showCabinFile(f) {
  if (!f) return
  aiText.value = f.text || ''
  activeCabinName.value = f.name || ''
  aiYamlDraft.value = !!f.fromAi
}
async function onCabinFiles(e) {
  const list = Array.from(e.target.files || [])
  let last = null
  for (const f of list) {
    if (!/\.ya?ml$/i.test(f.name)) {
      toast(`仅支持 YAML 文件（.yaml / .yml）：${f.name} 已跳过`, 'warn')
      continue
    }
    try {
      const text = await f.text()
      const item = { name: f.name, size: text.length, text, fmt: 'yaml' }
      const idx = cabinFiles.value.findIndex(x => x.name === f.name)
      if (idx >= 0) cabinFiles.value[idx] = item
      else cabinFiles.value.push(item)
      last = item
    } catch (err) { toast(`读取 ${f.name} 失败`, 'err') }
  }
  if (last) showCabinFile(last)
  if (e.target) e.target.value = ''
}

/* ---------- YAML / TTL 定义文件：直接解析导入为本体要素 ---------- */
const importing = ref(false)
/* 内容区里的 YAML 是否来自 AI 生成（用于标题/占位与导入后清理） */
const aiYamlDraft = ref(false)
async function importCabinDsl() {
  if (!oid.value) return
  const text = (aiText.value || '').trim()
  if (!text) return toast('请先让 AI 生成或上传 YAML 定义', 'warn')
  const name = activeCabinName.value || (aiYamlDraft.value ? 'AI 生成-本体.yaml' : '当前 YAML 内容')
  if (!(await askConfirm(`将以「${name}」为准重建本体的全部要素：\n· TBox 类 / 对象属性 / 数据属性 → 业务对象、字段与关系\n· 数据规则 / 流程规则（含实体属性映射）→ 校验与规则\n· ABox 实例 / Process 流程（目的 · 实体映射 · 属性映射）→ 个体与业务流程\n\n当前本体的已有要素会先清空（导入结果与文件完全一致，已发布版本不自动更新），继续？`, { title: '装配 YAML 定义', okText: '确认装配' }))) return
  importing.value = true
  try {
    await importOnto(oid.value, text, 'yaml', 'replace')
    /* 解析不到业务对象时不要静默成功：后续步骤仍锁定，需提示检查结构 */
    if (!classes.value.length) {
      toast('装配完成但未解析出业务对象：请检查 YAML 的 classes / 类定义后重试', 'warn')
      return
    }
    aiText.value = ''
    aiYamlDraft.value = false
    activeCabinName.value = ''
    cabinFiles.value = []
    emit('step', 2)
  } catch (err) {
    toast(err.message || 'YAML 导入失败', 'err')
  } finally {
    importing.value = false
  }
}

/* ---------- 文本分析（步骤 0）：业务文档 → AI 生成本体 YAML ---------- */
const docFiles = ref([])
const docText = ref('')
const docPrompt = ref('')
const docBusy = ref(false)
/* 内置本体工程师提示词：可人工编辑，可一键恢复 */
const builtinPrompt = ref('')
const docPromptTouched = ref(false)
const promptOpen = ref(false)
function resetDocPrompt() {
  docPrompt.value = builtinPrompt.value
  docPromptTouched.value = false
}
async function onDocFiles(e) {
  const list = Array.from(e.target.files || [])
  let merged = ''
  let yamlMoved = 0
  let lastYaml = null
  for (const f of list) {
    /* 文本分析只处理文档；YAML 是结构化定义，转交「导入本体」直接解析 */
    if (/\.ya?ml$/i.test(f.name)) {
      try {
        const text = await f.text()
        const item = { name: f.name, size: text.length, text, fmt: 'yaml' }
        const idx = cabinFiles.value.findIndex(x => x.name === f.name)
        if (idx >= 0) cabinFiles.value[idx] = item
        else cabinFiles.value.push(item)
        yamlMoved += 1
        lastYaml = item
      } catch (err) { toast(`读取 ${f.name} 失败`, 'err') }
      continue
    }
    if (!/\.(md|markdown|txt)$/i.test(f.name)) {
      toast(`文本分析仅支持 Markdown / 文本文件（.md / .txt）：${f.name} 已跳过（docx 请先另存为纯文本）`, 'warn')
      continue
    }
    try {
      const text = await f.text()
      docFiles.value.push({ name: f.name, size: text.length })
      merged += `\n\n===== ${f.name} =====\n${text}`
    } catch (err) { toast(`读取 ${f.name} 失败`, 'err') }
  }
  if (merged) docText.value = (docText.value + merged).slice(0, 200000)
  if (yamlMoved) {
    showCabinFile(lastYaml)
    emit('step', 1)
    toast(`已识别 ${yamlMoved} 个 YAML 文件，内容已填入「导入本体」，确认后装配`)
  }
  if (e.target) e.target.value = ''
}
function clearDoc() {
  docFiles.value = []
  docText.value = ''
  resetDocPrompt()
}
async function docAnalyze() {
  const text = docText.value.trim()
  if (!text) return toast('请先上传文档或粘贴业务文档内容', 'warn')
  const prompt = docPrompt.value.trim()
  if (!prompt) return toast('提示词不能为空，可点「恢复内置」还原本体工程师提示词', 'warn')
  docBusy.value = true
  try {
    const data = await aiDocAnalyze({
      doc_name: docFiles.value.map(f => f.name).join('、'),
      text,
      prompt,
      ontology_id: oid.value || 0
    })
    const yaml = data.yaml || ''
    cabinFiles.value = [{
      name: ((data.doc_name || 'AI 生成').replace(/\.(md|markdown|txt)$/i, '')) + '-本体.yaml',
      size: yaml.length, text: yaml, fmt: 'yaml', fromAi: true
    }]
    /* 生成结果直接填入内容区，装配时以内容区为准 */
    aiText.value = yaml
    aiYamlDraft.value = true
    activeCabinName.value = cabinFiles.value[0].name
    const st = data.stats || {}
    toast(`已生成本体 YAML${st.classes ? `（${st.classes} 类 · ${st.rules || 0} 规则）` : ''}，已填入 YAML 内容区，确认后装配`, 'ok')
    // 编辑过的提示词为一次性使用：本次生成成功后恢复内置提示词，
    // 下次（含新建/切换本体后）再从内置提示词重新编辑
    resetDocPrompt()
    emit('step', 1)
  } catch (err) {
    toast(err.message || 'AI 文本分析失败', 'err')
  } finally {
    docBusy.value = false
  }
}
const docGenerated = computed(() => cabinFiles.value.some(f => f.fromAi))

/* ---------- AI 蓝图：进度 / 审阅 / 装载 ---------- */
const aiIndustry = ref('')
const aiText = ref('')
const aiError = ref('')
const blueprint = ref(null)
const assembling = ref(false)
const bpRunning = ref(false)
const bpStepIndex = ref(0)
let bpTimer = 0

const bpStepDefs = computed(() => {
  const sec = (blueprint.value && blueprint.value.sections) || {}
  const pc = (blueprint.value && blueprint.value.precheck) || {}
  const issues = (pc.errors || []).length + (pc.conflicts || []).length
  return [
    { key: 'terms', label: '术语识别', count: (blueprint.value && blueprint.value.terms || []).length || (sec.classes || []).length },
    { key: 'classes', label: '对象分层', count: (sec.classes || []).length },
    { key: 'fields', label: '字段建模', count: (sec.properties || []).length + (sec.state_transitions || []).length },
    { key: 'relations', label: '关系推导', count: (sec.relations || []).length },
    { key: 'rules', label: '约束与规则合成', count: (sec.constraints || []).length + (sec.rules || []).length + (sec.event_defs || []).length },
    { key: 'precheck', label: '冲突预检', count: issues }
  ]
})

const bpIssueCount = computed(() => {
  const pc = (blueprint.value && blueprint.value.precheck) || {}
  return (pc.errors || []).length + (pc.conflicts || []).length
})

const bpIssues = computed(() => {
  const pc = (blueprint.value && blueprint.value.precheck) || {}
  const arr = [...(pc.errors || []), ...(pc.conflicts || []), ...(pc.warnings || [])]
  return arr.slice(0, 6).map(x => (typeof x === 'string' ? x : (x.message || x.detail || ''))).filter(Boolean)
})

const SECTION_LABEL = {
  classes: '业务对象', properties: '字段属性', state_transitions: '状态流转', relations: '对象关系',
  constraints: '防呆约束', event_defs: '事件定义', rules: '推导规则', test_individuals: '测试个体', mappings: '物理映射'
}
const sectionLabel = (k) => SECTION_LABEL[k] || k

const BP_GROUPS = [
  { key: 'objects', label: '业务对象', sections: ['classes'] },
  { key: 'fields', label: '字段与状态', sections: ['properties', 'state_transitions'] },
  { key: 'relations', label: '关联关系', sections: ['relations'] },
  { key: 'rules', label: '校验与规则', sections: ['constraints', 'rules', 'event_defs'] },
  { key: 'other', label: '个体与映射', sections: ['test_individuals', 'mappings'] }
]
const bpGroup = ref('objects')
const curGroup = computed(() => BP_GROUPS.find(g => g.key === bpGroup.value) || BP_GROUPS[0])
const bpSel = reactive({})

const sectionItems = (sec) => ((blueprint.value && blueprint.value.sections && blueprint.value.sections[sec]) || [])
const bpTotal = computed(() => Object.keys(SECTION_LABEL).reduce((s, k) => s + sectionItems(k).length, 0))
const bpSelectedCount = computed(() => Object.values(bpSel).reduce((s, arr) => s + (arr || []).length, 0))
function groupCount(g) { return g.sections.reduce((s, k) => s + sectionItems(k).length, 0) }

const bpCols = (sec) => ({
  classes: [
    { key: 'name', label: '对象名称' },
    { key: 'parentName', label: '上级父类', width: '110px' },
    { key: 'comment', label: 'AI 提炼业务定义' }
  ],
  properties: [
    { key: 'className', label: '所属对象', width: '110px' },
    { key: 'name', label: '字段名', width: '110px' },
    { key: 'dataType', label: '类型', type: 'select', options: dataTypeValues, width: '100px' },
    { key: 'comment', label: '说明' }
  ],
  state_transitions: [
    { key: 'className', label: '所属对象', width: '110px' },
    { key: 'fromState', label: '起始状态', width: '100px' },
    { key: 'toState', label: '目标状态', width: '100px' },
    { key: 'guardExpr', label: '守卫条件' }
  ],
  relations: [
    { key: 'name', label: '关系名', width: '110px' },
    { key: 'subjClass', label: '主体', width: '110px' },
    { key: 'objClass', label: '客体', width: '110px' },
    { key: 'cardinality', label: '基数', type: 'select', options: ['one', 'many'], width: '80px' }
  ],
  constraints: [
    { key: 'name', label: '约束名称', width: '140px' },
    { key: 'ctype', label: '类型', type: 'select', options: ['Cardinality', 'Value Range', 'Disjoint', 'Dependency'], width: '120px' },
    { key: 'expr', label: '表达式' },
    { key: 'severity', label: '级别', type: 'select', options: ['Violation', 'Warning'], width: '100px' }
  ],
  rules: [
    { key: 'rule_code', label: '编号', width: '80px' },
    { key: 'name', label: '规则名称', width: '140px' },
    { key: 'swrl', label: 'SWRL 表达式' },
    { key: 'priority', label: '优先级', type: 'select', options: ['P0', 'P1', 'P2'], width: '80px' }
  ],
  event_defs: [
    { key: 'name', label: '事件名称', width: '140px' },
    { key: 'className', label: '关联对象', width: '110px' },
    { key: 'triggerType', label: '触发方式', type: 'select', options: ['属性变更', '状态迁移', '规则命中', '定时'], width: '110px' }
  ],
  test_individuals: [
    { key: 'iri', label: 'IRI' },
    { key: 'type_name', label: '所属对象', width: '110px' },
    { key: 'note', label: '说明' }
  ],
  mappings: [
    { key: 'ontoType', label: '本体要素', width: '140px' },
    { key: 'physicalType', label: '物理标签', width: '160px' },
    { key: 'kind', label: '类型', type: 'select', options: ['node', 'edge'], width: '80px' }
  ]
}[sec] || [{ key: 'name', label: '名称' }])

function initBpSel() {
  Object.keys(bpSel).forEach(k => delete bpSel[k])
  Object.keys(SECTION_LABEL).forEach(sec => {
    const arr = sectionItems(sec)
    if (arr.length) bpSel[sec] = arr.map(x => String(x.id))
  })
}
const isBpSel = (sec, it) => (bpSel[sec] || []).includes(String(it.id))
function toggleBp(sec, it) {
  const arr = bpSel[sec] || (bpSel[sec] = [])
  const id = String(it.id)
  const i = arr.indexOf(id)
  if (i >= 0) arr.splice(i, 1)
  else arr.push(id)
}
function toggleGroup(g) {
  const all = g.sections.every(sec => {
    const items = sectionItems(sec)
    return !items.length || items.every(it => isBpSel(sec, it))
  })
  g.sections.forEach(sec => {
    const items = sectionItems(sec)
    if (!items.length) return
    bpSel[sec] = all ? [] : items.map(x => String(x.id))
  })
}

async function generateBlueprint() {
  if (!aiText.value.trim()) return toast('请先填写业务场景描述或上传文件', 'warn')
  aiError.value = ''
  blueprint.value = null
  Object.keys(bpSel).forEach(k => delete bpSel[k])
  bpRunning.value = true
  bpStepIndex.value = 0
  if (bpTimer) clearInterval(bpTimer)
  bpTimer = setInterval(() => {
    if (bpStepIndex.value < 5) bpStepIndex.value += 1
  }, 520)
  busy.value = true
  try {
    const data = await aiBlueprint(oid.value, {
      industry: aiIndustry.value,
      text: aiText.value,
      mode: state.value === 'C' ? 'incremental' : 'from_scratch',
      scopes: []
    })
    blueprint.value = data
    initBpSel()
    /* 预检无冲突时自动装载；有冲突则留在审阅态人工确认 */
    const pc = data.precheck || {}
    if (!(pc.errors || []).length && !(pc.conflicts || []).length) {
      await assembleBlueprint(true)
    } else {
      toast('预检存在冲突，已转入手动审阅', 'warn')
    }
  } catch (e) {
    aiError.value = e.message || '生成失败'
  } finally {
    if (bpTimer) { clearInterval(bpTimer); bpTimer = 0 }
    bpStepIndex.value = 6
    bpRunning.value = false
    busy.value = false
  }
}

async function assembleBlueprint(auto = false) {
  if (!blueprint.value) return
  const selected = {}
  Object.entries(bpSel).forEach(([sec, ids]) => { if ((ids || []).length) selected[sec] = ids })
  const count = Object.values(selected).reduce((s, a) => s + a.length, 0)
  if (!count) return toast('请至少勾选一项配置', 'warn')
  assembling.value = true
  try {
    await aiAssemble(oid.value, {
      blueprint: blueprint.value,
      strategy: 'merge',
      stages: [],
      selected,
      commit_before: true,
      note: auto ? 'AI 自动装载建模配置' : 'AI 蓝图装配（人工审阅）'
    })
    blueprint.value = null
    Object.keys(bpSel).forEach(k => delete bpSel[k])
    await loadBundle(oid.value)
    if (classes.value.length) pickClass(classes.value[0])
    emit('step', 2)
    toast(`已装配 ${count} 项配置到后续步骤，可继续手工增补`)
  } catch (e) {
    toast(e.message, 'err')
  } finally {
    assembling.value = false
  }
}

function resetBlueprint() {
  blueprint.value = null
  Object.keys(bpSel).forEach(k => delete bpSel[k])
  aiError.value = ''
  toast('已放弃草案')
}

/* ---------- 图谱 ---------- */
const graphScope = ref('all')
const showParticipation = ref(true)
const participationList = computed(() => {
  const d = participations.value || {}
  return Array.isArray(d.participations) ? d.participations : []
})
const unboundActors = computed(() => {
  const d = participations.value || {}
  return Array.isArray(d.unbound) ? d.unbound : []
})
const participationCount = computed(() => {
  const m = new Map()
  participationList.value.forEach(p => m.set(p.className, (m.get(p.className) || 0) + 1))
  return m
})
const graphNodes = computed(() => {
  const parentOf = new Map()
  classes.value.forEach(c => { if (c.parent_name) parentOf.set(c.name, c.parent_name) })
  /* 顶层实体类：沿父类链上溯到根的下一层，用作颜色分组与图例 */
  const chainOf = (name) => {
    const chain = [name]
    let cur = name
    while (parentOf.has(cur) && chain.length < 64) {
      cur = parentOf.get(cur)
      chain.push(cur)
    }
    return chain
  }
  const topGroup = (name) => {
    const chain = chainOf(name)
    return chain.length >= 2 ? chain[chain.length - 2] : chain[chain.length - 1]
  }
  const list = classes.value.map(c => ({
    id: c.name, name: c.name, alias: c.alias || '', type: c.parent_name || '根对象', group: topGroup(c.name),
    agent: chainOf(c.name).includes('Agent'),
    participations: participationCount.value.get(c.name) || 0
  }))
  if (graphScope.value === 'focus' && selectedName.value) {
    const keep = new Set([selectedName.value])
    rels.value.forEach(r => {
      if (r.subj_class === selectedName.value) keep.add(r.obj_class)
      if (r.obj_class === selectedName.value) keep.add(r.subj_class)
    })
    // 邻域同时保留父类与直接子类，继承关系才不会断
    const self = classes.value.find(c => c.name === selectedName.value)
    if (self?.parent_name) keep.add(self.parent_name)
    classes.value.forEach(c => { if (c.parent_name === selectedName.value) keep.add(c.name) })
    // 参与边两端同时保留：选中参与者看它的步骤，选中步骤看它的参与者
    participationList.value.forEach(p => {
      if (p.className === selectedName.value && p.target?.className) keep.add(p.target.className)
      if (p.target?.className === selectedName.value && p.className) keep.add(p.className)
    })
    return list.filter(n => keep.has(n.name))
  }
  return list
})
const graphEdges = computed(() => {
  const names = new Set(graphNodes.value.map(n => n.name))
  const edges = rels.value
    .filter(r => names.has(r.subj_class) && names.has(r.obj_class))
    .map(r => ({ source: r.subj_class, target: r.obj_class, type: r.name }))
  /* 继承边补齐：让每个实体类（子类）都能连到父类，图中不再出现孤岛 */
  const seen = new Set(edges.map(e => e.source + '>' + e.target))
  classes.value.forEach(c => {
    const p = c.parent_name
    if (!p || p === c.name || !names.has(p) || !names.has(c.name)) return
    const key = c.name + '>' + p
    if (seen.has(key)) return
    seen.add(key)
    edges.push({ source: c.name, target: p, type: '继承', kind: 'inherit' })
  })
  /* 参与边：参与者（实体类）→ 流程步骤，由步骤角色绑定派生，与继承/对象关系分色 */
  if (showParticipation.value) {
    participationList.value.forEach(p => {
      const src = p.className
      const tgt = p.target && p.target.className
      if (!src || !tgt || !names.has(src) || !names.has(tgt)) return
      edges.push({
        source: src, target: tgt, type: p.role || '参与', kind: 'participate',
        confidence: p.confidence, role: p.role || '', stepNo: p.target.stepNo
      })
    })
  }
  return edges
})
const relationCount = computed(() => graphEdges.value.filter(e => e.kind !== 'participate').length)

/** 点击图谱节点弹出的实体类元数据 */
const metaClass = ref(null)
const metaProps = computed(() => (metaClass.value ? (propsByClass.value[metaClass.value.name] || []) : []))
const metaOutRels = computed(() => rels.value.filter(r => r.subj_class === metaClass.value?.name))
const metaInRels = computed(() => rels.value.filter(r => r.obj_class === metaClass.value?.name))
const metaChildren = computed(() => classes.value.filter(c => c.parent_name === metaClass.value?.name))
const metaConstraints = computed(() => {
  const n = metaClass.value?.name
  return n ? constraints.value.filter(c => (c.expr || '').includes(n)) : []
})
const metaRules = computed(() => {
  const n = metaClass.value?.name
  return n ? rules.value.filter(r => (r.swrl || '').includes(n) || (r.name || '').includes(n)) : []
})
const metaParticipations = computed(() => {
  const n = metaClass.value?.name
  return n ? participationList.value.filter(p => p.className === n) : []
})
const confText = (c) => ({ high: '高置信', medium: '中置信', low: '低置信' }[c] || c || '推断')
function evidenceText(p) {
  const src = (p.sources || []).map(s => ({ entity_map: '实体映射', actor: '执行主体', mapping: '属性映射' }[s] || s))
  return `${src.length ? '来源 ' + src.join('+') : ''}${p.evidence ? ' · ' + p.evidence : ''}`
}
function editFromMeta() {
  metaClass.value = null
  emit('step', 3)
}

function onGraphPick(n) {
  const c = classes.value.find(x => x.name === n.name)
  if (!c) return
  pickClass(c)
  metaClass.value = c
}

/* ---------- Step1：对象 ---------- */
const editingClassId = ref(0)
const classForm = reactive({ name: '', parentName: '', comment: '', alias: '', category: '', pkHint: '' })
const parentOptions = computed(() => classNames.value.filter(n => n !== classForm.name))
const curClass = computed(() => classes.value.find(c => c.name === selectedName.value) || null)
const suggestBusy = ref(false)

const relatedConstraintCount = computed(() =>
  selectedName.value ? constraints.value.filter(c => (c.expr || '').includes(selectedName.value)).length : 0)
const relatedRuleCount = computed(() =>
  selectedName.value ? rules.value.filter(r => (r.swrl || '').includes(selectedName.value) || (r.name || '').includes(selectedName.value)).length : 0)

const inheritedHint = computed(() => {
  const parent = curClass.value?.parent_name
  if (!parent) return '无父类'
  const n = (propsByClass.value[parent] || []).length
  return n ? `继承自 ${parent}，含 ${n} 个父类字段` : `继承自 ${parent}（父类暂无字段）`
})

function pickClass(c) {
  selectedName.value = c.name
  editingClassId.value = c.id
  classForm.name = c.name
  classForm.parentName = c.parent_name || ''
  classForm.comment = c.comment || ''
  classForm.alias = c.alias || ''
  classForm.category = c.category || ''
  classForm.pkHint = c.pk_hint || ''
  propForm.className = c.name
  relForm.subjClass = c.name
  stateForm.className = c.name
}

function newClass() {
  editingClassId.value = 0
  selectedName.value = ''
  classForm.name = ''
  classForm.parentName = ''
  classForm.comment = ''
  classForm.alias = ''
  classForm.category = ''
  classForm.pkHint = ''
}

async function saveClass() {
  if (!classForm.name) return toast('请填写对象名称', 'warn')
  busy.value = true
  try {
    if (editingClassId.value) await updateClass(editingClassId.value, { ...classForm })
    else await addClass({ ...classForm })
    selectedName.value = classForm.name
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function removeClass() {
  if (!editingClassId.value) return
  if (!(await askConfirm(`确认删除对象「${classForm.name}」？`, { title: '删除对象', okText: '删除' }))) return
  busy.value = true
  try { await deleteClass(editingClassId.value); newClass() }
  catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function aiSuggestClass() {
  if (!selectedName.value) return toast('请先选择对象', 'warn')
  suggestBusy.value = true
  try {
    const r = await aiClassSuggest(oid.value, selectedName.value)
    if (r.alias) classForm.alias = r.alias
    if (r.category) classForm.category = r.category
    if (r.pkHint) classForm.pkHint = r.pkHint
    if (r.comment) classForm.comment = r.comment
    toast(r.note || 'AI 已推荐对象元数据，请复核后保存')
  } catch (e) { toast(e.message, 'err') } finally { suggestBusy.value = false }
}

/** 单对象 AI 补全字段与关系：推荐后逐条写入，已存在的自动跳过 */
async function aiCompleteObject() {
  if (!selectedName.value) return toast('请先选择对象', 'warn')
  suggestBusy.value = true
  let n = 0
  try {
    const r = await aiClassFields(oid.value, selectedName.value)
    for (const it of (r.props || [])) {
      if (!it.name || curProps.value.some(x => x.name === it.name)) continue
      await addProp({
        className: selectedName.value,
        name: it.name,
        dataType: it.dataType || 'xsd:string',
        nullable: !it.required,
        comment: it.comment || ''
      })
      n += 1
    }
    for (const it of (r.rels || [])) {
      if (!it.name || !it.objClass) continue
      await addRel({
        name: it.name,
        subjClass: selectedName.value,
        objClass: it.objClass,
        cardinality: it.cardinality === 'one' ? 'one' : 'many',
        comment: it.comment || ''
      })
      n += 1
    }
    toast(n ? `AI 已补全 ${n} 项字段/关系，请复核` : '没有可补充的新字段或关系', n ? 'ok' : 'warn')
  } catch (e) {
    toast(e.message, 'err')
  } finally {
    suggestBusy.value = false
  }
}

/* 从新建弹窗带入的 AI 描述 + 恢复上次未装载的蓝图草案 */
let seededIndustry = ''
let seededText = ''

function applyAiSeed() {
  if (!oid.value) return false
  const seed = sessionStorage.getItem('onto_ai_seed_' + oid.value)
  if (!seed) return false
  try {
    const s = JSON.parse(seed)
    aiIndustry.value = s.industry || ''
    aiText.value = s.text || ''
    seededIndustry = aiIndustry.value
    seededText = aiText.value
    sessionStorage.removeItem('onto_ai_seed_' + oid.value)
    return true
  } catch { return false }
}

/** 切到没有种子的本体时，清掉上一个本体带入的描述，避免误把别的领域需求用到当前本体 */
function clearSeedIfUntouched() {
  if (!seededIndustry && !seededText) return
  if (seededIndustry && aiIndustry.value === seededIndustry) aiIndustry.value = ''
  if (seededText && aiText.value === seededText) aiText.value = ''
  seededIndustry = ''
  seededText = ''
}

onMounted(async () => {
  docPromptGet().then((d) => {
    builtinPrompt.value = d.prompt || ''
    if (!docPromptTouched.value) docPrompt.value = builtinPrompt.value
  }).catch(() => { /* 提示词读取失败不阻塞流水线 */ })
  if (!oid.value) return
  if (applyAiSeed()) emit('step', 1)
  restoreDraft()
})

/* 切换本体后同样尝试恢复草案，避免刷新/切换丢失 AI 生成结果 */
watch(oid, () => {
  blueprint.value = null
  // 切换 / 新建本体时还原内置提示词，可重新编辑（编辑版本一次性，不跨本体保留）
  resetDocPrompt()
  // 新建本体后立即切换时，组件可能已挂载但不重新 onMounted，这里补读一次种子
  if (applyAiSeed()) emit('step', 1)
  else clearSeedIfUntouched()
  restoreDraft()
})

function restoreDraft() {
  if (classes.value.length || blueprint.value) return
  const row = (stages.value || []).find(s => s.stage_key === 'domain_analysis')
  if (!row || !row.artifacts_json) return
  let art = null
  try { art = JSON.parse(row.artifacts_json) } catch { return }
  const bp = art && art.blueprint
  if (!bp || !bp.sections) return
  blueprint.value = bp
  initBpSel()
  bpStepIndex.value = 6
}

/* ---------- Step2：字段 / 关系 / 状态 ---------- */
const propOpen = ref(false)
const relOpen = ref(false)
const stateOpen = ref(false)
const editingPropId = ref(0)
const editingRelId = ref(0)
const propForm = reactive({
  className: '', name: '', dataType: 'xsd:string', required: false,
  defaultVal: '', enumValues: '', isStateField: false, comment: ''
})
const relForm = reactive({ name: '', subjClass: '', objClass: '', cardinality: 'many', comment: '' })
const stateForm = reactive({ className: '', fromState: '', toState: '', mark: '', guardExpr: '' })

const dataTypes = [
  { value: 'xsd:string', label: '文本' },
  { value: 'xsd:integer', label: '整数' },
  { value: 'xsd:decimal', label: '小数金额' },
  { value: 'xsd:boolean', label: '布尔开关' },
  { value: 'xsd:dateTime', label: '日期时间' }
]
const dataTypeValues = dataTypes.map(t => t.value)
const typeText = (t) => (dataTypes.find(x => x.value === t) || {}).label || (t || '文本')
const shortTime = (s) => fmtShortTime(s)

const curProps = computed(() => propsByClass.value[selectedName.value] || [])
const curRels = computed(() => relsByClass.value[selectedName.value] || [])
const curStates = computed(() => statesByClass.value[selectedName.value] || [])

function openPropForm() {
  if (propOpen.value && editingPropId.value) {
    editingPropId.value = 0
    propForm.name = ''; propForm.enumValues = ''; propForm.comment = ''
    propForm.defaultVal = ''; propForm.required = false; propForm.isStateField = false
  }
  propOpen.value = !propOpen.value
}
function editProp(row) {
  editingPropId.value = row.id
  propForm.className = row.class_name
  propForm.name = row.name
  propForm.dataType = row.data_type || 'xsd:string'
  propForm.required = !row.nullable
  propForm.defaultVal = row.default_val || ''
  propForm.enumValues = row.enum_values || row.value_range || ''
  propForm.isStateField = !!row.is_state_field
  propForm.comment = row.comment || ''
  propOpen.value = true
}

async function saveProp() {
  if (!selectedName.value) return toast('请先选择对象', 'warn')
  if (!propForm.name) return toast('请填写字段名', 'warn')
  busy.value = true
  try {
    const body = {
      className: selectedName.value,
      name: propForm.name,
      dataType: propForm.dataType,
      nullable: !propForm.required,
      defaultVal: propForm.defaultVal,
      enumValues: propForm.enumValues,
      valueRange: propForm.enumValues,
      isStateField: !!propForm.isStateField,
      comment: propForm.comment
    }
    if (editingPropId.value) await updateProp(editingPropId.value, body)
    else await addProp(body)
    editingPropId.value = 0
    propForm.name = ''; propForm.enumValues = ''; propForm.comment = ''
    propForm.defaultVal = ''; propForm.required = false; propForm.isStateField = false
    propOpen.value = false
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function removeProp(row) {
  busy.value = true
  try { await deleteProp(row.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

function openRelForm() {
  if (relOpen.value && editingRelId.value) {
    editingRelId.value = 0
    relForm.name = ''; relForm.comment = ''
  }
  relOpen.value = !relOpen.value
}
function editRel(row) {
  editingRelId.value = row.id
  relForm.name = row.name
  relForm.subjClass = row.subj_class
  relForm.objClass = row.obj_class
  relForm.cardinality = row.cardinality === 'one' ? 'one' : 'many'
  relForm.comment = row.comment || ''
  relOpen.value = true
}

async function saveRel() {
  if (!relForm.name) return toast('请填写关系名称', 'warn')
  if (!relForm.subjClass || !relForm.objClass) return toast('请选择主体与客体对象', 'warn')
  busy.value = true
  try {
    if (editingRelId.value) await updateRel(editingRelId.value, { ...relForm })
    else await addRel({ ...relForm })
    editingRelId.value = 0
    relForm.name = ''; relForm.comment = ''
    relOpen.value = false
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function removeRel(r) {
  busy.value = true
  try { await deleteRel(r.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function saveState() {
  if (!selectedName.value) return toast('请先选择对象', 'warn')
  if (!stateForm.toState) return toast('请填写目标状态', 'warn')
  busy.value = true
  try {
    await addState({
      className: selectedName.value,
      fromState: stateForm.fromState,
      toState: stateForm.toState,
      isInitial: stateForm.mark === 'initial',
      isTerminal: stateForm.mark === 'terminal',
      guardExpr: stateForm.guardExpr
    })
    stateForm.fromState = ''; stateForm.toState = ''; stateForm.guardExpr = ''; stateForm.mark = ''
    stateOpen.value = false
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function removeState(s) {
  busy.value = true
  try { await deleteState(s.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

/* 进入 Step 3 属性与关系时自动聚焦首个已装载对象，避免 3 连空卡片 */
watch(() => p.step, (s) => {
  if (s === 3 && classes.value.length && !classes.value.some(c => c.name === selectedName.value)) {
    pickClass(classes.value[0])
  }
})
watch(() => classes.value.length, (n) => {
  if (n && p.step === 3 && !selectedName.value) pickClass(classes.value[0])
})

/* ---------- Step3：约束 / 规则 / 事件 ---------- */
const constraintOpen = ref(false)
const ruleOpen = ref(false)
const validateResult = ref(null)
const ruleIntent = ref('')
const aiRuleBusy = ref(false)
const aiDeriveBusy = ref(false)
const editingRuleId = ref(0)
const editingConstraintId = ref(0)
const constraintMode = ref('wizard')
const ruleTests = reactive({})

const constraintForm = reactive({ name: '', ctype: 'Cardinality', expr: '', severity: 'Violation' })
const ruleForm = reactive({ rule_code: '', name: '', swrl: '', severity: 'P1' })

/* ---------- 属性关系校验（步骤 4）：数据规则 CRUD ---------- */
const dataRules = computed(() => rules.value.filter(r => (r.category || 'data') === 'data'))
const drOpen = ref(false)
const editingDrId = ref(0)
const drForm = reactive({ rule_code: '', name: '', natural: '', body: '', head: '',
  constrainedEntity: '', constrainedProps: '', priority: 'P1' })
function resetDrForm() {
  editingDrId.value = 0
  drForm.rule_code = ''; drForm.name = ''; drForm.natural = ''; drForm.body = ''; drForm.head = ''
  drForm.constrainedEntity = ''; drForm.constrainedProps = ''; drForm.priority = 'P1'
}
function openDataRuleForm(r) {
  if (!r) { resetDrForm(); drOpen.value = true; return }
  editingDrId.value = r.id
  const mp = ruleMap(r)
  const swrl = r.swrl || ''
  const idx = swrl.indexOf('->')
  drForm.rule_code = r.rule_code || ''
  drForm.name = r.name || ''
  drForm.natural = r.description || ''
  drForm.body = idx > 0 ? swrl.slice(0, idx).trim() : swrl
  drForm.head = idx > 0 ? swrl.slice(idx + 2).trim() : ''
  drForm.constrainedEntity = mp.constrainedEntity || ''
  drForm.constrainedProps = (mp.constrainedProps || []).join('、')
  drForm.priority = ruleLevel(r) || 'P1'
  drOpen.value = true
}
async function saveDataRule() {
  if (!drForm.name.trim()) return toast('请填写规则名称', 'warn')
  const body = drForm.body.trim()
  const head = drForm.head.trim()
  const natural = drForm.natural.trim()
  if (!body && !head && !natural) return toast('请填写前提 / 结论 / 自然语言描述至少一项', 'warn')
  const swrl = body && head ? `${body} -> ${head}` : (body || head || natural)
  const mapping = {}
  if (drForm.constrainedEntity.trim() || drForm.constrainedProps.trim()) {
    mapping.constrainedEntity = drForm.constrainedEntity.trim()
    mapping.constrainedProps = drForm.constrainedProps.split(/[、,;；]/).map(s => s.trim()).filter(Boolean)
  }
  busy.value = true
  try {
    const payload = {
      rule_code: drForm.rule_code, name: drForm.name, swrl,
      priority: drForm.priority, severity: drForm.priority, enabled: true,
      description: natural, category: 'data', rule_level: '',
      mapping_json: JSON.stringify(mapping)
    }
    if (editingDrId.value) await updateRule(editingDrId.value, payload)
    else await addRule(payload)
    drOpen.value = false
    resetDrForm()
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function removeDataRule(r) {
  if (!(await askConfirm(`删除数据规则 ${r.rule_code || r.id}（${r.name || ''}）？`, { title: '删除数据规则', okText: '删除' }))) return
  busy.value = true
  try { await deleteRule(r.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
/** 事件定义表单：依托对象 + 对象字段 + 生效时间字段描述事件，可映射多个图节点 */
const emptyNodeMap = () => ({ graphNode: '', entityName: '', props: [{ eventProp: '', entityProp: '' }] })
const emptyEventForm = () => ({
  id: 0, name: '', className: '', triggerType: '属性变更', timeSemantics: 'Instant',
  triggerProps: [], condExpr: '', timeField: '', description: '',
  nodeMaps: [emptyNodeMap()]
})
const eventForm = reactive(emptyEventForm())
/** 事件定义是可选项：明确跳过后不显示为未完成（按本体记住，刷新后仍生效） */
const EVENT_SKIP_KEY = 'onx_skip_event_step'
const readEventSkip = () => {
  try { return localStorage.getItem(`${EVENT_SKIP_KEY}:${oid.value}`) === '1' } catch (err) { return false }
}
const writeEventSkip = (on) => {
  try {
    if (on) localStorage.setItem(`${EVENT_SKIP_KEY}:${oid.value}`, '1')
    else localStorage.removeItem(`${EVENT_SKIP_KEY}:${oid.value}`)
  } catch (err) { /* 隐私模式下忽略 */ }
}
const eventSkipped = ref(readEventSkip())
watch(oid, () => { eventSkipped.value = readEventSkip() })
/** 当前对象可用于事件的字段（触发字段） */
const eventPropOptions = computed(() => (propsByClass.value[eventForm.className] || []).map(x => x.name))
/** 时间类字段：优先作为「生效时间字段」候选；对象没有显式时间字段时退回全部字段 */
const eventTimeOptions = computed(() => {
  const list = propsByClass.value[eventForm.className] || []
  const timeish = list.filter(x => /date|time|日期|时间|生效|截止|起始|开始|结束|出生|下单|创建|更新/
    .test(`${x.data_type || ''} ${x.name || ''}`))
  return (timeish.length ? timeish : list).map(x => x.name)
})
function eventPayload(e) {
  try {
    const x = JSON.parse((e && e.payload) || '{}')
    return x && typeof x === 'object' ? x : {}
  } catch (err) { return {} }
}
function eventPropNames(e) {
  try {
    const a = JSON.parse(e.trigger_props || '[]')
    return Array.isArray(a) ? a : []
  } catch (err) { return [] }
}
/** 事件属性 ⇄ 实体属性 的映射对（旧版单节点结构） */
function eventPropMap(e) {
  try {
    const a = JSON.parse(e.prop_map || '[]')
    if (!Array.isArray(a)) return []
    return a.filter(x => x && (x.eventProp || x.entityProp))
      .map(x => ({ eventProp: x.eventProp || '', entityProp: x.entityProp || '' }))
  } catch (err) { return [] }
}
/** 事件的图节点映射：优先 node_map，旧数据退回 graph_node + prop_map */
function eventNodeMaps(e) {
  try {
    const a = JSON.parse((e && e.node_map) || '[]')
    if (Array.isArray(a) && a.length) {
      return a.filter(x => x && typeof x === 'object').map(x => ({
        graphNode: x.graphNode || '',
        entityName: x.entityName || '',
        props: (Array.isArray(x.props) ? x.props : [])
          .filter(p => p && (p.eventProp || p.entityProp))
          .map(p => ({ eventProp: p.eventProp || '', entityProp: p.entityProp || '' }))
      }))
    }
  } catch (err) { /* 旧结构 */ }
  if (e && (e.graph_node || eventPropMap(e).length)) {
    return [{ graphNode: e.graph_node || '', entityName: e.entity_name || e.class_name || '', props: eventPropMap(e) }]
  }
  return []
}
/** 单个图节点是否完成映射：绑了图节点与实体，且至少一组属性两边都填 */
function eventNodeMapped(nm) {
  if (!(nm && nm.graphNode && nm.entityName)) return false
  return (nm.props || []).some(x => x.eventProp && x.entityProp)
}
/** 事件是否至少完成一个图节点的双向映射 */
function eventMapped(e) {
  return eventNodeMaps(e).some(eventNodeMapped)
}
function mappedNodeCount(e) {
  return eventNodeMaps(e).filter(eventNodeMapped).length
}
/** 事件卡片上的图节点描述 */
function eventNodeLabel(e) {
  const ns = eventNodeMaps(e)
  if (!ns.length) return '未绑定'
  return ns.map(n => n.graphNode + (n.entityName ? `（${n.entityName}）` : '')).join('、')
}
/** 可绑定的物理图节点（来自已绑定映射） */
const mapNodeOptions = computed(() => [...new Set(
  mappings.value.filter(m => m.kind === 'node' && m.physical_type).map(m => m.physical_type)
)])
const eventPropSuggest = computed(() => ((propsByClass.value[eventForm.className] || []).map(p => p.name)))
function entityPropSuggestOf(nm) {
  return (propsByClass.value[(nm && nm.entityName) || ''] || []).map(p => p.name)
}
function addNodeMap() {
  eventForm.nodeMaps.push(emptyNodeMap())
}
function removeNodeMap(i) {
  if (eventForm.nodeMaps.length <= 1) return
  eventForm.nodeMaps.splice(i, 1)
}
function addNodeProp(ni) {
  const nm = eventForm.nodeMaps[ni]
  if (nm) nm.props.push({ eventProp: '', entityProp: '' })
}
function removeNodeProp(ni, i) {
  const nm = eventForm.nodeMaps[ni]
  if (!nm) return
  nm.props.splice(i, 1)
  if (!nm.props.length) nm.props.push({ eventProp: '', entityProp: '' })
}
function toggleEventProp(pn) {
  const i = eventForm.triggerProps.indexOf(pn)
  if (i >= 0) eventForm.triggerProps.splice(i, 1)
  else eventForm.triggerProps.push(pn)
}
function openEventForm(keepObject = false) {
  const className = keepObject ? eventForm.className : ''
  Object.assign(eventForm, emptyEventForm(), { className })
}
function editEvent(e) {
  const ns = eventNodeMaps(e)
  Object.assign(eventForm, {
    id: e.id, name: e.name || '', className: e.class_name || '',
    triggerType: e.trigger_type || '属性变更', timeSemantics: e.time_semantics || 'Instant',
    triggerProps: eventPropNames(e), condExpr: e.cond_expr || '',
    timeField: e.time_field || '', description: e.description || '',
    nodeMaps: ns.length
      ? ns.map(n => ({
        graphNode: n.graphNode, entityName: n.entityName,
        props: n.props.length ? n.props : [{ eventProp: '', entityProp: '' }]
      }))
      : [emptyNodeMap()]
  })
}
function skipEvents() {
  eventSkipped.value = true
  writeEventSkip(true)
  emit('step', 6)
}
const wiz = reactive({ object: '', target: '', op: 'minExclusive', value: '0', other: '' })

const wizTargets = computed(() => {
  const o = wiz.object
  if (!o) return []
  return [
    ...(propsByClass.value[o] || []).map(x => x.name),
    ...rels.value.filter(r => r.subj_class === o).map(r => r.name)
  ]
})

const wizExpr = computed(() => {
  const o = wiz.object || 'ClassName'
  const t = wiz.target || 'field'
  if (wiz.op === 'minCount') return `${o}.${t} minCount ${wiz.value || 1}`
  if (wiz.op === 'notEmpty') return `${o}.${t} minCount 1`
  if (wiz.op === 'disjoint') return `DisjointClasses(${o}, ${wiz.other || 'OtherClass'})`
  if (wiz.op === 'implies') return `${o}.${t} implies ${o}.${wiz.other || 'otherField'}`
  return `${o}.${t} ${wiz.op} ${wiz.value || 0}`
})

let wizAutoName = ''
watch(wizExpr, (v) => {
  if (constraintMode.value !== 'wizard') return
  constraintForm.expr = v
  const auto = wiz.op === 'disjoint'
    ? `${wiz.object || '对象'} 分类互斥`
    : `${wiz.object || '对象'}.${wiz.target || '字段'} ${wiz.op}`
  if (!constraintForm.name || constraintForm.name === wizAutoName) {
    constraintForm.name = auto
  }
  wizAutoName = auto
})
watch(() => wiz.op, (op) => {
  constraintForm.ctype = op === 'disjoint' ? 'Disjoint'
    : (op === 'implies' ? 'Dependency'
      : (op === 'minCount' || op === 'notEmpty' ? 'Cardinality' : 'Value Range'))
})

const constraintTemplates = [
  { label: '必填/数量限制', ctype: 'Cardinality', name: '必填数量约束', expr: 'ClassName.relation minCount 1' },
  { label: '数值/枚举范围', ctype: 'Value Range', name: '取值范围约束', expr: 'ClassName.field minExclusive 0' },
  { label: '分类互斥', ctype: 'Disjoint', name: '分类互斥约束', expr: 'DisjointClasses(ClassA, ClassB)' },
  { label: '属性依赖', ctype: 'Dependency', name: '属性依赖约束', expr: 'ClassA.fieldA implies ClassA.fieldB' }
]

function useConstraintTemplate(t) {
  constraintForm.ctype = t.ctype
  constraintForm.name = t.name
  constraintForm.expr = t.expr
}
function resetConstraintForm() {
  editingConstraintId.value = 0
  constraintForm.name = ''
  constraintForm.expr = ''
  wiz.object = ''; wiz.target = ''; wiz.other = ''; wiz.value = '0'
}
function editConstraint(c) {
  editingConstraintId.value = c.id
  constraintForm.name = c.name
  constraintForm.ctype = c.ctype
  constraintForm.expr = c.expr
  constraintForm.severity = c.severity
  constraintMode.value = 'source'
  constraintOpen.value = true
}

async function saveConstraint() {
  if (!constraintForm.name || !constraintForm.expr) return toast('请填写名称与表达式', 'warn')
  busy.value = true
  try {
    if (editingConstraintId.value) await updateConstraint(editingConstraintId.value, { ...constraintForm })
    else await addConstraint({ ...constraintForm })
    resetConstraintForm()
    constraintOpen.value = false
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function saveWizardConstraint() {
  if (!wiz.object) return toast('请选择业务对象', 'warn')
  constraintForm.expr = wizExpr.value
  if (!constraintForm.name) constraintForm.name = `${wiz.object} 约束`
  await saveConstraint()
}
async function removeConstraint(c) {
  busy.value = true
  try { await deleteConstraint(c.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function runValidate() {
  busy.value = true
  try { validateResult.value = await validateConstraints() }
  catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

function openRuleForm() {
  if (ruleOpen.value && editingRuleId.value) {
    editingRuleId.value = 0
    ruleForm.rule_code = ''; ruleForm.name = ''; ruleForm.swrl = ''
  }
  ruleOpen.value = !ruleOpen.value
}
/** 规则级别以 priority 为准（severity 列仅作历史数据兜底），并兼容早期把 0/1/2 写成整数的情况 */
function ruleLevel(r) {
  const v = String((r && (r.priority || r.severity)) || 'P1').trim().toUpperCase()
  const legacy = { '0': 'P0', '1': 'P1', '2': 'P2' }
  return legacy[v] || (['P0', 'P1', 'P2'].includes(v) ? v : 'P1')
}

function editRule(r) {
  editingRuleId.value = r.id
  ruleForm.rule_code = r.rule_code || ''
  ruleForm.name = r.name || ''
  ruleForm.swrl = r.swrl || ''
  ruleForm.severity = ruleLevel(r)
  ruleOpen.value = true
}

async function saveRule() {
  if (!ruleForm.name || !ruleForm.swrl) return toast('请填写规则名称与表达式', 'warn')
  busy.value = true
  try {
    const body = {
      rule_code: ruleForm.rule_code,
      name: ruleForm.name,
      swrl: ruleForm.swrl,
      severity: ruleForm.severity,
      priority: ruleForm.severity,
      enabled: true
    }
    if (editingRuleId.value) await updateRule(editingRuleId.value, body)
    else await addRule(body)
    editingRuleId.value = 0
    ruleForm.rule_code = ''; ruleForm.name = ''; ruleForm.swrl = ''
    ruleOpen.value = false
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function runRuleTest(r) {
  try {
    const res = await testRule(r.id)
    ruleTests[r.id] = {
      ok: res.ok !== false && !(res.errors || []).length,
      hits: res.hits || res.matched || 0,
      message: res.message || res.summary || `试跑完成：命中 ${res.hits || 0} 条`
    }
  } catch (e) {
    ruleTests[r.id] = { ok: false, message: e.message || '试跑失败' }
  }
}

async function aiDraftRule() {
  if (!ruleIntent.value.trim()) return toast('先描述一条规则', 'warn')
  aiRuleBusy.value = true
  try {
    const r = await aiCommand(ruleIntent.value)
    if (r && r.params && (r.params.swrl || r.params.name)) {
      ruleForm.name = r.params.name || r.preview || ''
      ruleForm.swrl = r.params.swrl || ''
      ruleOpen.value = true
      toast('已生成规则草稿，请复核后保存')
    } else {
      toast(r.preview || r.command || '未能识别为规则，请换一种说法', 'warn')
    }
  } catch (e) { toast(e.message, 'err') } finally { aiRuleBusy.value = false }
}

async function aiDeriveRules() {
  aiDeriveBusy.value = true
  try {
    const text = `基于已装载的 ${classes.value.length} 个业务对象、${props.value.length} 个字段与 ${rels.value.length} 条关系，` +
      '推导必要的防呆约束、自动推导规则与触发事件。对象：' + classes.value.map(c => c.name).join('、')
    const bp = await aiBlueprint(oid.value, { industry: activeOnto.value?.name || '', text, mode: 'incremental', scopes: ['constraints', 'rules', 'event_defs'] })
    const sec = (bp && bp.sections) || {}
    const selected = {}
    ;['constraints', 'rules', 'event_defs'].forEach(k => {
      if ((sec[k] || []).length) selected[k] = sec[k].map(x => x.id)
    })
    if (!Object.keys(selected).length) return toast('模型未推导出可用规则，请补充对象与关系', 'warn')
    await aiAssemble(oid.value, {
      blueprint: bp, strategy: 'merge', stages: [], selected,
      commit_before: true, note: 'AI 从已装载对象推导约束与规则'
    })
    await loadBundle(oid.value)
    toast('已推导并装载约束/规则/事件，请复核')
  } catch (e) {
    toast(e.message, 'err')
  } finally {
    aiDeriveBusy.value = false
  }
}

async function toggleRule(r) {
  try { await updateRule(r.id, { ...r, enabled: !r.enabled }) }
  catch (e) { toast(e.message, 'err') }
}
async function removeRule(r) {
  busy.value = true
  try { await deleteRule(r.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function saveEventDef() {
  if (!eventForm.name) return toast('请填写事件名称', 'warn')
  if (eventForm.className && eventPropOptions.value.length && !eventForm.triggerProps.length) {
    return toast('请至少勾选一个涉及属性', 'warn')
  }
  const nodes = eventForm.nodeMaps
    .map(nm => ({
      graphNode: (nm.graphNode || '').trim(),
      entityName: (nm.entityName || '').trim(),
      props: (nm.props || [])
        .filter(r => r.eventProp || r.entityProp)
        .map(r => ({ eventProp: (r.eventProp || '').trim(), entityProp: (r.entityProp || '').trim() }))
    }))
    .filter(nm => nm.graphNode || nm.entityName || nm.props.length)
  for (const nm of nodes) {
    if (!nm.graphNode) return toast('已填写实体或属性映射，请补充对应的图节点', 'warn')
    if (!nm.entityName) return toast(`图节点「${nm.graphNode}」请选择对应实体`, 'warn')
    if (!nm.props.some(r => r.eventProp && r.entityProp)) {
      return toast(`图节点「${nm.graphNode}」请至少填写一组「事件属性 ⇄ 实体属性」对应关系`, 'warn')
    }
  }
  const first = nodes[0] || { graphNode: '', entityName: '', props: [] }
  busy.value = true
  try {
    const body = {
      name: eventForm.name,
      className: eventForm.className,
      triggerType: eventForm.triggerType,
      timeSemantics: eventForm.timeSemantics,
      triggerProps: JSON.stringify(eventForm.triggerProps),
      condExpr: eventForm.condExpr,
      timeField: eventForm.timeField,
      description: eventForm.description,
      graphNode: first.graphNode || '',
      entityName: first.entityName || '',
      propMap: JSON.stringify(first.props || []),
      nodeMap: JSON.stringify(nodes)
    }
    if (eventForm.id) await updateEventDef(eventForm.id, body)
    else await addEventDef(body)
    openEventForm()
    eventSkipped.value = false
    writeEventSkip(false)
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function removeEventDef(e) {
  busy.value = true
  try {
    await deleteEventDef(e.id)
    if (eventForm.id === e.id) openEventForm()
  } catch (err) { toast(err.message, 'err') } finally { busy.value = false }
}

/* ---------- Step4：映射 / 体检 / 版本 ---------- */
const mapOpen = ref(false)
const mapForm = reactive({ ontoType: '', physicalType: '', kind: 'node' })
const checkBusy = ref(false)
const owl = ref(null)
const foundry = ref(null)
const diffData = ref(null)
const pendingBusy = ref(false)

function slugOf(s) {
  return String(s || '').replace(/[^\w\u4e00-\u9fff]+/g, '_').replace(/^_+|_+$/g, '').toLowerCase() || 'node'
}

const pendingMaps = computed(() => {
  const mapped = new Set(mappings.value.map(m => `${m.kind}:${m.onto_type}`))
  const out = []
  classes.value.forEach(c => {
    if (!mapped.has('node:' + c.name)) out.push({ kind: 'node', ontoType: c.name, suggested: slugOf(c.name) })
  })
  rels.value.forEach(r => {
    if (!mapped.has('edge:' + r.name)) out.push({ kind: 'edge', ontoType: r.name, suggested: slugOf(r.name) })
  })
  return out
})

async function bindPending(item) {
  pendingBusy.value = true
  try { await addMapping({ ontoType: item.ontoType, kind: item.kind, physicalType: item.suggested }) }
  catch (e) { toast(e.message, 'err') } finally { pendingBusy.value = false }
}
async function autoMatchMappings() {
  pendingBusy.value = true
  let n = 0
  try {
    for (const item of pendingMaps.value.slice(0, 8)) {
      try { await addMappingQuiet({ ontoType: item.ontoType, kind: item.kind, physicalType: item.suggested }); n += 1 }
      catch { /* 单条失败不阻断 */ }
    }
    if (n) await loadBundle(oid.value)
    toast(n ? `已自动匹配并绑定 ${n} 项映射` : '没有可自动绑定的要素', n ? 'ok' : 'warn')
  } finally {
    pendingBusy.value = false
  }
}

function issueStep(issue) {
  const m = String((issue && issue.message) || issue || '')
  if (/映射|物理/.test(m)) return 5
  if (/规则|约束|校验|SHACL|SWRL/.test(m)) return 6
  if (/字段|属性|关系|状态/.test(m)) return 3
  return 2
}

/** 体检问题定位：先跳到对应步骤，若能识别到具体规则则直接打开编辑弹层 */
function fixIssue(issue) {
  emit('step', issueStep(issue))
  const m = String((issue && issue.message) || issue || '')
  const code = (m.match(/\bR\d+\b/) || [])[0]
  if (!code) return
  const r = rules.value.find(x => String(x.rule_code || '').toUpperCase() === code.toUpperCase())
  if (r) editRule(r)
}

const diffRows = computed(() => {
  const d = diffData.value
  if (!d) return []
  if (Array.isArray(d.diff)) {
    return d.diff.map(s => {
      const m = String(s).match(/^([+~-])\s*(\S+)\s+(.*)$/)
      if (!m) return { section: '变更', op: 'mod', name: String(s) }
      return { section: m[2], op: m[1] === '+' ? 'add' : (m[1] === '-' ? 'del' : 'mod'), name: m[3] }
    })
  }
  const out = []
  const push = (section, arr) => (arr || []).forEach(x => out.push({ section, op: x.op || x.change || 'mod', name: x.name || x.onto_type || '' }))
  if (Array.isArray(d)) {
    d.forEach(x => out.push({ section: x.section || x.type || '—', op: x.op || 'mod', name: x.name || x.item || '' }))
    return out
  }
  push('对象', d.classes)
  push('关系', d.rels)
  push('映射', d.mappings)
  return out
})

async function saveMapping() {
  if (!mapForm.ontoType || !mapForm.physicalType) return toast('请选择本体要素并填写物理标签', 'warn')
  busy.value = true
  try {
    await addMapping({ ...mapForm })
    mapForm.physicalType = ''
  } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function removeMapping(m) {
  busy.value = true
  try { await deleteMapping(m.id) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}

async function runChecks() {
  checkBusy.value = true
  try {
    const [o, f] = await Promise.all([
      owlCheck(oid.value).catch(() => null),
      foundryCheck(oid.value).catch(() => null)
    ])
    owl.value = o
    foundry.value = f
    checkIssues.value = await consistencyCheck(oid.value)
    toast('体检完成')
  } catch (e) { toast(e.message, 'err') } finally { checkBusy.value = false }
}

async function doPublish() {
  if (!(await askConfirm('确认发布当前建模状态到生产环境？将覆盖唯一的已发布版本，不保留版本号。', { title: '发布到生产环境', okText: '确认发布' }))) return
  busy.value = true
  try { await releaseVersion(0) } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
}
async function doDiff(v) {
  try { diffData.value = await diffVersion(v.id) }
  catch (e) { toast(e.message, 'err') }
}

/* 切换本体时重置局部选择 */
watch(oid, () => {
  newClass()
  validateResult.value = null
  owl.value = null
  foundry.value = null
  diffData.value = null
  blueprint.value = null
})

onBeforeUnmount(() => { if (bpTimer) clearInterval(bpTimer) })
</script>
