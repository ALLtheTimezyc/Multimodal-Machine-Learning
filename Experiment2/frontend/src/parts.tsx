import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import {
  ArrowUp,
  Camera,
  CheckCircle2,
  FileUp,
  FolderOpen,
  Inbox,
  LoaderCircle,
  Plus,
  Search,
  Server,
  Star,
  X,
  type LucideIcon,
} from 'lucide-react'
import { api, errorMsg, useApp, type Item, type Scope } from './api'

type Props = ButtonHTMLAttributes<HTMLButtonElement>
export function Icon({
  icon: Symbol,
  title,
  className = '',
  size = 18,
  ...props
}: Props & { icon: LucideIcon; title: string; size?: number }) {
  return (
    <button type="button" className={'icon ' + className} title={title} aria-label={title} {...props}>
      <Symbol size={size} />
    </button>
  )
}
export function Button({ icon: Symbol, children, className = '', ...props }: Props & { icon?: LucideIcon }) {
  return (
    <button type="button" className={'btn ' + className} {...props}>
      {Symbol && <Symbol size={17} />}
      {children}
    </button>
  )
}
export function Spinner({ text = '正在载入' }: { text?: string }) {
  return (
    <div className="loading" role="status">
      <LoaderCircle size={19} className="animate-spin" />
      {text}
    </div>
  )
}
export function Empty({
  icon: Symbol = Inbox,
  text,
  desc,
  children,
}: {
  icon?: LucideIcon
  text: string
  desc?: string
  children?: ReactNode
}) {
  return (
    <div className="empty">
      <div className="empty-art">
        <Symbol size={28} />
      </div>
      <h3>{text}</h3>
      {desc && <p>{desc}</p>}
      {children}
    </div>
  )
}
export function Heading({ title, desc, children }: { title: string; desc?: string; children?: ReactNode }) {
  return (
    <div className="heading">
      <div className="min-w-0 grow">
        <h1>{title}</h1>
        {desc && <p>{desc}</p>}
      </div>
      {children}
    </div>
  )
}
export function Favorite({ item }: { item: Item }) {
  const { patch } = useApp()
  return (
    <Icon
      icon={Star}
      title={item.favorite ? '取消收藏' : '收藏'}
      className={item.favorite ? 'gold' : ''}
      onClick={(e) => {
        e.stopPropagation()
        patch(item.id, { favorite: !item.favorite })
      }}
    />
  )
}
export function Tabs<T extends string>({
  tabs,
  current,
  select,
}: {
  tabs: [T, string][]
  current: T
  select: (key: T) => void
}) {
  return (
    <div className="tabs">
      {tabs.map(([key, text]) => (
        <button
          key={key}
          className={current === key ? 'on' : ''}
          aria-pressed={current === key}
          onClick={() => select(key)}
        >
          {text}
        </button>
      ))}
    </div>
  )
}
export function Modal({
  title,
  className = '',
  close,
  children,
}: {
  title?: string
  className?: string
  close?: () => void
  children: ReactNode
}) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const before = document.activeElement as HTMLElement
    if (!box.current?.contains(before)) box.current?.focus()
    return () => before?.focus?.()
  }, [])
  return (
    <div
      className="overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close?.()
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title || '资源查看器'}
        tabIndex={-1}
        ref={box}
        className={'modal ' + className}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && !e.defaultPrevented) close?.()
          if (e.key !== 'Tab') return
          const targets = Array.from(
            box.current!.querySelectorAll<HTMLElement>('input,button,a,textarea,select')
          ).filter((e) => !!e.offsetParent && !e.matches(':disabled'))
          const first = targets[0],
            last = targets.at(-1)
          if (e.shiftKey && (document.activeElement === first || document.activeElement === box.current)) {
            e.preventDefault()
            last?.focus()
          } else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault()
            first?.focus()
          }
        }}
      >
        {title && (
          <div className="modal-title">
            <h2>{title}</h2>
            <Icon icon={X} title="关闭" onClick={close} disabled={!close} />
          </div>
        )}
        {children}
      </div>
    </div>
  )
}
export function SearchBox({
  initial = '',
  scope = 'all',
  autoFocus = false,
  placeholder,
}: {
  initial?: string
  scope?: Scope
  autoFocus?: boolean
  placeholder?: string
}) {
  const { search, similar } = useApp()
  const [value, setValue] = useState(initial)
  const uploader = useRef<HTMLInputElement>(null)
  return (
    <form
      className="search-box"
      onSubmit={(e) => {
        e.preventDefault()
        if (value.trim()) search(value, scope)
      }}
    >
      <Search size={21} />
      <input
        value={value}
        autoFocus={autoFocus}
        type="search"
        maxLength={1600}
        aria-label="搜索文献或图片"
        placeholder={placeholder || '输入问题，搜索文献或描述一张图片…'}
        onChange={(e) => setValue(e.target.value)}
      />
      {scope !== 'paper' && (
        <>
          <input
            hidden
            type="file"
            accept="image/jpeg,image/png,image/webp"
            ref={uploader}
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) similar(file)
              e.target.value = ''
            }}
          />
          <Icon title="以图搜图" icon={Camera} size={20} onClick={() => uploader.current?.click()} />
        </>
      )}
      <Icon title="搜索" className="submit-icon" icon={ArrowUp} type="submit" disabled={!value.trim()} />
    </form>
  )
}

