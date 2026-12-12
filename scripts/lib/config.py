"""配置加载与 HTML 区块构建（招聘海报版）。

配置查找顺序（brand.json）：
  1. 环境变量 BRAND_CONFIG
  2. ~/.workbuddy/brand-cards/brand.json   ← 与 brand-daily-card 共用
  3. <skill>/config/brand.json
  4. <skill>/config/brand.example.json     ← 兜底示例

行业与主题包固定在 skill 内：config/industries/*.json、config/themes/*.json
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = ROOT / "config"
SHARED_BRAND_PATH = Path.home() / ".workbuddy" / "brand-cards" / "brand.json"

# 海报配色键（主题 poster 段的全部可用键）——仅 legacy-dune 模板使用
POSTER_KEYS = [
    "brand_deep", "brand", "brand_light", "brand_soft", "brand_bg",
    "paper", "ink", "ink_2", "muted", "line_rgb", "brand_line_rgb",
    "gold", "gold_soft", "warn", "warn_bg",
]

# 新模板的语义色键（三套模板共用同一套键名，取值各自不同）
TOKEN_KEYS = [
    "paper", "surface", "ink", "ink_2", "muted", "line",
    "accent", "accent_soft", "bonus", "bonus_soft", "warn", "warn_soft",
]

TEMPLATE_DIR = CONFIG_DIR / "templates"
ASSET_TEMPLATE_DIR = ROOT / "assets" / "templates"


# ---------------------------------------------------------------- 读取

def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def find_brand_config() -> Path | None:
    """按优先级查找品牌配置文件。"""
    env = os.environ.get("BRAND_CONFIG")
    if env and Path(env).exists():
        return Path(env)
    for p in (SHARED_BRAND_PATH, CONFIG_DIR / "brand.json", CONFIG_DIR / "brand.example.json"):
        if p.exists():
            return p
    return None


def load_brand_doc() -> tuple[dict, Path | None]:
    """返回 (完整配置文档, 配置文件路径)。"""
    path = find_brand_config()
    if not path:
        return {}, None
    return _read_json(path), path


def load_brand() -> tuple[dict, Path | None]:
    """返回 (brand 段, 配置文件路径)。"""
    doc, path = load_brand_doc()
    return doc.get("brand", {}), path


def load_tagline() -> dict:
    """返回 tagline 段（含 current / style_rules / history）。"""
    doc, _ = load_brand_doc()
    return doc.get("tagline", {})


def brand_industry_id() -> str | None:
    """brand.json 顶层 industry 字段（可选）。"""
    doc, _ = load_brand_doc()
    return doc.get("industry") or None


def list_industries() -> list[str]:
    return sorted(p.stem for p in (CONFIG_DIR / "industries").glob("*.json"))


def list_themes() -> list[str]:
    return sorted(p.stem for p in (CONFIG_DIR / "themes").glob("*.json"))


def load_industry(industry_id: str) -> dict:
    p = CONFIG_DIR / "industries" / f"{industry_id}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"行业包不存在: {industry_id}\n可用: {', '.join(list_industries())}"
        )
    return _read_json(p)


def load_theme(theme_id: str) -> dict:
    p = CONFIG_DIR / "themes" / f"{theme_id}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"主题不存在: {theme_id}\n可用: {', '.join(list_themes())}"
        )
    return _read_json(p)


def resolve_theme(brand: dict, industry: dict, job: dict) -> str:
    """主题优先级：单个 job > 品牌显式设置 > 行业默认 > dune"""
    for candidate in (
        job.get("theme"),
        brand.get("theme"),
        industry.get("default_theme"),
        "dune",
    ):
        if candidate and (CONFIG_DIR / "themes" / f"{candidate}.json").exists():
            return candidate
    return "dune"


# ---------------------------------------------------------------- 模板（三套独立模板）

def list_templates() -> list[str]:
    return sorted(p.stem for p in TEMPLATE_DIR.glob("*.json"))


def load_template(template_id: str) -> dict:
    p = TEMPLATE_DIR / f"{template_id}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"模板不存在: {template_id}\n可用: {', '.join(list_templates())}"
        )
    return _read_json(p)


def template_path(tpl: dict) -> Path:
    return ROOT / tpl.get("file", f"assets/templates/{tpl.get('id')}.html")


def resolve_template(brand: dict, industry: dict, job: dict) -> str:
    """模板优先级：单个 job > 品牌显式设置 > 行业默认 > claude

    兼容旧配置：brand.theme / job.theme 若指向 themes/*.json（dune/steel/clinical），
    一律回落到 legacy-dune 模板，避免旧配置直接把新模板体系带崩。
    """
    for candidate in (
        job.get("template"),
        brand.get("template"),
        industry.get("default_template"),
    ):
        if candidate and (TEMPLATE_DIR / f"{candidate}.json").exists():
            return candidate
    # 旧字段回落
    for candidate in (job.get("theme"), brand.get("theme"), industry.get("default_theme")):
        if candidate and (CONFIG_DIR / "themes" / f"{candidate}.json").exists():
            return "legacy-dune"
    return "claude"


def template_placeholders(tpl: dict, brand: dict) -> dict:
    """模板 tokens → {{T_*}} 占位符；brand.template_colors 可覆盖部分键。"""
    tokens = dict(tpl.get("tokens", {}))
    override = brand.get("template_colors") or {}
    for k, v in override.items():
        if k in TOKEN_KEYS and str(v).strip():
            tokens[k] = str(v).strip()

    missing = [k for k in TOKEN_KEYS if not tokens.get(k)]
    if missing:
        raise ValueError(f"模板 {tpl.get('id')} 的 tokens 缺少键: {', '.join(missing)}")

    return {f"T_{k.upper()}": tokens[k] for k in TOKEN_KEYS}


# ---------------------------------------------------------------- 转换

def hex_to_rgb(hex_color: str) -> str:
    """#1f1a14 -> '31,26,20'"""
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)}"


def poster_placeholders(theme: dict, brand: dict) -> dict:
    """主题 poster 段 → 模板占位符；brand.poster_colors 可按需覆盖部分键。"""
    colors = dict(theme.get("poster", {}))
    override = brand.get("poster_colors") or {}
    for k, v in override.items():
        if k in POSTER_KEYS and str(v).strip():
            colors[k] = str(v).strip()

    missing = [k for k in POSTER_KEYS if not colors.get(k)]
    if missing:
        raise ValueError(
            f"主题 {theme.get('id')} 的 poster 段缺少键: {', '.join(missing)}"
        )

    return {f"P_{k.upper()}": colors[k] for k in POSTER_KEYS}


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _resolve_asset(path: str) -> str:
    """把配置里的相对路径转成绝对路径。

    共享配置意味着同一份 brand.json 被两个 skill 读，所以按顺序尝试：
      1. 绝对路径
      2. <skill>/<path>
      3. ~/.workbuddy/brand-cards/<path>   ← 共享目录，适合放 logo / 二维码
    都不存在时返回 <skill>/<path>，让浏览器报出可读的错误。
    """
    if not path:
        return ""
    p = Path(path)
    if p.is_absolute():
        return str(p)
    for base in (ROOT, SHARED_BRAND_PATH.parent):
        cand = (base / p).resolve()
        if cand.exists():
            return str(cand)
    return str((ROOT / p).resolve())


# ---------------------------------------------------------------- logo
#
# 最简实现：模板给 logo 留一个固定槽位，CSS 只管三件事——
#   1. 最大尺寸（max-width / max-height），不放大
#   2. 不拉伸、不裁切：width/height 留 auto，由浏览器按原图比例算
#   3. 与文字对齐：.brand 用 flex + align-items:center，logo 与文字块垂直居中
#
# 不读图片尺寸、不判断形状、不加圆角、不做 object-fit:cover。
# 任何比例的 logo（方 / 圆 / 横版 / 竖版）都原样等比缩放显示。

LOGO_DEFAULT_MAX_WIDTH = 200   # 横版 logo 的默认限宽（px）


def build_logo_block(brand: dict) -> str:
    """三种模式：image / monogram / text。

    image 模式只输出一个 <img class="brand-logo">，尺寸与对齐全部交给模板 CSS。
    需要突破模板默认槽位时，用 logo.max_width / logo.max_height 覆盖。
    """
    logo = brand.get("logo", {}) or {}
    mode = logo.get("mode", "monogram")
    alt = _esc(brand.get("name_zh", ""))

    if mode == "image":
        path = logo.get("path", "")
        if not path:
            raise ValueError("logo.mode=image 时必须填写 logo.path")
        decls = []
        if logo.get("max_width"):
            decls.append(f"max-width:{int(logo['max_width'])}px")
        if logo.get("max_height"):
            decls.append(f"max-height:{int(logo['max_height'])}px")
        style = f' style="{";".join(decls)}"' if decls else ""
        return f'<img class="brand-logo" src="{_esc(_resolve_asset(path))}" alt="{alt}"{style}>'

    if mode == "monogram":
        ch = _esc(logo.get("monogram") or (brand.get("name_zh", "") or "·")[:1])
        return f'<span class="brand-monogram">{ch}</span>'

    return ""


def logo_report(brand: dict) -> list[str]:
    """给 CLI 打印的人话说明（init.py --show / 渲染前提示用）。"""
    logo = brand.get("logo", {}) or {}
    mode = logo.get("mode", "monogram")

    if mode == "text":
        return ["logo  纯文字，不显示徽章"]
    if mode == "monogram":
        ch = logo.get("monogram") or (brand.get("name_zh", "") or "·")[:1]
        return [f"logo  首字徽章「{ch}」"]

    path = logo.get("path", "")
    if not path:
        return ["⚠ logo  mode=image 但未填 path"]
    resolved = _resolve_asset(path)
    if not Path(resolved).exists():
        return [f"⚠ logo  文件不存在: {resolved}",
                "        检查 logo.path，或把图片放到 ~/.workbuddy/brand-cards/"]
    return [f"logo  图片 {Path(resolved).name}（等比缩放，不裁切）"]


def build_cta_block(brand: dict) -> str:
    """右下角行动号召：二维码可选，无二维码时只显示文本联系方式。"""
    contact = brand.get("contact", {}) or {}
    qr = contact.get("qr", {}) or {}
    items = contact.get("items", []) or []
    cta_text = (contact.get("cta_text") or "").strip()
    cta_sub = [str(s).strip() for s in (contact.get("cta_sub") or []) if str(s).strip()]

    parts = ['<div class="footer-cta">']

    if qr.get("enabled"):
        path = qr.get("path", "")
        if not path:
            raise ValueError("contact.qr.enabled=true 时必须填写 contact.qr.path")
        parts.append(
            f'<div class="cta-qr"><img src="{_esc(_resolve_asset(path))}" alt="二维码"></div>'
        )

    inner = []
    if cta_text:
        inner.append(f'<p class="cta-text">{_esc(cta_text)}</p>')
    if cta_sub:
        inner.append(f'<p class="cta-sub">{_esc("<br>".join(cta_sub))}</p>')
    # cta_sub 里的 <br> 需要还原成真实换行标签（上面做了转义，这里换回来）
    if cta_sub:
        inner[-1] = inner[-1].replace("&lt;br&gt;", "<br>")

    contact_lines = []
    for item in items:
        label = (item.get("label") or "").strip()
        value = (item.get("value") or "").strip()
        if not value:
            continue
        text = f"{label} {value}" if label else value
        contact_lines.append(f'<span class="id">{_esc(text)}</span>')
    if contact_lines:
        inner.append(f'<div class="cta-contact">{" · ".join(contact_lines)}</div>')

    if inner:
        parts.append(f'<div class="cta-text-block">{"".join(inner)}</div>')

    parts.append("</div>")

    # 二维码、行动号召、联系方式全空 → 不渲染整个区块
    if len(parts) <= 2:
        return ""
    return "".join(parts)


def footer_slogan(brand: dict) -> str:
    """底部第二行：slogan > sub，可拼接署名。"""
    slogan = (brand.get("slogan") or "").strip() or (brand.get("sub") or "").strip()
    signature = (brand.get("signature") or "").strip()
    if slogan and signature:
        return f"{slogan} · {signature}"
    return slogan or signature
