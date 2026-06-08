from __future__ import annotations

import logging
import os
import sys
import threading

from django.utils import timezone

from ai_engine.models import Textbook, TextbookStatus
from ai_engine.services.ai_check import prefer_sync_extraction, require_ai_configured, should_use_celery_extraction
from ai_engine.services.textbook_pipeline import process_textbook
from ai_engine.tasks import task_process_textbook

logger = logging.getLogger(__name__)

STUCK_EXTRACT_SECONDS = 90


def _run_extraction_in_thread(textbook_id: int) -> None:
    try:
        process_textbook(textbook_id)
    except Exception:
        logger.exception('Background textbook extraction failed for pk=%s', textbook_id)


def recover_stuck_extraction(textbook: Textbook) -> Textbook:
    """اگر Celery task در صف ماند یا worker نخورد — thread یا failed."""
    if textbook.status != TextbookStatus.EXTRACTING:
        return textbook

    age = (timezone.now() - textbook.updated_at).total_seconds()

    if textbook.celery_task_id and age >= STUCK_EXTRACT_SECONDS:
        try:
            from celery.result import AsyncResult
            from config.celery import app

            result = AsyncResult(textbook.celery_task_id, app=app)
            state = result.state
            if state == 'SUCCESS':
                textbook.refresh_from_db()
                return textbook
            if state == 'FAILURE':
                textbook.status = TextbookStatus.FAILED
                textbook.error_message = str(result.result)[:2000]
                textbook.celery_task_id = ''
                textbook.save(update_fields=[
                    'status', 'error_message', 'celery_task_id', 'updated_at',
                ])
                return textbook
            if state == 'PENDING':
                logger.warning(
                    'Celery task %s still PENDING after %ss — thread fallback for textbook %s',
                    textbook.celery_task_id,
                    int(age),
                    textbook.pk,
                )
                textbook.celery_task_id = ''
                textbook.save(update_fields=['celery_task_id', 'updated_at'])
                _run_extraction_in_thread(textbook.pk)
                return textbook
        except Exception:
            logger.exception('Celery task state check failed for textbook %s', textbook.pk)

    return textbook


def start_textbook_extraction(textbook: Textbook) -> str:
    """شروع استخراج — HTTP block نمی‌شود؛ Windows پیش‌فرض thread."""
    require_ai_configured()
    source = textbook.content_source

    source.status = TextbookStatus.EXTRACTING
    source.error_message = ''
    source.celery_task_id = ''
    source.save(update_fields=['status', 'error_message', 'celery_task_id', 'updated_at'])
    Textbook.objects.filter(archive_source=source).update(
        status=TextbookStatus.EXTRACTING,
        error_message='',
    )

    if prefer_sync_extraction():
        logger.info('Running blocking sync textbook extraction for pk=%s', source.pk)
        process_textbook(source.pk)
        textbook.refresh_from_db()
        return 'sync'

    if should_use_celery_extraction():
        try:
            async_result = task_process_textbook.apply_async(
                args=[source.pk],
                ignore_result=True,
            )
            task_id = async_result.id
            if not task_id:
                raise RuntimeError('Celery task id is empty')
            source.celery_task_id = task_id
            source.save(update_fields=['celery_task_id', 'updated_at'])
            logger.info('Celery extraction enqueued pk=%s task=%s', source.pk, task_id)
            return 'background'
        except Exception as exc:
            logger.warning('Celery enqueue failed, using background thread: %s', exc)

    logger.info('Starting background-thread textbook extraction for pk=%s', source.pk)
    threading.Thread(
        target=_run_extraction_in_thread,
        args=(source.pk,),
        daemon=True,
        name=f'textbook-extract-{source.pk}',
    ).start()
    return 'background'
