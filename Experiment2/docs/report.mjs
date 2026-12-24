// Requires npm ci in Experiment2/frontend/ and Chrome or Chromium. Run node docs/report.mjs in Experiment2/.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { resolve, dirname } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createRequire } from 'node:module'
const docs = dirname(fileURLToPath(import.meta.url))
const { chromium } = createRequire(resolve(docs, '../frontend/package.json'))(
  'playwright-core',
)
const draft = process.argv.includes('--draft')
const out = draft ? resolve(docs, '../tmp/pdfs') : docs
mkdirSync(out, { recursive: true })
let html = readFileSync(resolve(docs, 'report.html'), 'utf8')
const read = (path) => JSON.parse(readFileSync(resolve(docs, path), 'utf8'))
const fmt = (x) => (x == null ? '-' : (x + Number.EPSILON).toFixed(3))
const percent = (x) => (x == null ? '-' : (100 * x).toFixed(1) + '%')
const count = (x) => x?.records?.filter((r) => r.rank != null).length
const ratio = (x) => (x ? count(x) + ' / ' + x.queries : '-')
const row = (items, cls = '') =>
  '<tr class="' +
  cls +
  '">' +
  items.map((x) => '<td>' + x + '</td>').join('') +
  '</tr>'
const e = (x) =>
  String(x)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
function put(key, value) {
  const start = '<!--' + key + '-->',
    end = '<!--/' + key + '-->'
  if (!html.includes(start) || !html.includes(end))
    throw new Error('Missing ' + key)
  html =
    html.slice(0, html.indexOf(start) + start.length) +
    value +
    html.slice(html.indexOf(end))
}
const strategies = {
  bm25: 'BM25',
  dense: '向量',
  rrf: 'RRF',
  hybrid: '默认检索',
}
const topics = {
  CV: '计算机视觉',
  NLP: '自然语言处理',
  Multimodal: '多模态学习',
  Generative: '生成模型',
  RL: '强化学习',
  Embodied: '具身智能',
}
const data = draft
  ? [null, null]
  : [read('metrics/lite.json'), read('metrics/pro.json')]
