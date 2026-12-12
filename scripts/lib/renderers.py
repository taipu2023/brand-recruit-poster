"""三套模板各自的 HTML 区块构建器。

每套模板的结构不同，所以区块构建器也不同——这是「独立模板」与
「换配色」的本质区别：

  claude  面板（panel）+ 独立小面，主体是两张并排的圆角面
  notion  属性表 + Callout + 表格块，主体是「标题 + 块」的纵向堆叠
  hbr     栏线双栏 + 线规表格，主体是带竖栏线的两栏

三者共用 jobmodel 的数据归一化，但 DOM 结构、class 名、编号方式都不同。

约定：
  - 装饰元素一律用真实节点（<span class="mark">），不用 ::before 伪元素。
    原因：SVG 导出器只能遍历真实 DOM，伪元素会丢。
  - 只产出大写占位符键，由 render_recruit.render_poster 统一替换。
"""
from __future__ import annotations

from . import config as cfg
from . import jobmodel as jm

_esc = cfg._esc


# ---------------------------------------------------------------- 通用小件

def _strong(text: str, strong: str) -> str:
    """把 strong 子串包成 <strong>（只包第一处）。"""
    html = _esc(text)
    s = _esc(strong) if strong else ""
    if s and s in html:
        html = html.replace(s, f"<strong>{s}</strong>", 1)
    return html


def _title_html(job: dict) -> str:
    prefix = _esc(job.get("title_prefix", "") or "")
    hl = _esc(job.get("title_highlight", "") or "")
    suffix = _esc(job.get("title_suffix", "") or "")
    mid = f'<span class="highlight">{hl}</span>' if hl else ""
    return f"{prefix}{mid}{suffix}"


def _hook_inner(job: dict) -> str:
    segs = jm.hook_segments(job)
    if not segs:
        return ""
    out = []
    for i, seg in enumerate(segs):
        if i:
            out.append(" · ")
        out.append(f"<strong>{_esc(seg['text'])}</strong>" if seg["strong"] else _esc(seg["text"]))
    return "".join(out)


def _subtitle_block(job: dict) -> str:
    sub = str(job.get("subtitle_en", "") or "").strip()
    return f'<p class="job-subtitle">{_esc(sub)}</p>' if sub else ""


def _header_blocks(job: dict, brand: dict) -> dict:
    sub = (brand.get("sub") or "").strip()
    tag = str(job.get("header_tag", "") or "").strip()
    return {
        "LOGO_BLOCK": cfg.build_logo_block(brand),
        "BRAND_NAME": brand.get("display") or brand.get("name_zh", ""),
        "BRAND_SUB_BLOCK": f'<div class="brand-en">{_esc(sub)}</div>' if sub else "",
        "HEADER_TAG_BLOCK": f'<div class="header-tag">{_esc(tag)}</div>' if tag else "",
    }


def _footer_blocks(job: dict, brand: dict, tagline: str) -> dict:
    tag_text = (job.get("foot_tagline") or tagline or "").strip()
    slogan = cfg.footer_slogan(brand)
    return {
        "FOOT_TAGLINE_BLOCK": f'<div class="footer-tagline">{_esc(tag_text)}</div>' if tag_text else "",
        "FOOT_SLOGAN_BLOCK": f'<div class="footer-slogan">{_esc(slogan)}</div>' if slogan else "",
        "CTA_BLOCK": cfg.build_cta_block(brand),
    }


def _base(job: dict, brand: dict, tagline: str, tpl: dict) -> dict:
    """三套模板共用的占位符。"""
    e = {
        "PAGE_TITLE": f"{jm.title_text(job)} · {brand.get('display', '')}".strip(" ·"),
        "POSTER_ID": str(job.get("id", "") or ""),
        "POSTER_MIN_H": f"{tpl.get('min_height', 1440)}px",
        "FIT": "1",
    }
    e.update(cfg.template_placeholders(tpl, brand))
    e.update(_header_blocks(job, brand))
    e["JOB_TITLE_HTML"] = _title_html(job)
    e["JOB_SUBTITLE_BLOCK"] = _subtitle_block(job)
    e.update(_footer_blocks(job, brand, tagline))
    return e


