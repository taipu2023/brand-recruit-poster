"""校验层（招聘海报）。

强度分级（关键设计）：
  - 结构性问题（缺 id、标题为空、主体为空、id 重复）  → error，始终阻断
  - 明显超载（估算溢出 > 150px）                    → error，阻断
  - 默认文案规则（字数、em-dash、空洞表述、条数）    → warning，只提示
  - 轻度溢出（估算溢出 0-150px）                     → warning，提示
  - 用户已确认的规则（brand.json tagline.style_rules）→ error，阻断

默认规则是建议，用户确认过的风格才是法律。
"""
from __future__ import annotations

from dataclasses import dataclass

from . import config as cfg
from . import jobmodel as jm

# ------------------------------------------------------------ 默认规则表
# (字段, 建议下限, 建议上限, 硬上限, 依据)
# 字数按 jobmodel.units() 的「宽度单位」计：中日韩字符 = 1，ASCII = 0.55
LENGTH_RULES = [
    ("title", 0, 12, 16, "标题字号最大，超 12 字会换行；两行会挤压主体区"),
    ("subtitle_en", 0, 70, 80, "英文副标约 68 字符/行"),
    ("hook", 0, 40, 60, "hook 约 44 字/行"),
    ("meta", 0, 18, 24, "标签行带字距，太长会折行"),
    ("duty_key", 2, 6, 8, "关键词 2-6 字最有力"),
    ("duty_desc", 0, 24, 32, "栏宽约 26 字/行"),
    ("req", 0, 26, 36, "扣掉编号缩进约 24 字/行"),
    ("salary_label", 0, 14, 18, "小字标签"),
    ("salary_value", 0, 8, 10, "大号数字"),
    ("salary_detail", 0, 10, 14, "补充说明"),
    ("bonus", 0, 22, 28, "双栏约 24 字/行"),
    ("warn", 0, 15, 22, "三栏约 15 字/行"),
    ("cta_text", 0, 12, 16, "行动号召"),
    ("cta_sub", 0, 14, 18, "补充说明"),
    ("tagline", 10, 16, 18, "底部左栏只宜单行"),
]

# 条数建议
COUNT_RULES = [
    ("duties", 2, 5, "职责"),
    ("requirements", 2, 5, "要求"),
    ("bonus", 2, 6, "加分项"),
    ("warn", 2, 6, "请勿投递"),
    ("salary", 1, 3, "亮点三栏"),
]

FORBIDDEN_CHARS = {"—": "em-dash（—），用中文冒号或句号代替"}

# 空洞表述：JD 里最常见的废话，海报上出现即失去筛选力
VAGUE_PATTERNS = [
    "负责公司", "完成领导交办", "良好的沟通能力", "吃苦耐劳",
    "抗压能力强", "团队合作精神", "积极主动", "学习能力强",
]

PREACHY_PATTERNS = ["你也要", "你应该", "你必须", "一定要"]

OVERFLOW_ERROR = 120   # 估算溢出超过此值 → error（明显超载）
SPARSE_WARNING = 400   # 估算余量超过此值 → warning（中部留白过大）


@dataclass
class Issue:
    level: str      # error | warning
    field: str
    message: str

    def __str__(self) -> str:
        mark = "✖" if self.level == "error" else "⚠"
        return f"  {mark} [{self.field}] {self.message}"


# ------------------------------------------------------------ 各项检查

def check_structure(job: dict) -> list[Issue]:
    issues = []
    if not str(job.get("id", "") or "").strip():
        issues.append(Issue("error", "id", "必填字段缺失"))
    if not jm.title_text(job).strip():
        issues.append(Issue("error", "title", "岗位名为空（prefix + highlight + suffix 拼接后为空）"))
    if not jm.norm_duties(job) and not jm.norm_reqs(job):
        issues.append(Issue("error", "body", "职责与要求都为空，主体区没有内容"))
    return issues


def check_blocks(job: dict) -> list[Issue]:
    """可开关区块：显式开启却没内容 → 提示。"""
    issues = []
    for name, norm in (("salary", jm.norm_salary), ("bonus", jm.norm_bonus), ("warn", jm.norm_warn)):
        raw = job.get(name)
        if isinstance(raw, dict) and raw.get("enabled") is True and not norm(job)["items"]:
            issues.append(Issue("warning", name, "区块已开启但没有有效条目，已自动跳过"))

    counts = {
        "duties": len(jm.norm_duties(job)),
        "requirements": len(jm.norm_reqs(job)),
        "bonus": len(jm.norm_bonus(job)["items"]),
        "warn": len(jm.norm_warn(job)["items"]),
        "salary": len(jm.norm_salary(job)["items"]),
    }
    for key, lo, hi, label in COUNT_RULES:
        n = counts[key]
        if n == 0:
            continue
        if n > hi:
            issues.append(Issue("warning", key, f"{label} {n} 条，超建议上限 {hi} 条，容易溢出或阅读疲劳"))
        elif n < lo:
            issues.append(Issue("warning", key, f"{label} {n} 条，低于建议下限 {lo} 条"))

    meta = jm.meta_items(job)
    if meta and not (2 <= len(meta) <= 4):
        issues.append(Issue("warning", "meta", f"标签 {len(meta)} 个，建议 2-4 个"))
    return issues


def check_lengths(job: dict, tagline: str, brand: dict) -> list[Issue]:
    """默认字数规则 → warning"""
    issues = []
    values = jm.flatten(job, tagline, brand)
    for field, lo, hi, hard, why in LENGTH_RULES:
        for text in values.get(field, []):
            if not str(text).strip():
                continue
            n = jm.units(text)
            if n > hard:
                issues.append(Issue("warning", field, f"{n} 单位，超硬上限 {hard}（{why}）"))
            elif n > hi:
                issues.append(Issue("warning", field, f"{n} 单位，超建议上限 {hi}（{why}）"))
            elif n < lo:
                issues.append(Issue("warning", field, f"{n} 单位，低于建议下限 {lo}（{why}）"))
    return issues


