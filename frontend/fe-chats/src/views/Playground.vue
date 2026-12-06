<template>
  <div class="pg">
    <div class="page-header">
      <div>
        <div class="page-title">体验中心</div>
        <div class="page-subtitle">直连模型路由 jv-genai-router，真实推理 · 轮次自动保存</div>
      </div>
      <div class="page-actions mode-tabs">
        <button class="mode-tab" :class="{ active: mode === 'chat' }" @click="switchMode('chat')">聊天模式</button>
        <button class="mode-tab" :class="{ active: mode === 'debug' }" @click="switchMode('debug')">调试模式</button>
        <button class="mode-tab" :class="{ active: mode === 'special' }" @click="switchMode('special')">特殊模式</button>
      </div>
    </div>

    <div class="chat-layout">
      <!-- ===== 左侧：会话 + 配置 ===== -->
      <aside class="chat-side" :class="{ collapsed: sideCollapsed }">
        <div class="chat-side-block">
          <div class="side-head-row">
            <button class="side-toggle" :title="sideCollapsed ? '展开会话栏' : '收起会话栏'" @click="sideCollapsed = !sideCollapsed">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline :points="sideCollapsed ? '9 6 15 12 9 18' : '15 6 9 12 15 18'" />
              </svg>
            </button>
            <button v-show="!sideCollapsed" class="new-chat-btn" @click="newChat">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
              新建对话
            </button>
          </div>
          <div v-show="!sideCollapsed" class="side-expand-body">
            <input v-model="sessionSearch" class="session-search" placeholder="搜索会话标题…" />
            <div class="session-list">
              <template v-for="g in groupedSessions" :key="g.label">
                <div v-if="g.items.length" class="session-group-label">{{ g.label }}</div>
                <div v-for="ses in g.items" :key="ses.id" class="session-item2" :class="{ active: currentId === ses.id }" @click="pick(ses)">
                  <span v-if="ses.pinned" class="session-pin" title="已置顶">
                    <svg viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6l-1 6 4 3v2H6v-2l4-3z"/><path d="M12 14v7"/></svg>
                  </span>
                  <input v-if="renameId === ses.id" v-model="renameText" class="session-rename-input"
                         @click.stop @keyup.enter="confirmRename" @keyup.esc="renameId = null" @blur="confirmRename" />
                  <span v-else class="session-title">{{ ses.title }}</span>
                  <button class="session-more" data-tip="更多" @click.stop="openSessionMenu(ses, $event)">
                    <svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></svg>
                  </button>
                  <div v-if="sessionMenu && sessionMenu.id === ses.id" class="session-menu"
                       :style="{ left: sessionMenu.x + 'px', top: sessionMenu.y + 'px' }" @click.stop>
                    <button class="session-menu-item" @click="startRename(ses)">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2 2 0 0 1 3 3L8 18l-4 1 1-4z"/></svg>
                      编辑名称
                    </button>
                    <button class="session-menu-item" @click="exportSession(ses, 'md')">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0 4-4m-4 4-4-4"/><path d="M4 17v3h16v-3"/></svg>
                      导出 Markdown
                    </button>
                    <button class="session-menu-item" @click="exportSession(ses, 'json')">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3H7a2 2 0 0 0-2 2v4l-2 3 2 3v4a2 2 0 0 0 2 2h1"/><path d="M16 3h1a2 2 0 0 1 2 2v4l2 3-2 3v4a2 2 0 0 1-2 2h-1"/></svg>
                      导出 JSON
                    </button>
                    <button class="session-menu-item" @click="togglePin(ses)">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6l-1 6 4 3v2H6v-2l4-3z"/><path d="M12 14v7"/></svg>
                      {{ ses.pinned ? '取消置顶' : '置顶' }}
                    </button>
                    <button class="session-menu-item danger" @click="removeSession(ses)">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/></svg>
                      删除
                    </button>
                  </div>
                </div>
              </template>
              <div v-if="!filteredSessions.length" class="side-empty">暂无历史 · 发送后自动保存</div>
            </div>
          </div>
        </div>
      </aside>

      <!-- ===== 主区 ===== -->
      <div class="chat-main" :class="{ 'debug-with-dock': mode === 'debug' && debugDockOpen }">
        <!-- 特殊模式：与聊天/调试一致——上方响应区，下方输入区 -->
        <template v-if="mode === 'special'">
          <div class="special-wrap">
            <div class="special-resp">
              <div v-if="specialResp" class="special-resp-head">
                <span class="tag" :class="specialStatus === 'OK' ? 'tag-success' : 'tag-danger'">{{ specialStatus }}</span>
                <span class="text-xs muted">响应</span>
                <span v-if="specialMeta.cost > 0" class="msg-stat">¥{{ specialMeta.cost.toFixed(4) }}</span>
                <button v-if="specialMeta.traceId" class="msg-log-link" @click="goUsageLogs(specialMeta.traceId)">日志</button>
                <span class="special-view-switch">
                  <button :class="{ active: specialView === 'visual' }" @click="specialView = 'visual'">可视化</button>
                  <button :class="{ active: specialView === 'raw' }" @click="specialView = 'raw'">Raw JSON</button>
                </span>
              </div>
              <template v-if="specialResp && specialView === 'visual' && specialVisualKind">
                <div v-if="specialVisualKind === 'jev'" class="viz-grid">
                  <div v-for="(ans, qid) in specialParsed.answers" :key="qid" class="viz-card">
                    <div class="viz-card-head">{{ qid }} <span class="text-xs muted">{{ ans.type }}</span></div>
                    <div v-if="ans.probabilities" class="viz-bars">
                      <div v-for="(p, k) in ans.probabilities" :key="k" class="viz-bar-row">
                        <span class="viz-bar-label">{{ k }}</span>
                        <span class="viz-bar-track"><i :style="{ width: (Number(p) * 100).toFixed(1) + '%' }"></i></span>
                        <span class="viz-bar-value">{{ Number(p).toFixed(3) }}</span>
                      </div>
                    </div>
                    <div v-else class="viz-value">{{ ans.noul != null ? ans.noul : ans.score }}</div>
                  </div>
                </div>
                <div v-else-if="specialVisualKind === 'embedding'" class="viz-card">
                  <div class="viz-card-head">向量预览</div>
                  <div class="text-xs muted">维度 {{ embeddingRows[0]?.embedding?.length || 0 }} · 输入 {{ embeddingRows.length }} · Token {{ specialParsed.usage?.prompt_tokens || 0 }}</div>
                  <div v-for="row in embeddingRows" :key="row.label" class="embedding-row">
                    <span class="viz-bar-label" :title="row.label">{{ row.label }}</span>
                    <span class="viz-vector">{{ row.embedding.slice(0, 10).map(v => v.toFixed(4)).join(', ') }}</span>
                  </div>
                  <div v-if="embeddingMatrix.length > 1" class="sim-matrix-wrap">
                    <div class="drawer-section-title" style="margin-top:10px;">余弦相似度矩阵</div>
                    <table class="sim-matrix">
                      <thead><tr><th></th><th v-for="row in embeddingRows" :key="'h-' + row.label" :title="row.label">{{ row.short }}</th></tr></thead>
                      <tbody>
                        <tr v-for="(row, i) in embeddingRows" :key="'r-' + row.label">
                          <th :title="row.label">{{ row.short }}</th>
                          <td v-for="(score, j) in embeddingMatrix[i]" :key="j" :class="{ diagonal: i === j }">{{ score.toFixed(3) }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
                <div v-else-if="specialVisualKind === 'rerank'" class="viz-card">
                  <div v-for="(r, i) in (specialParsed.data || specialParsed.results || [])" :key="i" class="viz-bar-row">
                    <span class="viz-bar-label">{{ r.document || r.text || ('#' + (i + 1)) }}</span>
                    <span class="viz-bar-track"><i :style="{ width: Math.max(0, Math.min(100, Number(r.score) * 100)).toFixed(1) + '%' }"></i></span>
                    <span class="viz-bar-value">{{ Number(r.score).toFixed(4) }}</span>
                  </div>
                </div>
              </template>
              <pre v-else-if="specialResp" class="special-json">{{ specialResp }}</pre>
              <div v-else class="chat-welcome special-empty">
                <div class="welcome-badge">GenAI Studio</div>
                <h3>特殊模型请求</h3>
                <p class="muted">选择模型与接口路径，编辑请求体后发送</p>
              </div>
            </div>
            <div class="special-input">
              <div class="input-toolbar">
                <GwSelect v-model="selSpecialModel" class="model-select" :options="specialModelOptions" searchable fixed drop-up placeholder="选择特殊模型" />
                <label class="stream-toggle" title="请求体注入 stream:true，SSE 帧聚合后展示（仅 chat/completions 类接口支持）">
                  <input type="checkbox" v-model="streamOn"/> 流式返回
                </label>
                <button class="stream-toggle" title="生成可复制的调用代码" @click="codeModalOpen = true">&lt;/&gt; 查看代码</button>
                <span class="text-xs muted toolbar-hint">特殊接口 · 自定义请求体</span>
                <button class="key-fab" :class="{ open: keyPanelOpen, ok: !!currentKey }" :title="keyPanelOpen ? '收起配置面板' : '打开配置面板'" @click.stop="togglePanel($event.currentTarget)">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3m-3.6-6.4-2.1 2.1m-8.6 8.6-2.1 2.1m0-12.8 2.1 2.1m8.6 8.6 2.1 2.1"/></svg>
                  <span v-if="!keyPanelOpen && currentKeyName" class="key-fab-name">{{ currentKeyName }}</span>
                </button>
              </div>
              <div class="special-head">
                向 <b>{{ selSpecialModel || '（未选模型）' }}</b> 的 <code>{{ specialPath || '—' }}</code> 发送请求
              </div>
              <div class="input-row">
                <textarea class="special-editor" v-model="specialBody" rows="3" spellcheck="false" placeholder="编辑请求体 JSON…"></textarea>
                <button class="send-btn" :disabled="sending || !selSpecialModel || !specialPath" @click="sendSpecial" title="发送请求">
                  <svg v-if="!sending" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
                  <span v-else class="spinner"></span>
                </button>
              </div>
              <div class="input-foot">{{ sending ? '请求中…' : '编辑请求体后发送 · 响应展示在上方' }}</div>
            </div>
          </div>
        </template>

        <!-- 聊天 / 调试模式 -->
        <template v-else>
          <div class="chat-msgs" ref="msgsEl">
            <!-- 空状态：欢迎 + 建议 -->
            <div v-if="!messages.length" class="chat-welcome">
              <div class="welcome-badge">GenAI Studio</div>
              <h3>{{ mode === 'debug' ? '调试模式' : '今天想聊点什么？' }}</h3>
              <p class="muted">{{ mode === 'debug' ? '配置系统提示词与模型参数后开始调试对话' : '在输入框上方选择一个模型，开始对话' }}</p>
              <div class="suggest-row">
                <button v-for="s in SUGGESTIONS" :key="s" class="suggest-card" @click="quickSend(s)">{{ s }}</button>
              </div>
            </div>

            <div v-for="(m, i) in messages" :key="messageKey(m, i)" class="chat-msg" :class="m.role">
              <!-- assistant：头像 + 气泡 -->
              <div v-if="m.role === 'assistant'" class="msg-avatar">
                {{ (m.model || 'AI').slice(0, 2).toUpperCase() }}
              </div>
              <div class="msg-col">
                <div v-if="m.role === 'assistant' && m.model" class="msg-meta">
                  {{ m.model }}
                  <span v-if="m.completionTokens" class="msg-stat">{{ m.promptTokens }}+{{ m.completionTokens }} tok<template v-if="m.durationMs"> · {{ (m.durationMs / 1000).toFixed(1) }}s</template></span>
                  <span v-if="m.cost > 0" class="msg-stat">¥{{ Number(m.cost).toFixed(4) }}</span>
                  <button v-if="m.traceId" class="msg-log-link" title="在使用日志中查看原始转发报文" @click="goUsageLogs(m.traceId)">日志</button>
                </div>
                <!-- 思考过程：推理模型 reasoning_content，默认折叠，点击展开 -->
                <div v-if="m.role === 'assistant' && m.reasoningContent" class="reasoning-block">
                  <button class="reasoning-toggle" @click="m.reasoningOpen = !m.reasoningOpen">
                    <svg class="reasoning-icon" :class="{ open: m.reasoningOpen }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
                    <span>思考过程</span>
                    <span v-if="m.reasoningStreaming" class="reasoning-live">生成中…</span>
                  </button>
                  <div v-show="m.reasoningOpen" class="reasoning-body">{{ m.reasoningContent }}</div>
                </div>
                <!-- RAG 引用溯源 -->
                <div v-if="m.role === 'assistant' && m.citations?.length" class="citation-block">
                  <button class="reasoning-toggle" @click="m.citationOpen = !m.citationOpen">
                    <svg class="reasoning-icon" :class="{ open: m.citationOpen }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"/></svg>
                    <span>📚 已引用 {{ m.citations.length }} 个知识库分块</span>
                  </button>
                  <div v-show="m.citationOpen" class="citation-body">
                    <div v-for="c in m.citations" :key="c.index" class="citation-item">
                      <div class="citation-head">[{{ c.index }}] {{ c.kbName }}<template v-if="c.doc"> / {{ c.doc }}</template><span v-if="c.score != null"> · {{ Number(c.score).toFixed(3) }}</span></div>
                      <div class="citation-text">{{ c.content }}</div>
                    </div>
                  </div>
                </div>
                <div class="chat-bubble" :class="{ 'md-bubble': m.role === 'assistant' }">
                  <template v-if="m.role === 'user' && messageAttachments(m).length">
                    <div v-for="att in messageAttachments(m)" :key="att.id || att.name" class="msg-attachment" :title="attachmentTitle(att)">
                      <img v-if="att.kind === 'image'" :src="att.data" class="msg-img" />
                      <span v-else class="msg-attachment-icon">{{ attachmentIcon(att) }}</span>
                      <span class="msg-attachment-name">{{ att.name }}</span>
                    </div>
                  </template>
                  <div v-if="m.role === 'assistant'" class="msg-text md-body" v-html="renderMarkdown(m.content)" @click="onMarkdownClick"></div>
                  <span v-else class="msg-text">{{ m.content }}</span>
                </div>
                <div class="msg-actions">
                  <button class="msg-action" :class="{ active: copiedKey === messageKey(m, i) }" :data-tip="copiedKey === messageKey(m, i) ? '已复制' : '复制'" @click="copyMessage(m, i)">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                  </button>
                  <button class="msg-action" data-tip="引用" @click="quoteMessage(m)">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11H5a2 2 0 0 0-2 2v3a2 2 0 0 0 2 2h2v-5"/><path d="M19 11h-4a2 2 0 0 0-2 2v3a2 2 0 0 0 2 2h2v-5"/></svg>
                  </button>
                  <button class="msg-action" :class="{ active: actionOf(m, i).favored }" :data-tip="actionOf(m, i).favored ? '取消收藏' : '收藏'" @click="toggleFavorite(m, i)">
                    <svg viewBox="0 0 24 24" :fill="actionOf(m, i).favored ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12v18l-6-4-6 4z"/></svg>
                  </button>
                  <template v-if="m.role === 'assistant'">
                    <button class="msg-action" :class="{ active: actionOf(m, i).rating === 1 }" data-tip="点赞" @click="voteMessage(m, i, 1)">
                      <svg viewBox="0 0 24 24" :fill="actionOf(m, i).rating === 1 ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 10v10H4a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2h3z"/><path d="M7 10l4-7a2 2 0 0 1 3 2l-1 5h6a2 2 0 0 1 2 2l-1 6a2 2 0 0 1-2 2H7"/></svg>
                    </button>
                    <button class="msg-action" :class="{ active: actionOf(m, i).rating === -1 }" data-tip="点踩" @click="voteMessage(m, i, -1)">
                      <svg viewBox="0 0 24 24" :fill="actionOf(m, i).rating === -1 ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 14V4H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h3z"/><path d="M7 14l4 7a2 2 0 0 0 3-2l-1-5h6a2 2 0 0 0 2-2l-1-6a2 2 0 0 0-2-2H7"/></svg>
                    </button>
                  </template>
                  <button v-if="m.role === 'assistant'" class="msg-action" data-tip="重新生成（可先换模型）" @click="regenerate(m, i)">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>
                  </button>
                  <button class="msg-action" :class="{ active: actionOf(m, i).feedbackCode }" data-tip="反馈" @click="openFeedback(m, i)">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z"/></svg>
                  </button>
                  <div v-if="feedbackTarget === messageKey(m, i)" class="feedback-pop">
                    <div class="feedback-head">选择反馈内容</div>
                    <div class="feedback-options">
                      <button v-for="d in feedbackDims" :key="d.code" class="feedback-opt"
                              :class="{ active: feedbackForm.code === d.code }" @click="feedbackForm.code = d.code">{{ d.label }}</button>
                    </div>
                    <input v-model="feedbackForm.text" class="feedback-input" placeholder="补充说明（可选）" />
                    <div class="feedback-foot">
                      <button class="btn-ghost" @click="feedbackTarget = null">取消</button>
                      <button class="btn-primary" @click="submitFeedback">提交</button>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 调试模式：双模型并排对比 -->
            <div v-for="g in compareOutputs" :key="g.traceId" class="compare-block">
              <div class="compare-head">
                <span>双模型对比</span>
                <span class="text-xs muted">{{ g.question.slice(0, 80) }}</span>
                <button class="msg-log-link" @click="goUsageLogs(g.traceId)">查看日志</button>
              </div>
              <div class="compare-grid">
                <div v-for="slot in g.models" :key="slot.model" class="compare-col">
                  <div class="compare-model">{{ slot.model }}</div>
                  <div class="msg-text md-body" v-html="renderMarkdown(slot.content)" @click="onMarkdownClick"></div>
                  <div class="compare-foot">
                    <span>{{ slot.promptTokens }}+{{ slot.completionTokens }} tok</span>
                    <span>{{ (slot.durationMs / 1000).toFixed(1) }}s</span>
                    <span v-if="slot.cost > 0">¥{{ slot.cost.toFixed(4) }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="chat-input">
            <div v-if="quoteText" class="quote-bar">
              <span class="quote-label">引用</span>
              <span class="quote-text">{{ quoteText }}</span>
              <button class="quote-clear" title="清除引用" @click="quoteText = ''">×</button>
            </div>
            <!-- 输入框上方工具条：模型选择 + 流式开关 + 配置面板触发（向上弹出） -->
            <div class="input-toolbar">
              <GwSelect v-model="selModel" class="model-select" :options="chatModelOptions" searchable fixed drop-up placeholder="选择模型" />
              <label class="stream-toggle" title="开启后模型逐字返回（SSE 流式）">
                <input type="checkbox" v-model="streamOn"/> 流式返回
              </label>
              <label class="thinking-toggle" title="自动：由模型按能力决定是否思考；开启/关闭：请求体注入 enable_thinking">
                <span>思考</span>
                <select v-model="thinkingMode" class="thinking-select">
                  <option value="auto">自动</option>
                  <option value="on">开启</option>
                  <option value="off">关闭</option>
                </select>
              </label>
              <button v-if="mode === 'debug'" class="stream-toggle" @click="debugDockOpen = !debugDockOpen">{{ debugDockOpen ? '收起工作台' : '调试工作台' }}</button>
              <label v-if="mode === 'debug'" class="stream-toggle" title="同一问题并排请求两个模型">
                <input type="checkbox" v-model="compareOn"/> 对比
              </label>
              <GwSelect v-if="mode === 'debug' && compareOn" v-model="compareModel" class="compare-select" :options="compareOptions" fixed placeholder="对比模型" />
              <button class="stream-toggle" title="生成可复制的调用代码" @click="codeModalOpen = true">&lt;/&gt; 查看代码</button>
              <span class="text-xs muted toolbar-hint">免费优先 · {{ mode === 'debug' ? '调试模式 · 支持系统提示词' : '单模型对话' }}</span>
              <button class="key-fab" :class="{ open: keyPanelOpen, ok: !!currentKey }" :title="keyPanelOpen ? '收起配置面板' : '打开配置面板'" @click.stop="togglePanel($event.currentTarget)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3m-3.6-6.4-2.1 2.1m-8.6 8.6-2.1 2.1m0-12.8 2.1 2.1m8.6 8.6 2.1 2.1"/></svg>
                <span v-if="!keyPanelOpen && currentKeyName" class="key-fab-name">{{ currentKeyName }}</span>
              </button>
            </div>
            <!-- 待发送附件预览：图片缩略图 + 文件解析状态 -->
            <div v-if="pendingAttachments.length" class="attachment-previews">
              <div v-for="(att, j) in pendingAttachments" :key="att.id || j" class="attachment-chip" :title="attachmentTitle(att)">
                <img v-if="att.kind === 'image'" :src="att.data" />
                <span v-else class="attachment-icon">{{ attachmentIcon(att) }}</span>
                <span class="attachment-name">{{ att.name }}</span>
                <span v-if="att.parseNote" class="attachment-note">{{ att.parseNote }}</span>
                <button class="img-chip-del" @click="pendingAttachments.splice(j, 1)">×</button>
              </div>
            </div>
            <div v-if="attachmentHint" class="attachment-hint">{{ attachmentHint }}</div>
            <div class="input-row" :class="{ 'drag-over': dragging && canAttach }"
                 @dragenter.prevent="onDragEnter" @dragover.prevent @dragleave.prevent="onDragLeave" @drop="onDrop">
              <label v-if="canAttach" class="upload-btn" title="添加附件：点击选择，或粘贴/拖拽图片与文件到输入框">
                <input type="file" multiple style="display:none;" @change="onFiles" />
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.4 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.2-9.19a4 4 0 0 1 5.65 5.66l-9.2 9.19a2 2 0 0 1-2.82-2.83l8.49-8.48"/></svg>
                <span>附件</span>
              </label>
              <textarea ref="inputEl" class="chat-textarea" rows="1" v-model="draft" :placeholder="inputHint" :title="inputHint"
                        :disabled="sending" @input="autoGrow" @paste="onPaste" @keydown.enter.exact.prevent="onEnter" @keydown.shift.enter="autoGrow"></textarea>
              <button class="send-btn" :class="{ 'stop-btn': sending }" :disabled="!sending && ((!draft.trim() && !pendingAttachments.length) || !selModel)" @click="sending ? stopStreaming() : send()" :title="sending ? '停止生成' : sendTitle">
                <svg v-if="!sending" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
                <svg v-else viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
              </button>
              <div v-if="dragging && canAttach" class="drop-overlay">松开添加附件</div>
            </div>
          </div>

          <!-- 调试模式：常驻右侧工作台 -->
          <aside v-if="mode === 'debug' && debugDockOpen" class="debug-dock">
            <div class="key-drawer-head">
              <span class="side-title" style="margin:0;">调试工作台</span>
              <button class="key-drawer-close" title="收起" @click="debugDockOpen = false">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
              </button>
            </div>
            <div class="drawer-section">
              <div class="drawer-section-title">系统提示词</div>
              <GwSelect v-model="selPrompt" :options="promptOptions" fixed placeholder="选择模板…" style="margin-bottom:8px;" @update:model-value="applyPrompt" />
              <input v-model="promptTemplateName" class="form-input" style="margin-bottom:8px;" placeholder="模板名称（留空自动取前 16 字）" />
              <button class="btn btn-secondary btn-sm btn-block" style="margin-bottom:8px;" :disabled="promptSaving" @click="savePromptAsTemplate">{{ promptSaveState || '另存为模板' }}</button>
              <textarea class="form-input" v-model="systemPrompt" rows="5" placeholder="输入 System 提示词…"></textarea>
              <div v-if="promptVars.length" class="var-fill">
                <div class="var-fill-title">提示词变量</div>
                <div v-for="v in promptVars" :key="v" class="var-fill-row">
                  <label>{{ wrapVar(v) }}</label>
                  <input v-model="varValues[v]" class="form-input" :placeholder="'填写 ' + v" />
                </div>
              </div>
            </div>
            <div class="drawer-section bordered">
              <div class="drawer-section-title">生成参数 <button class="side-link" style="float:right;margin:0;" @click="resetDebugParams">重置</button></div>
              <div class="param-grid">
                <label>Temperature
                  <input class="form-input" type="number" min="0" max="2" step="0.1" v-model.number="genParams.temperature" />
                  <input type="range" min="0" max="2" step="0.1" v-model.number="genParams.temperature" />
                </label>
                <label>Top P
                  <input class="form-input" type="number" min="0" max="1" step="0.01" v-model.number="genParams.topP" />
                  <input type="range" min="0" max="1" step="0.01" v-model.number="genParams.topP" />
                </label>
                <label>Max Tokens
                  <input class="form-input" type="number" min="1" step="1000" v-model.number="genParams.maxTokens" placeholder="默认" />
                  <input type="range" min="256" max="16384" step="256" v-model.number="genParams.maxTokens" />
                </label>
              </div>
            </div>
            <div class="drawer-section bordered">
              <div class="drawer-section-title">上下文与知识库</div>
              <label class="dock-field">最近消息数（0=全部）<input type="range" min="0" max="40" step="2" v-model.number="contextRounds"/><span>{{ contextRounds || '全部' }}</span></label>
              <label class="dock-field">检索策略
                <select v-model="kbMode" class="form-input">
                  <option value="hybrid">混合检索</option>
                  <option value="semantic">语义检索</option>
                  <option value="kw">关键词</option>
                </select>
              </label>
              <label class="dock-field">Top-K<input class="form-input" type="number" min="1" max="20" v-model.number="kbTopK"/></label>
              <GwSelect v-model="kbId" :options="kbOptions" placeholder="不使用知识库" searchable fixed />
            </div>
          </aside>
        </template>

        <!-- ===== 配置面板（单份，fixed 定位锚定触发按钮，向上弹出） ===== -->
        <transition name="gw-pop">
          <aside v-if="keyPanelOpen" class="config-pop" :style="popStyle" @click.stop>
            <div class="key-drawer-head">
              <span class="side-title" style="margin:0;">{{ panelTitle }}</span>
              <button class="key-drawer-close" title="收起" @click="keyPanelOpen = false">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
              </button>
            </div>
            <div class="drawer-section">
              <div class="drawer-section-title">API Key</div>
              <GwSelect v-model="keyValue" :options="keyOptions" creatable searchable fixed placeholder="选择 Key 或直接粘贴新密钥" style="margin-bottom:8px;" @create="onKeyCreate" />
              <div class="side-note" style="margin-bottom:6px;">可下拉选择已保存的 Key，也可直接粘贴 sk-... 新密钥（自动保存）。</div>
              <div v-if="keyError" class="key-error">⚠ {{ keyError }}</div>
              <div v-if="meInfo" class="key-meta">
                <div class="key-meta-row">
                  <span class="tag tag-success">{{ meInfo.name }}</span>
                  <span class="key-limits">RPM {{ meInfo.rpm ?? '∞' }} · TPM {{ meInfo.tpm ?? '∞' }} · CC {{ meInfo.cc ?? '∞' }}</span>
                </div>
                <div class="key-meta-row muted">{{ meInfo.models?.length ? '白名单：' + meInfo.models.join('、') : '模型不限' }}</div>
              </div>
              <button v-if="currentKey" class="side-link" @click="delKey">删除当前 Key</button>
            </div>
            <template v-if="mode === 'special'">
              <div class="drawer-section bordered">
                <div class="drawer-section-title">接口路径</div>
                <GwSelect v-model="specialPath" :options="pathOptions" fixed placeholder="选择接口路径" style="margin-bottom:8px;" />
                <button class="btn btn-secondary btn-sm btn-block" @click="resetTemplate">重置请求模板</button>
              </div>
            </template>
          </aside>
        </transition>
      </div>
    </div>

    <!-- 查看代码：按当前模式/模型/参数生成调用片段 -->
    <div v-if="codeModalOpen" class="code-modal-mask" @click.self="codeModalOpen = false">
      <div class="code-modal">
        <div class="key-drawer-head">
          <span class="side-title" style="margin:0;">查看代码</span>
          <button class="key-drawer-close" title="关闭" @click="codeModalOpen = false">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
          </button>
        </div>
        <div class="code-lang-tabs">
          <button v-for="l in ['curl', 'python', 'js']" :key="l" :class="{ active: codeLang === l }" @click="codeLang = l">{{ l }}</button>
        </div>
        <pre class="code-modal-body">{{ generatedCode }}</pre>
        <div class="feedback-foot">
          <button class="btn-ghost" @click="codeModalOpen = false">关闭</button>
          <button class="btn-primary" @click="copyGeneratedCode">复制代码</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, routerApi, routerStream, getUser } from '../api'
import GwSelect from '../components/GwSelect.vue'
import { renderMarkdown } from '../utils/markdown'

const route = useRoute()

/* ===== 常量 ===== */
const SPECIAL_RE = /向量|Embedding|重排|Rerank|判断|Judge/i
const MULTIMODAL_RE = /多模态|视觉|语音|OCR/i
const MAX_ATTACHMENT_SIZE = 20 * 1024 * 1024
const MAX_ATTACHMENT_TEXT = 50000
const MAX_ATTACHMENT_TEXT_TOTAL = 120000
let attachmentSeq = 0
const SUGGESTIONS = ['用一句话介绍你自己', '帮我写一段 SQL：查询近 7 天每日调用费用 Top10 模型', '解释一下什么是 RAG 检索增强']
/** 体验中心默认模型：优先 oMLX 已加载的 Gemma4 26B，其次本地模型，最后第一个 */
const DEFAULT_MODEL_ID = 'omlx-gemma4-26b-a4b'
function defaultModelOf(list) {
  return list.find(m => m.id === DEFAULT_MODEL_ID)
      || list.find(m => /Ollama|本地|oMLX/i.test(m.owned_by || ''))
      || list[0]
}

/* ===== 状态 ===== */
const sessions = ref([]); const currentId = ref(null)
const sessionSearch = ref('')
const sideCollapsed = ref(false)
const mode = ref('chat')
const savedKeys = ref(JSON.parse(localStorage.getItem('pfx_keys') || '[]'))
const keyValue = ref('')  // 当前使用的 API Key 字符串（平台拉取 / 本地保存 / 直接粘贴）
const platformKeys = ref([])  // 从账号拉取的可用 Key（jv-genai-apikey /usable）
const keyError = ref('')      // Key 校验错误信息（面板内显示，不打断操作）
const meInfo = ref(null)
const allModels = ref([])
const selModel = ref('')
const selSpecialModel = ref('')
const messages = ref([])
const draft = ref('')
const streamOn = ref(localStorage.getItem('genai_chat_stream') !== '0')  // 默认开启流式，降低首字等待
const thinkingMode = ref(localStorage.getItem('genai_chat_thinking') || 'auto')  // auto | on | off；auto 时由模型/服务端决定
const sending = ref(false)
const msgsEl = ref(null)
const inputEl = ref(null)
const prompts = ref([])
const selPrompt = ref('')
const systemPrompt = ref('')
const kbId = ref('')
const kbOptions = ref([])
const varValues = ref({})
const genParams = ref({ temperature: 0.7, topP: 0.9, maxTokens: null })
const abortController = ref(null)
const specialPath = ref('')
const specialBody = ref('')
const specialResp = ref('')
const specialStatus = ref('')
const specialMeta = ref({ traceId: '', cost: 0 })
const specialView = ref('visual')
const pendingAttachments = ref([])
const attachmentHint = ref('')
const imageCache = ref(JSON.parse(localStorage.getItem('genai_chat_images') || '{}'))
const attachmentCache = ref(JSON.parse(localStorage.getItem('genai_chat_attachments') || '{}'))
const debugDockOpen = ref(false)
const compareOn = ref(false)
const compareModel = ref('')
const compareOutputs = ref([])
const contextRounds = ref(0)  // 0 = 不限；>0 只携带最近 N 条消息
const kbMode = ref('hybrid')
const kbTopK = ref(5)
const kbCitations = ref([])
const codeModalOpen = ref(false)
const codeLang = ref('curl')
const promptSaving = ref(false)
const promptSaveState = ref('')
const promptTemplateName = ref('')
const regenerateTarget = ref(null)
const dragging = ref(false)
let dragDepth = 0

const msgActions = ref({})
const feedbackDims = ref([])
const feedbackTarget = ref(null)
const feedbackForm = ref({ code: '', text: '' })
const quoteText = ref('')
const copiedKey = ref(null)
const sessionMenu = ref(null)
const renameId = ref(null)
const renameText = ref('')

/* ===== 计算属性 ===== */
const currentKey = computed(() => keyValue.value)
/** 平台 Key 优先（标记来源），其次本地保存的，按 value 去重 */
const keyOptions = computed(() => {
  const seen = new Set(); const out = []
  for (const k of platformKeys.value) {
    if (seen.has(k.apiKey)) continue
    seen.add(k.apiKey)
    out.push({ value: k.apiKey, label: k.name || '平台 Key', desc: '平台预置 · ' + (k.remark || k.apiKey.slice(0, 10) + '…'), tag: '平台' })
  }
  for (const k of savedKeys.value) {
    if (seen.has(k.key)) continue
    seen.add(k.key)
    out.push({ value: k.key, label: k.name || '未命名 Key', desc: k.key.slice(0, 10) + '…' + k.key.slice(-4) })
  }
  return out
})
const keyModels = computed(() => meInfo.value?.models || [])
/** 模型排序：免费 → 标准 → 旗舰 → 未知，同档保持网关返回顺序 */
function tierRank(m) {
  const t = String(m['jv-tier'] || '').trim()
  if (t === '免费') return 0
  if (t === '标准') return 1
  if (t === '旗舰') return 2
  return 3
}
/** 聊天/调试：非特殊类别；特殊模式：仅特殊类别；再按 Key 白名单过滤；免费模型置顶 */
const availModels = computed(() => {
  const base = mode.value === 'special'
    ? allModels.value.filter(m => SPECIAL_RE.test(m['jv-category'] || ''))
    : allModels.value.filter(m => !SPECIAL_RE.test(m['jv-category'] || ''))
  let list = base
  // 特殊模式同样受 Key 白名单约束，避免选到未授权模型后发送即 403
  if (keyModels.value.length) {
    list = list.filter(m => keyModels.value.includes(m.id))
  }
  return [...list].sort((a, b) => tierRank(a) - tierRank(b))
})
const chatModelOptions = computed(() => availModels.value.map(m => ({
  value: m.id, label: m.id, desc: m['jv-real-model'] || '', tag: m['jv-tier'] || '标准',
  tagCls: m['jv-tier'] === '旗舰' ? 'tag-danger' : m['jv-tier'] === '免费' ? 'tag-success' : ''
})))
const specialModelOptions = computed(() => availModels.value.map(m => ({
  value: m.id, label: m.id, desc: m['jv-real-model'] || '', tag: m['jv-tier'] || '标准',
  tagCls: m['jv-tier'] === '旗舰' ? 'tag-danger' : m['jv-tier'] === '免费' ? 'tag-success' : ''
})))
const promptOptions = computed(() => prompts.value.map(p => ({ value: p.id, label: p.name })))
const promptVars = computed(() => [...new Set([...String(systemPrompt.value || '').matchAll(/\{\{\s*([\w\u4e00-\u9fa5.-]+)\s*\}\}/g)].map(m => m[1]))])
const pathOptions = computed(() => specialPaths.value.map(p => ({ value: p, label: p })))
const specialModel = computed(() => allModels.value.find(m => m.id === selSpecialModel.value))
const specialPaths = computed(() => {
  const paths = specialModel.value?.['jv-url-paths']?.map(p => p.path) || []
  // laya/nanojev 已统一到 Jev /v1/systemone 契约；老模型未声明路径时补上
  if (!paths.includes('/v1/systemone') && /laya|nanojev|jev|systemone/i.test(selSpecialModel.value || '')) {
    paths.unshift('/v1/systemone')
  }
  return paths
})
const hasMultimodal = computed(() => {
  const m = allModels.value.find(x => x.id === selModel.value)
  return m && MULTIMODAL_RE.test(m['jv-category'] || '')
})
const canAttach = computed(() => !!selModel.value)
// 切到非多模态模型时只清图片附件；文本文件仍按解析后的正文发送
watch(hasMultimodal, ok => {
  if (ok) return
  const kept = pendingAttachments.value.filter(a => a.kind !== 'image')
  if (kept.length !== pendingAttachments.value.length) {
    pendingAttachments.value = kept
    attachmentHint.value = '当前模型不支持图片，已移除图片附件'
  }
})
watch(streamOn, v => localStorage.setItem('genai_chat_stream', v ? '1' : '0'))
watch(thinkingMode, v => localStorage.setItem('genai_chat_thinking', v))
const inputHint = computed(() => {
  const tail = canAttach.value ? 'Enter发送 · Shift+Enter换行 · 可粘贴附件' : 'Enter发送 · Shift+Enter换行 · 内容自动保存'
  if (!selModel.value) return `请先选择模型 · ${tail}`
  return tail
})
const sendTitle = computed(() => sending.value ? '发送中' : (!selModel.value ? '请先选择模型' : '发送 (Enter)'))
const currentKeyName = computed(() => keyOptions.value.find(o => o.value === keyValue.value)?.label || '')
const panelTitle = computed(() => mode.value === 'special' ? '特殊请求配置' : 'API Key')

/* ===== 对比 / 查看代码 / 特殊结果可视化 ===== */
const compareOptions = computed(() => availModels.value
  .filter(m => m.id !== selModel.value)
  .map(m => ({ value: m.id, label: m.id, desc: m['jv-real-model'] || '', tag: m['jv-tier'] || '标准' })))
watch(compareOptions, list => {
  if (compareOn.value && !compareModel.value && list.length) compareModel.value = list[0].value
})
const codeSpec = computed(() => {
  if (mode.value === 'special') {
    let body = {}
    try { body = JSON.parse(specialBody.value || '{}') } catch (e) { body = {} }
    return { path: specialPath.value || '/v1/systemone', body }
  }
  const body = { model: selModel.value || '<MODEL>', messages: [{ role: 'user', content: '<你的问题>' }] }
  if (mode.value === 'debug' && systemPrompt.value.trim()) {
    body.messages.unshift({ role: 'system', content: fillVars(systemPrompt.value).trim() })
    if (genParams.value.temperature != null && genParams.value.temperature !== '') body.temperature = Number(genParams.value.temperature)
    if (genParams.value.topP != null && genParams.value.topP !== '') body.top_p = Number(genParams.value.topP)
    if (genParams.value.maxTokens != null && genParams.value.maxTokens !== '') body.max_tokens = Number(genParams.value.maxTokens)
  }
  if (streamOn.value) body.stream = true
  return { path: '/v1/chat/completions', body }
})
const generatedCode = computed(() => {
  const spec = codeSpec.value
  const json = JSON.stringify(spec.body, null, 2)
  const shellJson = json.replace(/'/g, "'\\''")
  if (codeLang.value === 'python') {
    return `from openai import OpenAI\n\nclient = OpenAI(base_url="http://localhost:38100/v1", api_key="<API_KEY>")\n\nresp = client.chat.completions.create(**${json})\nprint(resp)`
  }
  if (codeLang.value === 'js') {
    return `const res = await fetch('http://localhost:38100${spec.path}', {\n  method: 'POST',\n  headers: { 'Content-Type': 'application/json', Authorization: 'Bearer <API_KEY>' },\n  body: JSON.stringify(${json})\n});\nconsole.log(await res.json());`
  }
  return `curl -sS 'http://localhost:38100${spec.path}' \\\n  -H 'Content-Type: application/json' \\\n  -H 'Authorization: Bearer <API_KEY>' \\\n  -d '${shellJson}'`
})
const specialParsed = computed(() => {
  try { return JSON.parse(specialResp.value) } catch (e) { return null }
})
const specialVisualKind = computed(() => {
  const d = specialParsed.value
  if (!d || typeof d !== 'object') return ''
  if (d.answers) return 'jev'
  const arr = Array.isArray(d) ? d : (d.data || d.results || [])
  if (arr.length && arr[0]?.embedding) return 'embedding'
  if (arr.length && arr[0]?.score != null && arr[0]?.document != null) return 'rerank'
  return ''
})
const embeddingRows = computed(() => {
  const d = specialParsed.value
  if (!d || typeof d !== 'object') return []
  const arr = Array.isArray(d) ? d : (d.data || d.results || [])
  return arr.filter(x => Array.isArray(x?.embedding)).map((x, i) => {
    const raw = x.input ?? x.text ?? x.document ?? x.id ?? x.index ?? ('#' + (i + 1))
    const label = String(raw)
    return {
      label,
      short: label.length > 12 ? label.slice(0, 12) + '…' : label,
      embedding: x.embedding.map(v => Number(v)).filter(v => Number.isFinite(v))
    }
  })
})
function cosineSimilarity(a, b) {
  if (a.length !== b.length || !a.length) return 0
  let dot = 0, na = 0, nb = 0
  for (let i = 0; i < a.length; i++) { dot += a[i] * b[i]; na += a[i] * a[i]; nb += b[i] * b[i] }
  if (!na || !nb) return 0
  return dot / Math.sqrt(na * nb)
}
const embeddingMatrix = computed(() => embeddingRows.value.map(a =>
  embeddingRows.value.map(b => cosineSimilarity(a.embedding, b.embedding))))

/* ===== 会话搜索与时间分组 ===== */
const filteredSessions = computed(() => {
  const q = sessionSearch.value.trim().toLowerCase()
  const list = q ? sessions.value.filter(s => String(s.title || '').toLowerCase().includes(q)) : sessions.value
  return [...list].sort((a, b) =>
    (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0)
    || new Date(b.createdAt || 0).getTime() - new Date(a.createdAt || 0).getTime()
    || (b.id || 0) - (a.id || 0))
})
const groupedSessions = computed(() => {
  const now = new Date()
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const weekAgo = startToday - 6 * 86400000
  const groups = [
    { label: '置顶', items: [] },
    { label: '今天', items: [] },
    { label: '近 7 天', items: [] },
    { label: '更早', items: [] }
  ]
  for (const s of filteredSessions.value) {
    if (s.pinned) groups[0].items.push(s)
    else {
      const t = new Date(s.createdAt || 0).getTime()
      if (t >= startToday) groups[1].items.push(s)
      else if (t >= weekAgo) groups[2].items.push(s)
      else groups[3].items.push(s)
    }
  }
  return groups
})

/* ===== 配置面板：fixed 定位锚定触发按钮，向上弹出，点击外部关闭 ===== */
const keyPanelOpen = ref(false)
const popStyle = ref({})

function togglePanel(anchorEl) {
  if (keyPanelOpen.value) { keyPanelOpen.value = false; return }
  const r = anchorEl.getBoundingClientRect()
  popStyle.value = {
    right: Math.max(8, Math.round(window.innerWidth - r.right)) + 'px',
    bottom: Math.round(window.innerHeight - r.top + 8) + 'px',
  }
  keyPanelOpen.value = true
  nextTick(() => {})
}

function onDocClickPanel(e) {
  if (!e.target.closest?.('.session-menu') && !e.target.closest?.('.session-more')) sessionMenu.value = null
  if (!keyPanelOpen.value) return
  if (e.target.closest?.('.config-pop') || e.target.closest?.('.key-fab')) return
  keyPanelOpen.value = false
}
onMounted(() => document.addEventListener('click', onDocClickPanel))
onBeforeUnmount(() => document.removeEventListener('click', onDocClickPanel))

/* ===== 初始化 ===== */
onMounted(async () => {
  const query = route.query || {}
  if (query.mode === 'debug') mode.value = 'debug'
  if (query.mode === 'special') mode.value = 'special'
  const queryModel = typeof query.model === 'string' ? query.model : ''
  const queryPromptId = query.promptId != null ? Number(query.promptId) : null

  await loadPlatformKeys()
  if (!keyValue.value) {
    const first = platformKeys.value[0]?.apiKey || savedKeys.value[0]?.key || ''
    if (first) { keyValue.value = first; verifyKey() }
  }
  await loadModels()
  if (queryModel && allModels.value.some(m => m.id === queryModel)) {
    if (mode.value === 'special') selSpecialModel.value = queryModel
    else selModel.value = queryModel
  }
  await loadPrompts()
  try {
    const local = JSON.parse(localStorage.getItem('genai_chat_local_prompts') || '[]')
    if (Array.isArray(local)) prompts.value.push(...local)
  } catch (e) { /* 忽略非法本地模板 */ }
  if (queryPromptId) {
    selPrompt.value = queryPromptId
    applyPrompt()
    // 提示词广场「去体验中心试用」预填的变量值
    const fillKey = 'genai_prompt_fill_' + queryPromptId
    const rawFill = sessionStorage.getItem(fillKey)
    if (rawFill) {
      try {
        const fill = JSON.parse(rawFill) || {}
        varValues.value = { ...varValues.value, ...fill }
      } catch (e) { /* 忽略非法缓存 */ }
      sessionStorage.removeItem(fillKey)
    }
  }
  await loadKnowledgeBases()
  await loadFeedbackDims()
  await loadSessions()
  // 切走页面再回来时自动恢复最近会话（含进行中轮次已落库的内容），避免"对话丢失"的观感
  if (sessions.value.length && !messages.value.length) pick(sessions.value[0])
})

/* Key 变化（选历史/输入新值）自动校验 */
watch(keyValue, v => {
  // 同步到平台统一存储（routerApi 默认从这里取 Key；聊天发送不显式传头）
  if (v) { localStorage.setItem('genai_model_api_key', v); verifyKey() }
  else { localStorage.removeItem('genai_model_api_key'); meInfo.value = null }
})

/** 拉取当前登录账号的可用 Key（jv-genai-apikey，owner=登录用户名，未登录回落 admin 演示账号） */
async function loadPlatformKeys() {
  try {
    const u = getUser()
    const owner = encodeURIComponent(u?.username || 'admin')
    const res = await api('/api/apikeys/usable?owner=' + owner)
    if (res.code === 0) platformKeys.value = res.data || []
  } catch (e) { /* apikey 服务未启动时忽略 */ }
}

/** 调试模式参数回填：使用 /v1/models 返回的模型级默认值，聊天模式不传采样参数 */
function resetGenParams() {
  const m = allModels.value.find(x => x.id === selModel.value)
  genParams.value = {
    temperature: m?.['jv-temperature'] ?? null,
    topP: m?.['jv-top-p'] ?? null,
    maxTokens: m?.['jv-max-tokens'] ?? null
  }
}
watch(selModel, id => { if (mode.value === 'debug' && id) resetGenParams() })
watch(mode, m => {
  debugDockOpen.value = m === 'debug'
  if (m === 'debug') resetGenParams()
})

/* 可用模型变化后：自动补选默认模型（保证进入页面即可直接发送） */
watch(availModels, list => {
  if (mode.value === 'special') return
  if (selModel.value && !list.some(m => m.id === selModel.value)) selModel.value = ''
  if (!selModel.value && list.length) {
    selModel.value = defaultModelOf(list)?.id || ''
  }
}, { immediate: true })

/* 特殊模式：切换模型自动重置请求模板与路径 */
watch(selSpecialModel, () => { if (mode.value === 'special') resetTemplate() })

/* ===== 会话 ===== */
async function loadSessions() {
  try {
    const res = await api('/api/chats?size=50')
    if (res.code === 0) sessions.value = res.data.list || []
  } catch (e) { /* chats 服务未启动时忽略 */ }
}

/* ===== 消息操作：复制 / 引用 / 收藏 / 反馈 / 编辑 ===== */
async function loadFeedbackDims() {
  try {
    const res = await api('/api/chats/feedback-dims')
    if (res.code === 0) feedbackDims.value = res.data || []
  } catch (e) { /* chats 服务未启动时忽略 */ }
}

async function loadActions(sid) {
  try {
    const res = await api('/api/chats/' + sid + '/actions')
    if (res.code === 0) {
      const map = {}
      for (const a of (res.data || [])) map[a.messageKey] = a
      msgActions.value = map
    }
  } catch (e) { /* chats 服务未启动时忽略 */ }
}

/** 稳定消息键：后端 id 优先，其次 traceId+role，最后才回落下标（兼容旧数据） */
function messageKey(m, i) {
  return m?.messageKey || (m?.id != null ? 'm' + m.id : (m?.traceId ? m.traceId + ':' + m.role : String(i)))
}
function actionOf(m, i) { return msgActions.value[messageKey(m, i)] || msgActions.value[String(i)] || {} }
function messageText(m) { return m.content || '' }

async function copyMessage(m, i) {
  try {
    await navigator.clipboard.writeText(messageText(m))
    const key = messageKey(m, i)
    copiedKey.value = key
    setTimeout(() => { if (copiedKey.value === key) copiedKey.value = null }, 1500)
  } catch (e) { /* 浏览器未授权剪贴板时忽略 */ }
}

function quoteMessage(m) {
  quoteText.value = messageText(m).slice(0, 4000)
  nextTick(() => inputEl.value?.focus())
}

async function saveMessageAction(m, i, patch) {
  const key = messageKey(m, i)
  const next = { favored: 0, rating: 0, feedbackCode: '', feedbackText: '', ...actionOf(m, i), ...patch }
  msgActions.value = { ...msgActions.value, [key]: next }
  if (!currentId.value) return
  try {
    await api('/api/chats/' + currentId.value + '/actions', {
      method: 'POST',
      body: JSON.stringify({
        traceId: m.traceId || '', messageKey: key, role: m.role,
        favored: next.favored ? 1 : 0,
        rating: next.rating || 0,
        feedbackCode: next.feedbackCode || '', feedbackText: next.feedbackText || ''
      })
    })
  } catch (e) { /* 保存失败不影响对话 */ }
}

function toggleFavorite(m, i) { saveMessageAction(m, i, { favored: actionOf(m, i).favored ? 0 : 1 }) }

function voteMessage(m, i, value) {
  const current = actionOf(m, i).rating || 0
  saveMessageAction(m, i, { rating: current === value ? 0 : value })
}

function openFeedback(m, i) {
  const a = actionOf(m, i)
  feedbackTarget.value = messageKey(m, i)
  feedbackForm.value = { code: a.feedbackCode || '', text: a.feedbackText || '' }
}

async function submitFeedback() {
  const key = feedbackTarget.value
  if (!key) return
  const idx = messages.value.findIndex((m, i) => messageKey(m, i) === key)
  if (idx >= 0) {
    await saveMessageAction(messages.value[idx], idx, {
      feedbackCode: feedbackForm.value.code,
      feedbackText: feedbackForm.value.text
    })
  }
  feedbackTarget.value = null
}

/** Markdown 代码块复制：事件委托，避免 v-html 内联脚本 */
async function onMarkdownClick(e) {
  const btn = e.target.closest?.('.md-code-copy')
  if (!btn || btn.dataset.code == null) return
  try {
    await navigator.clipboard.writeText(decodeURIComponent(btn.dataset.code))
    const old = btn.textContent
    btn.textContent = '已复制'
    setTimeout(() => { btn.textContent = old }, 1200)
  } catch (err) { /* 剪贴板权限不足时忽略 */ }
}

function newChat() {
  currentId.value = null; messages.value = []; pendingAttachments.value = []; attachmentHint.value = ''
  msgActions.value = {}; quoteText.value = ''; feedbackTarget.value = null
  compareOutputs.value = []; kbCitations.value = []
}

/* ===== 图片本地缓存：数据库不存图片，用 traceId+role 做键避免切换会话丢失 ===== */
function persistImageCache() {
  try { localStorage.setItem('genai_chat_images', JSON.stringify(imageCache.value)) } catch (e) { /* 超出配额忽略 */ }
}
function persistAttachmentCache() {
  try { localStorage.setItem('genai_chat_attachments', JSON.stringify(attachmentCache.value)) } catch (e) { /* 超出配额忽略 */ }
}
function imageCacheKeyOf(m) {
  if (m?.messageKey?.endsWith(':user')) return m.messageKey
  return m?.traceId ? m.traceId + ':user' : ''
}

/** 重新生成：在该 assistant 回复原位重答；未落库的历史消息退化为追加新一轮 */
function regenerate(m, i) {
  if (sending.value) return
  let j = i - 1
  while (j >= 0 && messages.value[j].role !== 'user') j--
  if (j < 0) return
  const key = messageKey(m, i)
  if (m.id == null || !currentId.value) {
    const src = messages.value[j]
    draft.value = messageText(src)
    pendingAttachments.value = messageAttachments(src).map(a => ({ ...a }))
    attachmentHint.value = ''
    quoteText.value = ''
    regenerateTarget.value = null
    nextTick(() => { autoGrow(); inputEl.value?.focus(); send() })
    return
  }
  regenerateTarget.value = { key, id: m.id, index: i, userIndex: j }
  send({ replace: regenerateTarget.value })
}

/** 剪贴板粘贴：截图/缓存图片与文件统一进入待发附件，普通文本仍保留原粘贴行为 */
function onPaste(e) {
  const cd = e.clipboardData
  if (!cd) return
  const items = [...(cd.items || [])].filter(it => it.kind === 'file' || String(it.type || '').startsWith('image/'))
  if (!items.length) return
  const files = items.map(it => (it.getAsFile ? it.getAsFile() : null)).filter(Boolean)
  if (!files.length) return
  e.preventDefault()
  attachmentHint.value = ''
  addFiles(files)
}

/** 调试面板：System Prompt 另存为提示词服务模板；服务不可用时回落本地 */
async function savePromptAsTemplate() {
  const text = systemPrompt.value.trim()
  if (!text || promptSaving.value) return
  const suggested = text.slice(0, 16).replace(/\s+/g, ' ') || '未命名模板'
  const name = promptTemplateName.value.trim() || suggested
  promptSaving.value = true
  promptSaveState.value = '保存中…'
  try {
    const res = await api('/api/prompts', {
      method: 'POST',
      body: JSON.stringify({ name, content: text, tags: '体验中心', category: '调试', status: 1 })
    })
    if (res.code !== 0) throw new Error(res.message || '保存失败')
    const id = res.data?.id ?? Date.now()
    prompts.value.push({ id, name, content: text })
    selPrompt.value = id
    promptSaveState.value = '已保存到模板库'
  } catch (e) {
    const id = -Date.now()
    prompts.value.push({ id, name, content: text })
    selPrompt.value = id
    const locals = prompts.value.filter(p => p.id < 0)
    try { localStorage.setItem('genai_chat_local_prompts', JSON.stringify(locals)) } catch (_) { /* 忽略 */ }
    promptSaveState.value = '服务不可用，已存本地'
  } finally {
    promptSaving.value = false
    promptTemplateName.value = ''
    setTimeout(() => { promptSaveState.value = '' }, 2400)
  }
}

function resetDebugParams() { resetGenParams() }

async function ensureSession(firstText) {
  if (currentId.value) return currentId.value
  const title = (firstText || '新对话').slice(0, 20)
  const res = await api('/api/chats', { method: 'POST', body: JSON.stringify({ title }) })
  if (res.code === 0) { await loadSessions(); currentId.value = res.data.id }
  return currentId.value
}

async function pick(ses) {
  currentId.value = ses.id
  try {
    const res = await api('/api/chats/' + ses.id + '/messages')
    if (res.code === 0) {
      messages.value = (res.data || []).map(m => ({
        id: m.id, messageKey: m.id != null ? 'm' + m.id : (m.traceId ? m.traceId + ':' + m.role : ''),
        role: m.role, content: m.content,
        reasoningContent: m.reasoningContent || '', reasoningOpen: false, reasoningStreaming: false,
        model: m.model || '', traceId: m.traceId || '',
        images: m.role === 'user' ? (imageCache.value[m.traceId + ':user'] || []) : [],
        attachments: m.role === 'user' ? (attachmentCache.value[m.traceId + ':user'] || []) : [],
        promptTokens: m.promptTokens, completionTokens: m.completionTokens, durationMs: m.durationMs || 0, cost: m.cost
      }))
    }
  } catch (e) { /* 服务未启动 */ }
  await loadActions(ses.id)
  scrollBottom()
}

/* ===== 会话更多菜单：重命名 / 置顶 / 删除 ===== */
function openSessionMenu(ses, ev) {
  const r = ev.currentTarget.getBoundingClientRect()
  if (sessionMenu.value?.id === ses.id) { sessionMenu.value = null; return }
  sessionMenu.value = {
    id: ses.id,
    x: Math.max(8, Math.min(r.right - 180, window.innerWidth - 196)),
    y: Math.min(r.bottom + 6, window.innerHeight - 260)
  }
}

function startRename(ses) {
  sessionMenu.value = null
  renameId.value = ses.id
  renameText.value = ses.title || ''
  setTimeout(() => document.querySelector('.session-rename-input')?.focus(), 0)
}

async function confirmRename() {
  if (renameId.value === null) return
  const id = renameId.value
  const title = renameText.value.trim()
  renameId.value = null
  if (!title) return
  try {
    await api('/api/chats/' + id, { method: 'PUT', body: JSON.stringify({ title }) })
    const s = sessions.value.find(x => x.id === id)
    if (s) s.title = title
  } catch (e) { /* 重命名失败忽略 */ }
}

async function togglePin(ses) {
  sessionMenu.value = null
  const pinned = ses.pinned ? 0 : 1
  try {
    await api('/api/chats/' + ses.id + '/pin', {
      method: 'PUT', body: JSON.stringify({ pinned: pinned === 1 })
    })
    ses.pinned = pinned
    sessions.value = [...sessions.value].sort((a, b) =>
      (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || b.id - a.id)
  } catch (e) { /* 置顶失败忽略 */ }
}

async function removeSession(ses) {
  sessionMenu.value = null
  if (!confirm('删除会话「' + ses.title + '」及其全部消息？')) return
  await api('/api/chats/' + ses.id, { method: 'DELETE' })
  if (currentId.value === ses.id) newChat()
  loadSessions()
}

function downloadText(filename, text, mime) {
  const url = URL.createObjectURL(new Blob([text], { type: mime }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

/** 导出当前会话：Markdown 便于阅读，JSON 保留结构与用量字段 */
async function exportSession(ses, format) {
  sessionMenu.value = null
  let msgs = []
  if (currentId.value === ses.id) msgs = messages.value
  else {
    try {
      const res = await api('/api/chats/' + ses.id + '/messages')
      if (res.code === 0) msgs = res.data || []
    } catch (e) { msgs = [] }
  }
  const title = ses.title || '未命名会话'
  const safe = title.replace(/[\\/:*?"<>|]/g, '_')
  if (format === 'json') {
    downloadText(safe + '.json',
      JSON.stringify({ title, sessionId: ses.id, messages: msgs }, null, 2),
      'application/json;charset=utf-8')
    return
  }
  const body = msgs.map(m => {
    const who = m.role === 'user' ? '用户' : m.role === 'assistant' ? '助手' : m.role
    const model = m.role === 'assistant' && m.model ? '（' + m.model + '）' : ''
    const reasoning = m.reasoningContent ? '\n\n> 思考过程：\n' + m.reasoningContent : ''
    return `## ${who}${model}\n\n${m.content || ''}${reasoning}`
  }).join('\n\n---\n\n')
  downloadText(safe + '.md', `# ${title}\n\n${body}\n`, 'text/markdown;charset=utf-8')
}

/** 批量落库一轮消息（user + N 个模型回复，同 traceId） */
async function saveRound(traceId, round, sid0) {
  try {
    // 会话锁定：优先用发送时锁定的会话，防止切换会话/页面后消息串到当前会话
    let sid = sid0 ?? currentId.value
    if (!sid) {
      const title = (round[0]?.content || '新对话').slice(0, 20)
      const res = await api('/api/chats', { method: 'POST', body: JSON.stringify({ title }) })
      if (res.code !== 0) return
      sid = res.data.id
      currentId.value = sid
      loadSessions()
    }
    if (!sid) return
    await api('/api/chats/' + sid + '/messages/batch', {
      method: 'POST',
      body: JSON.stringify({ messages: round.map(m => ({
        role: m.role, content: m.content, reasoningContent: m.reasoningContent || '',
        model: m.model || '', traceId,
        promptTokens: m.promptTokens || 0, completionTokens: m.completionTokens || 0,
        durationMs: m.durationMs || 0, cost: m.cost || 0
      })) })
    })
    loadSessions()
  } catch (e) { /* 落库失败不影响对话 */ }
}

/** 重新生成：原位更新已落库的 assistant 消息（不新增行） */
async function saveAssistantUpdate(m, sid) {
  if (!m?.id || !sid) return
  try {
    await api('/api/chats/' + sid + '/messages/' + m.id, {
      method: 'PUT',
      body: JSON.stringify({
        content: m.content || '', reasoningContent: m.reasoningContent || '',
        model: m.model || '', traceId: m.traceId || '',
        promptTokens: m.promptTokens || 0, completionTokens: m.completionTokens || 0,
        durationMs: m.durationMs || 0, cost: m.cost || 0
      })
    })
    loadSessions()
  } catch (e) { /* 更新失败不影响当前对话 */ }
}

async function loadModels(attempt = 0) {
  const res = await routerApi('/v1/models').catch(() => null)
  if (res?.data?.length) { allModels.value = res.data; return }
  // 失败或空结果自动重试（router 冷启动/代理抖动自愈），最多 2 次
  if (attempt < 2) {
    await new Promise(r => setTimeout(r, 1200))
    return loadModels(attempt + 1)
  }
  allModels.value = res?.data || []
}

async function loadPrompts() {
  try {
    const res = await api('/api/prompts?size=100')
    if (res.code === 0) {
      prompts.value = (res.data.list || []).filter(p => p.status === 1).map(p => ({ id: p.id, name: p.name, content: p.content }))
      try { localStorage.removeItem('genai_chat_local_prompts') } catch (e) { /* 忽略 */ }
    }
  } catch (e) { /* 提示词服务未启动时忽略 */ }
}

async function loadKnowledgeBases() {
  try {
    // 注意：知识库服务对 space_id=0 会走异常分支（长时间无响应），此处查询全部空间
    const res = await api('/api/kb/list')
    if (res.code === 0) {
      kbOptions.value = (res.data || []).map(k => ({
        value: k.id,
        label: k.name,
        desc: (k.spaceName ? k.spaceName + ' · ' : '') + (k.docCount || 0) + ' 篇文档'
      }))
    }
  } catch (e) { /* 知识库服务未启动时保持空列表 */ }
}

/* ===== Key 管理（单一下拉框：选历史 Key 或直接粘贴新 Key 自动保存） ===== */
function persistKeys() { localStorage.setItem('pfx_keys', JSON.stringify(savedKeys.value)) }

/** 下拉框输入新 Key 并确认 → 自动存入列表（备注 = Key 尾号） */
function onKeyCreate(key) {
  if (!savedKeys.value.some(k => k.key === key)) {
    savedKeys.value.push({ name: 'Key·' + key.slice(-4), key })
    persistKeys()
  }
}

let verifySeq = 0  // 竞态守卫：只接受最后一次校验结果（快速切换 Key 时旧响应作废）

async function verifyKey(attempt = 0) {
  const seq = ++verifySeq
  meInfo.value = null
  keyError.value = ''
  const key = keyValue.value
  if (!key) return
  let res = null
  try {
    res = await routerApi('/v1/me', { headers: { Authorization: 'Bearer ' + key } })
  } catch (e) {
    res = null
  }
  if (seq !== verifySeq) return  // 期间 Key 又被切换，丢弃过期结果
  if (res && res.object === 'me') {
    meInfo.value = res
    return
  }
  if (res && res.code === 401) {
    keyError.value = 'Key 无效或已被删除，请重新选择或粘贴有效密钥'
    return
  }
  if (res && res.code === 403 && res.error?.code === 'api_key_expired') {
    keyError.value = 'API Key 已过期，请更换有效密钥'
    return
  }
  // 网络/未知失败：自动重试一次（router 冷启动/代理抖动自愈）
  if (attempt < 1) {
    await new Promise(r => setTimeout(r, 1000))
    if (seq !== verifySeq) return
    return verifyKey(attempt + 1)
  }
  keyError.value = res?.error?.message || res?.message || '无法连接模型路由（router:38100），请确认服务已启动'
}

function delKey() {
  const idx = savedKeys.value.findIndex(k => k.key === keyValue.value)
  if (idx < 0) return
  if (!confirm('删除 Key「' + (savedKeys.value[idx].name || '未命名') + '」？')) return
  savedKeys.value.splice(idx, 1)
  persistKeys()
  keyValue.value = ''
  meInfo.value = null
}

/* ===== 模式切换 ===== */
function switchMode(m) {
  if (m === mode.value) return
  // 聊天 / 调试共用同一会话上下文，来回切换不清空消息
  const keepContext = ['chat', 'debug'].includes(m) && ['chat', 'debug'].includes(mode.value)
  mode.value = m
  if (!keepContext) {
    messages.value = []
    currentId.value = null
    msgActions.value = {}
  }
  selSpecialModel.value = ''
  specialResp.value = ''
  specialStatus.value = ''
  specialMeta.value = { traceId: '', cost: 0 }
  specialPath.value = ''
  quoteText.value = ''; feedbackTarget.value = null
  if (m !== 'debug') { selPrompt.value = '' }
}

/* ===== 调试模式辅助 ===== */
function applyPrompt() {
  const p = prompts.value.find(x => x.id === selPrompt.value)
  if (p) systemPrompt.value = p.content || ''
}
function wrapVar(v) { return '{{' + v + '}}' }
function fillVars(text) {
  return String(text || '').replace(/\{\{\s*([\w\u4e00-\u9fa5.-]+)\s*\}\}/g, (_, key) => {
    const v = varValues.value[key]
    return v == null || v === '' ? `{{${key}}}` : String(v)
  })
}
watch(systemPrompt, text => {
  const next = { ...varValues.value }
  for (const key of [...String(text || '').matchAll(/\{\{\s*([\w\u4e00-\u9fa5.-]+)\s*\}\}/g)].map(m => m[1])) {
    if (!(key in next)) next[key] = ''
  }
  varValues.value = next
})

/** 检索选中知识库并把片段注入系统提示词 */
async function retrieveKbContext(q) {
  kbCitations.value = []
  if (!kbId.value || !q.trim()) return ''
  try {
    const res = await api('/api/kb/search_multi?kb_id=' + encodeURIComponent(kbId.value)
      + '&q=' + encodeURIComponent(q) + '&top_k=' + kbTopK.value + '&mode=' + encodeURIComponent(kbMode.value))
    if (res.code !== 0 || !Array.isArray(res.data) || !res.data.length) return ''
    kbCitations.value = res.data.map((h, i) => ({
      index: i + 1, kbName: h.kbName || '', doc: h.doc || '', score: h.score,
      content: h.content || ''
    }))
    const chunks = kbCitations.value.map(h =>
      `[${h.index}] ${h.kbName}${h.doc ? ' / ' + h.doc : ''}\n${h.content}`).join('\n\n')
    return '以下是与用户问题相关的知识库检索结果，请优先依据这些内容回答；若不足请明确说明：\n\n' + chunks
  } catch (e) { return '' }
}

/* ===== 输入框自适应高度 ===== */
function autoGrow() {
  const el = inputEl.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 160) + 'px'
}

/* ===== 聊天 / 调试：发送（单模型） ===== */
async function send(options = {}) {
  if (sending.value) return
  const replace = options.replace || null
  if (replace && (replace.id == null || !currentId.value)) { regenerateTarget.value = null; return send() }
  if (!replace && !draft.value.trim() && !pendingAttachments.value.length) return
  if (!selModel.value) {
    // 自愈：可用模型有值则自动补选本地模型继续发送；确实无模型则刷新模型列表并提示
    const list = availModels.value
    if (list.length) {
      selModel.value = defaultModelOf(list)?.id || ''
    } else {
      loadModels().then(() => {
        if (availModels.value.length) selModel.value = defaultModelOf(availModels.value)?.id || ''
      })
      alert('可用模型列表为空，正在重新加载模型列表，请稍后再试（或确认 router:38100 已启动）')
      return
    }
  }
  if (!currentKey.value) { alert('请先点击输入框上方的钥匙图标，保存 API Key'); return }

  const controller = new AbortController()
  abortController.value = controller
  sending.value = true
  const sid0 = currentId.value          // 锁定本轮会话（期间切换会话不影响落库归属）
  const t0 = Date.now()                 // 请求→回复总耗时起点
  let text, images, attachments, traceId, userKey, round, live, replaceIndex = -1, sourceEnd = -1
  if (replace) {
    replaceIndex = messages.value.findIndex((m, i) => messageKey(m, i) === replace.key)
    if (replaceIndex < 0 || messages.value[replaceIndex].id == null) {
      sending.value = false; abortController.value = null; regenerateTarget.value = null; return
    }
    sourceEnd = replace.userIndex ?? replaceIndex - 1
    while (sourceEnd >= 0 && messages.value[sourceEnd].role !== 'user') sourceEnd--
    if (sourceEnd < 0) {
      sending.value = false; abortController.value = null; regenerateTarget.value = null; return
    }
    const src = messages.value[sourceEnd]
    text = messageText(src)
    attachments = messageAttachments(src).map(a => ({ ...a }))
    images = attachmentImages(attachments)
    traceId = 'tr-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8)
    userKey = src.messageKey || imageCacheKeyOf(src)
    live = messages.value[replaceIndex]
    Object.assign(live, {
      content: '', reasoningContent: '', reasoningOpen: false, reasoningStreaming: false,
      model: selModel.value, traceId, messageKey: replace.key,
      promptTokens: 0, completionTokens: 0, durationMs: 0, cost: 0
    })
    round = [live]
    regenerateTarget.value = null
  } else {
    const rawText = draft.value.trim()
    const quoted = quoteText.value.trim()
    text = quoted ? `引用：\n${quoted}\n\n${rawText}` : rawText
    attachments = pendingAttachments.value.map(a => ({ ...a }))
    images = attachmentImages(attachments)
    traceId = 'tr-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8)
    userKey = traceId + ':user'
    round = [{ role: 'user', content: text, images, attachments }]
    messages.value.push({ role: 'user', content: text, images, attachments, traceId, messageKey: userKey })
    draft.value = ''
    quoteText.value = ''
    pendingAttachments.value = []
    attachmentHint.value = ''
    resetInput()
    // 防御：nextTick 强制清空 DOM value，防止输入法/浏览器在 keydown 后把 pending 文本以 input 事件写回（残留已发送内容）
    nextTick(() => { if (inputEl.value && inputEl.value.value !== '') { inputEl.value.value = ''; draft.value = '' } })
  }
  scrollBottom()

  const sysText = mode.value === 'debug' ? fillVars(systemPrompt.value).trim() : ''
  const kbContext = mode.value === 'debug' ? await retrieveKbContext(text) : ''
  const sysContent = [sysText, kbContext].filter(Boolean).join('\n\n')
  const sys = sysContent ? [{ role: 'system', content: sysContent }] : []
  const userContent = buildUserContent(text, attachments)
  // 重新生成只携带被替换回复之前的历史，避免把待重答位置之后的轮次也送进上下文
  const contextSource = replace ? messages.value.slice(0, sourceEnd + 1) : messages.value
  const history = contextSource
    .filter(m => m.role === 'user' || m.role === 'assistant')
    .map(m => ({ role: m.role, content: m.role === 'user' && messageAttachments(m).length ? userContentOf(m) : m.content }))
  const ctxHistory = contextRounds.value > 0 ? history.slice(-contextRounds.value) : history
  const bodyBase = { model: selModel.value, messages: [...sys, ...ctxHistory.slice(0, -1), { role: 'user', content: userContent }] }
  if (streamOn.value) { bodyBase.stream = true; bodyBase.stream_options = { include_usage: true } }
  if (thinkingMode.value !== 'auto') bodyBase.enable_thinking = thinkingMode.value === 'on'
  // 仅调试模式传面板参数；聊天模式交给后端模型级默认采样配置
  if (mode.value === 'debug') {
    const temp = genParams.value.temperature
    const topP = genParams.value.topP
    const maxTokens = genParams.value.maxTokens
    if (temp !== null && temp !== '' && isFinite(Number(temp))) bodyBase.temperature = Number(temp)
    if (topP !== null && topP !== '' && isFinite(Number(topP)) && Number(topP) > 0) bodyBase.top_p = Number(topP)
    if (maxTokens !== null && maxTokens !== '' && isFinite(Number(maxTokens)) && Number(maxTokens) > 0) bodyBase.max_tokens = Number(maxTokens)
  }
  imageCache.value[userKey] = images
  attachmentCache.value[userKey] = attachments
  persistImageCache()
  persistAttachmentCache()

  // 调试模式双模型并排对比：同一 traceId 落库两条 assistant 消息
  const doCompare = !replace && mode.value === 'debug' && compareOn.value && compareModel.value && compareModel.value !== selModel.value
  if (doCompare) {
    const group = {
      traceId, question: text,
      models: [selModel.value, compareModel.value].map(model => ({
        model, content: '', reasoningContent: '', promptTokens: 0, completionTokens: 0, cost: 0, durationMs: 0
      }))
    }
    compareOutputs.value.push(group)
    scrollBottom()
    await Promise.all(group.models.map((slot, idx) => {
      const body = { ...bodyBase, model: slot.model }
      const started = Date.now()
      const call = streamOn.value
        ? routerStream('/v1/chat/completions', body,
            (_d, all) => { slot.content = all; scrollBottom() },
            (_r, allR) => { slot.reasoningContent = allR; scrollBottom() },
            controller.signal, traceId)
        : routerApi('/v1/chat/completions', {
            method: 'POST', body: JSON.stringify(body), signal: controller.signal,
            headers: { 'X-Trace-Id': traceId }
          })
      return call.then(res => {
        slot.promptTokens = res?.usage?.prompt_tokens || 0
        slot.completionTokens = res?.usage?.completion_tokens || 0
        slot.cost = Number(res?._cost || res?._headers?.['x-usage-cost'] || 0)
        slot.durationMs = Date.now() - started
        if (!streamOn.value) {
          slot.content = res?.choices?.[0]?.message?.content || ''
          slot.reasoningContent = res?.choices?.[0]?.message?.reasoning_content || ''
        }
        if (controller.signal.aborted) slot.content = (slot.content || '') + '\n\n（已停止生成）'
      }).catch(e => { slot.content = '⚠ ' + (e?.message || '调用失败') })
    }))
    const savedRound = [round[0], ...group.models.map(slot => ({
      role: 'assistant', content: slot.content, reasoningContent: slot.reasoningContent,
      model: slot.model, traceId, promptTokens: slot.promptTokens, completionTokens: slot.completionTokens,
      durationMs: slot.durationMs, cost: slot.cost
    }))]
    sending.value = false
    abortController.value = null
    saveRound(traceId, savedRound, sid0)
    scrollBottom()
    return
  }

  {
    const model = selModel.value
    const body = { ...bodyBase, model }
    if (replace) {
      live.citations = mode.value === 'debug' ? kbCitations.value : (live.citations || [])
    } else {
      live = { role: 'assistant', model, content: '', reasoningContent: '', reasoningOpen: false,
               reasoningStreaming: false, traceId, messageKey: traceId + ':assistant', promptTokens: 0, completionTokens: 0,
               citations: mode.value === 'debug' ? kbCitations.value : [] }
      messages.value.push(live)
      round.push(live)
    }
    scrollBottom()
    let res = null
    try {
      res = streamOn.value
        ? await routerStream('/v1/chat/completions', body,
            (_d, all) => { live.content = all; scrollBottom() },
            (_r, allR) => { live.reasoningContent = allR; live.reasoningOpen = true; live.reasoningStreaming = true; scrollBottom() },
            controller.signal, traceId
          )
        : await routerApi('/v1/chat/completions', {
            method: 'POST', body: JSON.stringify(body), signal: controller.signal,
            headers: { 'X-Trace-Id': traceId }
          })
    } catch (e) { res = null }
    const usage = res?.usage || {}
    live.promptTokens = usage.prompt_tokens || 0
    live.completionTokens = usage.completion_tokens || 0
    live.cost = Number(res?._cost || res?._headers?.['x-usage-cost'] || 0)
    live.traceId = res?._headers?.['x-trace-id'] || traceId
    round[round.length - 1].cost = live.cost
    round[round.length - 1].traceId = live.traceId
    live.durationMs = Date.now() - t0
    live.reasoningStreaming = false
    if (controller.signal.aborted) {
      live.content = (live.content ? live.content + '\n\n' : '') + '（已停止生成）'
    } else if (res && res.choices && res.choices[0]) {
      if (!streamOn.value) {
        live.content = res.choices[0].message.content || ''
        live.reasoningContent = res.choices[0].message.reasoning_content || ''
      }
    } else {
      live.content = '⚠ ' + (res && res.error ? res.error.message : (res?.message || '调用失败（router 未启动？）'))
    }
    scrollBottom()
  }
  sending.value = false
  abortController.value = null
  if (replace) await saveAssistantUpdate(live, sid0)
  else saveRound(traceId, round, sid0)
  scrollBottom()
}

function stopStreaming() {
  abortController.value?.abort()
}

/* 空状态建议卡片一键发送 */
function quickSend(s) { draft.value = s; nextTick(() => { autoGrow(); send() }) }

/** Enter 发送：输入法组合期间（选词确认）不触发发送 */
function onEnter(e) {
  if (e.isComposing || e.keyCode === 229) return
  send()
}

function resetInput() { nextTick(() => { if (inputEl.value) { inputEl.value.style.height = 'auto' } }) }

function userContentOf(m) {
  return buildUserContent(m.content || '', messageAttachments(m))
}

/* ===== 附件：图片走 image_url，文本解析为正文，其他文件保留元信息 ===== */
const TEXT_EXT = new Set(['txt', 'md', 'markdown', 'json', 'jsonl', 'csv', 'tsv', 'log', 'yaml', 'yml', 'xml', 'html', 'htm', 'css', 'js', 'jsx', 'ts', 'tsx', 'vue', 'java', 'py', 'go', 'rs', 'c', 'cpp', 'h', 'hpp', 'sql', 'sh', 'bash', 'bat', 'ini', 'conf', 'properties', 'env'])

function fileExtension(name) {
  const s = String(name || '')
  const i = s.lastIndexOf('.')
  return i >= 0 ? s.slice(i + 1).toLowerCase() : ''
}
function mimeExtension(type) {
  const map = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp', 'image/bmp': 'bmp' }
  return map[String(type || '').toLowerCase()] || ''
}
function isImageFile(f) {
  return String(f?.type || '').startsWith('image/') || ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'].includes(fileExtension(f?.name))
}
function isTextFile(f) {
  const type = String(f?.type || '').toLowerCase()
  if (type.startsWith('text/')) return true
  if (['application/json', 'application/xml', 'application/javascript', 'application/x-yaml', 'application/yaml', 'application/sql'].includes(type)) return true
  return TEXT_EXT.has(fileExtension(f?.name))
}
function attachmentLanguage(name) {
  const map = { js: 'javascript', jsx: 'javascript', ts: 'typescript', tsx: 'typescript', vue: 'vue', java: 'java', py: 'python', go: 'go', rs: 'rust', sql: 'sql', json: 'json', jsonl: 'json', md: 'markdown', html: 'html', htm: 'html', css: 'css', xml: 'xml', yaml: 'yaml', yml: 'yaml', sh: 'bash', bash: 'bash' }
  return map[fileExtension(name)] || ''
}
function formatSize(n) {
  if (!Number.isFinite(n) || n <= 0) return '0 B'
  if (n < 1024) return n + ' B'
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB'
  return (n / 1024 / 1024).toFixed(1) + ' MB'
}
function attachmentIcon(att) {
  const ext = fileExtension(att?.name)
  const map = { pdf: 'PDF', doc: 'DOC', docx: 'DOC', xls: 'XLS', xlsx: 'XLS', csv: 'CSV', json: '{}', md: 'MD', py: 'PY', js: 'JS', ts: 'TS', sql: 'SQL', txt: 'TXT' }
  return map[ext] || (att?.kind === 'text' ? 'TXT' : 'FILE')
}
function attachmentTitle(att) {
  if (!att) return ''
  const status = att.parseStatus === 'parsing' ? '解析中'
    : att.parseStatus === 'ready' ? (att.kind === 'image' ? '图片' : `已解析 ${String(att.text || '').length.toLocaleString()} 字`)
      : (att.parseNote || '未解析')
  return `${att.name || '附件'} · ${formatSize(att.size)} · ${status}`
}
function messageAttachments(m) {
  if (!m || m.role !== 'user') return []
  if (m.attachments?.length) return m.attachments
  return (m.images || []).map((u, i) => ({
    id: `${m.traceId || 'legacy'}-img-${i}`, kind: 'image', name: `图片${i + 1}`,
    mime: 'image/*', size: 0, data: u, text: '', parseStatus: 'ready', parseNote: ''
  }))
}
function attachmentImages(list) {
  return (list || []).filter(a => a && a.kind === 'image' && a.data).map(a => a.data)
}
function attachmentText(list) {
  const sections = []
  let used = 0
  for (const a of list || []) {
    if (!a || a.kind === 'image') continue
    const head = `[附件：${a.name || '未命名文件'}]`
    if (a.text) {
      const remain = MAX_ATTACHMENT_TEXT_TOTAL - used
      if (remain <= 0) { sections.push(`${head}（文本长度超出上限，已省略）`); continue }
      const body = a.text.length > remain ? a.text.slice(0, remain) + '\n…（已截断）' : a.text
      used += body.length
      sections.push(`${head}\n\`\`\`${attachmentLanguage(a.name)}\n${body}\n\`\`\``)
    } else {
      sections.push(`${head}（${a.parseNote || '二进制文件，未解析内容'}，大小 ${formatSize(a.size)}）`)
    }
  }
  return sections.join('\n\n')
}
function buildUserContent(text, list) {
  const fullText = [text || '', attachmentText(list)].filter(Boolean).join('\n\n')
  const imgs = attachmentImages(list)
  return imgs.length
    ? [{ type: 'text', text: fullText }, ...imgs.map(u => ({ type: 'image_url', image_url: { url: u } }))]
    : fullText
}
function nextAttachmentId() {
  attachmentSeq += 1
  return 'att-' + Date.now() + '-' + attachmentSeq
}
function readAsDataURL(f) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.onerror = () => reject(reader.error || new Error('读取附件失败'))
    reader.readAsDataURL(f)
  })
}
function readAsText(f) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ''))
    reader.onerror = () => reject(reader.error || new Error('读取附件失败'))
    reader.readAsText(f)
  })
}
function clipboardFileName(f) {
  const ext = mimeExtension(f?.type) || fileExtension(f?.name) || (isImageFile(f) ? 'png' : 'txt')
  const prefix = isImageFile(f) ? '剪贴板图片' : '剪贴板文件'
  const d = new Date()
  const p = n => String(n).padStart(2, '0')
  return `${prefix}-${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}.${ext}`
}
async function addFiles(fileList) {
  const files = Array.from(fileList || [])
  if (!files.length) return
  if (!selModel.value) { attachmentHint.value = '请先选择模型再添加附件'; return }
  let added = 0
  const skipped = []
  for (const f of files) {
    const label = f.name || clipboardFileName(f)
    if ((f.size || 0) > MAX_ATTACHMENT_SIZE) { skipped.push(`${label}（超过 20MB）`); continue }
    const image = isImageFile(f)
    if (image && !hasMultimodal.value) { skipped.push(`${label}（当前模型不支持图片）`); continue }
    const att = {
      id: nextAttachmentId(), name: label, mime: f.type || 'application/octet-stream', size: f.size || 0,
      kind: image ? 'image' : (isTextFile(f) ? 'text' : 'file'),
      data: '', text: '', parseStatus: 'parsing', parseNote: '解析中…'
    }
    pendingAttachments.value.push(att)
    added += 1
    try {
      if (image) {
        att.data = await readAsDataURL(f)
        att.parseStatus = 'ready'
        att.parseNote = ''
      } else if (att.kind === 'text') {
        const raw = await readAsText(f)
        const truncated = raw.length > MAX_ATTACHMENT_TEXT
        att.text = truncated ? raw.slice(0, MAX_ATTACHMENT_TEXT) : raw
        att.parseStatus = 'ready'
        att.parseNote = `已解析 ${raw.length.toLocaleString()} 字${truncated ? '（已截断）' : ''}`
      } else {
        att.parseStatus = 'unsupported'
        att.parseNote = '二进制文件，仅发送元信息'
      }
    } catch (e) {
      att.parseStatus = 'error'
      att.parseNote = '读取失败，已跳过内容'
    }
  }
  const notes = []
  if (added) notes.push(`已添加 ${added} 个附件`)
  if (skipped.length) notes.push(`已跳过：${skipped.join('、')}`)
  attachmentHint.value = notes.join('；')
}
function onFiles(ev) {
  addFiles(ev.target.files)
  ev.target.value = ''
}
function onDragEnter(ev) {
  if (!canAttach.value) return
  const types = Array.from(ev.dataTransfer?.types || [])
  if (types.length && !types.includes('Files')) return
  dragDepth += 1
  dragging.value = true
}
function onDragLeave() {
  if (!canAttach.value) return
  dragDepth = Math.max(0, dragDepth - 1)
  if (!dragDepth) dragging.value = false
}
function onDrop(ev) {
  dragDepth = 0
  dragging.value = false
  const files = Array.from(ev.dataTransfer?.files || [])
  if (!files.length) return
  ev.preventDefault()
  if (!canAttach.value) { attachmentHint.value = '请先选择模型再添加附件'; return }
  addFiles(files)
}

