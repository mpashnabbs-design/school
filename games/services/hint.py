from __future__ import annotations

from ai_engine.services.ai_check import is_ai_configured
from ai_engine.services.llm import AIClientError, get_ai_client

HINT_SYSTEM = (
    'You are a patient Iranian math teacher helping a student in a game. '
    'Respond ONLY in Persian (Farsi). '
    'NEVER give the final numeric answer or complete solution. '
    'Give 2-3 short sentences: guide thinking, mention method or step, encourage.'
)


def get_teacher_hint(*, question_text: str, topic: str, student_attempt: str = '') -> str:
    attempt_line = student_attempt.strip() or '(هنوز جواب ننوشته)'
    user = (
        f'سوال: {question_text}\n'
        f'موضوع: {topic}\n'
        f'تلاش دانش‌آموز تا الان: {attempt_line}\n\n'
        'یک راهنمایی کوتاه بده — بدون گفتن جواب نهایی.'
    )
    if not is_ai_configured():
        return (
            'به متن سوال با دقت نگاه کن. چه عملیاتی لازم است؟ '
            'قدم اول را بنویس — جواب نهایی را فعلاً حدس نزن.'
        )
    try:
        return get_ai_client().chat(HINT_SYSTEM, user, temperature=0.4).strip()
    except AIClientError:
        return (
            'یک بار دیگر سوال را بخوان. اعداد مهم را مشخص کن و '
            'بگو قرار است جمع کنی، تفریق، یا چیز دیگر؟'
        )
