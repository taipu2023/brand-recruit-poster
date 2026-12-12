# 版面校准（历史 · 仅 legacy-dune）

> **本文档描述的是旧方案，只对 `legacy-dune` 模板仍然有效。**
> 三套新模板（claude / notion / hbr）已改用浏览器实测 + 自动排版，
> 不再需要像素估算，详见 [`auto-layout.md`](auto-layout.md)。

## 旧方案在做什么

`scripts/lib/jobmodel.py` 的 `estimate()` 按固定常量估算每个区块高度，
判断会不会溢出 1440px 画布。常量来自 `assets/templates/legacy-dune.html`，
并用 Chrome headless 的 `getBoundingClientRect()` 实测校准过。

| 岗位 | 校准后估算 | 实测 |
|---|---|---|
| 全开版（4 职责 / 4 要求 / 3 薪资 / 4 加分 / 3 劝退） | 800px | 801px |
| 极简版（3 职责 / 3 要求，其余全关） | 248px | 248px |

阈值：溢出 > 120px 阻断渲染，0–120px 提示目视确认，余量 > 400px 提示留白过大。

## 复现校准

```bash
python3 scripts/render_recruit.py --template legacy-dune
# 然后用 chrome --dump-dom + 注入的 getBoundingClientRect 脚本取回真实高度
```

## 为什么新模板不再用

三套新模板的字号、间距、容器形态各不相同，等于要校准三遍；
而且换字体就失效。浏览器实测 + `--fit` 等比压缩把这三遍校准都省掉了，
还顺手支持了画布长高（内容多时不必删条目）。

`estimate()` 与 `validate.check_overflow()` 保留在代码里，只在
`autolayout=false` 的模板上生效。
