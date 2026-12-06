/**
 * 模型厂商 Logo 列表。
 * 图片 Logo 来源：用户参考图裁剪 + OpenRouter 官方品牌 SVG，
 * 统一放在 src/assets/vendor-logos 下；未收录的厂商使用内置 SVG / 文字标识兜底。
 * 新增厂商时：在这里登记图片或 SVG，并在 ALIASES 里加别名即可。
 */

import anthropic from '../assets/vendor-logos/anthropic.png'
import chatglm from '../assets/vendor-logos/chatglm.png'
import databricks from '../assets/vendor-logos/databricks.png'
import doubao from '../assets/vendor-logos/doubao.png'
import gemini from '../assets/vendor-logos/gemini.png'
import gemma from '../assets/vendor-logos/gemma.png'
import hunyuan from '../assets/vendor-logos/hunyuan.png'
import llama from '../assets/vendor-logos/llama.png'
import mistral from '../assets/vendor-logos/mistral.png'
import nemotron from '../assets/vendor-logos/nemotron.png'
import openai from '../assets/vendor-logos/openai.png'
import phi3 from '../assets/vendor-logos/phi3.png'
import qwen from '../assets/vendor-logos/qwen.png'
import qwen25 from '../assets/vendor-logos/qwen25.png'
import reka from '../assets/vendor-logos/reka.png'
import wenxin from '../assets/vendor-logos/wenxin.png'
import xinghuo from '../assets/vendor-logos/xinghuo.png'
import zhipu from '../assets/vendor-logos/zhipu.png'

// OpenRouter 官方品牌 Logo（热门云端模型厂商）
import antdigital from '../assets/vendor-logos/antdigital.svg'
import inclusionai from '../assets/vendor-logos/inclusionai.svg'
import bytedance from '../assets/vendor-logos/bytedance.svg'
import upstage from '../assets/vendor-logos/upstage.svg'
import xiaomiLogo from '../assets/vendor-logos/xiaomi.svg'
import thinkingmachines from '../assets/vendor-logos/thinkingmachines.svg'
import radixark from '../assets/vendor-logos/radixark.svg'
import perplexity from '../assets/vendor-logos/perplexity.svg'
import baseten from '../assets/vendor-logos/baseten.svg'
import heygen from '../assets/vendor-logos/heygen.svg'

const svg = (body, viewBox = '0 0 24 24') =>
  `<svg viewBox="${viewBox}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`

const img = (name, src) => ({ name, img: src, html: '' })
/** 多色品牌标识：颜色写在 SVG 内部，背景色只负责承载 */
const colored = (body, viewBox = '0 0 24 24') =>
  `<svg viewBox="${viewBox}">${body}</svg>`

