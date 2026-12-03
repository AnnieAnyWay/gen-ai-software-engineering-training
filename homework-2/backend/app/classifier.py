"""Rule-based ticket classifier: category + priority with confidence and reasoning.

Category: weighted keyword/phrase matching over subject + description.
A ``bug_report`` needs reproduction steps; bug wording without them counts
toward ``technical_issue`` instead.

Priority: keyword rules from the spec, checked in order urgent > high > low;
``medium`` is the default when nothing matches.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import Category, Classification, Priority

# (phrase, weight). Phrases are matched case-insensitively on word boundaries.
CATEGORY_RULES: dict[Category, list[tuple[str, int]]] = {
    Category.ACCOUNT_ACCESS: [
        ("password", 3), ("2fa", 3), ("two-factor", 3), ("two factor", 3), ("locked out", 3),
        ("login", 2), ("log in", 2), ("sign in", 2), ("signin", 2), ("account locked", 3),
        ("verification code", 2), ("authenticator", 2), ("otp", 2), ("reset link", 2),
        ("can't access", 1), ("cannot access", 1), ("sso", 2), ("username", 1),
    ],
    Category.TECHNICAL_ISSUE: [
        ("error", 2), ("crash", 3), ("crashes", 3), ("crashed", 3), ("not working", 2),
        ("doesn't work", 2), ("timeout", 2), ("timed out", 2), ("exception", 2), ("freezes", 2),
        ("frozen", 2), ("slow", 1), ("fails", 2), ("failed", 1), ("broken", 2), ("outage", 2),
        ("production down", 3), ("500", 2), ("502", 2), ("503", 2), ("api", 1), ("sync", 1),
    ],
    Category.BILLING_QUESTION: [
        ("invoice", 3), ("payment", 3), ("refund", 3), ("billing", 3), ("charged", 3),
        ("charge", 2), ("subscription", 2), ("receipt", 2), ("credit card", 2), ("pricing", 2),
        ("price", 1), ("plan", 1), ("vat", 2), ("double charged", 3), ("cancel subscription", 3),
    ],
    Category.FEATURE_REQUEST: [
        ("feature request", 4), ("would be nice", 3), ("would be great", 3), ("please add", 3),
        ("could you add", 3), ("enhancement", 3), ("suggestion", 2), ("suggest", 2),
        ("it would help", 2), ("add support for", 3), ("dark mode", 2), ("wish", 2),
        ("improve", 1), ("integration with", 2), ("roadmap", 2),
    ],
    Category.BUG_REPORT: [
        ("bug", 3), ("defect", 3), ("regression", 3), ("glitch", 2), ("steps to reproduce", 3),
        ("reproduce", 2), ("repro", 2), ("expected behavior", 2), ("expected result", 2),
        ("actual behavior", 2), ("actual result", 2),
    ],
}

# Signals that the description contains reproduction steps.
REPRO_PATTERN = re.compile(
    r"steps to reproduce|to reproduce|repro steps|reproducible|\bstep\s*1\b|(^|\n)\s*1[.)]\s"
    r"|expected (result|behaviou?r)|actual (result|behaviou?r)",
    re.IGNORECASE,
)

PRIORITY_RULES: list[tuple[Priority, list[str]]] = [
    (Priority.URGENT, ["can't access", "cannot access", "can not access", "critical",
                       "production down", "prod down", "security", "data breach", "data loss"]),
    (Priority.HIGH, ["important", "blocking", "blocker", "asap", "as soon as possible",
                     "high priority"]),
    (Priority.LOW, ["minor", "cosmetic", "suggestion", "typo", "nice to have", "low priority"]),
]

# Tie-break order when two categories score the same.
CATEGORY_ORDER = [
    Category.ACCOUNT_ACCESS, Category.BILLING_QUESTION, Category.BUG_REPORT,
    Category.TECHNICAL_ISSUE, Category.FEATURE_REQUEST,
]


def _compile(phrase: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w])" + re.escape(phrase) + r"(?![\w])", re.IGNORECASE)


_CATEGORY_PATTERNS = {
    cat: [(p, w, _compile(p)) for p, w in rules] for cat, rules in CATEGORY_RULES.items()
}
_PRIORITY_PATTERNS = [(prio, [(k, _compile(k)) for k in kws]) for prio, kws in PRIORITY_RULES]


def _normalize(text: str) -> str:
    # Curly apostrophes and "cant"/"cannot" variants should match the same rules.
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"\bcant\b", "can't", text, flags=re.IGNORECASE)
    return text


@dataclass(frozen=True)
class _CategoryResult:
    category: Category
    confidence: float
    keywords: list[str]
    scores: dict[Category, int]
    note: str


def classify_category(text: str) -> _CategoryResult:
    scores: dict[Category, int] = {}
    hits: dict[Category, list[str]] = {}
    for cat, patterns in _CATEGORY_PATTERNS.items():
        for phrase, weight, pat in patterns:
            if pat.search(text):
                scores[cat] = scores.get(cat, 0) + weight
                hits.setdefault(cat, []).append(phrase)

    note = ""
    if scores.get(Category.BUG_REPORT):
        if REPRO_PATTERN.search(text):
            scores[Category.BUG_REPORT] += 3
            note = "Reproduction steps detected, so defect wording counts as a bug report. "
        else:
            # Bug wording without reproduction steps is treated as a technical issue.
            moved = scores.pop(Category.BUG_REPORT)
            scores[Category.TECHNICAL_ISSUE] = scores.get(Category.TECHNICAL_ISSUE, 0) + moved
            hits.setdefault(Category.TECHNICAL_ISSUE, []).extend(hits.pop(Category.BUG_REPORT))
            note = "Defect wording found but no reproduction steps, so treated as a technical issue. "

    if not scores:
        return _CategoryResult(Category.OTHER, 0.3, [], {}, "No category keywords matched. ")

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], CATEGORY_ORDER.index(kv[0])))
    top_cat, top = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0
    dominance = (top - second) / top  # 1.0 when no competing category
    strength = min(1.0, top / 6)  # ~6 points of evidence = full strength
    confidence = round(0.35 + 0.6 * (0.5 * dominance + 0.5 * strength), 2)
    return _CategoryResult(top_cat, min(confidence, 0.95), hits[top_cat], scores, note)


def classify_priority(text: str) -> tuple[Priority, float, list[str]]:
    for prio, patterns in _PRIORITY_PATTERNS:
        found = [k for k, pat in patterns if pat.search(text)]
        if found:
            return prio, 0.9, found
    return Priority.MEDIUM, 0.6, []


def classify(subject: str, description: str) -> Classification:
    text = _normalize(f"{subject}\n{description}")
    cat = classify_category(text)
    priority, prio_conf, prio_kws = classify_priority(text)

    keywords: list[str] = []
    for k in cat.keywords + prio_kws:
        if k not in keywords:
            keywords.append(k)

    if cat.scores:
        breakdown = ", ".join(
            f"{c.value}={s}" for c, s in sorted(cat.scores.items(), key=lambda kv: -kv[1])
        )
        cat_reason = (
            f"Category '{cat.category.value}' scored highest ({breakdown}) "
            f"from keywords: {', '.join(cat.keywords)}. "
        )
    else:
        cat_reason = ""
    prio_reason = (
        f"Priority '{priority.value}' because of: {', '.join(prio_kws)}."
        if prio_kws
        else "Priority 'medium' by default: no urgency keywords found."
    )

    return Classification(
        category=cat.category,
        priority=priority,
        confidence=round((cat.confidence + prio_conf) / 2, 2),
        category_confidence=cat.confidence,
        priority_confidence=prio_conf,
        reasoning=(cat.note + cat_reason + prio_reason).strip(),
        keywords_found=keywords,
    )