type Report = { indexed: number; skipped: number; errors: string[] }
export function ImportForm() {
  const { show, refresh, state } = useApp()
  const [mode, setMode] = useState<'upload' | 'server'>('upload')
  const [path, setPath] = useState('')
  const [kind, setKind] = useState<Scope>('all')
  const [fileList, setFiles] = useState<File[]>([])
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Report>()
  const [error, setError] = useState('')
  const [drag, setDrag] = useState(false)
  const uploader = useRef<HTMLInputElement>(null)
  function add(files: FileList | null) {
    const input = Array.from(files || [])
    const valid = input.filter((file) => /\.(pdf|jpe?g|png|webp|bmp|gif|tiff?)$/i.test(file.name))
    setError(input.length !== valid.length ? '部分文件格式不支持，已跳过。' : '')
    setFiles((prev) => [
      ...prev,
      ...valid.filter((f) => !prev.some((t) => t.name === f.name && t.size === f.size)),
    ])
  }
  async function run() {
    setBusy(true)
    setError('')
    const data = new FormData()
    fileList.forEach((f) => data.append('files', f))
    try {
      const report =
        mode === 'server'
          ? await api<Report>('import', { path: path.trim(), kind })
          : await api<Report>('upload', data)
      setResult(report)
      await refresh()
    } catch (e) {
      setError(errorMsg(e))
    } finally {
      setBusy(false)
    }
  }
  const close = () => show(null)
  return (
    <Modal title="导入资源" close={busy ? undefined : close}>
      {busy ? (
        <div className="empty">
          <Spinner text="正在解析文件并建立语义索引…" />
          <p>首次加载模型可能需要几分钟，请保持页面打开。</p>
        </div>
      ) : result ? (
        <div className="stack">
          <div className="empty">
            <CheckCircle2 className="accent" size={38} />
            <h2>导入完成</h2>
            <p>
              已索引 {result.indexed} 个文件 · 跳过 {result.skipped} 个 · {result.errors.length} 个异常
            </p>
          </div>
          {result.errors.length > 0 && (
            <div className="warning">
              {result.errors.map((e, i) => (
                <p key={i}>{e}</p>
              ))}
            </div>
          )}
          <Button onClick={close}>完成</Button>
        </div>
      ) : (
        <>
          <div className="switch">
            <Button
              className={mode === 'upload' ? '' : 'soft'}
              icon={FileUp}
              onClick={() => {
                setMode('upload')
                setError('')
              }}
            >
              上传文件
            </Button>
            <Button
              className={mode === 'server' ? '' : 'soft'}
              icon={Server}
              onClick={() => {
                setMode('server')
                setError('')
              }}
            >
              导入目录
            </Button>
          </div>
          {mode === 'upload' ? (
            <>
              <button
                className={'drop ' + (drag ? 'drag' : '')}
                onClick={() => uploader.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault()
                  setDrag(true)
                }}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => {
                  e.preventDefault()
                  setDrag(false)
                  add(e.dataTransfer.files)
                }}
              >
                <FolderOpen size={30} />
                <strong>拖放文件至此，或点击选择</strong>
                <span>支持多个 PDF 和 JPG、PNG、WebP 等图片</span>
              </button>
              <input
                ref={uploader}
                hidden
                type="file"
                multiple
                accept=".pdf,image/jpeg,image/png,image/webp,image/gif,image/bmp,image/tiff"
                onChange={(e) => {
                  add(e.target.files)
                  e.target.value = ''
                }}
              />
              {fileList.length > 0 && (
                <div className="upload-list">
                  {fileList.map((file, i) => (
                    <div key={i}>
                      <span className="truncate">{file.name}</span>
                      <Icon
                        icon={X}
                        title="移除文件"
                        size={15}
                        onClick={() => setFiles((prev) => prev.filter((_, index) => index !== i))}
                      />
                    </div>
                  ))}
                </div>
              )}
              <p className="muted text-xs">文件会复制到当前服务的资源库，原始文件保持不变。</p>
            </>
          ) : (
            <div className="stack">
              <label>
                服务端目录
                <input
                  className="field"
                  placeholder={state.root}
                  value={path}
                  onChange={(e) => setPath(e.target.value)}
                />
              </label>
              <p className="muted text-xs break-all">
                资源根目录为 {state.root}。默认仅允许该目录内的路径；远程部署时请使用服务器路径。
              </p>
              <label>
                资源类型
                <select className="field" value={kind} onChange={(e) => setKind(e.target.value as Scope)}>
                  <option value="all">所有资源</option>
                  <option value="paper">论文</option>
                  <option value="image">图片</option>
                </select>
              </label>
            </div>
          )}
          {error && <p className="warning">{error}</p>}
          <div className="actions">
            <Button className="ghost" onClick={close}>
              取消
            </Button>
            <Button icon={Plus} disabled={mode === 'upload' ? !fileList.length : !path.trim()} onClick={run}>
              导入{mode === 'upload' && fileList.length ? ' ' + fileList.length + ' 个文件' : '并索引'}
            </Button>
          </div>
        </>
      )}
    </Modal>
  )
}