/* ===== 特殊模式 ===== */
const TEMPLATES = {
  embedding: { model: '', input: ['在这里输入需要向量化的文本'] },
  rerank: { model: '', query: '查询语句', documents: ['文档一……', '文档二……', '文档三……'] },
  // Jev /v1/systemone 新契约：type = noul | score | choice，criteria 描述档位/选项
  laya: {
    model: 'laya', state: '待判断的状态文本或结构化对象', state_id: 's1',
    questions: {
      is_valid: { type: 'noul', instructions: '该状态是否满足判断条件？' },
      level: { type: 'score', instructions: '评估紧急程度', criteria: ['低', '中', '高'] },
      intent: { type: 'choice', instructions: '选择意图', criteria: { a: '选项A', b: '选项B' } }
    }
  },
  nanojev: {
    model: 'nanojev', state: '待判断的状态文本或结构化对象', state_id: 's1',
    questions: {
      is_valid: { type: 'noul', instructions: '该状态是否满足判断条件？' },
      level: { type: 'score', instructions: '评估风险等级', criteria: ['低', '中', '高'] },
      intent: { type: 'choice', instructions: '选择意图', criteria: { a: '选项A', b: '选项B' } }
    }
  }
}

function resetTemplate() {
  const m = specialModel.value
  if (!m) return
  const cat = m['jv-category'] || ''
  const tplKey = /向量|Embedding/i.test(cat) ? 'embedding'
    : /重排|Rerank/i.test(cat) ? 'rerank'
    : /nanojev/i.test(m.id) ? 'nanojev' : 'laya'
  const tpl = JSON.parse(JSON.stringify(TEMPLATES[tplKey]))
  tpl.model = m.id
  specialBody.value = JSON.stringify(tpl, null, 2)
  const jev = tplKey === 'laya' || tplKey === 'nanojev'
  specialPath.value = jev
    ? (specialPaths.value.includes('/v1/systemone') ? '/v1/systemone' : (specialPaths.value[0] || ''))
    : (specialPaths.value[0] || '')
}

