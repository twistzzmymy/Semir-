---
design_md: "1.0"
site: "Raycast"
url: "https://www.raycast.com/"
captured_at: "2026-12-24"
captured_by: "computed-style extraction + AX tree + viewport screenshots"
viewport: "995 x 894 (CSS px)"
method: "VoltAgent/awesome-design-md（Stitch DESIGN.md 格式）"
evidence: "实测=浏览器 computedStyle/AX；推断=仅凭截图与设计常识，文中逐条标注"
---

# Raycast — DESIGN.md

> 用法：把本文件放到项目根目录，告诉 AI「按 DESIGN.md 做一页 Raycast 风格的界面」即可。
> 所有十六进制与字号均为**站点实时计算值**；标「推断」的条目未经实测。

---

## 1. Visual Theme & Atmosphere

**一句话**：一块几乎纯黑的画布（`#07080a`），只允许**一个高饱和品牌红**做特许的色彩事件，其余全部靠「灰阶层次 + 发丝边 + 玻璃质感」堆出立体感。

| 维度 | 取值 / 判断 |
| --- | --- |
| 明暗 | 暗色原生（dark-first），无浅色版 |
| 密度 | 低密度、超宽留白：区块上下内边距实测 **224px**，正文列宽约 **750px** |
| 气质 | 极客、精密、克制；像 macOS 原生应用而不是营销落地页 |
| 核心手法 1 | **产品即插画**：每个卖点都配一张 1:1 还原 App 窗口的 mockup（剪贴板、AI Chat、Notes），不用抽象插画 |
| 核心手法 2 | **单色 + 单强色**：整页只有黑白灰，红色只出现在首屏艺术字背景与红色光晕（`rgba(255,42,48,.14)`）里 |
| 核心手法 3 | **物理隐喻**：巨型键帽（11px 圆角、`#121212→#0d0d0d` 渐变）作为「键盘优先」的产品人格外化，出血裁切、不居中 |
| 情绪曲线 | 黑底红burst（冲击）→ 产品窗口（可信）→ 名人证言（社会证明）→ 单色收束 CTA（行动） |

---

## 2. Color Palette & Roles

### 2.1 语义 token（实测，取自 `:root` 计算值）

| Token | Hex / 值 | 角色 |
| --- | --- | --- |
| `--color-bg` | `#07080a` | 页面底色（近黑，带极轻蓝调） |
| `--color-bg-100` | `#101111` | 一级面板 / 输入框底 |
| `--color-bg-200` | `#18191a` | 二级面板、列表 hover |
| `--color-bg-300` | `#313133` | 选中行、分段控件轨道 |
| `--color-bg-400` | `#494b4d` | 分隔、禁用态 |
| `--color-fg` | `#f4f4f6` | 主文字（不是纯白） |
| `--color-fg-200` | `#c2c7ca` | 次级文字、正文说明 |
| `--color-fg-300` | `#78787c` | 辅助文字、列标题 |
| `--color-fg-400` | `#5e6366` | 占位符、注释 |
| `--color-border` | `#242728` | 发丝边（1px，几乎不可见但撑住结构） |
| `--color-blue` | `#57c1ff` | 信息、New 徽标、快捷键提示 |
| `--color-green` | `#59d499` | 成功态 |
| `--color-yellow` | `#ffc533` | 警告 / 品牌点缀 |
| `--color-red` | `#ff6161` | 危险态（注意：**不是**首屏艺术红） |
| `--color-*-transparent` | 同色 + `26`（≈15% alpha） | 徽标底、chip 底 |
| `--color-button-bg` | `#ffffffd0`（84% 白） | 主按钮底（压在暗底上实测渲染为 `#e6e6e6`） |
| `--color-button-bg-hover` | `#fff` | 主按钮 hover |
| `--color-button-fg` | `#18191a` | 主按钮文字（反色） |
| `--key-bg-start-color` | `rgb(18,18,18)` | 键帽渐变起 |
| `--key-bg-end-color` | `rgb(13,13,13)` | 键帽渐变止 |

### 2.2 品牌色与 UI 强调色要分开

- **品牌红（首屏艺术）**：`#FF2A30` 附近的一段红，来自**位图**（webp 斜向光带），不是 CSS 渐变。用于「英雄区一次性爆发」。
- **UI 红 token**：`#ff6161`，只做语义错误色。
- **UI accent 四色**（App mockup 里的色板行实测）：`#FF6363` / `#59D499` / `#56C2FF` / `#FFC531`——比 token 略亮，专供产品内 UI 演示。

