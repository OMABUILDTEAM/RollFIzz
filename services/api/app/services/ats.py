"""Deterministic ATS-style scan.

Readability and Job Description match are reported separately and never merged
into a single opaque "ATS score". The estimated score is explicitly an
estimate and is labelled as such in the response schema.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

ENGINE_VERSION = "scan-v1"

SECTION_PATTERNS: dict[str, tuple[str, ...]] = {
    "contact": ("email", "phone", "linkedin", "github"),
    "summary": ("summary", "objective", "profile"),
    "experience": ("experience", "employment", "work history", "internship"),
    "education": ("education", "academic", "degree", "university", "college"),
    "skills": ("skills", "technologies", "technical skills", "stack"),
    "projects": ("projects", "project"),
}

ACTION_VERBS = {
    "built",
    "designed",
    "developed",
    "implemented",
    "led",
    "launched",
    "created",
    "improved",
    "reduced",
    "increased",
    "automated",
    "migrated",
    "optimized",
    "delivered",
    "shipped",
    "architected",
    "mentored",
    "analyzed",
}

WEAK_PHRASES = (
    "responsible for",
    "worked on",
    "helped with",
    "duties included",
    "team player",
    "hard working",
    "hard-working",
)

STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "but",
    "with",
    "for",
    "from",
    "to",
    "of",
    "in",
    "on",
    "at",
    "by",
    "as",
    "is",
    "are",
    "be",
    "been",
    "will",
    "you",
    "we",
    "our",
    "your",
    "their",
    "this",
    "that",
    "these",
    "those",
    "it",
    "its",
    "can",
    "must",
    "should",
    "have",
    "has",
    "had",
    "using",
    "use",
    "work",
    "role",
    "job",
    "team",
    "including",
    "etc",
    "plus",
    "about",
    "across",
    "into",
    "over",
    "such",
    "who",
}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{8,}\d)")
BULLET_RE = re.compile(r"^\s*(?:[-•*·]|\d+[.)])\s+", re.MULTILINE)
METRIC_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|percent|x|k|m|bn|cr|lakh|users|hours|days)?\b", re.I
)


@dataclass
class ScanResult:
    readability: dict[str, Any]
    sections: dict[str, Any]
    jd_match: dict[str, Any]
    estimated_score: int
    engine_version: str = ENGINE_VERSION
    warnings: list[str] = field(default_factory=list)


def _keywords(text: str) -> set[str]:
    tokens = re.findall(r"[a-z][a-z0-9+#.\-]{1,}", text.lower())
    return {t for t in tokens if len(t) > 2 and t not in STOPWORDS}


def hash_jd(jd_text: str) -> str:
    return hashlib.sha256(jd_text.strip().lower().encode("utf-8")).hexdigest()


def _detect_sections(text: str) -> dict[str, Any]:
    lowered = text.lower()
    present: dict[str, bool] = {}
    for section, patterns in SECTION_PATTERNS.items():
        if section == "contact":
            present[section] = bool(
                EMAIL_RE.search(text)
                or PHONE_RE.search(text)
                or any(p in lowered for p in patterns)
            )
        else:
            present[section] = any(p in lowered for p in patterns)

    missing = [name for name, found in present.items() if not found]
    return {"present": present, "missing": missing, "count": sum(present.values())}


def _readability(text: str) -> dict[str, Any]:
    word_count = len(re.findall(r"\b\w+\b", text))
    bullets = len(BULLET_RE.findall(text))
    metrics = len(METRIC_RE.findall(text))

    lowered = text.lower()
    weak_hits = [phrase for phrase in WEAK_PHRASES if phrase in lowered]
    verbs_used = sorted({verb for verb in ACTION_VERBS if re.search(rf"\b{verb}\b", lowered)})

    findings: list[dict[str, str]] = []
    if word_count < 150:
        findings.append(
            {"code": "too_short", "severity": "warning", "message": "Résumé is under 150 words."}
        )
    if word_count > 900:
        findings.append(
            {"code": "too_long", "severity": "warning", "message": "Résumé is over 900 words."}
        )
    if bullets < 3:
        findings.append(
            {
                "code": "few_bullets",
                "severity": "warning",
                "message": "Use bullet points for experience and projects.",
            }
        )
    if metrics == 0:
        findings.append(
            {
                "code": "no_metrics",
                "severity": "info",
                "message": "Add measurable outcomes (numbers, %, scale).",
            }
        )
    if weak_hits:
        findings.append(
            {
                "code": "weak_phrasing",
                "severity": "warning",
                "message": "Replace passive phrases: " + ", ".join(weak_hits),
            }
        )
    if not verbs_used:
        findings.append(
            {
                "code": "no_action_verbs",
                "severity": "warning",
                "message": "Start bullets with strong action verbs.",
            }
        )

    score = 100
    score -= 15 if word_count < 150 else 0
    score -= 10 if word_count > 900 else 0
    score -= 10 if bullets < 3 else 0
    score -= 5 if metrics == 0 else 0
    score -= 10 if weak_hits else 0
    score -= 10 if not verbs_used else 0

    return {
        "word_count": word_count,
        "bullet_count": bullets,
        "metric_count": metrics,
        "action_verbs": verbs_used,
        "weak_phrases": weak_hits,
        "findings": findings,
        "score": max(0, min(100, score)),
    }


def _jd_match(text: str, jd_text: str) -> dict[str, Any]:
    if not jd_text.strip():
        return {
            "provided": False,
            "score": None,
            "matched": [],
            "missing": [],
            "coverage": None,
        }

    resume_keywords = _keywords(text)
    jd_keywords = _keywords(jd_text)
    if not jd_keywords:
        return {"provided": True, "score": None, "matched": [], "missing": [], "coverage": None}

    matched = sorted(jd_keywords & resume_keywords)
    missing = sorted(jd_keywords - resume_keywords)
    coverage = len(matched) / len(jd_keywords)
    return {
        "provided": True,
        "score": round(coverage * 100),
        "matched": matched[:40],
        "missing": missing[:40],
        "coverage": round(coverage, 3),
    }


def scan(resume_text: str, jd_text: str = "") -> ScanResult:
    if not resume_text.strip():
        raise ValueError("resume text is empty")

    readability = _readability(resume_text)
    sections = _detect_sections(resume_text)
    jd_match = _jd_match(resume_text, jd_text)

    # Weighted estimate: readability 55%, sections 25%, JD match 20% (when a JD exists).
    section_score = round((sections["count"] / len(SECTION_PATTERNS)) * 100)
    if jd_match["score"] is None:
        estimate = round(readability["score"] * 0.7 + section_score * 0.3)
    else:
        estimate = round(
            readability["score"] * 0.55 + section_score * 0.25 + jd_match["score"] * 0.20
        )

    warnings: list[str] = []
    if sections["missing"]:
        warnings.append("Missing sections: " + ", ".join(sections["missing"]))

    return ScanResult(
        readability=readability,
        sections={**sections, "score": section_score},
        jd_match=jd_match,
        estimated_score=max(0, min(100, estimate)),
        warnings=warnings,
    )
