---
name: brand-recruit-poster
description: 企业招聘海报生成器 — 把 JD 变成朋友圈招聘海报（HTML + PNG + SVG）。当用户说「发布这个岗位」「做个招聘海报」「用招聘模板发一下这个 JD」「生成岗位海报」时触发。支持任意行业与品牌：自定义 logo（无 logo 时自动生成首字徽章）、二维码、行动号召、署名、宣传语。三套独立结构的模板（Claude 暖纸 / Notion 极简块 / HBR 商业评论），不是配色变体。猎头专用区块（薪酬三栏 / 加分项 / 请勿投递）可开关。浏览器实测自动排版 + 矢量 SVG 导出。用户填「材料单」即可出图，不必改 JSON。
agent_created: false
---

# 企业招聘海报 · 生成器

把岗位 JD 变成招聘海报，输出 **HTML + PNG + SVG**。**品牌中立**——所有品牌信息来自配置。

## 快速开始

```bash
python3 scripts/init.py                                   # 首次配置（5 个问题）
cp content/materials.template.md my-job.md                # 填材料单
python3 scripts/parse_materials.py my-job.md --append     # 写入存档
python3 scripts/render_recruit.py --check-only            # 校验
python3 scripts/render_recruit.py                         # 渲染
```

## 目录

| 路径 | 用途 |
|---|---|
| `config/brand.example.json` | 品牌配置模板（logo / 二维码 / 行动号召 / 宣传语 / 模板 / 配色覆盖） |
| `config/templates/*.json` | 三套模板的语义色与说明 |
| `config/industries/*.json` | 行业包：岗位方向 / 卖点词 / 门槛词 / 样例 hook / 禁用表述 / 默认模板 |
| `content/materials.template.md` | **岗位材料单（空白）——用户填这个** |
| `content/materials.example.md` | 材料单范例（照着改） |
| `content/jobs.json` | 岗位数据存档 |
| `assets/templates/*.html` | 三套模板 + 旧版（不手改） |
| `scripts/parse_materials.py` | 材料单 → jobs.json |
| `scripts/render_recruit.py` | 校验 + 自动排版 + 渲染 HTML/PNG/SVG |
| `scripts/init.py` | 首次配置引导 |
| `references/` | 工作流 / 模板选型 / 自动排版与 SVG / 宣传语范例 |

## 三套模板（独立结构，不是配色变体）

| 模板 | 分区手段 | 强调色 | 适配 |
|---|---|---|---|
| `claude` 暖纸 | 纸/面两级底色差，大圆角软面 | 陶土橙 | 通用、医疗、专业服务 |
| `notion` 极简块 | 1px 细线 + 浅灰底，属性表/Callout/表格块 | 低饱和绿（仅 1 处） | 互联网、设计、咨询 |
| `hbr` 商业评论 | 粗细线规，带竖栏线的双栏 | 哈佛红 | 新能源、制造、金融 |

三套都**没有黄色与蓝色**——金色在暖底上发灰、蓝色在白底上发冷，都会吃掉中文正文对比度。
设计逻辑与改法见 `references/templates.md`。

## 配置查找顺序

1. 环境变量 `BRAND_CONFIG`
2. `~/.workbuddy/brand-cards/brand.json` ← **与 brand-daily-card 共用**
3. `<skill>/config/brand.json`
4. `<skill>/config/brand.example.json`（兜底）

## 首次使用：主动引导，不要让用户碰 JSON

检测到没有 `brand.json` 时，**主动问 5 个问题**：

1. **机构名称** — 中文名 / 英文名 / 副标 / 海报底部口号
2. **logo** — 有图片 / 没有（用首字徽章）/ 不要徽章
3. **联系方式** — 二维码图片 / 纯文本 + 行动号召文案
4. **行业** — **念每个行业的样例 hook**，让用户听味道后选（0 渲染成本）
5. **模板** — 问「希望候选人看到时是什么感觉」，不要问「要什么配色」

答完自动写配置，**立刻出第一张图**。

### 展示原则

