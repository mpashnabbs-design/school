from __future__ import annotations

from django.conf import settings

from ai_engine.prompts import EXTRACT_QUESTIONS, EXTRACT_QUESTIONS_RETRY, VALIDATE_QUESTIONS
from ai_engine.services.pdf import extract_text_from_pdf
from ai_engine.services.text_selection import select_text_for_extraction


def build_puter_extraction_config(source) -> tuple[dict, str]:
    """تنظیمات برای puter_extract.js — PDF روی سرور، AI در مرورگر."""
    full_text = extract_text_from_pdf(source.resolved_pdf.path)
    ai_text = select_text_for_extraction(full_text, max_chars=12000)
    max_questions = source.extract_max_questions or 5
    target_difficulty = source.extract_target_difficulty or 2
    grade = source.grade.level

    extract_prompt = EXTRACT_QUESTIONS.format(
        text=ai_text,
        grade=grade,
        max_questions=max_questions,
        target_difficulty=target_difficulty,
    )
    retry_prompt = EXTRACT_QUESTIONS_RETRY.format(
        text=ai_text[:8000],
        target_difficulty=target_difficulty,
    )
    validate_enabled = getattr(settings, 'AI_VALIDATION_ENABLED', True)

    return {
        'model': getattr(settings, 'AI_MODEL', 'claude-sonnet-4-6'),
        'grade': grade,
        'max_questions': max_questions,
        'target_difficulty': target_difficulty,
        'validation_enabled': validate_enabled,
        'extract_system': (
            'Strict textbook digitizer. Copy ONLY exercises from the source text. '
            'Never invent numbers. Output JSON array only.'
        ),
        'extract_prompt': extract_prompt,
        'retry_prompt': retry_prompt,
        'retry_system': 'STRICT: copy only exercises literally in text. JSON array or [].',
        'validate_system': (
            'Strict math textbook auditor. Reject invented questions and wrong answers. '
            'Output JSON only.'
        ),
        'validate_prompt_template': VALIDATE_QUESTIONS.replace(
            '{source_text}', ai_text[:14000]
        ).replace('{candidates_json}', '__CANDIDATES__').replace(
            '{min_difficulty}', str(target_difficulty)
        ).replace('{grade}', str(grade)),
        'full_text_length': len(full_text),
    }, full_text
