/**
 * 新加坡法规条文提取（浏览器 DOM 路径）。
 *
 * 新加坡法律官方站点 Singapore Statutes Online (SSO) 是 JS 渲染，
 * 需打开全文视图 ?WholeDoc=1 才能拿到条文正文。
 *
 * DOM 结构（实测）：
 *   div.body > table > tbody > tr > td.part      —— 部（PART N）
 *     ├─ div.partNo                              —— "PART 1"
 *     ├─ table                                   —— 部标题 "PRELIMINARY"
 *     ├─ div.division                            —— 节（Division 1 — ...）
 *     │   ├─ table                               —— 节标题
 *     │   ├─ div.amendNote                        —— 修订标记 [5/2016]
 *     │   ├─ div.prov1 > td.prov1Hdr + td.prov1Txt   —— 条（标题 + 正文）
 *     │   └─ div.prov2 > td.prov2Hdr + td.prov2Txt   —— 次级条
 *     ├─ div.prov1Rep > td.prov1RepText           —— 已废止条
 *     └─ div.prov1                               —— 条
 *
 * 抽取结果按文档顺序累积 curPart / curDiv，输出：
 *   [{ no, head, chapter, text }, ...]
 *
 * 用法：node sg_extract.js <outfile.json>   （环境变量 SG_ACT_ID 指定 Act ID）
 */
const fs = require('fs')
const { chromium } = require(process.env.PW_PATH ||
  '/Users/wanzenggui/.npm/_npx/3d55143a3497ce4a/node_modules/playwright')
const CHROME = process.env.CHROME_PATH ||
  '/Users/wanzenggui/Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'

const UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 ' +
  '(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36'

/* 页面内执行：按 td.part / div.division / div.prov* 顺序提取条文与所属部/节 */
const EXTRACT = `(() => {
  const T = (el) => el ? (el.textContent || '').replace(/[\\u00a0\\s]+/g, ' ').trim() : ''
  const body = document.querySelector('.body')
  if (!body) return []
  const res = []
  let curPart = '', curDiv = ''
  const push = (no, head, text) => {
    const chapter = (curPart && curDiv) ? (curPart + ' / ' + curDiv) : (curPart || curDiv)
    res.push({ no: no, head: head, chapter: chapter, text: text })
  }
  // 条号：正文首部 <strong>1.</strong> 优先，其次 "55B.—(1)" 形态
  const numOf = (td) => {
    if (!td) return ''
    const strong = td.querySelector('strong')
    if (strong) {
      const t = T(strong).replace(/\\.$/, '')
      if (/^[0-9]+[A-Za-z]*$/.test(t)) return t
    }
    const t = T(td)
    const m = t.match(/^([0-9]+[A-Za-z]*)\\s*[\\u2014\\u2013.\\-]/)
    if (m) return m[1]
    return ''
  }
  const bodyOf = (td) => {
    if (!td) return ''
    const c = td.cloneNode(true)
    return (c.textContent || '').replace(/[\\u00a0\\t]+/g, ' ')
      .replace(/\\n{3,}/g, '\\n\\n').trim()
  }
  // 取容器里第一个「非编号」文本作为标题（跳过 partNo / amendNote）
  const titleOf = (el, skipCls) => {
    for (const k of Array.from(el.children)) {
      const kc = ((typeof k.className === 'string') ? k.className : '').split(' ')
      if (skipCls.some(c => kc.includes(c))) continue
      if (kc.includes('prov1') || kc.includes('prov2') || kc.includes('prov1Rep')) break
      const t = T(k)
      if (t) return t
    }
    return ''
  }
  const walk = (el) => {
    for (const child of Array.from(el.children)) {
      const cl = ((typeof child.className === 'string') ? child.className : '').split(' ')
      // td.part（部，TD）与 div.division（节，DIV）
      if (cl.includes('part')) {
        const partNo = T(child.querySelector('.partNo'))
        curPart = (partNo + ' ' + titleOf(child, ['partNo'])).trim()
        curDiv = ''
        walk(child); continue
      }
      if (cl.includes('division')) {
        curDiv = titleOf(child, ['amendNote'])
        walk(child); continue
      }
      if (cl.includes('prov1')) {
        const txt = child.querySelector('.prov1Txt')
        push(numOf(txt), T(child.querySelector('.prov1Hdr')), bodyOf(txt))
        walk(child); continue
      }
      if (cl.includes('prov1Rep')) {
        const txt = child.querySelector('.prov1RepText')
        push(numOf(txt), T(child.querySelector('.prov1Hdr')), bodyOf(txt))
        walk(child); continue
      }
      if (cl.includes('prov2')) {
        const txt = child.querySelector('.prov2Txt')
        push(numOf(txt), T(child.querySelector('.prov2Hdr')), bodyOf(txt))
        walk(child); continue
      }
      walk(child)
    }
  }
  walk(body)
  return res
})()`

async function main () {
  const out = process.argv[2]
  if (!out) { console.error('用法: node sg_extract.js <outfile.json>'); process.exit(1) }
  const browser = await chromium.launch({ headless: true, executablePath: CHROME })
  const ctx = await browser.newContext({ userAgent: UA, locale: 'en-SG' })
  const page = await ctx.newPage()
  const id = process.env.SG_ACT_ID || 'BA1970'
  await page.goto(`https://sso.agc.gov.sg/Act/${id}?WholeDoc=1`,
    { waitUntil: 'domcontentloaded', timeout: 120000 })
  await page.waitForTimeout(3000)
  let sections = []
  try {
    sections = await page.evaluate(EXTRACT)
  } catch (e) {
    console.error('ERR', e.message)
  }
  await browser.close()
  fs.writeFileSync(out, JSON.stringify({ result: { type: 'string', value: JSON.stringify(sections) } }))
  console.log(`${id}: ${sections.length} 条`)
  if (!sections.length) process.exit(2)
}

main().catch(e => { console.error('ERR', e.message); process.exit(1) })
