# Local-Dehydrator (本地脱水机) — Privacy-First Knowledge Extraction Engine
# Copyright (C) 2026 Local-Dehydrator Contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Markdown-level regex sanitization — zero external dependencies

OSS version: fast regex-only PII redaction for Markdown files.
Pro version: LLM/NER context-aware entity replacement (commercial moat).

Patterns:
  - Phone numbers (11 digits)         → [PHONE_REDACTED]
  - ID card numbers (18 digits)        → [ID_REDACTED]
  - Bank card numbers (16-19 digits)   → [BANK_CARD_REDACTED]
  - Email addresses                    → [EMAIL_REDACTED]
  - Monetary amounts (万/元/￥)         → [AMOUNT_REDACTED]
  - Court case numbers ((20xx)xxx号)   → [CASE_NO_REDACTED]
"""

import re


# --- Regex patterns (order matters: longer/more specific patterns first) ---

# 18-digit ID card: 6 region + 8 birthday + 3 seq + 1 check (digit or X)
_RE_ID_CARD = re.compile(r'\b[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]\b')

# Court case numbers: (2020)京0105民初1234号 or （2023）沪01刑终456号
_RE_CASE_NO = re.compile(r'[（(]\s*20\d{2}\s*[）)][^\n号]{1,30}号')

# Email
_RE_EMAIL = re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}')

# Phone: 1xx-xxxx-xxxx or 1xxxxxxxxxx (mainland China mobile)
_RE_PHONE = re.compile(r'(?<!\d)1[3-9]\d[\s\-]?\d{4}[\s\-]?\d{4}(?!\d)')

# Bank card: 16-19 consecutive digits (with optional spaces/dashes)
_RE_BANK_CARD = re.compile(r'(?<!\d)\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?:[\s\-]?\d{1,3})?(?!\d)')

# Monetary amounts: numbers near 万/亿/元/￥/¥
_RE_AMOUNT = re.compile(
    r'(?:'
    r'[￥¥]\s*\d[\d,.\s]*'                       # ￥123,456.78
    r'|\d[\d,.\s]*\s*(?:万元|亿元|百万|千万|万|亿|元)'  # 1234万元
    r'|\d[\d,.]+\s*(?:万|亿|元)'                   # 12.5万
    r')'
)


def sanitize_markdown(text: str) -> tuple[str, dict[str, int]]:
    """Apply regex-based PII redaction to Markdown text.

    Args:
        text: Markdown content to sanitize.

    Returns:
        (sanitized_text, stats) where stats maps pattern names to hit counts.
    """
    stats: dict[str, int] = {
        "PHONE_REDACTED": 0,
        "ID_REDACTED": 0,
        "BANK_CARD_REDACTED": 0,
        "EMAIL_REDACTED": 0,
        "AMOUNT_REDACTED": 0,
        "CASE_NO_REDACTED": 0,
    }

    def _count(key: str, replacement: str):
        def _replacer(m):
            stats[key] += 1
            return replacement
        return _replacer

    # Order: ID card before bank card (18 digits would match bank card pattern)
    text = _RE_ID_CARD.sub(_count("ID_REDACTED", "[ID_REDACTED]"), text)
    text = _RE_CASE_NO.sub(_count("CASE_NO_REDACTED", "[CASE_NO_REDACTED]"), text)
    text = _RE_EMAIL.sub(_count("EMAIL_REDACTED", "[EMAIL_REDACTED]"), text)
    text = _RE_PHONE.sub(_count("PHONE_REDACTED", "[PHONE_REDACTED]"), text)
    text = _RE_BANK_CARD.sub(_count("BANK_CARD_REDACTED", "[BANK_CARD_REDACTED]"), text)
    text = _RE_AMOUNT.sub(_count("AMOUNT_REDACTED", "[AMOUNT_REDACTED]"), text)

    return text, stats


def print_sanitize_summary(stats: dict[str, int], file_count: int) -> None:
    """Print post-sanitization marketing messages."""
    total = sum(stats.values())

    print()
    print(f"  Redacted {total} sensitive items across {file_count} file(s):")
    for key, count in stats.items():
        if count > 0:
            print(f"    {key}: {count}")

    print()
    print("🟢 [🛡️ 物理气闸舱] 基础正则脱敏完成。联系方式、资金数据、案号等特征已物理阻断。")
    print()
    print("🟡 [💎 高级风控警告] 免费开源版正则无法识别复杂法务/商业实体（人名/公司名/隐蔽机构）。")
    print("   如需【法务级上下文 NER 智能脱敏】(精准替换当事人为原告A并保持逻辑连贯，")
    print("   100%符合律协审查)，请联系主理人采购 Local-Dehydrator Pro 企业版！")