def _section_numbers(job: dict) -> dict:
    """区块编号：按出现顺序 01 / 02 / 03，缺项不占号。"""
    nums, n = {}, 0
    if jm.norm_duties(job):
        n += 1
        nums["duties"] = n
    if jm.norm_reqs(job):
        n += 1
        nums["requirements"] = n
    if jm.norm_bonus(job)["enabled"]:
        n += 1
        nums["bonus"] = n
    return nums


# ================================================================ Claude 暖纸

def render_claude(job: dict, brand: dict, tagline: str, tpl: dict) -> dict:
    e = _base(job, brand, tagline, tpl)
    labels = jm.section_labels(job)
    nums = _section_numbers(job)

    # meta：一行小字，圆点分隔
    items = jm.meta_items(job)
    if items:
        parts = ['<div class="job-meta">']
        for i, text in enumerate(items):
            if i:
                parts.append('<span class="dot"></span>')
            parts.append(f"<span>{_esc(text)}</span>")
        parts.append("</div>")
        e["JOB_META_BLOCK"] = "".join(parts)
    else:
        e["JOB_META_BLOCK"] = ""

    hook = _hook_inner(job)
    e["JOB_HOOK_BLOCK"] = (
        f'<div class="job-hook"><span class="hook-dot"></span><div>{hook}</div></div>' if hook else ""
    )

    duties, reqs = jm.norm_duties(job), jm.norm_reqs(job)
    full = not (duties and reqs)

    def label(key: str) -> str:
        n = nums.get(key)
        num = f'<span class="num">{n:02d}</span>' if n else ""
        return f'<div class="section-label">{num}<span>{_esc(labels[key])}</span></div>'

    body = ['<div class="body">']
    if duties:
        lis = []
        for d in duties:
            key = f'<span class="duty-key">{_esc(d["key"])}</span>' if d["key"] else ""
            desc = f'<span class="duty-desc">{_esc(d["desc"])}</span>' if d["desc"] else ""
            lis.append(f"<li>{key}{desc}</li>")
        cls = ' class="panel col-full"' if full else ' class="panel"'
        body.append(f'<div{cls}>{label("duties")}<ul class="duty-list">{"".join(lis)}</ul></div>')
    if reqs:
        lis = [
            f'<li><span class="req-num">{i}</span><span>{_strong(r["text"], r["strong"])}</span></li>'
            for i, r in enumerate(reqs, 1)
        ]
        cls = ' class="panel col-full"' if full else ' class="panel"'
        body.append(f'<div{cls}>{label("requirements")}<ul class="req-list">{"".join(lis)}</ul></div>')
    body.append("</div>")

    salary = jm.norm_salary(job)
    if salary["enabled"]:
        cells = []
        for it in salary["items"]:
            unit = f'<span class="unit">{_esc(it["unit"])}</span>' if it["unit"] else ""
            detail = f'<div class="salary-detail">{_esc(it["detail"])}</div>' if it["detail"] else ""
            cells.append(
                f'<div class="salary-item">'
                f'<div class="salary-label">{_esc(it["label"])}</div>'
                f'<div class="salary-value">{_esc(it["value"])}{unit}</div>{detail}</div>'
            )
        head = f'<div class="col-full">{label("salary")}</div>' if labels["salary"] else ""
        body.append(
            f'{head}<div class="salary-block" style="grid-template-columns:repeat({len(cells)},1fr)">'
            f'{"".join(cells)}</div>'
        )

    bonus = jm.norm_bonus(job)
    if bonus["enabled"]:
        lis = [f'<li><span class="mark">✦</span><span>{_strong(i["text"], i["strong"])}</span></li>'
               for i in bonus["items"]]
        body.append(f'<div class="bonus-block">{label("bonus")}'
                    f'<ul class="bonus-grid">{"".join(lis)}</ul></div>')

    warn = jm.norm_warn(job)
    if warn["enabled"]:
        lis = [f'<li><span class="mark">✕</span><span>{_strong(i["text"], i["strong"])}</span></li>'
               for i in warn["items"]]
        body.append(f'<div class="warn-block"><div class="warn-label">{_esc(labels["warn"])}</div>'
                    f'<ul class="warn-list">{"".join(lis)}</ul></div>')

    e["BODY_BLOCK"] = "".join(body)
    return e


# ================================================================ Notion 极简块