**规则**：一屏之内只允许一个强调色出场；红要么在艺术层，要么在错误态，二者不同时出现。

---

## 3. Typography Rules

| 角色 | 字体 | 字号 | 字重 | 行高 | 字距 | 实测样例 |
| --- | --- | --- | --- | --- | --- | --- |
| Display（H1） | Inter | 64px | 600 | 64px（1.0） | **-1.28px（-0.02em）** | "Your shortcut to everything." |
| Section 标题 | Inter | 32px | 500 | normal | — | "What else can Raycast do?" |
| 卡片标题（H4） | Inter | 24px | 500 | — | — | "Cross-platform" |
| 小节标题（H2 实际用法） | Inter | 20px | 500 | 24px | +0.2px | "Take shortcuts, not detours." |
| Lead 正文 | Inter | 18px | 400 | 27px（1.5） | +0.2px | 首屏副标题 |
| 正文 | Inter | 16px | 400 | 1.15 | normal | body 基准 |
| 导航 / 按钮 / 链接 | Inter | 14px | 500 | 16px | +0.2px | "Store"、"Download" |
| 小按钮 / 徽标 | Inter | 13px / 12px | 400 | — | — | key hint |
| 技术注脚 | **JetBrains Mono** | 12–13px | 400 | — | — | "Windows 10+ (x64 or ARM64)"、"Install via WinGet" |

字体栈（实测）：

```
--main-font: "Inter", "Inter Fallback", sans-serif
--monospace-font: "jetBrainsMono", "jetBrainsMono Fallback", Menlo, Monaco, Consolas, monospace
--font-geist-mono: "GeistMono", ui-monospace, SFMono-Regular, Roboto Mono, Menlo, monospace
```

**规则**：
1. 只用 Inter 一个家族；等宽字体**只**用于版本号、命令、快捷键这类"机器语言"文本——这是它「工程师味」的主要来源。
2. 大标题必须负字距（-0.02em）；正文小字号反而**正字距**（+0.2px），避免暗底上的小字糊成一团。
3. 标题行高 1.0，正文 1.5，中间不设第三种。

---

## 4. Component Stylings

### 4.1 浮动胶囊导航（签名组件）

- 形态：**不贴顶、悬浮**，左右各留约 24px，圆角约 16–20px，实测宽 948px（内容宽 980 时内缩）。
- 背景：`linear-gradient(137deg, rgba(17,18,20,.6) 4.87%, rgba(12,13,15,.75) 75.88%)` + 1px 发丝边 + 模糊（推断 `backdrop-filter: blur`）。
- 项：14px/500，默认 `#9c9c9d`，hover 变亮；点击区 `padding: 12px 8px`，`border-radius: 6px`。
- 徽标："Agents **New**"，`#57c1ff` 文字 + `#57c1ff26` 底，圆角 999px，字号 11–12px。
- 右侧唯一实心件：`Log in` 白按钮，与全站"每屏一个行动点"一致。

### 4.2 主按钮（Primary）

| 属性 | 值 |
| --- | --- |
| 底 / 字 | `#ffffffd0`（渲染 `#e6e6e6`）/ `#18191a` |
| 圆角 | 8px |
| 内距 / 高 | `8px 12px` / 36px |
| 阴影（三层，关键） | `0 0 0 2px rgba(0,0,0,.5)`（暗底描边）+ `0 0 14px rgba(255,255,255,.19)`（自发光）+ 深色外投影 |
| 图标 | 左侧 16px 单色 Windows 标，间距 8px |
| 次级按钮 | 无底色，纯文字 + 下划线或 mono 文本（"Install via WinGet"） |

**这就是暗色主题按钮的关键**：白底按钮不能只给个背景色，必须**先描一圈黑边把白块从暗底上"抠"出来，再补一圈白色柔光**，否则会显得廉价。

### 4.3 通告胶囊（Announcement pill）

- 圆角 20px，底 `rgba(0,0,0,.2)`，内距 `12px 16px 12px 12px`，左侧 40px 图标块。
- 阴影：`0 0 0 1px rgba(255,255,255,.1)`（发丝边）+ `0 0 16px rgba(255,42,48,.14)`（红色外发光）。
- 文案两行：粗标题 + 弱化副标题，末尾箭头 `→` 表示可跳转。悬浮在首屏 CTA 之下，是首屏的第三个视觉层级（不抢主按钮）。

