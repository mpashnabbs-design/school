from __future__ import annotations

MATH_HINTS = (
    'مسئله', 'تمرین', 'فعالیت', 'جمع', 'تفریق', 'ضرب', 'تقسیم',
    'عدد', 'محور', 'کسر', 'اعشار', '×', '÷', '+', '-',
)


def select_text_for_extraction(text: str, max_chars: int = 12000) -> str:
    """بهترین بخش PDF برای AI — نه فقط صفحات اول (جلد/کپی‌رایت)."""
    cleaned = (text or '').strip()
    if len(cleaned) <= max_chars:
        return cleaned

    window = min(5000, max_chars)
    step = 2500
    best_start = 0
    best_score = -1

    for start in range(0, len(cleaned) - window + 1, step):
        chunk = cleaned[start:start + window]
        score = sum(chunk.count(hint) for hint in MATH_HINTS)
        if score > best_score:
            best_score = score
            best_start = start

    if best_score <= 0:
        # fallback: ابتدا + وسط + انتها
        part = max_chars // 3
        return (
            cleaned[:part]
            + '\n\n---\n\n'
            + cleaned[len(cleaned) // 2: len(cleaned) // 2 + part]
            + '\n\n---\n\n'
            + cleaned[-part:]
        )[:max_chars]

    start = max(0, best_start - 500)
    return cleaned[start:start + max_chars]
