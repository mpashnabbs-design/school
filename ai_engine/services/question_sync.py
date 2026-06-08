from __future__ import annotations

from ai_engine.models import ExtractedQuestion, QuestionStatus, Textbook


from ai_engine.services.textbook_counts import refresh_textbook_question_count


def sync_questions_from_json(
    textbook: Textbook,
    items: list[dict],
    *,
    default_difficulty: int = 1,
) -> list[ExtractedQuestion]:
    """JSON خروجی AI را به رکوردهای قابل تأیید معلم تبدیل می‌کند."""
    textbook.questions.all().delete()
    created: list[ExtractedQuestion] = []
    for index, item in enumerate(items):
        text = str(
            item.get('text') or item.get('question') or item.get('q') or ''
        ).strip()
        answer = str(
            item.get('answer') or item.get('pasokh') or item.get('a') or ''
        ).strip()
        if not text or not answer:
            continue
        difficulty = item.get('difficulty', default_difficulty)
        try:
            difficulty = max(1, min(3, int(difficulty)))
        except (TypeError, ValueError):
            difficulty = default_difficulty
        topic = str(item.get('topic', 'جمع')).strip() or 'جمع'
        ai_verified = bool(item.get('ai_verified', False))
        validation_note = str(item.get('validation_note') or '')[:500]
        created.append(
            ExtractedQuestion.objects.create(
                textbook=textbook,
                order=index,
                text=text,
                answer=answer,
                difficulty=difficulty,
                topic=topic,
                ai_verified=ai_verified,
                validation_note=validation_note,
                status=QuestionStatus.PENDING,
            )
        )
    refresh_textbook_question_count(textbook)
    return created