const [lite, pro] = data
const labels = ['Lite', 'Pro']
const keys = Object.keys(strategies)
const cls = data.map((x) => x?.classification)
if (!draft) {
  for (const [i, m] of data.entries()) {
    if (
      m.profile !== labels[i].toLowerCase() ||
      !m.images?.queries ||
      !m.classification?.records?.length ||
      keys.some((k) => !m.papers?.[k]?.queries)
    )
      throw new Error('Incomplete result for ' + labels[i])
  }
  for (const k of [
    'available_papers',
    'available_images',
    'missing_papers',
    'missing_images',
  ]) {
    if (JSON.stringify(lite[k]) !== JSON.stringify(pro[k]))
      throw new Error('Profile corpus mismatch ' + k)
  }
}
put(
  'bars',
  data
    .map(
      (m, i) =>
        '<div>' +
        keys
          .map((k) => {
            const score = m?.papers[k].hit_at_5
            return (
              '<div class="bar"><span>' +
              strategies[k] +
              '</span><i><u class="' +
              (i ? 'green' : '') +
              '" style="width:' +
              (score ?? 0) * 100 +
              '%"></u></i><b>' +
              percent(score) +
              '</b></div>'
            )
          })
          .join('') +
        '</div>',
    )
    .join(''),
)
put(
  'paper-table',
  data
    .map((m, i) =>
      keys
        .map((k) => {
          const q = m?.papers[k]
          return row(
            [
              labels[i] + ' · ' + strategies[k],
              ratio(q),
              percent(q?.recall_at_5),
              fmt(q?.mrr_at_5),
              q?.warm_median_ms?.toFixed(1) ?? '-',
            ],
            i ? 'pro' : '',
          )
        })
        .join(''),
    )
    .join(''),
)
put(
  'image-table',
  data
    .map((m, i) =>
      row(
        [
          i ? 'Pro · SigLIP 2' : 'Lite · CLIP',
          ratio(m?.images),
          percent(m?.images?.hit_at_5),
          percent(m?.images?.recall_at_5),
          fmt(m?.images?.mrr_at_5),
        ],
        i ? 'pro' : '',
      ),
    )
    .join(''),
)
put(
  'classification-table',
  Object.entries(topics)
    .map(([k, n]) =>
      row([
        n,
        cls[0]?.records?.filter((r) => r.expected === k)?.length ?? '-',
        ...cls.map((c) => fmt(c?.f1_by_topic[k])),
      ]),
    )
    .join('') +
    row(['宏平均 F1', '各类等权', ...cls.map((c) => fmt(c?.macro_f1))], 'pro') +
    row(
      [
        '总准确率',
        cls[0]?.papers ?? '-',
        ...cls.map((c) => percent(c?.accuracy)),
      ],
      'pro',
    ),
)
if (!draft) {
  const l = lite.papers.hybrid,
    p = pro.papers.hybrid
  put(
    'overview',
    '在 ' +
      l.queries +
      ' 道文献题中，Lite 有 ' +
      count(l) +
      ' 道在前五条内找到参考论文，Pro 有 ' +
      count(p) +
      ' 道。图像检索与归档的逐项结果见第 11 页。',
  )
  put(
    'paper-design',
    '在 ' +
      lite.available_papers +
      ' 篇已索引的课程论文中，用 ' +
      l.queries +
      ' 个中英文问题检索指定论文。每题指定一篇或多篇代表作，按文件去重后保留前五名。Lite 的默认检索与 RRF 相同，Pro 默认增加精排。',
  )
  const baseline = pro.papers.rrf
  const rank = (arr, q) => arr.records.find((r) => r.query === q).rank ?? 6
  const improved = p.records.filter(
    (r) => rank(p, r.query) < rank(baseline, r.query),
  ).length
  const worse = p.records.filter(
    (r) => rank(p, r.query) > rank(baseline, r.query),
  ).length
  const changes = [
    [improved, '上升'],
    [worse, '下降'],
    [p.queries - improved - worse, '不变'],
  ]
    .filter(([n]) => n)
    .map(([n, word]) => n + ' 题' + word)
    .join('、')
  put(
    'rerank',
    '以 Pro 的 RRF 为基准，加入精排后，首个参考结果的名次有 ' +
      changes +
      '。未进入前五的情况合并处理。平均倒数排名从 ' +
      fmt(baseline.mrr_at_5) +
      ' 变为 ' +
      fmt(p.mrr_at_5) +
      '。',
  )
  const advantage =
    p.mrr_at_5 > baseline.mrr_at_5 || p.hit_at_5 > baseline.hit_at_5
  put(
    'decision',
    '在同一张 H100 上，精排使查询耗时中位数从 ' +
      baseline.warm_median_ms.toFixed(1) +
      ' ms 变为 ' +
      p.warm_median_ms.toFixed(1) +
      ' ms。' +
      (advantage
        ? '建议根据检索质量与等待时间的实际取舍决定是否启用。'
        : '本次命中率和首个正确结果的排名都未改善。对同类查询可优先试用 <code>--strategy rrf</code>，再以未参与开发的新问题检验这一选择。'),
  )
  const img = pro.images
  put(
    'image-design',
    '图像任务在 ' +
      pro.available_images +
      ' 张 COCO128 图片上比较 ' +
      img.queries +
      ' 道有正例的对象描述题。只要前五张结果中有一张带对应类别标注，这道题就计为命中。分类任务则要求每篇论文仅选一个主题。',
  )
  const common = [...img.records].sort(
    (a, b) => b.expected.length - a.expected.length,
  )[0]
  put(
    'image-case',
    '以“' +
      e(common.query) +
      '”为例，库中有 ' +
      common.expected.length +
      ' 张图片带相应标注，Pro 前五张中有 ' +
      Math.round(common.recall * common.expected.length) +
      ' 张符合。正例多于五张时，即便返回的图片都正确，召回率也会低于 100%。',
  )
  put(
    'classification-design',
    '按课程论文的主要研究方向人工指定参考标签。Lite 根据语义和术语匹配主题，Pro 本次' +
      (cls[1].generator
        ? '还启用了生成模型复核候选主题。'
        : '也按语义和术语分类，未启用生成模型复核。'),
  )
  const error =
    cls[1].records.find((r) => r.predicted !== r.expected) ??
    cls[0].records.find((r) => r.predicted !== r.expected)
  const names = read('../scripts/papers.json')
  const source = error && names.find((d) => d.id === error.paper)
  const mode = cls[1].records.includes(error) ? 'Pro' : 'Lite'
  put(
    'classification-case',
    error
      ? '论文 ' +
          e(source?.title.split(':')[0] ?? error.paper) +
          ' 的参考标签为' +
          topics[error.expected] +
          '，' +
          mode +
          ' 选择了' +
          topics[error.predicted] +
          '。这类分歧需要结合论文的研究任务复核，归档时可由用户改写推荐方向。'
      : '两种模式在本批论文上的预测与参考主题一致。跨领域论文仍应根据实际研究目的选择归档方向。',
  )
  const synopsis = [l, p, lite.images, img].every((x) => x.hit_at_5 === 1)
    ? '两种模式都命中了全部文献题和图片题。'
    : '两种模式文献题命中率分别为 ' +
      percent(l.hit_at_5) +
      ' 和 ' +
      percent(p.hit_at_5) +
      '。'
  put(
    'summary',
    '在本次开发集上，' +
      synopsis +
      'Lite 归档正确 ' +
      Math.round(cls[0].accuracy * cls[0].papers) +
      ' 篇，Pro 正确 ' +
      Math.round(cls[1].accuracy * cls[1].papers) +
      ' 篇。图文检索的 MRR@5 分别为 ' +
      fmt(lite.images.mrr_at_5) +
      ' 与 ' +
      fmt(img.mrr_at_5) +
      '。Lite 足以完成六项基础操作。需要带引用的论文回答、图片问答或多篇比较时，可选 Pro。',
  )
  const q1 = [...p.records].sort(
    (a, b) =>
      rank(pro.papers.bm25, b.query) -
      rank(p, b.query) -
      rank(pro.papers.bm25, a.query) +
      rank(p, a.query),
  )[0].query
  const q2 = [...p.records]
    .filter((r) => r.query !== q1)
    .sort(
      (a, b) =>
        Math.abs(rank(l, b.query) - rank(p, b.query)) -
        Math.abs(rank(l, a.query) - rank(p, a.query)),
    )[0].query
  const text = (m, q) =>
    rank(m, q) > 5 ? '未命中' : '第 ' + rank(m, q) + ' 名命中'
  const observation = (heading, q, n1, t1, n2, t2) =>
    '<div><strong>' +
    heading +
    '</strong><p>“' +
    e(q) +
    '”<br>' +
    n1 +
    ' ' +
    text(t1, q) +
    '，' +
    n2 +
    ' ' +
    text(t2, q) +
    '。</p></div>'
  put(
    'observation',
    observation('检索策略', q1, 'Pro BM25', pro.papers.bm25, 'Pro 默认', p) +
      observation('运行模式', q2, 'Lite 默认', l, 'Pro 默认', p),
  )
}
if (!draft) {
  const old = read('metrics/qa-3b.json')
  const dual = read('metrics/qa-dual.json')
  const review = read('metrics/citation-review.json').records
  const original = read('metrics/pro-3b.json').classification
  const vector = read('metrics/pro-vector.json').classification
  const pairs = [
    [old.papers, dual.papers, 'paper'],
    [old.vision, dual.vision, 'image'],
  ]
  for (const [a, b, id] of pairs) {
    if (
      a.count !== b.count ||
      a.records.some(
        (r, i) =>
          r[id] !== b.records[i][id] ||
          r.question !== b.records[i].question ||
          r.expected !== b.records[i].expected,
      )
    )
      throw new Error('Unpaired questions for ' + id)
  }
  if (
    review.length !== dual.papers.count ||
    review.some(
      (r, i) =>
        r.paper !== dual.papers.records[i].paper ||
        String(r.old_pages) !== String(old.papers.records[i].cited_pages) ||
        String(r.new_pages) !== String(dual.papers.records[i].cited_pages),
    )
  )
    throw new Error('Recheck the cited pages against the new answers')
  const arrow = (a, b) => a + ' → ' + b
  const yes = (key) => review.filter((r) => r[key]).length
  put('fact', arrow(old.papers.matches, dual.papers.matches))
  put('support', arrow(yes('old_supported'), yes('new_supported')))
  put('cited', arrow(old.papers.with_citation, dual.papers.with_citation))
  put(
    'latency',
    [
      ['论文短答 · 3B', old.papers],
      ['论文短答 · 32B', dual.papers],
      ['图片判断 · 3B', old.vision],
      ['图片判断 · 7B', dual.vision],
    ]
      .map(([name, r], i) =>
        row(
          [name, r.count, r.first_median_ms.toFixed(1), r.median_ms.toFixed(1)],
          i % 2 ? 'pro' : '',
        ),
      )
      .join(''),
  )
  put(
    'ablation',
    [
      ['Lite · E5 与术语', cls[0]],
      ['Pro · BGE 与术语', vector],
      ['Pro · 3B 复核', original],
      ['Pro · 32B 复核', cls[1]],
    ]
      .map(([name, c], i) =>
        row(
          [
            name,
            c.records.filter((r) => r.expected === r.predicted).length +
              ' / ' +
              c.papers,
            percent(c.accuracy),
            fmt(c.macro_f1),
            c.seconds.toFixed(2),
          ],
          i === 3 ? 'pro' : '',
        ),
      )
      .join(''),
  )
  put(
    'confusion',
    Object.entries(topics)
      .map(
        ([key, t]) =>
          '<tr><td>' +
          t +
          '</td>' +
          Object.keys(topics)
            .map((k) => {
              const n = cls[1].records.filter(
                (r) => r.expected === key && r.predicted === k,
              ).length
              return (
                '<td class="' +
                (!n ? 'zero' : k === key ? 'hit' : 'err') +
                '">' +
                n +
                '</td>'
              )
            })
            .join('') +
          '</tr>',
      )
      .join(''),
  )
  const cited = (pages, ok) =>
    '<span style="color:' +
    (ok ? '#086860' : '#b64620') +
    '">' +
    (pages.length ? pages.join('、') : '无') +
    (ok ? '' : '　未通过') +
    '</span>'
  put(
    'citation-grid',
    review
      .map((r) =>
        row([
          '<a href="https://arxiv.org/pdf/' +
            encodeURIComponent(r.paper) +
            '#page=' +
            Number(r.reference_page) +
            '">' +
            e(r.name) +
            '</a>',
          e(r.fact),
          cited(r.old_pages, r.old_supported),
          cited(r.new_pages, r.new_supported),
        ]),
      )
      .join(''),
  )
  const score = (rows, label) => {
    const queries = rows.filter((r) => r.expected === label)
    return queries.filter((r) => r.match).length + ' / ' + queries.length
  }
  put(
    'vision-grid',
    [old.vision, dual.vision]
      .map((s, i) =>
        row(
          [
            'Qwen2.5-VL-' + (i ? '7B' : '3B'),
            score(s.records, '是'),
            score(s.records, '否'),
            s.matches + ' / ' + s.count,
            percent(s.matches / s.count),
          ],
          i ? 'pro' : '',
        ),
      )
      .join(''),
  )
  put(
    'ranking',
    [
      ['实时与端到端目标检测', 'DETR、YOLO', '2005.12872'],
      ['图文对与零样本分类', 'CLIP', '2103.00020'],
      ['潜空间扩散', 'LDM', '2112.10752'],
      ['联合预训练与图片描述', 'BLIP、BLIP-2', '2201.12086'],
    ]
      .map(([label, refs, id]) => {
        const a = pro.papers.rrf.records.find((r) => r.expected.includes(id))
        const b = pro.papers.hybrid.records.find((r) => r.query === a.query)
        const coverage = (r) =>
          r.top5.filter((x) => r.expected.includes(x)).length +
          '/' +
          r.expected.length
        return row([
          label,
          refs,
          arrow(a.rank, b.rank),
          arrow(coverage(a), coverage(b)),
        ])
      })
      .join(''),
  )
}
// A single navigation renders the same markup in Chrome and PDF.
const file = resolve(out, 'report.html')
writeFileSync(
  file,
  draft
    ? html.replace(
        '<head>',
        '<head><base href="' + pathToFileURL(docs + '/').href + '">',
      )
    : html,
)
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH
    ? { executablePath: process.env.CHROME_PATH }
    : { channel: 'chrome' }),
})
try {
  const page = await browser.newPage()
  await page.emulateMedia({ media: 'print' })
  await page.goto(pathToFileURL(file).href)
  const check = await page.evaluate(async () => {
    await Promise.all([...document.images].map((img) => img.decode()))
    await document.fonts.ready
    return [...document.querySelectorAll('.page:not(.cover)')].map((s, i) => {
      const el = s.querySelector('footer')
      const gap =
        el.getBoundingClientRect().top -
        el.previousElementSibling.getBoundingClientRect().bottom
      const overflow = [...s.querySelectorAll('td,th,p,pre,h2,h3,div')].filter(
        (x) => x.clientWidth && x.scrollWidth > x.clientWidth + 2,
      )
      return {
        page: i + 2,
        bottomGapMM: +((gap * 25.4) / 96).toFixed(1),
        overflow: overflow.map(
          (e) => e.tagName + ' ' + e.textContent.slice(0, 20),
        ),
      }
    })
  })
  console.log(check)
  if (!draft && check.some((x) => x.bottomGapMM < 1 || x.overflow.length))
    throw new Error('Layout overflow')
  const bytes = await page.pdf({
    printBackground: true,
    preferCSSPageSize: true,
    tagged: true,
    outline: true,
  })
  writeFileSync(resolve(out, 'report.pdf'), bytes)
} finally {
  await browser.close()
}
