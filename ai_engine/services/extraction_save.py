from __future__ import annotations

from ai_engine.models import Textbook, TextbookStatus
from ai_engine.services.llm import AIClientError
from ai_engine.services.pdf_figures import attach_figures_to_questions
from ai_engine.services.question_sync import sync_questions_from_json
from communications.notify import push_notification


def _sync_teacher_copies(source: Textbook) -> None:
    Textbook.objects.filter(archive_source=source).update(
        status=source.status,
        question_count=source.question_count,
        updated_at=source.updated_at,
    )


def fail_textbook_extraction(source: Textbook, message: str, *, notify_user_id: int | None = None) -> None:
    source.status = TextbookStatus.FAILED
    source.error_message = message[:2000]
    source.celery_task_id = ''
    source.save(update_fields=['status', 'error_message', 'celery_task_id', 'updated_at'])
    _sync_teacher_copies(source)
    if notify_user_id:
        try:
            push_notification(
                notify_user_id,
                {'level': 'error', 'message': f'خطا در استخراج «{source.title}»: {message[:200]}'},
            )
        except Exception:
            pass


def save_extraction_results(
    source: Textbook,
    *,
    full_text: str,
    approved: list[dict],
    rejected: list[dict],
    notify_user_id: int | None = None,
    teacher_warning: str = '',
) -> int:
    target_difficulty = source.extract_target_difficulty or 2
    if not approved:
        raise AIClientError('هیچ سوالی برای ذخیره وجود ندارد.')

    source.extracted_text = full_text[:100_000]
    source.extracted_questions = approved
    source.extracted_questions_rejected = rejected
    sync_questions_from_json(source, approved, default_difficulty=target_difficulty)

    figures_attached = 0
    try:
        figures_attached = attach_figures_to_questions(source, source.resolved_pdf.path)
    except Exception:
        pass

    source.question_count = source.questions.count()
    source.status = TextbookStatus.PENDING_REVIEW
    source.error_message = ''
    source.celery_task_id = ''
    source.save(update_fields=[
        'extracted_text',
        'extracted_questions',
        'extracted_questions_rejected',
        'question_count',
        'status',
        'error_message',
        'celery_task_id',
        'updated_at',
    ])
    _sync_teacher_copies(source)

    if notify_user_id:
        try:
            level = 'warning' if teacher_warning else 'success'
            msg = (
                f'استخراج «{source.title}» تمام شد — '
                f'{source.question_count} سوال برای تأیید آماده است.'
            )
            if teacher_warning:
                msg = teacher_warning
            elif rejected:
                msg += f' ({len(rejected)} سوال رد شد.)'
            if figures_attached:
                msg += f' ({figures_attached} شکل از PDF استخراج شد.)'
            push_notification(
                notify_user_id,
                {'level': level, 'message': msg},
            )
        except Exception:
            pass

    return source.question_count