def render_notion(job: dict, brand: dict, tagline: str, tpl: dict) -> dict:
    e = _base(job, brand, tagline, tpl)
    labels = jm.section_labels(job)
    nums = _section_numbers(job)

    # meta → 数据库属性表：「中文 | English」拆成 属性名 + 标签值
    items = jm.meta_items(job)
    if items:
        rows = []
        for text in items:
            if " · " in text:
                k, v = text.split(" · ", 1)
                rows.append(
                    f'<div class="prop-row"><div class="prop-key">{_esc(k.strip())}</div>'
                    f'<div class="prop-val"><span class="prop-chip">{_esc(v.strip())}</span></div></div>'
                )
            else:
                rows.append(
                    f'<div class="prop-row"><div class="prop-key">标签</div>'
                    f'<div class="prop-val"><span class="prop-chip">{_esc(text)}</span></div></div>'
                )
        e["JOB_META_BLOCK"] = f'<div class="job-meta">{"".join(rows)}</div>'
    else:
        e["JOB_META_BLOCK"] = ""

    hook = _hook_inner(job)
    e["JOB_HOOK_BLOCK"] = (
        f'<div class="job-hook"><span class="icon">→</span><div>{hook}</div></div>' if hook else ""
    )

    def label(key: str) -> str:
        n = nums.get(key)
        num = f'<span class="num">{n:02d}</span>' if n else ""
        return f'<div class="section-label">{num}<span>{_esc(labels[key])}</span></div>'

    duties, reqs = jm.norm_duties(job), jm.norm_reqs(job)
    body = ['<div class="body">']

    cols = []
    if duties:
        lis = [
            f'<li><span class="mark">•</span><span>'
            f'{f"""<span class="duty-key">{_esc(d["key"])}</span>""" if d["key"] else ""}'
            f'{_esc(d["desc"])}</span></li>'
            for d in duties
        ]
        cols.append(f'<div>{label("duties")}<ul class="duty-list">{"".join(lis)}</ul></div>')
    if reqs:
        lis = [
            f'<li><span class="req-num">{i}</span><span>{_strong(r["text"], r["strong"])}</span></li>'
            for i, r in enumerate(reqs, 1)
        ]
        cols.append(f'<div>{label("requirements")}<ul class="req-list">{"".join(lis)}</ul></div>')
    if cols:
        cls = ' class="cols"' if len(cols) == 2 else ""
        body.append(f'<div{cls}>{"".join(cols)}</div>')

    salary = jm.norm_salary(job)
    if salary["enabled"]:
        n = len(salary["items"])
        head = "".join(f'<div class="salary-cell head">{_esc(i["label"])}</div>' for i in salary["items"])
        vals = []
        for it in salary["items"]:
            unit = f'<span class="unit">{_esc(it["unit"])}</span>' if it["unit"] else ""
            detail = f'<div class="salary-detail">{_esc(it["detail"])}</div>' if it["detail"] else ""
            vals.append(f'<div class="salary-cell"><div class="salary-value">'
                        f'{_esc(it["value"])}{unit}</div>{detail}</div>')
        body.append(
            f'<div class="salary-block">'
            f'<div class="salary-row" style="grid-template-columns:repeat({n},1fr)">{head}</div>'
            f'<div class="salary-row" style="grid-template-columns:repeat({n},1fr)">{"".join(vals)}</div>'
            f'</div>'
        )

    bonus = jm.norm_bonus(job)
    if bonus["enabled"]:
        n = nums.get("bonus")
        num = f'<span class="num">{n:02d}</span>' if n else ""
        lis = [f'<li><span class="mark">✦</span><span>{_strong(i["text"], i["strong"])}</span></li>'
               for i in bonus["items"]]
        body.append(f'<div class="bonus-block"><div class="block-head">{num}'
                    f'<span>{_esc(labels["bonus"])}</span></div>'
                    f'<div class="block-body"><ul class="bonus-grid">{"".join(lis)}</ul></div></div>')

    warn = jm.norm_warn(job)
    if warn["enabled"]:
        lis = [f'<li><span class="mark">✕</span><span>{_strong(i["text"], i["strong"])}</span></li>'
               for i in warn["items"]]
        body.append(f'<div class="warn-block"><div class="block-head">'
                    f'<span>{_esc(labels["warn"])}</span></div>'
                    f'<div class="block-body"><ul class="warn-list">{"".join(lis)}</ul></div></div>')

    body.append("</div>")
    e["BODY_BLOCK"] = "".join(body)
    return e


