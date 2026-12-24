import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from 'react'
import { ArrowUp, BookOpen, ChevronRight, Copy, PencilLine, Sparkles, Square, X } from 'lucide-react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { errorMsg, label, request, useApp, type Hit } from './api'
import { Button, Heading, Icon, Modal, Spinner } from './parts'

interface Turn {
  query: string
  answer: string
  sources: Hit[]
  error?: string
}
export interface Conversation {
  ids: string[]
  messages: Turn[]
  draft: string
}
type SetChat = Dispatch<SetStateAction<Conversation>>
export function Answer({
  text,
  sources = [],
  jump,
  extractive = false,
}: {
  text: string
  sources?: Hit[]
  jump?: (source: Hit) => void
  extractive?: boolean
}) {
  // Generated references resolve to retrieved documents only. Ignore numeric citations inside source excerpts.
  const md = jump
    ? text.replace(/\[(\d+)\](?!\()/g, (whole, index, offset) => {
        if (!sources[Number(index) - 1] || (extractive && text.slice(offset - 2, offset) !== '**')) return whole
        return '[〔' + index + '〕](#source-' + index + ')'
      })
    : text
  return (
    <div className="prose">
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          img: () => null,
          a: ({ href, children }) => {
            const ref = href?.match(/^#source-(\d+)$/)
            const source = ref ? sources[Number(ref[1]) - 1] : null
            if (source && jump)
              return (
                <button title={label(source)} className="cite" onClick={() => jump(source)}>
                  {children}
                </button>
              )
            if (!href?.match(/^https?:\/\//)) return <>{children}</>
            return (
              <a target="_blank" rel="noopener noreferrer" href={href}>
                {children}
              </a>
            )
          },
        }}
      >
        {md}
      </Markdown>
    </div>
  )
}
export function ChatView({ chat, setChat }: { chat: Conversation; setChat: SetChat }) {
  const { state } = useApp()
  const [selecting, setSelecting] = useState(false)
  const [ids, setIds] = useState(chat.ids)
  const [q, setQ] = useState('')
  const selection = state.items.filter((t) => chat.ids.includes(t.id))
  const candidates = state.items.filter(
    (t) => t.kind === 'paper' && label(t).toLowerCase().includes(q.toLowerCase())
  )
  function reset(ids: string[]) {
    setChat({ ids, draft: '', messages: [] })
  }
  return (
    <>
      <Heading title="研究助手">
        <Button className="outline" icon={PencilLine} onClick={() => reset([])}>
          新对话
        </Button>
      </Heading>
      <div className="panel chat-shell">
        <div className="scope-row">
          <Button
            className="soft"
            icon={BookOpen}
            onClick={() => {
              setIds(chat.ids)
              setQ('')
              setSelecting(true)
            }}
          >
            {selection.length ? '已选 ' + selection.length + ' 个来源' : '全库问答'}
          </Button>
          {selection.map((t) => (
            <button
              key={t.id}
              className="scope-tag"
              title={label(t)}
              onClick={() => reset(chat.ids.filter((id) => id !== t.id))}
            >
              <span className="truncate">{label(t)}</span>
              <X size={12} />
            </button>
          ))}
        </div>
        <Dialogue chat={chat} setChat={setChat} />
      </div>
      {selecting && (
        <Modal title="选择文献来源" close={() => setSelecting(false)}>
          <input className="field" placeholder="搜索文献标题" value={q} onChange={(e) => setQ(e.target.value)} />
          <div className="picker">
            {candidates.map((t) => (
              <label key={t.id}>
                <input
                  type="checkbox"
                  checked={ids.includes(t.id)}
                  onChange={(e) => setIds(e.target.checked ? [...ids, t.id] : ids.filter((id) => id !== t.id))}
                />
                {label(t)}
              </label>
            ))}
          </div>
          <p className="muted text-xs">切换来源会开始新对话。一次最多比较 12 篇文献。</p>
          <div className="actions">
            <Button className="outline" onClick={() => setIds([])}>
              清空选择
            </Button>
            <Button
              disabled={ids.length > 12}
              onClick={() => {
                setSelecting(false)
                reset(ids)
              }}
            >
              {ids.length ? '选择 ' + ids.length + ' 篇' : '使用整个文献库'}
            </Button>
          </div>
        </Modal>
      )}
    </>
  )
}
export function Dialogue({
  chat,
  setChat,
  jump,
}: {
  chat: Conversation
  setChat: SetChat
  jump?: (source: Hit) => void
}) {
  const { state, open, toast } = useApp()
  const [busy, setBusy] = useState(false)
  const ctl = useRef<AbortController | null>(null)
  const wrap = useRef<HTMLDivElement>(null)
  const vision = state.items.some((i) => chat.ids.includes(i.id) && i.kind === 'image')
  const generate = vision ? state.vision : state.llm
  const prompts = vision
    ? ['请描述画面中的主要物体及其位置。', '画面中正在发生什么？']
    : chat.ids.length === 1
      ? ['概括这篇论文的主要创新点。', '实验使用了哪些数据集和指标？', '分析本文方法的局限性。']
      : chat.ids.length
        ? ['比较所选论文的方法、贡献和局限性。', '这些研究有哪些共同点？']
        : ['Transformer 的核心架构是什么？', '哪些论文讨论了扩散模型？']
  useEffect(() => {
    if (wrap.current) wrap.current.scrollTop = wrap.current.scrollHeight
  }, [chat.messages])
  useEffect(() => {
    return () => {
      ctl.current?.abort()
      setBusy(false)
    }
  }, [chat.ids])
  async function send() {
    const query = chat.draft.trim()
    if (busy || !query) return
    const controller = new AbortController()
    ctl.current = controller
    setBusy(true)
    let turn: Turn = { query, answer: '', sources: [] }
    const commit = () => {
      const messages = [...chat.messages, turn]
      setChat((prev) => (prev.ids === chat.ids ? { ...prev, messages, draft: '' } : prev))
    }
    commit()
    try {
      const res = await request(
        'chat',
        {
          query,
          ids: chat.ids,
          history: chat.messages.slice(-3).map((m) => ({ query: m.query, answer: m.answer })),
        },
        'POST',
        controller.signal
      )
      if (!res.body) throw new Error('服务未返回内容')
      const stream = res.body.pipeThrough(new TextDecoderStream()).getReader()
      let pending = ''
      while (true) {
        const { done, value } = await stream.read()
        pending += value ?? '\n\n'
        const chunks = pending.split(/\r?\n\r?\n/)
        pending = chunks.pop()!
        for (const chunk of chunks) {
          const data = chunk
            .split(/\r?\n/)
            .filter((line) => line.startsWith('data:'))
            .map((line) => line.slice(5).trim())
            .join('\n')
          if (!data || data === '[DONE]') continue
          const payload = JSON.parse(data)
          if (payload.error) throw new Error(payload.error)
          turn = { ...turn, answer: turn.answer + (payload.delta || ''), sources: payload.sources ?? turn.sources }
          commit()
        }
        if (done) break
      }
      if (!turn.answer && !turn.sources.length) throw new Error('没有可用证据，请尝试其他提问。')
    } catch (e) {
      turn = { ...turn, error: controller.signal.aborted ? '已停止生成' : errorMsg(e) }
      commit()
    } finally {
      if (ctl.current === controller) setBusy(false)
    }
  }
  return (
    <div className="dialogue">
      <div className="chat-scroll" ref={wrap}>
        {chat.messages.length === 0 ? (
          <div className="welcome">
            <img src="/mark.svg" width={46} alt="" />
            <h2>
              {vision
                ? '和图片对话'
                : chat.ids.length > 1
                  ? '对比所选文献'
                  : chat.ids.length
                    ? '和这篇论文对话'
                    : '今天想研究什么？'}
            </h2>
            <p>
              {generate
                ? '回答将基于当前来源生成，请核对原始资料。'
                : '当前为证据检索模式，将返回相关原文与页码。'}
            </p>
            {prompts.map((q) => (
              <button key={q} onClick={() => setChat((prev) => ({ ...prev, draft: q }))}>
                {q}
                <ChevronRight size={15} />
              </button>
            ))}
          </div>
        ) : (
          chat.messages.map((m, i) => (
            <div key={i} className="turn">
              <div className="question">{m.query}</div>
              <div className="answer-label">
                <Sparkles size={16} />
                {generate ? 'Lumen' : '原文证据'}
              </div>
              {m.answer && (
                <Answer
                  text={m.answer}
                  sources={m.sources}
                  extractive={!generate}
                  jump={(s) => (jump ? jump(s) : open(s, s.page, s.snippet))}
                />
              )}
              {!!m.sources.length && (
                <div className="sources">
                  {m.sources.map((s, n) => (
                    <button
                      key={n}
                      title={s.snippet || label(s)}
                      onClick={() => (jump ? jump(s) : open(s, s.page, s.snippet))}
                    >
                      <b>[{n + 1}]</b> <span className="truncate">{label(s)}</span>
                      {s.page > 0 && <small>第 {s.page} 页</small>}
                    </button>
                  ))}
                </div>
              )}
              {m.error && <div className="warning">{m.error}</div>}
              {m.answer && (!busy || i !== chat.messages.length - 1) && (
                <Icon
                  icon={Copy}
                  title="复制回答"
                  size={15}
                  onClick={() =>
                    navigator.clipboard
                      ?.writeText(m.answer)
                      .then(() => toast('回答已复制'))
                      .catch(() => toast('浏览器不允许访问剪贴板'))
                  }
                />
              )}
            </div>
          ))
        )}
        {busy && !chat.messages.at(-1)?.answer && <Spinner text="正在查找依据…" />}
      </div>
      <div className="composer">
        <textarea
          maxLength={5000}
          disabled={busy}
          rows={2}
          value={chat.draft}
          placeholder="输入问题，Enter 发送，Shift + Enter 换行"
          onChange={(e) => setChat((prev) => ({ ...prev, draft: e.target.value }))}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              send()
            }
          }}
        />
        <Icon
          icon={busy ? Square : ArrowUp}
          title={busy ? '停止' : '发送'}
          className="submit-icon"
          onClick={() => (busy ? ctl.current?.abort() : send())}
          disabled={!busy && !chat.draft.trim()}
        />
      </div>
    </div>
  )
}
