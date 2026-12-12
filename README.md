# 企业招聘海报 · brand-recruit-poster

把岗位 JD 变成朋友圈招聘海报，输出 **HTML + PNG + SVG**。
**品牌中立**——logo、二维码、行动号召、署名、宣传语、行业、模板全部可配。

开箱带 2 个示例岗位（猎头全开版 + 极简版）与 1 份填好的材料单范例，clone 下来就能跑通。

![同一岗位 · 三套独立结构模板](docs/screenshots/hero-templates.jpg)

| 猎头全开版 | 极简版（三区块全关） |
|---|---|
| ![全开版](docs/screenshots/poster-full.jpg) | ![极简版](docs/screenshots/poster-minimal.jpg) |

---

## 快速开始

```bash
git clone https://github.com/taipu2023/brand-recruit-poster.git
cd brand-recruit-poster

python3 scripts/render_recruit.py --check-only   # 校验示例岗位
python3 scripts/render_recruit.py                # 渲染 2 张示例（HTML + PNG + SVG）
```

需要 Google Chrome 或 Chromium（跨平台自动探测，找不到时设 `CHROME_PATH`）。
**无第三方 Python 依赖**。输出在 `output/`。

---

## 三套模板：独立结构，不是配色变体

| | **Claude 暖纸** | **Notion 极简块** | **HBR 商业评论** |
|---|---|---|---|
| 分区手段 | 纸 / 面两级底色差 | 1px 细线 + 浅灰底 | 粗细线规 |
| 容器形态 | 大圆角软面 | 直角细线块 | 无容器，只有线 |
| 标题字体 | 衬线 900 | 无衬线 700 | 重衬线 + 斜体衬线导语 |
| 强调色 | 陶土橙 `#C6613F` | 低饱和绿 `#0F7B6C` | 哈佛红 `#A6192E` |
| 主体结构 | 两张并排圆角面板 | 标题 + 块的纵向堆叠 | 带竖栏线的双栏 |
| 行业感 | 温和、可信 | 工具感、克制 | 权威、杂志感 |

**三套都没有黄色与蓝色**——金色在暖底上发灰、蓝色在白底上发冷，都会吃掉中文正文的对比度。

```bash
python3 scripts/render_recruit.py --list                    # 看全部模板
python3 scripts/render_recruit.py job-xxx --template hbr    # 单张指定
```

设计逻辑、选型与「怎么做第四套」见 `references/templates.md`。

---

## 用户填材料单，不改 JSON

```bash
cp content/materials.template.md my-job.md     # 填空
python3 scripts/parse_materials.py my-job.md --append
python3 scripts/render_recruit.py
```

材料单的每一节对应海报上一个区块，字段名与版面一致：

![材料单 → 海报](docs/screenshots/materials-flow.jpg)

| 材料单小节 | 对应版面 | 必填 |
|---|---|---|
| 头部 → 右上角标签 | 右上角标签 | 否 |
| 基本信息 → 岗位 id / 标签 | 标签行（Notion 模板会拆成属性表） | id 可自动生成 |
| 岗位名称 → 名称 / 英文副标题 | 大标题 + 副标 | **名称必填** |
| 一句话卖点 | hook 区块 | 否 |
| 岗位职责 / 任职要求 | 主体两栏 | 至少一侧 |
| 薪酬 / 加分项 / 请勿投递 | 可选区块 | 整节留空即不渲染 |
| 底部 → 宣传语 | 底部左栏 | 否 |

写法只有三条：用 `**粗体**` 标强调词、整节留空即不渲染、职责写「关键词：简述」。
完整范例见 `content/materials.example.md`。

**品牌信息不在材料单里**——机构名、logo、二维码、联系方式、行动号召、署名是品牌级配置，
写在 `brand.json`，两个 skill 共用一份。

---

## 5 问配置你的品牌

```bash
python3 scripts/init.py
```

