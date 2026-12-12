"""岗位数据归一化 + 版面估算。

render_recruit.py 与 validate.py 共用这一层，保证「渲染用的数据」
和「校验用的数据」永远是同一份。

支持的写法（尽量宽容）：
  - 列表项可以直接写字符串，也可以写 {"text": "...", "strong": "..."}
  - 职责写 {"key": "关键词", "desc": "一行简述"}，也可只写字符串（无关键词）
  - 亮点三栏 / 加分项 / 请勿投递 都是「可开关区块」：enabled=false 或留空即不渲染
"""
from __future__ import annotations

import math

# ---------------------------------------------------------------- 版面常量
# 全部来自 assets/recruit-template.html，并用 Chrome headless 实测校准
# （见 references/layout-measurement.md）。改模板或换字体时这里要重新校准。
POSTER_H = 1440
PAD_TOP = 60
PAD_BOTTOM = 52
HEADER_H = 73          # 48 logo + 24 padding-bottom + 1 border
BODY_PAD_TOP = 4       # .body 的 padding-top

TITLE_UNITS_PER_LINE = 12     # 72px 衬线，928px 可用宽
TITLE_LINE_H = 76             # 72 * 1.06
SUBTITLE_UNITS_PER_LINE = 68  # 27px 斜体
SUBTITLE_LINE_H = 36          # 27 * 1.35
HOOK_UNITS_PER_LINE = 44      # 20px，扣掉 padding 与 border 后约 881px
HOOK_LINE_H = 31              # 20 * 1.55
HOOK_CHROME = 32              # padding 14*2 + border 3 + margin 4

DUTY_DESC_UNITS_PER_LINE = 26  # 17px，444px 栏宽
REQ_UNITS_PER_LINE = 24        # 17px，扣掉 26px 编号缩进
LINE_H_17 = 26.4               # 17 * 1.55（实测 26）
DUTY_KEY_H = 31                # 19px 衬线行高 + 2 margin（实测 58 - 26.4）
DUTY_GAP = 16
REQ_GAP = 14
LABEL_H = 40                   # section-label 实测 24 + margin-bottom 16

SALARY_H = 131                 # 实测：item 81 + padding 48 + border 2
BONUS_CHROME = 82              # 实测：padding 40 + border 2 + label 24 + margin 12 + 余量
BONUS_LINE_H = 23              # 实测 23
BONUS_GAP = 8
WARN_CHROME = 58               # 实测：padding 32 + label 16 + margin 8 + border 2
WARN_LINE_H = 21               # 实测 21
WARN_GAP = 6
ROW_GAP = 40                   # .body 的 grid gap —— 行与列都是 40px，容易漏算
BLOCK_MARGIN = 4               # 每个可选区块的 margin-top

QR_H = 154                     # 144 + padding 4*2 + border 2
CTA_TEXT_H = 29                # 22 * 1.3
CTA_SUB_LINE_H = 21            # 15 * 1.4
CTA_CONTACT_H = 18             # 12px 等宽
CTA_GAP = 6                    # .cta-text-block 的 flex gap
TAGLINE_H = 27                 # 19 * 1.4
SLOGAN_H = 20                  # 14 * 1.4
FOOTER_LEFT_GAP = 6
FOOTER_PAD = 25                # padding-top 24 + border 1


# ---------------------------------------------------------------- 文本工具

def units(text: str) -> float:
    """宽度感知的字数：中日韩字符算 1，ASCII 算 0.55。

    纯字符数会低估英文副标题的实际占宽，所以按字宽折算。
    """
    total = 0.0
    for ch in str(text):
        total += 1.0 if ord(ch) > 0x2E80 else 0.55
    return round(total, 2)


def visible_len(text: str) -> int:
    """去空白后的字符数（用于「字数」口径的规则）。"""
    return len("".join(str(text).split()))


def as_text(item) -> str:
    if isinstance(item, dict):
        return str(item.get("text", "") or "").strip()
    return str(item or "").strip()


def item_strong(item) -> str:
    if isinstance(item, dict):
        return str(item.get("strong", "") or "").strip()
    return ""


# ---------------------------------------------------------------- 归一化

def title_text(job: dict) -> str:
    return (
        str(job.get("title_prefix", "") or "")
        + str(job.get("title_highlight", "") or "")
        + str(job.get("title_suffix", "") or "")
    )


def meta_items(job: dict) -> list[str]:
    return [str(m).strip() for m in (job.get("meta") or []) if str(m).strip()]


