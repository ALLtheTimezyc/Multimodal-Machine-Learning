import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, ExternalLink, Minus, Plus } from 'lucide-react'
import { getDocument, GlobalWorkerOptions, TextLayer, type PDFDocumentProxy, type RenderTask } from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { errorMsg, file } from './api'
import { Icon, Spinner } from './parts'

GlobalWorkerOptions.workerSrc = worker
const clean = (s: string) => s.toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu, '')
export default function PDF({
  id,
  page,
  onPage,
  snippet,
  select,
}: {
  id: string
  page: number
  onPage: (n: number) => void
  snippet: string
  select: (text: string) => void
}) {
  const [pdf, setPDF] = useState<PDFDocumentProxy>()
  const [scale, setScale] = useState(1)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const [width, setWidth] = useState(0)
  const wrap = useRef<HTMLDivElement>(null)
  const body = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const task = getDocument({ url: file(id), useSystemFonts: true })
    let live = true
    task.promise
      .then((doc) => {
        if (live) setPDF(doc)
      })
      .catch((e) => {
        if (live) {
          setError(errorMsg(e))
          setBusy(false)
        }
      })
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    observer.observe(wrap.current!)
    return () => {
      live = false
      observer.disconnect()
      task.destroy()
    }
  }, [id])
  useEffect(() => {
    if (!pdf || !width || !body.current) return
    let live = true,
      render: RenderTask | undefined,
      layer: TextLayer | undefined
    setBusy(true)
    setError('')
    const host = body.current
    host.replaceChildren()
    async function paint() {
      const target = await pdf!.getPage(Math.min(Math.max(1, page), pdf!.numPages))
      if (!live) return
      const zoom = (scale * Math.min(1050, width - 2)) / target.getViewport({ scale: 1 }).width
      const viewport = target.getViewport({ scale: zoom })
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      const canvas = document.createElement('canvas')
      canvas.width = Math.ceil(viewport.width * ratio)
      canvas.height = Math.ceil(viewport.height * ratio)
      canvas.style.width = viewport.width + 'px'
      canvas.style.height = viewport.height + 'px'
      host.style.setProperty('--total-scale-factor', String(zoom))
      const text = document.createElement('div')
      text.className = 'pdf-text'
      host.append(canvas, text)
      render = target.render({ canvas, viewport, transform: [ratio, 0, 0, ratio, 0, 0] })
      await render.promise
      if (!live) return
      setBusy(false)
      wrap.current?.scrollTo(0, 0)
      layer = new TextLayer({ textContentSource: target.streamTextContent(), container: text, viewport })
      await layer.render()
      if (!live || !snippet) return
      const search = clean(snippet)
      // A CJK word may be drawn as one span per glyph. Match a sliding normalized
      // window across text runs and map matches back onto actual positioned spans.
      const spans = layer.textDivs.map((el) => ({ el, word: clean(el.textContent || '') }))
      const textRun = spans.map((s) => s.word).join('')
      if (search.length < 6) return
      const n = Math.min(search.length, /[一-龥]/u.test(search) ? 12 : 28)
      const matched = new Uint8Array(textRun.length)
      const exact = textRun.indexOf(search)
      if (exact >= 0) {
        matched.fill(1, exact, exact + search.length)
      } else {
        // PDF.js and the server can disagree on reading order for columns. Long
        // overlapping windows keep common phrases on unrelated lines out.
        for (let i = 0; i <= textRun.length - n; i++) {
          if (search.includes(textRun.slice(i, i + n))) matched.fill(1, i, i + n)
        }
      }
      let offset = 0
      const hits = spans
        .filter(({ word }) => {
          const start = offset
          offset += word.length
          return word && matched.subarray(start, offset).reduce((n, bit) => n + bit, 0) >= word.length * 0.55
        })
        .map((s) => s.el)
      hits.forEach((el) => el.classList.add('found'))
      hits[0]?.scrollIntoView({ block: 'center' })
    }
    paint().catch((e) => {
      if (live) {
        setError(errorMsg(e))
        setBusy(false)
      }
    })
    return () => {
      live = false
      render?.cancel()
      layer?.cancel()
    }
  }, [id, page, pdf, width, scale, snippet])
  return (
    <div className="pdf-view">
      <div className="pdf-tools">
        <Icon icon={ArrowLeft} title="上一页" disabled={page <= 1} onClick={() => onPage(page - 1)} />
        <input
          type="number"
          min="1"
          max={pdf?.numPages}
          defaultValue={page}
          key={page}
          aria-label="页码"
          onBlur={(e) => {
            const value = Math.max(1, Math.min(Math.round(Number(e.target.value) || page), pdf?.numPages || page))
            e.target.value = String(value)
            onPage(value)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') e.currentTarget.blur()
          }}
        />
        <span>/ {pdf?.numPages ?? '…'}</span>
        <Icon
          icon={ArrowRight}
          title="下一页"
          disabled={!pdf || page >= pdf.numPages}
          onClick={() => onPage(page + 1)}
        />
        <div className="divider" />
        <Icon icon={Minus} title="缩小" onClick={() => setScale((n) => Math.max(0.5, n - 0.125))} />
        <button title="恢复默认缩放" onClick={() => setScale(1)}>
          {Math.round(scale * 100)}%
        </button>
        <Icon icon={Plus} title="放大" onClick={() => setScale((n) => Math.min(3, n + 0.125))} />
        <a
          className="icon"
          title="在新窗口打开原文"
          href={file(id) + '#page=' + page}
          target="_blank"
          rel="noreferrer"
        >
          <ExternalLink size={16} />
        </a>
      </div>
      <div className="pdf-scroll" ref={wrap}>
        {busy && <Spinner text="正在载入原文…" />}
        {error && (
          <div className="warning">
            {error}{' '}
            <a href={file(id)} target="_blank" rel="noreferrer">
              直接查看 PDF
            </a>
          </div>
        )}
        <div
          ref={body}
          className="sheet"
          onMouseUp={() => select(window.getSelection()?.toString().trim() || '')}
        />
      </div>
    </div>
  )
}
