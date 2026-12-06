/**
 * 轻量 Markdown 渲染（无第三方依赖）。
 * 先整体转义 HTML，再做有限的 Markdown 语法替换，避免 v-html 注入。
 */
function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function inline(s) {
  let t = escapeHtml(s)
  t = t.replace(/`([^`]+)`/g, '<code>$1</code>')
  t = t.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  t = t.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
  t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
  return t
}

function splitRow(line) {
  return line.replace(/^\s*\|/, '').replace(/\|\s*$/, '').split('|').map(c => c.trim())
}

function codeBlock(lang, code) {
  const cls = lang ? ` class="language-${escapeHtml(lang)}"` : ''
  return `<div class="md-code-block"><div class="md-code-head"><span>${lang ? escapeHtml(lang) : 'code'}</span>`
    + `<button type="button" class="md-code-copy" data-code="${encodeURIComponent(code)}">复制</button></div>`
    + `<pre><code${cls}>${escapeHtml(code)}</code></pre></div>`
}

export function renderMarkdown(src) {
  const lines = String(src || '').replace(/\r\n/g, '\n').split('\n')
  const out = []
  let code = null
  let list = null
  let paragraph = []

  const flushParagraph = () => {
    if (!paragraph.length) return
    out.push('<p>' + paragraph.map(inline).join('<br>') + '</p>')
    paragraph = []
  }
  const closeList = () => {
    if (list) { out.push(`</${list}>`); list = null }
  }
  const openList = (tag) => {
    if (list !== tag) { closeList(); out.push(`<${tag}>`); list = tag }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const fence = line.match(/^\s*```(\w*)\s*$/)
    if (fence) {
      flushParagraph(); closeList()
      if (code === null) {
        code = { lang: fence[1] || '', buf: [] }
      } else {
        out.push(codeBlock(code.lang, code.buf.join('\n')))
        code = null
      }
      continue
    }
    if (code !== null) { code.buf.push(line); continue }

    // 表格：当前行含 |，下一行是 |---| 分隔行
    if (line.includes('|') && i + 1 < lines.length && /^\s*\|?[\s:|-]+\|[\s:|-]*$/.test(lines[i + 1])) {
      flushParagraph(); closeList()
      const head = splitRow(line)
      const alignLine = lines[i + 1]
      const aligns = splitRow(alignLine).map(c => c.startsWith(':') && c.endsWith(':') ? 'center' : c.endsWith(':') ? 'right' : 'left')
      const rows = []
      let j = i + 2
      while (j < lines.length && lines[j].includes('|') && lines[j].trim()) {
        rows.push(splitRow(lines[j])); j++
      }
      out.push('<div class="md-table-wrap"><table><thead><tr>' + head.map((c, k) => `<th style="text-align:${aligns[k] || 'left'}">${inline(c)}</th>`).join('') + '</tr></thead><tbody>'
        + rows.map(r => '<tr>' + r.map((c, k) => `<td style="text-align:${aligns[k] || 'left'}">${inline(c)}</td>`).join('') + '</tr>').join('')
        + '</tbody></table></div>')
      i = j - 1
      continue
    }

    if (!line.trim()) { flushParagraph(); closeList(); continue }

    const heading = line.match(/^(#{1,6})\s+(.+)$/)
    if (heading) {
      flushParagraph(); closeList()
      const level = Math.min(6, heading[1].length + 2)
      out.push(`<h${level}>${inline(heading[2])}</h${level}>`)
      continue
    }
    if (/^\s*(---+|\*\*\*+)\s*$/.test(line)) { flushParagraph(); closeList(); out.push('<hr>'); continue }
    if (/^\s*>\s?/.test(line)) {
      flushParagraph(); closeList()
      out.push(`<blockquote>${inline(line.replace(/^\s*>\s?/, ''))}</blockquote>`)
      continue
    }
    const ul = line.match(/^\s*[-*+]\s+(.+)$/)
    if (ul) { flushParagraph(); openList('ul'); out.push(`<li>${inline(ul[1])}</li>`); continue }
    const ol = line.match(/^\s*\d+\.\s+(.+)$/)
    if (ol) { flushParagraph(); openList('ol'); out.push(`<li>${inline(ol[1])}</li>`); continue }

    closeList()
    paragraph.push(line)
  }
  flushParagraph(); closeList()
  if (code) out.push(codeBlock(code.lang, code.buf.join('\n')))
  return out.join('')
}
