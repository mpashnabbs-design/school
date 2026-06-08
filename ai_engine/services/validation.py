from __future__ import annotations

import json
import logging
import time

from django.conf import settings

from ai_engine.prompts import VALIDATE_QUESTIONS
from ai_engine.services.llm import AIClientError, get_validator_client

logger = logging.getLogger(__name__)


def is_validation_enabled() -> bool:
    return getattr(settings, 'AI_VALIDATION_ENABLED', True)


def is_validation_fallback_enabled() -> bool:
    return getattr(settings, 'AI_VALIDATION_FALLBACK', True)


def finalize_validation_result(
    candidates: list,
    approved: list[dict],
    rejected: list[dict],
) -> tuple[list[dict], list[dict], str]:
    """
    اگر همه رد شدند و fallback فعال است → سوالات بدون ai_verified ذخیره می‌شوند.
    """
    if approved:
        return approved, rejected, ''

    normalized = [c for c in (_normalize_candidate(x) for x in candidates) if c]
    pool = rejected if rejected else normalized
    if not pool:
        raise AIClientError(
            'AI سوالی معتبر نساخت — متن PDF را بررسی کنید یا دوباره استخراج کنید.'
        )

    if not is_validation_fallback_enabled():
        sample = (rejected[0].get('reason') if rejected else '') or ''
        raise AIClientError(
            'همه سوالات توسط AI اعتبارسنج رد شدند (ساختگی، جواب اشتباه، یا خیلی ساده). '
            f'نمونه: {sample[:200]}'
        )

    fallback: list[dict] = []
    for item in pool:
        text = str(item.get('text') or '').strip()
        answer = str(item.get('answer') or '').strip()
        if not text or not answer:
            continue
        note = str(item.get('reason') or item.get('validation_note') or '')[:500]
        fallback.append({
            'text': text,
            'answer': answer,
            'difficulty': item.get('difficulty', 2),
            'topic': str(item.get('topic') or 'ریاضی').strip() or 'ریاضی',
            'ai_verified': False,
            'validation_note': note or 'رد اعتبارسنج — بررسی دستی معلم',
        })

    if not fallback:
        raise AIClientError('هیچ سوالی برای ذخیره باقی نماند.')

    warning = (
        f'AI اعتبارسنج همه {len(fallback)} سوال را رد کرد (احتمالاً ساختگی یا خارج از PDF) — '
        'برای بررسی دستی ذخیره شدند. لطفاً هر سوال را ویرایش یا رد کنید.'
    )
    logger.warning('Validation fallback: saving %s unverified questions', len(fallback))
    return fallback, rejected, warning


def _normalize_candidate(raw) -> dict | None:
    """ورودی استخراج را به dict استاندارد تبدیل می‌کند."""
    if not isinstance(raw, dict):
        return None
    text = str(raw.get('text') or raw.get('question') or raw.get('q') or '').strip()
    answer = str(raw.get('answer') or raw.get('pasokh') or raw.get('a') or '').strip()
    if not text or not answer:
        return None
    difficulty = raw.get('difficulty', 2)
    try:
        difficulty = max(1, min(3, int(difficulty)))
    except (TypeError, ValueError):
        difficulty = 2
    topic = str(raw.get('topic') or 'ریاضی').strip() or 'ریاضی'
    return {
        'text': text,
        'answer': answer,
        'difficulty': difficulty,
        'topic': topic,
    }


def _coerce_validator_rows(raw) -> list:
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        for key in ('questions', 'results', 'items', 'data'):
            val = raw.get(key)
            if isinstance(val, list):
                return val
    return []


def _is_approved(value) -> bool:
    if value is True:
        return True
    if isinstance(value, str):
        return value.strip().lower() in {'true', 'yes', '1', 'approved', 'تأیید', 'بله'}
    return False


def validate_extracted_questions(
    source_text: str,
    candidates: list,
    *,
    grade: int,
    min_difficulty: int = 2,
) -> tuple[list[dict], list[dict]]:
    """
    AI دوم: فیلتر سوالات اشتباه/ساختگی.
    Returns (approved_list, rejected_list with reasons).
    """
    normalized = [c for c in (_normalize_candidate(x) for x in candidates) if c]
    if not is_validation_enabled() or not normalized:
        return normalized, []

    client = get_validator_client()
    if not client.enabled:
        return normalized, []

    excerpt = (source_text or '')[:14000]
    prompt = VALIDATE_QUESTIONS.format(
        source_text=excerpt,
        candidates_json=json.dumps(normalized, ensure_ascii=False)[:8000],
        min_difficulty=min_difficulty,
        grade=grade,
    )

    if client.provider == 'apifreellm':
        time.sleep(22)
    elif client.provider == 'openrouter':
        time.sleep(3)

    try:
        raw_rows = client.chat_json(
            system=(
                'You are a strict math textbook auditor. '
                'Reject invented questions and wrong answers. Output JSON only.'
            ),
            user=prompt,
        )
    except AIClientError:
        logger.exception('Validator AI failed — keeping unverified questions')
        return [{**c, 'ai_verified': False} for c in normalized], []

    rows = _coerce_validator_rows(raw_rows)
    if not rows:
        logger.warning('Validator returned unusable format — keeping unverified')
        return [{**c, 'ai_verified': False} for c in normalized], []

    approved: list[dict] = []
    rejected: list[dict] = []

    for i, row in enumerate(rows):
        base = normalized[i] if i < len(normalized) else {}
        if not isinstance(row, dict):
            if base:
                rejected.append({**base, 'reason': 'فرمت نامعتبر از AI اعتبارسنج'})
            continue

        item = {
            'text': str(row.get('text') or base.get('text', '')).strip(),
            'answer': str(row.get('answer') or base.get('answer', '')).strip(),
            'difficulty': row.get('difficulty', base.get('difficulty', min_difficulty)),
            'topic': str(row.get('topic') or base.get('topic', 'ریاضی')).strip(),
            'ai_verified': _is_approved(row.get('approved')),
            'validation_note': str(
                row.get('reason') or row.get('note') or row.get('rejection_reason') or ''
            ).strip(),
        }
        if item['ai_verified'] and item['text'] and item['answer']:
            try:
                diff = int(item['difficulty'])
                item['difficulty'] = max(min_difficulty, min(3, diff))
            except (TypeError, ValueError):
                item['difficulty'] = min_difficulty
            approved.append(item)
        elif base:
            rejected.append({
                **base,
                'reason': item['validation_note'] or 'رد شده توسط AI اعتبارسنج',
            })

    if not approved and not rejected:
        logger.warning('Validator produced no results — keeping unverified')
        return [{**c, 'ai_verified': False} for c in normalized], []

    logger.info(
        'Validation: %s approved, %s rejected of %s candidates',
        len(approved), len(rejected), len(normalized),
    )
    return approved, rejected