| 选项类型 | 展示形态 | 成本 |
|---|---|---|
| 行业 | 念样例 hook | 0 次渲染 |
| 模板 | 渲染同一岗位的 3 联对比图，缓存 | 3 次，永久复用 |
| 行业 × 模板组合 | 现场渲染 1 张 | 按需 |

**不预生成 12 种组合。**

### 日常切换

用户说「换成医疗行业」「用 Notion 那个」「看看当前配置」→ 直接改配置或用表格展示，
**不要让用户打开 JSON**。

## 单岗位流程（5 步）

1. **提取 JD** — 只提取 JD 里有的，**不编造薪资/福利/团队规模**
2. **排亮点** — 卖点从强到弱排序，决定高亮词、hook 的 strong 段、加分项
3. **写材料单** — 给用户 `materials.template.md` 或范例，**不要让用户改 JSON**
4. **校验** — `python3 scripts/render_recruit.py --check-only`
5. **渲染** — 输出 HTML + PNG + SVG，看排版报告里的画布高度与 fit

详见 `references/recruit-workflow.md`。

## 硬性规则

### 校验强度分级

| 规则来源 | 超限行为 |
|---|---|
| 结构问题（缺 id、标题为空、主体为空、id 重复） | **error**，阻断 |
| 用户已确认规则（`tagline.style_rules`） | **error**，阻断 |
| 默认文案规则（字数、em-dash、空洞表述、条数） | **warning**，只提示 |

默认规则是建议，用户确认过的风格才是法律。

### 文案

- 每条 ≤24 字，砍掉修饰语
- 职责用「关键词（2-6 字）+ 一行简述」
- 核心门槛用 `strong` / `**粗体**` 标出
- **禁编造 JD 里没有的信息**——这是信任问题，不只是排版问题
- **禁遗漏 JD 里的关键门槛**——海报的价值在于筛选
- 禁空洞表述（「负责公司销售工作」「完成领导交办」「有良好的沟通能力」）
- 禁 em-dash（—），用中文冒号或句号

### 版面（自动排版）

版面由浏览器实测决定，脚本不做像素估算：

| 情况 | 行为 |
|---|---|
| 内容 ≤ 1440px | 不压缩，min-height 撑满，底部贴底 |
| 1440 < 内容 ≤ 1920px | 不压缩，**画布长高**（字号不动） |
| 内容 > 1920px | 等比压缩 `--fit` 到装得下 |
| 压到 0.88 仍超 | 画布继续长高，**绝不裁切** |

想回到标准 3:4，按顺序删：合并同类项 → 删最弱加分项 → 缩短 hook → 关闭可选区块。
机制见 `references/auto-layout.md`。

## 可开关区块

| 区块 | 猎头场景 | 通用场景 |
|---|---|---|
| `salary` 薪酬三栏 | 开（薪资竞争力是核心卖点） | 可关，或改填「团队 / 技术栈 / 福利」 |
| `bonus` 加分项 ★ | 开 | 可关 |
| `warn` 请勿投递 ✕ | 开（筛选效率最高） | 通常关 |

三个全关就是一张干净的通用招聘海报。编号（01/02/03）自动生成，关闭区块后自动前移。

## SVG 导出

产物是真矢量：文字仍是 `<text>`，可在 Figma / Illustrator 里改字改色。
两个约束：

1. **装饰必须是真实 DOM 节点**，不能用 `::before` / `::after`——导出器遍历不到伪元素
2. **字体不随文件内嵌**，对方机器需装同名字体

`legacy-dune` 旧模板用伪元素，因此不参与 SVG 导出。

## 宣传语风格学习

用户对宣传语提修改意见时：

1. **追问**「确认把这个风格记下来吗？」
2. 确认后**追加**到 `brand.json` 的 `tagline.style_rules`（永不覆盖）
3. 旧宣传语进 `tagline.history`（永不删除）

详见 `references/tagline-examples.md`。

## 依赖

- Python 3.10+（无第三方依赖）
- Google Chrome / Chromium（跨平台自动探测，或设 `CHROME_PATH`）

## 配套 skill

`brand-daily-card` — 企业品牌日签生成器。两个 skill **共用同一份 `brand.json`**，品牌只配一次。
