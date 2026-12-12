#!/usr/bin/env python3
"""岗位材料单（Markdown）→ jobs.json 条目。

为什么要有这一层：让使用者填一张「材料单」，而不是改 JSON。
材料单的每一节对应海报上的一个区块，字段名与版面一致。

用法:
  python3 scripts/parse_materials.py content/materials.example.md
      → 打印解析出的 JSON

  python3 scripts/parse_materials.py my-job.md --append
      → 写入 content/jobs.json（id 已存在则覆盖该条）

  python3 scripts/parse_materials.py my-job.md --out /tmp/jobs.json
      → 写成独立的 jobs.json（不碰现有存档）

  python3 scripts/parse_materials.py my-job.md --append --jobs content/jobs.local.json

材料单写法见 content/materials.template.md（空白）与 materials.example.md（范例）。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JOBS = ROOT / "content" / "jobs.json"

COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
KV_RE = re.compile(r"^-\s*([^：:]{1,12})\s*[：:]\s*(.*)$")
ORDERED_RE = re.compile(r"^\d+[.)]\s*(.+)$")
BULLET_RE = re.compile(r"^[-*]\s+(.+)$")

# 小节名 → 规范键（尽量宽容）
SECTION_ALIASES = {
    "头部": "header", "页头": "header", "header": "header",
    "基本信息": "info", "基本": "info", "信息": "info", "info": "info",
    "岗位名称": "title", "名称": "title", "标题": "title", "title": "title",
    "一句话卖点": "hook", "卖点": "hook", "亮点": "hook", "hook": "hook",
    "岗位职责": "duties", "职责": "duties", "duties": "duties",
    "任职要求": "requirements", "要求": "requirements", "requirements": "requirements",
    "薪酬": "salary", "薪资": "salary", "待遇": "salary", "salary": "salary",
    "加分项": "bonus", "加分": "bonus", "bonus": "bonus",
    "请勿投递": "warn", "劝退": "warn", "不适合": "warn", "warn": "warn",
    "底部": "footer", "页脚": "footer", "footer": "footer",
}

SALARY_COLUMNS = {
    "档位": "label", "标签": "label", "label": "label",
    "数值": "value", "值": "value", "value": "value",
    "单位": "unit", "unit": "unit",
    "说明": "detail", "备注": "detail", "detail": "detail",
}


# ---------------------------------------------------------------- 基础解析

def split_bold(text: str) -> tuple[str, str]:
    """返回 (去掉粗体标记的纯文本, 第一个粗体片段)。"""
    m = BOLD_RE.search(text)
    strong = m.group(1).strip() if m else ""
    plain = BOLD_RE.sub(r"\1", text).strip()
    return plain, strong


def split_sections(md: str) -> dict[str, list[str]]:
    md = COMMENT_RE.sub("", md)
    sections: dict[str, list[str]] = {}
    current = None
    for raw in md.splitlines():
        line = raw.rstrip()
        m = SECTION_RE.match(line)
        if m:
            key = SECTION_ALIASES.get(m.group(1).strip().lower(),
                                      SECTION_ALIASES.get(m.group(1).strip(), ""))
            current = key or None
            if current and current not in sections:
                sections[current] = []
            continue
        if current:
            sections[current].append(line)
    return sections


def kv_lines(lines: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in lines:
        m = KV_RE.match(line.strip())
        if m:
            out[m.group(1).strip().lower()] = m.group(2).strip()
    return out


def list_items(lines: list[str]) -> list[str]:
    items = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("|"):
            continue
        m = ORDERED_RE.match(s) or BULLET_RE.match(s)
        if m:
            text = m.group(1).strip()
            if text:
                items.append(text)
    return items


def table_rows(lines: list[str]) -> list[dict[str, str]]:
    rows = [l.strip() for l in lines if l.strip().startswith("|")]
    if len(rows) < 2:
        return []
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    keys = [SALARY_COLUMNS.get(h.lower(), SALARY_COLUMNS.get(h, "")) for h in header]
    out = []
    for row in rows[1:]:
        cells = [c.strip() for c in row.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):   # 分隔行
            continue
        rec = {}
        for k, cell in zip(keys, cells):
            if k:
                rec[k] = cell
        if rec.get("value"):
            out.append(rec)
    return out


# ---------------------------------------------------------------- 组装

def parse_title(text: str) -> dict:
    """「国际光伏**支架**销售」→ prefix / highlight / suffix"""
    m = BOLD_RE.search(text)
    if not m:
        return {"title_prefix": text.strip(), "title_highlight": "", "title_suffix": ""}
    return {
        "title_prefix": text[:m.start()].strip(),
        "title_highlight": m.group(1).strip(),
        "title_suffix": text[m.end():].strip(),
    }


def parse_hook(text: str) -> list[dict]:
    segs = []
    for part in re.split(r"[｜|]", text):
        part = part.strip()
        if not part:
            continue
        plain, strong = split_bold(part)
        if plain:
            segs.append({"text": plain, "strong": bool(strong)})
    return segs


def parse_duties(items: list[str]) -> list[dict]:
    out = []
    for text in items:
        plain, _ = split_bold(text)
        m = re.match(r"^([^：:]{2,8})\s*[：:]\s*(.+)$", plain)
        if m:
            out.append({"key": m.group(1).strip(), "desc": m.group(2).strip()})
        else:
            out.append({"key": "", "desc": plain})
    return out


def parse_items(items: list[str]) -> list[dict]:
    out = []
    for text in items:
        plain, strong = split_bold(text)
        if plain:
            out.append({"text": plain, "strong": strong} if strong else {"text": plain})
    return out


def slugify(title: str) -> str:
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-").lower()
    if ascii_part:
        return f"job-{ascii_part[:40]}"
    return "job-" + hashlib.sha1(title.encode("utf-8")).hexdigest()[:8]


def parse_materials(md: str) -> dict:
    sections = split_sections(md)
    job: dict = {}

    # ---- 基本信息 ----
    info = kv_lines(sections.get("info", []))
    title_kv = kv_lines(sections.get("title", []))
    title_raw = title_kv.get("名称") or title_kv.get("岗位名称") or title_kv.get("title") or ""
    if not title_raw:
        raise ValueError("材料单缺少「岗位名称 → 名称」，这是必填项")

    job.update(parse_title(title_raw))
    job["id"] = info.get("岗位 id") or info.get("id") or slugify(
        job["title_prefix"] + job["title_highlight"] + job["title_suffix"]
    )

    meta_raw = info.get("标签") or info.get("meta") or ""
    meta = [s.strip() for s in re.split(r"[｜|]", meta_raw) if s.strip()]
    if meta:
        job["meta"] = meta

    # ---- 头部 ----
    header = kv_lines(sections.get("header", []))
    tag = header.get("右上角标签") or header.get("标签") or header.get("header_tag") or ""
    if tag:
        job["header_tag"] = tag

    # ---- 副标题 / hook ----
    sub = title_kv.get("英文副标题") or title_kv.get("副标题") or title_kv.get("subtitle") or ""
    if sub:
        job["subtitle_en"] = sub

    hook_lines = [l.strip() for l in sections.get("hook", []) if l.strip() and not l.strip().startswith("-")]
    hook_text = " ".join(hook_lines).strip()
    if not hook_text:
        hook_text = (kv_lines(sections.get("hook", [])).get("卖点") or "")
    if hook_text:
        job["hook"] = parse_hook(hook_text)

    # ---- 职责 / 要求 ----
    duties = parse_duties(list_items(sections.get("duties", [])))
    if duties:
        job["duties"] = duties
    reqs = parse_items(list_items(sections.get("requirements", [])))
    if reqs:
        job["requirements"] = reqs

    # ---- 可选区块 ----
    salary = table_rows(sections.get("salary", []))
    if salary:
        job["salary"] = {"enabled": True, "items": salary}
    bonus = parse_items(list_items(sections.get("bonus", [])))
    if bonus:
        job["bonus"] = {"enabled": True, "items": bonus}
    warn = parse_items(list_items(sections.get("warn", [])))
    if warn:
        job["warn"] = {"enabled": True, "items": warn}

    # ---- 底部 ----
    footer = kv_lines(sections.get("footer", []))
    tagline = footer.get("宣传语") or footer.get("tagline") or ""
    if tagline:
        job["foot_tagline"] = tagline

    job["status"] = "ready"
    return job


# ---------------------------------------------------------------- CLI

def _arg(args: list, name: str, default=None):
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return default


def main() -> int:
    args = sys.argv[1:]
    paths = [a for a in args if not a.startswith("-") and not a.endswith(".json")]
    if not paths:
        print(__doc__)
        return 1

    src = Path(paths[0])
    if not src.exists():
        print(f"✖ 材料单不存在: {src}")
        return 1

    try:
        job = parse_materials(src.read_text(encoding="utf-8"))
    except ValueError as ex:
        print(f"✖ {ex}")
        return 1

    title = job["title_prefix"] + job["title_highlight"] + job["title_suffix"]
    print(f"✔ 解析成功：{job['id']}  「{title}」")
    for key, label in (("duties", "职责"), ("requirements", "要求"),
                       ("salary", "薪酬"), ("bonus", "加分项"), ("warn", "请勿投递")):
        v = job.get(key)
        n = len(v["items"]) if isinstance(v, dict) else (len(v) if v else 0)
        print(f"    {label:6} {n} 条{'（不渲染）' if not n else ''}")
    print()

    if _arg(args, "--out"):
        out = Path(_arg(args, "--out"))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"_meta": {"industry": "general"}, "jobs": [job]},
                                  ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"✔ 已写入 {out}")
        return 0

    if "--append" in args:
        jobs_path = Path(_arg(args, "--jobs") or DEFAULT_JOBS)
        if jobs_path.exists():
            doc = json.loads(jobs_path.read_text(encoding="utf-8"))
        else:
            doc = {"_meta": {"industry": "general"}, "jobs": []}
        jobs = doc.setdefault("jobs", [])
        replaced = False
        for i, existing in enumerate(jobs):
            if existing.get("id") == job["id"]:
                jobs[i] = job
                replaced = True
                break
        if not replaced:
            jobs.append(job)
        jobs_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"✔ 已{'覆盖' if replaced else '追加'}到 {jobs_path}（共 {len(jobs)} 条）")
        print("  下一步：python3 scripts/render_recruit.py --check-only")
        return 0

    print(json.dumps(job, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