export const VENDOR_LOGOS = {
  // 参考图裁剪的真实 Logo
  openai: img('OpenAI / ChatGPT', openai),
  gemini: img('Gemini', gemini),
  anthropic: img('Anthropic', anthropic),
  deepseek: {
    name: 'DeepSeek',
    bg: '#4f6bff',
    fg: '#fff',
    html: colored('<path d="M3.5 14.5c2.8-4.6 6.8-6.5 11.5-5.6 2.4.5 4.3 2 5 4.1-2.8 2.6-6.6 3.8-10.6 3-2.4-.5-4.5-1-5.9-.9z" fill="#fff"/><path d="M14.5 9.2c1.2-1.8 2.8-2.4 4.8-2.2-1.2 1-1.6 2-1.5 3.2" fill="#fff"/><circle cx="15" cy="13" r="1" fill="#4f6bff"/><path d="M6 11c2-2.8 5.5-4.2 9-3.8" stroke="#fff" stroke-width="1.3" fill="none" stroke-linecap="round"/>')
  },
  zhipu: img('智谱清言 / ChatGLM', zhipu),
  chatglm: img('ChatGLM', chatglm),
  qwen: img('通义千问 / Qwen', qwen),
  qwen25: img('Qwen2.5', qwen25),
  wenxin: img('文心一言', wenxin),
  hunyuan: img('腾讯混元', hunyuan),
  xinghuo: img('讯飞星火', xinghuo),
  doubao: img('豆包大模型', doubao),
  mistral: img('Mistral AI', mistral),
  llama: img('LLaMA', llama),
  gemma: img('Gemma', gemma),
  phi3: img('Phi-3', phi3),
  databricks: img('Databricks', databricks),
  reka: img('Reka', reka),
  nemotron: img('Nemotron', nemotron),

  // OpenRouter 官方品牌 Logo：热门云端模型厂商
  antdigital: img('Ant Digital', antdigital),
  inclusionai: img('inclusionAI', inclusionai),
  bytedance: img('ByteDance Seed', bytedance),
  upstage: img('Upstage', upstage),
  thinkingmachines: img('Thinking Machines', thinkingmachines),
  radixark: img('RadixArk', radixark),
  perplexity: img('Perplexity', perplexity),
  baseten: img('Baseten', baseten),
  heygen: img('HeyGen', heygen),

  // 参考图中没有、当前项目仍在使用的厂商标识
  ollama: {
    name: 'Ollama',
    bg: '#ffffff',
    fg: '#111827',
    border: '1px solid #e5e8ef',
    html: svg('<path d="M7.4 8.2c0-2 .7-3.6 1.6-3.6s1.4 1.3 1.4 3"/><path d="M13.6 7.6c0-2 .7-3.4 1.6-3.4s1.4 1.3 1.4 3"/><path d="M6.6 8.6c-1.6 1-2.2 3-1.6 5 .5 1.6 1.3 3 1.3 4.4M17.4 8.6c1.6 1 2.2 3 1.6 5-.5 1.6-1.3 3-1.3 4.4"/><path d="M7.5 8.6c1.3-1.3 3.8-1.5 5.3-.5 1.8 1.2 2.6 2.8 2.6 4.9 0 2.2-1.2 4.3-3 5.2-1.6.8-3.8.7-5.1-.4-1.8-1.5-2.2-3.4-1.7-5.5.4-1.8 1.1-2.9 1.9-3.7z"/><circle cx="9.8" cy="12" r=".8" fill="currentColor" stroke="none"/><circle cx="14.4" cy="12" r=".8" fill="currentColor" stroke="none"/><ellipse cx="12.1" cy="14.5" rx="1.6" ry="1.1" fill="currentColor" stroke="none"/><path d="M11.7 14.5h.8" stroke="#fff" stroke-width=".8"/>')
  },
  anythingllm: {
    name: 'AnythingLLM',
    bg: '#ffffff',
    fg: '#111827',
    border: '1px solid #e5e8ef',
    html: svg('<path d="M4 7h4l4 5 4-5h4v10h-4l-4-5-4 5H4z" fill="currentColor" stroke="none"/>')
  },
  genai: {
    name: 'GenAI Studio',
    bg: '#111827',
    html: svg('<path d="M18.5 8.5A7 7 0 1 0 19 14"/><path d="M19 5v4h-4"/>')
  },
  mlx: {
    name: 'MLX',
    bg: '#2f6fed',
    html: '<span class="vendor-logo-text">MLX</span>'
  },
  omlx: {
    name: 'oMLX',
    bg: '#0f172a',
    html: '<span class="vendor-logo-text">oMLX</span>'
  },
  local: {
    name: '本地',
    bg: '#d97706',
    html: '<span class="vendor-logo-text">本地</span>'
  },
  kimi: {
    name: '月之暗面 / Kimi',
    bg: '#0f172a',
    html: '<span class="vendor-logo-text">K</span>'
  },
  minimax: {
    name: 'MiniMax',
    bg: '#e11d8f',
    html: svg('<path d="M4 12h2l2-5 3 10 3-8 2 5h4"/>')
  },
  xiaomi: img('小米 / Xiaomi', xiaomiLogo),
  jd: {
    name: '京东',
    bg: '#e1251b',
    html: '<span class="vendor-logo-text">京东</span>'
  },
  yuanbao: {
    name: '元宝',
    bg: '#16a34a',
    html: colored('<circle cx="12" cy="12" r="8" fill="#fff"/><path d="M15 9c-1-1.5-4-1.5-4 .5s4 1.5 4 3.5-3 2-4 .5" stroke="#16a34a" stroke-width="1.8" fill="none" stroke-linecap="round"/>')
  }
}