### 4.4 分段控件（Tabs）

- 轨道：`#1a1a1a` 圆角 999px，内距 4px；选中项白底黑字、圆角 999px；未选中 `#78787c` 文字、无底。
- 用途：扩展分类（Productivity / Engineering / Design / Writing）。

### 4.5 内容卡片（Extension card）

- 尺寸：宽约 300–340px，高约 420px，横向滚动排布，右侧出血露半张下一张卡（暗示可横滑）。
- 底：**按合作方品牌色做深色渐变**（Linear 深蓝、Google Translate 蓝、Spotify 深绿），保持同一明度，避免跳。
- 圆角 20px；内部结构：40px 图标方块（圆角 8–10px）+ 18–20px 标题 + 右上圆形箭头按钮（描边圆，直径 32px）+ 14px 说明 + 大幅产品截图。
- 卡片之间 gap 约 20–24px。

### 4.6 App 窗口 Mockup（贯穿全站）

- 容器：`linear-gradient(rgba(38,38,38,.96), rgba(30,30,30,.96))`，圆角 12–16px，1px `#242728` 边，外投影下沉。
- 内部三栏：左侧列表（选中行 `#313133`）、中间内容、底部动作条（右侧 `Copy to Clipboard` + 键帽 `Ctrl K`）。
- 键帽 hint：`#313133` 底、6px 圆角、13px Inter、`#c2c7ca` 字。
- **法则**：mockup 里的字号比页面正文小 2–4px，颜色严格用 `bg-100/bg-200/fg-200`，不许出现页面外的颜色。

### 4.7 巨型键帽（Hero 图形）

- 单键：圆角 **11px**（全站最高频圆角，157 处），渐变 `#121212 → #0d0d0d`，1px 内高光边，标签居中 32–48px 字号、`#5e6366`。
- 排布：真实 QWERTY 分区（功能行 / 数字行 / 字母三行 / 修饰键），**刻意放大到 300px+ 并横竖出血**，只露局部。

---

## 5. Layout Principles

| 项 | 实测值 |
| --- | --- |
| 内容最大宽 | 980px（正文窄列 750px） |
| 区块上下留白 | 224px（大屏），左右 24px |
| 网格 | 单列居中为主；卡片区改为横向滚动轨（不换行） |
| 正文段落 | 每段 ≤ 2 行，一句一个意思；副标题只做一句补充 |
| 层级 | 每屏只有一个主 CTA；次要动作降级为纯文本链接 |

**间距节奏**：`4 / 8 / 12 / 16 / 20 / 24` 为主，大间隔直接用 224（区块级），中间**没有** 48、64、96 这类过渡值——这是它看起来"不啰嗦"的原因：要么紧贴，要么大段空。

**圆角阶（实测频次）**：11px（键帽）> 6px（导航/小控件）> 12px ≈ 16px（卡片/窗口）> 20px（大卡/胶囊）> 99999px（pill/圆点）> 4px > 8px（按钮）。

---

## 6. Depth & Elevation

暗色下不用"投影深浅"表示层级，用**三件套**：

1. **发丝边**：`1px solid #242728`（或 `rgba(255,255,255,.1)`），层级越高的面板边越亮。
2. **自身渐变**：面板从 `rgba(38,38,38,.96)` 到 `rgba(30,30,30,.96)`，用"上亮下暗"制造受光感。
3. **彩色外发光**：只在需要"发光物体"时用（红色 `rgba(255,42,48,.14)`、白色 `rgba(255,255,255,.19)`）。

层级序（低→高）：页面底 `#07080a` → 卡片 `#101111` → 悬浮面板 `#18191a` → 窗口 mockup `#262626→#1e1e1e` → 选中行 `#313133`。

---

## 7. Do's and Don'ts

**Do**
- 用 `#07080a` 而不是 `#000`：纯黑会让所有灰阶失效。
- 主按钮走「黑描边 + 白柔光 + 白底」三层。
- 大标题负字距、正文正字距。
- 每个卖点配一张产品真实 UI 的 mockup，而不是抽象插画或图标墙。
- 用等宽字体标注技术信息（版本、命令、快捷键）。
- 横向滚动露出下一张卡的边缘，代替"查看更多"按钮。