async function sendSpecial() {
  if (!selSpecialModel.value || !specialPath.value) return
  if (!currentKey.value) { alert('请先点击输入框上方的钥匙图标，保存 API Key'); return }
  let body
  try { body = JSON.parse(specialBody.value) } catch (e) { alert('请求体不是合法 JSON：' + e.message); return }
  sending.value = true
  specialResp.value = ''
  if (streamOn.value) body.stream = true
  const traceId = 'tr-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8)
  const res = streamOn.value
    ? await routerStream(specialPath.value, body, undefined, undefined, undefined, traceId).catch(() => null)
    : await routerApi(specialPath.value, { method: 'POST', body: JSON.stringify(body), headers: { 'X-Trace-Id': traceId } }).catch(() => null)
  sending.value = false
  if (res === null) { specialResp.value = '请求失败（router 未启动？）'; specialStatus.value = 'ERROR'; return }
  specialStatus.value = res.error ? 'ERROR' : 'OK'
  specialMeta.value = {
    traceId: res?._headers?.['x-trace-id'] || traceId,
    cost: Number(res?._cost || res?._headers?.['x-usage-cost'] || 0)
  }
  specialResp.value = JSON.stringify(res, null, 2)
}

/* ===== 工具 ===== */
function scrollBottom() { nextTick(() => { if (msgsEl.value) msgsEl.value.scrollTop = msgsEl.value.scrollHeight }) }

