from __future__ import annotations

from ai_engine.prompts import EXTRACT_QUESTIONS, EXTRACT_QUESTIONS_RETRY
from ai_engine.services.llm import AIClientError, get_ai_client
from ai_engine.services.text_selection import select_text_for_extraction

MIN_PDF_TEXT_LENGTH = 50


def extract_questions_from_text(
    text: str,
    *,
    grade: int = 6,
    max_questions: int = 15,
    target_difficulty: int = 2,
) -> list[dict]:
    """قانون ۳: استخراج سوال فقط از متن PDF کتاب."""
    cleaned = (text or '').strip()
    if len(cleaned) < MIN_PDF_TEXT_LENGTH:
        raise AIClientError(
            'متن کافی از PDF استخراج نشد. فایل را بررسی کنید (شاید اسکن بدون OCR باشد).'
        )

    client = get_ai_client()
    ai_text = select_text_for_extraction(cleaned, max_chars=12000)
    prompt = EXTRACT_QUESTIONS.format(
        text=ai_text,
        grade=grade,
        max_questions=max_questions,
        target_difficulty=target_difficulty,
    )
    result = client.chat_json(
        system=(
            'Strict textbook digitizer. Copy ONLY exercises from the source text. '
            'Never invent numbers or similar exercises.'
        ),
        user=prompt,
    )
    if not isinstance(result, list):
        raise AIClientError('خروجی AI باید آرایه JSON باشد.')
    if result:
        return result

    retry_prompt = EXTRACT_QUESTIONS_RETRY.format(
        text=ai_text[:8000],
        target_difficulty=target_difficulty,
    )
    result = client.chat_json(
        system='STRICT: copy only exercises literally present in text. JSON array or [].',
        user=retry_prompt,
    )
    if not isinstance(result, list):
        raise AIClientError('خروجی AI باید آرایه JSON باشد.')
    return result


def generate_game_questions(*, grade: int, count: int = 10, topic: str = 'جمع') -> list[dict]:
    """غیرفعال — قانون ۳: سوالات بازی فقط از PDF کتاب (Textbook) ساخته می‌شوند."""
    raise AIClientError(
        'ساخت سوال بدون PDF مجاز نیست. ابتدا PDF کتاب را آپلود و استخراج کنید.'
    )