def hook_segments(job: dict) -> list[dict]:
    """hook 支持字符串或分段数组 [{"text": "...", "strong": true}]。"""
    hook = job.get("hook")
    if not hook:
        return []
    if isinstance(hook, str):
        return [{"text": hook.strip(), "strong": False}] if hook.strip() else []
    out = []
    for seg in hook:
        if isinstance(seg, dict):
            text = str(seg.get("text", "") or "").strip()
            if text:
                out.append({"text": text, "strong": bool(seg.get("strong"))})
        else:
            text = str(seg or "").strip()
            if text:
                out.append({"text": text, "strong": False})
    return out


def hook_text(job: dict) -> str:
    return " · ".join(s["text"] for s in hook_segments(job))


def norm_duties(job: dict) -> list[dict]:
    out = []
    for item in job.get("duties") or []:
        if isinstance(item, dict):
            key = str(item.get("key", "") or "").strip()
            desc = str(item.get("desc", "") or "").strip()
            if key or desc:
                out.append({"key": key, "desc": desc})
        else:
            text = str(item or "").strip()
            if text:
                out.append({"key": "", "desc": text})
    return out


def norm_reqs(job: dict) -> list[dict]:
    out = []
    for item in job.get("requirements") or []:
        text = as_text(item)
        if text:
            out.append({"text": text, "strong": item_strong(item)})
    return out


def _block(job: dict, name: str) -> dict:
    blk = job.get(name) or {}
    if isinstance(blk, list):          # 直接给数组 = 默认开启
        return {"enabled": True, "items": blk, "label": ""}
    if not isinstance(blk, dict):
        return {"enabled": False, "items": [], "label": ""}
    items = blk.get("items") or []
    enabled = blk.get("enabled")
    if enabled is None:
        enabled = bool(items)
    return {
        "enabled": bool(enabled),
        "items": items if enabled else [],
        "label": str(blk.get("label", "") or "").strip(),
    }


def norm_salary(job: dict) -> dict:
    blk = _block(job, "salary")
    items = []
    for it in blk["items"]:
        if not isinstance(it, dict):
            continue
        value = str(it.get("value", "") or "").strip()
        if not value:
            continue
        items.append({
            "label": str(it.get("label", "") or "").strip(),
            "value": value,
            "unit": str(it.get("unit", "") or "").strip(),
            "detail": str(it.get("detail", "") or "").strip(),
        })
    blk["items"] = items
    blk["enabled"] = blk["enabled"] and bool(items)
    return blk


def norm_bonus(job: dict) -> dict:
    blk = _block(job, "bonus")
    blk["items"] = [{"text": as_text(i), "strong": item_strong(i)}
                    for i in blk["items"] if as_text(i)]
    blk["enabled"] = blk["enabled"] and bool(blk["items"])
    return blk


def norm_warn(job: dict) -> dict:
    blk = _block(job, "warn")
    blk["items"] = [{"text": as_text(i), "strong": item_strong(i)}
                    for i in blk["items"] if as_text(i)]
    blk["enabled"] = blk["enabled"] and bool(blk["items"])
    return blk


def section_labels(job: dict) -> dict:
    """区块标题可覆盖；不填用默认。"""
    labels = job.get("labels") or {}
    return {
        "duties": labels.get("duties") or "岗位职责 · Role",
        "requirements": labels.get("requirements") or "任职要求 · Must Have",
        "salary": labels.get("salary") or "",
        "bonus": labels.get("bonus") or "加分项 · Bonus",
        "warn": labels.get("warn") or "⚠ 请勿投递 · Not For You If",
    }


# ---------------------------------------------------------------- 展平（校验用）

def flatten(job: dict, tagline: str, brand: dict) -> dict[str, list[str]]:
    """把嵌套的 job 展成 {字段: [文本, ...]}，供字数规则逐项检查。"""
    contact = brand.get("contact", {}) or {}
    out: dict[str, list[str]] = {
        "title": [title_text(job)],
        "subtitle_en": [str(job.get("subtitle_en", "") or "").strip()],
        "hook": [hook_text(job)] if hook_text(job) else [],
        "meta": meta_items(job),
        "duty_key": [d["key"] for d in norm_duties(job) if d["key"]],
        "duty_desc": [d["desc"] for d in norm_duties(job) if d["desc"]],
        "req": [r["text"] for r in norm_reqs(job)],
        "salary_label": [i["label"] for i in norm_salary(job)["items"] if i["label"]],
        "salary_value": [i["value"] for i in norm_salary(job)["items"]],
        "salary_detail": [i["detail"] for i in norm_salary(job)["items"] if i["detail"]],
        "bonus": [i["text"] for i in norm_bonus(job)["items"]],
        "warn": [i["text"] for i in norm_warn(job)["items"]],
        "cta_text": [str(contact.get("cta_text", "") or "").strip()]
                    if str(contact.get("cta_text", "") or "").strip() else [],
        "cta_sub": [str(s).strip() for s in (contact.get("cta_sub") or []) if str(s).strip()],
        "tagline": [tagline] if tagline else [],
        "foot_tagline": [tagline] if tagline else [],
    }
    return out


