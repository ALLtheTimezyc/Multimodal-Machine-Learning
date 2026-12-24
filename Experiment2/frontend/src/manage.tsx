import { useEffect, useMemo, useRef, useState } from 'react'
import {
  ChevronRight,
  CircleCheck,
  FileText,
  FolderInput,
  FolderOpen,
  Maximize,
  Minus,
  Moon,
  Network,
  Plus,
  RefreshCcw,
  Sparkles,
  Sun,
  Undo2,
  X,
} from 'lucide-react'
import { api, errorMsg, label, normalizeTitle, palette, splitTags, useApp } from './api'
import { Button, Empty, Heading, Icon, Modal, Spinner } from './parts'

interface Row {
  id: string
  topic: string
  reason: string
  confidence: string
}
export function Organizer({ ids }: { ids: string[] }) {
  const { state, refresh, nav } = useApp()
  const papers = state.items.filter((i) => i.kind === 'paper' && (!ids.length || ids.includes(i.id)))
  const [topics, setTopics] = useState<string[]>(state.topics)
  const [newTopic, setNewTopic] = useState('')
  const [rows, setRows] = useState<Row[]>([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [confirm, setConfirm] = useState<'apply' | 'undo'>()
  const [message, setMessage] = useState('')
  function alter(next: string[]) {
    setRows([])
    setTopics(next)
    setMessage('')
  }
  function addTopic() {
    alter([...new Set([...topics, ...splitTags(newTopic)])])
    setNewTopic('')
  }
  async function run(action: 'preview' | 'apply' | 'undo') {
    setError('')
    setMessage('')
    setConfirm(undefined)
    setBusy(
      action === 'preview'
        ? '正在阅读文献并匹配研究方向…'
        : action === 'undo'
          ? '正在还原文件…'
          : '正在移动文件并同步索引…'
    )
    try {
      if (action === 'preview') {
        const next = [...new Set([...topics, ...splitTags(newTopic)])]
        alter(next)
        setNewTopic('')
        const result = await api<{ rows: Row[] }>('organize/preview', { ids, topics: next })
        setRows(result.rows)
        if (!result.rows.length) setMessage('没有可整理的文献。')
      } else {
        const result = await api<{ moved: number }>(
          'organize/' + action,
          action === 'undo' ? {} : { rows: rows.map(({ id, topic }) => ({ id, topic })) }
        )
        setRows([])
        setMessage('已' + (action === 'undo' ? '还原' : '整理') + ' ' + result.moved + ' 个文件。')
        await refresh()
      }
    } catch (e) {
      setError(errorMsg(e))
      if (action !== 'preview') await refresh()
    } finally {
      setBusy('')
    }
  }
  return (
    <>
      <Heading
        title="智能整理"
        desc={
          ids.length
            ? '已选择 ' + papers.length + ' 篇文献'
            : '为文献库中的 ' + papers.length + ' 篇论文匹配研究方向'
        }
      >
        {state.undo && (
          <Button disabled={!!busy} className="outline" icon={Undo2} onClick={() => setConfirm('undo')}>
            撤销上次整理
          </Button>
        )}
      </Heading>
      <section className="panel block-pad stack">
        <h2>分类主题</h2>
        <p className="muted">选择已有主题或添加自定义方向。先预览匹配结果，确认后才会移动文件。</p>
        <div className="topic-editor">
          {topics.map((t) => (
            <button key={t} disabled={!!busy} onClick={() => alter(topics.filter((s) => s !== t))}>
              {t}
              <X size={13} />
            </button>
          ))}
          <form
            onSubmit={(e) => {
              e.preventDefault()
              addTopic()
            }}
          >
            <input
              placeholder="添加方向，支持逗号分隔"
              value={newTopic}
              disabled={!!busy}
              onChange={(e) => setNewTopic(e.target.value)}
            />
            <Icon title="添加方向" type="submit" icon={Plus} disabled={!newTopic.trim() || !!busy} />
          </form>
        </div>
        <div className="flex flex-wrap gap-3 items-center">
          <Button
            icon={Sparkles}
            disabled={!papers.length || (!topics.length && !newTopic.trim()) || !!busy}
            onClick={() => run('preview')}
          >
            分析并预览
          </Button>
          <button
            className="link"
            disabled={!!busy}
            onClick={() => {
              alter(state.topics)
              setNewTopic('')
            }}
          >
            恢复默认主题
          </button>
        </div>
      </section>
      {error && <div className="warning">{error}</div>}
      {message && (
        <div className="notice">
          <CircleCheck size={17} />
          {message}
          <button className="link" onClick={() => nav('papers')}>
            查看文献库 <ChevronRight size={14} />
          </button>
        </div>
      )}
      {busy ? (
        <Spinner text={busy} />
      ) : rows.length ? (
        <section className="panel block-pad">
          <div className="section-title">
            <h2>整理预览 · {rows.length} 篇</h2>
            <Button icon={FolderInput} onClick={() => setConfirm('apply')}>
              确认整理
            </Button>
          </div>
          {rows.map((row) => {
            const item = papers.find((i) => i.id === row.id)
            return (
              <div key={row.id} className="plan-row">
                <FileText size={18} />
                <div className="min-w-0 grow">
                  <h3>{item ? label(item) : row.id}</h3>
                  <p>{row.reason}</p>
                </div>
                <span className={'confidence rate-' + row.confidence}>置信度{row.confidence}</span>
                <select
                  value={row.topic}
                  aria-label="目标分类"
                  onChange={(e) =>
                    setRows(rows.map((r) => (r.id === row.id ? { ...r, topic: e.target.value } : r)))
                  }
                >
                  {[...new Set([row.topic, ...topics, 'Uncategorized'])].map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </div>
            )
          })}
        </section>
      ) : (
        !message && (
          <Empty
            icon={FolderOpen}
            text={papers.length ? '在这里核对分类结果' : '还没有可整理的文献'}
            desc="分析结果支持手动调整。"
          />
        )
      )}
      {confirm && (
        <Modal
          title={confirm === 'undo' ? '撤销上次整理？' : '移动文献文件？'}
          close={() => setConfirm(undefined)}
        >
          <p>
            {confirm === 'apply'
              ? '将在运行服务的设备上，按上方预览将 ' + rows.length + ' 篇文献归档到对应主题文件夹，并更新索引。'
              : '将按上次整理的操作记录，将相关文件还原到原目录。'}
          </p>
          <div className="actions">
            <Button className="outline" onClick={() => setConfirm(undefined)}>
              取消
            </Button>
            <Button onClick={() => run(confirm)}>{confirm === 'undo' ? '确认撤销' : '移动文件'}</Button>
          </div>
        </Modal>
      )}
    </>
  )
}

interface GraphData {
  nodes: { id: string; title: string; topic: string }[]
  links: { source: string; target: string; weight: number }[]
}
function layout(graph: GraphData) {
  const topics = [...new Set(graph.nodes.map((n) => n.topic || '待分类'))]
  const counts = new Map(topics.map((t) => [t, graph.nodes.filter((n) => (n.topic || '待分类') === t).length]))
  const legend = [...topics].sort((a, b) => counts.get(b)! - counts.get(a)!)
  const pos = graph.nodes.map((node, i) => {
    const group = topics.indexOf(node.topic || '待分类')
    const angle = (group * 2 * Math.PI) / topics.length
    const a = 2.39996 * i
    return {
      ...node,
      title: normalizeTitle(node.title),
      index: i,
      anchorX: 400 + (topics.length === 1 ? 0 : 190 * Math.cos(angle)),
      anchorY: 260 + (topics.length === 1 ? 0 : 134 * Math.sin(angle)),
      x: 400 + 165 * Math.cos(angle) + 80 * Math.sin(a),
      y: 260 + 144 * Math.sin(angle) + 72 * Math.cos(a),
      color: palette[legend.indexOf(node.topic || '待分类') % palette.length],
      degree: 0,
    }
  })
  const lookup = new Map(pos.map((n) => [n.id, n]))
  const links = graph.links.flatMap((l) => {
    const a = lookup.get(l.source),
      b = lookup.get(l.target)
    if (!a || !b) return []
    a.degree++
    b.degree++
    return [{ a, b, weight: l.weight }]
  })
  if (pos.length <= 320)
    for (let round = 0; round < 125; round++) {
      const dx = pos.map((i) => (i.anchorX - i.x) * 0.048)
      const dy = pos.map((i) => (i.anchorY - i.y) * 0.048)
      for (let i = 0; i < pos.length; i++)
        for (let j = i + 1; j < pos.length; j++) {
          const x = pos[i].x - pos[j].x,
            y = pos[i].y - pos[j].y
          const force = 136 / (x * x + y * y + 2)
          dx[i] += x * force
          dy[i] += y * force
          dx[j] -= x * force
          dy[j] -= y * force
        }
      links.forEach(({ a, b }) => {
        const x = b.x - a.x,
          y = b.y - a.y
        const pull = (Math.max(0, Math.hypot(x, y) - 67) * 0.08) / Math.max(1, Math.hypot(x, y))
        const i = a.index,
          j = b.index
        dx[i] += x * pull
        dy[i] += y * pull
        dx[j] -= x * pull
        dy[j] -= y * pull
      })
      pos.forEach((n, i) => {
        n.x += dx[i] * 0.5
        n.y += dy[i] * 0.5
      })
    }
  // Fit the force layout without clipping nodes against hard rectangular boundaries.
  for (const axis of ['x', 'y'] as const) {
    const coords = pos.map((n) => n[axis])
    const min = Math.min(...coords)
    const max = Math.max(...coords)
    const center = (max + min) / 2
    const border = axis === 'x' ? 340 : 214
    const scale = Math.min(2, (2 * border) / Math.max(1, max - min))
    for (const node of pos) node[axis] = (axis === 'x' ? 400 : 260) + scale * (node[axis] - center)
  }
  return { topics: legend, nodes: pos, links }
}
const graphLabel = (s: string) => {
  const first = s.split(':')[0].replace(/\s*\[\d{4}\.\d+\]$/, '')
  const name = first.length > 26 ? first.slice(0, 24) + '…' : first
  return name
}
export function Graph() {
  const { state, open, ask } = useApp()
  const [data, setData] = useState<GraphData>()
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [id, setId] = useState('')
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const drag = useRef<{ x: number; y: number; panX: number; panY: number } | undefined>(undefined)
  useEffect(() => {
    setError('')
    api<GraphData>('graph')
      .then(setData)
      .catch((e) => setError(errorMsg(e)))
  }, [retry])
  const graph = useMemo(() => (data ? layout(data) : null), [data])
  const active = state.items.find((i) => i.id === id)
  if (!graph)
    return error ? (
      <Empty text="无法读取关联网络" desc={error}>
        <Button onClick={() => setRetry((i) => i + 1)}>重试</Button>
      </Empty>
    ) : (
      <Spinner text="正在计算文献关联…" />
    )
  const linked = graph.links
    .filter((l) => l.a.id === id || l.b.id === id)
    .sort((a, b) => b.weight - a.weight)
    .map((l) => (l.a.id === id ? l.b : l.a))
  const labelIds = new Set<string>()
  const occupied: { x: number; y: number }[] = []
  const ranked = active
    ? [...graph.nodes.filter((n) => n.id === id), ...linked]
    : [...graph.nodes].sort((a, b) => b.degree - a.degree)
  for (const n of ranked) {
    if (occupied.length >= 10 * zoom && !active) break
    const x = Math.min(715, Math.max(85, n.x)),
      y = n.y + 24
    if (occupied.some((pt) => Math.abs(pt.x - x) < 155 && Math.abs(pt.y - y) < 22)) continue
    if (!active && graph.nodes.some((m) => m !== n && Math.abs(m.x - x) < 80 && Math.abs(m.y - y) < 15)) continue
    occupied.push({ x, y })
    labelIds.add(n.id)
  }
  const reset = () => {
    setZoom(1)
    setPan({ x: 0, y: 0 })
  }
  function zoomTo(value: number) {
    setZoom(Math.max(0.6, Math.min(3, value)))
  }
  return (
    <>
      <Heading
        title="文献关联网络"
        desc="连线表示内容语义相似度，不代表真实引用。点击节点查看相近研究，拖动画布平移。"
      />
      {!graph.nodes.length ? (
        <Empty icon={Network} text="还没有可展示的文献" />
      ) : (
        <div className="panel graph">
          <div className="canvas-zone">
            <div className="graph-tools">
              <Icon icon={Minus} title="缩小" onClick={() => zoomTo(zoom - 0.2)} />
              <Icon icon={Maximize} title="重置视图" onClick={reset} />
              <Icon icon={Plus} title="放大" onClick={() => zoomTo(zoom + 0.2)} />
            </div>
            <svg
              viewBox="0 0 800 520"
              onWheel={(e) => zoomTo(zoom - e.deltaY * 0.002)}
              onPointerDown={(e) => {
                if (e.target !== e.currentTarget) return
                e.currentTarget.setPointerCapture(e.pointerId)
                drag.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y }
              }}
              onPointerMove={(e) => {
                const d = drag.current
                if (!d) return
                const scale = e.currentTarget.getScreenCTM()?.a || 1
                setPan({ x: d.panX + (e.clientX - d.x) / scale, y: d.panY + (e.clientY - d.y) / scale })
              }}
              onLostPointerCapture={() => {
                drag.current = undefined
              }}
            >
              <g
                transform={
                  'translate(' + (400 + pan.x) + ' ' + (260 + pan.y) + ') scale(' + zoom + ') translate(-400 -260)'
                }
              >
                {graph.links.map(({ a, b }, i) => (
                  <line
                    key={i}
                    x1={a.x}
                    x2={b.x}
                    y1={a.y}
                    y2={b.y}
                    stroke={id && (a.id === id || b.id === id) ? 'var(--accent)' : a.color}
                    strokeOpacity={id ? (a.id === id || b.id === id ? 0.95 : 0.15) : 0.36}
                    strokeWidth={a.id === id || b.id === id ? 2 : 1.4}
                  />
                ))}
                {graph.nodes.map((n) => {
                  const chosen = n.id === id,
                    near = linked.some((t) => t.id === n.id)
                  return (
                    <g
                      key={n.id}
                      role="button"
                      tabIndex={0}
                      aria-label={n.title}
                      opacity={!id || chosen || near ? 1 : 0.45}
                      onClick={() => setId(chosen ? '' : n.id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') setId(n.id)
                      }}
                      transform={'translate(' + n.x + ' ' + n.y + ')'}
                    >
                      <title>{n.title}</title>
                      <circle
                        r={chosen ? 16 : Math.min(13, 6 + n.degree * 0.85)}
                        stroke="var(--panel)"
                        strokeWidth={2}
                        fill={n.color}
                      />
                      {labelIds.has(n.id) && (
                        <text textAnchor="middle" x={Math.min(715, Math.max(85, n.x)) - n.x} y="24">
                          {graphLabel(n.title)}
                        </text>
                      )}
                    </g>
                  )
                })}
              </g>
            </svg>
            <div className="graph-key">
              {graph.topics.map((t, i) => (
                <span key={t}>
                  <i style={{ background: palette[i % palette.length] }} />
                  {t}
                </span>
              ))}
            </div>
          </div>
          <div className="graph-details">
            {active ? (
              <>
                <div className="section-title">
                  <h3>当前文献</h3>
                  <Icon icon={X} title="取消选择" onClick={() => setId('')} />
                </div>
                <h3>{label(active)}</h3>
                <div className="actions">
                  <Button className="outline" onClick={() => open(active)}>
                    打开原文
                  </Button>
                  {!!linked.length && (
                    <Button onClick={() => ask([active.id, ...linked.slice(0, 2).map((n) => n.id)])}>
                      比较研究
                    </Button>
                  )}
                </div>
                <h3>相似文献 · {linked.length}</h3>
              </>
            ) : (
              <h3>全部文献 · {graph.nodes.length}</h3>
            )}
            {(active ? linked : graph.nodes).map((n) => (
              <button className="graph-entry" key={n.id} onClick={() => setId(n.id)}>
                <i style={{ background: n.color }} />
                {n.title}
              </button>
            ))}
          </div>
        </div>
      )}
    </>
  )
}
export function Preferences({ theme, flip }: { theme: string; flip: () => void }) {
  const { state, refresh } = useApp()
  const lines = [
    ['运行模式', state.profile === 'pro' ? 'Pro · 高性能' : 'Lite · 轻量'],
    ['推理设备', state.device],
    ['文献检索', state.models.text],
    ['文献精排', state.models.reranker ?? '未启用'],
    ['图文检索', state.models.image],
    ['文献问答', state.llm ? state.models.llm : '原文证据检索'],
    ['视觉问答', state.vision ? state.models.vlm || state.models.llm : '未启用'],
    ['论文分类', state.ai_classify ? '语义与术语匹配 · 模型复核' : '语义与术语匹配'],
    ['资源目录', state.root],
  ]
  return (
    <>
      <Heading title="偏好设置" desc="查看当前研究空间的资源配置和模型状态。" />
      <section className="panel block-pad spread">
        <div>
          <h2>界面主题</h2>
          <p className="muted">此偏好保存在当前浏览器。</p>
        </div>
        <Button icon={theme === 'light' ? Moon : Sun} className="outline" onClick={flip}>
          {theme === 'light' ? '切换深色' : '切换浅色'}
        </Button>
      </section>
      <section className="panel block-pad">
        <div className="section-title">
          <h2>运行环境</h2>
          <Button className="soft" icon={RefreshCcw} onClick={refresh}>
            刷新
          </Button>
        </div>
        {lines.map(([title, value]) => (
          <div className="setting" key={title}>
            <span>{title}</span>
            <b>{value || '未配置'}</b>
          </div>
        ))}
        <p className="muted text-xs pt-4">
          模型按需加载。更换检索模型后需要重新建立对应索引。更换问答模型可沿用原索引。
        </p>
      </section>
      <section className="panel block-pad">
        <h2>快捷键</h2>
        {['⌘ / Ctrl + K|全局搜索', 'Esc|关闭弹窗', '← / →|切换图片', 'Shift + Enter|提问时换行'].map((pair) => (
          <div key={pair} className="setting">
            <span>{pair.split('|')[1]}</span>
            <kbd>{pair.split('|')[0]}</kbd>
          </div>
        ))}
      </section>
    </>
  )
}
