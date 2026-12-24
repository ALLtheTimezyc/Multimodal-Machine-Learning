# Lumen 前端

FastAPI 会直接提供 `dist/` 中的静态页面。只使用应用时，无需安装 Node.js 或启动 Vite。

## 修改界面

在 `Experiment2/` 中运行 `python main.py serve --profile lite` 启动后端，使用默认的本机 8765 端口。另开终端，使用 Node.js 22.12 或更新版本，在 `Experiment2/frontend/` 中执行下列命令。

```bash
npm ci --registry=https://registry.npmmirror.com/
npm run dev
```

开发服务器会把 `/api` 转给本机后端。模型、原文、缩略图和索引均来自同一个服务。浏览器只持久化主题偏好和最近打开的文献 ID。

| 命令 | 用途 |
| --- | --- |
| `npm run check` | 检查 TypeScript 类型及未使用的变量 |
| `npm run format` | 格式化源文件 |
| `npm run build` | 检查类型并更新可直接分发的 `dist/` |
| `npm run smoke` | 使用本机 Chrome 验证真实页面和接口 |

## 端到端检查

建议在已建立文献和图片索引的 Lite 服务上运行。默认连接 `http://127.0.0.1:8765`。如果浏览器未安装在标准路径，可将 `CHROME_PATH` 设为 Chrome 或 Chromium 的可执行文件路径。

```bash
LUMEN_URL=http://127.0.0.1:8765 LUMEN_SHOTS=node_modules/.screens npm run smoke
```

检查覆盖桌面和手机尺寸、明暗主题、PDF 翻页、语义搜索、相似图片搜索和图谱。Lite 环境还会检查分类预览和对话引用跳转。检查不会提交文件移动或改写文献元数据。空库只验证可用的导航与空状态。

- `LUMEN_PAPER_QUERY` 和 `LUMEN_IMAGE_QUERY` 可以替换检索问题。
- Pro 服务按需设置 `LUMEN_FULL_QA=1`，加入分类预览和模型生成测试。
- 设置 `LUMEN_SHOTS` 才会保存截图。截图可能包含库内文献、图片和服务路径，发布前请先检查。

### 双模型 Pro 专项检查

从 `frontend` 目录运行，需已导入课程样本并启动新版 Pro。脚本检查偏好设置中的两个模型名，打开长颈鹿图片进行问答，选中 DDPM 与 DDIM 两篇论文进行比较，最后点击引用并等待原文页面呈现。

```bash
LUMEN_URL=http://127.0.0.1:18765 LUMEN_FULL_QA=1 npm run smoke
LUMEN_URL=http://127.0.0.1:18765 LUMEN_SHOTS=node_modules/.screens node pro-smoke.mjs
```

## 交互约定

- 使用 ⌘K 或 Ctrl+K 调出快速搜索，Esc 关闭查看器。
- 文献列表支持多选。勾选后可整理文献，或选取最多 12 篇共同提问。
- 阅读时点击回答中的引用编号，可跳转到原文页码。高亮基于页面文字与检索片段的匹配，复杂分栏或特殊编码可能只显示部分高亮。
- 点击图片可缩放，用左右方向键切换。图片详情和文献详情都可编辑集合、标签和笔记。
- 智能整理先提供可修改的预览，需另行确认才移动文件。Web 端移动的是服务所在设备上的文件。