# ================================================================ HBR 商业评论

def render_hbr(job: dict, brand: dict, tagline: str, tpl: dict) -> dict:
    e = _base(job, brand, tagline, tpl)
    labels = jm.section_labels(job)
    nums = _section_numbers(job)

    items = jm.meta_items(job)
    if items:
        parts = []
        for i, text in enumerate(items):
            if i:
                parts.append('<span class="sep">/</span>')
            parts.append(f"<span>{_esc(text)}</span>")
        e["JOB_META_BLOCK"] = f'<div class="job-meta">{"".join(parts)}</div>'
    else:
        e["JOB_META_BLOCK"] = ""

    hook = _hook_inner(job)
    e["JOB_HOOK_BLOCK"] = f'<div class="job-hook">{hook}</div>' if hook else ""

    def label(key: str) -> str:
        n = nums.get(key)
        num = f'<span class="num">{n:02d}</span>' if n else ""
        return f'<div class="section-label">{num}<span class="txt">{_esc(labels[key])}</span></div>'

    duties, reqs = jm.norm_duties(job), jm.norm_reqs(job)
    full = not (duties and reqs)

    body = ['<div class="body">']
    if duties:
        lis = []
        for d in duties:
            key = f'<span class="duty-key">{_esc(d["key"])}</span>' if d["key"] else ""
            desc = f'<span class="duty-desc">{_esc(d["desc"])}</span>' if d["desc"] else ""
            lis.append(f"<li>{key}{desc}</li>")
        cls = ' class="col col-full"' if full else ' class="col"'
        body.append(f'<div{cls}>{label("duties")}<ul class="duty-list">{"".join(lis)}</ul></div>')
    if reqs:
        lis = [
            f'<li><span class="req-num">{i}</span><span>{_strong(r["text"], r["strong"])}</span></li>'
            for i, r in enumerate(reqs, 1)
        ]
        cls = ' class="col col-full"' if full else ' class="col"'
        body.append(f'<div{cls}>{label("requirements")}<ul class="req-list">{"".join(lis)}</ul></div>')
    body.append("</div>")

    salary = jm.norm_salary(job)
    if salary["enabled"]:
        cells = []
        for it in salary["items"]:
            unit = f'<span class="unit">{_esc(it["unit"])}</span>' if it["unit"] else ""
            detail = f'<div class="salary-detail">{_esc(it["detail"])}</div>' if it["detail"] else ""
            cells.append(
                f'<div class="salary-item">'
                f'<div class="salary-label">{_esc(it["label"])}</div>'
                f'<div class="salary-value">{_esc(it["value"])}{unit}</div>{detail}</div>'
            )
        head = f'<div class="col-full">{label("salary")}</div>' if labels["salary"] else ""
        body.append(
            f'{head}<div class="salary-block" style="grid-template-columns:repeat({len(cells)},1fr)">'
            f'{"".join(cells)}</div>'
        )

    bonus = jm.norm_bonus(job)
    if bonus["enabled"]:
        lis = [f'<li><span class="mark">✦</span><span>{_strong(i["text"], i["strong"])}</span></li>'
               for i in bonus["items"]]
        body.append(f'<div class="bonus-block">{label("bonus")}'
                    f'<ul class="bonus-grid">{"".join(lis)}</ul></div>')

    warn = jm.norm_warn(job)
    if warn["enabled"]:
        lis = [f'<li><span class="mark">✕</span><span>{_strong(i["text"], i["strong"])}</span></li>'
               for i in warn["items"]]
        body.append(f'<div class="warn-block">{label("warn")}'
                    f'<ul class="warn-list">{"".join(lis)}</ul></div>')

    e["BODY_BLOCK"] = "".join(body)
    return e


RENDERERS = {
    "claude": render_claude,
    "notion": render_notion,
    "hbr": render_hbr,
}


# ================================================================ legacy-dune（旧版）

