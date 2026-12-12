# 三套模板：设计逻辑与选型

三套模板是**独立结构**，不是配色变体。区别在分区手段、字体角色、容器形态、
装饰逻辑四个层面。改配色不会让它们变相似，改结构才会。

| | **Claude 暖纸** | **Notion 极简块** | **HBR 商业评论** |
|---|---|---|---|
| 分区手段 | 纸 / 面两级底色差 | 1px 细线 + 浅灰底 | 粗细线规 |
| 容器形态 | 大圆角（20-26px）软面 | 直角细线块（8-10px） | 无容器，只有线 |
| 标题字体 | 衬线（Noto Serif SC 900） | 无衬线（Inter 700） | 重衬线 + 斜体衬线导语 |
| 正文字体 | 无衬线 | 无衬线 | 无衬线 |
| 强调色 | 陶土橙 `#C6613F` | 低饱和绿 `#0F7B6C`（全页仅 1 处彩色） | 哈佛红 `#A6192E` |
| 强调手法 | 强调词变色 + 数字变色 | 加粗 + 浅色底块 | 强调词变色 + 序号变色 |
| 主体结构 | 两张并排圆角面板 | 标题 + 块的纵向堆叠（表格块 / Callout） | 带竖栏线的双栏 |
| 行业感 | 温和、可信、有温度 | 工具感、克制、清晰 | 权威、专业、杂志感 |
| 默认适配 | 通用 / 医疗医药 | 互联网 / 设计 / 咨询 | 新能源 / 高端制造 / 金融 |

**三套都没有黄色与蓝色**——这是刻意的：金色在暖底上发灰，蓝色在白底上发冷，
两者都会吃掉中文正文的对比度。

## 怎么选

不要问用户「要什么配色」，问「你希望候选人看到这张图时是什么感觉」：

| 用户回答 | 推荐 |
|---|---|
| 「我们做的是长期信任，不是一锤子买卖」 | claude |
| 「我们很实在，信息清楚就行」 | notion |
| 「我们是行业里的专业机构，要有分量」 | hbr |

行业包里有 `default_template` 作为默认值，但**映射是默认不是锁定**，
用户随时可以说「换成 Notion 那个」。

## 怎么改

### 改配色（不动结构）

`config/templates/<id>.json` 的 `tokens`，或 `brand.json` 的 `template_colors`（只覆盖部分键）：

```json
"template_colors": { "accent": "#0B6E4F", "accent_soft": "#E6F2ED" }
```

三套模板共用同一套语义键，所以换色不需要碰 HTML：

| 键 | 用途 |
|---|---|
| `paper` / `surface` | 整页底色 / 区块底色 |
| `ink` / `ink_2` / `muted` | 主文字 / 正文 / 辅助文字 |
| `line` | 细线 |
| `accent` / `accent_soft` | 强调色 / 强调色浅底 |
| `bonus` / `bonus_soft` | 加分项标记 / 底色 |
| `warn` / `warn_soft` | 请勿投递标记 / 底色 |

### 改结构（做第四套模板）

1. 复制 `assets/templates/claude.html` 为 `assets/templates/<新id>.html`
2. 改 CSS 与骨架（**装饰用真实节点，不要用 `::before`**——SVG 导出会丢）
3. 写 `config/templates/<新id>.json`（`tokens` + `file` + `default_for`）
4. 在 `scripts/lib/renderers.py` 加 `render_<新id>`，注册进 `RENDERERS`
5. 字号与纵向间距一律写成 `calc(N * var(--u))`，自动排版才生效

## 为什么装饰不用伪元素

SVG 导出器遍历真实 DOM 生成图元。`::before` / `::after` 不在 DOM 里，
导出后会丢失（项目符号、序号、装饰线全没了）。所以三套新模板的
✦ / ✕ / • / 圆点 / 双线全部是真实 `<span>` 或 `<div>`。

`legacy-dune` 旧模板仍用伪元素，因此它**不参与 SVG 导出**。

## 字体说明

SVG 里的文字是 `<text>`（真矢量，可在 Figma / Illustrator 里改字改色），
但**字体不随文件内嵌**。对方机器需要装同名字体：

- Noto Serif SC / Noto Sans SC（中文）
- Inter（西文无衬线）
- Newsreader / Playfair Display（西文衬线）

SVG 里带了 Google Fonts 的 `@import`，浏览器打开时在线加载；
设计软件打开时需要本地字体。
