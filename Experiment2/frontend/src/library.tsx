import { useEffect, useState } from 'react'
import {
  ArrowRight,
  BookOpen,
  ChevronRight,
  CircleCheck,
  FileText,
  Filter,
  FolderInput,
  Grid2X2,
  Image as Photo,
  Images,
  LayoutList,
  MessagesSquare,
  Network,
  Plus,
  Search,
  Sparkles,
  Star,
  X,
} from 'lucide-react'
import {
  api,
  errorMsg,
  groupCounts,
  displayPath,
  label,
  palette,
  recent,
  sortAdded,
  thumb,
  useApp,
  type Hit,
  type Item,
  type Scope,
} from './api'
import { Button, Empty, Favorite, Heading, Icon, SearchBox, Spinner, Tabs } from './parts'

function FieldArt() {
  return (
    <svg viewBox="0 0 1080 240" preserveAspectRatio="xMidYMid slice" className="field-art" aria-hidden="true">
      <defs>
        <linearGradient id="thread" x1="0" x2="1">
          <stop stopColor="#5747e3" stopOpacity="0" />
          <stop offset=".38" stopColor="#8683ff" />
          <stop offset=".7" stopColor="#7356df" />
          <stop offset="1" stopColor="#5891fe" />
        </linearGradient>
        <linearGradient id="coral" x1="0" x2=".3" y2="1">
          <stop stopColor="#ffecc2" />
          <stop offset=".7" stopColor="#ffaf97" />
          <stop offset="1" stopColor="#ff9bc6" stopOpacity=".1" />
        </linearGradient>
        <radialGradient id="halo">
          <stop stopColor="#ffbb98" stopOpacity=".42" />
          <stop offset="1" stopColor="#ffcb95" stopOpacity="0" />
        </radialGradient>
        <path id="flare" d="M0 -10 Q0 0 10 0 Q0 0 0 10 Q0 0 -10 0 Q0 0 0 -10" />
        <pattern id="grid" width="19" height="19" patternUnits="userSpaceOnUse">
          <circle cx="10" cy="10" r=".75" fill="#7269c8" opacity=".23" />
        </pattern>
      </defs>
      <rect width="440" x="650" height="240" fill="url(#grid)" opacity=".62" />
      <circle cx="913" cy="97" r="121" fill="url(#halo)" />
      <circle cx="913" cy="97" r="55" fill="url(#coral)" />
      {[1, 2].map((i) => (
        <ellipse
          key={i}
          cx="900"
          cy="107"
          rx={145 + 35 * i}
          ry={56 + i * 22}
          transform="rotate(-24 900 107)"
          stroke="#8e78ec"
          strokeWidth=".7"
          fill="none"
          opacity=".32"
        />
      ))}
      <g fill="none" stroke="url(#thread)" strokeWidth=".8">
        {Array.from({ length: 42 }, (_, i) => (
          <path
            key={i}
            opacity={0.27 + i * 0.01}
            d={
              'M 355 ' +
              (215 + i * 1.46) +
              ' C 618 ' +
              (283 - i * 2) +
              ' ' +
              (626 + i * 3) +
              ' ' +
              (16 + i * 4) +
              ' 807 ' +
              (87 + i * 3.62) +
              ' S 971 ' +
              (190 - i * 3.92) +
              ' 1144 ' +
              (41 + i * 4.15)
            }
          />
        ))}
        {Array.from({ length: 32 }, (_, i) => (
          <path
            key={i}
            opacity=".43"
            d={
              'M 393 ' +
              (240 + i * 2) +
              ' C 671 ' +
              (133 - i * 4) +
              ' 717 ' +
              (242 + i * 4) +
              ' 916 ' +
              (117 + 3 * i) +
              ' S 1089 ' +
              (198 - i * 3) +
              ' 1145 ' +
              (177 + 2 * i)
            }
          />
        ))}
      </g>
      <g fill="#8d7fe1">
        <use href="#flare" transform="translate(781 40)" />
        <use href="#flare" transform="translate(1051 81) scale(.6)" />
        <use href="#flare" transform="translate(722 172) scale(.55)" />
        <circle cx="711" cy="67" r="1.8" />
        <circle cx="969" cy="22" r="2.5" />
      </g>
      <g fill="#fff">
        <use href="#flare" transform="translate(957 147)" />
        <use href="#flare" transform="translate(856 82) scale(.9)" />
        <circle cx="837" cy="186" r="2" />
        <circle cx="1030" cy="51" r="1.5" />
      </g>
    </svg>
  )
}
function StartImport({ image = false }: { image?: boolean }) {
  const { show } = useApp()
  return (
    <Empty
      icon={image ? Images : BookOpen}
      text={image ? '从图片建立灵感库' : '开始建立文献库'}
      desc={image ? '导入图片后，可用自然语言查找画面。' : '导入 PDF 后，可用中文搜索、定位原文并提问。'}
    >
      <Button className="soft" icon={Plus} onClick={() => show({ kind: 'import' })}>
        {image ? '导入图片' : '导入文献'}
      </Button>
    </Empty>
  )
}
function recentPapers(papers: Item[]) {
  const all = new Map(papers.map((p) => [p.id, p]))
  const reads = recent()
    .map((id) => all.get(id))
    .filter((p): p is Item => !!p)
  return { items: [...new Set([...reads, ...papers])], read: reads.length > 0 }
}
export function Home() {
  const { state, nav, search } = useApp()
  const papers = state.items.filter((p) => p.kind === 'paper').sort(sortAdded)
  const images = state.items.filter((p) => p.kind === 'image').sort(sortAdded)
  const latest = recentPapers(papers)
  const all = groupCounts(papers)
  const known = all.filter(([topic]) => topic !== '待分类' && topic !== 'Uncategorized').length
  const topics: [string, number][] =
    all.length > 6 ? [...all.slice(0, 5), ['其他方向', all.slice(5).reduce((n, [, v]) => n + v, 0)]] : all
  let offset = 0
  const segments = topics.map(([topic, n], i) => {
    const pct = (n / papers.length) * 100
    const arc = (
      <circle
        key={topic}
        cx="60"
        cy="60"
        r="50"
        pathLength={100}
        fill="none"
        stroke={palette[i]}
        strokeWidth="13"
        strokeDasharray={Math.max(0.3, pct - (topics.length === 1 ? 0 : 1)) + ' 100'}
        strokeDashoffset={-offset}
        transform="rotate(-90 60 60)"
      />
    )
    offset += pct
    return arc
  })
  return (
    <div className="home">
      <section className="hero">
        <FieldArt />
        <div className="hero-inner">
          <div className="eyebrow">
            <Sparkles size={15} /> LUMEN RESEARCH
          </div>
          <h1>探索你的研究空间</h1>
          <SearchBox />
          <div className="quick-tags">
            <span>试试搜索</span>
            {['多模态学习', '扩散模型', '海边的日落'].map((s, i) => (
              <button key={s} onClick={() => search(s, i === 2 ? 'image' : 'paper')}>
                {s}
              </button>
            ))}
          </div>
        </div>
      </section>
      <div className="home-stats">
        <button onClick={() => nav('papers')}>
          <i>
            <BookOpen />
          </i>
          <span>全部文献</span>
          <strong>{papers.length}</strong>
          <ChevronRight />
        </button>
        <button onClick={() => nav('images')}>
          <i>
            <Images />
          </i>
          <span>全部图片</span>
          <strong>{images.length}</strong>
          <ChevronRight />
        </button>
        <button onClick={() => nav('star')}>
          <i>
            <Star />
          </i>
          <span>我的收藏</span>
          <strong>{state.items.filter((i) => i.favorite).length}</strong>
          <ChevronRight />
        </button>
      </div>
      <div className="overview-grid">
        <section className="panel latest">
          <div className="section-title">
            <h2>{latest.read ? '最近浏览' : '最近导入的文献'}</h2>
            <button className="link" onClick={() => nav('papers')}>
              全部文献 <ArrowRight size={15} />
            </button>
          </div>
          {papers.length === 0 ? (
            <StartImport />
          ) : (
            latest.items.slice(0, 4).map((p) => <PaperRow key={p.id} item={p} compact />)
          )}
        </section>
        <section className="panel distribution">
          <div className="section-title">
            <h2>研究方向分布</h2>
            <Icon icon={Network} title="查看关联网络" onClick={() => nav('graph')} />
          </div>
          <div className="chart-wrap">
            <div className="donut">
              <svg viewBox="0 0 120 120" role="img" aria-label="各研究方向的论文数量">
                <circle cx="60" cy="60" r="50" strokeWidth="13" stroke="var(--tint)" fill="none" />
                {segments}
              </svg>
              <div>
                <b>{known}</b>
                <span>研究方向</span>
              </div>
            </div>
            <div className="legend">
              {topics.length ? (
                topics.map(([topic, n], i) => (
                  <div key={topic} title={topic}>
                    <i style={{ background: palette[i] }} />
                    <span className="truncate">{topic}</span>
                    <b>{n}</b>
                  </div>
                ))
              ) : (
                <p className="muted text-center">整理文献后查看分布</p>
              )}
            </div>
          </div>
          <button className="chart-link" onClick={() => nav(known ? 'graph' : 'organize')}>
            {known ? '探索文献关联网络' : '设置分类主题'}
            <ChevronRight size={15} />
          </button>
        </section>
      </div>
      <section className="panel recent-photos">
        <div className="section-title">
          <h2>最近导入的图片</h2>
          <button className="link" onClick={() => nav('images')}>
            全部图片 <ArrowRight size={15} />
          </button>
        </div>
        {images.length ? (
          <div className="photo-strip">
            {images.slice(0, 6).map((item) => (
              <PhotoTile key={item.id} item={item} />
            ))}
          </div>
        ) : (
          <StartImport image />
        )}
      </section>
    </div>
  )
}
function PaperRow({
  item,
  compact = false,
  select,
  checked,
  hit,
}: {
  item: Item
  compact?: boolean
  select?: () => void
  checked?: boolean
  hit?: Hit
}) {
  const { open, ask, state } = useApp()
  return (
    <div className={'paper-row ' + (compact ? 'compact ' : '') + (hit ? 'hit ' : '') + (checked ? 'checked' : '')}>
      {select && <input type="checkbox" checked={checked} aria-label={'选择 ' + label(item)} onChange={select} />}
      <button className="row-main" onClick={() => open(item, hit?.page, hit?.snippet)}>
        <img loading="lazy" src={thumb(item.id)} alt="" className="paper-cover" />
        <div className="min-w-0 grow">
          <h3 title={label(item)}>{label(item)}</h3>
          <div className="row-meta">
            {item.topic && (
              <span className="tag" title={item.topic}>
                {item.topic}
              </span>
            )}
            {item.year && <span>{item.year}</span>}
            {hit?.page ? (
              <span className="accent">第 {hit.page} 页</span>
            ) : (
              item.pages > 0 && <span>{item.pages} 页</span>
            )}
            {item.authors && <span className="truncate">{item.authors}</span>}
          </div>
          {!!hit?.snippet && <p className="snippet">{hit.snippet}</p>}
          {hit && (
            <p className="result-path" title={item.path}>
              {displayPath(item.path, state.root)}
            </p>
          )}
        </div>
      </button>
      {!compact && <Icon icon={MessagesSquare} title="与文献对话" onClick={() => ask([item.id])} />}
      <Favorite item={item} />
    </div>
  )
}
function PhotoTile({ item }: { item: Item }) {
  const { open } = useApp()
  return (
    <div className="photo-tile">
      <button onClick={() => open(item)} title={label(item)}>
        <img loading="lazy" src={thumb(item.id)} alt={label(item)} />
      </button>
      <Favorite item={item} />
    </div>
  )
}
function PaperTile({ item }: { item: Item }) {
  const { open } = useApp()
  return (
    <div className="paper-tile panel">
      <button onClick={() => open(item)}>
        <div>
          <img loading="lazy" src={thumb(item.id)} alt="" />
        </div>
        <h3>{label(item)}</h3>
        <p className="truncate">{[item.year, item.topic].filter(Boolean).join(' · ') || item.name}</p>
      </button>
      <Favorite item={item} />
    </div>
  )
}
function Resources({
  items,
  grid,
  selected,
  toggle,
  hits = false,
}: {
  items: Item[]
  grid?: boolean
  selected?: string[]
  toggle?: (id: string) => void
  hits?: boolean
}) {
  const papers = items.filter((i) => i.kind === 'paper'),
    images = items.filter((i) => i.kind === 'image')
  return (
    <>
      {!!papers.length && (
        <div className={grid ? 'papers-grid' : 'panel rows'}>
          {papers.map((p) =>
            grid ? (
              <PaperTile key={p.id} item={p} />
            ) : (
              <PaperRow
                key={p.id}
                item={p}
                checked={selected?.includes(p.id)}
                select={toggle ? () => toggle(p.id) : undefined}
                hit={hits ? (p as Hit) : undefined}
              />
            )
          )}
        </div>
      )}
      {!!images.length && (
        <div className="photos-grid">
          {images.map((i) => (
            <PhotoTile key={i.id} item={i} />
          ))}
        </div>
      )}
    </>
  )
}