**Don't**
- 不要引入第二个品牌色；除红之外的颜色只出现在 mockup 内部。
- 不要在暗底上用 `#fff` 正文，用 `#f4f4f6`（纯白会轻微发晕）。
- 不要给卡片加彩色投影；发光只给"发光体"。
- 不要把小字号做成 500 以上字重去"提亮"，改调颜色（`fg-200`）。
- 不要把区块留白压缩到 96/128——它的高级感来自"大段空"。

---

## 8. Responsive Behavior

> **未实测**：本次只在 995×894 视口采集，断点与折叠方式为截图推断，需另行采集 `@media` 规则后补。

推断策略：
- 导航 → 汉堡或精简为「Logo + Download」，浮动胶囊变贴边全宽。
- H1 64px → 36–40px，行高 1.05。
- 内容宽 980 → 100% - 48px。
- 区块留白 224 → 96 或 64。
- 横向卡片轨改为单列纵向堆叠，或保留横滑但加大卡宽至 85vw。
- 巨型键帽保持出血但减少可见行数（只留 2 行）。

---

## 9. Agent Prompt Guide

**快速色板**

```
bg        #07080a   panel-1 #101111   panel-2 #18191a   select #313133
fg        #f4f4f6   fg-2    #c2c7ca   fg-3    #78787c   fg-4   #5e6366
border    #242728   brand-red(art) #FF2A30   ui-red #ff6161
accent    blue #57c1ff   green #59d499   yellow #ffc533
btn       bg #ffffffd0  fg #18191a  hover #fff  radius 8  h 36
```

**中文提示词（可直接粘贴）**

> 按 DESIGN.md 做一页 Raycast 风格的落地页：底色 `#07080a`，只用 Inter 一个字体家族，技术注脚用 JetBrains Mono。首屏是 64px/600、字距 -0.02em 的双行大标题，下面一行 18px 灰色（`#c2c7ca`）副标题，再下面一个白色（`#ffffffd0`）圆角 8px、高 36px 的主按钮，按钮必须带「2px 黑色外描边 + 14px 白色柔光」双层阴影。导航是不贴顶的浮动胶囊（半透明深色渐变 + 1px `#242728` 边 + 模糊）。区块上下留白 224px，内容宽 980px。每个卖点配一个 1:1 的深色 App 窗口 mockup（面板 `#18191a`、发丝边 `#242728`、选中行 `#313133`）。全页只允许一处红色（相比 `#FF2A30` 的光带或红光晕），其余只用黑白灰 + `#57c1ff` 点缀。

**English prompt**

> Build a landing page in Raycast's design language. Canvas `#07080a`; single typeface Inter (mono JetBrains Mono only for technical notes). Hero: 64px/600 headline at -0.02em, 18px `#c2c7ca` subline, one white (`#ffffffd0`) 8px-radius 36px-tall primary button with a two-layer shadow: 2px black outer ring + 14px white glow. Floating, non-docked nav pill with translucent dark gradient, 1px `#242728` hairline and blur. Section rhythm: 224px vertical padding, 980px content width. Every feature pairs with a 1:1 dark app-window mockup (`#18191a` panel, `#242728` hairline, `#313133` selected row). Allow exactly one red moment per page; everything else is greyscale with `#57c1ff` accents.

---

## 附 A. 页面分区拆解（按视觉顺序）

