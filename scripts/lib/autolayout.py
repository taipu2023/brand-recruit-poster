"""自动排版：让浏览器排版，脚本只做「测量 → 缩放 → 定高」。

为什么不再做像素估算：
  旧方案用 jobmodel.estimate() 按固定常量估算每个区块高度，误差来自
  字体行高、grid gap、换行位置——换一套模板就全部失效，必须重新实测校准。
  现在改成让 Chrome 真正排一遍，再把结果读回来：

    1. 以 --fit=1 渲染，测出内容自然高度
    2. 低于目标高度 → 不压缩，min-height 把版面撑满，底部贴底
    3. 高于目标高度 → 二分搜索最大的 --fit，使内容刚好装进目标高度
    4. 压到 min_fit 仍装不下 → 不裁切，让画布长高（Canva 式 magic resize）

模板里所有字号与纵向间距都写成 calc(N * var(--u))，--u = 1px × --fit，
所以 --fit 是整页等比压缩的唯一旋钮。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import chrome as chrome_lib

MEASURE_JS = """
<script>
window.addEventListener('load', () => {
  setTimeout(() => {
    const poster = document.querySelector('.poster');
    const content = document.querySelector('.content');
    if (!poster || !content) return;
    const pm = poster.style.minHeight, cm = content.style.minHeight;
    poster.style.minHeight = '0px'; content.style.minHeight = '0px';
    const natural = Math.ceil(content.getBoundingClientRect().height);
    poster.style.minHeight = pm; content.style.minHeight = cm;
    const out = {
      natural: natural,
      poster: Math.ceil(poster.getBoundingClientRect().height),
      scroll: Math.ceil(document.documentElement.scrollHeight),
      fit: getComputedStyle(document.documentElement).getPropertyValue('--fit').trim()
    };
    const pre = document.createElement('pre');
    pre.id = '__MEASURE__';
    pre.textContent = JSON.stringify(out);
    document.body.appendChild(pre);
  }, 900);
});
</script>
"""

_MEASURE_RE = re.compile(r'<pre id="__MEASURE__">(.*?)</pre>', re.S)


def measure(html_path: Path, size: str = "1080,1440") -> dict:
    """跑一次页面，返回实测高度。失败返回空 dict。

    测量脚本是临时注入的，测完即弃——写进 html_path 的永远是干净 HTML。
    """
    html = html_path.read_text(encoding="utf-8")
    probe = html_path.with_suffix(".probe.html")
    probe.write_text(chrome_lib.inject_script(html, MEASURE_JS), encoding="utf-8")
    try:
        dom = chrome_lib.dump_dom(probe, size=size)
    finally:
        probe.unlink(missing_ok=True)
    m = _MEASURE_RE.search(dom)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return {}


def autofit(build_html, html_path: Path, target_h: int = 1440,
            max_h: int = 1920, min_fit: float = 0.88, precision: float = 0.01,
            max_rounds: int = 6) -> dict:
    """自动排版主流程。

    策略（Canva 式：内容决定尺寸，不为凑比例而牺牲字号）：
      1. 内容 ≤ 目标高度        → 不压缩，min-height 撑满，底部贴底
      2. 目标 < 内容 ≤ 最大高度  → 不压缩，画布长高（保持 3:4 之外的比例）
      3. 内容 > 最大高度        → 二分搜索最大的 --fit 把它压进最大高度
      4. 压到 min_fit 仍超       → 画布继续长高，绝不裁切

    build_html: callable(fit: float) -> str   给定压缩系数返回完整 HTML
    """
    html_path.parent.mkdir(parents=True, exist_ok=True)

    def run(fit: float) -> dict:
        html_path.write_text(build_html(fit), encoding="utf-8")
        return measure(html_path)

    rounds = 0
    m = run(1.0)
    rounds += 1
    if not m:
        return {"fit": 1.0, "height": target_h, "natural": 0, "rounds": rounds,
                "grew": False, "ok": False, "message": "测量失败（Chrome 未返回数据）"}

    natural = m["natural"]
    if natural <= target_h:
        return {"fit": 1.0, "height": target_h, "natural": natural, "rounds": rounds,
                "grew": False, "ok": True, "message": "内容未超载，不压缩"}

    if natural <= max_h:
        return {"fit": 1.0, "height": natural, "natural": natural, "rounds": rounds,
                "grew": True, "ok": True,
                "message": f"内容 {natural}px 超过 {target_h}px，画布长高（不压缩字号）"}

    lo, hi, best = min_fit, 1.0, None
    while hi - lo > precision and rounds < max_rounds:
        mid = round((lo + hi) / 2, 3)
        m = run(mid)
        rounds += 1
        if not m:
            break
        if m["natural"] <= max_h:
            best = (mid, m)
            lo = mid
        else:
            hi = mid

    if best:
        fit, m = best
        html_path.write_text(build_html(fit), encoding="utf-8")
        return {"fit": fit, "height": max_h, "natural": m["natural"], "rounds": rounds,
                "grew": False, "ok": True,
                "message": f"内容超 {max_h}px，等比压缩到 {fit:.2f} 后装入"}

    m = run(min_fit)
    rounds += 1
    height = max(max_h, m.get("natural", max_h)) if m else max_h
    return {"fit": min_fit, "height": height, "natural": m.get("natural", 0), "rounds": rounds,
            "grew": True, "ok": True,
            "message": f"压到下限 {min_fit:.2f} 仍超 {max_h}px，画布长高到 {height}px（建议删减条目）"}