const ALIASES = {
  'openai': 'openai', 'chatgpt': 'openai',
  'gemini': 'gemini', '谷歌': 'gemini', 'google': 'gemini',
  'anthropic': 'anthropic',
  'deepseek': 'deepseek', '深度求索': 'deepseek',
  'zhipu': 'zhipu', '智谱': 'zhipu', '智谱 ai': 'zhipu', '智谱清言': 'zhipu', 'zhipuai': 'zhipu',
  'chatglm': 'chatglm', 'glm': 'chatglm', 'glm-130b': 'chatglm',
  'qwen': 'qwen', '千问': 'qwen', '通义千问': 'qwen', '阿里': 'qwen', '阿里巴巴': 'qwen',
  'qwen2.5': 'qwen25', 'qwen 2.5': 'qwen25',
  '文心一言': 'wenxin', '文心': 'wenxin', 'ernie bot': 'wenxin', '百度': 'wenxin',
  '腾讯混元': 'hunyuan', '混元': 'hunyuan', 'tencent': 'hunyuan',
  '讯飞星火': 'xinghuo', '星火': 'xinghuo', 'iflytek': 'xinghuo',
  '豆包': 'doubao', '豆包大模型': 'doubao',
  'bytedance': 'bytedance', 'bytedance seed': 'bytedance', '字节跳动': 'bytedance', '字节': 'bytedance',
  'mistral': 'mistral', 'mistral ai': 'mistral',
  'llama': 'llama', 'gemma': 'gemma', 'phi-3': 'phi3', 'phi3': 'phi3',
  'databricks': 'databricks', 'reka': 'reka', 'nemotron': 'nemotron', 'nemotron-4': 'nemotron',
  'ant digital': 'antdigital', 'antdigital': 'antdigital', '蚂蚁': 'antdigital', '蚂蚁集团': 'antdigital', '蚂蚁数字': 'antdigital',
  'inclusionai': 'inclusionai', 'inclusion ai': 'inclusionai',
  'upstage': 'upstage',
  'thinking machines': 'thinkingmachines', 'thinkingmachines': 'thinkingmachines',
  'radixark': 'radixark',
  'perplexity': 'perplexity',
  'baseten': 'baseten',
  'heygen': 'heygen',
  'ollama': 'ollama', '本地 ollama': 'ollama',
  'anythingllm': 'anythingllm', 'anything llm': 'anythingllm',
  'genai studio': 'genai', 'genai': 'genai',
  'mlx': 'mlx',
  'omlx': 'omlx', '本地 omlx': 'omlx',
  '本地': 'local', 'local': 'local',
  '月之暗面': 'kimi', 'kimi': 'kimi',
  'minimax': 'minimax', 'mini max': 'minimax',
  '小米': 'xiaomi', 'xiaomi': 'xiaomi',
  '京东': 'jd', 'jd': 'jd',
  '元宝': 'yuanbao', '腾讯': 'yuanbao'
}

const FALLBACK_COLORS = ['#e8562f', '#2f6fed', '#111827', '#0f9d67', '#c2410c', '#0891b2', '#7c3aed', '#b45309']

function normalize(name) {
  return String(name || '').trim().toLowerCase().replace(/\s+/g, ' ')
}

export function vendorLogo(name) {
  const key = normalize(name)
  if (VENDOR_LOGOS[key]) return VENDOR_LOGOS[key]
  if (ALIASES[key] && VENDOR_LOGOS[ALIASES[key]]) return VENDOR_LOGOS[ALIASES[key]]

  for (const [alias, target] of Object.entries(ALIASES)) {
    if (key.includes(alias) && VENDOR_LOGOS[target]) return VENDOR_LOGOS[target]
  }

  // 未知厂商兜底：中文优先显示首个汉字，英文只显示首字母，避免展示长串缩写。
  const raw = String(name || '?').trim()
  const mark = /[\u4e00-\u9fa5]/.test(raw)
    ? raw.match(/[\u4e00-\u9fa5]/)?.[0] || raw.slice(0, 1)
    : raw.slice(0, 1).toUpperCase()
  let hash = 0
  for (let i = 0; i < raw.length; i++) hash = (hash * 31 + raw.charCodeAt(i)) >>> 0
  return { name: raw, bg: FALLBACK_COLORS[hash % FALLBACK_COLORS.length], html: `<span class="vendor-logo-text">${mark}</span>` }
}

export function vendorLogoStyle(name) {
  const logo = vendorLogo(name)
  if (logo.img) return { background: '#fff', border: '1px solid #e5e8ef' }
  const style = { background: logo.bg, color: logo.fg || '#fff' }
  if (logo.border) style.border = logo.border
  return style
}

export function vendorLogoImage(name) {
  return vendorLogo(name).img || ''
}

export function vendorLogoHtml(name) {
  return vendorLogo(name).html || ''
}