def check_content(job: dict, industry: dict) -> list[Issue]:
    """禁用字符、空洞表述、说教句式 → warning"""
    issues = []
    values = jm.flatten(job, "", {})
    for field, texts in values.items():
        for text in texts:
            for ch, why in FORBIDDEN_CHARS.items():
                if ch in text:
                    issues.append(Issue("warning", field, f"含禁用字符 {ch}：{why}"))

    body_fields = ("duty_desc", "req", "bonus", "warn", "hook")
    for field in body_fields:
        for text in values.get(field, []):
            for p in VAGUE_PATTERNS:
                if p in text:
                    issues.append(Issue("warning", field, f"空洞表述「{p}」，改成可验证的具体要求"))
            for p in industry.get("forbidden", []):
                if p and p in text and p not in VAGUE_PATTERNS:
                    issues.append(Issue("warning", field, f"命中行业禁用项「{p}」"))
    return issues


def check_tagline_tone(tagline: str) -> list[Issue]:
    issues = []
    for p in PREACHY_PATTERNS:
        if p in tagline:
            issues.append(Issue("warning", "tagline", f"说教句式「{p}」，改用陈述句"))
    return issues


def check_user_rules(job: dict, tagline: str, brand: dict, style_rules: list) -> list[Issue]:
    """用户已确认的规则 → error。

    style_rules 里只有带 constraints 的条目能做程序化校验；
    纯文字规则由 AI 在生成时遵守。
    """
    issues = []
    values = jm.flatten(job, tagline, brand)

    for rule in style_rules or []:
        constraints = rule.get("constraints") or {}
        for key, limit in constraints.items():
            if "_" not in key:
                continue
            field, kind = key.rsplit("_", 1)
            for text in values.get(field, []):
                if not str(text).strip():
                    continue
                n = jm.units(text)
                if kind == "max" and n > limit:
                    issues.append(Issue("error", field,
                                        f"{n} 单位，超出你确认过的上限 {limit}（{rule.get('rule', '')}）"))
                elif kind == "min" and n < limit:
                    issues.append(Issue("error", field,
                                        f"{n} 单位，低于你确认过的下限 {limit}（{rule.get('rule', '')}）"))
    return issues


def check_ids(jobs: list) -> list[Issue]:
    issues = []
    seen: dict[str, int] = {}
    for job in jobs:
        jid = str(job.get("id", "") or "").strip()
        if not jid:
            continue
        seen[jid] = seen.get(jid, 0) + 1
    for jid, n in seen.items():
        if n > 1:
            issues.append(Issue("error", "id", f"岗位 id「{jid}」重复 {n} 次"))
    return issues


def check_overflow(job: dict, has_qr: bool) -> tuple[list[Issue], dict]:
    """版面估算：溢出 → 提示；明显超载 → 阻断；内容太少 → 提示留白。"""
    est = jm.estimate(job, has_qr)
    issues = []
    over = est["overflow"]
    if over > OVERFLOW_ERROR:
        issues.append(Issue(
            "error", "layout",
            f"估算溢出 {over}px（主体需 {est['body_used']}px / 可用 {est['body_avail']}px）。"
            f"删减条目或关闭可选区块后再渲染",
        ))
    elif over > 0:
        issues.append(Issue(
            "warning", "layout",
            f"估算溢出 {over}px（主体需 {est['body_used']}px / 可用 {est['body_avail']}px）。"
            f"渲染后请目视确认底部是否被裁切",
        ))
    elif over > -60:
        issues.append(Issue(
            "warning", "layout",
            f"版面几乎占满（余量仅 {-over}px），再加内容会溢出",
        ))
    elif over < -SPARSE_WARNING:
        issues.append(Issue(
            "warning", "layout",
            f"内容偏少（余量 {-over}px），海报中部会留白过大。"
            f"可补充职责/要求条目，或开启加分项、请勿投递区块",
        ))
    return issues, est


# ------------------------------------------------------------ 汇总

def validate_all(jobs: list, industry: dict, tagline: str,
                 style_rules: list, brand: dict, has_qr: bool,
                 autolayout: bool = True) -> list[Issue]:
    """汇总校验。

    autolayout=True（新模板）：版面由浏览器实测 + 自动压缩 / 长高保证，
    不再做像素估算——估算常量只对旧模板有效，对新模板是纯粹的噪音。
    autolayout=False（legacy-dune）：仍走 jobmodel.estimate 的旧估算。
    """
    issues: list[Issue] = []
    slogan = cfg.footer_slogan(brand)
    for job in jobs:
        job["_contact"] = brand.get("contact", {}) or {}
        job["_tagline"] = (job.get("foot_tagline") or tagline or "").strip()
        job["_slogan"] = slogan
    issues += check_ids(jobs)
    for job in jobs:
        issues += check_structure(job)
        issues += check_blocks(job)
        issues += check_lengths(job, tagline, brand)
        issues += check_content(job, industry)
        issues += check_user_rules(job, tagline, brand, style_rules)
        if not autolayout:
            layout_issues, _ = check_overflow(job, has_qr)
            issues += layout_issues
    issues += check_tagline_tone(tagline)
    return issues


def split(issues: list[Issue]) -> tuple[list[Issue], list[Issue]]:
    errors = [i for i in issues if i.level == "error"]
    warnings = [i for i in issues if i.level == "warning"]
    return errors, warnings