def render_legacy(job: dict, brand: dict, tagline: str, tpl: dict, theme: dict) -> dict:
    """旧版模板的区块构建器（class 名与 assets/templates/legacy-dune.html 对应）。

    保留原因：旧 brand.json 用 theme 字段指向 config/themes/*.json，
    兼容它才能保证历史海报可复现。新内容请用 claude / notion / hbr。
    """
    labels = jm.section_labels(job)
    e: dict[str, str] = {
        "PAGE_TITLE": f"{jm.title_text(job)} · {brand.get('display', '')}".strip(" ·"),
        "JOB_ID": str(job.get("id", "") or ""),
        "POSTER_ID": str(job.get("id", "") or ""),
    }
    e.update(cfg.poster_placeholders(theme, brand))
    e.update(_header_blocks(job, brand))

    items = jm.meta_items(job)
    if items:
        parts = ['<div class="job-meta">']
        for i, text in enumerate(items):
            if i:
                parts.append('<span class="dot"></span>')
            parts.append(f"<span>{_esc(text)}</span>")
        parts.append("</div>")
        e["JOB_META_BLOCK"] = "".join(parts)
    else:
        e["JOB_META_BLOCK"] = ""

    e["JOB_TITLE_HTML"] = _title_html(job)
    e["JOB_SUBTITLE_BLOCK"] = _subtitle_block(job)

    hook = _hook_inner(job)
    e["JOB_HOOK_BLOCK"] = f'<div class="job-hook">{hook}</div>' if hook else ""

    def label(num, text):
        n = f'<span class="num">{num:02d}</span>' if num is not None else ""
        return f'<div class="section-label">{n} {_esc(text)}</div>'

    duties, reqs = jm.norm_duties(job), jm.norm_reqs(job)
    full = not (duties and reqs)
    parts = ['<div class="body">']
    counter = 0
    if duties:
        counter += 1
        lis = []
        for d in duties:
            key = f'<span class="duty-key">{_esc(d["key"])}</span>' if d["key"] else ""
            desc = f'<span class="duty-desc">{_esc(d["desc"])}</span>' if d["desc"] else ""
            lis.append(f"<li>{key}{desc}</li>")
        cls = ' class="col-full"' if full else ""
        parts.append(f'<div{cls}>{label(counter, labels["duties"])}'
                     f'<ol class="duty-list">{"".join(lis)}</ol></div>')
    if reqs:
        counter += 1
        lis = [f"<li>{_strong(r['text'], r['strong'])}</li>" for r in reqs]
        cls = ' class="col-full"' if full else ""
        parts.append(f'<div{cls}>{label(counter, labels["requirements"])}'
                     f'<ol class="req-list">{"".join(lis)}</ol></div>')

    salary = jm.norm_salary(job)
    if salary["enabled"]:
        if labels["salary"]:
            parts.append(f'<div class="col-full">{label(None, labels["salary"])}</div>')
        cells = []
        for it in salary["items"]:
            unit = f'<span class="unit">{_esc(it["unit"])}</span>' if it["unit"] else ""
            detail = f'<div class="salary-detail">{_esc(it["detail"])}</div>' if it["detail"] else ""
            cells.append(f'<div class="salary-item"><div class="salary-label">{_esc(it["label"])}</div>'
                         f'<div class="salary-value">{_esc(it["value"])}{unit}</div>{detail}</div>')
        parts.append(f'<div class="salary-block" style="grid-template-columns:repeat({len(cells)},1fr)">'
                     f'{"".join(cells)}</div>')

    bonus = jm.norm_bonus(job)
    if bonus["enabled"]:
        counter += 1
        lis = [f"<li>{_strong(i['text'], i['strong'])}</li>" for i in bonus["items"]]
        parts.append(f'<div class="bonus-block">{label(counter, labels["bonus"])}'
                     f'<ul class="bonus-grid">{"".join(lis)}</ul></div>')

    warn = jm.norm_warn(job)
    if warn["enabled"]:
        lis = [f"<li>{_strong(i['text'], i['strong'])}</li>" for i in warn["items"]]
        parts.append(f'<div class="warn-block"><div class="warn-label">{_esc(labels["warn"])}</div>'
                     f'<ul class="warn-list">{"".join(lis)}</ul></div>')

    parts.append("</div>")
    e["BODY_BLOCK"] = "".join(parts)
    e.update(_footer_blocks(job, brand, tagline))
    return e
