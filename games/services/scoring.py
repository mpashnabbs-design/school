from __future__ import annotations

import re


def normalize_answer(value: str) -> str:
    """نرمال‌سازی پاسخ برای مقایسه."""
    s = (value or '').strip().lower()
    s = s.replace('،', ',').replace('٫', '.').replace('۰', '0').replace('۱', '1')
    s = s.replace('۲', '2').replace('۳', '3').replace('۴', '4').replace('۵', '5')
    s = s.replace('۶', '6').replace('۷', '7').replace('۸', '8').replace('۹', '9')
    s = re.sub(r'\s+', '', s)
    s = s.replace(',', '')
    return s


def answers_match(given: str, expected: str) -> bool:
    return normalize_answer(given) == normalize_answer(expected)
