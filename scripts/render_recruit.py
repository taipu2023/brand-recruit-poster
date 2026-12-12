#!/usr/bin/env python3
"""企业招聘海报 · 渲染脚本

读取 content/jobs.json + config/ + assets/templates/<模板>.html，
经自动排版后输出 HTML + PNG + SVG。

用法:
  python3 scripts/render_recruit.py                       # 渲染全部（默认模板）
  python3 scripts/render_recruit.py job-pv-mounting       # 渲染指定 ID
  python3 scripts/render_recruit.py --template hbr        # 指定模板
  python3 scripts/render_recruit.py --check-only          # 仅校验不渲染
  python3 scripts/render_recruit.py --industry medical    # 临时切行业
  python3 scripts/render_recruit.py --output /some/dir    # 指定输出目录
  python3 scripts/render_recruit.py --jobs content/jobs.local.json
  python3 scripts/render_recruit.py --no-svg              # 不导出 SVG
  python3 scripts/render_recruit.py --list                # 列出模板 / 行业

退出码: 0 = 成功；1 = 有 error 级问题（未渲染）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import autolayout
from lib import chrome as chrome_lib
from lib import config as cfg
from lib import jobmodel as jm
from lib import renderers
from lib import svg_export
from lib import validate as val

ROOT = cfg.ROOT
JOBS = ROOT / "content" / "jobs.json"
DEFAULT_OUTPUT = ROOT / "output"
POSTER_W = 1080


def render_poster(template: str, data: dict) -> str:
    """只替换显式的大写占位符键。"""
    html = template
    for key, value in data.items():
        if key.isupper() and isinstance(value, str):
            html = html.replace("{{" + key + "}}", value)
    return html


def build_placeholders(job: dict, brand: dict, tagline: str, tpl: dict) -> dict:
    if tpl.get("renderer") == "legacy":
        theme = cfg.load_theme(cfg.resolve_theme(brand, {}, job))
        return renderers.render_legacy(job, brand, tagline, tpl, theme)
    fn = renderers.RENDERERS.get(tpl.get("id"))
    if not fn:
        raise ValueError(f"模板 {tpl.get('id')} 没有对应的渲染器")
    return fn(job, brand, tagline, tpl)


def _arg(args: list, name: str, default=None):
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return default


def _flag(args: list, name: str) -> bool:
    return name in args


def main() -> int:
    args = sys.argv[1:]

    if _flag(args, "--list"):
        print("可用模板（独立结构，非配色变体）:")
        for t in cfg.list_templates():
            tpl = cfg.load_template(t)
            auto = "自动排版 + SVG" if tpl.get("autolayout", True) else "固定画布（旧版）"
            print(f"  {t:14} {tpl.get('name', '')} — {auto}")
            print(f"  {'':14} {tpl.get('description', '')[:60]}")
        print("\n可用行业包:")
        for i in cfg.list_industries():
            ind = cfg.load_industry(i)
            print(f"  {i:14} {ind.get('name', '')} — {ind.get('description', '')[:50]}")
        return 0

    jobs_path = Path(_arg(args, "--jobs") or JOBS)
    if not jobs_path.exists():
        print(f"✖ 岗位数据不存在: {jobs_path}")
        print("  可复制 content/jobs.template.json 为 content/jobs.json 后编辑")
        return 1

    brand, brand_path = cfg.load_brand()
    tagline_cfg = cfg.load_tagline()
    tagline = (tagline_cfg.get("current") or "").strip()
    style_rules = tagline_cfg.get("style_rules", []) or []

    data = json.loads(jobs_path.read_text(encoding="utf-8"))
    jobs = data.get("jobs", [])
    if not jobs:
        print(f"✖ {jobs_path.name} 里没有 jobs 条目")
        return 1

    industry_id = (
        _arg(args, "--industry")
        or data.get("_meta", {}).get("industry")
        or cfg.brand_industry_id()
        or "general"
    )
    try:
        industry = cfg.load_industry(industry_id)
    except FileNotFoundError as ex:
        print(f"✖ {ex}")
        return 1

    has_qr = bool((brand.get("contact", {}) or {}).get("qr", {}).get("enabled"))
    output_dir = Path(_arg(args, "--output") or DEFAULT_OUTPUT)
    forced_tpl = _arg(args, "--template")

    print("配置:")
    print(f"  品牌   {brand.get('display', '(未设置)')}  ← {brand_path}")
    print(f"  行业   {industry.get('name', industry_id)}")
    print(f"  宣传语 {tagline or '(未设置)'}")
    print(f"  二维码 {'启用' if has_qr else '未启用（文本联系方式）'}")
    for line in cfg.logo_report(brand):
        print(f"  {line}")
    print(f"  输出   {output_dir}")
    print()

    # 旧模板走像素估算；新模板由自动排版兜底，不再估算
    any_legacy = any(
        (cfg.load_template(forced_tpl or cfg.resolve_template(brand, industry, j)).get("autolayout", True) is False)
        for j in jobs
    )
    issues = val.validate_all(jobs, industry, tagline, style_rules, brand, has_qr,
                              autolayout=not any_legacy)
    errors, warnings = val.split(issues)

    print("校验:")
    for i in errors:
        print(i)
    for i in warnings:
        print(i)
    if not issues:
        print("  无问题 ✓")
    print(f"  → {len(errors)} 个阻断项，{len(warnings)} 个提示项")
    print()

    if _flag(args, "--check-only"):
        return 1 if errors else 0
    if errors:
        print("✖ 存在阻断项，未渲染。修复后重试。")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)

    target_ids = [a for a in args if not a.startswith("-")]
    for flag in ("--industry", "--output", "--jobs", "--template", "--height"):
        if flag in args:
            i = args.index(flag)
            if i + 1 < len(args) and args[i + 1] in target_ids:
                target_ids.remove(args[i + 1])
    target_ids = target_ids or [j.get("id") for j in jobs]

    rendered = 0
    for job in jobs:
        jid = job.get("id")
        if jid not in target_ids:
            continue

        tpl_id = forced_tpl or cfg.resolve_template(brand, industry, job)
        try:
            tpl = cfg.load_template(tpl_id)
        except FileNotFoundError as ex:
            print(f"✖ {ex}")
            return 1
        tpl_file = cfg.template_path(tpl)
        if not tpl_file.exists():
            print(f"✖ 模板文件不存在: {tpl_file}")
            return 1
        template = tpl_file.read_text(encoding="utf-8")

        placeholders = build_placeholders(job, brand, tagline, tpl)
        target_h = int(_arg(args, "--height") or tpl.get("min_height", 1440))

        html_path = output_dir / f"{jid}.html"
        png_path = output_dir / f"{jid}.png"
        svg_path = output_dir / f"{jid}.svg"

        def build_html(fit: float, _p=placeholders, _t=template) -> str:
            data2 = dict(_p)
            data2["FIT"] = f"{fit:.3f}".rstrip("0").rstrip(".")
            return svg_export.inline_assets(render_poster(_t, data2))

        use_auto = tpl.get("autolayout", True)
        if use_auto:
            res = autolayout.autofit(build_html, html_path, target_h=target_h)
        else:
            html_path.write_text(build_html(1.0), encoding="utf-8")
            res = {"fit": 1.0, "height": target_h, "natural": 0, "rounds": 1,
                   "grew": False, "ok": True, "message": "固定画布模板，不做自动排版"}

        print(f"  ✔ HTML {html_path.name}  模板={tpl_id}")
        print(f"    排版 fit={res['fit']:.2f}  画布 1080×{res['height']}  "
              f"内容 {res['natural']}px  （{res['message']}）")
        if res.get("grew"):
            print("    ⚠ 画布已长高：内容偏多，建议删减条目或关闭可选区块")
        elif use_auto and res["natural"] and res["natural"] < target_h * 0.78:
            print(f"    ⚠ 内容偏少（{res['natural']}px / 画布 {target_h}px），中部会留白过大。"
                  f"可补充职责/要求条目，或开启加分项、请勿投递区块")

        if not _flag(args, "--no-png"):
            try:
                if chrome_lib.screenshot(html_path, png_path, size=f"{POSTER_W},{res['height']}"):
                    print(f"  ✔ PNG  {png_path.name} ({png_path.stat().st_size // 1024}KB)")
                else:
                    print(f"  ⚠ PNG 截图失败: {png_path.name}")
            except RuntimeError as ex:
                print(f"  ⚠ {ex}")

        if not _flag(args, "--no-svg"):
            if not tpl.get("svg_export", True):
                print("    · 该模板不支持 SVG 导出（使用伪元素装饰），已跳过")
            else:
                ok, msg = svg_export.export_svg(
                    html_path, svg_path, size=f"{POSTER_W},{res['height']}"
                )
                print(f"  {'✔' if ok else '⚠'} SVG  {msg}")

        rendered += 1

    print(f"\n完成，共渲染 {rendered} 张。输出目录: {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