| # | 区块 | 组成 | 视觉手法 |
| --- | --- | --- | --- |
| 1 | 浮动导航 | Logo · 8 个链接 · New 徽标 · Log in 白按钮 | 半透明玻璃胶囊，悬浮不贴顶 |
| 2 | Hero | 双行 H1 · 一句副标题 · 主按钮 · WinGet 文本链接 · 通告胶囊 | 位图红色斜光带做背景，白色文字压在光带最亮处 |
| 3 | 情绪过渡 | "It's not about saving time." + 次级 Download | 字号骤降为 32px，留白最大 |
| 4 | 键盘隐喻 | 巨型键帽网格（出血） | 11px 圆角 + 深灰渐变 + 巨大裁切 |
| 5 | 扩展生态 | 标题 + 分段控件 + 横向卡片轨 | 每卡一个品牌渐变，右侧出血半卡 |
| 6 | AI Agent | 标题 + AI 聊天窗口 mockup + 三条能力说明 | 窗口 + 底部输入框，蓝光提示 |
| 7 | 社会证明 | 头像横滑轮播 + 引用 + "Favorite Feature" 标注 | 极低对比，纯黑白 |
| 8 | 三大机制 | Snippets / Quicklinks / Hotkeys 三组 | 文本 + 小 UI 片段 + 蓝色玻璃背景 |
| 9 | 能力清单 | 12 个 chip 按钮（"It can take notes."） | 药丸按钮阵列，点击即换右侧 mockup（推断） |
| 10 | Notes | 会议笔记 mockup | 与 6 同构，形成节奏复用 |
| 11 | 社区 | Slack / X 两张卡 + YouTube 视频横滑 | 内容密度最高的一段 |
| 12 | 开发者 | 5 条编号特性（FIG_01–05） | 编号 + 标题 + 一句话 |
| 13 | 收尾 CTA | 32px 标题 + 副标题 + 主按钮 + mono 系统要求 | 回归最简，一屏只一个按钮 |
| 14 | 页脚 | 6 列链接矩阵 + 订阅表单 + 法律声明 | 小字号 13–14px，`#78787c` |

**节奏规律**：`大图冲击 → 窗口证明 → 大字情绪 → 图形隐喻` 四拍循环，每 2–3 屏降一次信息密度。

## 附 B. 可迁移 / 不可迁移（针对浅色薄荷绿场景）

| 可搬 | 怎么搬 |
| --- | --- |
| 浮动胶囊导航 | 你的工作台侧栏改为不贴边的圆角容器，1px 描边 + 轻微模糊 |
| 「黑描边 + 白柔光」按钮阴影法 | 浅色下换成「1px 深色描边 + 低透明同色光晕」，解决浅底按钮发飘 |
| 等宽字体做技术注脚 | 团期、signRecordId、批次号一律 mono，与人工文案区分 |
| 产品即插画 | 每个功能区块配一张真实界面截图的卡片，而非图标墙 |
| 横向出血卡片轨 | 文件列表/模板列表可横滑并露出下一张，减少翻页 |
| 单一强调色纪律 | 浅色主题里保持"只有一个主色 + 一个语义色" |
| 大段留白节奏 | 区块 96–128px（浅色版等比缩放），中间不留 48/64 |

| 不可搬 | 原因 |
| --- | --- |
| 近黑底色 + 红色爆发 | 你的工作台是浅色薄荷绿，暗色艺术层会破坏整体调性 |
| 64px 巨标题 | 工具型界面不需要营销级字号，40px 已足够 |
| 玻璃拟态大面积使用 | 浅色下玻璃会糊掉表格可读性 |
| 位图光带背景 | 增加体积且与「单文件 HTML」目标冲突 |

## 附 C. 采集说明与局限

- **已实测**：全站 CSS 变量、H1/H2/正文/导航/按钮的计算样式（含三层阴影完整值）、圆角频次分布、区块内边距、渐变串、容器宽度、14 个区块的 DOM 顺序与文案。
- **未实测**：媒体查询断点、hover/focus 完整状态（仅拿到 `--color-button-bg-hover` 变量）、滚动/入场动效参数、卡片横滑的手势与吸附、深色图片资源的实际尺寸。
- **采集环境**：内置浏览器，视口 995×894，页面为 Windows 版（页面出现 "Download for Windows" 与 Windows 键帽），与 Mac 版文案略有差异。

## 附 D. 截图证据

| 图 | 文件 | 看点 |
| --- | --- | --- |
| 首屏 | `screenshots/01-hero.png` | 位图红色斜光带、64px 双行标题、8px 圆角白按钮、通告胶囊的红色外发光 |
| 产品窗口 | `screenshots/02-app-window-clipboard.png` | 三栏结构、`#313133` 选中行、键帽 hint、底部动作条、底部红色光晕 |
| 扩展卡片 | `screenshots/03-extension-cards.png` | 品牌色渐变卡、40px 图标块、圆形箭头钮、右缘出血半卡、pill 分段控件 |
| 键帽与 CTA | `screenshots/04-keyboard-and-cta.png` | 11px 圆角巨型键帽（出血裁切）、单 CTA 收尾、mono 系统要求 |

![首屏](screenshots/01-hero.png)
![产品窗口](screenshots/02-app-window-clipboard.png)
![扩展卡片](screenshots/03-extension-cards.png)
![键帽与 CTA](screenshots/04-keyboard-and-cta.png)

