/**
 * 香港金融法规条文提取（浏览器 DOM 路径）。
 *
 * 香港电子版香港法例是 JS 渲染 SPA，本脚本在页面内按官方 hklm_* DOM 结构
 * 逐条提取「第X部/章/節 → 第X條」，并输出 JSON 供 Python 侧转成模块。
 *
 * 站点 DOM 规律（实测）：
 *   - 每个 <div class="hklm_main"> 是一个独立片段
 *   - 片段内含 hklm_part（部/章）或 hklm_section（条），按文档顺序即条文顺序
 *   - section 的包装器 class 为 "blgm wrapping-ancestor hklm_part"，
 *     不能用 class 是否含 hklm_part 来判断类型，需用 querySelector 精确匹配
 *
 * 用法：node hk_extract.js <cap> <outfile.json>
 */
const fs = require('fs')
const { chromium } = require(process.env.PW_PATH ||
  '/Users/wanzenggui/.npm/_npx/3d55143a3497ce4a/node_modules/playwright')
const CHROME = process.env.CHROME_PATH ||
  '/Users/wanzenggui/Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'

const UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 ' +
  '(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36'

/* 页面内执行：按 hklm_main 顺序提取条文与所属部/章/节 */
const EXTRACT = `(() => {
  const T = (el) => el ? (el.textContent || '').replace(/\\s+/g, ' ').trim() : ''
  const direct = (el, cls) => {
    if (!el) return null
    for (let i = 0; i < el.children.length; i++) {
      if (el.children[i].classList.contains(cls)) return el.children[i]
    }
    return null
  }
  const mains = document.querySelectorAll('.hklm_main')
  const res = []
  let curPart = '', curDiv = ''
  for (const m of mains) {
    const sec = m.querySelector('.hklm_section')
    if (sec) {
      const c = sec.cloneNode(true)
      c.querySelectorAll('.hklm_num,.hklm_heading').forEach(n => n.remove())
      let head = T(direct(sec, 'hklm_heading'))
      let body = (c.textContent || '').replace(/[ \\t]+/g, ' ')
        .replace(/\\n{3,}/g, '\\n\\n').trim()
      // no_header 型条文（多为附表条文）：正文全部写在 heading 内
      if (!body && sec.classList.contains('no_header')) {
        body = head
        head = ''
      }
      res.push({
        no: T(direct(sec, 'hklm_num')).replace(/\\.$/, ''),
        head: head,
        chapter: (curPart && curDiv) ? (curPart + ' / ' + curDiv) : (curPart || curDiv),
        text: body
      })
      continue
    }
    const div = m.querySelector('.hklm_division')
    if (div) {
      const d = (T(direct(div, 'hklm_num')) + ' ' + T(direct(div, 'hklm_heading'))).trim()
      curDiv = d
      continue
    }
    const part = m.querySelector('.hklm_part')
    if (part) {
      curPart = (T(direct(part, 'hklm_num')) + ' ' + T(direct(part, 'hklm_heading'))).trim()
      curDiv = ''
      continue
    }
  }
  return res
})()`

async function main () {
  const cap = process.argv[2]
  const out = process.argv[3]
  if (!cap || !out) { console.error('用法: node hk_extract.js <cap> <outfile.json>'); process.exit(1) }

  const browser = await chromium.launch({ headless: true, executablePath: CHROME })
  const ctx = await browser.newContext({ userAgent: UA, locale: 'zh-HK' })
  const page = await ctx.newPage()
  await page.goto(`https://www.elegislation.gov.hk/hk/cap${cap}`,
    { waitUntil: 'domcontentloaded', timeout: 120000 })
  // 等正文渲染（hklm_main 数量稳定）
  let last = 0
  for (let i = 0; i < 60; i++) {
    await page.waitForTimeout(800)
    const n = await page.evaluate(() => document.querySelectorAll('.hklm_main').length)
    if (n > 5 && n === last) break
    last = n
  }
  // 站点有自动跳转（checkClientConfig），可能销毁执行上下文，需重试
  let sections = []
  for (let attempt = 0; attempt < 6; attempt++) {
    try {
      sections = await page.evaluate(EXTRACT)
      if (sections.length > 0) break
    } catch (e) {
      // 上下文被销毁：重新导航并等待
      await page.waitForTimeout(1500)
      try {
        await page.goto(`https://www.elegislation.gov.hk/hk/cap${cap}`,
          { waitUntil: 'domcontentloaded', timeout: 120000 })
      } catch (_) { /* 继续重试 */ }
      await page.waitForTimeout(3000)
    }
  }
  await browser.close()
  fs.writeFileSync(out, JSON.stringify({ cap, url: `https://www.elegislation.gov.hk/hk/cap${cap}`, sections }))
  console.log(`cap${cap}: ${sections.length} 条`)
  if (!sections.length) process.exit(2)
}

main().catch(e => { console.error('ERR', e.message); process.exit(1) })
