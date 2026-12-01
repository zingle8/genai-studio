/* 本体工作台 — 按本体组成要素完整重设计
   经典组成（Wikipedia / 百度百科 / OWL 2）：个体、类、属性、关系、函数术语、约束、规则、公理、事件
   工程扩展：时间（时序 / 4D 本体）、版本号（版本控制与发布管道）
   界面 = 左栏模块导航 + 元素列表｜中栏流程阶段条 + 模块工作区｜右栏检查器 + 推理控制台
   参考：Protégé / WebProtégé（类描述与推理）、WebVOWL（图形过滤器）、SHACL（约束）、SWRL（规则）、
         METHONTOLOGY（建模流程）、Git+OWL diff（版本管道）、Palantir Ontology（动作与实时建模） */
(function () {
  'use strict';
  var W = window.UIWB, esc = W.esc;

  var STYLE = '<style>' +
    '.onto-wrap{height:100%;display:flex;flex-direction:column;min-height:0}' +
    '.onto-flow{display:flex;align-items:center;gap:3px;padding:7px 11px;background:#fff;' +
      'border-bottom:1px solid var(--line2);flex:0 0 auto;overflow-x:auto;white-space:nowrap}' +
    '.onto-step{display:inline-flex;align-items:center;gap:5px;border:1px solid transparent;' +
      'border-radius:6px;padding:4px 8px;font-size:10.5px;color:var(--muted);cursor:pointer;background:transparent}' +
    '.onto-step:hover{background:#fff7f0;color:#c2410c}' +
    '.onto-step.on{background:#fff0e4;border-color:#f6cfb2;color:#c2410c;font-weight:700}' +
    '.onto-step .sn{width:15px;height:15px;border-radius:50%;background:#f1f4f9;color:#8b98ab;' +
      'display:grid;place-items:center;font-size:9px;font-weight:700;flex:0 0 15px}' +
    '.onto-step.on .sn{background:#ea580c;color:#fff}' +
    '.onto-step.done .sn{background:#fff0e4;color:#c2410c}' +
    '.onto-arrow{color:#cbd5e3;font-size:11px}' +
    '.onto-mod{display:flex;align-items:center;gap:8px;padding:7px 10px;border-radius:6px;' +
      'cursor:pointer;font-size:12px;color:var(--text);border:1px solid transparent;margin-bottom:2px}' +
    '.onto-mod:hover{background:#f8fafc}' +
    '.onto-mod.on{background:#fff0e4;border-color:#f6cfb2;color:#c2410c;font-weight:700;box-shadow:inset 3px 0 0 #ea580c}' +
    '.onto-mod .mi{width:20px;height:20px;border-radius:5px;display:grid;place-items:center;' +
      'font-size:10px;font-weight:700;background:#f1f4f9;color:#8b98ab;flex:0 0 20px}' +
    '.onto-mod.on .mi{background:#ea580c;color:#fff}' +
    '.onto-mod .mn{margin-left:auto;font-size:10px;color:var(--faint);font-variant-numeric:tabular-nums}' +
    '.onto-sub{padding:4px 8px 10px}' +
    '.onto-viewer{width:100%;height:100%;display:block}' +
    '.onto-vc{cursor:pointer}.onto-vc circle{stroke:#fff;stroke-width:2.5;transition:.15s}' +
    '.onto-vc:hover circle{stroke:#ea580c;stroke-width:3.5}' +
    '.onto-vc.sel circle{stroke:#9a3412;stroke-width:3.8}' +
    '.onto-vc text{font-size:11px;fill:#fff;font-weight:600;text-anchor:middle;pointer-events:none}' +
    '.onto-vc .sub{font-size:9px;fill:#fff;opacity:.82;font-weight:400}' +
    '.onto-dt rect{fill:#eef4e0;stroke:#7fa650;stroke-width:1.4}' +
    '.onto-dt text{font-size:10px;fill:#405a25;text-anchor:middle}' +
    '.onto-op{stroke:#2b65cc;stroke-width:1.7;fill:none}' +
    '.onto-dp{stroke:#6b7f3a;stroke-width:1.5;fill:none;stroke-dasharray:5 3}' +
    '.onto-sc{stroke:#8b95a7;stroke-width:1.4;fill:none;stroke-dasharray:4 3}' +
    '.onto-plabel{font-size:10px;fill:#2b65cc;paint-order:stroke;stroke:#fff;stroke-width:3px;text-anchor:middle;pointer-events:none}' +
    '.onto-dlabel{font-size:9.5px;fill:#5f7a32;paint-order:stroke;stroke:#fff;stroke-width:3px;text-anchor:middle;pointer-events:none}' +
    '.onto-axiom{display:flex;gap:8px;align-items:flex-start;padding:6px 0;border-bottom:1px dashed var(--line2);font-size:11.5px}' +
    '.onto-axiom:last-child{border-bottom:0}' +
    '.onto-axiom .tag{width:106px;flex:0 0 106px;color:var(--muted);font-size:10.5px}' +
    '.onto-dl{background:#fffaf4;border:1px solid #f2dcbf;border-radius:7px;padding:9px 11px;' +
      'font-family:ui-monospace,Menlo,monospace;font-size:11.5px;color:#8a4b12;line-height:1.7;white-space:pre-wrap}' +
    '.onto-inferred{background:#f8f4ff;border:1px solid #e2d7f7;border-radius:6px;padding:7px 9px;font-size:11px;color:#6b46b5;margin-top:6px}' +
    '.onto-filter-row{display:flex;align-items:center;justify-content:space-between;padding:5px 0;font-size:11.5px}' +
    '.onto-log{font-family:ui-monospace,Menlo,monospace;font-size:10px;line-height:1.7;color:#52627a;' +
      'max-height:130px;overflow-y:auto;background:#fafbfd;border:1px solid var(--line);border-radius:6px;padding:7px 8px}' +
    '.onto-log .ok{color:#0f8a5f}.onto-log .inf{color:#7c3aed}.onto-log .warn{color:#c2410c}' +
    '.onto-rule{border:1px solid var(--line);border-radius:7px;background:#fff;margin-bottom:8px;padding:9px 11px}' +
    '.onto-rule.on{border-color:#f6cfb2;background:#fffdfb}' +
    '.onto-rule .rh{display:flex;align-items:center;gap:7px;font-size:11.5px}' +
    '.onto-rule .rx{font-family:ui-monospace,Menlo,monospace;font-size:10.5px;line-height:1.65;' +
      'color:#7c4a1d;background:#fffaf4;border-radius:5px;padding:6px 8px;margin-top:7px;white-space:pre-wrap;word-break:break-all}' +
    '.onto-rule .nl{font-size:11.5px;color:#3a4861;margin-top:6px;line-height:1.6}' +
    '.onto-event{display:flex;gap:9px;padding:8px 0;border-bottom:1px dashed var(--line2);cursor:pointer;font-size:11.5px}' +
    '.onto-event:hover{background:#fffaf6}' +
    '.onto-event .et{width:78px;flex:0 0 78px;color:var(--faint);font-size:10.5px;font-variant-numeric:tabular-nums}' +
    '.onto-event .ed{flex:1;min-width:0}.onto-event .ed b{display:block;color:var(--text)}' +
    '.onto-event .ed span{color:var(--muted);font-size:10.5px}' +
    '.onto-taxis{position:relative;height:74px;margin:12px 0 6px;border:1px solid var(--line);border-radius:7px;background:#fbfcff}' +
    '.onto-taxis .axis{position:absolute;left:12px;right:12px;top:37px;height:1px;background:#dfe6f0}' +
    '.onto-taxis .tk{position:absolute;top:31px;width:9px;height:9px;border-radius:50%;background:#ea580c;' +
      'border:2px solid #fff;box-shadow:0 0 0 1px #ea580c;cursor:pointer}' +
    '.onto-taxis .tk span{position:absolute;top:11px;left:50%;transform:translateX(-50%);white-space:nowrap;' +
      'font-size:9.5px;color:var(--muted)}' +
    '.onto-taxis .span{position:absolute;top:15px;height:14px;border-radius:4px;background:#ffeddc;' +
      'border:1px solid #f6cfb2;font-size:9px;color:#9a3412;display:flex;align-items:center;padding:0 6px;white-space:nowrap}' +
    '.onto-ver{display:flex;gap:10px;padding:9px 10px;border:1px solid var(--line);border-radius:7px;' +
      'background:#fff;margin-bottom:8px;cursor:pointer}' +
    '.onto-ver:hover{border-color:#f6cfb2;background:#fffdfb}' +
    '.onto-ver.cur{border-color:#ea580c;box-shadow:0 0 0 2px #fff0e4}' +
    '.onto-ver .vb{width:38px;height:38px;border-radius:8px;background:#fff0e4;color:#c2410c;' +
      'display:grid;place-items:center;font-size:11px;font-weight:700;flex:0 0 38px}' +
    '.onto-ver .vd{flex:1;min-width:0}.onto-ver .vd b{font-size:12px}' +
    '.onto-ver .vd div{font-size:10.5px;color:var(--muted);margin-top:2px;line-height:1.5}' +
    '.onto-pipe{display:flex;align-items:center;gap:5px;flex-wrap:wrap;font-size:10.5px}' +
    '.onto-pipe .pn{border:1px solid var(--line);border-radius:5px;background:#fff;padding:4px 7px;color:var(--muted)}' +
    '.onto-pipe .pn.done{border-color:#f6cfb2;background:#fff7f0;color:#c2410c;font-weight:700}' +
    '.onto-pipe .pa{color:#cbd5e3}' +
    '.onto-cov{display:flex;align-items:center;gap:7px;font-size:10.5px;padding:3px 0}' +
    '.onto-cov .nm{width:64px;flex:0 0 64px;color:var(--muted)}' +
    '.onto-cov .tr{flex:1;height:6px;border-radius:4px;background:#f1f4f9;overflow:hidden}' +
    '.onto-cov .tr i{display:block;height:100%;border-radius:4px;background:#ea580c}' +
    '.onto-cov .vl{width:28px;text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}' +
    '.onto-hint{font-size:10.5px;color:var(--faint);line-height:1.6}' +
    '.onto-kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;margin-bottom:10px}' +
    '.onto-kpi div{border:1px solid var(--line);border-radius:7px;background:#fff;padding:7px 9px}' +
    '.onto-kpi b{display:block;font-size:16px;line-height:1.25;font-variant-numeric:tabular-nums}' +
    '.onto-kpi span{font-size:10px;color:var(--muted)}' +
    '</style>';

  /* ===== 经典组成要素 + 工程扩展 ===== */
  var MODULES = [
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
    { key: 'versions', n: '11', name: '版本 Versions', group: '扩展' }
  ];
  var PROCESS = [
    ['领域分析', '术语 / 关系抽取 · 复用上层本体'],
    ['概念建模', '定类 · 层级 · 属性 · 约束'],
    ['形式化实现', 'OWL 2 / TTL 序列化'],
    ['规则与函数', '自然语言 → SWRL / API 函数'],
    ['推理验证', '一致性 · 分类 · 实例检测'],
    ['版本发布', 'diff · 测试环境 · 回滚'],
    ['系统集成', '实例同步 · Agent / KG 对接']
  ];

  var TREE = [
    { id: 'Thing', name: 'owl:Thing', parent: null },
    { id: 'Person', name: 'Person 人', parent: 'Thing' },
    { id: 'Customer', name: 'Customer 客户', parent: 'Person' },
    { id: 'Practitioner', name: 'Practitioner 服务者', parent: 'Person' },
    { id: 'Service', name: 'Service 服务', parent: 'Thing' },
    { id: 'Consultation', name: 'Consultation 付费咨询', parent: 'Service' },
    { id: 'Course', name: 'Course 付费课程', parent: 'Service' },
    { id: 'Exclusive', name: 'ExclusiveService 专属服务', parent: 'Service' },
    { id: 'Product', name: 'Product 产品', parent: 'Thing' },
    { id: 'HerbalPack', name: 'HerbalPack 药浴包', parent: 'Product' },
    { id: 'Assessment', name: 'Assessment 评估', parent: 'Thing' },
    { id: 'Document', name: 'Document 文档', parent: 'Thing' },
    { id: 'Rule', name: 'Rule 分层规则', parent: 'Thing' },
    { id: 'Event', name: 'Event 事件', parent: 'Thing' },
    { id: 'TemporalEntity', name: 'TemporalEntity 时间实体', parent: 'Thing' }
  ];
  var INFERRED = [
    { id: 'Contraindicated', name: 'ContraindicatedCustomer', parent: 'Customer' },
    { id: 'FootBathPack', name: 'FootBathPack', parent: 'HerbalPack' },
    { id: 'NightService', name: 'NightService', parent: 'Service' }
  ];
  var CLASS_DESC = {
    Customer: { sub: 'Person ⊓ ∃hasAssessment.Assessment', eq: '—', disjoint: 'Practitioner', ann: '由问卷填写者实例化；不含医疗诊断属性' },
    Service: { sub: 'owl:Thing', eq: '—', disjoint: 'Product ⊔ Assessment ⊔ Document', ann: '服务目录顶层类，四档分层结果由此派生' },
    Assessment: { sub: 'owl:Thing', eq: 'LifestyleEvaluation', disjoint: 'Service ⊔ Product', ann: '生活方式评估，非诊疗行为' },
    HerbalPack: { sub: 'Product ⊓ ∃hasIngredient.xsd:string', eq: '—', disjoint: 'Service', ann: '泡脚 / 泡澡药浴包，需标注成分与使用注意' },
    Event: { sub: 'owl:Thing', eq: '—', disjoint: 'TemporalEntity', ann: '属性或关系的变化；由事件本体描述其触发与影响' }
  };

  /* VOWL 图形数据（WebVOWL 符号规范） */
  var VC = [
    { id: 'Person', name: 'Person', sub: '人', x: 130, y: 88 },
    { id: 'Customer', name: 'Customer', sub: '客户', x: 130, y: 250 },
    { id: 'Service', name: 'Service', sub: '服务', x: 398, y: 88 },
    { id: 'Consultation', name: 'Consultation', sub: '付费咨询', x: 398, y: 250 },
    { id: 'HerbalPack', name: 'HerbalPack', sub: '药浴包', x: 640, y: 165 },
    { id: 'Assessment', name: 'Assessment', sub: '评估', x: 263, y: 165 },
    { id: 'Document', name: 'Document', sub: '文档', x: 540, y: 300 },
    { id: 'Rule', name: 'Rule', sub: '分层规则', x: 640, y: 58 }
  ];
  var DT = [
    { id: 'xsd:string', x: 88, y: 330 }, { id: 'xsd:date', x: 265, y: 330 }, { id: 'xsd:integer', x: 540, y: 38 }
  ];
  var VOP = [
    { a: 'Person', b: 'Assessment', l: 'hasAssessment' },
    { a: 'Assessment', b: 'Service', l: 'recommends' },
    { a: 'Person', b: 'HerbalPack', l: 'purchases' },
    { a: 'Service', b: 'Document', l: 'cites' },
    { a: 'Service', b: 'Rule', l: 'governedBy' }
  ];
  var VDP = [
    { a: 'Person', b: 'xsd:string', l: 'name' },
    { a: 'Assessment', b: 'xsd:integer', l: 'score' },
    { a: 'Document', b: 'xsd:date', l: 'updatedAt' }
  ];
  var VSC = [{ a: 'Customer', b: 'Person' }, { a: 'Consultation', b: 'Service' }];

  /* 属性（对象属性 + 数据属性） */
  var OBJ_PROPS = [
    { name: 'hasAssessment', domain: 'Person', range: 'Assessment', feat: 'functional', ci: 1, n: '一人一份当前评估' },
    { name: 'recommends', domain: 'Assessment', range: 'Service', feat: 'transitive', ci: 2, n: '分层结果 → 服务' },
    { name: 'purchases', domain: 'Person', range: 'HerbalPack', feat: '—', ci: 0, n: '购买记录' },
    { name: 'cites', domain: 'Service', range: 'Document', feat: '—', ci: 1, n: '服务引用文档' },
    { name: 'governedBy', domain: 'Service', range: 'Rule', feat: 'functional', ci: 1, n: '服务受分层规则约束' },
    { name: 'hasTarget', domain: 'Service', range: 'Person', feat: 'inverse:targetedBy', ci: 0, n: '服务对象' },
    { name: 'precedes', domain: 'Event', range: 'Event', feat: 'transitive', ci: 0, n: '事件先后（时序本体）' }
  ];
  var DATA_PROPS = [
    { name: 'name', domain: 'Person', range: 'xsd:string', feat: 'functional', ci: 1, n: '姓名' },
    { name: 'birthDate', domain: 'Person', range: 'xsd:date', feat: '—', ci: 0, n: '出生年月' },
    { name: 'score', domain: 'Assessment', range: 'xsd:integer', feat: '—', ci: 0, n: '评估得分' },
    { name: 'durationMin', domain: 'Service', range: 'xsd:integer', feat: '—', ci: 0, n: '服务时长（分钟）' },
    { name: 'validFrom', domain: 'Rule', range: 'xsd:dateTime', feat: 'functional', ci: 1, n: '规则生效时间' },
    { name: 'updatedAt', domain: 'Document', range: 'xsd:date', feat: '—', ci: 0, n: '文档更新时间' }
  ];

  /* 关系（关系本身可携带属性） */
  var RELATIONS = [
    { name: 'hasAssessment', kind: '对象属性', dir: 'Person → Assessment', attrs: 'since:dateTime · confidence:decimal', feat: 'functional · non-reflexive' },
    { name: 'recommends', kind: '对象属性', dir: 'Assessment → Service', attrs: 'rank:integer · rationale:string', feat: 'transitive' },
    { name: 'governedBy', kind: '对象属性', dir: 'Service → Rule', attrs: 'effectiveFrom:dateTime', feat: 'functional' },
    { name: 'precedes', kind: '时序关系', dir: 'Event → Event', attrs: 'gapMinutes:integer', feat: 'transitive · asymmetric' },
    { name: 'overlaps', kind: '时序关系', dir: 'Interval → Interval', attrs: '—', feat: 'symmetric（Allen 区间）' },
    { name: 'isSubCapabilityOf', kind: '对象属性', dir: 'Capability → Capability', attrs: 'depth:integer', feat: 'transitive（分解 ≠ 分类）' }
  ];

  /* 函数术语：由关系构成的复杂结构 / 可调用外部函数 */
  var FUNCTIONS = [
    { name: 'tierOf', expr: 'tierOf(a: Assessment) → {none|course|consult|exclusive}', kind: 'OWL 函数术语', note: '依据 score + 专项标记计算分层档位' },
    { name: 'hasRelative', expr: 'hasRelative ≡ hasParent ⊕ hasSibling', kind: '复合关系', note: '关系复合运算构成的新术语，可替代个体项' },
    { name: 'isEligible', expr: 'isEligible(p: Person, s: Service) → boolean', kind: '外部 API 函数', note: '封装业务系统接口，规则无法满足时调用' },
    { name: 'durationOf', expr: 'durationOf(e: Event) → xsd:integer', kind: '数据类型函数', note: '由 hasBegin / hasEnd 派生事件持续分钟数' }
  ];

  /* 依赖约束（OWL restriction + SHACL） */
  var CONSTRAINTS = [
    { name: 'Customer 必填评估', type: 'Cardinality', expr: 'Customer ⊑ ∃=1 hasAssessment.Assessment', sev: 'Violation', ok: true },
    { name: '服务必须依赖规则', type: 'Dependency', expr: 'Service ⊑ ∃=1 governedBy.Rule', sev: 'Violation', ok: true },
    { name: '分层服务互斥', type: 'Disjoint', expr: 'DisjointClasses(Course, Consultation, ExclusiveService)', sev: 'Violation', ok: true },
    { name: '评估分数范围', type: 'Value Range', expr: 'Assessment ⊑ ∀hasScore.xsd:integer[0..100]', sev: 'Violation', ok: false },
    { name: '规则需有生效时间', type: 'Dependency', expr: 'Rule ⊑ ∃=1 hasValidFrom.xsd:dateTime', sev: 'Warning', ok: false },
    { name: '事件时间非空', type: 'Cardinality', expr: 'Event ⊑ ∃hasBegin.xsd:dateTime', sev: 'Violation', ok: true }
  ];

  /* SWRL 规则 */
  var RULES = [
    { id: 'r1', nl: '若客户评估得分低于 40 且处于特殊生理期，则判定为暂不适合服务', swrl: 'Customer(?p) ∧ hasAssessment(?p,?a) ∧ score(?a,?s) ∧ lessThan(?s,40) ∧ hasCycleState(?p,"经期") → ContraindicatedCustomer(?p)', pri: 'P0', on: true, hits: 128 },
    { id: 'r2', nl: '评估得分 40–70 的客户，推荐付费课程', swrl: 'Assessment(?a) ∧ score(?a,?s) ∧ greaterThan(?s,40) ∧ lessThan(?s,71) ∧ recommends(?a,?svc) → Course(?svc)', pri: 'P1', on: true, hits: 342 },
    { id: 'r3', nl: '得分 70 以上且有明确诉求的客户，推荐专属服务', swrl: 'Assessment(?a) ∧ score(?a,?s) ∧ greaterThan(?s,70) ∧ hasGoal(?a,?g) → ExclusiveService(?svc)', pri: 'P1', on: false, hits: 0 },
    { id: 'r4', nl: '规则生效时间早于评估时间时，该规则可用于本次分层', swrl: 'Rule(?r) ∧ hasValidFrom(?r,?t1) ∧ hasAssessment(?p,?a) ∧ hasTime(?a,?t2) ∧ before(?t1,?t2) → governs(?r,?a)', pri: 'P2', on: true, hits: 96 }
  ];

  /* 公理 */
  var AXIOMS = [
    ['SubClassOf', 'Customer ⊑ Person ⊓ ∃hasAssessment.Assessment', 'asserted'],
    ['SubClassOf', 'Consultation ⊑ Service ⊓ ∃hasTarget.Person', 'asserted'],
    ['EquivalentClasses', 'Assessment ≡ LifestyleEvaluation', 'asserted'],
    ['DisjointClasses', 'DisjointClasses(Course, Consultation, ExclusiveService)', 'asserted'],
    ['ObjectPropertyDomain', 'Domain(recommends) = Assessment', 'asserted'],
    ['ObjectPropertyRange', 'Range(recommends) = Service', 'asserted'],
    ['Cardinality', 'Person ⊑ ∃=1 hasAssessment.Assessment', 'asserted'],
    ['SubPropertyOf', 'purchases ⊑ hasTarget', 'asserted'],
    ['SubClassOf', 'ContraindicatedCustomer ⊑ Customer', 'inferred'],
    ['SubClassOf', 'FootBathPack ⊑ HerbalPack', 'inferred'],
    ['SubClassOf', 'Event ⊑ TemporalEntity', 'inferred']
  ];

  /* 事件：属性或关系的变化 */
  var EVENTS = [
    { id: 'e1', t: '2026-11-26 14:20', name: 'AssessmentCreated', kind: '属性变化', desc: 'score 从 null → 68，创建 Assessment 实例', rule: 'r2', sev: 'info' },
    { id: 'e2', t: '2026-11-26 14:21', name: 'TierRecomputed', kind: '规则触发', desc: 'r2 命中，recommends 关系新增 → Course', rule: 'r2', sev: 'ok' },
    { id: 'e3', t: '2026-11-27 09:05', name: 'CycleStateChanged', kind: '属性变化', desc: 'hasCycleState 由 null → "经期"', rule: 'r1', sev: 'warn' },
    { id: 'e4', t: '2026-11-27 09:05', name: 'ContraindicationRaised', kind: '规则触发', desc: 'r1 命中，客户被推断为 ContraindicatedCustomer', rule: 'r1', sev: 'warn' },
    { id: 'e5', t: '2026-11-28 10:12', name: 'ServicePurchased', kind: '关系建立', desc: 'purchases(HerbalPack) 关系建立', rule: '—', sev: 'info' },
    { id: 'e6', t: '2026-11-28 10:13', name: 'RuleVersionActivated', kind: '版本事件', desc: 'governedBy 指向 Rule v2.4，旧版本失效', rule: 'r4', sev: 'ok' }
  ];

  /* 个体：TBox 里只用于实例检测，ABox 数据归知识图谱 */
  var INDIVIDUALS = [
    { iri: 'sleep:zhang', type: 'Customer', props: 'name="张女士" · score=68', check: '一致', note: '用于实例检测的示例个体' },
    { iri: 'sleep:a_0142', type: 'Assessment', props: 'hasTime="2026-11-26" · score=68', check: '一致', note: 'ABox 实际数据存放在知识图谱层' },
    { iri: 'sleep:s_course', type: 'Course', props: 'durationMin=2400', check: '一致', note: '分层结果对应的服务实例' },
    { iri: 'sleep:herbal_01', type: 'HerbalPack', props: 'hasIngredient="艾叶/红花"', check: '待校验', note: '约束 hasIngredient 需补值域' }
  ];

  /* 时间：时序本体 / 4D */
  var TIME_NODES = [
    { name: '2026-11-26 14:20', type: 'Instant', rel: 'before →', owner: 'AssessmentCreated', pos: 8 },
    { name: '2026-11-26 14:21', type: 'Instant', rel: 'meets →', owner: 'TierRecomputed', pos: 20 },
    { name: '规则 v2.4 生效期', type: 'Interval', rel: 'during ←', owner: 'Rule', pos: 30, width: 34 },
    { name: '2026-11-27 09:05', type: 'Instant', rel: 'after ←', owner: 'ContraindicationRaised', pos: 57 },
    { name: '2026-11-28 10:12', type: 'Instant', rel: 'overlaps →', owner: 'ServicePurchased', pos: 75 },
    { name: '2026-11-28 10:13', type: 'Instant', rel: 'after ←', owner: 'RuleVersionActivated', pos: 88 }
  ];

  /* 版本：含 diff 与部署管道 */
  var VERSIONS = [
    { v: 'v2.4', t: '2026-11-28 10:13', who: '万增贵', env: '测试环境', state: '验证通过', diff: ['+ 类 ContraindicatedCustomer', '+ 规则 r4 时序约束', '~ 约束 Rule.hasValidFrom 收紧'], cur: true },
    { v: 'v2.3', t: '2026-11-20 16:40', who: '内容组', env: '生产环境', state: '已发布', diff: ['+ 类 Event / TemporalEntity', '+ 对象属性 precedes', '+ 规则 r3'], cur: false },
    { v: 'v2.2', t: '2026-11-12 10:08', who: '合规组', env: '生产环境', state: '已归档', diff: ['~ 四档分层口径', '+ DisjointClasses 互斥约束'], cur: false },
    { v: 'v2.1', t: '2026-10-28 09:41', who: '万增贵', env: '生产环境', state: '已归档', diff: ['初版 TBox · 13 类 / 9 属性'], cur: false }
  ];

  var COVERAGE = [
    ['类', 100], ['属性', 100], ['关系', 100], ['函数', 75], ['约束', 83],
    ['规则', 100], ['公理', 100], ['事件', 100], ['个体', 60], ['时间', 70], ['版本', 90]
  ];

  function defaults() {
    var c = W.initialContext('onto');
    var si = c ? c.space : 0, ai = c ? c.asset : 0;
    var list = W.assetsOf(si, 'onto');
    if (ai >= list.length) ai = 0;
    var a = W.assetOf(si, 'onto', ai);
    var file = a && a.file ? a.file : 'sleep-service.owl';
    var d = {
      space: si, asset: ai, spaceForm: null,
      module: 'classes', sel: 'Customer', reasoner: 'HermiT', inferred: false,
      layout: 'force', filters: { op: true, dp: true, dt: true, labels: true }, degree: 0,
      propKind: 'obj', ruleView: 'swrl', axiomFilter: 'all', eventSel: 'e4', verSel: (a && a.ver) || 'v3.2',
      step: 4, env: 'staging', reasoning: false, submitted: false,
      log: ['[INFO] 载入 ontology/' + file, '[INFO] OWL 2 DL · 14 classes · 11 axioms',
        '[INFO] 组成要素覆盖 9 经典 + 2 工程扩展']
    };
    return d;
  }
  function stateOf(root) { if (!root._onto) root._onto = defaults(); return root._onto; }

  /* ===== 空间 / 本体名称：共用全局空间，编辑状态按 空间×本体 隔离 ===== */
  function currentAsset(st) { return W.assetOf(st ? st.space : 0, 'onto', st ? st.asset : 0) || null; }
  function variantOf(st) { var a = currentAsset(st); return a ? (a.variant || 0) : 0; }
  function classesOf(st) { return TREE.slice(0, [TREE.length, 9, 11, 8][variantOf(st)] || TREE.length); }
  function rulesOf(st) { return RULES.slice(0, [RULES.length, 2, 3, 5][variantOf(st)] || RULES.length); }
  function decVer(base, i) {
    var m = /^v?(\d+)\.(\d+)/.exec(base || 'v3.2');
    var total = (+(m ? m[1] : 3)) * 100 + (+(m ? m[2] : 2)) - i;
    return 'v' + Math.floor(total / 100) + '.' + (total % 100);
  }
  var extraVersions = {};
  function versionsOf(st) {
    var a = currentAsset(st), base = a ? a.ver : 'v3.2';
    var extra = extraVersions[st.space + ':' + st.asset] || [];
    return extra.concat(VERSIONS.map(function (x, i) {
      var c = W.clonePlain(x); c.v = decVer(base, i); return c;
    }));
  }
  function iriPrefix(st) {
    var a = currentAsset(st), f = a && a.file ? a.file.replace(/\.owl$/, '') : 'sleep-service';
    return 'http://example.org/' + f + '#';
  }
  function assetsMarkup(st) {
    var list = W.assetsOf(st.space, 'onto');
    if (!list.length) return '<div class="empty" style="padding:14px 8px">该空间暂无本体</div>';
    return list.map(function (a, i) {
      return '<div class="list-item' + (st.asset === i ? ' on' : '') + '" data-oasset="' + i + '">' +
        '<span class="dot" style="background:' + W.spacesOf('onto')[st.space].color + '"></span>' +
        '<div class="li-main"><div class="li-t">' + esc(a.name) + '</div>' +
        '<div class="li-s">' + esc(a.ver) + ' · ' + esc(a.meta) + '</div></div></div>';
    }).join('');
  }
  function switchAsset(root, st, si, ai) {
    var a = W.assetOf(si, 'onto', ai);
    if (!a) {
      W.ctxSave('onto', st.space, st.asset, st);
      st.space = si; st.asset = 0;
      var d0 = defaults();
      for (var k0 in d0) if (k0 !== 'space' && k0 !== 'asset' && k0 !== 'spaceForm') st[k0] = W.clonePlain(d0[k0]);
      st.space = si; st.asset = 0; st.sel = ''; st.verSel = '';
      st.log = ['[INFO] 当前空间暂无本体', '[INFO] 点击上方「新建本体名称」开始建模'];
      st.spaceForm = null;
      refresh(root, st, true);
      W.toast('空间「' + W.spacesOf('onto')[si].name + '」暂无本体，可点上方「新建本体名称」');
      return;
    }
    if (si === st.space && ai === st.asset) return;
    W.ctxSave('onto', st.space, st.asset, st);
    st.space = si; st.asset = ai;
    if (!W.ctxLoad('onto', si, ai, st)) {
      var d = defaults();
      for (var k in d) if (k !== 'space' && k !== 'asset') st[k] = W.clonePlain(d[k]);
      st.verSel = versionsOf(st)[0].v;
      st.sel = (classesOf(st)[0] || {}).id || 'Customer';
      st.log = ['[INFO] 载入 ontology/' + a.file,
        '[INFO] OWL 2 DL · ' + classesOf(st).length + ' classes · ' + rulesOf(st).length + ' rules',
        '[INFO] 组成要素覆盖 9 经典 + 2 工程扩展'];
    }
    st.space = si; st.asset = ai;
    pushLog(st, '切换本体：' + a.name + ' ' + a.ver);
    refresh(root, st, true);
    W.toast('空间「' + W.spacesOf('onto')[si].name + '」→ 本体「' + a.name + '」');
  }
  function modName(k) { var m = MODULES.filter(function (x) { return x.key === k; })[0]; return m ? m.name : k; }
  function pushLog(st, s, cls) {
    st.log = st.log || [];
    st.log.push('[' + (cls || 'INFO') + '] ' + s);
    if (st.log.length > 40) st.log.shift();
  }

  /* ===== 左栏 ===== */
  function treeMarkup(st) {
    var all = classesOf(st).concat(st.inferred ? INFERRED : []);
    var byParent = {};
    all.forEach(function (n) { (byParent[n.parent || ''] = byParent[n.parent || ''] || []).push(n); });
    var out = '';
    (function walk(parent, depth) {
      (byParent[parent] || []).forEach(function (n) {
        var hasKids = (byParent[n.id] || []).length > 0;
        var inf = !!INFERRED.filter(function (x) { return x.id === n.id; })[0];
        out += '<div class="tree-node' + (st.sel === n.id ? ' on' : '') + (inf ? ' inferred' : '') +
          '" style="padding-left:' + (6 + depth * 14) + 'px" data-class="' + n.id + '">' +
          '<span class="tree-arrow">' + (hasKids ? '▾' : '·') + '</span><span>' + esc(n.name) + '</span>' +
          (inf ? '<span class="tag">inferred</span>' : '') + '</div>';
        walk(n.id, depth + 1);
      });
    })('', 0);
    return out;
  }
  function leftSub(st) {
    if (st.module === 'classes') return '<div style="padding:4px 2px">' + treeMarkup(st) + '</div>' +
      '<div class="' + (st.inferred ? 'onto-inferred' : 'notice') + '" style="margin:6px 4px">' +
      (st.inferred ? '推理机已推导出 <b>3</b> 条隐含子类关系（紫色斜体）。过滤只改变可见节点，不改变公理数量。'
        : '当前显示 <b>asserted（显式声明）</b> 层级。运行推理后可切换 inferred 视图。') + '</div>';
    if (st.module === 'props' || st.module === 'relations') {
      var list = st.module === 'props' ? (st.propKind === 'obj' ? OBJ_PROPS : DATA_PROPS) : RELATIONS;
      return list.map(function (p) {
        return '<div class="list-item' + (st.sel === p.name ? ' on' : '') + '" data-prop="' + esc(p.name) + '">' +
          '<div class="li-main"><div class="li-t mono">' + esc(p.name) + '</div>' +
          '<div class="li-s">' + esc(p.domain || p.kind) + ' → ' + esc(p.range || p.dir) + '</div></div></div>';
      }).join('');
    }
    if (st.module === 'rules') {
      return RULES.map(function (r) {
        return '<div class="list-item' + (st.sel === r.id ? ' on' : '') + '" data-prop="' + r.id + '">' +
          '<div class="li-main"><div class="li-t mono">' + r.id.toUpperCase() + ' · ' + esc(r.pri) + '</div>' +
          '<div class="li-s">' + (r.on ? '已启用 · 命中 ' + r.hits : '已停用') + '</div></div>' +
          '<span class="dot" style="background:' + (r.on ? '#16a34a' : '#cbd5e3') + '"></span></div>';
      }).join('');
    }
    if (st.module === 'events') {
      return EVENTS.map(function (e) {
        return '<div class="list-item' + (st.eventSel === e.id ? ' on' : '') + '" data-event="' + e.id + '">' +
          '<div class="li-main"><div class="li-t mono">' + esc(e.name) + '</div>' +
          '<div class="li-s">' + esc(e.t) + ' · ' + esc(e.kind) + '</div></div></div>';
      }).join('');
    }
    if (st.module === 'versions') {
      return versionsOf(st).map(function (v) {
        return '<div class="list-item' + (st.verSel === v.v ? ' on' : '') + '" data-ver="' + v.v + '">' +
          '<div class="li-main"><div class="li-t mono">' + v.v + (v.cur ? ' · 当前' : '') + '</div>' +
          '<div class="li-s">' + esc(v.env) + ' · ' + esc(v.state) + '</div></div></div>';
      }).join('');
    }
    if (st.module === 'time') {
      return TIME_NODES.map(function (n) {
        return '<div class="list-item" data-prop="' + esc(n.owner) + '"><div class="li-main">' +
          '<div class="li-t">' + esc(n.owner) + '</div><div class="li-s mono">' + esc(n.type) + ' · ' + esc(n.rel) + '</div></div></div>';
      }).join('');
    }
    if (st.module === 'individuals') {
      return INDIVIDUALS.map(function (n) {
        return '<div class="list-item" data-prop="' + esc(n.iri) + '"><div class="li-main">' +
          '<div class="li-t mono">' + esc(n.iri) + '</div><div class="li-s">owl:NamedIndividual · ' + esc(n.type) + '</div></div></div>';
      }).join('');
    }
    if (st.module === 'axioms') {
      return '<div style="padding:4px 6px">' + AXIOMS.filter(function (a) {
        return st.axiomFilter === 'all' || a[2] === st.axiomFilter;
      }).map(function (a) {
        return '<div class="onto-axiom"><span class="tag">' + esc(a[0]) + '</span>' +
          '<span class="mono grow">' + esc(a[1]) + '</span></div>';
      }).join('') + '</div>';
    }
    var fs = FUNCTIONS.map(function (f) { return { name: f.name, domain: f.kind, range: f.note.slice(0, 12) }; });
    var cs = CONSTRAINTS.map(function (c) { return { name: c.name, domain: c.type, range: c.sev }; });
    return (st.module === 'functions' ? fs : cs).map(function (p) {
      return '<div class="list-item' + (st.sel === p.name ? ' on' : '') + '" data-prop="' + esc(p.name) + '">' +
        '<div class="li-main"><div class="li-t">' + esc(p.name) + '</div>' +
        '<div class="li-s">' + esc(p.domain) + ' · ' + esc(p.range) + '</div></div></div>';
    }).join('');
  }

  /* ===== VOWL 图形 ===== */
  function positions(mode) {
    var p = {};
    if (mode === 'grid') {
      VC.forEach(function (c, i) { p[c.id] = { x: 120 + (i % 4) * 190, y: 85 + Math.floor(i / 4) * 195 }; });
      DT.forEach(function (d, i) { p[d.id] = { x: 120 + i * 190, y: 330 }; });
    } else if (mode === 'hierarchy') {
      var layers = { Person: 0, Service: 0, Assessment: 0, Rule: 0, Customer: 1, Consultation: 1, HerbalPack: 1, Document: 1 };
      var cnt = {};
      VC.forEach(function (c) {
        var l = layers[c.id] || 0; cnt[l] = (cnt[l] || 0) + 1;
        p[c.id] = { x: 110 + (cnt[l] - 1) * 165, y: 85 + l * 170 };
      });
      DT.forEach(function (d, i) { p[d.id] = { x: 110 + i * 190, y: 320 }; });
    } else {
      VC.forEach(function (c) { p[c.id] = { x: c.x, y: c.y }; });
      DT.forEach(function (d) { p[d.id] = { x: d.x, y: d.y }; });
    }
    return p;
  }
  function arrow(x1, y1, x2, y2, cls, label, labelCls, marker) {
    var dx = x2 - x1, dy = y2 - y1, len = Math.max(1, Math.sqrt(dx * dx + dy * dy));
    var ux = dx / len, uy = dy / len, r = 34;
    var sx = x1 + ux * r, sy = y1 + uy * r, ex = x2 - ux * (r + 8), ey = y2 - uy * (r + 8);
    return '<line class="' + cls + '" x1="' + sx + '" y1="' + sy + '" x2="' + ex + '" y2="' + ey + '"' +
      (marker ? ' marker-end="url(' + marker + ')"' : '') + '/>' +
      (label ? '<text class="' + labelCls + '" x="' + ((sx + ex) / 2) + '" y="' + ((sy + ey) / 2 - 5) + '">' + esc(label) + '</text>' : '');
  }
  function viewerMarkup(st, p) {
    var parts = [];
    VSC.forEach(function (s) {
      var a = p[s.a], b = p[s.b];
      if (a && b) parts.push(arrow(a.x, a.y, b.x, b.y, 'onto-sc', 'subClassOf', 'onto-plabel', '#onto-sc-arrow'));
    });
    if (st.filters.op) VOP.forEach(function (o) {
      var a = p[o.a], b = p[o.b];
      if (a && b) parts.push(arrow(a.x, a.y, b.x, b.y, 'onto-op', st.filters.labels ? o.l : '', 'onto-plabel', '#onto-op-arrow'));
    });
    if (st.filters.dp) VDP.forEach(function (o) {
      var a = p[o.a], b = p[o.b];
      if (a && b) parts.push(arrow(a.x, a.y, b.x, b.y, 'onto-dp', st.filters.labels ? o.l : '', 'onto-dlabel', '#onto-dp-arrow'));
    });
    var vis = VC.filter(function (c) {
      return VOP.concat(VDP).filter(function (o) { return o.a === c.id || o.b === c.id; }).length >= st.degree;
    });
    if (st.filters.dt) DT.forEach(function (d) {
      var q = p[d.id];
      parts.push('<g class="onto-dt"><rect x="' + (q.x - 42) + '" y="' + (q.y - 13) + '" width="84" height="26" rx="3"/>' +
        '<text x="' + q.x + '" y="' + (q.y + 4) + '">' + esc(d.id) + '</text></g>');
    });
    vis.forEach(function (c) {
      var q = p[c.id];
      parts.push('<g class="onto-vc' + (st.sel === c.id ? ' sel' : '') + '" data-vc="' + c.id + '">' +
        '<circle cx="' + q.x + '" cy="' + q.y + '" r="34" fill="' + (st.sel === c.id ? '#c2410c' : '#e2701f') + '"/>' +
        '<text x="' + q.x + '" y="' + (q.y - 1) + '">' + esc(c.name) + '</text>' +
        '<text class="sub" x="' + q.x + '" y="' + (q.y + 13) + '">' + esc(c.sub) + '</text></g>');
    });
    parts.push('<text x="770" y="366" font-size="10.5" fill="#b45309" text-anchor="end">≠ DisjointClasses(Course, Consultation, ExclusiveService)</text>');
    return '<svg class="onto-viewer" id="onto-svg" viewBox="0 0 780 380" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">' +
      '<defs>' +
      '<marker id="onto-op-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#2b65cc"/></marker>' +
      '<marker id="onto-dp-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#6b7f3a"/></marker>' +
      '<marker id="onto-sc-arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#8b95a7"/></marker>' +
      '</defs>' + parts.join('') + '</svg>';
  }

  /* ===== 各模块工作区 ===== */
  function classesMarkup(st) {
    var d = CLASS_DESC[st.sel] || CLASS_DESC.Customer;
    var name = (TREE.concat(INFERRED).filter(function (c) { return c.id === st.sel; })[0] || { name: st.sel }).name;
    var vis = VC.filter(function (c) {
      return VOP.concat(VDP).filter(function (o) { return o.a === c.id || o.b === c.id; }).length >= st.degree;
    }).length + (st.filters.dt ? DT.length : 0);
    return '<div class="stage" style="flex:0 0 310px">' +
      '<div class="stage-toolbar">' +
        '<div class="float-card"><span class="faint">布局</span>' +
          [['force', '力导向'], ['grid', '网格'], ['hierarchy', '层次']].map(function (l) {
            return '<button class="btn sm' + (st.layout === l[0] ? ' primary' : '') + '" data-layout="' + l[0] + '">' + l[1] + '</button>';
          }).join('') + '</div>' +
        '<div class="float-card"><button class="btn sm" data-hierarchy="toggle">' +
          (st.inferred ? '推断层级 inferred' : '声明层级 asserted') + '</button></div>' +
        '<span class="sp"></span><div class="float-card"><b>' + vis + '</b><span class="faint"> 个可见节点</span></div>' +
      '</div>' + viewerMarkup(st, positions(st.layout)) +
      '<div class="overlay-note"><b>WebVOWL 符号规范</b>：圆形=类 · 绿色矩形=数据类型 · 蓝实线=对象属性 · 绿虚线=数据属性 · 灰虚线=subClassOf。过滤器只改可见集合，不改公理。</div>' +
      '</div>' +
      '<div style="flex:1;min-height:0;overflow-y:auto;padding:12px;background:#fff">' +
        '<div class="row gap4" style="margin-bottom:8px"><b style="font-size:12.5px">类描述编辑器 · ' + esc(name) + '</b>' +
          '<span class="chip gray">Protégé Class Description</span><span class="grow"></span>' +
          '<button class="btn sm" data-act="add-axiom">＋ 添加公理</button></div>' +
        '<div class="kv" style="grid-template-columns:124px 1fr">' +
          '<div>rdfs:label</div><div>' + esc(name) + '</div>' +
          '<div>rdfs:comment</div><div>' + esc(d.ann) + '</div>' +
          '<div>IRI</div><div class="mono">' + esc(iriPrefix(st)) + esc(st.sel) + '</div></div>' +
        '<div class="row gap4" style="margin:10px 0 4px"><b style="font-size:11.5px">Class Description</b></div>' +
        '<div class="onto-axiom"><span class="tag">SubClass Of</span><span class="mono grow">' + esc(d.sub) + '</span></div>' +
        '<div class="onto-axiom"><span class="tag">Equivalent To</span><span class="mono grow">' + esc(d.eq) + '</span></div>' +
        '<div class="onto-axiom"><span class="tag">Disjoint With</span><span class="mono grow">' + esc(d.disjoint) + '</span></div>' +
        '<div class="onto-dl" style="margin-top:8px">DL: ' + esc(name.split(' ')[0]) + ' ⊑ ' + esc(d.sub) +
          (st.inferred ? '\n⊢ inferred: ' + esc(name.split(' ')[0]) + ' ⊑ owl:Thing ⊓ ∃hasTarget.Person' : '') + '</div>' +
      '</div>';
  }

  function propsMarkup(st) {
    var isObj = st.propKind === 'obj';
    var list = isObj ? OBJ_PROPS : DATA_PROPS;
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px">' +
        '<button class="btn sm' + (isObj ? ' primary' : '') + '" data-propkind="obj">对象属性 Object · ' + OBJ_PROPS.length + '</button>' +
        '<button class="btn sm' + (!isObj ? ' primary' : '') + '" data-propkind="data">数据属性 Datatype · ' + DATA_PROPS.length + '</button>' +
        '<span class="grow"></span><button class="btn sm" data-act="add-prop">＋ 新建属性</button></div>' +
      '<div class="notice" style="margin-bottom:11px"><b>' + (isObj ? '对象属性' : '数据属性') + '</b>：' +
        (isObj ? '连接两个类，可声明 transitive / symmetric / functional 与 inverseOf。' :
          '把类连接到 xsd 数据类型，值域必须是 datatype 而非类。') +
        ' Domain / Range 决定该属性可用于哪些类，是推理机做类型检查的依据。</div>' +
      '<table class="tbl"><thead><tr><th>属性名</th><th>Domain</th><th>Range</th><th>特征 / 逆属性</th><th>基数</th><th>说明</th></tr></thead><tbody>' +
      list.map(function (p) {
        return '<tr class="click' + (st.sel === p.name ? ' on' : '') + '" data-prop="' + esc(p.name) + '">' +
          '<td class="mono" style="color:#c2410c;font-weight:700">' + esc(p.name) + '</td>' +
          '<td>' + esc(p.domain) + '</td><td>' + esc(p.range) + '</td>' +
          '<td class="faint">' + esc(p.feat) + '</td><td class="mono">' + p.ci + '</td><td class="faint">' + esc(p.n) + '</td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="onto-dl" style="margin-top:12px">' +
        (isObj ? 'owl:ObjectProperty(:hasAssessment)\n  rdfs:domain :Person ;\n  rdfs:range  :Assessment ;\n  owl:inverseOf :assessedBy ;\n  rdf:type owl:FunctionalProperty .'
          : 'owl:DatatypeProperty(:validFrom)\n  rdfs:domain :Rule ;\n  rdfs:range xsd:dateTime ;\n  rdf:type owl:FunctionalProperty .') + '</div>' +
      '</div>';
  }

  function relationsMarkup(st) {
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">关系定义</b>' +
        '<span class="chip gray">关系本身可携带属性</span><span class="grow"></span>' +
        '<button class="btn sm" data-act="add-rel">＋ 新建关系</button></div>' +
      '<div class="notice" style="margin-bottom:11px;border-left-color:#ea580c">本体里的<b>关系 ≠ 数据库外键</b>：它有自己的方向、逻辑特征（传递 / 对称 / 非自反）与属性。例如 <code class="mono">hasAssessment</code> 带 <code class="mono">since</code> 和 <code class="mono">confidence</code>；知识图谱里的边只是这些关系定义下的实例。</div>' +
      '<table class="tbl"><thead><tr><th>关系</th><th>类别</th><th>方向</th><th>关系携带的属性</th><th>逻辑特征</th></tr></thead><tbody>' +
      RELATIONS.map(function (r) {
        return '<tr class="click' + (st.sel === r.name ? ' on' : '') + '" data-prop="' + esc(r.name) + '">' +
          '<td class="mono" style="font-weight:700;color:#c2410c">' + esc(r.name) + '</td>' +
          '<td><span class="chip ' + (r.kind === '时序关系' ? 'orange' : 'line') + '">' + esc(r.kind) + '</span></td>' +
          '<td>' + esc(r.dir) + '</td><td class="mono faint">' + esc(r.attrs) + '</td>' +
          '<td class="faint">' + esc(r.feat) + '</td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="panel-h" style="margin:14px 0 8px">关系矩阵（类 × 类）</div>' +
      '<table class="tbl"><thead><tr><th>源类 ＼ 目标类</th><th>Person</th><th>Assessment</th><th>Service</th><th>HerbalPack</th><th>Document</th><th>Event</th></tr></thead><tbody>' +
      [
        ['Person', '—', 'hasAssessment', '—', 'purchases', '—', '—'],
        ['Assessment', '—', '—', 'recommends', '—', '—', '—'],
        ['Service', 'hasTarget', '—', '—', '—', 'cites', '—'],
        ['Event', '—', '—', '—', '—', '—', 'precedes']
      ].map(function (row) {
        return '<tr><td style="font-weight:700">' + row[0] + '</td>' + row.slice(1).map(function (x) {
          return '<td class="mono" style="color:' + (x === '—' ? '#cbd5e3' : '#c2410c') + '">' + esc(x) + '</td>';
        }).join('') + '</tr>';
      }).join('') + '</tbody></table></div>';
  }

  function functionsMarkup(st) {
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">函数术语 Function Terms</b>' +
        '<span class="chip gray">复杂关系结构 · 可替代个体项</span><span class="grow"></span>' +
        '<button class="btn sm" data-act="add-func">＋ 新建函数</button></div>' +
      '<div class="notice" style="margin-bottom:11px">函数术语由若干关系复合而成，可在陈述中代替一个具体项（如 <code class="mono">hasRelative ≡ hasParent ⊕ hasSibling</code>）。当 SWRL 规则表达不了业务计算时，改用外部 API 函数并封装为本体函数。</div>' +
      FUNCTIONS.map(function (f) {
        return '<div class="card' + (st.sel === f.name ? ' on' : '') + '" data-prop="' + esc(f.name) + '" style="margin-bottom:8px">' +
          '<div class="card-h"><span class="chip" style="background:#fff0e4;color:#c2410c">' + esc(f.kind) + '</span>' +
            '<b class="mono">' + esc(f.name) + '</b></div>' +
          '<div class="onto-dl">' + esc(f.expr) + '</div>' +
          '<div class="onto-hint" style="margin-top:6px">' + esc(f.note) + '</div></div>';
      }).join('') +
      '<div class="panel-h" style="margin:14px 0 8px">调用链：自然语言 → 规则 → 函数 → 业务系统 API</div>' +
      '<div class="flowline"><span class="fnode">「得分 68，推荐课程」</span><span class="farr">→</span>' +
        '<span class="fnode">SWRL r2</span><span class="farr">→</span>' +
        '<span class="fnode">tierOf(a)</span><span class="farr">→</span>' +
        '<span class="fnode">isEligible(p,s) → API</span></div></div>';
  }

  function constraintsMarkup(st) {
    var bad = CONSTRAINTS.filter(function (c) { return !c.ok; }).length;
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">依赖与约束 Restrictions</b>' +
        '<span class="chip ' + (bad ? 'orange' : 'green') + '">' + bad + ' 项待复核</span><span class="grow"></span>' +
        '<button class="btn sm" data-act="validate">运行 SHACL 校验</button></div>' +
      '<div class="notice" style="margin-bottom:11px">约束描述「断言被接受前必须成立什么」：<b>Cardinality</b>（基数）、<b>Dependency</b>（依赖必有属性）、<b>Disjoint</b>（互斥）、<b>Value Range</b>（值域）。OWL 表达语义，SHACL 负责实例层校验并给出 severity。</div>' +
      '<table class="tbl"><thead><tr><th>约束名</th><th>类型</th><th>形式化表达式</th><th>Severity</th><th>结果</th></tr></thead><tbody>' +
      CONSTRAINTS.map(function (c, i) {
        return '<tr class="click' + (st.sel === c.name ? ' on' : '') + '" data-prop="' + esc(c.name) + '">' +
          '<td>' + esc(c.name) + '</td><td><span class="chip line">' + esc(c.type) + '</span></td>' +
          '<td class="mono">' + esc(c.expr) + '</td><td class="faint">' + esc(c.sev) + '</td>' +
          '<td><span class="chip ' + (c.ok ? 'green' : 'orange') + '">' + (c.ok ? '通过' : '待复核') + '</span></td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="notice" style="margin-top:12px;border-left-color:#ea580c"><b>依赖约束的界面要点</b>：不要把它混进普通属性表。这里每行都明确写出「谁依赖谁」与违反后的 severity，业务专家评审时可逐条通过 / 驳回，并直接看到校验结果。</div></div>';
  }

  function rulesMarkup(st) {
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">SWRL 规则编辑器</b>' +
        '<button class="btn sm' + (st.ruleView === 'swrl' ? ' primary' : '') + '" data-ruleview="swrl">SWRL</button>' +
        '<button class="btn sm' + (st.ruleView === 'nl' ? ' primary' : '') + '" data-ruleview="nl">自然语言</button>' +
        '<span class="grow"></span><button class="btn sm" data-act="check-rules">冲突检测</button>' +
        '<button class="btn sm primary" data-act="add-rule">＋ 新建规则</button></div>' +
      '<div class="notice" style="margin-bottom:11px">规则是 if-then（前因 → 后果）形式的逻辑推论。智能本体平台的常见做法是先用自然语言写规则，再由 AI 辅助转成 SWRL，最后交业务专家校验；停用某条规则只影响推理，不删除定义。</div>' +
      rulesOf(st).map(function (r) {
        var on = !!r.on;
        return '<div class="onto-rule' + (on ? ' on' : '') + '" data-rule="' + r.id + '">' +
          '<div class="rh"><span class="chip ' + (on ? 'green' : 'gray') + '">' + r.id.toUpperCase() + '</span>' +
            '<b>' + esc(r.nl) + '</b><span class="chip gray">' + esc(r.pri) + '</span>' +
            '<span class="grow"></span><span class="faint" style="font-size:10.5px">命中 ' + r.hits + '</span>' +
            '<label class="switch"><input type="checkbox" data-rule-toggle="' + r.id + '"' + (on ? ' checked' : '') + '><i></i></label></div>' +
          (st.ruleView === 'swrl'
            ? '<div class="rx">' + esc(r.swrl) + '</div>'
            : '<div class="nl"><b>IF</b> ' + esc(r.nl) + ' <b>THEN</b> ' + esc(r.swrl.split('→')[1] || '') + '</div>') +
          '<div class="row gap4" style="margin-top:7px">' +
            '<button class="btn sm ghost" data-rule-edit="' + r.id + '">编辑表达式</button>' +
            '<button class="btn sm ghost" data-rule-test="' + r.id + '">单条测试</button></div>' +
          '<div class="onto-dl" data-rule-editor="' + r.id + '" style="display:none;margin-top:7px">' +
            '<textarea class="textarea" data-rule-input="' + r.id + '" rows="3">' + esc(r.swrl) + '</textarea>' +
            '<div class="row gap4" style="margin-top:6px"><button class="btn sm primary" data-rule-save="' + r.id + '">保存规则</button>' +
            '<button class="btn sm" data-rule-cancel="' + r.id + '">取消</button></div></div>' +
        '</div>';
      }).join('') +
      '<div class="notice" style="border-left-color:#0f8a5f">变更规则后必须重新跑推理：规则命中会改变 inferred 分类，但不会改写 asserted 公理。</div></div>';
  }

  function axiomsMarkup(st) {
    var list = AXIOMS.filter(function (a) { return st.axiomFilter === 'all' || a[2] === st.axiomFilter; });
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">公理 Axioms</b>' +
        [['all', '全部 ' + AXIOMS.length], ['asserted', 'asserted'], ['inferred', 'inferred']].map(function (f) {
          return '<button class="btn sm' + (st.axiomFilter === f[0] ? ' primary' : '') + '" data-axfilter="' + f[0] + '">' + f[1] + '</button>';
        }).join('') +
        '<span class="grow"></span><button class="btn sm" data-act="add-axiom">＋ 添加公理</button></div>' +
      '<div class="notice" style="margin-bottom:11px">公理是构成领域理论的逻辑断言（含规则）。<b>asserted</b> 由建模者显式声明，<b>inferred</b> 由推理机导出；过滤只影响显示，公理总数不随过滤变化——这是 WebVOWL 与 Protégé 一致的行为。</div>' +
      '<div class="stat-grid" style="grid-template-columns:repeat(3,1fr);margin-bottom:10px">' +
        '<div class="stat"><b>' + AXIOMS.length + '</b><span>公理总数</span></div>' +
        '<div class="stat"><b>8</b><span>asserted</span></div>' +
        '<div class="stat"><b>3</b><span>inferred</span></div></div>' +
      '<div class="onto-dl">' + list.map(function (a) {
        return '[' + a[0] + '] ' + a[1] + '  # ' + a[2];
      }).join('\n') + '</div></div>';
  }

  function eventsMarkup(st) {
    var e = EVENTS.filter(function (x) { return x.id === st.eventSel; })[0] || EVENTS[0];
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">事件 Events</b>' +
        '<span class="chip gray">属性或关系的变化</span><span class="grow"></span>' +
        '<button class="btn sm" data-act="trace-event">追踪事件链</button></div>' +
      '<div class="notice" style="margin-bottom:11px">本体里的事件指<b>属性或关系的变化</b>，区别于实体本身。事件带时间（Instant / Interval）、触发规则与影响对象；它把静态 TBox 与动态业务过程连起来。</div>' +
      '<div class="panel-h" style="margin:0 0 6px">事件流 · 2026-11-26 → 11-28</div>' +
      EVENTS.map(function (x) {
        return '<div class="onto-event" data-event="' + x.id + '">' +
          '<span class="et">' + esc(x.t.slice(5)) + '</span>' +
          '<span class="ed"><b>' + esc(x.name) + '</b><span>' + esc(x.kind) + ' · ' + esc(x.desc) + '</span></span>' +
          '<span class="chip ' + (x.sev === 'warn' ? 'orange' : x.sev === 'ok' ? 'green' : 'gray') + '">' + esc(x.rule) + '</span></div>';
      }).join('') +
      '<div class="panel-h" style="margin:14px 0 8px">事件详情 · ' + esc(e.name) + '</div>' +
      '<div class="kv"><div>发生时间</div><div class="mono">' + esc(e.t) + '</div>' +
        '<div>事件类型</div><div>' + esc(e.kind) + '</div>' +
        '<div>变化内容</div><div>' + esc(e.desc) + '</div>' +
        '<div>触发规则</div><div class="mono">' + esc(e.rule) + '</div>' +
        '<div>时间实体</div><div>xsd:dateTime · Event ⊑ TemporalEntity</div></div>' +
      '<div class="onto-dl" style="margin-top:9px">:e4 a :Event ;\n  :hasBegin "2026-11-27T09:05:00"^^xsd:dateTime ;\n  :changesAttribute :hasCycleState ;\n  :triggeredBy :r1 ;\n  :precedes :e6 .</div></div>';
  }

  function individualsMarkup(st) {
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="notice" style="margin-bottom:11px;border-left-color:#0d9488"><b>TBox / ABox 的分界</b>：本体层只放用于实例检测的示例个体；真实业务实体（张女士的完整档案、c_0142 分块）属于知识图谱层。Protégé 的 Individuals 页签常常是空的，就是这个原因。</div>' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">示例个体</b>' +
        '<span class="grow"></span><button class="btn sm" data-act="instance-check">运行实例检测</button>' +
        '<button class="btn sm primary" data-act="goto-kg">前往知识图谱查看真实实例 →</button></div>' +
      '<table class="tbl"><thead><tr><th>IRI</th><th>类型（TBox）</th><th>属性值</th><th>校验</th><th>说明</th></tr></thead><tbody>' +
      INDIVIDUALS.map(function (n) {
        return '<tr class="click" data-prop="' + esc(n.iri) + '"><td class="mono" style="color:#c2410c">' + esc(n.iri) + '</td>' +
          '<td class="mono">' + esc(n.type) + '</td><td class="faint">' + esc(n.props) + '</td>' +
          '<td><span class="chip ' + (n.check === '一致' ? 'green' : 'orange') + '">' + esc(n.check) + '</span></td>' +
          '<td class="faint">' + esc(n.note) + '</td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="onto-dl" style="margin-top:12px"># 实例检测（Instance Checking）\n:zhang a :Customer .\n⊢ HermiT: zhang ∈ Customer ⊓ ∃hasAssessment.Assessment\n⊢ 若 score=68 → zhang ∈ ?CourseTarget（由 r2 导出）</div></div>';
  }

  function timeMarkup(st) {
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">时间本体 Time</b>' +
        '<span class="chip orange">工程扩展 · 时序 / 4D 本体</span><span class="grow"></span>' +
        '<button class="btn sm" data-act="check-time">时序一致性校验</button></div>' +
      '<div class="notice" style="margin-bottom:11px">经典本体组成未单列「时间」，但 4D 本体把个体标识为时空延展，时序本体用 <b>Instant / Interval</b> 与 Allen 区间关系（before / after / meets / overlaps / during）描述变化。规则与版本都需要生效期，才能做到「按当时有效的规则解释历史事件」。</div>' +
      '<div class="onto-taxis"><div class="axis"></div>' +
        '<div class="span" style="left:30%;width:34%">Rule v2.4 生效区间</div>' +
        TIME_NODES.map(function (n) {
          return '<div class="tk" style="left:' + n.pos + '%" title="' + esc(n.owner) + '"><span>' + esc(n.type) + '</span></div>';
        }).join('') + '</div>' +
      '<table class="tbl"><thead><tr><th>时间点 / 区间</th><th>类型</th><th>Allen 关系</th><th>关联对象</th></tr></thead><tbody>' +
      TIME_NODES.map(function (n) {
        return '<tr class="click"><td class="mono">' + esc(n.name) + '</td>' +
          '<td><span class="chip ' + (n.type === 'Interval' ? 'orange' : 'line') + '">' + esc(n.type) + '</span></td>' +
          '<td class="mono faint">' + esc(n.rel) + '</td><td>' + esc(n.owner) + '</td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="onto-dl" style="margin-top:12px">:e4 :hasBegin "2026-11-27T09:05:00"^^xsd:dateTime .\n:rule_v2_4 :hasValidFrom "2026-11-28T10:13:00"^^xsd:dateTime .\n⊢ before(e4, rule_v2_4) → e4 不能用 v2.4 规则解释</div></div>';
  }

  function versionsMarkup(st) {
    var versions = versionsOf(st);
    var v = versions.filter(function (x) { return x.v === st.verSel; })[0] || versions[0];
    return '<div class="pad" style="background:#fff;flex:1;min-height:0;overflow-y:auto">' +
      '<div class="row gap4" style="margin-bottom:10px"><b style="font-size:12.5px">版本与发布管道</b>' +
        '<span class="chip ' + (st.env === 'staging' ? 'orange' : 'green') + '">' +
          (st.env === 'staging' ? '测试环境' : '生产环境') + '</span><span class="grow"></span>' +
        '<button class="btn sm" data-env="toggle">切换环境</button>' +
        '<button class="btn sm primary" data-act="commit">提交新版本</button></div>' +
      '<div class="notice" style="margin-bottom:11px">本体变更不能靠「上线前手动备份」。像代码一样走版本管道：建模 → 提交版本 → 测试环境一致性检查与回归 → 生产发布 → 实例数据迁移，每步可审计、可回滚。</div>' +
      '<div class="onto-pipe" style="margin-bottom:12px">' +
        ['建模变更', '提交版本', '测试环境验证', '回归测试', '生产发布', '实例迁移'].map(function (s, i) {
          return '<span class="pn ' + (i <= (st.env === 'staging' ? 3 : 5) ? 'done' : '') + '">' + s + '</span>' +
            (i < 5 ? '<span class="pa">→</span>' : '');
        }).join('') + '</div>' +
      versions.map(function (x) {
        return '<div class="onto-ver' + (st.verSel === x.v ? ' cur' : '') + '" data-ver="' + x.v + '">' +
          '<span class="vb">' + esc(x.v) + '</span><span class="vd"><b>' + esc(x.state) + ' · ' + esc(x.env) + '</b>' +
          '<div>' + esc(x.t) + ' · ' + esc(x.who) + '　' + esc(x.diff.join('；')) + '</div></span></div>';
      }).join('') +
      '<div class="panel-h" style="margin:12px 0 8px">' + esc(v.v) + ' 变更 Diff</div>' +
      '<div class="row wrap gap4" style="margin-bottom:10px">' + v.diff.map(function (d) {
        var c = d.charAt(0) === '+' ? 'green' : d.charAt(0) === '~' ? 'orange' : 'red';
        return '<span class="chip ' + c + ' mono">' + esc(d) + '</span>';
      }).join('') + '</div>' +
      '<div class="row gap4"><button class="btn sm" data-act="rollback"' + (v.cur ? ' disabled' : '') + '>回滚到此版本</button>' +
        '<button class="btn sm primary" data-act="release">发布到生产环境</button></div></div>';
  }

  function moduleContent(st) {
    switch (st.module) {
      case 'classes': return classesMarkup(st);
      case 'props': return propsMarkup(st);
      case 'relations': return relationsMarkup(st);
      case 'functions': return functionsMarkup(st);
      case 'constraints': return constraintsMarkup(st);
      case 'rules': return rulesMarkup(st);
      case 'axioms': return axiomsMarkup(st);
      case 'events': return eventsMarkup(st);
      case 'individuals': return individualsMarkup(st);
      case 'time': return timeMarkup(st);
      case 'versions': return versionsMarkup(st);
      default: return classesMarkup(st);
    }
  }

  /* ===== 右栏 ===== */
  function detailMarkup(st) {
    var m = st.module;
    if (m === 'classes') {
      var d = CLASS_DESC[st.sel] || CLASS_DESC.Customer;
      return '<div class="kv"><div>IRI</div><div class="mono">' +
        esc(iriPrefix(st).split('/').pop().replace('#', '')) + ':' + esc(st.sel) + '</div>' +
        '<div>元素类型</div><div>owl:Class（TBox）</div>' +
        '<div>rdfs:comment</div><div>' + esc(d.ann) + '</div>' +
        '<div>SubClass Of</div><div class="mono">' + esc(d.sub) + '</div>' +
        '<div>Disjoint With</div><div class="mono">' + esc(d.disjoint) + '</div>' +
        '<div>关联公理</div><div>4 条 asserted' + (st.inferred ? ' + 1 inferred' : '') + '</div></div>';
    }
    if (m === 'rules') {
      var r = RULES.filter(function (x) { return x.id === st.sel; })[0] || RULES[0];
      return '<div class="kv"><div>规则 ID</div><div class="mono">' + r.id.toUpperCase() + '</div>' +
        '<div>优先级</div><div>' + esc(r.pri) + '</div>' +
        '<div>状态</div><div>' + (r.on ? '已启用' : '已停用') + '</div>' +
        '<div>累计命中</div><div>' + r.hits + ' 次</div>' +
        '<div>前因</div><div class="mono">' + esc(r.swrl.split('→')[0]) + '</div>' +
        '<div>后果</div><div class="mono">' + esc(r.swrl.split('→')[1] || '') + '</div></div>';
    }
    if (m === 'events') {
      var e = EVENTS.filter(function (x) { return x.id === st.eventSel; })[0] || EVENTS[0];
      return '<div class="kv"><div>事件</div><div class="mono">' + esc(e.name) + '</div>' +
        '<div>类型</div><div>' + esc(e.kind) + '</div>' +
        '<div>时间</div><div class="mono">' + esc(e.t) + '</div>' +
        '<div>触发规则</div><div class="mono">' + esc(e.rule) + '</div>' +
        '<div>变化</div><div>' + esc(e.desc) + '</div></div>';
    }
    if (m === 'versions') {
      var v = versionsOf(st).filter(function (x) { return x.v === st.verSel; })[0] || versionsOf(st)[0];
      return '<div class="kv"><div>版本</div><div class="mono">' + esc(v.v) + '</div>' +
        '<div>提交人</div><div>' + esc(v.who) + '</div>' +
        '<div>时间</div><div class="mono">' + esc(v.t) + '</div>' +
        '<div>环境</div><div>' + esc(v.env) + '</div>' +
        '<div>状态</div><div>' + esc(v.state) + '</div></div>';
    }
    var f = FUNCTIONS.filter(function (x) { return x.name === st.sel; })[0];
    var c = CONSTRAINTS.filter(function (x) { return x.name === st.sel; })[0];
    var p = OBJ_PROPS.concat(DATA_PROPS).filter(function (x) { return x.name === st.sel; })[0];
    var rel = RELATIONS.filter(function (x) { return x.name === st.sel; })[0];
    if (f) return '<div class="kv"><div>名称</div><div class="mono">' + esc(f.name) + '</div>' +
      '<div>类型</div><div>' + esc(f.kind) + '</div><div>表达式</div><div class="mono">' + esc(f.expr) + '</div>' +
      '<div>说明</div><div>' + esc(f.note) + '</div></div>';
    if (c) return '<div class="kv"><div>约束</div><div>' + esc(c.name) + '</div>' +
      '<div>类型</div><div>' + esc(c.type) + '</div><div>表达式</div><div class="mono">' + esc(c.expr) + '</div>' +
      '<div>Severity</div><div>' + esc(c.sev) + '</div><div>校验</div><div>' + (c.ok ? '通过' : '待复核') + '</div></div>';
    if (p) return '<div class="kv"><div>属性</div><div class="mono">' + esc(p.name) + '</div>' +
      '<div>Domain</div><div class="mono">' + esc(p.domain) + '</div><div>Range</div><div class="mono">' + esc(p.range) + '</div>' +
      '<div>特征</div><div>' + esc(p.feat) + '</div><div>说明</div><div>' + esc(p.n) + '</div></div>';
    if (rel) return '<div class="kv"><div>关系</div><div class="mono">' + esc(rel.name) + '</div>' +
      '<div>类别</div><div>' + esc(rel.kind) + '</div><div>方向</div><div>' + esc(rel.dir) + '</div>' +
      '<div>携带属性</div><div class="mono">' + esc(rel.attrs) + '</div><div>逻辑特征</div><div>' + esc(rel.feat) + '</div></div>';
    if (m === 'individuals') return '<div class="notice">示例个体仅用于实例检测，不承担 ABox 数据存储职责。</div>';
    if (m === 'time') return '<div class="notice">时间维度与事件、规则、版本三者联动：解释历史事实时必须使用当时有效的规则版本。</div>';
    return '<div class="kv"><div>元素</div><div class="mono">' + esc(st.sel) + '</div>' +
      '<div>组成要素</div><div>' + esc(modName(m)) + '</div></div>';
  }
  function reasonMarkup(st) {
    return '<div class="stat-grid" style="grid-template-columns:1fr 1fr">' +
      '<div class="stat"><b style="color:#0f8a5f">consistent</b><span>一致性检查</span></div>' +
      '<div class="stat"><b>' + (st.inferred ? 3 : 0) + '</b><span>推断子类</span></div>' +
      '<div class="stat"><b>4</b><span>规则命中（启用中）</span></div>' +
      '<div class="stat"><b>' + st.log.filter(function (l) { return l.indexOf('WARN') >= 0; }).length + '</b><span>警告</span></div></div>' +
      '<div id="onto-consistency" class="notice" style="margin-top:8px;border-left-color:' +
        (st.inferred ? '#7c3aed' : '#0f8a5f') + '"><b>' + esc(st.reasoner) + ' 结论</b>：本体一致（consistent），' +
        (st.inferred ? '已导出 3 条隐含子类关系；SHACL 发现 2 项需复核。' : '尚未运行分类推理；运行后可查看 inferred 层级。') + '</div>' +
      '<button class="btn primary" style="width:100%;margin-top:8px" data-act="reason"' + (st.reasoning ? ' disabled' : '') + '>' +
        (st.reasoning ? '推理中…' : '▶ 运行推理（一致性 + 分类 + 实例检测）') + '</button>';
  }
  function coverageMarkup(st) {
    return COVERAGE.map(function (c) {
      return '<div class="onto-cov"><span class="nm">' + esc(c[0]) + '</span>' +
        '<span class="tr"><i style="width:' + c[1] + '%"></i></span><span class="vl">' + c[1] + '%</span></div>';
    }).join('');
  }

  function filterMarkup(st) {
    var items = [
      ['op', '对象属性 Object properties'], ['dp', '数据属性 Datatype properties'],
      ['dt', '数据类型节点 Datatypes'], ['labels', '显示属性标签 Labels']
    ];
    return items.map(function (it) {
      return '<div class="onto-filter-row"><span>' + it[1] + '</span>' +
        '<label class="switch"><input type="checkbox" ' + (st.filters[it[0]] ? 'checked' : '') +
        ' data-filter="' + it[0] + '"><i></i></label></div>';
    }).join('') +
      '<div class="field" style="margin-top:7px"><label>节点度过滤 <b>≥ ' + st.degree + '</b></label>' +
      '<input type="range" min="0" max="4" value="' + st.degree + '" data-filter-degree></div>' +
      '<div class="onto-hint">过滤只改变可见节点数，不会重新推理，也不改变公理总数。</div>';
  }

  function renderSpaceModal(root, st) {
    var m = W.$(root, '#onto-spacemodal');
    if (m) m.innerHTML = st.spaceForm ? W.spaceEditorMarkup('onto', st.spaceForm.si, st.spaceForm.mode) : '';
  }
  function refresh(root, st, full) {
    var set = function (sel, v) { var e = W.$(root, sel); if (e) e.innerHTML = v; };
    renderSpaceModal(root, st);
    set('#onto-main', currentAsset(st) ? moduleContent(st) :
      '<div class="ctx-empty"><div class="ce-mark">' + W.ICONS.onto + '</div>' +
      '<div>当前空间「' + esc(W.spacesOf('onto')[st.space].name) + '」暂无本体<br>' +
      '点击上方「新建本体名称」开始建模</div></div>');
    set('#onto-sub', leftSub(st));
    set('#onto-detail', detailMarkup(st));
    set('#onto-filters', filterMarkup(st));
    set('#onto-reason', reasonMarkup(st));
    set('#onto-log', st.log.map(function (l) {
      var cls = l.indexOf('WARN') >= 0 ? 'warn' : l.indexOf('INFER') >= 0 ? 'inf' : l.indexOf('OK') >= 0 ? 'ok' : '';
      return '<div class="' + cls + '">' + esc(l) + '</div>';
    }).join(''));
    set('#onto-cov', coverageMarkup(st));
    if (full) {
      var ctx = W.$(root, '#onto-ctx');
      if (ctx) ctx.innerHTML = W.contextBar('onto', st.space, st.asset, { kind: '本体名称', icon: W.ICONS.onto });
      var as = W.$(root, '#onto-assets');
      if (as) as.innerHTML = assetsMarkup(st);
      var a = currentAsset(st) || {};
      var txt = function (sel, v) { var e = W.$(root, sel); if (e) e.textContent = v; };
      txt('#onto-s-space', W.spacesOf('onto')[st.space].name);
      txt('#onto-s-name', a.name || '');
      txt('#onto-s-file', a.file || '');
      txt('#onto-s-classes', classesOf(st).length);
      txt('#onto-s-rules', rulesOf(st).length);
      txt('#onto-s-ver', a.ver || '');
      var chip = W.$(root, '#onto-spacechip');
      if (chip) chip.innerHTML = '<span class="dot" style="background:' + W.spacesOf('onto')[st.space].color + '"></span> ' + esc(W.spacesOf('onto')[st.space].name);
      W.$$(root, '[data-mod]').forEach(function (x) { x.classList.toggle('on', x.getAttribute('data-mod') === st.module); });
      W.$$(root, '[data-step]').forEach(function (x) { x.classList.toggle('on', +x.getAttribute('data-step') === st.step); });
      var sel = W.$(root, '[data-act="reasoner"]'); if (sel) sel.value = st.reasoner;
    }
    var hint = W.$(root, '#onto-modhint');
    if (hint) hint.textContent = modName(st.module);
  }

  /* ===== 注册 ===== */
  W.register('onto', {
    name: '本体图谱',
    desc: '9 类组成要素 + 时间 / 版本 · OWL 2',
    refs: 'Protégé · WebVOWL · SHACL · SWRL · OWL 2',
    accent: '#ea580c', soft: '#fff0e4', icon: W.ICONS.onto,
    title: 'OntoForge · 智能本体工作台',
    subtitle: '实体类 / 属性 / 关系 / 约束 / 规则 / 事件 / 时间 / 版本 · OWL 2 + SWRL',
    setContext: function (root, si, ai) { switchAsset(root, stateOf(root), si, ai); },
    html: function () {
      var st = defaults();
      return STYLE + W.shell('onto', {
        topTools:
          '<span class="chip" id="onto-spacechip"><span class="dot" style="background:' + W.spacesOf('onto')[st.space].color + '"></span> ' +
            esc(W.spacesOf('onto')[st.space].name) + '</span>' +
          '<span class="chip gray">OWL 2 DL</span>' +
          '<span class="faint">推理机</span><select class="select" style="width:102px" data-act="reasoner">' +
            ['HermiT', 'Pellet', 'FaCT++'].map(function (r) {
              return '<option' + (r === st.reasoner ? ' selected' : '') + '>' + r + '</option>';
            }).join('') + '</select>' +
          '<button class="btn" data-act="validate">' + W.ICONS.search + ' 一致性校验</button>',
        topActions:
          '<span class="chip ' + (st.env === 'staging' ? 'orange' : 'green') + '" id="onto-envchip">' +
            (st.env === 'staging' ? '测试环境' : '生产环境') + '</span>' +
          '<button class="btn" data-act="commit">提交版本</button>' +
          '<button class="btn primary" data-act="release">发布</button>',
        left:
          '<div class="sec-title">当前空间 · 本体名称</div>' +
          '<div id="onto-assets">' + assetsMarkup(st) + '</div>' +
          '<div class="sec-title">本体组成要素 · 9 经典 + 2 扩展</div>' +
          '<div style="padding:0 5px 6px">' + MODULES.map(function (m) {
            return '<div class="onto-mod' + (st.module === m.key ? ' on' : '') + '" data-mod="' + m.key + '">' +
              '<span class="mi">' + m.n + '</span><span>' + esc(m.name) + '</span>' +
              '<span class="mn">' + (m.group === '扩展' ? 'EXT' : '') + '</span></div>';
          }).join('') + '</div>' +
          '<div class="panel-h" id="onto-sub-h">元素列表 <span class="hint" id="onto-modhint">实体类 Classes</span></div>' +
          '<div class="onto-sub" id="onto-sub">' + leftSub(st) + '</div>' +
          '<div class="notice" style="margin:6px 8px;font-size:10.5px"><b>TBox / ABox</b>：本体定义模式，不存实例。真实实体在知识图谱层，右侧「个体」页签仅用于实例检测。</div>',
        main:
          '<div id="onto-ctx">' + W.contextBar('onto', st.space, st.asset, { kind: '本体名称', icon: W.ICONS.onto }) + '</div>' +
          '<div class="onto-wrap">' +
            '<div class="onto-flow">' + PROCESS.map(function (p, i) {
              return '<button class="onto-step' + (st.step === i ? ' on' : i < st.step ? ' done' : '') + '" data-step="' + i + '" title="' + esc(p[1]) + '">' +
                '<span class="sn">' + (i + 1) + '</span>' + esc(p[0]) + '</button>' +
                (i < PROCESS.length - 1 ? '<span class="onto-arrow">→</span>' : '');
            }).join('') + '</div>' +
            '<div id="onto-main" style="flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden">' + moduleContent(st) + '</div>' +
          '</div>' +
          '<div id="onto-spacemodal"></div>',
        right:
          '<div class="panel-h">元素检查器 <span class="hint">Inspector</span></div>' +
            '<div class="panel-b" id="onto-detail">' + detailMarkup(st) + '</div>' +
          '<div class="panel-h">图形过滤器 <span class="hint">WebVOWL Controls</span></div>' +
            '<div class="panel-b" id="onto-filters">' + filterMarkup(st) + '</div>' +
          '<div class="panel-h">推理控制台 <span class="hint">Reasoner</span></div>' +
            '<div class="panel-b" id="onto-reason">' + reasonMarkup(st) + '</div>' +
          '<div class="panel-h">组成要素覆盖度</div>' +
            '<div class="panel-b" id="onto-cov">' + coverageMarkup(st) + '</div>' +
          '<div class="panel-h">推理 / 变更日志</div>' +
            '<div class="panel-b"><div class="onto-log" id="onto-log">' + st.log.map(function (l) {
              return '<div>' + esc(l) + '</div>';
            }).join('') + '</div></div>',
        status:
          '<span>空间 <b id="onto-s-space">' + esc(W.spacesOf('onto')[st.space].name) + '</b></span>' +
          '<span>本体 <b id="onto-s-name">' + esc((currentAsset(st) || {}).name || '') + '</b></span>' +
          '<span>文件 <b id="onto-s-file">' + esc((currentAsset(st) || {}).file || '') + '</b></span>' +
          '<span>类 <b id="onto-s-classes">' + classesOf(st).length + '</b></span>' +
          '<span>公理 <b>11</b></span><span>规则 <b id="onto-s-rules">' + rulesOf(st).length + '</b></span><span>事件 <b>6</b></span>' +
          '<span>版本 <b id="onto-s-ver">' + esc((currentAsset(st) || {}).ver || '') + '</b></span>' +
          '<span class="sp"><span class="dot" style="background:#16a34a"></span> 一致 · ' + esc(st.reasoner) + '</span>'
      });
    },
    mount: function (root) {
      var st = stateOf(root);

      W.delegate(root, 'click', '[data-oasset]', function (e, t) {
        switchAsset(root, st, st.space, +t.getAttribute('data-oasset'));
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
        W.manageOrNavigate(t.getAttribute('data-ctx-type') || 'onto', st.space, st.asset, act);
      });
      W.delegate(root, 'click', '[data-ctx-spaceact]', function (e, t) {
        st.spaceForm = { mode: t.getAttribute('data-ctx-spaceact') === 'new' ? 'new' : 'edit', si: st.space };
        renderSpaceModal(root, st);
      });
      W.bindSpaceEditor(root, {
        container: '#onto-spacemodal', type: 'onto',
        onClose: function () { st.spaceForm = null; renderSpaceModal(root, st); },
        onDone: function (si, mode) {
          st.spaceForm = null;
          if (mode === 'new') switchAsset(root, st, si, 0);
          else refresh(root, st, true);
        }
      });

      W.delegate(root, 'click', '[data-mod]', function (e, t) {
        st.module = t.getAttribute('data-mod');
        pushLog(st, '切换工作区：' + modName(st.module));
        refresh(root, st, true);
      });
      W.delegate(root, 'click', '[data-step]', function (e, t) {
        st.step = +t.getAttribute('data-step');
        refresh(root, st, true);
        W.toast('流程阶段 ' + (st.step + 1) + '/7：' + PROCESS[st.step][0] + ' — ' + PROCESS[st.step][1]);
      });
      W.delegate(root, 'click', '[data-class]', function (e, t) {
        st.sel = t.getAttribute('data-class'); refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-vc]', function (e, t) {
        st.sel = t.getAttribute('data-vc'); refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-prop]', function (e, t) {
        st.sel = t.getAttribute('data-prop');
        if (st.module === 'events') st.eventSel = st.sel;
        refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-event]', function (e, t) {
        st.eventSel = t.getAttribute('data-event'); refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-ver]', function (e, t) {
        st.verSel = t.getAttribute('data-ver'); refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-layout]', function (e, t) {
        st.layout = t.getAttribute('data-layout'); refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-hierarchy]', function (e, t) {
        st.inferred = !st.inferred; refresh(root, st, false);
        W.toast(st.inferred ? '已切换到推断层级（inferred）' : '已切换到声明层级（asserted）');
      });
      W.delegate(root, 'click', '[data-propkind]', function (e, t) {
        st.propKind = t.getAttribute('data-propkind');
        st.sel = st.propKind === 'obj' ? 'hasAssessment' : 'name';
        refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-ruleview]', function (e, t) {
        st.ruleView = t.getAttribute('data-ruleview'); refresh(root, st, false);
      });
      W.delegate(root, 'click', '[data-axfilter]', function (e, t) {
        st.axiomFilter = t.getAttribute('data-axfilter'); refresh(root, st, false);
      });

      W.delegate(root, 'change', '[data-filter]', function (e, t) {
        st.filters[t.getAttribute('data-filter')] = t.checked; refresh(root, st, false);
      });
      W.delegate(root, 'change', '[data-filter-degree]', function (e, t) {
        st.degree = +t.value; refresh(root, st, false);
      });
      W.delegate(root, 'change', '[data-act="reasoner"]', function (e, t) {
        st.reasoner = t.value; pushLog(st, '切换推理机：' + st.reasoner); refresh(root, st, false);
      });
      W.delegate(root, 'change', '[data-rule-toggle]', function (e, t) {
        var r = RULES.filter(function (x) { return x.id === t.getAttribute('data-rule-toggle'); })[0];
        if (!r) return;
        r.on = t.checked;
        pushLog(st, (r.on ? '启用规则 ' : '停用规则 ') + r.id.toUpperCase(), r.on ? 'OK' : 'WARN');
        refresh(root, st, false);
        W.toast(r.id.toUpperCase() + (r.on ? ' 已启用，需重新推理' : ' 已停用，需重新推理'));
      });

      W.delegate(root, 'click', '[data-rule-edit]', function (e, t) {
        var id = t.getAttribute('data-rule-edit'), box = W.$(root, '[data-rule-editor="' + id + '"]');
        if (box) box.style.display = box.style.display === 'none' ? 'block' : 'none';
      });
      W.delegate(root, 'click', '[data-rule-cancel]', function (e, t) {
        var box = W.$(root, '[data-rule-editor="' + t.getAttribute('data-rule-cancel') + '"]');
        if (box) box.style.display = 'none';
      });
      W.delegate(root, 'click', '[data-rule-save]', function (e, t) {
        var id = t.getAttribute('data-rule-save');
        var inp = W.$(root, '[data-rule-input="' + id + '"]');
        var r = RULES.filter(function (x) { return x.id === id; })[0];
        if (inp && r && inp.value.trim()) {
          r.swrl = inp.value.trim();
          pushLog(st, '规则 ' + id.toUpperCase() + ' 表达式已更新', 'OK');
          refresh(root, st, false); W.toast('规则已保存 · 请重新运行推理');
        }
      });
      W.delegate(root, 'click', '[data-rule-test]', function (e, t) {
        var r = RULES.filter(function (x) { return x.id === t.getAttribute('data-rule-test'); })[0];
        if (r) W.toast(r.id.toUpperCase() + ' 单条测试：' + (r.on ? '命中 ' + r.hits + ' 次' : '已停用，未参与推理'));
      });

      W.delegate(root, 'click', '[data-env]', function (e, t) {
        st.env = st.env === 'staging' ? 'prod' : 'staging';
        var chip = W.$(root, '#onto-envchip');
        if (chip) {
          chip.textContent = st.env === 'staging' ? '测试环境' : '生产环境';
          chip.className = 'chip ' + (st.env === 'staging' ? 'orange' : 'green');
        }
        pushLog(st, '环境切换：' + (st.env === 'staging' ? '测试环境' : '生产环境'));
        refresh(root, st, false);
      });

      W.delegate(root, 'click', '[data-act]', function (e, t) {
        var a = t.getAttribute('data-act');
        if (a === 'reasoner' || a === 'ontology') return;
        if (a === 'validate') return W.toast('一致性校验通过 · SHACL 发现 2 项 Warning、0 项 Violation');
        if (a === 'check-rules') return W.toast('规则冲突检测：4 条启用规则中未发现前提重叠冲突');
        if (a === 'check-time') return W.toast('时序校验：e4 早于 v2.4 生效期，历史事件应使用 v2.3 规则解释');
        if (a === 'instance-check') return W.toast('实例检测完成：3 个个体一致，1 个待补值域');
        if (a === 'trace-event') return W.toast('事件链：AssessmentCreated → TierRecomputed → CycleStateChanged → ContraindicationRaised');
        if (a === 'add-axiom') return W.toast('打开公理编辑器：选择类型（SubClassOf / EquivalentClasses / DisjointClasses…）');
        if (a === 'add-prop') return W.toast('打开属性向导：填写 IRI / domain / range / 逻辑特征');
        if (a === 'add-rel') return W.toast('打开关系向导：定义方向、携带属性与传递性');
        if (a === 'add-func') return W.toast('新建函数：选择 OWL 复合关系或绑定外部 API');
        if (a === 'add-rule') return W.toast('新建规则：先写自然语言，再转换为 SWRL');
        if (a === 'goto-kg') return window.dispatchEvent(new CustomEvent('uiwb:goto', { detail: 'kg' }));
        if (a === 'rollback') return W.toast('已创建回滚任务：' + st.verSel + ' → 测试环境（demo 模拟）');
        if (a === 'release') {
          pushLog(st, '发布 ' + st.verSel + ' → 生产环境 · 实例迁移已排队', 'OK');
          refresh(root, st, false);
          return W.toast('已发布到生产环境 · 推理引擎热加载新版本');
        }
        if (a === 'commit') {
          var nv = decVer(versionsOf(st)[0].v, -1);
          var vk = st.space + ':' + st.asset;
          extraVersions[vk] = extraVersions[vk] || [];
          extraVersions[vk].unshift({ v: nv, t: '2026-12-01 14:28', who: '我', env: '测试环境', state: '验证中',
            diff: ['+ 本次会话新增的变更', '~ 待一致性检查通过后发布'], cur: false });
          st.verSel = nv; st.module = 'versions'; st.submitted = true;
          pushLog(st, '提交版本 ' + nv + ' → 测试环境', 'OK');
          refresh(root, st, true);
          return W.toast('已提交 ' + nv + ' · 正在测试环境跑一致性检查');
        }
        if (a === 'reason') {
          if (st.reasoning) return;
          st.reasoning = true; refresh(root, st, false);
          pushLog(st, st.reasoner + ' 开始推理…');
          var timer = setInterval(function () {
            if (!root.isConnected) { clearInterval(timer); st.reasoning = false; return; }
            st.reasoning = false; st.inferred = true; st.step = 4;
            pushLog(st, '一致性检查：consistent', 'OK');
            pushLog(st, '分类推理完成：+3 inferred subclasses', 'INFER');
            pushLog(st, 'SHACL：2 warnings（Value Range / Dependency）', 'WARN');
            clearInterval(timer); refresh(root, st, true);
            W.toast(st.reasoner + ' 推理完成 · 一致 · 新增 3 条推断子类');
          }, 900);
          return;
        }
      });
      pushLog(st, '已加载 9 经典组成要素 + 时间 / 版本扩展');
      refresh(root, st, true);
    },
    onShow: function (root) { refresh(root, stateOf(root), true); }
  });
})();