/** 跳到 dashboard 使用日志并预填当前 traceId */
function goUsageLogs(traceId) {
  if (!traceId) return
  const path = '/fe-dashboard/usage-logs?traceId=' + encodeURIComponent(traceId)
  const nav = window.__genaiNavigate || window.proxy?.__genaiNavigate
  if (typeof nav === 'function') { nav(path); return }
  window.open(path, '_blank')
}

async function copyGeneratedCode() {
  try { await navigator.clipboard.writeText(generatedCode.value) } catch (e) { /* 忽略剪贴板权限失败 */ }
}
</script>

<style>
/* ============================================================
   体验中心 · 聊天 UI（DeepSeek Platform 风格：白底 / 气泡 / 大输入框）
   ============================================================ */
.pg { height: 100%; min-height: 0; display: flex; flex-direction: column; }
.pg .page-header { flex-shrink: 0; }

/* ===== 模式 tabs ===== */
.mode-tabs { display: flex; gap: 6px; background: var(--bg-soft); padding: 3px; border-radius: 10px; }
.mode-tab {
  padding: 6px 14px; border: none; border-radius: 8px; background: transparent;
  font-size: 13px; color: var(--text-secondary); cursor: pointer; transition: all .15s;
}
.mode-tab:hover { color: var(--text-primary); }
.mode-tab.active { background: #fff; color: var(--text-primary); font-weight: 600; box-shadow: var(--shadow-xs); }

/* 流式开关 */
.stream-toggle {
  display: inline-flex; align-items: center; gap: 5px; flex-shrink: 0;
  font-size: 12.5px; color: var(--text-secondary); cursor: pointer; user-select: none;
  padding: 4px 10px; border: 1px solid var(--border); border-radius: 8px; background: #fff;
  transition: border-color .15s;
}
.stream-toggle:hover { border-color: var(--text-quaternary); }
.stream-toggle input { accent-color: var(--accent, #4d6bfe); cursor: pointer; }

/* ===== 布局 ===== */
.chat-layout { display: flex; gap: 12px; flex: 1; min-height: 0; overflow: hidden; }
.chat-side {
  width: 264px; flex-shrink: 0; display: flex; flex-direction: column; min-height: 0;
  background: #fff; border: 1px solid var(--border); border-radius: var(--radius-lg);
  overflow-y: auto;
}
.chat-side-block { padding: 12px 12px 14px; }
.chat-side-block.bordered { border-top: 1px solid var(--border-light); }
.chat-side.collapsed { width: 46px; align-items: center; }
.chat-side.collapsed .chat-side-block { padding: 12px 6px; }
.side-head-row { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.chat-side.collapsed .side-head-row { margin-bottom: 0; }
.side-toggle {
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  width: 30px; height: 30px; padding: 0;
  border: 1px solid var(--border); border-radius: 7px; background: #fff;
  color: var(--text-tertiary); cursor: pointer;
}
.side-toggle:hover { color: var(--accent); border-color: var(--accent); }
.side-toggle svg { width: 16px; height: 16px; }
.session-search {
  width: 100%; height: 30px; margin-bottom: 8px; padding: 0 9px;
  border: 1px solid var(--border); border-radius: var(--radius-sm);
  background: var(--bg-page); color: var(--text-primary); font-size: 12px;
}
.session-search:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.session-group-label {
  padding: 6px 8px 3px; font-size: 10.5px; font-weight: 600;
  color: var(--text-quaternary); letter-spacing: .04em;
}
.chat-main {
  flex: 1; min-width: 0; display: flex; flex-direction: column;
  background: #fff; border: 1px solid var(--border); border-radius: var(--radius-lg);
  overflow: hidden; position: relative;
}

/* ===== 配置面板触发按钮（输入框上方工具条内） ===== */
.key-fab {
  margin-left: auto; flex-shrink: 0;
  display: flex; align-items: center; gap: 6px; max-width: 180px;
  height: 32px; padding: 0 10px; border: 1px solid var(--border); border-radius: 999px;
  background: #fff; color: var(--text-secondary); font-size: 12px; cursor: pointer;
  transition: all .15s; box-shadow: var(--shadow-xs);
}
.key-fab:hover { border-color: var(--accent); color: var(--accent); background: var(--accent-soft-2); }
.key-fab.ok { color: var(--success); }
.key-fab.open { border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }
.key-fab svg { width: 14px; height: 14px; flex-shrink: 0; }
.key-fab-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* ===== 配置面板（fixed 锚定触发按钮，向上弹出） ===== */
.config-pop {
  position: fixed; z-index: 90;
  width: 320px; max-height: min(480px, 62vh); overflow-y: auto;
  background: #fff; border: 1px solid var(--border); border-radius: 12px;
  box-shadow: 0 12px 36px rgba(0,0,0,0.16); padding: 14px;
  transform-origin: bottom right;
}
.gw-pop-enter-active, .gw-pop-leave-active { transition: opacity .18s ease, transform .2s ease; }
.gw-pop-enter-from, .gw-pop-leave-to { opacity: 0; transform: translateY(10px) scale(.97); }
.key-drawer-head {
  display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;
}
.config-pop .key-drawer-head { margin-bottom: 10px; }
.key-drawer-close {
  width: 26px; height: 26px; border: none; background: none; border-radius: 6px;
  color: var(--text-tertiary); cursor: pointer; display: flex; align-items: center; justify-content: center;
}
.key-drawer-close:hover { background: var(--bg-soft); color: var(--text-primary); }
.key-drawer-close svg { width: 15px; height: 15px; }
.key-error {
  font-size: 12px; color: var(--danger, #e5484d); background: rgba(229,72,77,0.08);
  border: 1px solid rgba(229,72,77,0.25); border-radius: 8px; padding: 6px 10px; margin-bottom: 8px;
}
.drawer-section { padding-bottom: 12px; }
.drawer-section.bordered { border-top: 1px solid var(--border-light); padding-top: 12px; }
.drawer-section-title { font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 8px; }

/* ===== 左侧 ===== */
.new-chat-btn {
  display: flex; align-items: center; justify-content: center; gap: 7px; flex: 1; min-width: 0;
  height: 34px; border: 1px solid var(--border); border-radius: var(--radius);
  background: #fff; font-size: 13px; color: var(--text-primary); cursor: pointer;
  transition: background .15s, border-color .15s;
}
.new-chat-btn:hover { background: var(--bg-soft); border-color: var(--text-quaternary); }
.new-chat-btn svg { width: 14px; height: 14px; color: var(--accent); }
.session-list { max-height: none; flex: 1; min-height: 120px; overflow-y: auto; display: flex; flex-direction: column; gap: 2px; }
.session-item2 {
  position: relative; display: flex; align-items: center; gap: 6px; padding: 6px 8px; cursor: pointer;
  font-size: 12.5px; color: var(--text-secondary); border-radius: var(--radius-sm);
  transition: background .12s;
}
.session-item2:hover { background: var(--bg-soft); }
.session-item2:hover .session-more { opacity: 1; }
.session-item2.active { background: var(--accent-soft); color: var(--accent); font-weight: 500; }
.session-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.session-pin { flex-shrink: 0; display: flex; color: var(--accent); }
.session-pin svg { width: 12px; height: 12px; }
.session-rename-input {
  flex: 1; min-width: 0; height: 24px; padding: 0 6px; border: 1px solid var(--accent);
  border-radius: 5px; font-size: 12.5px; color: var(--text-primary); background: #fff;
}
.session-more {
  position: relative; opacity: 0; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center;
  width: 22px; height: 22px; padding: 0; border: none; border-radius: 5px;
  background: transparent; color: var(--text-tertiary); cursor: pointer; transition: opacity .15s, background .15s;
}
.session-more:hover, .session-more:focus { opacity: 1; background: var(--bg-page); color: var(--text-primary); }
.session-more svg { width: 15px; height: 15px; }
.session-more[data-tip]:hover::after {
  content: attr(data-tip); position: absolute; bottom: calc(100% + 5px); left: 50%;
  transform: translateX(-50%); padding: 3px 7px; border-radius: 5px;
  background: #1f2430; color: #fff; font-size: 11px; white-space: nowrap; pointer-events: none; z-index: 80;
}
.session-menu {
  position: fixed; z-index: 100; width: 180px; padding: 6px;
  border: 1px solid var(--border); border-radius: 10px; background: #fff; box-shadow: var(--shadow-lg);
}
.session-menu-item {
  display: flex; align-items: center; gap: 9px; width: 100%; padding: 8px 10px;
  border: none; border-radius: 7px; background: transparent; color: var(--text-primary);
  font-size: 12.5px; text-align: left; cursor: pointer;
}
.session-menu-item:hover { background: var(--bg-soft); color: var(--accent); }
.session-menu-item svg { width: 15px; height: 15px; color: var(--text-tertiary); }
.session-menu-item:hover svg { color: var(--accent); }
.session-menu-item.danger { color: var(--danger); }
.session-menu-item.danger svg { color: var(--danger); }
.session-menu-item.danger:hover { background: var(--danger-soft); color: var(--danger); }
.side-empty { padding: 14px 0; font-size: 12px; color: var(--text-tertiary); text-align: center; }
.side-note { font-size: 11.5px; color: var(--text-tertiary); margin-top: 6px; line-height: 1.5; }
.side-title { font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 8px; }
.side-link { background: none; border: none; font-size: 12px; color: var(--text-tertiary); cursor: pointer; margin-top: 6px; padding: 0; }
.side-link:hover { color: var(--danger); }
.key-meta { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; }
.key-meta-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 11.5px; }
.key-limits { color: var(--text-tertiary); }
.key-meta-row.muted { color: var(--text-tertiary); }

/* ===== 输入框上方工具条：模型选择 + 流式 + 配置触发 ===== */
.input-toolbar {
  position: relative; display: flex; align-items: center; gap: 10px;
  margin-bottom: 10px;
}
/* 独立 class：避开全局 .model-picker 的 max-height / overflow 裁剪 */
.model-select { width: 300px; overflow: visible; max-height: none; }
.toolbar-hint { flex-shrink: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.thinking-toggle { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--text-secondary); white-space: nowrap; }
.thinking-select {
  height: 26px; padding: 0 6px; border: 1px solid var(--border); border-radius: 6px;
  background: var(--bg-page); color: var(--text-secondary); font-size: 12px; cursor: pointer;
}
.chat-input .input-toolbar { margin-bottom: 10px; }

/* ===== 消息区 ===== */
.chat-msgs { flex: 1; min-height: 0; overflow-y: auto; padding: 20px 24px; display: flex; flex-direction: column; gap: 16px; }
.chat-msg { display: flex; gap: 10px; max-width: 860px; }
.chat-msg.user { align-self: flex-end; flex-direction: row-reverse; max-width: 70%; }
.chat-msg.assistant { align-self: flex-start; }
.msg-avatar {
  width: 30px; height: 30px; flex-shrink: 0; border-radius: 8px;
  background: linear-gradient(135deg, #1A1A1A, #3A3A3A); color: #fff;
  font-size: 10px; font-weight: 700; display: flex; align-items: center; justify-content: center;
  margin-top: 2px;
}
.msg-col { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.chat-msg.user .msg-col { align-items: flex-end; }
.msg-meta { font-size: 11px; color: var(--text-tertiary); display: flex; align-items: center; gap: 6px; padding-left: 2px; }
.msg-stat { font-size: 10px; background: var(--bg-soft); border-radius: 4px; padding: 0 5px; }
.msg-log-link {
  border: none; background: none; padding: 0; font-size: 10.5px;
  color: var(--accent); cursor: pointer; text-decoration: underline; text-underline-offset: 2px;
}
.msg-log-link:hover { color: var(--primary-hover, var(--accent)); }
.chat-bubble {
  padding: 10px 14px; border-radius: var(--radius-lg); font-size: 13.5px; line-height: 1.7;
  white-space: pre-wrap; word-break: break-word; box-shadow: var(--shadow-xs);
}
.chat-msg.user .chat-bubble { background: var(--accent); color: #fff; border-bottom-right-radius: 4px; }
.chat-msg.assistant .chat-bubble { background: #fff; border: 1px solid var(--border); color: var(--text-primary); border-top-left-radius: 4px; }
.msg-text { white-space: pre-wrap; }
.msg-img { max-width: 200px; border-radius: 8px; display: block; margin-bottom: 6px; border: 1px solid rgba(255,255,255,.3); }
.msg-attachment { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; }
.msg-attachment .msg-img { max-width: 96px; margin-bottom: 0; }
.msg-attachment-icon {
  display: inline-flex; align-items: center; justify-content: center; width: 28px; height: 28px;
  border-radius: 6px; background: rgba(255,255,255,.18); font-size: 9px; font-weight: 700;
}
.msg-attachment-name { max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11px; }

/* ===== 消息操作栏：复制 / 引用 / 收藏 / 反馈 / 编辑 ===== */
.msg-actions { position: relative; display: flex; align-items: center; gap: 4px; padding: 2px; }
.chat-msg.user .msg-actions { justify-content: flex-end; }
.msg-action {
  position: relative; display: inline-flex; align-items: center; justify-content: center;
  width: 28px; height: 28px; padding: 0; border: none; border-radius: 6px;
  background: transparent; color: var(--text-tertiary); cursor: pointer; transition: all .15s;
}
.msg-action svg { width: 16px; height: 16px; }
.msg-action:hover { color: var(--accent); background: var(--bg-soft); }
.msg-action.active { color: var(--accent); }
.msg-action[data-tip]:hover::after {
  content: attr(data-tip); position: absolute; bottom: calc(100% + 6px); left: 50%;
  transform: translateX(-50%); padding: 4px 8px; border-radius: 6px;
  background: #1f2430; color: #fff; font-size: 11px; line-height: 1.2; white-space: nowrap;
  pointer-events: none; z-index: 50; box-shadow: var(--shadow-sm);
}
.feedback-pop {
  position: absolute; top: calc(100% + 6px); right: 0; z-index: 30;
  width: 280px; padding: 12px; border: 1px solid var(--border); border-radius: var(--radius-md);
  background: #fff; box-shadow: var(--shadow-lg);
}
.chat-msg.user .feedback-pop { right: 0; }
.feedback-head { font-size: 12px; font-weight: 600; color: var(--text-primary); margin-bottom: 8px; }
.feedback-options { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.feedback-opt {
  padding: 4px 9px; border: 1px solid var(--border); border-radius: 999px;
  background: var(--bg-page); color: var(--text-secondary); font-size: 11px; cursor: pointer;
}
.feedback-opt:hover, .feedback-opt.active { border-color: var(--accent); color: var(--accent); background: var(--accent-soft-2); }
.feedback-input {
  width: 100%; height: 30px; padding: 0 8px; border: 1px solid var(--border); border-radius: 6px;
  font-size: 12px; color: var(--text-primary); background: var(--bg-page);
}
.feedback-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; }
.feedback-foot button { font-size: 11px; padding: 4px 10px; border-radius: 6px; cursor: pointer; }
.feedback-foot .btn-ghost { border: 1px solid var(--border); background: #fff; color: var(--text-secondary); }
.feedback-foot .btn-primary { border: 1px solid var(--accent); background: var(--accent); color: #fff; }

.quote-bar, .edit-bar {
  display: flex; align-items: center; gap: 8px; margin-bottom: 8px; padding: 6px 10px;
  border: 1px solid var(--border); border-radius: var(--radius); background: var(--bg-soft);
  font-size: 11.5px; color: var(--text-secondary);
}
.quote-label { flex-shrink: 0; font-weight: 600; color: var(--accent); }
.quote-text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.quote-clear { flex-shrink: 0; border: none; background: none; color: var(--text-tertiary); font-size: 16px; cursor: pointer; line-height: 1; }
.quote-clear:hover { color: var(--danger); }

/* ===== 思考过程（reasoning_content）：可折叠 ===== */
.reasoning-block { align-self: stretch; max-width: 100%; }
.reasoning-toggle {
  display: inline-flex; align-items: center; gap: 5px; cursor: pointer;
  background: none; border: none; padding: 3px 2px; font-size: 11.5px;
  color: var(--text-tertiary); transition: color .15s;
}
.reasoning-toggle:hover { color: var(--accent); }
.reasoning-icon { width: 13px; height: 13px; transition: transform .2s; }
.reasoning-icon.open { transform: rotate(90deg); }
.reasoning-live { font-size: 10.5px; color: var(--accent); animation: reasoning-pulse 1.2s ease-in-out infinite; }
@keyframes reasoning-pulse { 0%,100% { opacity: 1; } 50% { opacity: .4; } }
.reasoning-body {
  margin: 2px 0 6px; padding: 10px 14px; border-radius: var(--radius-lg);
  background: var(--bg-soft); border: 1px dashed var(--border);
  color: var(--text-secondary); font-size: 12.5px; line-height: 1.65;
  white-space: pre-wrap; word-break: break-word; max-height: 320px; overflow-y: auto;
}

/* ===== 空状态（欢迎 + 建议） ===== */
.chat-welcome { margin: auto; text-align: center; max-width: 560px; }
.welcome-badge {
  display: inline-block; padding: 5px 14px; margin-bottom: 16px; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent); font-size: 12px; font-weight: 600; letter-spacing: 1px;
}
.chat-welcome h3 { font-size: 22px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px; }
.chat-welcome p { font-size: 13px; color: var(--text-secondary); margin-bottom: 22px; }
.suggest-row { display: flex; flex-direction: column; gap: 8px; }
.suggest-card {
  padding: 11px 16px; border: 1px solid var(--border); border-radius: var(--radius-md);
  background: #fff; font-size: 13px; color: var(--text-secondary); cursor: pointer; text-align: left;
  transition: all .15s;
}
.suggest-card:hover { border-color: var(--accent); color: var(--accent); background: var(--accent-soft-2); transform: translateY(-1px); box-shadow: var(--shadow-sm); }

/* ===== 输入区 ===== */
.chat-input { flex-shrink: 0; padding: 12px 16px 10px; border-top: 1px solid var(--border-light); background: #fff; }
.attachment-previews { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.attachment-chip {
  position: relative; display: flex; align-items: center; gap: 6px;
  max-width: 240px; min-height: 42px; padding: 5px 24px 5px 6px;
  border-radius: 8px; border: 1px solid var(--border); background: var(--bg-page);
}
.attachment-chip > img { width: 34px; height: 34px; border-radius: 5px; object-fit: cover; flex-shrink: 0; }
.attachment-icon {
  display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
  width: 34px; height: 34px; border-radius: 5px; background: var(--accent-soft-2);
  color: var(--accent); font-size: 10px; font-weight: 700;
}
.attachment-name {
  min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  font-size: 12px; color: var(--text-primary);
}
.attachment-note { flex-shrink: 0; font-size: 10px; color: var(--text-quaternary); }
.attachment-hint { margin-bottom: 6px; font-size: 11px; color: var(--text-tertiary); }
.img-chip-del {
  position: absolute; right: 3px; top: 3px; width: 16px; height: 16px; border-radius: 50%;
  background: rgba(0,0,0,.45); color: #fff; border: none; font-size: 11px; line-height: 1; cursor: pointer;
}
.input-row {
  position: relative;
  display: flex; align-items: flex-end; gap: 10px;
  border: 1px solid var(--border); border-radius: var(--radius-xl); background: var(--bg-page);
  padding: 8px 8px 8px 12px; transition: border-color .15s, box-shadow .15s;
}
.input-row:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); background: #fff; }
.input-row.drag-over { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); background: #fff; }
.drop-overlay {
  position: absolute; inset: 0; border-radius: inherit; pointer-events: none;
  display: flex; align-items: center; justify-content: center;
  background: var(--accent-soft-2); border: 2px dashed var(--accent);
  color: var(--accent); font-size: 13px; font-weight: 600;
}
.upload-btn {
  display: flex; align-items: center; justify-content: center; gap: 5px;
  height: 32px; padding: 0 10px; flex-shrink: 0;
  border: 1px solid var(--border); border-radius: var(--radius);
  background: var(--bg-page); color: var(--text-secondary); font-size: 12px; cursor: pointer; transition: all .15s;
}
.upload-btn:hover { border-color: var(--accent); color: var(--accent); background: var(--accent-soft-2); }
.upload-btn svg { width: 15px; height: 15px; }
.chat-textarea {
  flex: 1; border: none; outline: none; background: none; resize: none;
  font-size: 13.5px; line-height: 1.6; color: var(--text-primary);
  max-height: 160px; padding: 5px 0; font-family: inherit;
}
.chat-textarea::placeholder {
  color: var(--text-quaternary); font-size: 12px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.send-btn {
  width: 34px; height: 34px; flex-shrink: 0; border-radius: 50%; border: none;
  background: var(--primary); color: #fff; cursor: pointer;
  display: flex; align-items: center; justify-content: center; transition: opacity .15s, background .15s;
}
.send-btn:hover { background: var(--primary-hover); }
.send-btn:disabled { opacity: .3; cursor: not-allowed; }
.send-btn svg { width: 15px; height: 15px; }
.send-btn.stop-btn { background: var(--danger, #e5484d); }
.send-btn.stop-btn:hover { background: #c73b40; }

/* ===== Markdown 回复渲染 ===== */
.md-body { white-space: normal; line-height: 1.7; }
.md-body > *:first-child { margin-top: 0; }
.md-body > *:last-child { margin-bottom: 0; }
.md-body p { margin: 0 0 8px; }
.md-body h3, .md-body h4, .md-body h5, .md-body h6 { margin: 14px 0 8px; line-height: 1.35; }
.md-body h3 { font-size: 16px; }
.md-body h4 { font-size: 14.5px; }
.md-body ul, .md-body ol { margin: 6px 0 10px; padding-left: 22px; }
.md-body li { margin: 3px 0; }
.md-body blockquote {
  margin: 8px 0; padding: 6px 12px; border-left: 3px solid var(--accent);
  background: var(--accent-soft-2); color: var(--text-secondary); border-radius: 0 6px 6px 0;
}
.md-body code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
  background: rgba(15, 23, 42, 0.07); border-radius: 4px; padding: 1px 5px;
}
.md-body pre {
  margin: 8px 0 10px; padding: 12px 14px; border-radius: 8px; overflow-x: auto;
  background: #0f172a; color: #e2e8f0;
}
.md-body pre code { background: none; color: inherit; padding: 0; font-size: 12px; line-height: 1.55; }
.md-code-block {
  margin: 8px 0 10px; border-radius: 8px; overflow: hidden;
  background: #0f172a; color: #e2e8f0;
}
.md-code-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 5px 10px; background: #1e293b; color: #94a3b8; font-size: 11px;
}
.md-code-copy {
  padding: 2px 8px; border: 1px solid rgba(148,163,184,.35); border-radius: 5px;
  background: transparent; color: #cbd5e1; font-size: 11px; cursor: pointer;
}
.md-code-copy:hover { border-color: #94a3b8; color: #fff; }
.md-code-block pre { margin: 0; padding: 12px 14px; border-radius: 0; background: transparent; }
.md-body a { color: var(--accent); text-decoration: underline; text-underline-offset: 2px; }
.md-body hr { border: none; border-top: 1px solid var(--border-light); margin: 12px 0; }
.md-table-wrap { overflow-x: auto; margin: 8px 0 12px; }
.md-body table { border-collapse: collapse; font-size: 12.5px; min-width: 280px; }
.md-body th, .md-body td { border: 1px solid var(--border-light); padding: 6px 9px; }
.md-body th { background: var(--bg-soft); font-weight: 600; }

/* ===== 调试参数 / 变量填值 ===== */
.var-fill { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.var-fill-title { font-size: 12px; font-weight: 600; color: var(--text-secondary); }
.var-fill-row { display: flex; align-items: center; gap: 8px; }
.var-fill-row label { flex-shrink: 0; font-family: ui-monospace, Menlo, monospace; font-size: 11.5px; color: var(--accent); }
.var-fill-row .form-input { flex: 1; min-width: 0; }
.param-grid { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; }
.param-grid label { display: flex; flex-direction: column; gap: 5px; font-size: 11.5px; color: var(--text-secondary); }
.param-grid .form-input { width: 100%; min-width: 0; }
.spinner {
  width: 14px; height: 14px; border: 2px solid rgba(255,255,255,.3);
  border-top-color: #fff; border-radius: 50%; animation: gw-spin .7s linear infinite;
}
@keyframes gw-spin { to { transform: rotate(360deg); } }
.input-foot { text-align: center; font-size: 11px; color: var(--text-quaternary); margin-top: 6px; }

/* ===== 特殊模式：复用聊天模式的上下分区（响应在上、输入在下） ===== */
.special-wrap { display: flex; flex-direction: column; flex: 1; min-height: 0; }
.special-resp { flex: 1; min-height: 0; overflow-y: auto; padding: 20px 24px; display: flex; flex-direction: column; gap: 16px; }
.special-empty { padding-top: 24px; }
.special-resp-head { display: flex; align-items: center; gap: 8px; }
.special-json { margin: 0; font-family: ui-monospace, Menlo, monospace; font-size: 12px; white-space: pre-wrap; word-break: break-all; color: var(--text-primary); }
.special-input { flex-shrink: 0; padding: 12px 16px 10px; border-top: 1px solid var(--border-light); background: #fff; }
.special-wrap .input-toolbar { margin-bottom: 10px; }
.special-head { font-size: 13px; color: var(--text-secondary); margin-bottom: 8px; }
.special-head b { color: var(--text-primary); }
.special-head code { background: var(--bg-soft); padding: 1px 6px; border-radius: 4px; font-size: 12px; }
.special-editor {
  flex: 1; border: none; outline: none; background: none; resize: none;
  font-size: 12.5px; line-height: 1.6; color: var(--text-primary);
  min-height: 60px; max-height: 200px; padding: 5px 0; font-family: ui-monospace, Menlo, monospace;
}
.special-editor::placeholder { color: var(--text-quaternary); }

/* ===== 调试工作台 / 对比 / 引用 / 可视化 / 代码弹窗 ===== */
.debug-dock {
  position: absolute; right: 0; top: 0; bottom: 0; z-index: 40;
  width: 340px; overflow-y: auto; padding: 14px;
  background: #fff; border-left: 1px solid var(--border); box-shadow: -6px 0 18px rgba(0,0,0,.05);
}
.chat-main.debug-with-dock .chat-msgs, .chat-main.debug-with-dock .chat-input { margin-right: 340px; }
.compare-select { width: 180px; }
.dock-field { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 11.5px; color: var(--text-secondary); }
.dock-field input[type=range] { flex: 1; min-width: 0; }
.dock-field .form-input { width: 110px; }
.citation-block { align-self: stretch; max-width: 100%; }
.citation-body { margin: 2px 0 6px; padding: 8px 12px; border: 1px dashed var(--border); border-radius: var(--radius-lg); background: var(--bg-soft); }
.citation-item + .citation-item { border-top: 1px solid var(--border-light); margin-top: 8px; padding-top: 8px; }
.citation-head { font-size: 11.5px; font-weight: 600; color: var(--accent); }
.citation-text { font-size: 11.5px; color: var(--text-secondary); white-space: pre-wrap; word-break: break-word; max-height: 120px; overflow-y: auto; }
.compare-block { margin: 4px 0 10px; padding: 12px; border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--bg-page); }
.compare-head { display: flex; align-items: center; gap: 10px; font-size: 12px; font-weight: 600; margin-bottom: 10px; }
.compare-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.compare-col { min-width: 0; padding: 10px; border-radius: var(--radius); background: #fff; border: 1px solid var(--border-light); }
.compare-model { font-size: 11.5px; font-weight: 600; color: var(--accent); margin-bottom: 6px; }
.compare-foot { display: flex; gap: 10px; margin-top: 8px; font-size: 10.5px; color: var(--text-tertiary); }
.special-view-switch { display: inline-flex; gap: 4px; margin-left: auto; }
.special-view-switch button { border: 1px solid var(--border); background: #fff; border-radius: 6px; padding: 3px 8px; font-size: 11px; color: var(--text-secondary); cursor: pointer; }
.special-view-switch button.active { border-color: var(--accent); color: var(--accent); }
.viz-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.viz-card { padding: 12px; border: 1px solid var(--border); border-radius: var(--radius-md); background: #fff; }
.viz-card-head { font-size: 12.5px; font-weight: 600; margin-bottom: 8px; }
.viz-bar-row { display: flex; align-items: center; gap: 8px; margin-bottom: 5px; font-size: 11px; }
.viz-bar-label { width: 92px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-secondary); }
.viz-bar-track { flex: 1; height: 7px; border-radius: 4px; background: var(--bg-soft); overflow: hidden; }
.viz-bar-track i { display: block; height: 100%; background: var(--accent); }
.viz-bar-value { width: 48px; text-align: right; font-family: ui-monospace, Menlo, monospace; color: var(--text-tertiary); }
.viz-value, .viz-vector { font-family: ui-monospace, Menlo, monospace; font-size: 11.5px; word-break: break-all; }
.embedding-row { display: flex; gap: 8px; align-items: flex-start; margin-bottom: 6px; }
.embedding-row .viz-bar-label { flex: 0 0 92px; }
.sim-matrix-wrap { margin-top: 10px; overflow-x: auto; }
.sim-matrix { border-collapse: collapse; font-size: 11px; font-family: ui-monospace, Menlo, monospace; }
.sim-matrix th, .sim-matrix td { border: 1px solid var(--border); padding: 4px 7px; text-align: center; white-space: nowrap; }
.sim-matrix th { background: var(--bg-soft); color: var(--text-secondary); font-weight: 500; }
.sim-matrix td.diagonal { color: var(--accent); font-weight: 600; }
.code-modal-mask { position: fixed; inset: 0; z-index: 200; background: rgba(15,23,42,.45); display: flex; align-items: center; justify-content: center; }
.code-modal { width: min(720px, 92vw); max-height: 80vh; overflow-y: auto; padding: 16px; border-radius: 12px; background: #fff; box-shadow: var(--shadow-lg); }
.code-lang-tabs { display: flex; gap: 6px; margin-bottom: 10px; }
.code-lang-tabs button { border: 1px solid var(--border); border-radius: 6px; background: #fff; padding: 4px 12px; font-size: 12px; cursor: pointer; }
.code-lang-tabs button.active { border-color: var(--accent); color: var(--accent); }
.code-modal-body { margin: 0; padding: 14px; border-radius: 8px; background: #0f172a; color: #e2e8f0; font-size: 12px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }

/* ===== 响应式 ===== */
@media (max-width: 960px) {
  .chat-layout { flex-direction: column; overflow-y: auto; }
  .chat-side { width: 100%; max-height: 200px; }
  .chat-main { flex: 1 0 320px; min-height: 320px; }
  .model-select { width: 100%; }
  .topbar-hint, .toolbar-hint { display: none; }
  .chat-msg.user { max-width: 88%; }
}
</style>
