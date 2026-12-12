#!/usr/bin/env python3
"""首次使用引导：生成/更新品牌配置。

写入 ~/.workbuddy/brand-cards/brand.json
（brand-daily-card 与 brand-recruit-poster 共用，配一次两边生效）

用法:
  python3 scripts/init.py              # 交互式
  python3 scripts/init.py --show       # 只看当前配置
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import config as cfg  # noqa: E402

OUT = cfg.SHARED_BRAND_PATH


def ask(prompt: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    try:
        v = input(f"{prompt}{hint}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。")
        sys.exit(130)
    return v or default


def choose(prompt: str, options: list[tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{prompt}")
    for i, (key, desc) in enumerate(options, 1):
        mark = " (默认)" if i - 1 == default_idx else ""
        print(f"  {i}. {key} — {desc}{mark}")
    while True:
        raw = ask("选择序号", str(default_idx + 1))
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1][0]
        print("  请输入有效序号")


def show() -> int:
    brand, path = cfg.load_brand()
    if not path:
        print("尚未配置。运行 python3 scripts/init.py 开始。")
        return 0
    print(f"配置文件: {path}\n")
    print(f"机构名   {brand.get('display', '(未设置)')}")
    print(f"副标     {brand.get('sub', '(未设置)')}")
    print(f"底部口号 {brand.get('slogan', '(未设置，回退到副标)')}")
    for line in cfg.logo_report(brand):
        print(line)
    contact = brand.get("contact", {})
    qr = contact.get("qr", {})
    print(f"二维码   {'启用 ' + qr.get('path', '') if qr.get('enabled') else '未启用（文本联系方式）'}")
    print(f"行动号召 {contact.get('cta_text', '(未设置)')}")
    for line in contact.get("cta_sub", []) or []:
        print(f"         {line}")
    for item in contact.get("items", []):
        print(f"         {item.get('label', '')} {item.get('value', '')}")
    print(f"署名     {brand.get('signature', '(无)')}")
    print(f"模板     {brand.get('template', '(未设置，用行业默认)')}")
    override = brand.get("template_colors") or {}
    print(f"配色覆盖 {len(override)} 项" + (f"：{', '.join(override)}" if override else ""))
    tag = cfg.load_tagline()
    print(f"宣传语   {tag.get('current', '(未设置)')}")
    rules = tag.get("style_rules", []) or []
    print(f"已确认风格规则 {len(rules)} 条")
    for r in rules:
        print(f"         {r.get('date', '')} {r.get('rule', '')}")
    return 0


def main() -> int:
    if "--show" in sys.argv:
        return show()

    print("=" * 56)
    print("  企业招聘海报 · 品牌配置（5 个问题）")
    print("=" * 56)

    existing: dict = {}
    if OUT.exists():
        try:
            existing = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
        print(f"\n⚠ 已存在配置: {OUT}")
        print("  更新会保留已确认的宣传语风格规则与历史记录。")
        if ask("继续更新？输入 y 继续，其他键取消", "n").lower() != "y":
            print("已取消。")
            return 0

    old_brand = existing.get("brand", {}) or {}
    old_contact = old_brand.get("contact", {}) or {}
    old_tagline = existing.get("tagline", {}) or {}

    # 1 机构名
    print("\n【1/5】机构名称")
    name_zh = ask("中文名", old_brand.get("name_zh", "示例机构"))
    name_en = ask("英文名（可留空）", old_brand.get("name_en", ""))
    display = f"{name_zh} · {name_en}" if name_en else name_zh
    sub = ask("副标（一行定位，英文或中文，可留空）", old_brand.get("sub", ""))
    slogan = ask("海报底部口号（机构定位 + 业务范围，可留空）",
                 old_brand.get("slogan", ""))

    # 2 logo
    mode = choose("【2/5】logo", [
        ("monogram", "没有 logo，用机构名首字生成徽章"),
        ("image", "我有 logo 图片"),
        ("text", "不要徽章，只显示机构名"),
    ])
    old_logo = old_brand.get("logo", {}) or {}
    logo = {"mode": mode, "path": "", "monogram": ""}
    if mode == "image":
        logo["path"] = ask("logo 图片路径（PNG / SVG / JPG / WebP，透明底 PNG 最佳）",
                           old_logo.get("path", "assets/logo.png"))
        print("  提示：logo 会等比缩放进模板槽位，不裁切、不拉伸、不加圆角。")
        print("       方形、圆形、横版、竖版 logo 都可以直接用。")
    elif mode == "monogram":
        logo["monogram"] = ask("徽章上显示的单字", name_zh[:1])

    # 3 联系方式
    qr_mode = choose("【3/5】联系方式", [
        ("text", "不放二维码，只显示文本联系方式"),
        ("qr", "我有二维码图片"),
    ])
    qr = {"enabled": qr_mode == "qr", "path": ""}
    if qr["enabled"]:
        qr["path"] = ask("二维码图片路径", old_contact.get("qr", {}).get("path", "assets/qr.png"))

    cta_text = ask("行动号召主文案（如「欢迎加微沟通」，建议 ≤12 字）",
                   old_contact.get("cta_text", "欢迎加微沟通"))
    cta_sub = []
    print("\n  行动号召补充说明（每行一条，建议 ≤2 行，留空结束）")
    for old in (old_contact.get("cta_sub") or [])[:2]:
        v = ask("  补充说明", old)
        if v:
            cta_sub.append(v)
    while len(cta_sub) < 2:
        v = ask("  补充说明", "")
        if not v:
            break
        cta_sub.append(v)

    items = []
    print("\n  文本联系方式（留空结束）")
    for old in (old_contact.get("items") or []):
        v = ask("  联系方式内容", old.get("value", ""))
        if v:
            label = ask("  标签（可留空，如 微信 / 电话）", old.get("label", ""))
            items.append({"type": old.get("type", "other"), "label": label, "value": v})
    while True:
        value = ask("  联系方式内容（如微信号 / 电话 / 邮箱）", "")
        if not value:
            break
        label = ask("  标签（可留空）", "")
        items.append({"type": "other", "label": label, "value": value})
    if not items:
        items = [{"type": "other", "label": "", "value": "your-contact"}]

    # 4 行业
    ind_options = []
    for i in cfg.list_industries():
        ind = cfg.load_industry(i)
        ind_options.append((i, f"{ind.get('name', i)} — {ind.get('description', '')}"))
    industry_id = choose("【4/5】所属行业（决定卖点词、门槛词与默认模板）", ind_options)

    # 5 模板
    tpl_options = []
    for t in cfg.list_templates():
        tpl = cfg.load_template(t)
        if tpl.get("autolayout", True) is False:
            continue        # 旧版模板不进新手选项
        tpl_options.append((t, f"{tpl.get('name', t)} — {tpl.get('description', '')}"))
    template_id = choose("【5/5】海报模板（三套独立结构，不是配色变体）", tpl_options)

    tagline = ask("\n宣传语（10-16 字最佳，硬上限 18）", old_tagline.get("current", ""))
    signature = ask("署名（可留空）", old_brand.get("signature", ""))

    data = {
        "_meta": {
            "description": "品牌配置（由 brand-recruit-poster 的 scripts/init.py 生成）",
            "created": existing.get("_meta", {}).get("created") or date.today().isoformat(),
            "updated": date.today().isoformat(),
            "shared_with": ["brand-daily-card", "brand-recruit-poster"],
        },
        "brand": {
            "name_zh": name_zh,
            "name_en": name_en,
            "display": display,
            "sub": sub,
            "slogan": slogan,
            "logo": logo,
            "contact": {
                "caption": old_contact.get("caption", "扫码 · 每日一签"),
                "qr": qr,
                "items": items,
                "cta_text": cta_text,
                "cta_sub": cta_sub,
            },
            "signature": signature,
            "template": template_id,
            "template_colors": old_brand.get("template_colors", {}) or {},
        },
        "industry": industry_id,
        "tagline": {
            "current": tagline,
            # 铁律：只追加，永不覆盖 / 永不删除
            "style_rules": old_tagline.get("style_rules", []) or [],
            "history": old_tagline.get("history", []) or [],
        },
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n✔ 配置已写入: {OUT}")
    print("\n下一步：")
    print("  1. 复制 content/materials.template.md 填成材料单")
    print("     （或直接改 content/jobs.json）")
    print("  2. python3 scripts/parse_materials.py <材料单>.md --append")
    print("  3. python3 scripts/render_recruit.py --check-only 校验")
    print("  4. python3 scripts/render_recruit.py 出图（HTML + PNG + SVG）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
