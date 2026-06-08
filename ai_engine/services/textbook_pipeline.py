from __future__ import annotations

from ai_engine.models import Textbook, TextbookStatus
from ai_engine.services.extraction_save import fail_textbook_extraction, save_extraction_results
from ai_engine.services.llm import AIClientError
from ai_engine.services.pdf import extract_text_from_pdf
from ai_engine.services.questions import extract_questions_from_text
from ai_engine.services.text_selection import select_text_for_extraction
from ai_engine.services.validation import finalize_validation_result, validate_extracted_questions
from communications.notify import push_notification


def _sync_teacher_copies(source: Textbook) -> None:
    Textbook.objects.filter(archive_source=source).update(
        status=source.status,
        question_count=source.question_count,
        updated_at=source.updated_at,
    )


def process_textbook(textbook_id: int) -> dict:
    """استخراج PDF → متن → سوال (روی رکورد منبع — آرشیو یا کتاب مستقل)."""
    textbook = Textbook.objects.select_related(
        'archive_source', 'teacher', 'grade',
    ).get(pk=textbook_id)
    source = textbook.content_source
    max_questions = source.extract_max_questions or 5
    target_difficulty = source.extract_target_difficulty or 2

    try:
        text = extract_text_from_pdf(source.resolved_pdf.path)
        questions = extract_questions_from_text(
            text,
            grade=source.grade.level,
            max_questions=max_questions,
            target_difficulty=target_difficulty,
        )

        if not questions:
            raise AIClientError(
                'AI سوالی از این PDF نساخت. متن ریاضی در فایل یافت نشد یا خیلی کم بود — '
                'فایل PDF متنی (نه اسکن) با تمرین/مسئله امتحان کنید.'
            )

        ai_text = select_text_for_extraction(text, max_chars=12000)
        approved, rejected = validate_extracted_questions(
            ai_text,
            questions,
            grade=source.grade.level,
            min_difficulty=target_difficulty,
        )
        approved, rejected, validation_warning = finalize_validation_result(
            questions, approved, rejected,
        )

        notify_user_id = textbook.teacher_id or source.teacher_id
        count = save_extraction_results(
            source,
            full_text=text,
            approved=approved,
            rejected=rejected,
            notify_user_id=notify_user_id,
            teacher_warning=validation_warning,
        )
        return {'textbook_id': source.pk, 'question_count': count}

    except Exception as exc:
        notify_user_id = textbook.teacher_id or source.teacher_id
        fail_textbook_extraction(source, str(exc), notify_user_id=notify_user_id)
        raise