export function Library({ view }: { view: 'papers' | 'images' | 'star' }) {
  const { state, organize, ask, search } = useApp()
  const [q, setQ] = useState('')
  const [grid, setGrid] = useState(false)
  const [topic, setTopic] = useState('')
  const [order, setOrder] = useState('added')
  const [collection, setCollection] = useState('')
  const [year, setYear] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const photos = view === 'images'
  const base = state.items.filter((i) => (view === 'star' ? i.favorite : i.kind === (photos ? 'image' : 'paper')))
  const topics = groupCounts(base.filter((i) => i.kind === 'paper')).map(([t]) => t)
  const years = [...new Set(base.map((i) => i.year).filter(Boolean))].sort().reverse()
  const groups = [...new Set(base.flatMap((i) => i.collections))]
  const items = base
    .filter(
      (i) =>
        (!topic || (i.topic || '待分类') === topic) &&
        (!year || String(i.year) === year) &&
        (!collection || i.collections.includes(collection)) &&
        (!q ||
          [i.title, i.name, i.authors, i.topic, ...i.tags]
            .join(' ')
            .toLowerCase()
            .includes(q.trim().toLowerCase()))
    )
    .sort((a, b) =>
      order === 'name'
        ? label(a).localeCompare(label(b))
        : order === 'year'
          ? Number(b.year) - Number(a.year)
          : sortAdded(a, b)
    )
  function toggle(id: string) {
    setSelected((s) => (s.includes(id) ? s.filter((i) => i !== id) : [...s, id]))
  }
  return (
    <>
      <Heading
        title={photos ? '图片库' : view === 'star' ? '我的收藏' : '文献库'}
        desc={base.length + ' 个资源' + (items.length < base.length ? ' · 当前显示 ' + items.length + ' 个' : '')}
      >
        {view === 'papers' && (
          <Button className="outline" icon={FolderInput} onClick={() => organize(selected)}>
            智能整理
          </Button>
        )}
      </Heading>
      {photos && (
        <div className="photo-search">
          <SearchBox scope="image" placeholder="描述一张图片，或点击相机以图搜图…" />
        </div>
      )}
      {base.length ? (
        <>
          <div className="tools">
            <form
              className="filter-q"
              onSubmit={(e) => {
                e.preventDefault()
                if (q.trim() && view !== 'star') search(q, photos ? 'image' : 'paper')
              }}
            >
              <Filter size={16} />
              <input
                placeholder={photos ? '筛选文件名、标签' : '筛选标题、作者、标签'}
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
            </form>
            {!photos && (
              <select value={topic} onChange={(e) => setTopic(e.target.value)} aria-label="研究方向">
                <option value="">全部方向</option>
                {topics.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            )}
            {!!years.length && (
              <select value={year} onChange={(e) => setYear(e.target.value)} aria-label="年份">
                <option value="">全部年份</option>
                {years.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            )}
            {!!groups.length && (
              <select value={collection} onChange={(e) => setCollection(e.target.value)} aria-label="集合">
                <option value="">全部集合</option>
                {groups.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            )}
            <select value={order} onChange={(e) => setOrder(e.target.value)} aria-label="排序">
              <option value="added">最近导入</option>
              <option value="name">名称排序</option>
              {!photos && <option value="year">最新发表</option>}
            </select>
            {!photos && (
              <div className="inline-tools">
                <Icon
                  title="列表"
                  className={!grid ? 'active' : ''}
                  icon={LayoutList}
                  onClick={() => setGrid(false)}
                />
                <Icon
                  title="网格"
                  className={grid ? 'active' : ''}
                  icon={Grid2X2}
                  onClick={() => {
                    setGrid(true)
                    setSelected([])
                  }}
                />
              </div>
            )}
          </div>
          {selected.length > 0 && (
            <div className="selection">
              <CircleCheck size={16} />
              已选 {selected.length} 篇<div className="grow" />
              <Button icon={MessagesSquare} title="最多选择 12 篇文献" onClick={() => ask(selected)}>
                对话与比较
              </Button>
              <Button className="outline" icon={FolderInput} onClick={() => organize(selected)}>
                整理
              </Button>
              <Icon icon={X} title="取消选择" onClick={() => setSelected([])} />
            </div>
          )}
          {items.length ? (
            <Resources items={items} grid={grid} selected={selected} toggle={toggle} />
          ) : (
            <Empty text="没有符合筛选条件的资源">
              <Button
                className="soft"
                onClick={() => {
                  setQ('')
                  setTopic('')
                  setYear('')
                  setCollection('')
                }}
              >
                清除筛选
              </Button>
            </Empty>
          )}
        </>
      ) : view === 'star' ? (
        <Empty icon={Star} text="还没有收藏" desc="点击文献或图片上的星标，即可在这里快速找到。" />
      ) : (
        <StartImport image={photos} />
      )}
    </>
  )
}

export interface SearchSpec {
  query: string
  scope: Scope
  file?: File
}
export function SearchResults({ spec }: { spec: SearchSpec }) {
  const { state, ask, search } = useApp()
  const [scope, setScope] = useState(spec.scope)
  const [hits, setHits] = useState<Hit[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [paths, setPaths] = useState(false)
  const [subject, setSubject] = useState('')
  const [order, setOrder] = useState('score')
  useEffect(() => {
    if (!spec.file && !spec.query) return
    const ctl = new AbortController()
    const form = new FormData()
    if (spec.file) form.append('file', spec.file)
    setBusy(true)
    setError('')
    setHits([])
    setSubject('')
    api<{ results: Hit[] }>(
      spec.file ? 'similar' : 'search',
      spec.file ? form : { query: spec.query, kind: scope, limit: 24 },
      undefined,
      ctl.signal
    )
      .then((r) => {
        if (!ctl.signal.aborted) setHits(r.results)
      })
      .catch((e) => {
        if (!ctl.signal.aborted) setError(errorMsg(e))
      })
      .finally(() => {
        if (!ctl.signal.aborted) setBusy(false)
      })
    return () => ctl.abort()
  }, [spec, scope, retry])
  const merged = hits.map((h) => ({ ...h, ...state.items.find((i) => i.id === h.id) }))
  const topics = groupCounts(merged.filter((h) => h.kind === 'paper'))
  const shown = merged.filter((h) => !subject || (h.kind === 'paper' && (h.topic || '待分类') === subject))
  if (order === 'year') shown.sort((a, b) => Number(b.year) - Number(a.year))
  return (
    <>
      <Heading
        title={spec.file ? '以图搜图' : '智能搜索'}
        desc={
          spec.file ? '查找与「' + spec.file.name + '」相似的图片' : '按内容理解问题，查找相关文献、段落和图片。'
        }
      />
      <SearchBox initial={spec.query} scope={scope} autoFocus={!spec.query && !spec.file} />
      {spec.file ? (
        <Button className="outline" icon={Search} onClick={() => search('', 'all')}>
          返回文图搜索
        </Button>
      ) : (
        <div className="search-tabs">
          <Tabs<Scope>
            current={scope}
            select={setScope}
            tabs={[
              ['all', '全部'],
              ['paper', '文献'],
              ['image', '图片'],
            ]}
          />
          {!!spec.query && scope !== 'image' && (
            <Button className="soft" icon={Sparkles} onClick={() => ask([], spec.query)}>
              向研究助手提问
            </Button>
          )}
        </div>
      )}
      {!spec.file && !spec.query ? (
        <Empty
          icon={Search}
          text="输入一个研究问题或画面描述"
          desc="点击搜索框内的相机图标，上传参考图片查找相似内容。"
        />
      ) : busy ? (
        <Spinner text="正在匹配相关内容，首次调用模型可能稍久…" />
      ) : error ? (
        <Empty text="搜索失败" desc={error}>
          <Button onClick={() => setRetry((i) => i + 1)}>重试</Button>
        </Empty>
      ) : !merged.length ? (
        <Empty text="未找到相关资源" desc="更换搜索词，或先导入相关文献与图片。" />
      ) : (
        <>
          <div className="tools">
            <span className="muted grow">返回 {shown.length} 个结果</span>
            {!!topics.length && (
              <>
                <select aria-label="研究方向" value={subject} onChange={(e) => setSubject(e.target.value)}>
                  <option value="">全部方向</option>
                  {topics.map(([t]) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
                <select aria-label="搜索结果排序" value={order} onChange={(e) => setOrder(e.target.value)}>
                  <option value="score">相关度排序</option>
                  <option value="year">最新发表</option>
                </select>
              </>
            )}
            <label className="inline-check">
              <input type="checkbox" checked={paths} onChange={(e) => setPaths(e.target.checked)} />
              仅文件列表
            </label>
          </div>
          {paths ? (
            <div className="panel file-list">
              {shown.map((h) => (
                <PathEntry key={h.id} hit={h} />
              ))}
            </div>
          ) : (
            <Resources items={shown} hits />
          )}
        </>
      )}
    </>
  )
}
function PathEntry({ hit }: { hit: Hit }) {
  const { open } = useApp()
  return (
    <button onClick={() => open(hit, hit.page, hit.snippet)}>
      {hit.kind === 'paper' ? <FileText size={16} /> : <Photo size={16} />}
      {hit.path}
    </button>
  )
}