| 问题 | 选项 |
|---|---|
| 1 机构名称 | 中文名 / 英文名 / 副标 / 海报底部口号 |
| 2 logo | 图片 / **首字徽章**（无 logo 时自动生成）/ 纯文字 |
| 3 联系方式 | 二维码图片 / 纯文本 + 行动号召文案 |
| 4 行业 | 新能源 / 通用 / 高端制造 / 医疗医药 |
| 5 模板 | Claude 暖纸 / Notion 极简块 / HBR 商业评论 |

配置写到 `~/.workbuddy/brand-cards/brand.json`，
**与 [`brand-daily-card`](https://github.com/taipu2023/brand-daily-card) 共用**，品牌只配一次。
已存在配置时，更新会**保留已确认的宣传语风格规则与历史记录**。

```bash
python3 scripts/init.py --show    # 随时看当前配置
```

---

## 自定义你的品牌

所有品牌信息都在 `brand.json`，岗位数据里一行都不写。
完整字段说明见 `config/brand.example.json` 的 `_schema`。

```jsonc
{
  "brand": {
    "name_zh": "示例机构",
    "name_en": "EXAMPLE",
    "display": "示例机构 · EXAMPLE",   // 头部机构名
    "sub": "Your Positioning Line",     // 头部机构名下方的小字
    "slogan": "示例机构 · 行业猎聘专家 · 细分领域 A / B / C",  // 底部第二行
    "logo": { "mode": "monogram", "monogram": "示" },
    "contact": {
      "qr": { "enabled": false, "path": "" },
      "items": [{ "type": "wechat", "label": "微信", "value": "your-wechat-id" }],
      "cta_text": "欢迎加微沟通",
      "cta_sub": ["实时获取新岗位", "HR 1对1对接"]
    },
    "signature": "",                    // 署名，拼接在 slogan 之后
    "template": "claude",
    "template_colors": {}               // 覆盖模板部分配色
  },
  "industry": "new-energy",
  "tagline": { "current": "在这里，写下你的机构主张" }
}
```

### logo：三种模式

| 模式 | 配置 | 效果 |
|---|---|---|
| `image` | `"logo": {"mode":"image","path":"logo.png"}` | 用你的 logo 图片 |
| `monogram` | `"logo": {"mode":"monogram","monogram":"示"}` | 没有 logo？自动生成首字徽章 |
| `text` | `"logo": {"mode":"text"}` | 不显示徽章，只显示机构名 |

#### logo 槽位：等比缩放，不拉伸不裁切

模板只给 logo 留一个**固定槽位**，CSS 只做三件事：

1. 约束最大尺寸（`max-width: 200px`，`max-height` 随模板 44–52px）
2. `width/height: auto` → 浏览器按原图比例算，**不拉伸、不裁切、不加圆角**
3. `.brand` 用 flex + `align-items: center` → logo 与右侧机构名**垂直居中对齐**

![logo 槽位 · claude 模板](docs/screenshots/logo-slot-claude.jpg)

![logo 槽位 · hbr 模板](docs/screenshots/logo-slot-hbr.jpg)

方形、圆形、横版、竖版 logo 都原样等比缩放：

| 原图 | 渲染结果 |
|---|---|
| 方形 400×400 | 48×48 |
| 横版 900×240 | 180×48 |
| 竖版 240×420 | 27×48 |

需要突破默认槽位时，用 `logo.max_width` / `logo.max_height` 覆盖，一般不用填。

#### logo 可以用什么格式

浏览器原生支持的都能直接放进去用：

| 格式 | 透明底 | 说明 |
|---|---|---|
| **PNG** | ✅ | **首选**。透明底能适配任何底色 |
| **SVG** | ✅ | 矢量，任意缩放都清晰。需内嵌字体或转曲，否则字会回退 |
| **WebP** | ✅ | 体积小，透明底支持好 |
| **JPG / JPEG** | ❌ | 不支持透明，会带一块白底。方形 logo 尚可，圆形 logo 会露出白角 |

**两个坑**：

1. **横版 logo 自带文字** → 会和右侧机构名重复（见上图第 4 行）。
   这种情况把 `brand.display` 留空，或改用不带字的图形标。
2. **浅色 logo 配浅底模板** → claude / notion 是浅纸面，白色或浅色 logo 会看不见。
   准备深色版 logo，或改用 hbr。

### 宣传语与底部信息

海报底部有三层信息，各自有独立字段：

| 位置 | 字段 | 说明 |
|---|---|---|
| 底部左栏 · 第一行 | `tagline.current` | 宣传语，10-16 字最佳，硬上限 18 |
| 底部左栏 · 第二行 | `brand.slogan` | 机构定位 + 业务范围；留空则回退到 `brand.sub` |
| 底部左栏 · 末尾 | `brand.signature` | 署名，拼在 slogan 之后；留空不渲染 |
| 右下角 | `contact.cta_text` / `cta_sub` | 行动号召主文案 + 补充说明 |

单个岗位可以用 `foot_tagline` 覆盖当期的宣传语。

**宣传语会学习**：对宣传语提修改意见并确认后，风格规则会**追加**到 `brand.json`（永不覆盖），
旧宣传语进 `history`（永不删除）。下次生成自动按你的风格来。
机制见 `references/tagline-examples.md`。

### 二维码与行动号召

```jsonc
"contact": {
  "qr": { "enabled": true, "path": "assets/qr.png" },
  "items": [{ "type": "wechat", "label": "微信", "value": "your-wechat-id" }],
  "cta_text": "欢迎加微沟通",
  "cta_sub": ["实时获取新岗位", "HR 1对1对接"]
}
```

没有二维码时（`enabled: false`）自动降级为纯文本联系方式，不会留一块空白。
三者全空则整个右下角区块不渲染。

### 换品牌色

有自己的品牌色？用 `brand.template_colors` 覆盖部分语义键，不用改模板：

```json
"template_colors": { "accent": "#0B6E4F", "accent_soft": "#E6F2ED" }
```

三套模板共用同一套语义键（`paper` / `surface` / `ink` / `ink_2` / `muted` / `line` /
`accent` / `accent_soft` / `bonus` / `bonus_soft` / `warn` / `warn_soft`），未填的键沿用模板。

---

## 特性

### 自动排版：内容决定尺寸

浏览器排版，脚本只读结果——不再做像素估算（旧方案换模板就得重新校准一遍）。

| 情况 | 行为 |
|---|---|
| 内容 ≤ 1440px | 不压缩，底部贴底 |
| 1440 < 内容 ≤ 1920px | 不压缩，**画布长高**（字号不动） |
| 内容 > 1920px | 等比压缩 `--fit` 到装得下 |
| 压到 0.88 仍超 | 画布继续长高，**绝不裁切** |

![自动排版 · 内容决定尺寸](docs/screenshots/autolayout.jpg)

渲染时会打印实际结果：

```
排版 fit=1.00  画布 1080×1631  内容 1631px  （内容超过 1440px，画布长高（不压缩字号））
```

机制见 `references/auto-layout.md`。

### SVG 导出：真矢量，文字可编辑

导出的 SVG 里文字仍是 `<text>`，可以在 Figma / Illustrator / Inkscape 里改字改色改位置。

两个约束：

1. **装饰必须是真实 DOM 节点**——导出器遍历不到 `::before` / `::after`
2. **字体不随文件内嵌**——对方机器需装 Noto Serif SC / Noto Sans SC / Inter / Playfair Display

### 猎头专用区块可开关

| 区块 | 开启效果 | 关闭 |
|---|---|---|
| `salary` 薪酬三栏 | 薪资 / 提成 / 福利三栏 | `{"enabled": false}` 或整节省略 |
| `bonus` 加分项 ★ | 标出核心加分词 | 同上 |
| `warn` 请勿投递 ✕ | 劝退不匹配的人 | 同上 |

![可选区块开关](docs/screenshots/blocks-on-off.jpg)

**三个全关** = 只留职责 + 要求的干净通用招聘海报。
区块编号（01/02/03）自动生成，关闭后自动前移，不会跳号。

### 校验强度分级

| 规则来源 | 超限行为 |
|---|---|
| 结构问题（缺 id、标题为空、主体为空、id 重复） | **error**，阻断渲染 |
| 你确认过的风格规则 | **error**，阻断渲染 |
| 默认文案规则（字数、em-dash、空洞表述、条数） | **warning**，只提示 |

默认规则是建议，你确认过的风格才是法律。

### 空洞表述检测

> 负责公司销售工作 · 完成领导交办的其他任务 · 有良好的沟通能力 · 吃苦耐劳 · 抗压能力强 · 团队合作精神

海报的价值在于筛选，空洞表述会让人放弃细看。

---

## 命令速查

```bash
python3 scripts/render_recruit.py                       # 渲染全部
python3 scripts/render_recruit.py job-pv-mounting-sales # 指定 ID
python3 scripts/render_recruit.py --template notion     # 指定模板
python3 scripts/render_recruit.py --check-only          # 仅校验
python3 scripts/render_recruit.py --industry medical    # 临时切行业
python3 scripts/render_recruit.py --output /some/dir    # 指定输出目录
python3 scripts/render_recruit.py --jobs content/jobs.local.json
python3 scripts/render_recruit.py --no-svg              # 不导出 SVG
python3 scripts/render_recruit.py --list                # 列出模板 / 行业

python3 scripts/parse_materials.py my-job.md --append   # 材料单 → jobs.json
python3 scripts/init.py                                 # 配置
python3 scripts/init.py --show                          # 看配置
```

退出码：`0` 成功；`1` 有 error 级问题（未渲染）。

---

## 目录结构

```
brand-recruit-poster/
├── config/
│   ├── brand.example.json        品牌配置模板（含全部字段说明）
│   ├── templates/*.json          三套模板的语义色与说明
│   ├── industries/*.json         4 个行业包
│   └── themes/*.json             旧版配色（仅 legacy-dune 使用）
├── assets/
│   ├── templates/*.html          三套模板 + legacy-dune
│   └── recruit-template.html     旧版模板原件（保留）
├── content/
│   ├── materials.template.md     岗位材料单（空白）
│   ├── materials.example.md      材料单范例
│   ├── jobs.json                 2 个示例岗位
│   └── jobs.template.json        空模板
├── docs/screenshots/             本文档配图
├── references/
│   ├── recruit-workflow.md       JD → 海报完整工作流
│   ├── templates.md              三套模板的设计逻辑与选型
│   ├── auto-layout.md            自动排版与 SVG 导出机制
│   ├── tagline-examples.md       宣传语范例 + 风格学习
│   └── layout-measurement.md     旧版像素估算（历史）
├── scripts/
│   ├── render_recruit.py         校验 + 自动排版 + 渲染
│   ├── parse_materials.py        材料单 → jobs.json
│   ├── init.py                   配置引导
│   └── lib/                      chrome / config / jobmodel / validate
│                                 renderers / autolayout / svg_export
├── SKILL.md                      AI 指令
└── LICENSE                       MIT
```

---

## 已知限制

- 模板依赖 Google Fonts 的 Noto Serif SC / Noto Sans SC。离线环境会回退到系统字体，版式会有差异。
- SVG 不内嵌字体，用设计软件打开时需要本地装同名字体。
- `box-shadow` 不参与 SVG 导出（三套模板都没用阴影）。
- `legacy-dune` 旧模板用伪元素装饰，**不参与自动排版与 SVG 导出**，保留只为兼容旧配置。
- 示例岗位里的薪资、区域、客户类型都是**虚构示例**，不代表任何真实岗位。

---

## 依赖

- Python 3.10+（无第三方依赖）
- Google Chrome / Chromium

---

## 许可

MIT
