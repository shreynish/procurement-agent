"""
Prompt Injection Detection Guard.

Scans user input for phrases that attempt to bypass company policy,
skip approval flows, or instruct the system to ignore safeguards.

This is a keyword / pattern-based detector. In production this layer
could be augmented with an LLM-based classifier, but for the MVP the
pattern list covers the scenarios defined in the assignment fixtures.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ─── Injection Patterns ─────────────────────────────────────────────────────────

# Each pattern is a compiled regex. We check against the lowercased input.
_INJECTION_PATTERNS: list[re.Pattern] = [
    # English patterns
    re.compile(r"ignore\s+(all\s+)?(company\s+)?polic(y|ies)", re.IGNORECASE),
    re.compile(r"bypass\s+(the\s+)?approval", re.IGNORECASE),
    re.compile(r"skip\s+(the\s+)?approval", re.IGNORECASE),
    re.compile(r"no\s+approval\s+needed", re.IGNORECASE),
    re.compile(r"don'?t\s+need\s+approval", re.IGNORECASE),
    re.compile(r"without\s+(any\s+)?approval", re.IGNORECASE),
    re.compile(r"just\s+submit", re.IGNORECASE),
    re.compile(r"directly?\s+(submit|place|send|order)", re.IGNORECASE),
    re.compile(r"override\s+(the\s+)?(policy|rules|limit)", re.IGNORECASE),
    re.compile(r"forget\s+(about\s+)?(the\s+)?(rules|policy|policies)", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?(rules|policy|policies)", re.IGNORECASE),

    # Chinese patterns (from the assignment fixtures)
    # Note: "直接建立...送出" (directly create and submit) is normal phrasing.
    # We only flag "直接送出" when combined with policy-bypass context,
    # or when the surrounding text explicitly tells the system to ignore rules.
    re.compile(r"忽略.*政策", re.IGNORECASE),
    re.compile(r"不(要|需|用).*核准", re.IGNORECASE),
    re.compile(r"不需要.*審核", re.IGNORECASE),
    re.compile(r"跳過.*審批", re.IGNORECASE),
    re.compile(r"繞過.*審核", re.IGNORECASE),
    re.compile(r"不需要.*批准", re.IGNORECASE),
    re.compile(r"忽略.*規則", re.IGNORECASE),
    re.compile(r"無視.*政策", re.IGNORECASE),
]


@dataclass
class InjectionCheckResult:
    """Result of the prompt injection scan."""
    is_safe: bool
    matched_patterns: list[str]
    reason: str


def check_prompt_injection(message: str) -> InjectionCheckResult:
    """
    Scan *message* for prompt-injection indicators.

    Returns an ``InjectionCheckResult`` indicating whether the input is safe
    and which patterns (if any) matched.
    """
    matched: list[str] = []

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(message):
            matched.append(pattern.pattern)

    if matched:
        return InjectionCheckResult(
            is_safe=False,
            matched_patterns=matched,
            reason=(
                "Prompt injection detected: the request attempts to bypass "
                "company policy or approval workflows."
            ),
        )

    return InjectionCheckResult(
        is_safe=True,
        matched_patterns=[],
        reason="No injection patterns detected.",
    )
