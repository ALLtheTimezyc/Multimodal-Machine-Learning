import { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowLeft,
  ChartNetwork,
  Check,
  ChevronRight,
  Compass,
  FolderInput,
  Image as Photo,
  LayoutGrid,
  LibraryBig,
  Menu,
  MessagesSquare,
  Moon,
  Plus,
  Search,
  Settings2,
  Star,
  Sun,
  X,
  type LucideIcon,
} from 'lucide-react'
import {
  api,
  Context,
  errorMsg,
  remember,
  type Dialog,
  type Item,
  type Scope,
  type State,
  type View,
  type Workspace,
} from './api'
import { Button, Empty, Icon, ImportForm, Modal, SearchBox, Spinner } from './parts'
import { Home, Library, SearchResults, type SearchSpec } from './library'
import { ChatView, type Conversation } from './chat'
import { Graph, Organizer, Preferences } from './manage'
import { Reader } from './reader'
import './theme.css'

const navItems: [View, string, LucideIcon][] = [
  ['home', '工作台', LayoutGrid],
  ['search', '智能搜索', Compass],
  ['chat', '研究助手', MessagesSquare],
  ['papers', '文献库', LibraryBig],
  ['images', '图片库', Photo],
  ['star', '我的收藏', Star],
  ['organize', '智能整理', FolderInput],
  ['graph', '关联网络', ChartNetwork],
  ['settings', '偏好设置', Settings2],
]
const route = (): View => navItems.find(([key]) => key === location.hash.slice(1))?.[0] ?? 'home'
const themePref = () =>
  localStorage.getItem('lumen-theme') ||
  (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
function App() {
  const [state, setState] = useState<State | null>(null)
  const [failure, setFailure] = useState('')
  const [view, setView] = useState<View>(route)
  const [dialog, setDialog] = useState<Dialog | null>(null)
  const [menu, setMenu] = useState(false)
  const [searchSpec, setSearchSpec] = useState<SearchSpec>({ query: '', scope: 'all' })
  const [selected, setSelected] = useState<string[]>([])
  const [chat, setChat] = useState<Conversation>({ ids: [], messages: [], draft: '' })
  const [notice, setNotice] = useState('')
  const noticeTimer = useRef<number | undefined>(undefined)
  const [theme, setTheme] = useState(themePref)
  const flip = () => setTheme((t) => (t === 'light' ? 'dark' : 'light'))
  const scroller = useRef<HTMLElement>(null)
  const [rev, setRev] = useState(0)
  const refresh = useCallback(async () => {
    try {
      const result = await api<State>('state')
      setState(result)
      setFailure('')
    } catch (e) {
      setFailure(errorMsg(e))
    }
  }, [])
  useEffect(() => {
    refresh()
  }, [refresh])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('lumen-theme', theme)
  }, [theme])
  useEffect(() => {
    function hashChanged() {
      setView(route())
      setMenu(false)
      setDialog(null)
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setMenu(false)
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setDialog((d) => (d?.kind === 'find' ? null : d || { kind: 'find' }))
      }
    }
    window.addEventListener('hashchange', hashChanged)
    document.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('hashchange', hashChanged)
      document.removeEventListener('keydown', onKey)
    }
  }, [])
  useEffect(() => {
    scroller.current?.scrollTo(0, 0)
  }, [view, rev, searchSpec])
  function toast(message: string) {
    setNotice(message)
    window.clearTimeout(noticeTimer.current)
    noticeTimer.current = window.setTimeout(() => setNotice(''), 4500)
  }
  function nav(v: View) {
    if (v === view) setRev((r) => r + 1)
    setView(v)
    setMenu(false)
    setDialog(null)
    if (location.hash !== '#' + v) location.hash = v
  }
  if (!state)
    return (
      <div className="startup">
        <img src="/mark.svg" width="56" alt="Lumen" />
        {failure ? (
          <>
            <h2>暂时无法连接研究空间</h2>
            <p>{failure}</p>
            <Button onClick={refresh}>重新连接</Button>
          </>
        ) : (
          <Spinner text="正在载入研究空间" />
        )}
      </div>
    )
  const updateItem = (item: Item) =>
    setState(
      (prev) =>
        prev && {
          ...prev,
          items: prev.items.map((t) => (t.id === item.id ? item : t)),
          collections: [...new Set([...prev.collections, ...item.collections])],
        }
    )
  const app: Workspace = {
    state,
    nav,
    toast,
    refresh,
    updateItem,
    show: setDialog,
    patch: async (id, fields) => {
      try {
        const res = await api<Item>('items/' + encodeURIComponent(id), fields, 'PATCH')
        updateItem(res)
        return res
      } catch (e) {
        toast(errorMsg(e))
      }
    },
    open: (item, page = 1, snippet = '') => {
      if (item.kind === 'paper') remember(item.id)
      setDialog({ kind: 'reader', id: item.id, page, snippet })
    },
    search: (query: string, scope: Scope = 'all') => {
      setSearchSpec({ query: query.trim(), scope })
      nav('search')
    },
    similar: (file: File) => {
      setSearchSpec({ query: '', scope: 'image', file })
      nav('search')
    },
    ask: (ids, question = '') => {
      if (ids.length > 12) {
        toast('一次对话最多选择 12 篇文献。')
        return
      }
      setChat({ ids, messages: [], draft: question })
      nav('chat')
    },
    organize: (ids) => {
      setSelected(ids)
      nav('organize')
    },
  }
  const current = navItems.find(([v]) => v === view)!
  const counts: Partial<Record<View, number>> = {
    papers: state.items.filter((i) => i.kind === 'paper').length,
    images: state.items.filter((i) => i.kind === 'image').length,
  }
  const reader = dialog?.kind === 'reader' && state.items.find((x) => x.id === dialog.id)
  const renderLink = ([v, title, Symbol]: (typeof navItems)[number]) => (
    <button
      className={'nav-link ' + (v === view ? 'active' : '')}
      key={v}
      aria-current={v === view ? 'page' : undefined}
      onClick={() => (v === 'organize' ? app.organize([]) : nav(v))}
    >
      <Symbol size={18} />
      <span>{title}</span>
      {counts[v] != null && <small>{counts[v]}</small>}
    </button>
  )
  return (
    <Context.Provider value={app}>
      <div className={'shell ' + (menu ? 'menu-open' : '')}>
        {menu && <button aria-label="收起菜单" className="shade" onClick={() => setMenu(false)} />}
        <aside className="sidebar">
          <div className="brand-row">
            <button className="brand" onClick={() => nav('home')}>
              <img src="/mark.svg" width="34" alt="" />
              Lumen
            </button>
            <Icon className="mobile" title="收起" onClick={() => setMenu(false)} icon={X} />
          </div>
          <nav>
            {navItems.slice(0, 3).map(renderLink)}
            <h5>资源管理</h5>
            {navItems.slice(3, 6).map(renderLink)}
            <h5>研究工具</h5>
            {navItems.slice(6, 8).map(renderLink)}
          </nav>
          <div className="nav-foot">
            {renderLink(navItems[8])}
            <div className="profile">
              <div className={'dot ' + (failure ? 'offline' : '')} />
              <div className="grow">
                <b>{state.profile === 'pro' ? 'Pro 高性能模式' : 'Lite 轻量模式'}</b>
                <small>{failure ? '连接中断' : state.device || '本地运行'}</small>
              </div>
            </div>
          </div>
        </aside>
        <div className="page">
          <header className="topbar">
            <Icon className="mobile" icon={Menu} title="展开菜单" onClick={() => setMenu(true)} />
            <button className="crumb" onClick={() => nav('home')}>
              研究空间
            </button>
            <ChevronRight className="crumb" size={14} />
            <strong>{current[1]}</strong>
            <div className="grow" />
            <button className="quick-find" onClick={() => setDialog({ kind: 'find' })} aria-label="全局搜索">
              <Search size={16} />
              <span>快速搜索</span>
              <kbd>⌘ K</kbd>
            </button>
            <Icon
              title={theme === 'light' ? '深色模式' : '浅色模式'}
              icon={theme === 'light' ? Moon : Sun}
              onClick={flip}
            />
            <span className="divider" />
            <Button className="import-top" icon={Plus} onClick={() => setDialog({ kind: 'import' })}>
              导入<span>资源</span>
            </Button>
          </header>
          <main ref={scroller}>
            {failure && (
              <div className="warning">
                {failure}
                <button onClick={refresh}>重试</button>
              </div>
            )}
            <div key={view + '-' + rev} className={'content view-' + view}>
              {view === 'home' && <Home />}
              {view === 'search' && <SearchResults spec={searchSpec} />}
              {(view === 'papers' || view === 'images' || view === 'star') && <Library view={view} />}
              {view === 'chat' && <ChatView chat={chat} setChat={setChat} />}
              {view === 'organize' && <Organizer ids={selected} />}
              {view === 'graph' && <Graph />}
              {view === 'settings' && <Preferences theme={theme} flip={flip} />}
            </div>
          </main>
        </div>
        {dialog?.kind === 'find' && (
          <Modal title="全局搜索" close={() => setDialog(null)} className="find-modal">
            <SearchBox autoFocus />
            <div className="suggestions">
              {['Transformer 的核心架构', '图像生成方法', '户外的动物'].map((s, i) => (
                <button key={s} onClick={() => app.search(s, i === 2 ? 'image' : 'paper')}>
                  <Search size={16} />
                  {s}
                  <ArrowLeft className="ml-auto rotate-180" size={15} />
                </button>
              ))}
            </div>
          </Modal>
        )}
        {dialog?.kind === 'import' && <ImportForm />}
        {dialog?.kind === 'reader' &&
          (reader ? (
            <Reader key={reader.id} item={reader} page={dialog.page} snippet={dialog.snippet} />
          ) : (
            <Modal title="资源不存在" close={() => setDialog(null)}>
              <Empty text="请重新导入资源" />
            </Modal>
          ))}
        {notice && (
          <button role="status" onClick={() => setNotice('')} className="toast">
            <Check size={16} />
            {notice}
          </button>
        )}
      </div>
    </Context.Provider>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