# ---------------------------------------------------------------- 版面估算

def _lines(text: str, per_line: float) -> int:
    if not text:
        return 0
    return max(1, math.ceil(units(text) / per_line))


def estimate(job: dict, has_qr: bool) -> dict:
    """估算各区块高度，判断会不会溢出 1440px 画布。

    常量经 Chrome headless 实测校准（两张示例海报误差 < 1%）。
    换字体或改模板后需要重新校准；估算只用于「渲染前拦掉明显超载」，
    最终仍以目视确认为准。
    """
    title_lines = _lines(title_text(job), TITLE_UNITS_PER_LINE)
    subtitle = str(job.get("subtitle_en", "") or "").strip()
    sub_lines = _lines(subtitle, SUBTITLE_UNITS_PER_LINE) if subtitle else 0
    hook = hook_text(job)
    hook_lines = _lines(hook, HOOK_UNITS_PER_LINE) if hook else 0

    job_header = 60 + 20 + 14 + title_lines * TITLE_LINE_H + 14
    if sub_lines:
        job_header += 14 + sub_lines * SUBTITLE_LINE_H
    if hook_lines:
        job_header += HOOK_CHROME + hook_lines * HOOK_LINE_H

    # ---- 底部 ----
    contact = job.get("_contact") or {}
    cta_text = str(contact.get("cta_text", "") or "").strip()
    cta_sub = [s for s in (contact.get("cta_sub") or []) if str(s).strip()]
    cta_items = [i for i in (contact.get("items") or []) if (i.get("value") or "").strip()]

    cta_parts = []
    if cta_text:
        cta_parts.append(CTA_TEXT_H)
    if cta_sub:
        cta_parts.append(len(cta_sub) * CTA_SUB_LINE_H)
    if cta_items:
        cta_parts.append(CTA_CONTACT_H)
    cta_h = sum(cta_parts) + CTA_GAP * max(len(cta_parts) - 1, 0)

    tagline = str(job.get("foot_tagline") or job.get("_tagline") or "").strip()
    slogan = str(job.get("_slogan") or "").strip()
    left_parts = []
    if tagline:
        left_parts.append(TAGLINE_H)
    if slogan:
        left_parts.append(SLOGAN_H)
    left_h = sum(left_parts) + FOOTER_LEFT_GAP * max(len(left_parts) - 1, 0)

    footer = FOOTER_PAD + max(QR_H if has_qr else 0, cta_h, left_h)

    # ---- 主体：先算每一行，再加行间距 ----
    duties = norm_duties(job)
    reqs = norm_reqs(job)
    duties_h = 0
    if duties:
        duties_h = LABEL_H + sum(
            (DUTY_KEY_H if d["key"] else 0)
            + _lines(d["desc"], DUTY_DESC_UNITS_PER_LINE) * LINE_H_17
            for d in duties
        ) + DUTY_GAP * (len(duties) - 1)
    reqs_h = 0
    if reqs:
        reqs_h = LABEL_H + sum(
            _lines(r["text"], REQ_UNITS_PER_LINE) * LINE_H_17 for r in reqs
        ) + REQ_GAP * (len(reqs) - 1)

    cols = max(duties_h, reqs_h)

    salary = norm_salary(job)
    bonus = norm_bonus(job)
    warn = norm_warn(job)
    labels = section_labels(job)

    rows: list[float] = []
    if cols:
        rows.append(cols)
    if salary["enabled"]:
        if labels["salary"]:
            rows.append(LABEL_H)
        rows.append(BLOCK_MARGIN + SALARY_H)
    if bonus["enabled"]:
        n = math.ceil(len(bonus["items"]) / 2)
        rows.append(BLOCK_MARGIN + BONUS_CHROME + n * BONUS_LINE_H + max(n - 1, 0) * BONUS_GAP)
    if warn["enabled"]:
        n = math.ceil(len(warn["items"]) / 3)
        rows.append(BLOCK_MARGIN + WARN_CHROME + n * WARN_LINE_H + max(n - 1, 0) * WARN_GAP)

    body_used = BODY_PAD_TOP + sum(rows) + ROW_GAP * max(len(rows) - 1, 0)
    body_avail = POSTER_H - PAD_TOP - PAD_BOTTOM - HEADER_H - job_header - footer

    return {
        "job_header": round(job_header),
        "footer": round(footer),
        "cols": round(cols),
        "rows": len(rows),
        "body_avail": round(body_avail),
        "body_used": round(body_used),
        "overflow": round(body_used - body_avail),
    }
