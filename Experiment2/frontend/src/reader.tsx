import { lazy, Suspense, useState, useEffect } from 'react'
import { ChevronLeft, ChevronRight, Download, Image as Photo, PanelRight, Save, Sparkles, X } from 'lucide-react'
import { api, errorMsg, displayPath, file, label, sortAdded, splitTags, useApp, type Item } from './api'
import { Button, Favorite, Icon, Modal, Spinner, Tabs } from './parts'
import { Answer, Dialogue, type Conversation } from './chat'
const PDF = lazy(() => import('./pdf'))
type Tab = 'info' | 'chat' | 'notes'

export function Reader({ item, page, snippet }: { item: Item; page: number; snippet: string }) {
  const { state, show, open, similar, toast } = useApp()
  const image = item.kind === 'image'
  const [number, setNumber] = useState(page || 1)
  const [excerpt, setExcerpt] = useState(snippet)
  const [panel, setPanel] = useState(window.innerWidth > 760)
  const [selected, setSelected] = useState('')
  const [tab, setTab] = useState<Tab>('info')
  const [chat, setChat] = useState<Conversation>({ ids: [item.id], messages: [], draft: '' })
  const move = (n: number) => {
    setNumber(n)
    setSelected('')
    setExcerpt('')
  }
  const [zoom, setZoom] = useState(false)
  const images = state.items.filter((i) => i.kind === 'image').sort(sortAdded)
  const at = images.findIndex((i) => i.id === item.id)
  function step(n: number) {
    const next = images[(at + n + images.length) % images.length]
    if (next) open(next)
  }
  useEffect(() => {
    const keys = (e: KeyboardEvent) => {
      if (!image || ['TEXTAREA', 'INPUT', 'SELECT'].includes((e.target as HTMLElement)?.tagName)) return
      if (e.key === 'ArrowRight') step(1)
      if (e.key === 'ArrowLeft') step(-1)
    }
    window.addEventListener('keydown', keys)
    return () => window.removeEventListener('keydown', keys)
  })
  async function more() {
    try {
      const resp = await fetch(file(item.id))
      if (!resp.ok) throw new Error('无法读取图片')
      const blob = await resp.blob()
      similar(new File([blob], item.name, { type: blob.type }))
    } catch (e) {
      toast(errorMsg(e))
    }
  }
  const tabs: [Tab, string][] = [
    ['info', image ? '图片信息' : '文献信息'],
    ['notes', '笔记'],
  ]
  if (!image || state.vision) tabs.splice(1, 0, ['chat', '问答'])
  return (
    <Modal className="reader" close={() => show(null)}>
      <div className="reader-top">
        <Icon icon={X} title="关闭" onClick={() => show(null)} />
        <h3 className="truncate grow" title={label(item)}>
          {label(item)}
        </h3>
        <Favorite item={item} />
        <a className="icon" title="下载原文件" href={file(item.id)} download={item.name}>
          <Download size={17} />
        </a>
        <Icon
          icon={PanelRight}
          title={panel ? '隐藏信息栏' : '展开信息栏'}
          className={panel ? 'active' : ''}
          onClick={() => setPanel(!panel)}
        />
      </div>
      <div className={'reader-body ' + (panel ? 'panel-open' : '')}>
        {image ? (
          <div className="image-view">
            <div className="image-scroll">
              <button className={zoom ? 'zoom' : ''} title="切换缩放" onClick={() => setZoom(!zoom)}>
                <img src={file(item.id)} alt={label(item)} />
              </button>
            </div>
            {images.length > 1 && (
              <>
                <Icon icon={ChevronLeft} title="上一张" onClick={() => step(-1)} />
                <Icon icon={ChevronRight} title="下一张" onClick={() => step(1)} />
              </>
            )}
            <Button icon={Photo} onClick={more}>
              查找相似图片
            </Button>
          </div>
        ) : (
          <Suspense fallback={<Spinner />}>
            <PDF id={item.id} page={number} onPage={move} snippet={excerpt} select={setSelected} />
          </Suspense>
        )}
        {selected && (
          <div className="selection-quote">
            {(state.llm ? ['解释', '翻译成中文', '总结'] : ['查找相关原文']).map((action) => (
              <button
                key={action}
                onClick={() => {
                  setChat((c) => ({ ...c, draft: '请' + action + '：' + selected.slice(0, 1500) }))
                  setSelected('')
                  setTab('chat')
                  setPanel(true)
                }}
              >
                {action}
              </button>
            ))}
            <Icon icon={X} title="关闭" onClick={() => setSelected('')} />
          </div>
        )}
        <div className="reader-side" hidden={!panel}>
          <div className="tab-head">
            <Tabs<Tab> current={tab} tabs={tabs} select={setTab} />
            <Icon className="mobile" icon={X} title="返回原文" onClick={() => setPanel(false)} />
          </div>
          <div className="side-content" hidden={tab !== 'info'}>
            <Details item={item} excerpt={excerpt} />
          </div>
          <div className="side-content" hidden={tab !== 'notes'}>
            <Notes item={item} />
          </div>
          {tab === 'chat' && (
            <Dialogue
              chat={chat}
              setChat={setChat}
              jump={(s) => {
                if (s.id !== item.id) {
                  open(s, s.page, s.snippet)
                  return
                }
                setNumber(s.page || 1)
                setExcerpt(s.snippet)
                if (window.innerWidth <= 760) setPanel(false)
              }}
            />
          )}
        </div>
      </div>
    </Modal>
  )
}
function Details({ item, excerpt }: { item: Item; excerpt: string }) {
  const { state, patch, updateItem, toast } = useApp()
  const [busy, setBusy] = useState(false)
  const [tags, setTags] = useState(item.tags.join(', '))
  const [topic, setTopic] = useState(item.topic || '')
  const [collections, setCollections] = useState(item.collections.join(', '))
  const paper = item.kind === 'paper'
  async function summary() {
    setBusy(true)
    try {
      updateItem(await api<Item>('summary/' + encodeURIComponent(item.id), {}))
    } catch (e) {
      toast(errorMsg(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="stack">
      <div>
        <h2>{label(item)}</h2>
        <div className="byline">
          {paper
            ? [item.authors, item.year, item.pages + ' 页'].filter(Boolean).join(' · ')
            : item.width + ' × ' + item.height + ' px'}
        </div>
      </div>
      {excerpt && <blockquote>{excerpt}</blockquote>}
      {item.summary && <Answer text={item.summary} />}
      {item.abstract && item.abstract !== item.summary && (
        <details open={!item.summary}>
          <summary>{paper ? '原文摘要' : '图片描述'}</summary>
          <p>{item.abstract}</p>
        </details>
      )}
      <div className="flex flex-wrap gap-2">
        {(paper || state.vision) && (
          <Button icon={Sparkles} disabled={busy} onClick={summary}>
            {busy
              ? '生成中…'
              : item.summary
                ? '重新生成'
                : paper
                  ? state.llm
                    ? '生成阅读摘要'
                    : '提取摘要'
                  : '生成图片描述'}
          </Button>
        )}
        {paper && (
          <a className="btn outline" href={'/api/bib/' + encodeURIComponent(item.id)} download>
            <Download size={16} />
            BibTeX
          </a>
        )}
      </div>
      {paper && (
        <label>
          研究方向
          <input className="field" list="topics-list" value={topic} onChange={(e) => setTopic(e.target.value)} />
          <datalist id="topics-list">
            {state.topics.map((t) => (
              <option key={t} value={t} />
            ))}
          </datalist>
        </label>
      )}
      <label>
        标签
        <input
          className="field"
          value={tags}
          onChange={(e) => setTags(e.target.value)}
          placeholder="用逗号分隔多个标签"
        />
      </label>
      <label>
        集合
        <input
          className="field"
          list="collection-list"
          value={collections}
          onChange={(e) => setCollections(e.target.value)}
          placeholder="输入集合名称，用逗号分隔"
        />
        <datalist id="collection-list">
          {state.collections.map((t) => (
            <option key={t} value={t} />
          ))}
        </datalist>
      </label>
      <Button
        icon={Save}
        className="outline"
        onClick={async () => {
          if (
            await patch(item.id, {
              tags: splitTags(tags),
              topic: topic.trim(),
              collections: splitTags(collections),
            })
          )
            toast('资源信息已更新')
        }}
      >
        保存信息
      </Button>
      <div>
        <strong>文件路径</strong>
        <p className="break-all text-xs" title={item.path}>
          {displayPath(item.path, state.root)}
        </p>
      </div>
    </div>
  )
}
function Notes({ item }: { item: Item }) {
  const { patch, toast } = useApp()
  const [value, setValue] = useState(item.notes || '')
  return (
    <div className="stack">
      <textarea
        className="field note-field"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="记下研究思路、摘录或问题，支持 Markdown…"
      />
      <Button
        icon={Save}
        onClick={async () => {
          if (await patch(item.id, { notes: value })) toast('笔记已保存')
        }}
      >
        保存笔记
      </Button>
      {!!value && (
        <>
          <h3>预览</h3>
          <Answer text={value} />
        </>
      )}
    </div>
  )
}
